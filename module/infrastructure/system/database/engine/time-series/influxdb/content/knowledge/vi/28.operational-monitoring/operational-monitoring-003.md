# Đo tốc độ ghi, điểm bị từ chối và tỷ lệ phản hồi lỗi

> **Chương:** Giám sát vận hành  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Mục tiêu và phạm vi đo

Một hệ thống ingest khỏe mạnh không chỉ nhận được nhiều request. Nó phải ghi được số điểm mong đợi, giữ latency trong giới hạn, từ chối ít dữ liệu sai và trả lỗi có thể giải thích khi không thể nhận write. Ba câu hỏi cần trả lời độc lập:

1. **Tốc độ ghi:** mỗi giây hệ thống nhận bao nhiêu request, bao nhiêu line/point và bao nhiêu byte?
2. **Điểm bị từ chối:** có bao nhiêu line/point không được chấp nhận, tỷ lệ bao nhiêu, lý do nào và phát sinh ở bước nào?
3. **Tỷ lệ phản hồi lỗi:** bao nhiêu write request trả HTTP/gRPC error, loại lỗi nào, tăng ở node/endpoint nào và kéo dài bao lâu?

Ba nhóm số liệu liên quan nhưng không thay thế nhau. Một request có thể trả HTTP 400/422 do partial write, trong khi phần hợp lệ của batch vẫn được lưu. Ngược lại, một request có thể trả 204 nhưng hệ thống vẫn chưa đạt tốc độ ingest mong đợi vì client gửi quá ít dữ liệu hoặc batch quá nhỏ.

### 1.1. Thuật ngữ và đơn vị

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Write request rate | request/giây | Số HTTP/gRPC write request được xử lý |
| Incoming line rate | line/giây | Số line protocol line được gửi/nhận |
| Accepted point rate | point/giây | Số point được chấp nhận và ghi thành công |
| Rejected point rate | point/giây | Số point/line bị từ chối theo semantics của API |
| Write byte rate | byte/giây hoặc MiB/giây | Lưu lượng payload đi vào write path |
| Write latency | ms hoặc s | Thời gian từ lúc client gửi request đến khi nhận response |
| Request error rate | % request lỗi | Tỷ lệ request trả response lỗi trên tổng write request |
| Point rejection ratio | % point/line bị từ chối | Số point/line bị từ chối trên tổng số đã thử ghi |

Không dùng lẫn request, line, point, field value và byte. Một line protocol line có thể mang nhiều field; số field value vì vậy có thể lớn hơn số point. Tên metric của mỗi phiên bản có thể đếm line, point, request hoặc shard write; đọc HELP/TYPE và định nghĩa metric trước khi chọn công thức.

### 1.2. Công thức nền tảng

Trong một cửa sổ thời gian:

```text
accepted_rate = accepted_points / seconds
rejected_rate = rejected_points / seconds
write_byte_rate = received_bytes / seconds

point_rejection_ratio =
    rejected_points / (accepted_points + rejected_points) * 100

request_error_ratio =
    failed_write_requests / total_write_requests * 100
```

Hai tỷ lệ có mẫu số khác nhau. Request error ratio đo chất lượng phản hồi ở cấp request; point rejection ratio đo chất lượng dữ liệu ở cấp point/line. Nếu timeout làm kết quả ghi không xác định, ghi nhận thành `unknown_outcome` riêng; không tự cộng vào rejected points.

## 2. Đặt ranh giới đo trên toàn bộ write path

Một write đi từ nguồn dữ liệu qua nhiều lớp trước khi trở thành dữ liệu có thể truy vấn. Nếu chỉ quan sát server, có thể bỏ sót lỗi ở Telegraf hoặc mạng. Nếu chỉ quan sát client, có thể nhầm response thành công với dữ liệu đã được persist.

```mermaid
flowchart LR
    A["Ứng dụng / cảm biến"] --> B["Telegraf / client library"]
    B --> C["Load balancer / TLS / network"]
    C --> D["InfluxDB HTTP or Flight endpoint"]
    D --> E["Parse + validate + schema"]
    E --> F["WAL / write buffer / shard"]
    F --> G["Persist / TSM or Parquet"]
    H["Prometheus / Telegraf scraper"] --> I["Monitoring database / Grafana"]
    D -. "/metrics, /debug/vars" .-> H
    B -. "client counters + response status" .-> I
    G -. "query verification / system metrics" .-> I
```

### 2.1. Ba điểm đo bắt buộc

- **Ở client/Telegraf:** số request đã gửi, số line/point trong mỗi batch, byte gửi, thời gian request, status nhận được, số retry và số line bị từ chối đọc từ response.
- **Ở InfluxDB:** request count, HTTP status, latency, accepted/rejected line/point counter, write buffer/WAL và lỗi persist nếu phiên bản cung cấp.
- **Sau write:** truy vấn xác minh dữ liệu theo khoảng thời gian hoặc event ID để phát hiện trường hợp client nhận response nhưng dữ liệu chưa đến đích cuối cùng.

Client instrumentation là nơi đáng tin cậy nhất để đếm tổng số point đã thử gửi. Server metrics cho biết những gì server đã nhìn thấy và xử lý. Không lấy accepted counter ở server chia cho request counter ở load balancer nếu hai bên khác phạm vi endpoint hoặc khác thời điểm scrape.

### 2.2. Chọn cửa sổ thời gian

Giám sát realtime thường dùng cửa sổ 1–5 phút để phát hiện đột biến; dashboard xu hướng dùng 15 phút, 1 giờ và 24 giờ. Với counter tích lũy, dùng `rate()` để tính tốc độ hoặc `increase()` để tính tổng tăng trong cửa sổ. Không lấy giá trị counter hiện tại chia cho thời gian chạy của process nếu cần biết tình trạng gần đây.

Khi process restart, counter có thể reset. Prometheus `rate()`/`increase()` xử lý reset counter; phép trừ thủ công giữa hai lần scrape có thể cho kết quả âm hoặc sai. Chỉ dùng hai hàm này với metric TYPE là `counter`; gauge như buffer usage hoặc current concurrency cần đọc giá trị hiện tại, không tính rate. <sup>[16]</sup>

## 3. Phân biệt throughput, rejection và request error

### 3.1. Throughput không đồng nghĩa số request

Hai hệ thống đều nhận 100 request/giây nhưng một hệ thống có thể ghi 100 line/giây, hệ thống kia ghi 100.000 line/giây do batch size khác nhau. Vì vậy, dashboard cần ít nhất ba đường:

- request/giây để biết áp lực kết nối và overhead HTTP;
- accepted line/point/giây để biết sản lượng ingest thực;
- byte/giây để phát hiện payload lớn, gzip thay đổi hoặc lưu lượng mạng tăng.

Latency cần được đo ở client và theo percentile p50/p95/p99. Trung bình có thể che khuất một số ít request rất chậm. Histogram server-side hữu ích để phân tích phân phối, nhưng client-side latency bao gồm thêm network, proxy và thời gian serialize payload.

### 3.2. Điểm bị từ chối không giống request lỗi

Một batch 1.000 point có thể chứa 990 point hợp lệ và 10 point sai schema. Với endpoint hỗ trợ partial write, server có thể ghi 990 point và trả lỗi kèm thông tin 10 point bị từ chối. Nếu chỉ đếm HTTP 400, hệ thống sẽ kết luận cả 1.000 point thất bại; nếu chỉ đếm response 204, sẽ bỏ qua 10 point đã mất.

Ngược lại, lỗi xác thực 401/403 hoặc database không tồn tại 404 thường làm toàn bộ request không được ghi. Lỗi payload quá lớn 413 cũng có thể từ chối toàn bộ batch. Phải tách nguyên nhân và semantics theo endpoint.

### 3.3. Tỷ lệ lỗi phải có phạm vi rõ

Định nghĩa request error ratio cho write endpoint:

```text
write_request_error_ratio =
    write_requests_with_error / all_write_requests
```

Tạo thêm hai tỷ lệ:

- **Client/data error ratio:** 4xx do cú pháp, timestamp, schema, token hoặc payload.
- **Server/dependency error ratio:** 5xx, unavailable, timeout và lỗi upstream.

HTTP 429 trong InfluxDB 3 có thể là backpressure khi write buffer đầy; đây là tín hiệu hệ thống đang chạm giới hạn năng lực, không nên gộp chung với lỗi cú pháp do client. HTTP 400/422 do partial write cần được đo riêng với lỗi 400 khiến toàn batch bị từ chối. <sup>[12]</sup>

## 4. HTTP response và semantics ghi theo phiên bản

| Phiên bản/endpoint | Thành công | Một phần bị từ chối | Lỗi toàn request và lưu ý |
| --- | --- | --- | --- |
| InfluxDB 1.x `/write` | Thường `204` | Có thể trả lỗi partial write; xem response và các counter `_internal` | `4xx`/`5xx` và timeout cần phân loại riêng; `writeDrop` còn bao gồm timestamp không khớp retention policy |
| InfluxDB 2.x OSS `/api/v2/write` | `204` khi toàn bộ batch được ghi | `422 Unprocessable Entity`; phần hợp lệ vẫn query được | `400` malformed line làm toàn batch bị từ chối; `401`, `404`, `413`, `500`, `503` có ý nghĩa khác nhau |
| InfluxDB 2.x Cloud (TSM) | `2xx` có thể chỉ có nghĩa request được validate và queue | Điểm có thể bị reject bất đồng bộ sau response; xem `_monitoring.rejected_points` | Không coi 2xx là bằng chứng dữ liệu đã queryable ngay |
| InfluxDB 3 Core `/api/v3/write_lp` | `204` khi toàn bộ line được ingest | Mặc định `accept_partial=true`: `400` kèm rejected lines, phần hợp lệ vẫn được ingest; body liệt kê tối đa 100 rejected points | `accept_partial=false` từ chối toàn batch; `422` cho một số schema limit |
| InfluxDB 3 `/api/v2/write` tương thích v2 | `204` | Không hỗ trợ partial write; `accept_partial` bị bỏ qua | Một line sai làm toàn batch bị từ chối |

Với InfluxDB 2.x OSS, write là synchronous: response thể hiện kết quả cuối cùng và dữ liệu đã ghi có thể query được. Với InfluxDB Cloud TSM, write bất đồng bộ: response 2xx xác nhận request được queue, không bảo đảm mọi point đã persist. InfluxDB 3 Core write thông thường là synchronous; tùy chọn `no_sync=true` bỏ chờ WAL sync và giảm đảm bảo durability. <sup>[3], [6], [7], [8], [9], [10]</sup>

### 4.1. Các HTTP status quan trọng

| Status | Diễn giải khi giám sát write | Phản ứng |
| --- | --- | --- |
| `204` | Batch thành công theo semantics endpoint | Đếm request thành công; vẫn kiểm tra freshness và queryability theo yêu cầu |
| `400` | Cú pháp sai hoặc partial write tùy endpoint | Đọc response body, đếm rejected lines/points và phân loại lý do |
| `401` / `403` | Token thiếu, sai hoặc không đủ quyền | Kiểm tra secret, scope và quyền database/bucket |
| `404` | Database/bucket/resource không tồn tại | Kiểm tra cấu hình đích và provisioning |
| `413` | Payload quá lớn | Giảm batch hoặc điều chỉnh giới hạn request có kiểm soát |
| `422` | InfluxDB 2.x partial semantic rejection; InfluxDB 3 có thể là schema limit | Phân loại theo version/endpoint và response body |
| `429` | Backpressure/rate limit; InfluxDB 3.12+ có thể từ chối khi WAL buffer đầy | Giảm concurrency, backoff và theo dõi buffer/flush |
| `500` | Lỗi server nội bộ | Điều tra log và dependency; theo dõi tỷ lệ/độ kéo dài |
| `503` | Tạm thời không nhận write | Tôn trọng `Retry-After`, backoff và theo dõi availability |

### 4.2. Không tự suy rejected points từ HTTP status

HTTP status chỉ cho biết request-level outcome. Với partial write, cần đọc body. InfluxDB 3 Core trả danh sách chi tiết tối đa 100 rejected points; không dùng số phần tử trong danh sách làm tổng số point bị từ chối nếu response message cho biết tổng lớn hơn. InfluxDB 2.x response body có mã và thông điệp giải thích rejection. Với Cloud TSM, dùng measurement `rejected_points` trong `_monitoring` để quan sát reject bất đồng bộ. <sup>[6], [7], [9], [10]</sup>

## 5. Đo write path trên InfluxDB 1.x

InfluxDB 1.x ghi internal runtime/performance metrics vào database `_internal`. Measurement `write` mô tả write ở data node; measurement `httpd` mô tả HTTP server; measurement `shard` cho biết kết quả ở storage shard. Các counter có thể reset khi process restart, nên khi tính tốc độ cần dùng derivative theo khoảng thời gian. <sup>[1]</sup>

### 5.1. Chọn đúng field

| Measurement.field | Đếm gì | Dùng để đo |
| --- | --- | --- |
| `write.pointReq` | Point request đã qua parse/auth checks | Inbound point rate sau validation ban đầu |
| `write.req` | Batch write request đến node | Batch request rate |
| `write.writeOk` | Batch được ghi ở consistency level yêu cầu | Batch success rate |
| `write.writeError` | Batch không ghi thành công do lỗi local/remote shard | Write failure count |
| `write.writeDrop` | Request bị drop do timestamp không khớp retention policy | Rejection/drop do retention |
| `write.writeTimeout` | Request không hoàn tất trong write timeout | Write timeout count |
| `write.writePartial` | Batch ghi được ít nhất một node nhưng không đạt consistency yêu cầu (Enterprise) | Partial/consistency failure |
| `httpd.pointsWrittenOK` | Point được HTTP write endpoint chấp nhận và persist | HTTP accepted/persisted points |
| `httpd.pointsWrittenFail` | Point đã được HTTP write endpoint nhận nhưng không persist được | Storage failure sau HTTP acceptance |
| `httpd.pointsWrittenDropped` | Point bị storage engine drop | Point dropped |
| `httpd.writeReq` / `writeReqBytes` | HTTP write request và số byte line protocol nhận được | Request rate và byte throughput |
| `httpd.writeReqDurationNs` | Tổng wall time xử lý HTTP write request | Latency tích lũy; lấy delta theo interval |
| `httpd.clientError` / `serverError` | HTTP response 4xx / 5xx | Request error rate tổng |
| `shard.writePointsOk` | Point ghi thành công vào shard | Accepted points theo shard |
| `shard.writePointsErr` / `writePointsDropped` | Point/request có lỗi hoặc bị drop ở shard | Storage error/drop; đọc HELP định nghĩa cụ thể |

Không lấy `write.writeError` làm số point bị từ chối: đây là số batch lỗi. Cũng không lấy `write.pointReq` làm số point đã persist; nó tăng sau một số kiểm tra ban đầu, trước khi hoàn tất toàn bộ write path. <sup>[1]</sup>

### 5.2. Tính point throughput bằng InfluxQL

Tài liệu InfluxData dùng `derivative(pointReq, 1s)` để tính point request mỗi giây:

```sql
SELECT derivative(pointReq, 1s) AS points_per_second
FROM "monitor"."write"
WHERE time > now() - 5m
```

Chạy trên database `_internal`. Để theo dõi point thực sự được persist ở HTTP path, có thể quan sát delta của `httpd.pointsWrittenOK`; để phát hiện lỗi sau acceptance, theo dõi `httpd.pointsWrittenFail` và `httpd.pointsWrittenDropped`. Các measurement có thể chỉ xuất hiện sau khi subsystem tương ứng đã chạy. <sup>[1], [2]</sup>

### 5.3. Tính request error rate và latency

```sql
SELECT
  derivative(req, 1s) AS http_requests_per_second,
  derivative(clientError, 1s) AS http_4xx_per_second,
  derivative(serverError, 1s) AS http_5xx_per_second,
  derivative(writeReq, 1s) AS write_requests_per_second,
  derivative(writeReqBytes, 1s) AS write_bytes_per_second,
  derivative(writeReqDurationNs, 1s) AS write_duration_ns_per_second,
  derivative(writeReqDurationNs, 1s) /
    derivative(writeReq, 1s) AS average_write_request_duration_ns
FROM "monitor"."httpd"
WHERE time > now() - 5m
```

`writeReqDurationNs` là tổng duration của các HTTP write request trong khoảng; chia delta duration cho delta write request để ước lượng latency trung bình trong khoảng (chỉ diễn giải khi có write request trong cửa sổ). Đây không phải p95/p99. Các field `httpd.clientError` và `httpd.serverError` đếm lỗi HTTP toàn server, không thể lọc riêng endpoint `/write`; dùng `write.writeError`/`write.writeTimeout` cho batch write ở storage layer hoặc instrument status tại client/proxy để có request error ratio riêng cho write endpoint. Nếu cần percentile, thu thập latency histogram từ proxy/client hoặc một hệ thống metrics có histogram phù hợp.

### 5.4. Cảnh báo về overhead của _internal

InfluxDB 1.x mặc định lưu system monitoring data vào `_internal` với retention mặc định 7 ngày. Với InfluxDB Enterprise production, InfluxData khuyến nghị triển khai một InfluxDB OSS monitoring instance riêng; cài Telegraf input/output trên từng cluster node để gửi metrics về instance này. Có thể đặt `store-enabled=false` trên monitoring instance để tránh lưu tiếp metrics nội bộ của chính monitor. Telegraf có thể đọc endpoint `/debug/vars` để thu thập runtime statistics. <sup>[2]</sup>

Ví dụ cấu hình Telegraf đọc runtime variables của InfluxDB 1.x:

```toml
[[inputs.influxdb]]
  urls = ["http://influxdb-v1:8086/debug/vars"]

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-v1-internal"
```

Plugin input đọc JSON runtime statistics; output gửi sang monitoring instance riêng. Nếu bật auth cho debug endpoints, cấu hình quyền truy cập tương ứng cho Telegraf và giới hạn mạng tới node database. <sup>[2]</sup>

## 6. Đo write path trên InfluxDB 2.x OSS

InfluxDB OSS 2.x cung cấp `GET /metrics` ở Prometheus exposition format. Mỗi metric có HELP, TYPE và label; hãy dùng TYPE để biết counter, gauge hay histogram trước khi viết dashboard. <sup>[4]</sup>

### 6.1. HTTP request count và latency

Các metric quan trọng:

- `http_api_requests_total`: counter số HTTP request; sample có label như `path`, `method`, `response_code` và `status`.
- `http_api_request_duration_seconds`: histogram thời gian xử lý HTTP request.
- `http_write_user_request_bytes`: counter byte write theo user/endpoint, chỉ có từ OSS 2.10 và cần bật `http-user-write-bytes-enabled`.

Ví dụ PromQL:

```promql
# Write requests per second
sum(rate(http_api_requests_total{path="/api/v2/write"}[5m]))

# 4xx/5xx write request ratio
sum(rate(http_api_requests_total{
  path="/api/v2/write",
  status=~"4XX|5XX"
}[5m]))
/
sum(rate(http_api_requests_total{
  path="/api/v2/write"
}[5m]))

# p95 HTTP API request duration (seconds)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_api_request_duration_seconds_bucket{
      path="/api/v2/write"
    }[5m])
  )
)
```

Tên route/label có thể thay đổi giữa endpoint hoặc bản phát hành. Trước khi dùng query, kiểm tra một sample thực tế từ `/metrics` và thay đúng label/path mà server xuất ra. Không gom tất cả HTTP API request vào write request rate.

### 6.2. Point throughput và rejected points

InfluxDB OSS 2.x có các histogram storage writer:

| Metric | Ý nghĩa |
| --- | --- |
| `storage_writer_req_points` | Số point trong các shard write request |
| `storage_writer_ok_points` | Số point trong các shard write request thành công |
| `storage_writer_dropped_points` | Số point bị drop do partial write |
| `storage_writer_err_points` | Số point thuộc shard write request có lỗi |
| `storage_writer_timeouts` | Số shard write request timeout |
| `storage_cache_writes_dropped` | Số cache write có rejected points |
| `storage_cache_writes_err` | Số cache write lỗi, bao gồm cả write có dropped points |

Với histogram, hậu tố `_sum` là tổng số point quan sát được; `_count` là số write request được quan sát. Ví dụ:

```promql
# Successful points per second
sum(rate(storage_writer_ok_points_sum[5m]))

# Requested points per second
sum(rate(storage_writer_req_points_sum[5m]))

# Points dropped by partial writes per second
sum(rate(storage_writer_dropped_points_sum[5m]))

# Rejection ratio at the shard writer
sum(rate(storage_writer_dropped_points_sum[5m]))
/
(
  sum(rate(storage_writer_ok_points_sum[5m]))
  +
  sum(rate(storage_writer_dropped_points_sum[5m]))
)
```

Đây là tỷ lệ tại shard writer; không nhất thiết bao gồm request bị từ chối trước khi đến shard như auth failure, malformed request hoặc resource không tồn tại. Để có tỷ lệ toàn bộ write path, kết hợp client-side attempted/rejected counters với HTTP status và storage metrics. Không cộng `storage_writer_err_points_sum` vào dropped points nếu không biết rõ hai nhóm có overlap; lỗi shard write và partial point rejection là các khái niệm khác nhau. <sup>[5]</sup>

### 6.3. Diễn giải response và Cloud TSM

Trên InfluxDB OSS 2.x:

- `204`: tất cả dữ liệu trong batch được ghi và queryable.
- `400`: malformed line; toàn bộ batch bị từ chối.
- `422`: một phần hoặc toàn bộ point bị từ chối do semantic error như schema conflict/retention; phần không bị từ chối vẫn queryable.
- `503`: server tạm thời không nhận write; response có thể kèm `Retry-After`.

Do đó, khi alert 422 tăng, cần đọc body và so sánh với `storage_writer_dropped_points_sum`. Nếu 400 tăng nhưng dropped points không tăng, lỗi có thể xảy ra trước storage writer. <sup>[6]</sup>

Với InfluxDB Cloud TSM, response 2xx có thể chỉ xác nhận dữ liệu đã được queue. Cloud có measurement `rejected_points` trong bucket `_monitoring` để xem point bị reject sau đó. Entry có tag `reason`; lỗi parse thường dùng field `error`, còn type/schema conflict dùng field `count`. Một line có nhiều field bị reject có thể tạo một entry cho mỗi field, vì vậy số entry không đồng nghĩa số line protocol line bị từ chối. Không áp dụng giả định đồng bộ của OSS 2.x cho Cloud TSM. <sup>[7]</sup>

### 6.4. Telegraf scrape /metrics

Có thể dùng Telegraf `inputs.prometheus` để thu thập endpoint metrics và ghi sang một monitoring database riêng:

```toml
[[inputs.prometheus]]
  urls = ["http://influxdb-v2:8086/metrics"]
  metric_version = 2

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-internal"
```

Ví dụ giả định Telegraf có thể truy cập endpoint và output token được nạp an toàn qua secret/environment. Với InfluxDB 2.x, endpoint metrics yêu cầu token Bearer khi cấu hình xác thực. Không ghi metrics vào chính instance đang được đo nếu mục tiêu là giảm tải và giữ hệ thống giám sát độc lập.

## 7. Đo write path trên InfluxDB 3 Core và Enterprise

InfluxDB 3 cung cấp endpoint Prometheus `/metrics`. Với Enterprise, ingest node xử lý write và là node cần scrape để đo ingest. Tài liệu cluster dùng `http_requests_total` để đếm write request theo endpoint; metric families cho line/byte/rejection thay đổi theo storage engine và release. <sup>[11]</sup>

### 7.1. Metric families cần tìm

| Metric family theo tài liệu/release notes | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| `http_requests_total` | HTTP request count | Request rate; filter write endpoint |
| `grpc_requests*` | gRPC request metrics | Tách riêng khỏi HTTP ở các release mới |
| `influxdb3_write_lines` | Số line write | Parquet storage engine và write metrics family |
| `influxdb3_write_lines_rejected` | Số line bị từ chối | Rejected line throughput |
| `influxdb3_write_bytes` | Số byte write | Byte throughput |
| `influxdb3_ingest_lp_bytes_received` | Byte line protocol nhận ở ingest | Upgraded storage engine |
| `influxdb3_ingest_pre_snapshot_buffer_*` | Buffer trước snapshot | Upgraded storage engine |
| `influxdb3_ingest_pre_wal_flush_buffer_*` | Buffer trước WAL flush | Upgraded storage engine |
| `influxdb3_ingest_write_concurrency` | Write concurrency | Upgraded storage engine |
| `influxdb3_write_timestamp_rejections_total` | Line bị từ chối vì timestamp vượt bound đã cấu hình | Upgraded storage engine khi bật write timestamp bounds |

Metric families và label thay đổi theo version/engine. Các release notes liệt kê tên family; endpoint `/metrics` trên node đang chạy mới là nguồn xác nhận cuối cùng cho tên sample, HELP, TYPE và labels. Bắt đầu bằng:

```bash
curl -s http://localhost:8181/metrics |
  grep -E 'http_requests_total|grpc_requests|influxdb3_write_lines|influxdb3_write_bytes|influxdb3_ingest_|write_timestamp_rejections'
```

Nếu server yêu cầu auth, thêm Bearer token theo cấu hình; không lưu token trực tiếp vào script hoặc shell history.

### 7.2. Request rate và error rate

InfluxDB 3 Enterprise documentation dùng `http_requests_total` để kiểm tra số request theo endpoint. Ví dụ:

```bash
curl -s http://localhost:8181/metrics |
  grep 'http_requests_total.*write'
```

Khi đưa metric vào Prometheus, lọc theo route template của write API. Release mới dùng label `path`/`method_path` theo route template, ví dụ `/api/v3/write_lp` hoặc `/api/v2/write`; path không nhận diện có thể được nhóm thành `other`. Đọc label thực tế từ exposition trước khi viết selector.

Ví dụ PromQL minh họa (đổi selector theo label status/path có trong phiên bản đang chạy):

```promql
# HTTP write requests per second
sum(rate(http_requests_total{method_path=~".*write.*"}[5m]))

# HTTP write error ratio: 4xx and 5xx responses
sum(rate(http_requests_total{
  method_path=~".*write.*",
  status=~"4..|5.."
}[5m]))
/
sum(rate(http_requests_total{
  method_path=~".*write.*"
}[5m]))
```

Nếu exposition không có label `status`, dùng client-side status counter hoặc proxy/load balancer metrics để tính request error ratio. Không đoán tên label; sai label selector có thể trả chuỗi rỗng và khiến dashboard tưởng rằng không có lỗi.

### 7.3. Point/line và byte throughput

Với metric counter line/byte được xuất trên node:

```promql
# Line rate; use the exact counter sample name from /metrics
sum(rate(influxdb3_write_lines[5m]))

# Rejected line rate
sum(rate(influxdb3_write_lines_rejected[5m]))

# Incoming bytes per second
sum(rate(influxdb3_write_bytes[5m]))
```

Các selector trên minh họa metric family trong release notes. Nếu endpoint thực tế xuất sample có hậu tố `_total`, dùng chính sample name đó trong PromQL. Xác nhận `# TYPE` là `counter` trước khi dùng `rate()`; nếu metric là gauge, không áp dụng rate.

Tỷ lệ rejection theo line có thể tính:

```promql
sum(rate(influxdb3_write_lines_rejected[5m]))
/
(
  sum(rate(influxdb3_write_lines[5m]))
)
```

Chỉ dùng công thức này khi `write_lines` biểu diễn tổng số line đã thử và `write_lines_rejected` là phần con của cùng tổng đó. Nếu metric `write_lines` chỉ đếm line thành công, dùng mẫu số `accepted + rejected`. Với write client, cách chắc chắn nhất là đếm attempted lines, accepted lines và rejected lines từ từng response rồi ghi ba counter riêng.

### 7.4. Version và storage-engine caveats

- InfluxDB 3 Enterprise 3.11+ dùng upgraded storage engine mặc định cho cluster mới; cluster cũ có thể vẫn chạy Parquet engine. Chọn metric family theo engine, không lấy metric của một engine áp cho engine kia.
- Release 3.11.5 loại label `db` khỏi các metric family như `influxdb3_write_lines`, `influxdb3_write_lines_rejected`, `influxdb3_write_bytes` và họ `influxdb3_ingest_*`. Dashboard/alert còn group theo label `db` sẽ không có dữ liệu; không giả định có thể phân rã theo database ở các bản này.
- Các release mới tách `http_requests*` và `grpc_requests*`; trước đó hai family có thể cùng đếm mọi request. Không cộng cả hai family nếu chúng đang phản ánh cùng một lưu lượng.
- Metric `influxdb3_write_timestamp_rejections_total` chỉ đếm rejection do hai option giới hạn timestamp past/future, không phải tổng mọi loại rejected point.
- Từ InfluxDB 3.12, `--wal-max-buffered-writes` được enforce; khi buffer đạt giới hạn, write có thể trả HTTP 429 cho đến khi flush giải phóng buffer. Theo dõi 429 cùng WAL/buffer metrics và áp dụng backoff có giới hạn.

Các điểm trên ảnh hưởng trực tiếp tới dashboard sau nâng cấp. Ghi version, edition, storage engine và metric labels vào runbook; kiểm tra sample mới sau mỗi lần nâng cấp. <sup>[12], [13]</sup>

## 8. Đếm attempted/accepted/rejected ở client

Server metrics không phải lúc nào cũng cung cấp một counter tổng hợp bao phủ mọi line bị từ chối trước storage. Client hoặc write gateway nên phát bộ metric riêng để đối chiếu:

| Metric ứng dụng đề xuất | Type | Khi tăng |
| --- | --- | --- |
| `influx_write_requests_total` | Counter | Mỗi write request được gửi |
| `influx_write_requests_succeeded_total` | Counter | Response thành công hoàn toàn theo semantics endpoint |
| `influx_write_requests_failed_total` | Counter | Request lỗi toàn phần |
| `influx_write_lines_attempted_total` | Counter | Tổng line trong batch trước khi gửi |
| `influx_write_lines_accepted_total` | Counter | Số line được xác nhận đã ingest |
| `influx_write_lines_rejected_total` | Counter | Số line bị từ chối đọc từ response hoặc kết quả xử lý bất đồng bộ |
| `influx_write_outcome_unknown_total` | Counter | Timeout/disconnect khi không biết server đã ghi tới đâu |
| `influx_write_request_duration_seconds` | Histogram | Thời gian từ lúc gửi đến khi xử lý response xong |
| `influx_write_request_bytes_total` | Counter | Số byte payload gửi đi |
| `influx_write_retries_total` | Counter | Số lần retry |

Nên gắn nhãn có cardinality thấp: `cluster`, `node`, `endpoint`, `status_class`, `result` và `reason` thuộc một tập giá trị hữu hạn. Không gắn device ID, token, raw line protocol, request ID, message lỗi tự do hoặc query text làm label; các giá trị đó có thể làm số time series tăng không kiểm soát và gây áp lực ngược lên chính hệ thống monitoring.

### 8.1. Xử lý partial write ở client

Pseudo-code:

```text
attempted = count_lines(batch)
request_bytes = byte_length(batch)
start_timer()

response = send_write(batch)

if response is full_success:
    accepted += attempted
else if response is partial_write:
    rejected_count = parse_rejected_line_count(response.body)
    accepted += attempted - rejected_count
    rejected += rejected_count
else if response proves full_rejection:
    rejected += attempted
else:
    unknown_outcome += attempted

observe_request_duration()
```

Đây là logic khái niệm; parser phải dựa trên response contract của đúng API/version. Nếu response body chỉ trả tối đa 100 line detail, dùng tổng số rejection trong message/metadata nếu có; không suy số rejection bằng số dòng được liệt kê. Nếu timeout xảy ra sau khi server có thể đã nhận request, đánh dấu unknown outcome và dùng event ID/timestamp ổn định để đối soát trước khi retry.

### 8.2. Telegraf scrape metrics endpoint

Telegraf có thể scrape Prometheus exposition bằng `inputs.prometheus`. Với destination dạng column-oriented như InfluxDB 3, `metric_version = 2` lưu sample theo measurement `prometheus`, labels thành tags và metric name thành field; `url_tag` ghi lại endpoint nguồn. <sup>[14]</sup>

```toml
[[inputs.prometheus]]
  urls = [
    "http://influxdb3-ingest-01:8181/metrics",
    "http://influxdb3-ingest-02:8181/metrics"
  ]
  metric_version = 2
  url_tag = "instance"

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-observability"
```

Đây là ví dụ Telegraf output v2 để gửi về monitoring InfluxDB riêng. Nếu monitoring backend là InfluxDB 3, chọn output plugin tương ứng (ví dụ `outputs.influxdb_v3`) và cấu hình database/token theo phiên bản Telegraf đang cài. Không scrape một endpoint mà token hoặc network policy không cho phép; không tắt TLS verification để khắc phục lỗi chứng chỉ.

## 9. Dashboard và alert

Dashboard nên trình bày cùng một time range, cùng node/cluster scope và phân biệt request, point/line, byte. Một layout thực tế gồm:

| Panel | Biểu đồ | Câu hỏi vận hành |
| --- | --- | --- |
| Write request rate | request/s theo endpoint | Có request nào tăng/giảm bất thường? |
| Accepted line/point rate | point/s hoặc line/s | Server có ghi được sản lượng dự kiến? |
| Rejected line/point rate | reject/s và reject ratio | Dữ liệu nguồn/schema có vấn đề? |
| Write byte rate | MiB/s | Payload hoặc compression thay đổi? |
| Write latency | p50/p95/p99 | Người gửi có bị chậm/timeout? |
| HTTP status distribution | 2xx/4xx/5xx/429/503 | Lỗi do client, backpressure hay server? |
| Retry and unknown outcomes | retry/s, unknown/s | Client có đang khuếch đại tải hoặc mất response? |
| WAL/buffer/flush | pending bytes, buffer usage, flush errors | Ingest có đang tích tụ backlog? |
| Data freshness | now - max(timestamp) | Dữ liệu có còn đến đúng hạn? |

### 9.1. PromQL mẫu cho InfluxDB 2.x

```promql
# Successful shard points per second
sum(rate(storage_writer_ok_points_sum[5m]))

# Rejected points per second (partial writes)
sum(rate(storage_writer_dropped_points_sum[5m]))

# p95 write HTTP latency
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_api_request_duration_seconds_bucket{
      path="/api/v2/write"
    }[5m])
  )
)

# HTTP 5xx ratio on write endpoint
sum(rate(http_api_requests_total{
  path="/api/v2/write",
  status="5XX"
}[5m]))
/
sum(rate(http_api_requests_total{
  path="/api/v2/write"
}[5m]))
```

Đây là ví dụ cho metric/label được tài liệu OSS v2 mô tả. Nếu version xuất status class bằng label khác hoặc path route template khác, chỉnh selector theo sample thật. Rejected point ratio có thể lấy từ histogram dropped points; request error ratio lấy từ HTTP status. Hai panel phải được giữ riêng. <sup>[5]</sup>

### 9.2. Quy tắc alert tham khảo

Các ngưỡng dưới đây chỉ là điểm khởi đầu; hiệu chỉnh theo baseline, SLO và workload:

| Alert | Điều kiện tham khảo | Phản ứng đầu tiên |
| --- | --- | --- |
| Rejection ratio tăng | > 0,5% trong 5–10 phút và đủ số mẫu | Phân nhóm reason; kiểm tra schema, timestamp, retention và payload |
| Write 5xx tăng | > 1% trong 5 phút | Kiểm tra server log, CPU, disk, network và dependency |
| 429/503 kéo dài | Có liên tục qua nhiều scrape | Giảm concurrency, backoff; kiểm tra WAL buffer và service availability |
| p95 write latency cao | Vượt write SLO liên tục | So sánh client/server latency, batch size, IO wait và thread utilization |
| Throughput giảm bất thường | Dưới baseline khi source vẫn có dữ liệu | Kiểm tra Telegraf, queue, connection pool và ingest node |
| Data freshness vượt ngưỡng | Timestamp mới nhất trễ hơn chu kỳ ingest cho phép | Phân biệt source im lặng với pipeline/server bị nghẽn |
| Unknown outcome/retry tăng | Timeout/disconnect tăng so với baseline | Đối soát event ID trước khi replay; tìm nguyên nhân network/server |

Không phát alert chỉ vì một request lỗi. Dùng thời gian duy trì điều kiện (for), minimum request volume và nhiều cửa sổ để giảm false positive; vẫn ghi nhận từng lỗi để điều tra.

## 10. Phân loại rejected points và điều tra nguyên nhân

Rejected points thường bắt nguồn từ dữ liệu nguồn, schema hoặc policy. Phân loại theo reason hữu hạn thay vì lưu toàn bộ error message thành metric label.

| Nhóm nguyên nhân | Dấu hiệu thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Line protocol parse error | 400 hoặc rejected line; thiếu dấu phẩy/khoảng trắng/escape sai | Lấy line number từ response, kiểm tra serializer và escaping |
| Invalid timestamp/precision | Timestamp sai đơn vị, overflow hoặc nằm ngoài giới hạn | Kiểm tra precision parameter, timestamp source và đồng bộ NTP |
| Schema conflict | Cùng field có kiểu khác nhau giữa các batch/series | So sánh schema/field type và phiên bản producer |
| Retention violation | Point cũ hơn retention lower bound hoặc ngoài policy | Kiểm tra retention period, timestamp và clock drift |
| Explicit schema violation (InfluxDB 3) | Database schema mode explicit từ chối table/column chưa khai báo | Kiểm tra table/column declaration và catalog sync trên ingest nodes |
| Timestamp bounds (InfluxDB 3 upgraded engine) | Explicit timestamp vượt past/future bound đã cấu hình | Kiểm tra option `--write-timestamp-max-past` và `--write-timestamp-max-future` |
| Payload/resource limit | 413, 429 hoặc request bị từ chối do giới hạn | Kiểm tra payload bytes, batch size, WAL buffer và concurrency |
| Auth/permission | 401/403 | Kiểm tra token, scope, quyền database/bucket và secret rotation |

### 10.1. Giữ nguyên response để điều tra, nhưng redaction dữ liệu

Client nên lưu các trường an toàn: timestamp, endpoint, status, batch line count, request bytes, line number, reason code và trace/correlation ID. Không ghi token, authorization header hoặc toàn bộ payload có dữ liệu nhạy cảm vào log. Nếu cần sample line để debug, redaction tags/fields nhạy cảm và giới hạn retention của log.

InfluxDB 3 Core response body cho biết rejected line và message, tối đa 100 rejected points. InfluxDB 2.x response message có thể chứa tổng point dropped cùng lý do như retention hoặc schema conflict. Dùng số liệu tổng trong response khi có; danh sách line detail chỉ phục vụ định vị lỗi. <sup>[6], [9], [10]</sup>

### 10.2. Timestamp và NTP

Timestamp precision sai có thể khiến dữ liệu rơi vào quá khứ/tương lai rất xa, gây retention drop hoặc vượt timestamp bounds. Đồng bộ NTP cho tất cả producer/Telegraf/InfluxDB hosts; ghi rõ precision ở write client thay vì giả định mặc định. InfluxDB 3 Core tự nhận diện precision theo magnitude trong một số đường write, nhưng hệ thống vẫn nên truyền precision rõ khi có thể. <sup>[15]</sup>

### 10.3. Backpressure không phải schema rejection

HTTP 429 từ WAL buffer đầy hoặc rate limit báo hiệu server cần thời gian để xử lý backlog. Không sửa schema để giải quyết 429. Giảm số writer đồng thời, batch hợp lý, backoff có jitter và quan sát buffer/flush. Với 503, tôn trọng `Retry-After` nếu response có header; không retry dồn dập mọi request cùng lúc.

## 11. Kiểm thử tải và xác nhận số liệu

Trước khi dùng dashboard làm SLO, xác minh rằng metric phản ánh đúng workload. Dùng dữ liệu thử có kích thước, schema, tag cardinality, timestamp precision và tần suất gần production.

### 11.1. Quy trình load test

1. Ghi lại version/edition, storage engine, endpoint, node topology và cấu hình Telegraf/client.
2. Tạo dataset cố định với field type ổn định, timestamp hợp lệ và một số batch có chủ đích chứa lỗi.
3. Đo baseline khi tải thấp: request/s, accepted points/s, bytes/s, latency p50/p95/p99 và error/rejection ratio.
4. Tăng concurrency từng bước, giữ nguyên batch size và payload để nhận diện giới hạn server.
5. Giữ concurrency cố định, thay đổi batch size để so sánh overhead request và throughput.
6. Bật/tắt gzip ở cùng workload để so sánh byte rate, CPU và latency.
7. Theo dõi 429/503, timeout, WAL/buffer growth, rejected points và retry amplification.
8. Dừng thử nghiệm nếu vượt ngưỡng SLO hoặc ảnh hưởng workload production; không dùng dữ liệu thử gây lỗi trên bucket/database production.
9. Query lại một phần event ID hoặc time range để xác minh accepted count và freshness.
10. Lưu kết quả cùng version, cấu hình và dashboard snapshot để so sánh sau nâng cấp.

InfluxDB 3 Core khuyến nghị batch khoảng 10.000 line protocol lines hoặc 10 MB, lấy ngưỡng nào đạt trước; gzip có thể cải thiện đáng kể write performance tùy workload. Đây là điểm bắt đầu để benchmark, không phải một giới hạn cứng cho mọi hệ thống. <sup>[15]</sup>

### 11.2. Ma trận xác minh counter

| Tình huống thử | Kỳ vọng ở client | Kỳ vọng ở server |
| --- | --- | --- |
| Batch hợp lệ | attempted = accepted; rejected = 0 | Write counters tăng, response success |
| Batch partial write | attempted = accepted + rejected | Rejected counter tăng; response body nêu lỗi; phần hợp lệ query được |
| Batch malformed toàn phần | attempted được đếm; accepted = 0 | Request error tăng; rejected/parse error tăng theo endpoint |
| Token hết quyền | request failed; không tính là point rejection | 401/403 tăng; storage accepted không tăng |
| Payload quá lớn | request failed hoặc bị chia batch | 413 hoặc giới hạn tương ứng; không giả định đã ghi một phần |
| Server tạm unavailable | request failed/unknown tùy response | 503/429 hoặc timeout; retry/backoff được quan sát |
| Client timeout sau khi gửi | outcome unknown cho tới khi đối soát | Server có thể đã nhận và ghi; không cộng ngay vào rejected |

### 11.3. Xác minh tính nhất quán

Trong một cửa sổ test, so sánh:

```text
client_attempted_lines
  = client_accepted_lines
  + client_rejected_lines
  + client_unknown_outcome_lines

server_accepted_points
  ≈ client_accepted_points
```

Hai vế server/client có thể lệch tạm thời do scrape interval, async Cloud TSM, retries, duplicate writes hoặc khác đơn vị line/point. Ghi lại lý do sai lệch; không ép các counter bằng nhau bằng cách cộng/trừ thủ công.

Với Cloud TSM, đợi đến khi queue và rejected_points metric ổn định rồi mới đối soát. Với write timeout, query bằng event ID hoặc khóa nghiệp vụ ổn định trước khi gửi lại để tránh double write.

## 12. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| Request rate tăng nhưng points/s không tăng | Batch nhỏ, nhiều request rỗng/ít line hoặc client retry | Xem lines/request, bytes/request, retry rate và client queue |
| Points/s giảm, p95 latency tăng | IO/WAL bottleneck, CPU parse bão hòa, network hoặc concurrency quá cao | So sánh client/server latency, IO utilization, WAL/buffer và node mode |
| HTTP 400 tăng, rejected counter thấp | Lỗi cú pháp/validation trước storage writer hoặc metric rejection không bao phủ endpoint | Đọc response body, kiểm tra parser và client serializer |
| HTTP 422 tăng ở OSS v2 | Partial semantic rejection như schema/retention | Đọc response, xem `storage_writer_dropped_points` và field type |
| Cloud trả 204 nhưng dữ liệu thiếu | Write đã queue nhưng xử lý bất đồng bộ sau đó reject | Query `_monitoring.rejected_points`, kiểm tra queue/freshness |
| InfluxDB 3 Core trả 400 nhưng vẫn có dữ liệu mới | `accept_partial=true`, một phần batch đã được ingest | Đọc rejected line list/message; đối soát attempted/accepted/rejected |
| InfluxDB 3 trả 429 liên tục | WAL buffer đầy hoặc write limit/backpressure | Giảm concurrency, backoff, kiểm tra WAL flush và buffer usage |
| 503/timeout tăng cùng retry rate | Server/network không ổn định; retry đồng thời khuếch đại tải | Kiểm tra `Retry-After`, circuit breaker và retry policy |
| Rejection tăng sau deploy producer | Field type, timestamp precision, escaping hoặc schema thay đổi | So sánh payload trước/sau deploy và reason code |
| Rejection do timestamp bounds | Clock lệch hoặc explicit timestamp quá xa request time | Đồng bộ NTP; kiểm tra max-past/max-future trên mọi ingest node |
| Dashboard trống sau upgrade 3.11.5 | Alert còn group theo label `db` đã bị loại | Kiểm tra exposition labels, bỏ selector không còn tồn tại |
| Request count giảm mạnh sau upgrade 3.x | HTTP và gRPC metric families đã tách; dashboard cộng hai family cũ | Tính lại theo protocol; không cộng trùng series |
| Metrics báo accepted cao nhưng query chưa thấy dữ liệu | Counter đo ở bước khác, async Cloud queue hoặc `no_sync` | Kiểm tra semantics write, freshness và query theo event ID |

## 13. Checklist triển khai

- [ ] Ghi rõ InfluxDB version, edition, storage engine, write endpoint và node role.
- [ ] Xác nhận `/metrics` hoặc `_internal` có bật và scrape được bằng danh tính monitoring.
- [ ] Đọc HELP/TYPE và labels thực tế trước khi tạo PromQL.
- [ ] Theo dõi riêng request/s, lines/points/s, bytes/s, latency p50/p95/p99.
- [ ] Theo dõi riêng rejected point/line rate và HTTP/gRPC request error rate.
- [ ] Đếm attempted/accepted/rejected/unknown ở client hoặc gateway.
- [ ] Phân biệt 400 malformed, 400 partial write, 422 semantic rejection, 429 backpressure và 5xx.
- [ ] Với Cloud TSM, theo dõi `_monitoring.rejected_points` sau response 204.
- [ ] Với InfluxDB 1.x Enterprise production, cân nhắc dedicated monitoring OSS instance và Telegraf forwarding.
- [ ] Với InfluxDB 2.x, scrape HTTP API and storage writer metrics; dùng `storage_writer_*_sum` cho point counts.
- [ ] Với InfluxDB 3, scrape từng ingest node và chọn metric family theo storage engine.
- [ ] Cập nhật dashboard khi metric labels/families thay đổi sau upgrade.
- [ ] Dùng labels có cardinality thấp; không gắn raw error, token, device ID hoặc request ID.
- [ ] Alert theo baseline/SLO và minimum sample count; không alert theo một request đơn lẻ.
- [ ] Load test bằng payload/schema tương tự production; xác minh dữ liệu queryable và freshness.
- [ ] Dùng backoff/jitter cho 429/503; timeout không rõ kết quả phải được đối soát trước retry.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/): `write`, `httpd`, `shard` và TSM metrics.
2. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): monitor settings, `_internal`, Telegraf và dedicated monitoring instance.
3. [InfluxDB 1 OSS — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): `/write`, precision, response status và line protocol.
4. [InfluxDB OSS v2 — Metrics endpoint](https://docs.influxdata.com/influxdb/v2/api/metrics/): `GET /metrics` và Prometheus exposition.
5. [InfluxDB OSS v2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): HTTP API, storage writer, shard và rejected-point metrics.
6. [InfluxDB OSS v2 — Write data troubleshooting](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/): status, partial write và rejected points.
7. [InfluxDB Cloud TSM — Troubleshoot write errors and rejected points](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/): asynchronous writes và `_monitoring.rejected_points`.
8. [InfluxDB Cloud TSM — Write API](https://docs.influxdata.com/influxdb/cloud/api/write/): response semantics và status codes.
9. [InfluxDB 3 Core — Write data troubleshooting](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/): rejected lines, partial writes và response body.
10. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, `no_sync` và write response.
11. [InfluxDB 3 Enterprise — Configure cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): ingest node metrics và `/metrics`.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): write/rejection metrics, timestamp bounds và WAL behavior.
13. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): metric labels, storage engine and HTTP/gRPC metric changes.
14. [Telegraf — Scrape Prometheus metrics](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/): `inputs.prometheus` và `metric_version = 2`.
15. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): batch size, gzip, precision và NTP.
16. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): rate, increase, histogram và label selectors.

**Ghi nhớ:** Đo write hiệu quả phải tách request, point/line, byte và latency; phân biệt partial rejection với request failure; lấy counter đúng theo InfluxDB generation/storage engine; và xác nhận dữ liệu queryable sau write. Khi metric thay đổi theo release, kiểm tra lại HELP/TYPE/labels trước khi sửa dashboard và alert.
