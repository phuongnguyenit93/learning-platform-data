# Giới hạn tài nguyên trước truy vấn tốn kém hoặc đích xuất quá nhiều mẫu

## 1. Vấn đề bảo mật: một câu PromQL hoặc một endpoint metrics cũng có thể làm hệ thống giám sát quá tải

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta đã đi từ mô hình chuỗi thời gian, scrape, service discovery và relabeling đến PromQL, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Ở chương **Bảo mật**, một rủi ro quan trọng là **cạn kiệt tài nguyên (resource exhaustion)**: request truy vấn quá nặng, dashboard refresh quá thường xuyên, một exporter xuất hàng trăm nghìn mẫu, hay một thay đổi nhãn tạo ra hàng triệu series mới.

Ví dụ trong một cluster, Prometheus đang phục vụ dashboard và alert SLO của dịch vụ Checkout. Người dùng chạy:

```promql
sum by (pod, route, status) (
  rate(http_requests_total[30d])
)
```

trên một tập dữ liệu có rất nhiều series. Câu PromQL có thể hợp lệ về cú pháp, nhưng phải đọc khối lượng lịch sử lớn, tạo nhiều groups trong bộ nhớ và chiếm thời gian CPU. Nếu cùng lúc vài dashboard tự refresh hoặc nhiều người gửi truy vấn tương tự, query engine có thể cạnh tranh tài nguyên với recording/alerting rules.

Ở hướng ngược lại, một exporter bị cấu hình sai bắt đầu phát:

```text
http_requests_total{user_id="user-1",request_id="req-1",...} 1
http_requests_total{user_id="user-2",request_id="req-2",...} 1
...
```

Mỗi tổ hợp label mới tạo một time series mới. Prometheus phải nhận exposition, xử lý nhãn, cập nhật TSDB Head/WAL/index và có thể remote-write nhiều mẫu hơn. Nếu không có ngân sách/guardrails, **chính hệ thống cần để phát hiện sự cố** có thể bị chậm, OOMKilled, đầy ổ đĩa hoặc mất dữ liệu quan sát.

Tài liệu bảo mật Prometheus lưu ý quá tải thường có thể đến từ **người dùng tin cậy thao tác nhầm** chứ không chỉ kẻ tấn công cố ý. Vì vậy cần xem bảo vệ tài nguyên là một phần của **availability/security engineering**, không chỉ tối ưu hiệu năng.

> **Mục tiêu bài:** đặt các giới hạn hợp lý **trước khi** truy vấn hoặc scrape gây sự cố; hiểu giới hạn nào cắt dừng công việc, giới hạn nào chỉ đổi output, giới hạn nào thuộc lớp mạng/xác thực; và kiểm chứng bằng metrics/HTTP API thay vì mặc định “có limit thì đã an toàn”.

### 1.1. Sau bài học, bạn có thể

1. Phân biệt giới hạn **query execution**, **query response**, **scrape samples/bytes/labels/targets**, **ingestion qua push** và **TSDB/storage**.
2. Thiết kế baseline `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`, và giải thích vì sao không có một giá trị phù hợp mọi workload.
3. Sử dụng chính xác API `/api/v1/query`, `/api/v1/query_range`, `timeout`, `limit`, `step` và các thống kê truy vấn.
4. Hiểu các giới hạn `query_max_series`, `query_max_samples_read`, `query_max_duration` **chỉ hoạt động khi bật experimental `query-cost`** trên các phiên bản hỗ trợ.
5. Cấu hình `sample_limit`, `body_size_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit` và `target_limit` theo phạm vi scrape.
6. Giải thích vì sao vượt `sample_limit` làm **toàn bộ scrape thất bại**, không phải nhận “N samples đầu”.
7. Phân biệt lọc targets trước scrape với `metric_relabel_configs` sau scrape, cùng những chi phí mà lọc quá muộn không thể loại bỏ.
8. Bảo vệ HTTP API bằng auth/TLS/network/rate limits, không nhầm giới hạn query của engine với quota theo user/tenant.
9. Vận dụng trên Prometheus Operator/Kubernetes, giữ CPU/RAM/PVC headroom và alert đúng cho tình huống thiếu dữ liệu.
10. Thực hiện lab read-only, runbook phân tầng và checklist production, không tạo tải phá hoại lên hệ thống thật.

**Phạm vi:** các hostnames, metric names, thresholds, số series và thời gian trong ví dụ đều là **giả định lab**, không phải đo production. Các tính năng mới hoặc experimental cần đối chiếu **phiên bản Prometheus/Operator thực đang chạy** trước khi áp dụng.

## 2. Bốn nguồn gây tải và biên bảo vệ cần phân biệt

Sơ đồ luồng:

```mermaid
flowchart LR
    USERS["Grafana / users / query API"] --> GATE["Auth / rate limit / ingress"]
    GATE --> QE["PromQL query engine"]
    QE --> TSDB["TSDB Head / blocks<br/>memory, CPU, disk"]

    EXP["Exporters / /metrics"] --> SCR["Prometheus scrape<br/>target, body, sample, label limits"]
    SCR --> TSDB

    PUSH["Remote Write / OTLP clients"] --> ING["Write receivers / ingest quotas<br/>backend-specific"]
    ING --> TSDB

    RULE["Recording / alerting rules"] --> QE
```

### 2.1. Bảng giới hạn và tác dụng

| Mặt phẳng | Nguồn quá tải | Giới hạn/kiểm soát tiêu biểu | Không giải quyết được |
| --- | --- | --- | --- |
| **Query engine** | Truy vấn nhiều series, dài ngày, subqueries/nhiều người | `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`; query-cost khi hỗ trợ | Không giới hạn ingestion, không phân biệt user/tenant |
| **Query API/response** | Response lớn, gọi quá thường xuyên | API `limit`, `timeout`, reverse proxy/rate limit, time range policy | `limit` không cắt chi phí đánh giá expression từ đầu |
| **Scrape/discovery** | Target xuất quá nhiều samples/bytes/labels; target count tăng | `sample_limit`, `body_size_limit`, label limits, `target_limit`, relabel/allowlist | Không chặn POST OTLP hoặc Remote Write |
| **TSDB/storage** | Active series/churn/WAL/block quá lớn | Cardinality budget, CPU/RAM/PVC, retention và monitoring, instrumentation policy | Retention không phải ingest limit tức thời |
| **Ingress push** | Client gửi OTLP/Remote Write đột biến | Backend receiver quotas, gateway auth/rate limits, tenant policies | `scrape_configs.sample_limit` không có tác dụng với luồng push |
| **Workload scheduling** | Pod OOM, CPU starvation, disk pressure | Kubernetes requests/limits, node/zone, PVC quotas | Không sửa PromQL độc hại hoặc nhãn không kiểm soát |

### 2.2. “Nhiều mẫu” là ba khái niệm khác nhau

1. **Samples per scrape:** số mẫu mà exporter công bố trong *một lần scrape*; chịu `sample_limit` sau metric relabeling.
2. **Samples read/loaded per query:** lượng mẫu query engine phải xử lý từ TSDB; chịu giới hạn query tương ứng.
3. **Samples ingested/second:** tốc độ nhận dữ liệu qua nhiều scrape jobs và/hoặc push writers; ảnh hưởng RAM/WAL/disk và có thể cần chính sách global/tenant khác.

Ví dụ một job có 1.000 targets, mỗi target trả 8.000 samples:

```text
Per-target samples       = 8.000
Number of targets        = 1.000
Samples per scrape cycle ≈ 8.000.000
Interval                 = 30s
Approx. ingest rate      ≈ 266.667 samples/s
```

Nếu `sample_limit: 10000`, **từng target vẫn ở dưới giới hạn** và có thể pass. Giới hạn ấy **không** biến thành quota 10.000 samples cho toàn job hoặc toàn Prometheus. Cần cả `target_limit`, hợp đồng metrics và tài nguyên TSDB.

### 2.3. Thế nào là giới hạn “cứng”?

| Biện pháp | Hành vi khi vượt | Là giới hạn cứng nào? |
| --- | --- | --- |
| `--query.timeout` | Query bị hủy/timeout khi vượt deadline | **Thời gian thực thi query** |
| `--query.max-samples` | Query thất bại nếu phải load quá nhiều mẫu vào bộ nhớ | **Samples in-memory per query** |
| `--query.max-concurrency` | Giới hạn số query engine executions chạy cùng lúc; request khác có thể chờ/bị timeout | **Đồng thời của query engine** |
| API `limit=100` | Trả tối đa 100 series kết quả với vector/matrix | **Output**, không cắt chi phí tính toán đầu vào |
| `sample_limit: 10000` | Cả scrape thất bại nếu samples sau metric relabeling vượt 10000 | **Samples được chấp nhận cho một scrape** |
| `body_size_limit: 10MB` | Scrape thất bại nếu body giải nén vượt giới hạn | **Uncompressed response size** |
| `target_limit` | Vượt số targets sau target relabeling → targets bị đánh dấu failed, không scrape | **Số targets trong scrape pool/job** |
| PVC 100Gi | Filesystem hết dung lượng có thể khiến Prometheus lỗi | **Dung lượng lưu trữ**, không bảo đảm “đủ retention” |

Đặt một giới hạn quá thấp có thể tạo **mất dữ liệu có chủ ý theo policy**. Cần phân biệt sự kiện bảo vệ hệ thống với việc exporter thật sự ngừng hoạt động; cả hai có thể làm `up=0` và khiến alert/dashboard thiếu mẫu.

## 3. Phân loại người dùng và bề mặt tấn công

Một kiến trúc Prometheus thường có nhiều đối tượng tương tác:

- **On-call:** chạy PromQL truy vết sự cố; có thể mở 30 ngày dữ liệu trong Grafana.
- **Dashboard/viewer:** refresh panels tự động, nhiều người mở cùng lúc.
- **Người tạo rules:** thêm recording/alerting rules có query đắt và chạy định kỳ.
- **Nhóm ứng dụng:** vận hành exporters/ServiceMonitor; có thể vô tình tạo nhãn có cardinality cao.
- **Gateway/remote-write/OTLP clients:** gửi dữ liệu liên tục và có thể tăng đột ngột.
- **Người không được cấp quyền:** có thể thử truy cập API nếu Prometheus bị expose công khai.

### 3.1. Nguyên tắc least privilege cho cả query và scrape

Prometheus server OSS truyền thống không cung cấp một lớp **multi-tenancy authorization/quotas theo user** đầy đủ như một query frontend chuyên dụng. Các giới hạn query ở engine chủ yếu áp dụng cho **mọi query của server**, không tự phân chia quota 20 concurrent queries cho mỗi team.

Do đó:

- Bảo vệ HTTP API bằng TLS, authentication và network policies/gateway.
- Chỉ người/service accounts cần thiết mới được query hoặc thay đổi rules.
- Dùng recording rules/data source read scopes hoặc query frontends chuyên biệt khi muốn nhiều tenants có budgets khác nhau.
- Giới hạn ServiceMonitor/targets mà các teams có thể thêm vào Prometheus chung; review các nhãn không ổn định.
- Không bật Admin API, lifecycle API hoặc write receivers khi không có use case và auth thích hợp.

### 3.2. Sự cố vô tình là threat scenario thực tế

Một dashboard Grafana đặt:

```text
Time range: 90 days
Refresh: 5s
Panels: 20
Users simultaneously opening: 50
```

Ở trường hợp xấu, có thể xuất hiện hàng trăm requests đồng thời/chờ xử lý. Các requests có thể được chia/batch/cache bởi Grafana, nhưng **không nên dựa vào giả định có cache hoàn hảo** để bỏ server-side limits.

Nhu cầu là **availability cho monitoring**: phải giữ query engine đủ tài nguyên để những truy vấn sự cố và recording/alerting rules quan trọng không bị tranh CPU/RAM bởi hoạt động khám phá dữ liệu tự phát.

### 3.3. Không tự đánh giá “query nhạy cảm” chỉ bằng độ dài chuỗi

```promql
sum(rate(http_requests_total{job="checkout-api"}[5m]))
```

có thể rất rẻ nếu chỉ có 20 series. Trong khi:

```promql
count({__name__=~".+"})
```

có thể phải mở số lượng series rất lớn, dù chuỗi expression ngắn. Hiệu ứng còn tùy label matchers, TSDB index, time range, range-vector windows, sample types và các query operators.

Không đo cost query theo số ký tự, không dùng regex string length như firewall đáng tin. Cần **giới hạn engine + đo runtime thực tế + scope query**.

## 4. Ba giới hạn cốt lõi của PromQL query engine

Prometheus có các flags cho thời gian, đồng thời và bộ nhớ của query engine. Chúng là **lớp bảo vệ ở server**, không chỉ cấu hình ở Grafana.

### 4.1. `--query.timeout` — giới hạn thời gian thực thi

```text
--query.timeout=30s
```

Query bị hủy khi hết deadline. Bản Prometheus hiện hành công bố mặc định `2m` cho flag này, nhưng không mặc định áp dụng con số ấy cho mọi server/managed backend — hãy đọc `/api/v1/status/flags`.

**Giới hạn:** timeout là **thời gian**, không bảo đảm query dùng ít RAM trong 29 giây trước khi bị hủy. Một truy vấn có thể tăng bộ nhớ hoặc CPU nhanh hơn nhiều trước deadline.

Thời gian quá thấp có thể làm thất bại những dashboards, recording rules và alerting rules hợp lệ. Phải đo query duration của workload quan trọng trước khi giảm.

### 4.2. `--query.max-concurrency` — số query thực thi đồng thời

```text
--query.max-concurrency=8
```

Giới hạn số **PromQL queries được engine thực thi đồng thời**. Bản Prometheus hiện hành công bố mặc định `20`; giá trị chạy thật có thể khác.

Khi nhiều requests đến cùng lúc, số queries hoạt động bị giới hạn; những requests khác có thể chờ đến lượt, hết thời gian hoặc bị hủy. Đây không phải “8 queries mỗi user” và cũng không phải “8 HTTP connections” — cần phân biệt với `--web.max-connections` (giới hạn các connections HTTP đồng thời).

Nếu quá cao: nhiều queries đồng thời cạnh tranh CPU/RAM/TSDB, có thể OOM. Nếu quá thấp: dashboard/query queue dài, người trực thấy timeout ngay cả khi mỗi query riêng khá rẻ.

### 4.3. `--query.max-samples` — số samples query có thể load vào bộ nhớ

```text
--query.max-samples=1000000
```

Đây là một ngưỡng **trên một query**, liên quan đến **số samples mà query engine cần load vào bộ nhớ**, không phải:

- Tổng active time series trong TSDB.
- Tổng samples đã ingest trong ngày.
- Tổng samples mỗi exporter.
- Số series cuối cùng PromQL trả về.
- Quota theo tenant/user.

Bản Prometheus hiện hành công bố mặc định `50.000.000` mẫu cho `--query.max-samples`, nhưng **1.000.000 trong ví dụ là mức thử nghiệm bảo thủ để minh họa**, không phải khuyến nghị production.

Nếu query vượt giới hạn, query **thất bại**; Prometheus không tự trả 1.000.000 mẫu đầu rồi coi đó là kết quả đầy đủ. Đặc biệt, một query cuối cùng trả một giá trị scalar nhưng đọc nhiều samples đầu vào vẫn có thể vượt giới hạn.

### 4.4. Ví dụ flags chạy Prometheus ở sandbox

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.timeout=30s \
  --query.max-concurrency=8 \
  --query.max-samples=1000000
```

**Không chạy lệnh này trên một data path đã có Prometheus process khác đang sử dụng**; local TSDB không dành cho hai writers cùng ghi. Đây là ví dụ các flags, chưa có listen/auth/storage/capacity cho production.

Ở môi trường Kubernetes/Prometheus Operator, cần đưa những flags được hỗ trợ vào **nguồn cấu hình quản trị của Operator/Helm** tương ứng, không sửa container args trực tiếp trên StatefulSet rồi mong thay đổi tồn tại sau reconciliation.

### 4.5. Đọc giá trị đang chạy thay vì nhìn manifest tưởng tượng

Prometheus HTTP API (nếu bạn được cấp quyền đọc):

```http
GET /api/v1/status/flags
```

Ví dụ kiểm tra hạn chế trong lab:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      "query.timeout": .["query.timeout"],
      "query.max-concurrency": .["query.max-concurrency"],
      "query.max-samples": .["query.max-samples"],
      "web.max-connections": .["web.max-connections"]
    }'
```

Nếu backend/proxy không expose endpoint, nhờ owner kiểm tra flags/config trong môi trường được phép. **Đừng bật public HTTP API** để tiện kiểm tra.

### 4.6. Một giới hạn query không thay thế hai giới hạn còn lại

| Tình huống | `timeout` | `max-concurrency` | `max-samples` |
| --- | --- | --- | --- |
| Một truy vấn rất dài nhưng ít series | **Hữu ích** | Ít tác dụng | Có thể không chạm |
| 50 truy vấn trung bình cùng lúc | Không ngăn khối lượng request | **Hữu ích** | Giới hạn từng truy vấn |
| Một truy vấn đọc hàng triệu samples tức thời | Có thể hủy muộn | Không đủ | **Hữu ích** |
| Endpoint exporter xuất 1 triệu samples | Không áp dụng | Không áp dụng | Không áp dụng |
| Grafana trả 10 series nhưng tính từ 200.000 series | Có ích | Có ích | Có thể chặn dù output nhỏ |

Đặt cả ba theo **capacity** thực tế và chính sách ưu tiên queries. Một giới hạn quá nhỏ có thể làm gián đoạn rule evaluation; một giới hạn quá cao có thể bỏ mặc memory trước khi timeout.

## 5. Experimental query-cost: giới hạn số series/samples đọc, không chỉ samples đang nằm trong RAM

Tài liệu Prometheus hiện hành giới thiệu tính năng **experimental**:

```text
--enable-feature=query-cost
```

Khi bật, Prometheus có **query cost estimation** và các giới hạn có thể reload trong phần `global:` của `prometheus.yml`. Đừng mặc định tính năng này đã khả dụng hoặc đang bật trên server cũ/managed backend.

### 5.1. Ba giới hạn cost trong `global:`

Ví dụ **chỉ dành cho thử nghiệm**:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

  # Có tác dụng khi --enable-feature=query-cost đã bật.
  query_max_series: 200000
  query_max_samples_read: 10000000
  query_max_duration: 25s
```

Ý nghĩa:

| Cấu hình | Ý nghĩa | Khác với |
| --- | --- | --- |
| `query_max_series` | Số series một query được phép **load/chạm** trước khi bị reject theo cơ chế query-cost | Không phải số series trả về qua API `limit` |
| `query_max_samples_read` | Số samples một query được phép **đọc từ dữ liệu đầu vào** | Không đồng nhất với `--query.max-samples` (memory accounting) |
| `query_max_duration` | Giới hạn wall-clock duration một query khi feature bật; có thể ghi đè hiệu lực của `--query.timeout` | Không phải timeout của một exporter scrape |

Giá trị 0 của các limit về series/samples-read là không đặt trần; `query_max_duration: 0s` dùng fallback về `--query.timeout`. **Các key này không có hiệu lực khi chưa bật `query-cost`**. Do là experimental, schema và hành vi có thể thay đổi trong bản mới.

### 5.2. Khi nào query bị chặn?

Prometheus tài liệu hóa:

- Engine **từ chối trong lúc thực thi** khi số series/samples thực tế vượt mức, không chỉ dựa trên ước lượng trước chạy.
- Query error do cost limit thường có HTTP `422`, `errorType="cost_limit"`.
- Query hết thời gian thường có `timeout` với HTTP `503` (một số đường tải series có thể trả lỗi execution/context deadline ở HTTP `422`).
- Với `query_max_duration`, deadline áp dụng cho **mọi query do engine đánh giá**, kể cả recording/alerting rules, khi feature đang bật.

**Không coi ước lượng cost là một lớp firewall đảm bảo từ chối query.** Estimate có thể cao/thấp hơn thực tế và chỉ mang tính thông tin. **Giới hạn runtime mới thực thi việc chặn**.

### 5.3. Query-cost API ước lượng trước thực thi

Khi feature được bật:

```http
GET /api/v1/query_cost
GET /api/v1/query_range_cost
```

Ví dụ **truy vấn có scope nhỏ**:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="checkout-api"}'
```

Kết quả mô phỏng:

```json
{
  "status": "success",
  "data": {
    "estimate": {
      "seriesTouched": 24,
      "samplesRead": 24
    }
  }
}
```

Kết quả thật phụ thuộc dataset. Tính năng ước lượng cũng cần enumerate index entries và lấy mẫu dữ liệu chunks: **ước lượng có chi phí**, chiếm query-concurrency slot và chịu deadline. Không chạy hàng nghìn cost estimates như một cách “an toàn tuyệt đối” thay cho rate limiting.

### 5.4. API per-request có thể tự thắt ngưỡng, không được nới ngưỡng operator

Khi bật feature và có server-side ceiling:

```http
GET /api/v1/query?query=...&max_series=1000&max_samples_read=50000&max_query_duration=5s
```

Client có thể yêu cầu **nhỏ hơn** mức ceiling server đã cấu hình; nếu yêu cầu lớn hơn, API có thể reject `400 bad_data` thay vì âm thầm nới hoặc clamp. Các tham số đó **không hoạt động** nếu `query-cost` chưa bật.

Phân biệt với query API `timeout`: timeout do client gửi cũng không thể vượt effective server-side timeout, nhưng behavior khi lớn hơn ceiling là bị cap theo tài liệu, không hoàn toàn giống ba tham số cost ở trên.

### 5.5. Thống kê và metrics bị reject

Khi có query-cost:

```promql
sum by (reason) (
  rate(prometheus_engine_query_rejected_total[5m])
)
```

Các reason theo tài liệu gồm `max_series`, `max_samples_read` và `max_duration`. Metric này **chỉ xuất khi feature tương ứng được bật**; nếu vector rỗng trên server không bật feature, không suy “query cost rejects = 0”.

Các distribution metrics như `prometheus_engine_query_series_touched` và `prometheus_engine_query_samples_read` cũng giúp xem thực tế workload. Trên API có `stats=true`/`stats=all` và `cost=true` khi hỗ trợ; **thống kê không phải hard cap**.

### 5.6. Recording rules vẫn là queries

Một recording rule:

```promql
sum by (cluster, service) (
  rate(http_requests_total[5m])
)
```

được chạy theo interval và có thể bị giới hạn query cost/timeout tương tự queries thủ công. Nếu đặt ceiling quá thấp:

- Rule evaluation có thể thất bại.
- Recording rule series mới không được ghi ở lần evaluation ấy.
- Alert dựa trên rule có thể mất dữ liệu hoặc phản ứng trễ.
- Việc bảo vệ engine có thể **giảm khả năng phát hiện sự cố** nếu không nghiệm thu đúng.

Trước khi bật limits mới, kiểm thử **các rule groups quan trọng**, không chỉ một query ví dụ nhẹ.

## 6. HTTP query API: time range, step, timeout và giới hạn output

Prometheus cung cấp:

```http
GET /api/v1/query
GET /api/v1/query_range
```

`/query` đánh giá expression tại một mốc thời gian. `/query_range` đánh giá expression tại nhiều mốc cách nhau bởi `step`; vì vậy phạm vi thời gian và resolution có thể làm tăng số phép đánh giá.

### 6.1. Một phép tính ngân sách trước khi chạy `query_range`

Số mốc đánh giá gần đúng (khi start/end/step hợp lệ):

```text
N ≈ floor((end - start) / step) + 1
```

Ví dụ:

| Khoảng thời gian | Step | Số mốc xấp xỉ |
| --- | --- | ---: |
| 1 giờ | 60s | 61 |
| 24 giờ | 60s | 1.441 |
| 7 ngày | 30s | 20.161 |
| 30 ngày | 15s | 172.801 |

Nếu mỗi mốc trả 1.000 series, truy vấn 30 ngày/15 giây **có thể** tạo tới khoảng `172.801.000` điểm kết quả (trong kịch bản series luôn có mẫu), chưa kể nhiều series có thể không xuất hiện ở mọi mốc.

**Quan trọng:** số mốc × series không đo chính xác CPU/IO vì query engine có cơ chế tối ưu/lặp dữ liệu, range-vector windows có thể chồng lặp và histogram samples có kích cỡ khác nhau. Đây chỉ là **ước lượng quy mô kết quả và cảnh báo sơ bộ**, không phải query-cost estimator.

### 6.2. Ví dụ query_range có phạm vi hữu hạn

Giả sử endpoint lab có metrics từ khoảng thời gian minh họa:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout-api"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=10s' \
  --data-urlencode 'limit=10'
```

Đây là **read-only API request** với time window cố định để minh họa. Khi thực hành ở ngày khác, chọn mốc có dữ liệu thực và được phép xem; nếu sample không tồn tại thời gian ấy, kết quả rỗng là bình thường.

### 6.3. API `timeout` chỉ có thể thắt giới hạn server

Nếu `--query.timeout=30s`, client gửi `timeout=10s` có thể dừng sớm hơn; gửi `timeout=5m` **không được nâng** trần server lên 5 phút. Với `query-cost` feature và `query_max_duration` khác 0, effective server ceiling có thể do giá trị mới quyết định.

Timeout query **không kiểm soát** request scrape mất bao lâu (đó là `scrape_timeout`), cũng không giới hạn time range mà người dùng *được phép yêu cầu* (cần policy riêng ở gateway/Grafana/backend nếu có).

### 6.4. API `limit` chỉ giới hạn số series trả về

```http
GET /api/v1/query_range?...&limit=10
```

`limit=10` tối đa hóa? **Không**. Nó **cắt bớt số series trả ra**, không khiến Prometheus chỉ đọc 10 series đầu vào trong một expression `sum/topk/regex`. Với instant query, nó không ảnh hưởng scalar/string results.

Một truy vấn:

```promql
topk(
  5,
  sum by (route) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )
)
```

có thể trả chỉ 5 routes nhưng vẫn phải tìm và tính rate của **mọi series được selector chọn**. API `limit=5` càng không biến phép tính thành truy vấn năm series.

### 6.5. Query statistics là bằng chứng, không phải firewall

Trên phiên bản API hỗ trợ, `stats=true`/`stats=all` giúp đo samples read/timings và có thể cả peak memory samples, series touched. Khi dùng `query-cost`, `cost=true` trả estimate so với cost thực, nhưng estimate **không được dùng để tự từ chối query**.

Ví dụ:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'stats=true'
```

Chỉ phân tích expression có scope nhỏ trong lab. Một API trả thống kê **sau khi thực thi** không phải công cụ để cho phép người dùng tùy ý mở rộng query trên TSDB production.

### 6.6. Metadata endpoints cũng cần chính sách truy cập

Các endpoints:

```http
GET /api/v1/series
GET /api/v1/labels
GET /api/v1/label/<label_name>/values
```

có thể duyệt metadata/chỉ mục của số lượng lớn series, ngay cả khi người dùng không gửi một expression PromQL nặng. Một số API hỗ trợ `match[]`, thời gian và `limit` để thu hẹp kết quả; vẫn cần authentication/rate limiting/timeouts thích hợp ở mạng hoặc query layer.

Đừng giả định `--query.max-samples` là quota tuyệt đối cho **mọi HTTP endpoint**. Nó có phạm vi query engine cụ thể; metadata API và các đường ingress/read khác cần review riêng.

## 7. Nhận diện PromQL đắt và viết biểu thức tiết kiệm hơn

Không có blacklist cú pháp nào phân biệt hoàn hảo “query tốt/xấu”. Chi phí phụ thuộc dataset, selectors, số series, số bước đánh giá, kích thước range, histograms, joins và cache.

### 7.1. Selector quá rộng

Mẫu **không chạy trực tiếp trên production TSDB lớn**:

```promql
count({__name__=~".+"})
```

Nó có thể match rất nhiều metrics. Dạng có scope hợp lý hơn:

```promql
count(
  http_requests_total{
    cluster="test-east",
    namespace="checkout",
    job="checkout-api"
  }
)
```

Đây chỉ là ví dụ để minh họa **lọc ngay trong vector selector**. Nếu nhãn `cluster/namespace` không có thật, phải chọn labels đúng từ dataset; selector chặt nhưng sai sẽ trả rỗng.

### 7.2. Range vector quá dài trên metric cardinality cao

Ví dụ cần rất thận trọng:

```promql
sum(
  rate(container_cpu_usage_seconds_total[30d])
)
```

Thay vì phân tích gần hiện tại với:

```promql
sum by (cluster, namespace) (
  rate(container_cpu_usage_seconds_total{
    cluster="test-east",
    namespace="checkout",
    container!="",
    container!="POD"
  }[5m])
)
```

Trường hợp cần trend 30 ngày, không có nghĩa chỉ thay `30d` bằng `5m` sẽ đáp ứng câu hỏi lịch sử. Thay vào đó:

- Lấy rate cửa sổ 5m ở từng step của query_range với step hợp lý.
- Dùng recording rules/downsampled metrics ở backend nếu cần.
- Chọn cluster/namespace/service thực sự cần xem.
- Giới hạn time range/step theo policy và test cost.

**Không dùng recording rule preaggregation nếu làm mất những labels cần điều tra forensic**; có thể cần giữ dữ liệu raw ở nguồn/backend phù hợp.

### 7.3. Regex và nhãn có nhiều giá trị

```promql
http_requests_total{route=~".*"}
```

có thể bao phủ mọi route, nhưng regex không tự “chậm” nếu tập match nhỏ. Rủi ro là **bộ nhãn có nhiều giá trị** và selector không đủ giới hạn. Hữu ích hơn:

```promql
http_requests_total{
  job="checkout-api",
  method="POST",
  route=~"/checkout/.*"
}
```

Vẫn phải kiểm tra `route` là **route template**, không phải raw URL chứa user/order IDs. Nếu exporter phát nhãn path động, sửa instrumentation tại nguồn để ngăn series tăng, không chỉ viết một regex khác.

### 7.4. Join không có khóa rõ hoặc high cardinality many-to-many

Một query join HTTP request per route với CPU per pod có thể bị trùng keys hoặc fan-out lớn:

```promql
http_requests_total * on (instance) group_left (pod) container_cpu_usage_seconds_total
```

Biểu thức trên có thể **sai về semantics** vì `instance` ở app là HTTP endpoint còn `instance` ở cAdvisor là kubelet, đồng thời hai vế là raw counters với các labels khác nhau. Không phải cứ thêm `group_left` là Prometheus ghép đúng.

Phương án phân tích theo service:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="test-east",namespace="checkout",service="checkout-api"
  }[5m])
)
```

và CPU service-level recording rule:

```promql
service:cpu_usage_cores:rate5m{
  cluster="test-east",namespace="checkout",service="checkout-api"
}
```

Đặt cạnh nhau có thể đủ, hoặc join sau khi bảo đảm **mỗi bên một series trên `cluster/namespace/service`**. Chuẩn hóa labels ở nguồn làm giảm cả query cost và rủi ro số liệu sai.

### 7.5. `topk()`/`sum()` làm nhỏ output, không phải nhỏ input

```promql
topk(10, sum by (pod) (rate(container_cpu_usage_seconds_total[5m])))
```

vẫn cần xử lý CPU rate của các series match trước khi biết Pod nào nằm trong top 10. Vì vậy:

1. Thêm selector `cluster/namespace/job` từ đầu.
2. Giữ cửa sổ rate phù hợp.
3. Đưa các aggregates lặp lại thành recording rules có owner và budget.
4. Có engine limits ngay cả khi output có 10 series.

### 7.6. Subqueries và nested range functions

Ví dụ:

```promql
max_over_time(
  sum by (service) (
    rate(http_requests_total{job="checkout-api"}[5m])
  )[30d:15s]
)
```

Một subquery có resolution `15s` trên 30 ngày tạo rất nhiều evaluation steps. Kết quả cuối có thể chỉ một số ít series, nhưng cost trong quá trình đánh giá vẫn cao.

Để trả lời “max QPS trong 30 ngày”, hãy cân nhắc precompute recording rule `service:http_requests:rate5m` mỗi 1–5 phút rồi dùng:

```promql
max_over_time(
  service:http_requests:rate5m{service="checkout-api"}[30d]
)
```

**Đánh đổi:** kết quả phản ánh độ phân giải/giá trị đã ghi theo rule, có thể không bằng max của mọi cửa sổ 15 giây; cần công bố semantics thay vì nói “tối ưu không đổi kết quả”.

### 7.7. Histograms, bucket labels và query cost

Một classic histogram với 20 finite buckets tạo khoảng 22 time series cho mỗi tổ hợp labels (bucket, sum, count). Query:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      job="checkout-api",
      cluster="test-east"
    }[5m])
  )
)
```

có thể đọc hàng chục lần số series so với một counter cùng labels. Giảm cardinality **từ instrumentation** bằng ít routes/status combinations có ý nghĩa, hoặc chọn native histogram khi toàn pipeline/version hỗ trợ và đã benchmark. Không xóa `le` trước `histogram_quantile` khi dùng classic histogram.

### 7.8. Tối ưu query là đo đúng công việc

Đối với mỗi query quan trọng, ghi:

| Thuộc tính | Ví dụ |
| --- | --- |
| Câu hỏi vận hành | “5xx ratio Checkout 15 phút gần nhất” |
| Scope | `cluster=test-east,namespace=checkout,job=checkout-api` |
| Query type | Instant hay range |
| Range/step | 15m / 30s |
| Expected output | Một series per service |
| Est. input cardinality | Số series trước aggregation |
| Measured duration | API stats/engine metric |
| Cost/limit | Samples loaded/read; timeout; rejection reason |
| Người chịu trách nhiệm | Service/platform owner |

Đừng so một query chạy trên tập 10 series của sandbox với chi phí production có vài triệu series rồi kết luận limit 1 triệu samples là đủ.

## 8. Dashboard, recording rules và alerting cần quota riêng về nghiệp vụ

### 8.1. Grafana refresh không tự bị “giới hạn an toàn” bởi max data points

Grafana có thể điều chỉnh interval/step theo max data points/min interval. Những settings này **giảm lượng điểm kết quả** hoặc độ phân giải query theo UI, nhưng không thay server-side CPU/RAM guardrails. Một query quét nhiều series trước aggregation vẫn có thể đắt.

Thực hành:

- Giới hạn dashboard default time range về use case thông thường.
- Không đặt refresh 1–5 giây cho hàng chục panels nếu scrape interval 30 giây và use case không cần.
- Tránh mỗi panel lặp lại một biểu thức heavy subquery; cân nhắc recording rule dùng chung.
- Giữ queries scoped theo cluster/service/tenant, không mở toàn bộ khi dashboard variable “All”.
- Cấu hình reverse proxy/ingress rate limiting nếu nhiều user/bots có thể gửi API requests.

### 8.2. Recording rules giảm lặp query nhưng thêm tải định kỳ

Một recording rule:

```yaml
groups:
  - name: checkout-resource-budget
    interval: 60s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, namespace, service) (
            rate(http_requests_total{
              job="checkout-api",
              cluster="test-east"
            }[5m])
          )
```

Dashboard query:

```promql
service:http_requests:rate5m{
  cluster="test-east",
  namespace="checkout",
  service="checkout-api"
}
```

thường nhẹ hơn tính lại toàn bộ raw series ở mỗi panel. Nhưng:

- Rule evaluation vẫn đọc raw data **mỗi 60 giây**.
- Kết quả ghi thêm series/TSDB storage.
- Nếu rule fail do query limits, dashboard có thể stale/empty.
- Nếu rule output bỏ những labels khác biệt giữa clusters/services, số liệu có thể bị gộp sai.
- Rule interval 60 giây làm dữ liệu có thêm độ trễ trước khi dashboard refresh.

**Nên:** xây rule có ownership, expected series count, query budget, test sai số/time freshness và alert fail riêng. **Không nên:** tạo một rule cho mọi dashboard một cách vô hạn.

### 8.3. Alerting là workload độ ưu tiên cao

Giả sử Prometheus đang xử lý 20 dashboard queries và đồng thời đánh giá rules 30 giây một lần. Nếu query engine/CPU/RAM đã bão hòa, rule evaluations có thể bị chậm/miss hoặc thất bại vì cost/time limits.

Tăng limits mù quáng có thể làm server OOM; giảm limits mù quáng có thể làm alert P0 mất. Cần:

1. Đo query cost/rule evaluation duration ở baseline.
2. Tách workloads hoặc dành tài nguyên/instance cho critical alerting khi quy mô yêu cầu.
3. Hạn chế dashboard workloads ở gateway/queries và dùng recording rules cho tính toán lặp.
4. Có alert riêng cho rule evaluation failures/missed iterations.
5. Test alert failure mode khi query limits được siết.

### 8.4. Không dùng alert phụ thuộc dữ liệu dễ mất làm cổng bắt buộc

Nếu một exporter bị `sample_limit` đánh fail, những metrics của nó trở nên missing/stale. Một alert kiểu:

```promql
(app_error_ratio > 0.05)
and on (cluster, service)
(external_cpu_pressure > 0.8)
```

có thể rỗng khi `external_cpu_pressure` không còn dữ liệu, **che giấu lỗi 5xx thực sự**. Bảo vệ tài nguyên là quan trọng nhưng cần alert **ứng dụng độc lập**, cộng alert riêng cho missing scrape/metrics, và context alerts chỉ ở lớp bổ sung.

## 9. Giới hạn scrape: chặn exporter xuất quá nhiều mẫu hoặc metadata bất thường

Prometheus hỗ trợ limits tại `global:` (mặc định cho các jobs) và/hoặc trong **từng `scrape_config`**. Việc thiết kế phải dựa trên footprint bình thường của exporters và ngân sách headroom, không đặt một số cứng tùy hứng cho mọi job.

### 9.1. Cấu hình giới hạn ở cấp job

Ví dụ cho **job thử nghiệm Checkout**:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s

    sample_limit: 10000
    body_size_limit: 10MB
    label_limit: 40
    label_name_length_limit: 200
    label_value_length_limit: 1024
    target_limit: 50
    keep_dropped_targets: 100

    static_configs:
      - targets:
          - checkout-a.internal.example.org:8080
          - checkout-b.internal.example.org:8080
```

Các hostnames là giả định, `sample_limit=10000` và các ngưỡng là **ví dụ minh họa**, chưa được benchmark cho môi trường thật. `body_size_limit` và `target_limit` được tài liệu Prometheus hiện hành mô tả là những tính năng **experimental**, phải kiểm tra version/config cụ thể. Không bật scrape tới target bên ngoài policy.

### 9.2. `sample_limit` — “vượt thì toàn bộ scrape fail”

Theo tài liệu Prometheus:

```yaml
sample_limit: 10000
```

giới hạn số **samples sau `metric_relabel_configs`** có thể được chấp nhận trong **một lần scrape của một target**.

| Samples từ exporter | Samples sau metric relabeling | Limit | Kết quả |
| ---: | ---: | ---: | --- |
| 5.000 | 5.000 | 10.000 | Scrape không bị từ chối vì sample limit |
| 15.000 | 8.000 | 10.000 | Scrape không bị từ chối vì sample limit |
| 20.000 | 12.000 | 10.000 | **Cả scrape thất bại** |
| 10.001 | 10.001 | 10.000 | **Cả scrape thất bại** |

**Nó không chọn “10.000 samples đầu tiên”** và cũng không phải 10.000 samples trên toàn job. Việc một target vượt limit có thể làm `up=0` cho target đó, dù HTTP endpoint vẫn trả thành công; cần phân biệt “số mẫu không hợp policy” với “dịch vụ ứng dụng đã chết”.

Khi fail, các series bị thiếu ở lần scrape có thể trở nên stale theo semantics Prometheus. Không tự biến missing thành 0 và không coi `up=0` là chứng cứ root cause chỉ có thể là exporter down.

### 9.3. `body_size_limit` — giới hạn body sau giải nén

```yaml
body_size_limit: 10MB
```

Nếu uncompressed response body vượt ngưỡng, scrape bị đánh fail. Đơn vị `MB` theo parser của Prometheus size field; phân biệt **byte size** với số mẫu và không suy response nén 1MB sẽ có uncompressed body nhỏ hơn 10MB.

Biện pháp này hữu ích trước các exporters trả exposition rất lớn, đặc biệt khi gzip compression che giấu dung lượng payload khi truyền.

**Giới hạn:** `body_size_limit` không giảm chi phí do exporter phải tính toán hàng triệu labels trước khi gửi, và không giải quyết cardinality nguồn; cần tối ưu instrumentation/exporter cùng lúc. Với cấu hình/protocol/version khác nhau, cơ chế kiểm tra body limit cần được đo bằng test thực tế.

### 9.4. `label_limit` — số lượng labels trên một sample

```yaml
label_limit: 40
```

Nếu một sample sau metric relabeling có **nhiều hơn 40 labels**, scrape thất bại. Nó không trực tiếp giới hạn **số giá trị khác nhau** của từng label, nên chưa phải cardinality quota.

Ví dụ có 10 labels nhưng `user_id` nhận 1.000.000 giá trị thì `label_limit: 40` **không giúp ngăn** số series bùng nổ. Cần sửa instrumentation/giới hạn label values ở cấp nghiệp vụ.

### 9.5. Giới hạn độ dài tên và giá trị nhãn

```yaml
label_name_length_limit: 200
label_value_length_limit: 1024
```

Hai giới hạn tính **bytes theo UTF-8**, không phải số ký tự Unicode. Nếu bất kỳ sample nào sau metric relabeling chứa một label name/value vượt ngưỡng, scrape thất bại.

Mục đích:

- Ngăn response có tên/giá trị nhãn rất dài tiêu tốn RAM/index.
- Hạn chế một số lỗi instrumentation như nhét raw JSON, URL/thông báo lỗi dài vào label.
- Bảo vệ parser/TSDB ở mức đơn vị sample.

Nhưng một nhãn có **giá trị ngắn mà độc nhất mỗi request** (ví dụ `request_id="a1", "a2", ...`) vẫn có thể tạo hàng triệu series. Không thay thế cardinality policy.

### 9.6. `target_limit` — giới hạn quy mô discovery/scrape pool

```yaml
target_limit: 50
```

Đây là ngưỡng **số unique targets sau target relabeling của một scrape config**. Khi vượt, Prometheus đánh dấu targets không được scrape thành failed theo policy, chứ không đảm bảo sẽ âm thầm chọn 50 targets “tốt nhất”.

Tác dụng là bảo vệ hệ thống khi service discovery bị cấu hình quá rộng, chẳng hạn một ServiceMonitor bất ngờ chọn Pods của 100 namespaces thay vì chỉ 1 namespace.

Đừng coi `target_limit` như autoscaling mechanism hoặc load balancer để round-robin 50 targets mỗi lần.

### 9.7. `keep_dropped_targets` — một giới hạn *khác*

```yaml
keep_dropped_targets: 100
```

Giới hạn số targets bị **target relabeling drop** mà Prometheus **giữ lại trong bộ nhớ** để xem/diagnostics. Nó **không** phải số targets được phép scrape, không thay thế `target_limit` và không làm exporter trả ít mẫu hơn.

Giá trị 0 trong nhiều scrape limits có nghĩa là **không đặt giới hạn**; không dùng 0 với mục tiêu “cấm mọi targets/samples” nếu semantics tài liệu là 0 = unlimited.

### 9.8. Bảng tóm tắt vị trí áp dụng

| Field | Đo/giới hạn gì? | Áp dụng khi nào? | Nếu vượt? |
| --- | --- | --- | --- |
| `sample_limit` | Số samples per scrape | **Sau metric relabeling** | Cả scrape fail |
| `body_size_limit` | Bytes body đã giải nén | Khi đọc response scrape | Scrape fail |
| `label_limit` | Số labels trên sample | Sau metric relabeling | Cả scrape fail |
| `label_name_length_limit` | Bytes mỗi label name | Sau metric relabeling | Cả scrape fail |
| `label_value_length_limit` | Bytes mỗi label value | Sau metric relabeling | Cả scrape fail |
| `target_limit` | Unique targets trong scrape pool | Sau **target relabeling** | Targets bị failed/không scrape |
| `keep_dropped_targets` | Targets dropped được giữ để quan sát | Sau target relabeling | Giảm số dropped targets lưu metadata |
| `scrape_timeout` | Thời gian HTTP scrape | Trong lúc scrape target | Scrape fail khi timeout |

## 10. Target relabeling, metric relabeling và thứ tự bảo vệ

Một pipeline scrape:

```mermaid
flowchart TD
    D["Service discovery / static targets"] --> T["Target relabeling<br/>keep/drop/labels"]
    T --> TL{"target_limit<br/>và target selection"}
    TL -->|Target được phép| GET["HTTP GET /metrics<br/>scrape_timeout, body_size_limit"]
    GET --> PARSE["Parse/OpenMetrics samples"]
    PARSE --> MR["metric_relabel_configs<br/>drop/keep/map"]
    MR --> LIM["sample_limit, label limits<br/>sau metric relabel"]
    LIM -->|PASS| TSDB["Append samples vào TSDB"]
    LIM -->|FAIL| FAIL["Scrape thất bại<br/>target up=0"]
```

Sơ đồ chỉ biểu diễn **thứ tự khái niệm** và điểm áp dụng limits, không phải từng nhánh internal code của mọi phiên bản. Điều quan trọng: **lọc một target trước HTTP** khác với **lọc metric sau khi đã nhận response**.

### 10.1. Lọc targets trước khi gửi scrape request

Ví dụ service discovery có nhãn `namespace`:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: checkout
    action: keep
```

Chỉ hoạt động trong một job có **Kubernetes service discovery** thực sinh nhãn `__meta_kubernetes_namespace`; không dùng đoạn này cho `static_configs` vì nhãn meta đó có thể không tồn tại. Khi drop sớm, Prometheus không scrape các targets ngoài namespace, tiết kiệm HTTP/network/parser/TSDB.

Tương tự, trên Prometheus Operator, cần dùng selectors và scope namespace thích hợp ở ServiceMonitor/PodMonitor **trước** khi job được tạo; đừng tạo 1.000 targets rồi trông chờ `metric_relabel_configs` cứu tất cả.

### 10.2. Lọc metrics sau khi tải exposition

Ví dụ exporter có một nhóm metrics debug không cần ingest:

```yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: 'debug_.*'
    action: drop
```

Nó có thể giảm **số samples được append** và giúp đi dưới `sample_limit` **sau relabel**. Nhưng Prometheus vẫn phải gửi request, nhận body, giải mã/parse những samples trước bước metric relabeling.

Nếu một exporter trả 200 MB exposition rồi bạn drop 99% metrics:

- TSDB có thể ít samples hơn.
- **Network, exporter CPU và một phần parser/allocations vẫn đắt**.
- `body_size_limit` có thể làm scrape fail **trước khi drop metrics**.

Giải pháp gốc thường là **tắt metrics debug/instrumentation có nhãn động tại exporter** hoặc chia endpoint theo scope được hỗ trợ.

### 10.3. `labeldrop` có thể tạo collisions

Một mẫu:

```text
http_requests_total{service="checkout",instance="pod-a",route="/pay"} 100
http_requests_total{service="checkout",instance="pod-b",route="/pay"} 200
```

Nếu loại `instance` trước ingest:

```yaml
metric_relabel_configs:
  - regex: instance
    action: labeldrop
```

cả hai nguồn có thể trở thành **cùng một metric name + label set**, tạo duplicate/out-of-order samples hoặc kết quả aggregate không còn đúng. **Không drop nhãn định danh** chỉ để giảm cardinality khi nhiều targets thật sự độc lập.

Nên giữ instance identity và aggregate **khi query**:

```promql
sum by (service, route) (
  rate(http_requests_total{service="checkout"}[5m])
)
```

Phương án khác là preaggregate tại nguồn với ownership/rules đúng, nhưng không được xóa identity raw tùy tiện.

### 10.4. `up` và metrics scrape được Prometheus sinh

Metrics như `up`, `scrape_duration_seconds` và `scrape_samples_scraped` là metrics **Prometheus tự tạo về quá trình scrape**, không phải raw samples exporter trả về. `metric_relabel_configs` hoạt động với samples từ exposition, **không phải bộ lọc đáng tin để xóa `up` hoặc các self-scrape metrics này**.

Điều đó rất hữu ích trong runbook: exporter có thể bị `sample_limit` fail, nhưng bạn vẫn có target health/scrape telemetry để điều tra nguyên nhân.

### 10.5. Chọn limit dựa trên baseline và headroom

Giả sử exporter trả ổn định 6.000–7.000 samples, đỉnh hợp lệ sau rollout 8.200. Ngưỡng 10.000 có thể cho headroom ban đầu, nhưng:

- Một đợt tăng hợp lệ lên 11.000 khiến scrape fail, mất dữ liệu.
- Một lỗi dynamic label bùng nổ từ 7.000 lên 900.000 phải được chặn và sửa.
- Nếu đợt deploy tăng nhãn/histogram hợp lý, policy cần review và điều chỉnh có bằng chứng.

**Quy trình:** đo baseline per-target, p95/p99 sample count và response bytes → xác định SLO/peak budget → đặt limits ở staging → thử thay đổi exporter/cardinality → monitor violations → rollout dần, có rollback.

## 11. Cardinality budget ở exporter: ngăn vấn đề trước khi có sample để giới hạn

Một time series được phân biệt bằng **metric name + tập labels**. Giới hạn samples per scrape và giới hạn độ dài labels là cần thiết, nhưng nguồn gốc nhiều cuộc khủng hoảng TSDB là **số tổ hợp label values**.

### 11.1. Ví dụ toán học với HTTP histogram

Giả sử Checkout instrument classic request-duration histogram, với:

```text
Pods                 = 40
HTTP methods         = 4
Status codes         = 6
Route templates      = 12
Finite bucket counts = 10
```

Nếu mọi tổ hợp có mẫu:

```text
40 × 4 × 6 × 12 = 11.520 tổ hợp nhãn
(10 finite buckets + bucket +Inf + sum + count) = 13 series/tổ hợp
Tổng lý thuyết = 11.520 × 13 = 149.760 series
```

**Chú ý:** classic histogram có series `_bucket{le="+Inf"}` ngoài các finite bucket boundaries, rồi `_sum` và `_count`, nên phải tính đúng số bucket. Đây là upper bound minh họa; thực tế có thể thiếu nhiều tổ hợp, metric family có thêm labels, hoặc dùng native histogram thay thế.

Ở 30 giây/scrape, nếu exporter chứa 149.760 series trong một target, `sample_limit=10000` sẽ làm scrape target đó thất bại. Nếu 40 Pods là **40 targets riêng**, mỗi target có khoảng `4 × 6 × 12 × 13=3.744` samples thì **mỗi target có thể qua limit**, nhưng tổng ingest vẫn rất lớn:

```text
149.760 / 30 ≈ 4.992 samples/s
149.760 × 2.880 scrape cycles/day ≈ 431,3 triệu samples/day
```

Vì vậy **per-target limit không thay thế aggregate ingestion budget**.

### 11.2. Nhãn nguy hiểm dù rất ngắn

```text
request_id="a1", "a2", ..., "z9"
user_id="1001", "1002", ...
session="1", "2", ...
url_path="/orders/123", "/orders/124", ...
```

Một label chỉ vài bytes vẫn có thể tạo hàng triệu giá trị khác nhau. `label_value_length_limit: 1024` không chặn điều đó; `sample_limit` chỉ ngăn một target được ingest khi nó đã vượt ngưỡng trong một lần scrape — có thể vẫn tạo pressure nếu exporter phải generate payload.

Khuyến nghị:

- Dùng **route template** như `/orders/{orderId}`, không dùng full raw URL.
- Chuyển IDs duy nhất sang traces/logs/exemplars theo yêu cầu bảo mật.
- Không gắn labels từ user input nếu chưa chuẩn hóa/allowlist.
- Xác định budget số label values và series theo service/metric family.
- Review những metric families có bucket count rất lớn hoặc nhãn duplicate.
- Đo churn giữa các bản release, không chỉ active series hiện tại.

### 11.3. Tối ưu ở source trước khi tăng limit

Một thứ tự ưu tiên:

1. **Bỏ nhãn không phù hợp** trong instrumentation library.
2. **Đổi raw path thành route template**, chuẩn hóa error codes/status.
3. **Giảm histogram bucket count** nếu SLA/accuracy cho phép và có kiểm thử.
4. **Tách metrics debug** sang endpoint/instance có policy riêng.
5. Thêm **aggregation tại source hoặc recording rules**, giữ đúng identity.
6. Dùng metric relabeling và scrape guardrails như lớp bảo vệ bổ sung.
7. Chỉ **nâng limit** khi đã đo nhu cầu hợp lệ và capacity còn đủ.

### 11.4. Những cách “giảm cardinality” nhưng dễ gây sai

| Cách làm | Vấn đề |
| --- | --- |
| `labeldrop(instance)` trên nhiều Pods | Collide sources khác nhau vào cùng series |
| Gộp `cluster` của các clusters khác nhau | Sai identity, double count hoặc mất nguồn |
| Bỏ `le` của histogram classic | Không còn tính được quantile đúng |
| Gộp mọi error types thành một label | Có thể làm mất khả năng phân tích nguyên nhân |
| Đặt sample limit thật thấp để “làm nhẹ TSDB” | Scrape fail, mất luôn metrics quan trọng |
| Bật `promote_all_resource_attributes` của OTel | Tăng label churn và nguy cơ lộ metadata |

**Mục tiêu đúng:** giảm **chi phí vô ích** mà không làm mất phân biệt những nguồn dữ liệu thực sự khác nhau.

## 12. Service discovery, federation và push ingestion: đừng áp nhầm lớp giới hạn

### 12.1. Service discovery có thể tạo quá nhiều targets

Ví dụ một ServiceMonitor trên Kubernetes từ trước chỉ chọn namespace `checkout`, nhưng sau thay selector chọn mọi namespaces. Nếu một Prometheus scrape 20 services × 40 pods mỗi service, số targets tăng 800 so với budget chỉ 50.

Cần:

- Giới hạn namespace/Service/Pod selectors và quyền ai được tạo monitors.
- Dùng `target_limit` theo job sau target relabeling như fail-safe.
- Review `scrape_configs`/generated config và target counts sau change.
- Theo dõi CPU/memory/TSDB của Prometheus trước và sau rollout.

Không dùng `target_limit` thay cho governance: khi vượt, monitoring của cả job có thể trở nên failed, không phải tự chọn đủ 50 targets quan trọng.

### 12.2. Federation là một scrape target nhưng response có thể rất lớn

Một job federation:

```yaml
scrape_configs:
  - job_name: federate-infra-checkout
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 10s
    sample_limit: 20000
    body_size_limit: 20MB
    params:
      'match[]':
        - '{__name__="service:cpu_usage_cores:rate5m",namespace="checkout"}'
    static_configs:
      - targets: ['infra-prometheus.monitoring.svc:9090']
```

Chỉ là một HTTP target, nhưng `/federate` có thể trả **nhiều time series** từ source TSDB. `sample_limit` và `body_size_limit` vẫn quan trọng; đồng thời selector `match[]` phải rất cụ thể. Không dùng selector phủ toàn bộ metric name space rồi cho rằng “chỉ scrape một target nên nhẹ”.

**Bảo mật:** `match[]` ở client không phải ACL của source Prometheus. Nếu source mở quyền rộng, một client khác có thể yêu cầu selector rộng hơn. Hạn chế network/auth/tenancy ở source hoặc gateway.

### 12.3. Push receivers không đi qua scrape_config limits

Nếu Prometheus bật:

```text
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
```

thì có các endpoints nhận dữ liệu **POST**. Một client có thể gửi mẫu vào TSDB qua đường khác scrape:

```text
/api/v1/write
/api/v1/otlp/v1/metrics
```

**Không giả định** `sample_limit`/`body_size_limit` trong `scrape_configs` sẽ bảo vệ các POST endpoints này. Cần:

- Chỉ bật receiver nếu thật sự cần.
- Bảo vệ auth/TLS/private networking và giới hạn sources.
- Cấu hình max payload/ingest quotas/rate limits ở gateway/receiver/backend theo khả năng sản phẩm.
- Giám sát accepted/rejected samples, TSDB Head series, WAL/storage và OOO errors.
- Đánh giá multi-tenancy; Prometheus single-instance không tự cung cấp quota độc lập cho mọi users/tenants.

### 12.4. Remote write sender queue không giải quyết receiver overload

Một sender có queue/retry giúp chống mất mạng tạm thời, nhưng nếu **receiver liên tục quá tải**:

- Backlog/queue lag có thể tăng.
- WAL giữ dữ liệu pending và gây disk pressure.
- Receiver vẫn phải có limits/capacity thích hợp.
- Tăng shard count/retry sender tùy tiện có thể tăng áp lực tới receiver.

Vì vậy đánh giá toàn đường: instrumentation → Collector/scrape/remote write → backend → query; **không có một limit duy nhất áp cho tất cả**.

## 13. Network, auth và API exposure: bảo vệ trước khi query chạy

### 13.1. Không public Prometheus HTTP API theo mặc định

Prometheus OSS có các endpoint truy vấn và status cho phép đọc nhiều thông tin hạ tầng, resource labels, topology, service versions và đôi khi thông tin nhạy cảm nếu instrumentation sai. Công bố API rộng cũng mở khả năng người dùng gửi queries tốn kém.

Hướng production:

1. Giới hạn truy cập qua private network/Kubernetes NetworkPolicy/firewall.
2. Có TLS và authentication tại reverse proxy/Prometheus web config khi hỗ trợ.
3. Dùng identity có quyền đọc truy vấn, không cấp thay đổi cấu hình/admin cho dashboard viewers.
4. Rate limit theo user/IP/service identity; có quotas time range/query cost nếu query layer hỗ trợ.
5. Giới hạn request body/query URL size, concurrency/connection budgets tại gateway hợp lý.
6. Log/audit các requests nhạy cảm ở mức phù hợp với privacy policy.

### 13.2. Những flags không nên bật vô cớ

```text
--web.enable-admin-api
--web.enable-lifecycle
--web.enable-remote-write-receiver
--web.enable-otlp-receiver
```

Chúng có mục đích riêng (quản trị TSDB/lifecycle hoặc nhận samples qua POST). **Query read-only không yêu cầu phải bật các flags này**. Với server exposed ra ngoài, việc bật không có authorization/segmentation có thể mở thêm rủi ro sửa/xóa dữ liệu hoặc ingest quá tải.

### 13.3. Reverse proxy có thể áp rate limit, nhưng không thay engine limits

Giả sử gateway áp:

```text
User/team:                 checkout-oncall
Allowed query requests:    30/minute
Maximum HTTP body:         32KB
Maximum active connections 8
```

Đây là **policy ví dụ**, không phải cấu hình sẵn của Prometheus. Nó giúp ngăn spam requests, nhưng **một** PromQL expression vẫn có thể rất đắt. Cần engine timeout/max-samples/experimental cost limits kết hợp.

Ngược lại, `--query.max-concurrency=8` chỉ giới hạn query engine **toàn server**, không phân biệt user/tenant. Nếu một team gửi liên tục và chiếm slots, team khác có thể bị ảnh hưởng. Khi nhiều nhóm dùng chung, cần admission control/fair scheduling theo khả năng query frontend/gateway và tách critical monitoring workloads nếu cần.

### 13.4. HTTP connection limits không bằng PromQL concurrency

Prometheus có `--web.max-connections` và `--web.read-timeout` theo CLI của phiên bản hiện hành. Chúng bảo vệ phần HTTP network, không thay query cost.

| Limit | Chặn gì? | Không chặn gì? |
| --- | --- | --- |
| `--web.max-connections` | Số kết nối HTTP đồng thời | Một query trong kết nối hợp lệ vẫn có thể đắt |
| `--web.read-timeout` | Chờ đọc request/idle connection quá lâu | Không là trần duy nhất của PromQL execution |
| Gateway per-user rate limit | Spam requests từ user/identity | Một query đơn lẻ cực nặng |
| `--query.max-concurrency` | Số query engine executions đồng thời | Không là số HTTP connections, không quota theo user |
| `--query.max-samples` | Samples load vào memory per query | Không chặn ingest/exporter quá lớn |

### 13.5. Exporter endpoint cũng là nguồn đầu vào không nên tin tuyệt đối

Ngay cả exporter nội bộ cũng có thể bị bug, rò rỉ label values, xuất JSON dưới dạng label, hoặc bị một client điều khiển làm tăng cardinality. Chỉ scrape **nguồn được phê duyệt**, dùng TLS/auth khi cần, áp network egress policy ở Prometheus Pod và giới hạn paths/targets.

Không biến service discovery label thành URL hoặc proxy target do người dùng điều khiển mà thiếu kiểm soát: Prometheus có khả năng gửi HTTP requests đến những địa chỉ nội bộ, nên việc cho nhóm không tin cậy khai báo tùy ý target/proxy URL có thể tạo rủi ro giống **server-side request forgery hoặc quét mạng nội bộ**.

### 13.6. Query log và quyền riêng tư

Prometheus hỗ trợ `global.query_log_file` để ghi queries. Đây là công cụ hỗ trợ đánh giá query nặng nhưng:

- Expressions có thể chứa service identifiers, tenant labels hoặc giá trị nhạy cảm do instrumentation sai.
- Log file có thể tiêu tốn disk và gây I/O.
- Quyền đọc/retention/log rotation phải được giới hạn.
- Không log token/cookie/HTTP bodies ở gateway một cách vô kiểm soát.

Đừng bật verbose query logging toàn hệ thống không có mục tiêu và owner; dùng sampled/temporary diagnostics theo quy trình được phép.

## 14. Prometheus Operator/Kubernetes: áp chính sách giới hạn cho từng team

Khi Prometheus được triển khai qua **Prometheus Operator**, nguồn cấu hình là **Prometheus custom resource (CR)**, `ServiceMonitor/PodMonitor/ScrapeConfig/Probe` và Helm/GitOps source-of-truth, không nhất thiết một file `prometheus.yml` được chỉnh trực tiếp.

### 14.1. Giới hạn ở cấp ServiceMonitor

Ví dụ một ServiceMonitor lab:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-api
  namespace: apps
  labels:
    monitoring-team: platform
spec:
  namespaceSelector:
    matchNames:
      - apps
  selector:
    matchLabels:
      app: checkout-api
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s

  sampleLimit: 8000
  targetLimit: 30
  labelLimit: 30
  labelNameLengthLimit: 200
  labelValueLengthLimit: 1024
  bodySizeLimit: 8MB
```

**Điều kiện:** CRD/Operator/Prometheus version phải hỗ trợ những fields nêu ra; các field label-length/body-size có **yêu cầu phiên bản** và không nên copy vào cluster có schema cũ mà không xác minh bằng `kubectl explain servicemonitor.spec`. Tên `metrics` là **Service port name**, không phải số cổng tùy ý.

Các giới hạn trên áp vào scrape jobs sinh ra từ ServiceMonitor tương ứng. ServiceMonitor còn có selectors để chọn **Services**, và Prometheus CR phải chọn chính ServiceMonitor object qua labels/namespace selectors.

### 14.2. Chính sách enforced ở Prometheus CR

Nếu một cụm monitoring dùng chung nhiều teams, để mỗi team tự đặt `sampleLimit: 0` có thể phá guardrail. Operator cung cấp **enforced limits** để platform owner áp trần:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  enforcedSampleLimit: 15000
  enforcedTargetLimit: 60
  enforcedLabelLimit: 40
  enforcedBodySizeLimit: 12MB
```

Đây là **snippet minh họa cho các fields enforced** thuộc CR được Operator quản lý, không phải manifest Prometheus đầy đủ. Thường, limit riêng của ServiceMonitor nhỏ hơn trần enforced vẫn được giữ; cấu hình riêng cao hơn trần bị giới hạn xuống theo chính sách. Tuy nhiên **cách áp dụng giữa global/per-object/enforced và version khác nhau** (đặc biệt các bản Prometheus trước/sau 2.45), nên phải đọc API reference hiện hành của bản Operator, CRD schema và **generated Prometheus config thực tế**.

**Không hiểu** `enforcedSampleLimit: 15000` là tổng 15.000 samples cho mọi targets trong cluster. Nó áp chính sách lên từng scrape config/target theo semantics của Prometheus, còn aggregate sample rate vẫn phải đo riêng.

### 14.3. Query flags trong Operator không phải các trường của ServiceMonitor

`--query.max-samples` hoặc `--query.max-concurrency` thuộc **Prometheus process**, không phải `ServiceMonitor.spec.sampleLimit`. Khi cần flags bổ sung mà Operator version hỗ trợ, `Prometheus.spec.additionalArgs` có thể dùng dưới sự quản trị platform:

```yaml
spec:
  additionalArgs:
    - name: query.timeout
      value: 30s
    - name: query.max-concurrency
      value: "8"
    - name: query.max-samples
      value: "1000000"
```

**Cảnh báo:** đây là **mảnh cấu hình** cần merge vào CR đúng; một số flags có thể đã được Operator sinh/quản lý hoặc không được binary version hỗ trợ. Operator có thể **từ chối reconcile khi args xung đột**. Đừng copy nó vào `ServiceMonitor` hoặc thay container args trực tiếp trên StatefulSet. Kiểm tra chart values/Operator API, generated StatefulSet args và `/api/v1/status/flags` sau rollout.

### 14.4. `query-cost` trong Operator cần hai bước độc lập

Muốn sử dụng experimental query-cost:

1. **Bật feature** trên Prometheus binary (ví dụ qua mechanisms Operator hỗ trợ, như `enableFeatures`/`additionalArgs` nếu version tương thích).
2. **Khai báo các `global.query_max_*` limits** trong cấu hình Prometheus được quản lý đúng cách.

Chỉ thêm `query_max_series` vào một file không được Operator nạp thì **không có hiệu lực**; chỉ bật feature mà để giới hạn 0 cũng không tạo budget series/read-samples. Vì phần lớn hệ thống dùng Operator sinh config từ CRDs, cần xem **support cụ thể của Operator/Helm version** cho các fields mới trước khi triển khai, không phá quyền sở hữu config bằng cách sửa Secret tự sinh.

Các rule groups cũng bị query-cost limits ảnh hưởng; test **rule evaluation** là bước bắt buộc của rollout.

### 14.5. Scrape guardrails phải đi cùng access control cho monitors

Nếu một team có quyền tạo ServiceMonitor chọn mọi namespaces hoặc đưa URL ngoài policy vào ScrapeConfig, họ có thể gây tăng targets hoặc phát sinh yêu cầu scrape đến endpoint không được quản lý. Do đó:

- Giới hạn quyền create/update ServiceMonitor/PodMonitor/ScrapeConfig theo namespaces.
- Dùng admission policy/GitOps review cho selectors, metricRelabelings và endpoints.
- Dùng `serviceMonitorSelector`/`serviceMonitorNamespaceSelector` của Prometheus CR đúng scope.
- Đặt `enforcedSampleLimit/TargetLimit/BodySizeLimit` như lớp phòng vệ.
- Giám sát số targets đã discover và số failed scrapes sau mỗi change.
- Giữ Kubernetes NetworkPolicy egress hạn chế targets không được phép.

**Không cho một team tự vô hiệu limits enforced** nếu họ đang dùng shared Prometheus với các services ưu tiên cao; request tăng budget cần owner review.

### 14.6. Resources và storage của Prometheus Pod

Một Prometheus CR có thể đặt:

```yaml
spec:
  resources:
    requests:
      cpu: "1"
      memory: 4Gi
    limits:
      memory: 8Gi
  retention: 15d
  retentionSize: 70GB
  storage:
    volumeClaimTemplate:
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: standard
        resources:
          requests:
            storage: 100Gi
```

Đây là **budget demo**, không khuyến nghị production. Kubernetes memory limit bảo vệ node khỏi một Pod vô hạn, nhưng nếu Prometheus chạm limit thì Pod có thể **OOMKilled** và monitoring gián đoạn. CPU request/limit phải phù hợp nhu cầu query + scrape + compaction; CPU throttling có thể tăng query timeouts và missed rule iterations.

Đặt memory cap không thay thế thiết kế cardinality/query budgets. Với HA replicas, mỗi replica thường scrape/store bản dữ liệu riêng; cần dự toán PVC/RAM/CPU cho toàn topology.

### 14.7. Verify Operator reconciliation

Trong cluster có quyền read-only:

```bash
kubectl -n monitoring get prometheus observability -o yaml
kubectl -n apps get servicemonitor checkout-api -o yaml
kubectl -n monitoring get statefulsets
kubectl -n monitoring get pods
kubectl -n monitoring get pvc
```

Sau đó xác minh trên Prometheus runtime:

```http
GET /api/v1/status/config
GET /api/v1/status/flags
GET /api/v1/targets
GET /api/v1/rules
```

Nếu Helm values nói `sampleLimit=8000` nhưng generated config có `sample_limit: 0` hoặc job chưa được chọn, **policy chưa được chứng minh có hiệu lực**. Trạng thái manifest và target thực tế phải khớp nhau.

## 15. Giới hạn RAM, CPU, TSDB và retention: lớp phòng vệ sau ingest

### 15.1. RAM tăng với Head series và query allocations

Prometheus sử dụng bộ nhớ cho:

- TSDB Head series, labels/chunks, symbol tables và indexes.
- Query execution (range vectors, joins, aggregations, histograms).
- Scrape parsing, buffering và discovery metadata.
- Recording rules và các hoạt động runtime khác.

Vì vậy thậm chí khi `--query.max-samples` đặt thấp, TSDB Head có thể đã quá lớn do **ingest/cardinality**. Ngược lại khi Head series không quá lớn, một query chạy trên 30 ngày histograms cũng có thể tăng query memory. Cần **hai bộ đo riêng**.

### 15.2. Retention theo thời gian/kích thước không phải hard cap RAM

Trong Prometheus phiên bản mới, cấu hình TSDB có thể dùng:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 70GB
```

với TSDB path/PVC được cấu hình ở server. Cú pháp trên thuộc **Prometheus config mới**; trong Prometheus Operator dùng CR fields `retention/retentionSize`, do Operator sinh config/flags phù hợp phiên bản.

Các lưu ý:

- Time retention chỉ dọn data khi đủ điều kiện.
- Size retention thường kiểm soát **blocks** chứ không phải mọi bytes của WAL/Head/snapshots/compaction temporary files.
- Nếu retentionSize thấp có thể xóa blocks trước thời hạn 15 ngày; không đồng nghĩa đảm bảo luôn có đủ 15 ngày dữ liệu.
- Nếu disk quá đầy trước chu kỳ retention/compaction, Prometheus vẫn có thể lỗi.
- Retention không ngăn một exporter tạo hàng triệu active series trong vài phút.

**Không dùng “giảm retention xuống 1 ngày” làm phương án duy nhất để xử lý sự cố memory do label churn ngay lúc ingest.**

### 15.3. CPU và I/O có thể là nút thắt, không chỉ RAM

Những thao tác tốn CPU/I/O:

- Giải nén/parse exporters body lớn.
- Regex label matching và PromQL joins.
- Đọc TSDB blocks trên disk qua query range dài.
- Ghi WAL khi sample rate tăng.
- TSDB compaction và remote write.

CPU throttling có thể khiến `scrape_timeout` hoặc query timeout tăng dù RAM chưa đầy. Disk IOPS thấp có thể làm query/compaction chậm, gây backlog. Cần theo dõi **nhiều loại tài nguyên**, không chỉ tăng memory limit khi thấy 503.

### 15.4. HA và sharding là capacity design, không là quota

Với Prometheus Operator:

- `replicas: 2` thường là hai bản scrape cùng target set để HA; **tổng chi phí scrape/TSDB tăng**.
- `shards: 2` chia targets giữa shards, có thể giảm per-instance ingest cost nhưng không tự tạo HA.
- Query layer hợp nhất nhiều replicas/shards cần dedup/aggregation đúng identity.

Nhân đôi số replicas không chữa **một exporter phát nhãn động**: mọi replica vẫn nhận cardinality lỗi từ cùng target. Cần sửa exporter và thiết kế budget.

### 15.5. Vì sao phải có phương án ưu tiên dịch vụ

Một Prometheus duy nhất phục vụ:

```text
Critical on-call alerts
Ad-hoc developer queries
Grafana dashboards auto-refresh
Large reports/backfills
Experimental OTel exporters
```

có rủi ro một class workload ảnh hưởng tất cả. Ngoài query limits, có thể cần:

- Tách **critical alerting Prometheus** khỏi exploratory queries.
- Thiết lập query frontend và per-user/tenant fairness khi sử dụng backend hỗ trợ.
- Đưa truy vấn lịch sử dài ngày tới long-term/query system riêng.
- Tách exporters thử nghiệm sang staging/shared metrics receiver có quotas.
- Duy trì HA nhưng đo sát cost của mỗi replica và failover.

Không có một cấu hình `--query.max-samples` phù hợp mọi hệ thống khi workload mix thay đổi.

## 16. Đo giới hạn thực tế: health, chi phí và những tín hiệu cảnh báo

Một policy tốt phải đo được **cả hai mặt**:

1. Nó có **chặn workload tốn kém** trước khi Prometheus sụp không?
2. Nó có **làm mất metrics/alerts hợp lệ** hoặc tạo false positive về ứng dụng không?

### 16.1. Dashboard “Query Protection” nên có gì?

| Cột | Ý nghĩa | Ví dụ tín hiệu |
| --- | --- | --- |
| Query concurrency | Số queries đang thực thi/chờ | `prometheus_engine_queries` và related engine metrics, nếu có |
| Query duration | Query p95/p99 và những đường bị timeout | Prometheus engine query duration/HTTP metrics, gateway telemetry |
| Query rejection | Bao nhiêu queries bị cost limits | `prometheus_engine_query_rejected_total` khi `query-cost` bật |
| Samples loaded/read | Query work so với budgets | API stats, query-cost distributions, peak samples |
| Rule evaluation | Critical rules bị fail/miss? | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` |
| TSDB Head | Active series/quy mô ingest | `prometheus_tsdb_head_series` |
| Ingest rate | Số samples được append/giây | `prometheus_tsdb_head_samples_appended_total` |
| Scrape health | Targets đang fail | `up` và Targets API |
| Scrape volume | Mẫu trước/sau metric relabeling | `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` |
| Scrape duration | Gần scrape timeout không? | `scrape_duration_seconds` |
| Disk/PVC | Capacity còn lại, WAL/blocks | Filesystem/node exporter/kubelet metrics theo môi trường |
| Auth/rate limit | Requests bị từ chối ở gateway | Reverse proxy/ingress metrics và audit logs |

Tên metric có thể khác/không tồn tại theo Prometheus version, flags và scrape jobs. Phải xác minh **đang scrape metrics nội bộ Prometheus** trước khi viết alert vào một tên chưa có.

### 16.2. Theo dõi active series

```promql
prometheus_tsdb_head_series
```

Nếu một deploy khiến Head series tăng từ 500.000 lên 2 triệu, có thể là một thay đổi nhãn/churn hoặc nhiều targets mới, không nhất thiết request traffic tăng bốn lần.

Đo biến động:

```promql
max_over_time(prometheus_tsdb_head_series[1h])
```

So trước/sau deploy với cùng Prometheus instance/shard; không cộng head series của hai HA replicas rồi gọi là “số metrics duy nhất”.

### 16.3. Ước lượng ingest rate

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Đây là tốc độ samples append vào Head trên Prometheus instance. Khi scrape targets tăng hoặc exporter thêm labels, ingest rate có thể tăng. Nhưng nó **không tự nói target/job nào gây ra**; cần kết hợp scrape metrics theo job, TSDB status và thông tin deployments.

### 16.4. Quan sát sample volume theo target

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

Thống kê per-target theo 1 giờ:

```promql
quantile_over_time(
  0.95,
  scrape_samples_post_metric_relabeling{job="checkout-api"}[1h]
)
```

Giả sử `sample_limit=10000`, cảnh báo **gần ngưỡng** có thể dùng:

```promql
scrape_samples_post_metric_relabeling{
  job="checkout-api"
} > 9000
```

Ngưỡng 90% chỉ là **ví dụ cảnh báo sớm**. Nếu scrape vừa thất bại vì sample limit, metric về samples cũng có thể thay đổi/vắng tùy scrape semantics; **đừng dựa duy nhất vào cảnh báo “>90%”**. Phải kết hợp `up` và thông tin lỗi ở Targets/logs.

### 16.5. Theo dõi scrape timeout headroom

```promql
scrape_duration_seconds{job="checkout-api"} > 8
```

Với `scrape_timeout=10s`, đây là ví dụ khi scrape gần hết thời gian. Nó chưa chứng minh exporter sắp lỗi nhưng là dấu hiệu cần xem network/exporter latency/body size/parser. Không tăng timeout lên 60 giây khi scrape interval vẫn 30 giây; cần chỉnh **cả cadence/capacity** với policy đúng.

### 16.6. Query-cost rejection metrics

Khi tính năng experimental được bật:

```promql
sum by (reason) (
  increase(prometheus_engine_query_rejected_total[15m])
)
```

Nếu tăng:

- `max_series`: query chọn quá nhiều series so với budget.
- `max_samples_read`: query cần đọc quá nhiều samples.
- `max_duration`: query quá lâu theo query-cost duration cap.

Đây là metrics **theo lý do từ chối**, không tự cho biết người dùng nào gửi query. Muốn attribution theo team/user, cần gateway access logs/audit hoặc query frontend có metadata/tracing, với privacy controls.

### 16.7. Rule evaluation failures/missed iterations

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Một đợt siết `--query.max-samples` hoặc `query_max_series` có thể làm rules vốn hợp lệ bị fail. Đây là tín hiệu **đặc biệt quan trọng** vì nó ảnh hưởng alerting, không chỉ dashboard.

### 16.8. Theo dõi exporters vượt ngân sách qua target failures

```promql
up{job="checkout-api"} == 0
```

Nhớ rằng `up=0` chỉ cho biết scrape thất bại, có thể vì network/HTTP/parser/timeout/sample/label/body limit. Dùng `/api/v1/targets?state=active` và `lastError` để phân loại.

Khi job bị xóa hoặc target không được discover, `up` có thể **rỗng thay vì bằng 0**. `absent(up{job="checkout-api"})` chỉ giúp phát hiện *toàn bộ* nhóm series mất trong scope đó, không theo từng target expected; muốn cảnh báo từng target biến mất cần inventory/desired target source.

### 16.9. Metrics guardrail nên có owner

Mỗi limit cần:

```text
Policy owner        : Platform Monitoring
Service owner       : Checkout
Limit scope         : scrape job / engine instance / API gateway
Baseline            : metrics đã đo
Warning threshold   : headroom, p95/p99
Failure threshold   : enforced limit
Expected failure    : scrape fail / query error
Incident response   : route cảnh báo, rollback, owner
Review cadence      : sau change và định kỳ
```

Không “set-and-forget” vì cardinality, traffic, SDK versions, số dashboard và số teams truy vấn đều thay đổi.

## 17. Runbook phân tầng khi Prometheus chậm, query bị từ chối hoặc scrape lỗi

```mermaid
flowchart TD
    A["Prometheus query chậm<br/>hoặc mất metrics"] --> B{"Query API trả lỗi?"}
    B -->|422 cost_limit / timeout| C["Kiểm tra engine/query-cost ceilings<br/>expression, time range, series scope"]
    B -->|Không| D{"Scrape target UP?"}
    D -->|Không| E["Xem /targets.lastError<br/>sample/label/body/timeout/target limit"]
    D -->|Có| F{"Metrics mong đợi có thực?"}
    F -->|Không| G["Exporter exposition, metric relabel<br/>labels, staleness, push path"]
    F -->|Có| H{"TSDB/CPU/RAM/Disk khỏe?"}
    H -->|Không| I["Head series, query load, WAL,<br/>compaction, PVC/cgroup"]
    H -->|Có| J["Xem Grafana step/time range,<br/>recording rules và gateway"]
```

### 17.1. Tình huống A — Query trả timeout hoặc cost limit

**Bước 1: phân loại mã lỗi.**

- Với experimental query-cost, `422 cost_limit` thường chỉ query vượt `query_max_series` hoặc `query_max_samples_read`.
- `503 timeout` có thể là deadline query; trong vài đường tải dữ liệu có thể thấy HTTP `422 execution: context deadline exceeded`.
- Query HTTP 400 có thể là syntax/bad_data hoặc client yêu cầu `max_series/max_samples_read` vượt server ceiling (khi query-cost đang bật).

**Bước 2: giảm cost đúng cách.**

1. Thêm label matchers `cluster/namespace/service/job`.
2. Rút time range hoặc tăng step phù hợp use case.
3. Giảm range/subquery resolution không cần thiết.
4. Tách panel/report lịch sử dài sang query backend có capacity.
5. Dùng recording rules cho aggregates lặp lại; đo sai số do interval.
6. Kiểm tra hoạt động rule evaluation, không nâng limit lên gấp 100 lần để “làm query chạy”.

**Bước 3:** so API stats/cost với baseline, xác minh dashboard/alert critical không bị ảnh hưởng sau thay đổi.

### 17.2. Tình huống B — Exporter vẫn HTTP 200 nhưng `up=0`

Mở Targets API:

```http
GET /api/v1/targets?state=active
```

Tìm `scrapeUrl`, `lastError`, `lastScrapeDuration` của target tương ứng:

| lastError/triệu chứng | Nghi vấn |
| --- | --- |
| Sample limit exceeded | Số samples sau metric relabeling vượt budget |
| Body size exceeded | Exposition uncompressed quá lớn |
| Label limit/length violation | Một sample sau relabel có nhãn quá nhiều/dài |
| Context deadline exceeded | Scrape timeout, exporter hoặc network chậm |
| HTTP 500 | Exporter trả lỗi; khác sample limit |
| TLS/authorization error | Credentials/cert/policy không hợp lệ |
| Target dropped/not discovered | Selector/target relabeling, không chắc exporter down |

**Đừng khắc phục bằng tăng mọi limit ngay**. Cần kiểm tra exporter release/label cardinality thay đổi, tạm rollback instrumentation lỗi nếu cần, và giữ một dashboard health độc lập.

### 17.3. Tình huống C — Job mất toàn bộ targets sau discovery change

Nếu vừa tăng ServiceMonitor scope:

- So số discovered targets **trước/sau target relabeling**.
- Kiểm tra `target_limit` và target failures.
- So namespace/Service labels và permissions.
- Thu hẹp selector trở lại nếu một CR vô ý chọn toàn cluster.
- Đánh giá tác động của một job vượt budget tới targets quan trọng.

Không trông đợi Prometheus tự “chọn 50 targets ưu tiên nhất” khi `target_limit=50`.

### 17.4. Tình huống D — Pod Prometheus OOMKilled dù query timeout nhỏ

Kiểm tra:

1. Head series và samples appended tăng hay không.
2. Scrape samples/label churn bất thường ở job nào.
3. Queries active và memory peak; nhiều truy vấn có chạy đồng thời không.
4. Memory limit/cgroup, node memory pressure, CPU throttling.
5. WAS/Caches/query backend? Không suy từ một dashboard duy nhất.

Timeout không thể sửa memory Head do ingest bùng nổ. Nếu không có budget series toàn hệ thống, cần sửa exporters/ingest scope và có thể scale/tách workload có kiểm soát.

### 17.5. Tình huống E — Siết query limit khiến alert im lặng

Nếu dashboard đã nhẹ hơn nhưng một recording rule quan trọng bắt đầu fail:

- Kiểm tra `prometheus_rule_evaluation_failures_total` và rule group errors.
- Xem limits được đổi từ bao nhiêu xuống bao nhiêu.
- Đo input series/samples của rule bằng stats/cost trong lab.
- Tối ưu rule scope/preaggregates hoặc điều chỉnh budget với headroom có review.
- Giữ alert độc lập về rule evaluation failure/missing data.

**Không** kết luận “không có alert firing = hệ thống khỏe” khi rule đang không được đánh giá thành công.

### 17.6. Tình huống F — Grafana refresh làm query backlog

- Xem panel time ranges/step/refresh/query frequency.
- Kiểm tra user/team nào gửi nhiều requests qua gateway.
- Dừng/làm chậm dashboards ít ưu tiên qua UI/gateway policy.
- Tăng cache/recording rules nếu phù hợp, nhưng vẫn giữ server-side query limits.
- Bảo đảm on-call critical dashboards/rules có đường truy vấn đủ capacity.

### 17.7. Tình huống G — Sau bật Remote Write/OTLP receiver, TSDB tăng dù scrape không tăng

Đây là dấu hiệu dữ liệu tới qua **push path**:

- Xem receiver enable flags và network/auth policy.
- Xem ingest samples/s, Head series, WAL/OOO metrics.
- Xác nhận số senders/tenants và duplicates.
- Giảm/điều tiết sources theo gateway/receiver policy.
- **Không** chỉnh `sample_limit` scrape job rồi trông đợi POST ingest dừng.

### 17.8. Tình huống H — Chặn được exporter lỗi nhưng dashboard lại báo CPU 0

Exporter bị `sample_limit` fail nên metrics ngữ cảnh thiếu/stale; dashboard dùng `or vector(0)` và hiển thị CPU = 0.

Đây là **sai về ngữ nghĩa**: “không có mẫu” ≠ “giá trị bằng 0”. Sửa dashboard thành No Data/Unknown phù hợp, alert exporter guardrail riêng, và không để một metric bổ sung bị mất chặn alert ứng dụng P0.

### 17.9. Bảng quyết định xử lý

| Triệu chứng | Điểm kiểm tra | Cần làm trước | Không nên làm |
| --- | --- | --- | --- |
| Query 422 cost limit | Engine flags, global query cost config, API stats | Scope query/recording rule, xét budget | Tăng giới hạn vô hạn |
| Query 503 timeout | Query time range/step, CPU/IO, concurrency | Đo cost + giảm step density | Tăng timeout khi RAM đã quá tải |
| HTTP 200 scrape nhưng `up=0` | Targets lastError | Xem sample/body/label limit | Kết luận app down ngay |
| `up=1`, metric thiếu | Exporter raw + metric relabel | Kiểm tra schema/labels/staleness | Gán 0 tùy tiện |
| Sample volume tăng | Per-job/target scrape metrics | Xem release/label growth | Tăng sample limit trước |
| Targets tăng đột ngột | Service discovery/relabel/target_limit | Thu hẹp selectors | Chấp nhận scrape toàn cluster |
| Head memory tăng | `prometheus_tsdb_head_series` | Sửa cardinality/source | Chỉ giảm query timeout |
| Disk pressure | PVC, WAL, blocks, compaction | Ước lượng ingest/retention và headroom | Xóa PVC không backup |
| Recording rules fail | Rule evaluation metrics + query errors | Tối ưu/điều chỉnh budget có review | Bỏ alert quan trọng |
| Remote write sender backlog | Queue lag/receiver quotas | Cân đối sender/receiver | Tăng sender concurrency mù quáng |
| Dữ liệu customer ID lộ qua labels | Source instrumentation và API access | Chặn nguồn/thu hẹp quyền/retention | Coi query log là bảo mật |

## 18. Lab nghiệm thu an toàn: kiểm tra limit mà không tạo truy vấn phá hoại

**Mục tiêu:** trên một Prometheus lab hoặc cluster **chỉ có quyền đọc**, kiểm tra phiên bản, flags, config, query API, scrape volume, TSDB Head và rule health; dự đoán hành vi vượt giới hạn bằng **tình huống giả lập**, không tạo một query 30 ngày trên toàn TSDB production hay ép exporter xuất hàng triệu samples.

### 18.1. Dữ liệu và ranh giới của lab

Giả định:

```text
Prometheus lab URL:     http://127.0.0.1:9090
Job cần kiểm tra:       checkout-api
Cluster:                test-east
Namespace:              checkout
Normal samples/scrape:  6.000–7.000 / target
Staging sample_limit:   10.000
Staging timeout:        30s
Staging max-concurrency: 8
Staging max-samples:    1.000.000
```

Đây là **fixture minh họa**, không khẳng định một endpoint thật đang chạy. Nếu đang học trên cluster production, chỉ thực hiện **read-only queries có scope hẹp** và quan sát existing config; mọi thay đổi limits, restart, tạo load hoặc giới hạn access đều cần owner phê duyệt riêng.

### 18.2. Bước 1 — Xác định đúng server và phiên bản

Trong lab đã được cấp quyền:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
```

Ghi Prometheus version và đường truy cập. Với Operator, đồng thời xem Prometheus CR/chart/backend version tương ứng; không dùng hướng dẫn của bản mới trên instance cũ mà chưa đối chiếu.

### 18.3. Bước 2 — Đọc query flags

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      "query.timeout": .["query.timeout"],
      "query.max-concurrency": .["query.max-concurrency"],
      "query.max-samples": .["query.max-samples"]
    }'
```

Kỳ vọng: giá trị thực tế được đọc và ghi lại. Nếu không có quyền vào endpoint, đánh dấu **NOT TESTED**, không giả định flags đã được set từ manifest cũ.

### 18.4. Bước 3 — Đọc config hiệu lực

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml'
```

**Không đăng full output lên ticket hoặc log truy cập rộng**: một số config có endpoint/credentials metadata nhạy cảm. Chỉ trích phần cần review như global query cost limits, scrape job limit fields, target selectors và retention.

Trên một **bản cấu hình staging đã được quản trị**, lệnh kiểm tra syntax:

```bash
promtool check config prometheus.yml
```

Không tự tải config production ra public workstation nếu vi phạm policy. `promtool PASS` chỉ chứng minh cú pháp/rules đạt tiêu chí tool, chưa chứng minh selector đúng hoặc query targets có data.

### 18.5. Bước 4 — Đo baseline TSDB

Trên PromQL Explore:

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Ghi theo đúng Prometheus instance/shard, thời gian và số liệu. Không cộng hai HA replicas rồi gọi là “một dataset duy nhất”.

### 18.6. Bước 5 — Đo baseline target samples

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

```promql
scrape_duration_seconds{job="checkout-api"}
```

Kiểm tra một vài targets, không mặc định mọi targets giống nhau. Ghi p95/số samples lớn nhất trong thời gian quan sát. Nếu job đang trả rỗng, xác nhận label `job` thực tế và target discovery trước khi suy “0 samples”.

### 18.7. Bước 6 — Kiểm tra targets và scrape errors

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'
```

Tìm Checkout target tương ứng; ghi:

- `scrapeUrl`/target labels.
- `health` và `lastError`.
- Thời gian scrape so với `scrape_timeout`.
- Có targets bị mất sau target relabeling hay không.

Nếu một limit đang gây fail, log/lastError cần hỗ trợ chẩn đoán. **Không gọi `/federate` với selector rộng** để “đếm toàn bộ metrics” khi chưa có capacity budget.

### 18.8. Bước 7 — Thử một instant query có scope hẹp

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'timeout=5s' \
  --data-urlencode 'stats=true'
```

Đây là query nhẹ vì scope theo một job giả định, không dùng wildcard metric selector. Ghi thời gian, số series kết quả và thống kê nếu API hỗ trợ. Nếu không có job này, vector rỗng là bình thường.

### 18.9. Bước 8 — Thử một range query hữu hạn

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="checkout-api"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:15:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=5s' \
  --data-urlencode 'limit=10'
```

Đây là ví dụ time window cố định **15 phút** với 16 evaluation points. Trong lab dùng ngày khác, thay bằng mốc có dữ liệu phù hợp. Thực hành đếm points theo công thức `floor((end-start)/step)+1`, không cần thử thực tế một range quá dài để chứng minh 30 ngày/15 giây là nhiều points.

### 18.10. Bước 9 — Kiểm tra optional query-cost, không tự bật tính năng

Nếu server/version đã bật experimental `query-cost`:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="checkout-api"}'
```

Nếu endpoint 404/không có feature, ghi **NOT AVAILABLE** và dùng những chỉ số/flags hiện hữu; **không bật experimental feature trên production chỉ để hoàn thành lab**.

Khi endpoint hoạt động, ghi `seriesTouched`, `samplesRead` estimate và phân biệt chúng với actual cost. Kiểm tra server `global.query_max_*` và hiệu lực runtime, không cho rằng estimate tự động chặn request.

### 18.11. Bước 10 — Phân tích ngưỡng sample limit trên giấy

Không tạo exporter output bất thường trong hệ thống thật. Giả định:

```text
Case A: raw=8.000, post metric relabel=7.500, sample_limit=10.000
Case B: raw=16.000, post metric relabel=9.000, sample_limit=10.000
Case C: raw=16.000, post metric relabel=11.000, sample_limit=10.000
```

**Đáp án:**

- A qua sample limit.
- B qua sample limit, nhưng raw body/parse vẫn có chi phí và body-size limit có thể chặn.
- C **toàn bộ scrape fail** vì post-relabel samples vượt ngưỡng; không chỉ ingest 10.000 samples đầu.

Ghi nhận cách alert `up=0`/lastError sẽ phân loại Case C; không cần tự tạo 16.000 samples để gây lỗi.

### 18.12. Bước 11 — Phân tích body/label/target limits trên giấy

Giả định:

```text
Uncompressed response body: 12MB, body_size_limit: 10MB
One sample labels:         41,   label_limit: 40
Targets after relabel:     55,   target_limit: 50
```

**Đáp án:** Các trường hợp này vượt giới hạn tương ứng, dẫn tới scrape/targets bị failed theo semantics đã học. **Không** trả “10MB đầu”, “40 labels đầu” hay “50 targets ưu tiên” như dữ liệu thành công. Việc giá trị nào được so trước trong một tình huống nhiều lỗi đồng thời có thể phụ thuộc pipeline/version, nhưng kết luận **vượt policy là thất bại** không thay đổi.

### 18.13. Bước 12 — Kiểm tra rule health và các query quan trọng

```promql
increase(prometheus_rule_evaluation_failures_total[15m])
```

```promql
increase(prometheus_rule_group_iterations_missed_total[15m])
```

Kết hợp HTTP:

```http
GET /api/v1/rules
GET /api/v1/alerts
```

Nếu có lỗi sau thay limit, điều tra biểu thức rule và ceiling; không dùng việc dashboard “có load được” làm bằng chứng alerts chắc chắn còn hoạt động.

### 18.14. Bước 13 — Kiểm tra network/auth và receivers

Trong review configuration/network policy:

- Prometheus API chỉ được truy cập qua path có auth/TLS hợp lệ?
- Có per-user/service rate limiting ở gateway/ingress?
- Query API/admin/lifecycle endpoints không công khai hơn mức cần?
- `--web.enable-admin-api` và write receivers có đang bật không có lý do?
- Nếu có OTLP/Remote Write clients, chúng có ingest quotas riêng không?
- Prometheus Pod chỉ có egress tới targets đã phê duyệt?

**Không chạy port scanning hoặc thử bypass auth** trên hệ thống không thuộc phạm vi được cấp quyền.

### 18.15. Bước 14 — Kiểm tra capacity và rollback

Ghi:

```text
Memory limit/headroom:
CPU throttling:
Disk/PVC free space:
Active series and ingest rate:
Query concurrency and timeout:
P95/P99 scrape samples:
Query-cost reason counts (if enabled):
Rule evaluation failures:
Versioned config/rollout:
Rollback owner and trigger:
```

Một policy đạt yêu cầu khi **giới hạn tải** mà vẫn duy trì critical scrape/rules và có đường rollback khi metrics hợp lệ bị chặn.

### 18.16. Bước 15 — Biên bản nghiệm thu

| Tiêu chí | Bằng chứng | Trạng thái |
| --- | --- | --- |
| Server/version và flags rõ | Buildinfo, status/flags | PASS/FAIL/NOT TESTED |
| Query limits đúng | Timeout/concurrency/samples | PASS/FAIL/NOT TESTED |
| query-cost được hiểu đúng | Feature enabled? Limit effective? | PASS/FAIL/NOT AVAILABLE |
| Query API scope hữu hạn | Query/time range/step/stats | PASS/FAIL/NOT TESTED |
| Scrape sample/size limits đúng | Config & post-relabel metrics | PASS/FAIL/NOT TESTED |
| Target/label limits đúng | Config, generated scrape jobs | PASS/FAIL/NOT TESTED |
| Exporters không quá cardinality budget | Active series, raw/post samples | PASS/FAIL/NOT TESTED |
| Rule evaluations healthy | Rule errors, missed iterations | PASS/FAIL/NOT TESTED |
| API/ingress protected | Auth/TLS/network policy review | PASS/FAIL/NOT TESTED |
| Push receivers có quotas riêng | Receiver config và telemetry | PASS/FAIL/N/A |
| RAM/disk headroom đủ | Container/PVC metrics | PASS/FAIL/NOT TESTED |
| Sự cố giả định được giải thích | Case A/B/C, body/target cases | PASS/FAIL |
| Có rollback & owner | Config diff, checklist/phê duyệt | PASS/FAIL/NOT TESTED |

**Không đánh dấu PASS cho runtime tests chưa thực hiện.** Lab thiết kế để cung cấp bằng chứng an toàn và có thể tái lập, không yêu cầu làm Prometheus production OOM/thất bại nhằm “kiểm chứng bảo mật”.

## 19. Bài tập vận dụng có đáp án

### Bài 1 — Ba giới hạn query bảo vệ các rủi ro khác nhau như thế nào?

Một Prometheus đặt:

```text
--query.timeout=30s
--query.max-concurrency=8
--query.max-samples=1000000
```

Mỗi flag chặn điều gì?

**Đáp án:** `timeout` giới hạn thời gian mỗi query, `max-concurrency` giới hạn số query engine executions đồng thời của **cả server**, còn `max-samples` giới hạn samples một query được load vào memory. Không flag nào tự cấm exporter xuất 1 triệu mẫu hoặc tự chia quota theo user/team.

### Bài 2 — `max-concurrency=8` có nghĩa mỗi user chạy tối đa tám queries không?

Có 100 người cùng dùng một Prometheus instance.

**Đáp án:** **Không.** Đây là trần **toàn query engine instance**, không phải hạn mức cho từng user. Nếu một team chiếm slots, others có thể chờ/timeout; cần gateway/query frontend có fairness/quota theo identity nếu yêu cầu multi-tenant.

### Bài 3 — Query 5 giây có thể OOM dù timeout 30 giây?

Một query đọc quá nhiều series và cấp phát bộ nhớ lớn ngay trong vài giây đầu.

**Đáp án:** Có thể. Timeout chỉ là deadline; nó không bảo đảm memory an toàn trước deadline. Cần `--query.max-samples`, query-cost controls khi hỗ trợ, giới hạn concurrency và memory headroom.

### Bài 4 — `--query.max-samples=1000000` có giới hạn 1 triệu samples/ngày không?

**Đáp án:** **Không.** Nó là giới hạn **samples load vào bộ nhớ per query**. Tổng samples ingest/ngày chịu scrape/push traffic và TSDB capacity; phải đánh giá riêng.

### Bài 5 — API `limit=10` có giúp query đọc tối đa 10 series?

Expression:

```promql
topk(10, sum by (pod) (rate(container_cpu_usage_seconds_total[5m])))
```

**Đáp án:** Không. `topk(10)` và API `limit=10` chủ yếu làm output có ít series hơn; query vẫn cần đọc/calculate các input series phù hợp trước khi biết top 10. Thêm selectors đúng scope và engine cost limits.

### Bài 6 — Điểm query_range 7 ngày với step 30 giây?

Khoảng start/end cách đúng 7 ngày, step=30s.

**Đáp án:**

```text
7 × 24 × 3600 / 30 + 1 = 20.161 evaluation timestamps
```

Nếu 1.000 series có sample ở mọi step, output lý thuyết có thể ~20,161 triệu points. Chi phí CPU/IO thực cần đo riêng vì engine có tối ưu, window overlaps và nhiều dạng mẫu.

### Bài 7 — Vì sao `query-cost` có thể bị cấu hình nhưng không hoạt động?

File có:

```yaml
global:
  query_max_series: 100000
  query_max_samples_read: 5000000
```

nhưng query vẫn không bị cost cap.

**Đáp án:** Các trường này chỉ được thực thi khi Prometheus có support và đã bật `--enable-feature=query-cost`. Phải kiểm tra version, flag, effective config và thử query nhẹ với API/metrics; không dùng một YAML snippet như bằng chứng policy đã bật.

### Bài 8 — query-cost estimate có tự chặn query trước khi chạy?

Estimator báo `estimated.samplesRead=10000000`, policy limit=5000000.

**Đáp án:** **Không nhất thiết bị reject chỉ vì estimate vượt.** Tài liệu Prometheus nói estimate là advisory, có thể over/under. Enforcement xảy ra khi **actual read/series touched** trong runtime vượt ngưỡng; estimator cũng có chi phí riêng.

### Bài 9 — Lỗi `422 cost_limit` khác `503 timeout`?

Người dùng chạy cùng query trên một Prometheus có query-cost bật.

**Đáp án:** `422 cost_limit` thường nghĩa query vượt series/samples-read limits; `503 timeout` thường là deadline. Một số deadline hết trong quá trình loading data có thể biểu diễn dạng `422 execution/context deadline`; cần đọc `errorType/error` thực thay vì suy từ HTTP status đơn lẻ.

### Bài 10 — Có thể tự nâng `max_series` qua API request?

Server `query_max_series=100000`, client gửi `max_series=500000` khi query-cost bật.

**Đáp án:** Không. Client chỉ có thể **thắt nhỏ** ceiling; yêu cầu vượt mức server có thể bị `400 bad_data`, không âm thầm nới. API `timeout` có semantics riêng: giá trị lớn hơn effective ceiling bị cap.

### Bài 11 — Sau giảm query limits, recording rules lỗi

Một recording rule mỗi phút vốn đọc 2 triệu samples, còn `--query.max-samples=1000000`.

**Đáp án:** Rule có thể **bị từ chối** như query thông thường, làm recording metric stale/missing và ảnh hưởng alerts. Tối ưu rule hoặc đặt budget đã đo có headroom; kiểm tra `prometheus_rule_evaluation_failures_total` và missed iterations. Không coi ít alerts hơn là thành công.

### Bài 12 — Tính tổng ingest rate khi mọi targets dưới sample limit

Một job có 100 targets, mỗi target 8.000 samples/30 giây, sample limit 10.000.

**Đáp án:**

```text
100 × 8.000 = 800.000 samples/cycle
800.000 / 30 ≈ 26.667 samples/second
```

Mỗi target có thể **pass sample limit** nhưng tổng ingest vẫn lớn. Cần target limits, query/storage capacity và metric/cardinality governance.

### Bài 13 — Raw samples 15.000, post-relabel 9.000

`sample_limit=10000`, exporter xuất 15.000 samples, metric relabeling drop còn 9.000.

**Đáp án:** Không vượt **sample_limit** vì nó tính sau metric relabeling. Tuy nhiên HTTP body/network/parser vẫn phải xử lý phần đầu vào, và `body_size_limit`/parser errors có thể khiến scrape fail vì lý do khác.

### Bài 14 — Post-relabel 10.001, sample limit 10.000

Một target có 10.001 samples sau metric relabeling.

**Đáp án:** **Toàn bộ scrape bị coi là failed**, không nhận 10.000 samples đầu, không phải drop riêng mẫu thứ 10.001. Xem Targets lastError và sửa nguồn hoặc budget; có thể ảnh hưởng `up` và staleness của series.

### Bài 15 — Label limit có ngăn một triệu `user_id` khác nhau?

Mỗi sample chỉ có 8 labels, `label_limit=40`.

**Đáp án:** **Không.** Label limit kiểm soát **số labels trên mỗi sample**, không kiểm soát số values của một label. `user_id` unique tạo nhiều series dù label count thấp; sửa instrumentation/loại IDs theo privacy và cardinality policy.

### Bài 16 — Uncompressed body vượt limit, dù response nén nhỏ

Exporter gửi gzip 1MB, nhưng sau giải nén body là 12MB. `body_size_limit: 10MB`.

**Đáp án:** Scrape có thể **bị từ chối** vì limit áp trên **uncompressed response body**, không phải compressed payload size. Không sửa bằng metric relabeling vì bước này đã diễn ra quá muộn để tránh body-size cap.

### Bài 17 — Label length limit đếm ký tự hay bytes?

Một label value chứa rất nhiều ký tự Unicode nhiều bytes; policy đặt `label_value_length_limit: 1024`.

**Đáp án:** Giới hạn tính **bytes UTF-8**, không phải 1.024 Unicode code points. Một string 800 ký tự có thể dài hơn 1.024 bytes; nếu sample sau relabel vượt limit, scrape fail.

### Bài 18 — `target_limit=50` có giữ 50 targets đầu không?

Kubernetes discovery thấy 65 unique targets sau target relabeling.

**Đáp án:** Không có cơ chế lựa chọn “top 50” theo ngữ nghĩa load balancing. Prometheus đánh dấu targets failed/không scrape theo behavior khi vượt target limit; cần sửa discovery selectors hoặc budget đã được phê duyệt, không dựa vào thứ tự targets.

### Bài 19 — `keep_dropped_targets=100` giống `target_limit=100`?

**Đáp án:** **Không.** `keep_dropped_targets` chỉ giới hạn số dropped targets được giữ lại trong memory để debug; không chặn 1.000 active targets còn lại sau relabel. `target_limit` mới kiểm soát targets được chấp nhận trong scrape pool.

### Bài 20 — Target relabeling và metric relabeling khác nhau thế nào?

Team muốn chặn không scrape các Pods ngoài namespace Checkout.

**Đáp án:** Dùng **target discovery selectors/target relabeling** để loại targets trước HTTP request. `metric_relabel_configs` chỉ drop samples sau khi response đã được nhận và parse, nên vẫn phải chi trả exporter/network/parse cost.

### Bài 21 — Vì sao bỏ nhãn `instance` có thể nguy hiểm?

Hai Pods phát cùng metric `http_requests_total`, chỉ khác `instance`.

**Đáp án:** Bỏ `instance` trước ingest có thể làm hai nguồn thành cùng metric name + label set, gây duplicate/out-of-order samples hoặc sai số. Giữ identity và tổng hợp bằng `sum by(service)(rate(...[5m]))` sau khi tính rate per counter series.

### Bài 22 — Scrape `up=0` có nghĩa ứng dụng chắc chắn chết?

Exporter HTTP trả 200 nhưng Prometheus báo `sample limit exceeded`.

**Đáp án:** Không. Target scrape thất bại do guardrail, không nhất thiết app down. Phải dùng Targets `lastError`, scrape metrics và logs để phân biệt exporter availability với policy rejection. Tuy vậy monitoring **đang thiếu dữ liệu**, vẫn cần alert.

### Bài 23 — Khi target bị xóa khỏi discovery, `up==0` có bắt được không?

Một ServiceMonitor bị sửa selector khiến toàn bộ Checkout targets biến mất.

**Đáp án:** Series `up` có thể trở nên **vắng/stale**, không hiện `0` cho target bị xóa. Cần inventory/expected targets hoặc `absent(up{job="checkout-api"})` cho toàn job với giới hạn của nó; không coi query `up==0` là giải pháp phát hiện mọi loại mất target.

### Bài 24 — Một job federation duy nhất có thể gây overload?

Prometheus đích scrape chỉ một endpoint `/federate`, nhưng `match[]` rất rộng và source trả 500.000 series.

**Đáp án:** Có. Số **HTTP targets=1** không đồng nghĩa samples/body nhỏ. Cần narrow match selectors, preaggregate tại source, `sample_limit/body_size_limit` ở destination và bảo vệ source API. `match[]` do client tự chọn không phải ACL của source.

### Bài 25 — Vì sao scrape limits không chặn OTLP POST?

Prometheus bật `--web.enable-otlp-receiver`, remote client gửi 100.000 samples/giây. Job scrape có `sample_limit: 10000`.

**Đáp án:** OTLP receiver là **push ingestion**, không đi qua `scrape_configs.sample_limit`. Phải bảo vệ write endpoint/auth/TLS/network, ingestion rate quotas ở receiver/gateway/backend và quan sát Head/WAL/OOO; không tăng/giảm scrape sample limit để kiểm soát luồng push.

### Bài 26 — Grafana max data points có bảo đảm query nhẹ?

Panel giới hạn hiển thị 500 points, expression sum trên 2 triệu raw series.

**Đáp án:** Không. Max data points/step có thể giảm resolution/output, nhưng phép aggregation vẫn có thể đọc số lượng rất lớn input series. Phải scope vector selectors, dùng recording rules nếu phù hợp và giữ engine limits.

### Bài 27 — Retention size có thay thế memory/head series budget?

Prometheus có PVC 100Gi và retention size 70GB nhưng Head series tăng từ 200.000 lên 2 triệu trong một giờ.

**Đáp án:** Không. Retention chủ yếu quản lý TSDB blocks/lịch sử, không ngăn active Head series tăng đột biến; WAL/compaction còn cần headroom. Sửa instrumentation/cardinality, query/ingest capacity và monitor RAM/disk, không chỉ giảm retention.

### Bài 28 — Hai HA replicas có làm số series lỗi bớt nguy hiểm?

Một exporter bị lỗi tạo một triệu series, Prometheus có `replicas: 2`.

**Đáp án:** Hai replicas thường scrape cùng targets, nên mỗi replica có thể cùng chịu overload; HA **nhân thêm chi phí** nếu cả hai ingest lỗi. Sửa exporter và áp guardrails, không coi replicas là biện pháp giảm cardinality.

### Bài 29 — Dynamic labels và route template

Ứng dụng đang dùng:

```text
route="/orders/10001"
route="/orders/10002"
route="/orders/10003"
...
```

Nên làm gì?

**Đáp án:** Instrument **route template** `/orders/{orderId}` hoặc nhóm endpoint hợp lý; giữ order IDs trong tracing/logs nếu có nhu cầu và được phép, không làm metric labels. Bổ sung sample/body/cardinality guardrails như lớp dự phòng.

### Bài 30 — Ưu tiên điều tra sau khi siết giới hạn gây mất alerts

Sau deploy query-cost limits, Grafana một số panel timeout; `prometheus_rule_evaluation_failures_total` tăng; một exporter Checkout có `up=0` và `lastError` chỉ ra sample limit.

**Đáp án:** Đây là **hai đường sự cố riêng**:

1. **Query/rule path:** kiểm tra giới hạn `query_max_*`, actual cost, timeout, rule-group errors, scopes, roll back/tối ưu nếu critical alerts bị fail.
2. **Scrape path:** kiểm tra exporter label/sample growth, post-metric-relabel sample count và target limit; xem vừa đổi instrumentation/selector không.
3. **Capacity:** xem TSDB Head, CPU/RAM, WAL/PVC để đánh giá tổng tải.
4. **Observability:** bảo đảm còn alert scrape failure/rule evaluation failure độc lập.
5. **Change control:** phân tách rollback và owner cho hai thay đổi, không tăng mọi giới hạn vô thời hạn để che triệu chứng.

Một biểu đồ xanh hoặc API HTTP 200 **không đủ chứng minh monitoring khỏe** nếu một query/rule hoặc toàn bộ scrape đã bị chặn.

## 20. Checklist production, quyết định nhanh và tài liệu tham khảo

### 20.1. Checklist trước khi bật hoặc thay đổi giới hạn

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Mục tiêu bảo vệ được nêu rõ? | Biết đang chặn query overload, scrape explosion, push ingress hay disk pressure |
| Owner rõ? | Platform owner, service owner, SRE/on-call và người phê duyệt |
| Phạm vi version chính xác? | Prometheus binary, Operator/CRD, Grafana, backend version được ghi |
| Đã đo baseline? | Query p95/p99, scrape samples, Head series, ingest/s, CPU/RAM/PVC |
| Critical alerts/rules được kiểm kê? | Có danh sách các rule groups cần bảo đảm không bị chặn |
| `--query.timeout` có headroom? | Không timeout queries/rules hợp lệ dưới tải nền |
| `--query.max-concurrency` hợp lý? | Bảo vệ CPU/RAM nhưng không queue vô hạn |
| `--query.max-samples` phù hợp? | Test query memory budget, hiểu fail per query |
| Không nhầm query limits với scrape limits? | Query limits không bảo vệ exporter response |
| `query-cost` có thật sự enabled? | Nếu dùng, feature flag + global limits có hiệu lực |
| Experimental options được review? | Hỗ trợ version, canary, rollback và test rule impact |
| `query_max_series` có budget? | Limit series loaded được đo, không chỉ số output |
| `query_max_samples_read` có budget? | Số samples đọc có đo/được chặn khi runtime vượt |
| `query_max_duration` đã cân đối? | Rule queries và dashboard không bất ngờ fail |
| Query API `limit` hiểu đúng? | Cắt result series, không phải input cost cap |
| Query API `timeout` hiểu đúng? | Không thể nới effective server ceiling |
| Dashboard time range có policy? | Không mặc định 30–90 ngày cho mọi panel |
| Query_range step có policy? | Không dùng resolution dày hơn use case |
| Query selectors đúng scope? | Cluster/namespace/service/job đã lọc từ đầu |
| Query joins đúng semantics? | One-to-one keys/uniqueness được xác minh |
| Recording rules có cost owner? | Preaggregation có budget, label contract và rule health |
| Scrape sample limit theo job/target? | Đo per-target baseline và peak; không nhầm tổng job |
| `body_size_limit` theo version? | Có headroom và biết uncompressed semantics |
| Label count/length limits hợp lý? | Không reject các nhãn hợp lệ vô cớ |
| `target_limit` theo discovery scope? | Không để job tự chọn vượt nhiều targets |
| `keep_dropped_targets` hiểu đúng? | Chỉ giữ metadata dropped targets, không là active target limit |
| Scrape timeout dưới interval? | Có thời gian xử lý response và network headroom |
| Target relabeling loại targets sớm? | Không scrape namespaces/Services ngoài policy |
| Metric relabeling không dùng để che response quá lớn? | Hiểu nó diễn ra sau scrape/parse |
| `labeldrop` không làm mất identity? | Không collide hai Pod/cluster/instance thật |
| High-cardinality labels bị hạn chế? | Không có raw URL/order ID/user ID/request ID trong metrics |
| Histogram budgets được tính đúng? | Buckets, `+Inf`, sum/count, instance/route/status dimensions |
| ServiceMonitor selectors/RBAC được kiểm soát? | Không team nào tự scrape mọi namespace không review |
| Operator enforced limits có hiệu lực? | Generated config, Targets API xác nhận |
| Query flags Operator được sinh đúng? | Không sửa StatefulSet trực tiếp, không có argument conflicts |
| API auth/TLS/network hoạt động? | Prometheus query endpoints không exposed ngoài policy |
| Per-user/team rate limits nếu cần? | Gateway/query frontend có fairness và audit theo identity |
| Admin API/lifecycle/write receiver hạn chế? | Mặc định tắt trừ khi có use case có auth |
| OTLP/Remote Write push path có guardrails riêng? | Không trông chờ scrape sample_limit chặn POST |
| Quota/tenancy có bằng chứng? | Backend support, không suy từ Prometheus server chung |
| CPU/RAM requests/limits có headroom? | Không OOMKilled hoặc throttle rules quá mức |
| WAL/Head/blocks/PVC được đo? | Không dùng retentionSize như hard cap toàn disk |
| TSDB retention theo đúng version? | CR hoặc config được sinh phù hợp, data retention có kiểm chứng |
| HA/sharding cost được tính? | Không nhân đôi series do HA hoặc thiếu query aggregation |
| Dashboard có cảnh báo data missing? | Không biến missing scrape thành giá trị 0 |
| Rule evaluation failures được alert? | Có cảnh báo independent cho failures/missed iterations |
| Scrape failure được phân loại? | LastError chỉ ra sample/body/label/timeout/network |
| Query rejection được theo dõi? | Rejected reasons/logs/stats có owner xử lý |
| Runbook có rollback? | Có versioned config, người phê duyệt và trigger rollback |
| Lab không gây tải phá hoại? | Chỉ read-only, tính thử limits trên giấy hoặc sandbox được cấp quyền |
| Tuyên bố PASS dựa trên evidence? | HTTP status, metrics, labels, rules, capacity và bảo mật đều được kiểm tra |

### 20.2. Bảng “nên dùng giới hạn nào?” theo tình huống

| Câu hỏi | Lớp phòng vệ ưu tiên |
| --- | --- |
| Một query đọc nhiều samples và tăng RAM? | `--query.max-samples`, query-cost `query_max_samples_read` nếu có, scope query |
| Một query chạy mãi, gây CPU load? | `--query.timeout`, `query_max_duration` nếu có, tối ưu PromQL |
| Quá nhiều queries đồng thời? | `--query.max-concurrency`, gateway rate limits, workload isolation |
| Người dùng query lịch sử quá xa/quá dày? | Range/step policy ở client/query frontend và engine budgets |
| Một exporter trả quá nhiều samples? | Fix instrumentation, `sample_limit`, metric relabeling có chọn lọc |
| Một exporter trả body quá lớn? | `body_size_limit`, tối ưu/exporter/filter tại nguồn |
| Một sample có 100 labels hoặc rất dài? | `label_limit`, label name/value length limits, SDK policy |
| Discovery bất ngờ thêm 1.000 Pods? | ServiceMonitor selectors, target relabeling, `target_limit` |
| Một label có hàng triệu giá trị ngắn? | Fix instrumentation/route templates, cardinality budgets |
| Remote Write/OTLP clients POST quá nhiều? | Receiver/gateway/tenant ingest limits, auth/TLS/network |
| TSDB Head tăng mạnh dù query nhẹ? | Source series policy, scrape scope, memory sizing |
| Disk/WAL gần đầy? | Ingest budgets, TSDB retention/size và PVC/IOPS headroom |
| Critical alerts fail sau khi siết limit? | Rule error monitoring, query scope, retest/canary/rollback |
| HTTP API bị spam từ nhiều users? | Authentication, per-user rate limits, network segmentation |

### 20.3. Tóm tắt bằng mô hình “phòng vệ nhiều lớp”

```text
                   NGƯỜI DÙNG / DASHBOARD
                            │
                Auth / TLS / rate-limit
                            │
                 Query engine budgets
            timeout / concurrency / samples
                 query-cost (nếu bật)
                            │
                            ▼
                      Prometheus TSDB
                      Head / WAL / blocks
                            ▲
              ┌─────────────┴─────────────┐
              │                           │
         PULL SCRAPE                  PUSH INGEST
              │                           │
     Target/metric relabeling        OTLP/Remote Write
     body/sample/label/target        receiver/gateway quotas
     limits                          auth/TLS
              │                           │
              └─────────────┬─────────────┘
                            ▲
              SDK / Exporter design
                stable labels + units
                no high-cardinality IDs
```

### 20.4. Sáu nguyên tắc không thể quên

1. **Query limits và scrape limits là hai lớp khác nhau.** `--query.max-samples` không giới hạn một exporter, còn `sample_limit` không bảo vệ PromQL khỏi query history nặng.
2. **Output limit không phải computation limit.** API `limit` và `topk()` có thể làm kết quả ít series nhưng không đảm bảo query đọc ít dữ liệu đầu vào.
3. **Vượt scrape limit thường làm *cả lần scrape thất bại*.** Cần thiết kế `up`, targets lastError, freshness và dashboard No Data phù hợp; không hiểu missing là zero.
4. **Chặn càng sớm càng tiết kiệm.** Selector/discovery và instrumentation tốt hơn lọc sau khi exporter đã tạo/gửi payload; metric relabeling vẫn hữu ích để giảm TSDB ingestion.
5. **Giới hạn cần có owner, baseline và headroom.** Một ngưỡng quá thấp có thể làm alert/rules mất dữ liệu; một ngưỡng quá cao không bảo vệ Prometheus khỏi quá tải. Experimental query-cost phải được bật đúng version và thử tác động lên rules.
6. **Bảo mật và vận hành không tách rời.** Auth/TLS, rate limits, tenant boundaries, Kubernetes resources và TSDB retention cần đồng thời với query/scrape budgets. Không có “một flag thần kỳ” bảo vệ mọi bề mặt.

### 20.5. Kết luận

Giới hạn tài nguyên không phải cách để “mặc kệ metrics sai”. Mục tiêu là **ngăn một truy vấn, một exporter hoặc một consumer làm mất tính sẵn sàng của toàn nền tảng metrics**, đồng thời giữ khả năng nhận diện nguồn gây lỗi và phục hồi dữ liệu đúng.

Một cấu hình production đáng tin phải trả lời:

- Những workloads nào được ưu tiên khi query engine bận?
- Một query được phép đọc bao nhiêu samples và kéo dài bao lâu?
- Một scrape target được phép phát bao nhiêu samples/bytes/labels?
- Khi vượt giới hạn, ai được báo, thông tin lỗi nào sẽ được dùng?
- Dữ liệu nào có nguy cơ stale và alert nào vẫn phải hoạt động?
- Có bằng chứng rằng guardrails thật sự hiệu lực trên process/runtime đang chạy không?

Nếu trả lời các câu hỏi này bằng **số đo, limit semantics, runbook và quyền sở hữu rõ ràng**, hệ thống Prometheus sẽ bền vững hơn trước cả truy vấn vô tình tốn kém lẫn sự bùng nổ dữ liệu do instrumentation lỗi.

### Tài liệu tham khảo chính thức

- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): denial of service, threat boundaries, trách nhiệm vận hành và tài nguyên.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-concurrency`, `--query.max-samples`, web flags và storage options.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape limits, target/metric relabeling, `global.query_max_*` và TSDB retention trong những bản mới.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental `query-cost`, enforcement, metrics, hạn chế và yêu cầu bật.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `query/query_range`, `timeout`, `limit`, stats, cost endpoints, query error types và Targets/Status.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): vector/range selectors, lookback và query time semantics.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `topk` (qua operators), range functions và histograms.
- [Prometheus — Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, `topk`, matching keys và high-cardinality joins.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): grouping, evaluation, biểu thức và cải thiện query lặp lại.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert evaluation, `for` và dữ liệu thiếu.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): Head, WAL, blocks, compaction, retention và disk limitations.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/): lựa chọn metrics, labels và exporters có chi phí hợp lý.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): naming, units và quản lý cardinality.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `Prometheus.spec.enforced*Limit`, ServiceMonitor limits, CRDs và additionalArgs.
- [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/): selectors, generated config và Targets diagnosis.
- [Kubernetes — Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, OOM và scheduling.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): giới hạn ingress/egress cho Prometheus và exporters.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): query time range, step, resolution và dashboard use.
