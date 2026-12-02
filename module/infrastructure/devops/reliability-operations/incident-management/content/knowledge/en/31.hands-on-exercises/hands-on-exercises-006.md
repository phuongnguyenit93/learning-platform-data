# Điều tra giả thuyết bằng metrics, logs và traces

Trong incident, một biểu đồ lỗi tăng chỉ cho biết có điều bất thường; nó chưa giải thích nguyên nhân. Log có thể cho thấy một request thất bại nhưng không cho biết request đã chờ ở dependency nào. Trace có thể chỉ ra một span chậm, nhưng nếu không đối chiếu với metrics và các request khác thì một trace đơn lẻ chưa chứng minh đó là vấn đề phổ biến. Điều tra tốt kết hợp ba góc nhìn: metrics cho biết xu hướng và phạm vi, logs cho biết sự kiện cụ thể, traces cho biết đường đi và thời gian của một request xuyên qua các thành phần.

Bài thuộc chương **Bài thực hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Đây là lab điều tra một incident checkout giả lập bằng metrics, logs và distributed traces. Người học sẽ xác định phạm vi, tạo giả thuyết có thể kiểm chứng, truy vấn telemetry, liên kết request qua correlation/trace ID, so sánh evidence ủng hộ và bác bỏ, rồi viết kết luận có mức độ tin cậy và đề xuất bước tiếp theo.

> **Nguyên tắc:** Bắt đầu từ symptom và câu hỏi có thể kiểm chứng. Không chọn root cause trước rồi tìm dữ liệu xác nhận nó. Metrics, logs và traces phải có cùng service, environment, time window và scope khi so sánh. Một observation đơn lẻ là manh mối; kết luận cần nhiều nguồn evidence độc lập và phải nêu rõ phần còn chưa biết.

Toàn bộ tên service, ID, log, trace, số liệu và truy vấn trong bài là dữ liệu mô phỏng. Thực hiện lab trong sandbox hoặc trên bộ dữ liệu giả lập; không chạy mutation, restart, rollback hay query dữ liệu khách hàng production.

## 1. Mục tiêu học tập

Sau lab, người học có thể:

- Xác nhận incident signal, time window và phạm vi bị ảnh hưởng;
- Đọc error rate, request volume, p95/p99 latency và saturation metrics;
- Phân nhóm theo version, region và outcome để tránh che khuất cohort lỗi;
- Tìm log có cấu trúc và liên kết sự kiện bằng correlation ID;
- Đọc trace waterfall, phân biệt span duration với dependency wait;
- Viết nhiều giả thuyết có thể bác bỏ;
- Dùng evidence để tăng/giảm confidence thay vì khẳng định sớm;
- Phân biệt symptom, contributing factor và root cause;
- Đề xuất mitigation an toàn và metric dùng để xác minh;
- Viết investigation summary có nguồn, timestamp, unknowns và next action.

## 2. Kết quả cần nộp

Hoàn thành lab khi có đủ các artefact:

1. **Incident snapshot:** symptom, thời điểm bắt đầu, service/region/version và impact đã xác minh;
2. **Metric findings:** truy vấn, time window, sample count và kết quả;
3. **Log findings:** query, event/correlation IDs và các sự kiện liên quan;
4. **Trace findings:** trace ID, span chậm, duration và dependency;
5. **Hypothesis matrix:** giả thuyết, evidence ủng hộ, evidence phản bác, confidence;
6. **Conclusion:** nguyên nhân có bằng chứng hỗ trợ, giới hạn và unknowns;
7. **Next actions:** mitigation/validation đề xuất, owner role và checkpoint;
8. **Incident update:** bản tóm tắt ngắn cho IC hoặc technical lead.

Không cần tìm một câu trả lời duy nhất bằng mọi giá. Nếu evidence chưa đủ, kết luận đúng là “chưa xác định”, kèm bước kiểm chứng tiếp theo.

## 3. Bối cảnh lab: checkout suy giảm sau canary

Một bản phát hành checkout API vừa mở rộng canary tại region `ap-southeast`. Vài phút sau, monitoring ghi nhận error ratio và latency tăng. Nhóm ứng cứu cần xác định:

- Sự cố ảnh hưởng service/region/version nào?
- Có phải toàn bộ checkout hay chỉ canary cohort?
- Request chậm ở application, database hay payment provider?
- Có bằng chứng về connection pool saturation không?
- Deployment/config change có liên quan không?
- Có đủ evidence để đề xuất pause rollout và phục hồi config không?

### 3.1. Kiến trúc giản lược

```mermaid
flowchart LR
    U["Client"] --> G["API Gateway"]
    G --> C["Checkout API"]
    C --> D["PostgreSQL"]
    C --> P["Payment Provider"]
    C --> O["Order Service"]
    M["Metrics"] -.-> C
    L["Structured Logs"] -.-> C
    T["Distributed Traces"] -.-> C
```

Trong lab, metrics, logs và traces đều có labels/attributes mô phỏng cho service `checkout-api`, environment `production-sim`, region `ap-southeast` và version.

### 3.2. Initial incident report

```text
[EXERCISE DATA]
10:02 UTC — Alert checkout_5xx_ratio fired.
10:03 UTC — p95 latency is above the service objective.
10:04 UTC — A canary rollout expanded from 5% to 20%.
10:05 UTC — Customer impact is not yet confirmed.
Incident ID: INC-LAB-042
Service: checkout-api
Environment: production-sim
Region: ap-southeast
```

Initial report là trigger điều tra, chưa phải kết luận về nguyên nhân.

## 4. Quy tắc làm việc với telemetry

Trước khi truy vấn, thống nhất:

| Thuộc tính | Giá trị lab |
|---|---|
| Incident ID | `INC-LAB-042` |
| Service | `checkout-api` |
| Environment | `production-sim` |
| Region | `ap-southeast` |
| Thời điểm bắt đầu | Khoảng 10:02 UTC |
| So sánh | 09:45–10:00 UTC với 10:00–10:15 UTC |
| Canary version | `v2.18.4` |
| Stable version | `v2.18.3` |

Dùng UTC cho mọi timestamp. Khi truy vấn từng nguồn, ghi lại query và thời điểm lấy dữ liệu. Nếu metric dùng cửa sổ 5 phút nhưng log search dùng 15 phút, phải ghi rõ để tránh so sánh sai.

Không đưa email, user ID, payment token hoặc payload cá nhân vào truy vấn chia sẻ. Dùng trace/correlation ID giả lập.

## 5. Bước 1 — Xác nhận symptom bằng metrics

Bắt đầu với các câu hỏi:

- Request volume có thay đổi không?
- Error ratio tăng từ khi nào?
- p95/p99 latency thay đổi ra sao?
- Vấn đề có giới hạn ở một region hoặc version?
- Sample count có đủ để diễn giải percentile?

Không bắt đầu bằng CPU hoặc memory nếu symptom ban đầu là checkout errors. Trước hết xác nhận user-facing symptom và phân bố theo cohort.

### 5.1. Dataset metrics tổng hợp

Khoảng 10:05 UTC, dữ liệu mô phỏng theo version:

| Metric | Stable `v2.18.3` | Canary `v2.18.4` |
|---|---:|---:|
| Traffic share | 80% | 20% |
| Request rate | 600 req/s | 150 req/s |
| 5xx ratio | 0,4% | 18% |
| p50 latency | 180 ms | 820 ms |
| p95 latency | 260 ms | 2.400 ms |
| p99 latency | 480 ms | 4.800 ms |
| DB pool active | 36/40 | 10/10 |
| DB pool wait p95 | 12 ms | 1.650 ms |
| PostgreSQL query p95 | 18 ms | 19 ms |
| Payment provider p95 | 120 ms | 122 ms |

Dữ liệu database-wide bổ sung: CPU PostgreSQL là 45% so với baseline 42%; lock-wait p95 là 4 ms so với baseline 3 ms. Hai chỉ số này chưa cho thấy database-wide saturation rõ trong cửa sổ mô phỏng.

Dữ liệu gợi ý canary cohort có symptom mạnh hơn stable cohort. Pool của canary chạm giới hạn và wait time cao; query duration và payment latency gần như không đổi. Đây là manh mối, chưa phải bằng chứng cuối cùng.

### 5.2. Truy vấn PromQL: error ratio theo version

```promql
sum by (version) (
  rate(http_requests_total{
    service="checkout-api",
    environment="production-sim",
    region="ap-southeast",
    status=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    service="checkout-api",
    environment="production-sim",
    region="ap-southeast"
  }[5m])
)
```

**Câu hỏi:** Version nào có error ratio cao? Tỷ lệ đó có cùng thời điểm canary mở rộng không? Hãy ghi query window và sample volume.

### 5.3. Truy vấn p95 theo version

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_request_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim",
      region="ap-southeast"
    }[5m])
  )
)
```

Đây là ví dụ cho classic Prometheus histogram. Chỉ cộng bucket khi metric semantics và bucket boundaries tương thích. Không lấy trung bình p95 của từng pod.

### 5.4. Kiểm tra pool wait và query duration

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(db_pool_acquire_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim"
    }[5m])
  )
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(db_query_duration_seconds_bucket{
      service="checkout-api",
      environment="production-sim"
    }[5m])
  )
)
```

**Diễn giải:** Nếu pool acquisition wait tăng mạnh nhưng query execution time vẫn bình thường, thời gian bị tiêu tốn trước khi lấy được connection. Cần xác minh với traces và logs.

### 5.5. Bài tập metrics

1. Ghi version có error ratio cao nhất;
2. So sánh p50, p95 và p99 giữa stable/canary;
3. Xác định metric nào cho thấy saturation;
4. So sánh DB pool wait với DB query duration;
5. Kiểm tra payment provider có dấu hiệu suy giảm không;
6. Ghi ít nhất một điều chưa thể kết luận chỉ từ metrics.

## 6. Bước 2 — Khoanh vùng theo thời gian và cohort

Dùng deployment marker và time series để kiểm tra tương quan:

- Error ratio bắt đầu tăng trước hay sau khi canary mở rộng?
- Stable và canary có cùng xu hướng?
- Region khác có cùng symptom không?
- Có traffic spike hoặc thay đổi request mix không?
- Sample count có đủ để so sánh?

### 6.1. Timeline giả lập

| Time UTC | Event |
|---|---|
| 09:45 | Baseline stable, canary 5% |
| 10:00 | Canary bắt đầu mở rộng |
| 10:02 | 5xx alert |
| 10:04 | Canary đạt 20% |
| 10:05 | p95/p99 canary tăng rõ |
| 10:07 | Pool wait p95 vượt guardrail |
| 10:10 | Điều tra đang diễn ra |

Sự kiện deployment xảy ra trước symptom không chứng minh deployment là nguyên nhân. Cần tìm cơ chế kỹ thuật liên kết change với symptom.

### 6.2. So sánh region và version

Nếu chỉ region `ap-southeast` bị ảnh hưởng, hãy kiểm tra:

- Version distribution của region đó;
- Config/secret/feature flag theo region;
- Traffic routing;
- Dependency endpoints;
- Capacity và database topology.

Không gộp các region vào một query tổng nếu có thể làm mất cohort đang lỗi.

## 7. Bước 3 — Tìm log có cấu trúc

Log giúp xác định request nào thất bại, event nào xảy ra và context tại thời điểm đó. Ưu tiên structured fields như:

- `timestamp`;
- `service`, `environment`, `region`, `version`;
- `level`, `event`, `error_code`;
- `trace_id`, `span_id`, `correlation_id`;
- `dependency`, `duration_ms`;
- `retry_count`, `pool_wait_ms`;
- `incident_id` nếu hệ thống gắn được.

Không dựa chỉ vào tìm kiếm chuỗi `error`. Log cần đủ context để liên kết với metric và trace.

### 7.1. Log sample

```json
{
  "timestamp": "2026-12-01T10:07:14.218Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "db_pool_wait_timeout",
  "error_code": "POOL_ACQUIRE_TIMEOUT",
  "pool_active": 10,
  "pool_max": 10,
  "pool_wait_ms": 2000,
  "trace_id": "tr-lab-7f31",
  "span_id": "sp-lab-021",
  "correlation_id": "co-lab-1042",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T10:07:14.221Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "request_completed",
  "route": "POST /checkout",
  "status_code": 503,
  "duration_ms": 2018,
  "trace_id": "tr-lab-7f31",
  "correlation_id": "co-lab-1042",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T10:07:14.230Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.4",
  "event": "db_pool_config_loaded",
  "pool_max": 10,
  "config_revision": "cfg-lab-882",
  "trace_id": "tr-lab-config",
  "incident_id": "INC-LAB-042"
}
```

```json
{
  "timestamp": "2026-12-01T09:58:02.104Z",
  "level": "INFO",
  "service": "checkout-api",
  "environment": "production-sim",
  "region": "ap-southeast",
  "version": "v2.18.3",
  "event": "db_pool_config_loaded",
  "pool_max": 40,
  "config_revision": "cfg-lab-871",
  "trace_id": "tr-lab-config-stable",
  "incident_id": "INC-LAB-042"
}
```

Log cho thấy canary chờ connection tới timeout khi pool active bằng max. Cần kiểm tra xem đây là vài request đơn lẻ hay pattern phổ biến, và so sánh config với stable version.

### 7.2. Ví dụ truy vấn LogQL

```logql
{service="checkout-api", environment="production-sim", region="ap-southeast", version="v2.18.4"}
| json
| event="db_pool_wait_timeout"
```

Tìm theo correlation ID:

```logql
{service="checkout-api", environment="production-sim"}
| json
| correlation_id="co-lab-1042"
```

So sánh cấu hình pool đã nạp giữa các version:

```logql
{service="checkout-api", environment="production-sim", event="db_pool_config_loaded"}
| json
```

Cú pháp phụ thuộc log backend và parser. Nếu hệ thống dùng Elasticsearch/OpenSearch, Splunk hoặc công cụ khác, chuyển điều kiện tương đương theo schema thực tế.

### 7.3. Bài tập logs

1. Tìm log `db_pool_wait_timeout` trong canary;
2. Lọc theo `version`, `region` và time window;
3. Lấy `trace_id` và `correlation_id` của một request;
4. Tìm event `db_pool_config_loaded`;
5. So sánh `pool_max` giữa stable và canary;
6. Ghi nguồn, timestamp và giới hạn của kết quả.

## 8. Bước 4 — Dùng trace để xác định request chậm ở đâu

Distributed trace cho biết một request đi qua các service/span nào và thời gian được tiêu tốn ở đâu. Đọc waterfall theo thứ tự:

1. Root span: route và tổng duration;
2. Child spans: dependency và operation;
3. Span duration: thời gian thực hiện/đợi trong operation;
4. Events/attributes: timeout, retry, pool wait, status;
5. Parent-child relation: span nào nằm trong critical path.

Không cộng duration của các span song song một cách máy móc. Root span thường phản ánh elapsed time của request; child spans có thể chồng lấn.

### 8.1. Trace sample

```text
Trace ID: tr-lab-7f31
Root: POST /checkout                         2,310 ms
  middleware/auth                               8 ms
  order.validate                               15 ms
  db.pool.acquire                            1,620 ms
  db.query INSERT checkout_orders              22 ms
  payment.authorize                            138 ms
  response.serialize                             5 ms
  remaining application work                  502 ms
```

Các span có thể chồng lấn hoặc chứa thời gian con; bảng này là waterfall minh họa. Điểm đáng chú ý là `db.pool.acquire` chiếm phần lớn elapsed time, trong khi query và payment span ngắn.

### 8.2. Span attributes

```json
{
  "trace_id": "tr-lab-7f31",
  "span_id": "sp-lab-021",
  "parent_span_id": "sp-lab-root",
  "name": "db.pool.acquire",
  "service": "checkout-api",
  "version": "v2.18.4",
  "duration_ms": 1620,
  "status": "ERROR",
  "attributes": {
    "db.system": "postgresql",
    "db.pool.max": 10,
    "db.pool.active": 10,
    "db.pool.wait_ms": 1620
  },
  "events": [
    {
      "name": "connection_acquire_timeout",
      "timestamp": "2026-12-01T10:07:14.218Z"
    }
  ]
}
```

### 8.3. Bài tập traces

1. Mở trace `tr-lab-7f31`;
2. Xác định root duration;
3. Xác định span chiếm nhiều thời gian nhất trên critical path;
4. So sánh `db.pool.acquire` với `db.query` và `payment.authorize`;
5. Kiểm tra attributes có khớp log không;
6. Tìm một trace từ stable version để đối chiếu;
7. Ghi rõ trace đại diện cho một request, không tự suy rộng thành toàn bộ traffic.

## 9. Bước 5 — Tạo hypothesis matrix

Dùng evidence để so sánh nhiều khả năng. Không ghi một giả thuyết là root cause trước khi kiểm tra alternative explanations.

| ID | Giả thuyết | Evidence cần tìm | Điều làm giả thuyết yếu đi |
|---|---|---|---|
| H1 | PostgreSQL bị quá tải | CPU, locks, query duration, connection saturation | CPU/query/lock bình thường, wait chủ yếu ở app pool |
| H2 | Payment provider chậm | Provider latency/errors, payment spans | Provider p95 ổn định, span ngắn |
| H3 | App DB connection pool quá nhỏ | Pool active/max, acquire wait, config diff, trace | Pool còn capacity, acquire wait thấp |
| H4 | Traffic spike gây quá tải | Request rate, concurrency, workload mix | Canary traffic thấp hơn stable, chỉ canary lỗi |
| H5 | Region/network issue | Regional errors, network spans, cross-service impact | Stable cohort cùng region khỏe, network spans bình thường |
| H6 | Release gây regression | Version breakdown, deployment marker, config/artifact diff | Stable và canary có symptom như nhau hoặc không có thay đổi liên quan |

Mỗi hypothesis cần có dự đoán có thể kiểm chứng. Ví dụ H2 dự đoán payment span/metrics tăng; nếu payment latency không đổi thì confidence giảm.

## 10. Bước 6 — Xây dựng chuỗi evidence

Một kết luận mạnh hơn khi nhiều nguồn độc lập cùng chỉ về một cơ chế:

| Evidence | Nguồn | Observation | Ý nghĩa |
|---|---|---|---|
| E1 | Metrics | Canary error 18%, stable 0,4% | Scope tập trung ở canary |
| E2 | Metrics | Canary pool active 10/10, wait p95 1.650 ms | Pool chạm giới hạn |
| E3 | Metrics | DB query p95 19 ms, payment p95 122 ms | Hai dependency không có latency spike tương ứng |
| E4 | Logs | `db_pool_wait_timeout`, `pool_max=10` | Request không lấy được connection |
| E5 | Traces | `db.pool.acquire` 1.620 ms, query 22 ms | Wait xảy ra trước query execution |
| E6 | Config comparison | Canary pool max 10, stable pool max 40 | Có config difference phù hợp symptom |
| E7 | Timeline | Config revision triển khai ngay trước symptom | Tương quan thời gian, cần xác minh cơ chế |

E1–E7 cùng hỗ trợ H3. E7 một mình chỉ là temporal correlation. E2/E4/E5/E6 tạo chuỗi cơ chế: pool nhỏ → hết connection → wait/timeout → checkout latency/errors.

## 11. Bước 7 — Kiểm tra alternative explanations

Trước khi kết luận, trả lời:

- Có DB CPU/lock/query latency tăng không?
- Payment provider có timeout hoặc error tăng không?
- Request volume có tăng bất thường không?
- Stable version trong cùng region có lỗi không?
- Region khác chạy cùng config có symptom không?
- Có thay đổi connection pool config ngoài deployment không?
- Trace có sampling bias hoặc thiếu span không?
- Log có thể bị duplicate hoặc timestamp lệch không?

Nếu chưa kiểm tra được một nhánh quan trọng, ghi unknown. Không cần chứng minh mọi khả năng đều sai; cần chứng minh giả thuyết hiện tại giải thích evidence tốt hơn các lựa chọn khác và chỉ rõ giới hạn.

## 12. Bước 8 — Đề xuất mitigation và cách xác minh

Với dữ liệu lab, một hướng mitigation để đánh giá là pause canary expansion và khôi phục pool config đã biết là hoạt động ổn định, sau khi service owner xác minh tương thích/capacity và người có thẩm quyền phê duyệt.

Không thực hiện thay đổi trong lab này. Chỉ viết đề xuất và tiêu chí xác minh:

- Giữ canary ở cohort hiện tại hoặc pause rollout;
- Xác minh config revision và expected pool limit;
- Đề xuất khôi phục config theo change/incident policy;
- Theo dõi pool active/max và acquire wait;
- Theo dõi checkout 5xx, p95/p99 và synthetic journey;
- Kiểm tra DB query và payment metrics không xấu đi;
- Chỉ mở rộng canary khi guardrails đạt trong stability window được định nghĩa;
- Ghi residual risk và rollback path.

Một mitigation được “applied” không có nghĩa là “effective”. Chỉ kết luận hiệu quả khi metric và user journey xác nhận.

## 13. Cách ghi confidence

Dùng thang định tính nhất quán:

| Mức | Diễn giải |
|---|---|
| **Low** | Một observation hoặc evidence gián tiếp; nhiều giải thích còn phù hợp |
| **Medium** | Nhiều evidence hỗ trợ nhưng còn thiếu kiểm tra quan trọng |
| **High** | Nhiều nguồn độc lập khớp một cơ chế; alternative chính đã được kiểm tra |
| **Confirmed** | Có xác minh theo tiêu chuẩn của tổ chức, ví dụ controlled validation hoặc owner confirmation |

Không dùng “100% chắc chắn” từ một trace. Confidence cần gắn với hypothesis cụ thể, không gắn chung cho toàn bộ incident.

## 14. Phân biệt symptom, contributing factor và root cause

- **Symptom:** checkout 5xx và latency tăng;
- **Contributing factor:** canary traffic được mở rộng lên 20%, làm nhiều request gặp giới hạn pool hơn;
- **Root cause candidate:** canary config đặt `pool_max=10`, thấp hơn baseline đã vận hành;
- **Mechanism:** pool nhanh chóng đạt 10/10, request chờ connection và timeout;
- **Detection gap:** guardrail chưa cảnh báo pool wait trước khi user-facing errors tăng.

Root cause cuối cùng cần theo phương pháp postmortem của tổ chức và xác minh bởi service owner. Tránh biến “deployment gần thời điểm incident” thành kết luận blame.

## 15. Điều tra có kỷ luật: câu hỏi trước truy vấn

Trước mỗi truy vấn, viết câu hỏi:

- “Lỗi tập trung ở version nào?” → metric breakdown theo version;
- “Request thất bại vì event gì?” → log filter theo error code;
- “Thời gian bị tiêu tốn ở đâu?” → trace waterfall;
- “Config khác nhau ở đâu?” → config/deployment evidence;
- “Đây là pattern hay một request?” → distribution/sample count và nhiều trace;
- “Mitigation có hiệu quả không?” → before/after metrics cùng user journey.

Nếu truy vấn không trả lời câu hỏi nào, cân nhắc không chạy hoặc thu hẹp phạm vi.

## 16. Query workflow và liên kết giữa ba nguồn

Một workflow thực hành:

1. Tìm symptom trong metrics, ghi time window và cohort;
2. Chọn một spike/error window có sample count đủ;
3. Dùng exemplar hoặc log field để lấy trace/correlation ID;
4. Tìm log theo ID và xác nhận event/error;
5. Mở trace và xác định critical path;
6. Quay lại metrics để kiểm tra pattern có phổ biến;
7. So sánh stable/canary và region;
8. Ghi hypothesis matrix và evidence references;
9. Kiểm tra alternative explanations;
10. Cập nhật incident record và next action.

Nếu không có exemplar/correlation ID, dùng timestamp, route và labels để tìm trace mẫu; ghi rõ liên kết không chắc chắn.

## 17. Hạn chế telemetry và false conclusions

### 17.1. Sampling

Trace sampling có thể bỏ qua request chậm hoặc lỗi. Một trace nhanh không bác bỏ tail latency; một trace chậm không chứng minh mọi request đều chậm. Đối chiếu với histogram metrics và sample count.

### 17.2. Cardinality

Không dùng raw user ID hoặc request ID làm metric label. Dùng route template, version, region và bounded cohort. Correlation IDs thuộc logs/traces, có retention và access control phù hợp.

### 17.3. Clock skew

Clock lệch giữa service có thể làm timeline sai. Dùng trace relationship và timestamp có timezone; ghi cả event time và observed time nếu khác nhau.

### 17.4. Missing spans/logs

Không có span hoặc log không chứng minh operation không xảy ra. Có thể instrumentation chưa bao phủ, collector drop hoặc sampling. Ghi rõ coverage gap.

### 17.5. Correlation không phải causation

Deployment xảy ra trước incident là correlation. Cần tìm cơ chế có thể giải thích symptom, so sánh cohort, xác minh config và kiểm tra kết quả sau mitigation.

## 18. Investigation worksheet

```markdown
# Investigation Worksheet — INC-LAB-042

## Incident snapshot
- First observed:
- Service/environment/region:
- Versions/cohorts:
- User-facing symptom:
- Confirmed impact:
- Unknowns:

## Metrics
- Query/reference:
- Window/timezone:
- Sample count:
- Error ratio:
- p50/p95/p99:
- Saturation/dependency signals:
- Findings:

## Logs
- Query/reference:
- Event/error codes:
- Correlation IDs:
- Relevant timestamps:
- Findings:

## Traces
- Trace IDs:
- Root duration:
- Critical path spans:
- Dependency wait vs execution:
- Findings:

## Hypotheses
| ID | Hypothesis | Supporting evidence | Refuting evidence | Confidence |
|---|---|---|---|---|

## Conclusion
- Best-supported explanation:
- Evidence chain:
- Remaining uncertainty:
- Alternative explanations checked:

## Next actions
| Action | Owner role | Checkpoint | Validation evidence |
|---|---|---|---|

## Incident update
- Severity/state:
- Impact:
- Current understanding:
- Next update time:
```

## 19. Mẫu incident update sau vòng điều tra đầu

```text
[EXERCISE ONLY] 10:20 UTC | INC-LAB-042 | INVESTIGATING

Impact:
Checkout errors and latency are elevated in the ap-southeast canary cohort.
Stable version metrics remain near baseline. Exact customer count is not established.

Current evidence:
- Canary 5xx ratio is 18% versus 0.4% on stable.
- Canary DB pool is at 10/10 with elevated connection-acquire wait.
- Logs show POOL_ACQUIRE_TIMEOUT.
- Traces show most request time in db.pool.acquire; query and payment spans are near baseline.

Working hypothesis:
The canary database connection pool limit is too low. This is strongly supported by current evidence; service owner validation is pending.

Next actions:
- Service lead: verify config revision and compatibility.
- IC: keep rollout paused pending approval.
- Scribe: preserve metric/log/trace references.

Next update: 10:30 UTC.
```

Bản update phân biệt evidence với working hypothesis và không tuyên bố root cause đã được xác nhận.

## 20. Đáp án tham khảo và reasoning

Đáp án này dùng để tự đối chiếu sau khi hoàn thành truy vấn, không phải để bỏ qua các bước điều tra.

### 20.1. Hypothesis được hỗ trợ mạnh nhất

H3 — application DB connection pool của canary quá nhỏ — được hỗ trợ mạnh nhất:

- Metrics cho thấy canary pool active 10/10 và acquire wait p95 1.650 ms;
- Logs ghi `db_pool_wait_timeout`, `pool_max=10`;
- Trace cho thấy 1.620 ms ở `db.pool.acquire`, trong khi query chỉ 22 ms;
- Config comparison cho thấy canary dùng max 10, stable dùng max 40;
- Stable cohort cùng region gần baseline.

### 20.2. Các giả thuyết yếu đi

- **PostgreSQL overload:** query p95 gần như không đổi và CPU/lock không cho thấy saturation trong dataset;
- **Payment provider:** latency p95 gần stable, payment span ngắn;
- **Traffic spike:** canary có request rate thấp hơn stable và lỗi tập trung theo version;
- **Network/region-wide:** stable version trong cùng region không có cùng mức symptom.

Những giả thuyết này bị suy yếu theo dữ liệu lab; không thể áp kết luận đó cho production nếu chưa kiểm tra các nguồn thực.

### 20.3. Kết luận có giới hạn

Có bằng chứng mạnh cho thấy config connection pool thấp ở canary gây connection-acquire wait và góp phần tạo checkout errors/latency. Cần service owner xác nhận config provenance, kiểm tra các giới hạn connection phía database và phê duyệt mitigation. Chưa xác định số lượng customer/transaction chính xác và chưa có controlled validation sau khi sửa config.

## 21. Rubric tự đánh giá

| Năng lực | 0 — Chưa đạt | 1 — Một phần | 2 — Đạt |
|---|---|---|---|
| Metric triage | Không xác định được scope | Có symptom nhưng thiếu cohort/window | Có query, window, sample và breakdown |
| Log analysis | Tìm log rời rạc | Có error nhưng thiếu correlation | Liên kết event, version và correlation ID |
| Trace analysis | Chỉ nhìn tổng duration | Tìm span nhưng nhầm wait/execution | Xác định critical path và đối chiếu logs |
| Hypothesis quality | Chỉ có một kết luận sớm | Có nhiều giả thuyết nhưng thiếu test | Có prediction, evidence ủng hộ/phản bác |
| Evidence discipline | Không ghi source | Có link nhưng thiếu timestamp/uncertainty | Evidence chain truy vết được |
| Communication | Khẳng định root cause quá sớm | Có unknown nhưng thiếu next action | Nêu facts, hypothesis, owner và checkpoint |

Tổng điểm giúp xác định nội dung cần luyện lại; không dùng để đánh giá cá nhân trong incident thật.

## 22. Bài tập mở rộng

### Bài A — Thêm một region

Giả sử region `eu-west` cũng có p99 tăng nhưng không có pool wait. Hãy phân tích xem có phải cùng nguyên nhân hay một incident thứ hai.

### Bài B — Sampling bias

Giả sử trace chỉ lưu 1% request và các request lỗi không được sample. Hãy xác định metric/log nào có thể bổ sung và confidence thay đổi thế nào.

### Bài C — Queue backlog

Thêm queue age p95/p99 và consumer lag. Xác định liệu backlog là nguyên nhân, hậu quả hay contributing factor.

### Bài D — Sau mitigation

Giả lập pool max được khôi phục về 40. Xác định các metric/log/trace nào phải cải thiện, stability window và điều kiện mở rộng canary.

### Bài E — Data integrity

Thêm log payment outcome `UNKNOWN`. Viết next action để tránh retry mù và xác minh transaction state.

## 23. Checklist hoàn thành lab

- [ ] Ghi incident ID, service, environment, region và time window.
- [ ] Xác nhận symptom bằng error ratio, latency và request volume.
- [ ] Breakdown theo version/cohort và region.
- [ ] Ghi sample count và metric query.
- [ ] Phân biệt p50/p95/p99 và saturation metrics.
- [ ] Tìm structured logs theo service/version/error code.
- [ ] Liên kết log với trace/correlation ID.
- [ ] Đọc root span và critical path.
- [ ] Phân biệt connection wait với query execution.
- [ ] So sánh stable và canary.
- [ ] Viết ít nhất ba giả thuyết có thể kiểm chứng.
- [ ] Ghi evidence ủng hộ và evidence phản bác.
- [ ] Kiểm tra alternative explanations.
- [ ] Nêu confidence và unknowns.
- [ ] Đề xuất mitigation có approval/owner/guardrails.
- [ ] Xác định metrics và user journey để validate mitigation.
- [ ] Viết incident update phân biệt facts và hypothesis.
- [ ] Lưu query, timestamp và evidence references trong worksheet.

**Ghi nhớ:** Metrics cho biết điều gì đang thay đổi và phạm vi nào bị ảnh hưởng; logs cho biết sự kiện cụ thể; traces cho biết request đã đi qua đâu và thời gian bị tiêu tốn ở đâu. Kết hợp ba nguồn để kiểm tra nhiều giả thuyết, giữ lại cả evidence phản bác và nêu rõ uncertainty. Một kết luận đáng tin cậy phải có chuỗi evidence truy vết được, cùng bước xác minh tiếp theo trước khi thay đổi hệ thống.
