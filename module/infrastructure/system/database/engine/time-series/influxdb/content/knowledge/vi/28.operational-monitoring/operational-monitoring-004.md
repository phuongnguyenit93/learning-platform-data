# Đo độ trễ truy vấn, số truy vấn chạy và timeout

> **Chương: Giám sát vận hành.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào khả năng quan sát hoạt động truy vấn: đo độ trễ từ phía client và server, đếm query đang thực thi hoặc chờ slot, phát hiện truy vấn kéo dài, và thiết lập timeout để bảo vệ tài nguyên. Công cụ khác nhau theo thế hệ: InfluxDB 1.x dùng InfluxQL query management; InfluxDB 2.x cung cấp query-controller metrics và Flux profiler; InfluxDB 3 dùng system.queries, query telemetry và giới hạn concurrency theo phiên bản.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt query latency, query throughput, số query đang chạy, số query đang chờ và tỷ lệ query thất bại.
2. Đo thời gian request từ ứng dụng và thời gian thực thi bên trong InfluxDB.
3. Theo dõi query controller metrics trên InfluxDB OSS 2.x.
4. Dùng SHOW QUERIES và KILL QUERY trên InfluxDB 1.x.
5. Dùng Flux profiler để tách thời gian toàn query và thời gian từng operator.
6. Truy vấn system.queries của InfluxDB 3 để xem query đang chạy và query gần đây.
7. Đọc plan_duration, permit_duration, execute_duration và end2end_duration.
8. Dùng query telemetry để điều tra chunk, cache và file-read statistics khi edition hỗ trợ.
9. Phân biệt server-side query timeout, client deadline, HTTP/proxy timeout và object-store request timeout.
10. Cấu hình max-concurrent-queries phù hợp với sức tải và phiên bản.
11. Thiết kế dashboard và alert cho p95/p99 latency, queue depth, active queries và timeout rate.
12. Thực hiện runbook khi query chậm, queue tăng hoặc client timeout.

## 2. Những đại lượng cần đo

Một hệ thống giám sát query cần đo nhiều lớp. Một giá trị duration duy nhất không đủ để kết luận query chậm ở đâu.

| Đại lượng | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Request latency | Thời gian client gửi request đến khi nhận kết quả hoặc lỗi | Người dùng phải chờ bao lâu? |
| Plan duration | Thời gian parse/plan query ở server | Query có tốn thời gian chuẩn bị không? |
| Queue/permit duration | Thời gian chờ được cấp quyền thực thi | Hệ thống có quá tải concurrency không? |
| Execute duration | Thời gian query thực thi | Query engine có xử lý chậm không? |
| End-to-end duration | Tổng thời gian xử lý phía server | Một query mất bao lâu từ đầu đến cuối? |
| Active queries | Số query đang được xử lý | Bao nhiêu query đang chiếm tài nguyên? |
| Queued queries | Số query đang chờ slot | Có nghẽn ở admission/concurrency không? |
| Query throughput | Số query được nhận hoặc hoàn thành trong một đơn vị thời gian | Hệ thống xử lý được bao nhiêu request? |
| Error/timeout rate | Tỷ lệ query thất bại hoặc hết thời gian | Người dùng có nhận được kết quả ổn định không? |
| Query memory | Bộ nhớ tối đa hoặc bộ nhớ thực thi | Có query gây áp lực RAM không? |

### 2.1. Latency không đồng nghĩa với execution time

Ví dụ một dashboard query mất 8 giây ở phía ứng dụng. Thời gian đó có thể gồm:

- 200 ms network và xác thực.
- 300 ms query planning.
- 4 giây chờ slot vì concurrency limit đã đầy.
- 2,5 giây thực thi.
- 1 giây serialize và truyền kết quả.

Nếu chỉ đo execute duration, người vận hành sẽ thấy query chạy 2,5 giây và có thể bỏ qua nguyên nhân chính là hàng đợi. Nếu chỉ đo client latency, sẽ biết người dùng đang chờ lâu nhưng không biết thời gian bị tiêu tốn ở lớp nào.

Vì vậy, hãy kết hợp client latency với server-side duration và queue metrics. So sánh các thành phần cùng một khoảng thời gian và cùng một query ID khi hệ thống cung cấp định danh.

### 2.2. Dùng histogram thay vì chỉ lấy trung bình

Trung bình có thể che giấu một số ít query rất chậm. Ví dụ 95 query chạy 100 ms và 5 query chạy 8 giây có thể tạo average không quá lớn, nhưng người dùng gặp query chậm vẫn bị ảnh hưởng.

Theo dõi tối thiểu:

- p50: trải nghiệm điển hình.
- p95: phần lớn query hoàn thành trong ngưỡng nào.
- p99: đuôi latency và những query hiếm nhưng rất chậm.
- Max: hữu ích khi điều tra sự cố, nhưng nhạy với một request bất thường.

Với Prometheus histogram, dùng histogram_quantile() trên các bucket đã được cộng theo đúng nhãn cần phân tích. Không tính percentile bằng cách lấy trung bình các percentile của từng node.

## 3. Khác biệt theo thế hệ InfluxDB

| Thế hệ | Công cụ theo dõi query | Quản lý query đang chạy | Timeout và concurrency |
|---|---|---|---|
| InfluxDB 1.x | SHOW QUERIES, logs, _internal và /metrics | KILL QUERY theo qid | coordinator query-timeout, max-concurrent-queries, log-queries-after |
| InfluxDB 2.x | /metrics với QC metrics, Flux profiler | Không có bộ lệnh SHOW/KILL tương đương cho Flux | Client/API timeout; query controller metrics cho active, queueing và duration |
| InfluxDB 3 Core | system.queries, query plan và /metrics tùy phiên bản | Xem trạng thái qua system.queries; kiểm tra khả năng quản lý theo release | --max-concurrent-queries; client/Flight deadline; không dùng cấu hình query-timeout của v1 |
| InfluxDB 3 Enterprise | system.queries, query telemetry và metrics | Xem query đang chạy, lịch sử gần đây và thông tin node | Concurrency limit; API runtime; timeout theo client/service và chính sách triển khai |

InfluxDB 1.x và 2.x dùng TSM/TSI; InfluxDB 3 dùng DataFusion/Parquet. Vì vậy, tên metric, cấu trúc truy vấn hệ thống và cách kiểm soát concurrency khác nhau. Không sao chép lệnh hoặc cấu hình từ thế hệ này sang thế hệ khác mà chưa kiểm tra edition và version.

## 4. Đo query latency từ phía ứng dụng

Client latency là chỉ số gần nhất với trải nghiệm người dùng. Ứng dụng nên ghi lại thời gian bắt đầu, thời gian kết thúc, kết quả và loại query.

Ví dụ đo bằng Python với monotonic clock:

```python
from time import perf_counter

started = perf_counter()
try:
    result = client.query(query)
    status = "success"
except Exception:
    status = "error"
    raise
finally:
    elapsed_seconds = perf_counter() - started
    metrics.histogram(
        "influx_query_client_duration_seconds"
    ).observe(elapsed_seconds)
    metrics.counter(
        "influx_query_requests_total",
        labels={"status": status}
    ).inc()
```

Đây là pseudocode minh họa cách instrument ở ứng dụng; tên metrics và API metrics phụ thuộc thư viện đang dùng. Dùng perf_counter hoặc monotonic clock để đo duration vì đồng hồ này không bị thay đổi bởi việc đồng bộ thời gian hệ thống.

Nên ghi thêm metadata có cardinality được kiểm soát:

- application hoặc service.
- query class, ví dụ dashboard, API, batch.
- database hoặc logical workload nếu không nhạy cảm.
- kết quả success, timeout, cancelled hoặc error.
- client library và transport HTTP/Flight.
- query fingerprint đã chuẩn hóa.

Không gắn nguyên câu SQL có giá trị literal, user ID hoặc token vào label Prometheus. Query text có thể chứa dữ liệu nhạy cảm và tạo cardinality rất cao. Nếu cần điều tra từng câu query, lưu fingerprint và log có kiểm soát quyền truy cập.

## 5. InfluxDB 1.x: SHOW QUERIES và KILL QUERY

InfluxDB 1.x cung cấp query management cho InfluxQL. Đây là công cụ trực tiếp để tìm query đang chạy và dừng query gây quá tải.

### 5.1. Liệt kê query đang chạy

```sql
SHOW QUERIES
```

Kết quả có thể gồm:

| Cột | Ý nghĩa |
|---|---|
| qid | Query ID dùng với KILL QUERY |
| query | Nội dung InfluxQL |
| database | Database được truy vấn |
| duration | Thời gian query đã chạy |
| status | Trạng thái query |
| user | Người dùng khởi chạy, nếu authentication hỗ trợ |

Ví dụ kết quả:

```text
qid  query                              database  duration  status   user
---  -----                              --------  --------  ------   ----
37   SHOW QUERIES                                 100368u   running  admin
36   SELECT mean(value) FROM cpu        telegraf  18s       running  app
```

Duration hiển thị theo đơn vị thời gian của InfluxDB. Hãy đọc đúng suffix, không mặc định mọi giá trị đều là giây.

### 5.2. Dừng query quá tải

Dùng qid lấy từ SHOW QUERIES:

```sql
KILL QUERY 36
```

Trong InfluxDB Enterprise cluster, kết quả SHOW QUERIES có node/host tương ứng; khi cần dừng query trên node cụ thể, dùng cú pháp KILL QUERY có chỉ định host theo tài liệu phiên bản đang chạy.

KILL QUERY là thao tác can thiệp trực tiếp vào query đang thực thi. Trước khi dừng, xác định query có phải báo cáo quan trọng, task định kỳ hoặc request phục vụ người dùng hay không. Ghi lại qid, database, query text đã được che dữ liệu nhạy cảm, owner và lý do dừng để phục vụ hậu kiểm.

### 5.3. Cấu hình giới hạn trong InfluxDB 1.x

Các cấu hình nằm trong section coordinator của InfluxDB OSS 1.x:

```toml
[coordinator]
  max-concurrent-queries = 64
  query-timeout = "30s"
  log-queries-after = "2s"
```

Ý nghĩa:

| Option | Tác dụng |
|---|---|
| max-concurrent-queries | Số query được chạy đồng thời tối đa |
| query-timeout | Thời gian tối đa một query được phép chạy trước khi server dừng query |
| log-queries-after | Ngưỡng duration để ghi log query chậm |

Giá trị mặc định trong tài liệu InfluxDB 1.x:

- max-concurrent-queries = 0: không giới hạn.
- query-timeout = 0s: không giới hạn thời gian query.
- log-queries-after = 0s: không ghi slow-query log theo ngưỡng này.

Nếu vượt max-concurrent-queries, query mới không được thực thi và server trả lỗi max concurrent queries reached. Nếu query vượt query-timeout, server dừng query và trả lỗi query timeout reached. Khi vượt log-queries-after, server ghi thông báo Detected slow query.

Tên biến môi trường tương ứng trên InfluxDB OSS 1.x gồm:

```text
INFLUXDB_COORDINATOR_MAX_CONCURRENT_QUERIES
INFLUXDB_COORDINATOR_QUERY_TIMEOUT
INFLUXDB_COORDINATOR_LOG_QUERIES_AFTER
```

### 5.4. Đọc slow-query log

Khi log-queries-after được bật, log có thể chứa:

- Thời điểm phát hiện.
- Query text.
- qid.
- Database.
- Threshold đã cấu hình.

Slow-query log giúp tìm query vượt ngưỡng, nhưng không thay thế histogram latency. Log chỉ ghi query vượt threshold; nó không cung cấp phân phối latency của tất cả query.

Trên hệ thống dùng systemd, xem log service bằng journalctl theo tên unit đã triển khai. Với file log, dùng đường dẫn cấu hình thực tế của server.

## 6. InfluxDB 2.x: /metrics và query controller

InfluxDB OSS 2.x cung cấp endpoint:

```http
GET http://localhost:8086/metrics
```

Endpoint trả metrics theo Prometheus exposition format. Có thể dùng Prometheus scrape trực tiếp hoặc dùng Telegraf/InfluxDB scraper để lưu metrics vào một hệ thống monitoring.

### 6.1. Các QC metrics quan trọng

Query Controller (QC) có các metric giúp tách trạng thái query:

| Metric | Ý nghĩa | Dùng để theo dõi |
|---|---|---|
| qc_all_active | Số query trong mọi trạng thái | Tổng số query đang được controller quản lý |
| qc_compiling_active | Số query đang compile | Nghẽn ở bước biên dịch Flux |
| qc_executing_active | Số query đang thực thi | Số query đang chiếm tài nguyên xử lý |
| qc_queueing_active | Số query đang chờ | Nghẽn admission hoặc quá nhiều query đồng thời |
| qc_all_duration_seconds | Histogram thời gian trong mọi trạng thái | Phân phối duration tổng |
| qc_compiling_duration_seconds | Histogram thời gian compile | Phát hiện compile chậm |
| qc_executing_duration_seconds | Histogram thời gian execute | Đo execution latency |
| qc_queueing_duration_seconds | Histogram thời gian chờ | Đo queue latency |
| qc_requests_total | Tổng số query request theo kết quả | Throughput và số query thành công |

Đây là các metric thuộc InfluxDB OSS 2.x. Không giả định tên metric QC này tồn tại nguyên vẹn trên InfluxDB 3.

### 6.2. Lấy số query đang thực thi

Trong Prometheus, có thể dùng:

```promql
sum(qc_executing_active)
```

Số query đang chờ:

```promql
sum(qc_queueing_active)
```

Tổng số query trong mọi trạng thái:

```promql
sum(qc_all_active)
```

Các metric là gauge nên đọc trực tiếp giá trị hiện tại. Không dùng rate() cho gauge active count. Có thể group theo org nếu cần phân tích tenant riêng, nhưng tránh biến org ID thành nhãn có cardinality quá lớn trong hệ thống nhiều tổ chức.

### 6.3. Đo p95 execution duration

QC có histogram qc_executing_duration_seconds. Tính p95 trên 5 phút:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

Tương tự, p99:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

Nếu cần đo thời gian chờ:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_queueing_duration_seconds_bucket[5m])
  )
)
```

Không cộng percentile của từng organization hoặc instance. Hãy cộng bucket theo le trước, sau đó tính histogram_quantile trên histogram đã tổng hợp.

### 6.4. Query request throughput và tỷ lệ thành công

Tốc độ query request:

```promql
sum(rate(qc_requests_total[5m]))
```

Tốc độ query thành công:

```promql
sum(rate(qc_requests_total{result="success"}[5m]))
```

Nếu metric có nhãn result khác success, kiểm tra exposition thực tế để xác định các giá trị error. Không tự giả định một nhãn failure cụ thể khi chưa kiểm tra metric của phiên bản đang triển khai.

### 6.5. Phân biệt HTTP request latency và query execution latency

InfluxDB OSS 2.x có HTTP API histogram http_api_request_duration_seconds. Metric này đo thời gian server phản hồi HTTP request. Nó có thể bao gồm request không phải query.

Để đo query endpoint, lọc nhãn path/handler phù hợp với metric thực tế. Ví dụ minh họa:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_api_request_duration_seconds_bucket{
        path="/api/v2/query"
      }[5m]
    )
  )
)
```

Tên route hoặc label có thể thay đổi theo release và loại request. Trước khi tạo dashboard, mở /metrics và xác nhận label path, handler, status. HTTP request duration cũng có thể chịu ảnh hưởng serialization và network response, vì vậy hãy so sánh với QC executing duration.

### 6.6. Flux profiler đo một query cụ thể

Flux profiler giúp phân tích một script, không phải bảng điều khiển toàn bộ query đang chạy.

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
```

- Profiler query cung cấp thống kê cho toàn script.
- Profiler operator cung cấp thời gian và số liệu theo từng operator.
- Dùng profiler để xác định bước filter, group, aggregate hoặc transformation tốn thời gian.
- Dùng QC metrics để quan sát tải query của cả instance.

InfluxDB 1.x và 2.x không có bộ lệnh SHOW QUERIES/KILL QUERY tương đương cho Flux. Không dùng KILL QUERY như một cơ chế quản lý Flux query trong InfluxDB 2.x.

## 7. InfluxDB 3: system.queries

InfluxDB 3 Core và Enterprise cung cấp system table queries để xem các query gần đây và trạng thái thực thi. Bảng này là system data phục vụ quan sát hoạt động server; không nên coi nó như kho lịch sử truy vấn lâu dài.

### 7.1. Các cột thường dùng

| Cột | Ý nghĩa |
|---|---|
| id | Query ID |
| phase | Giai đoạn/trạng thái query |
| issue_time | Thời điểm query được gửi |
| query_type | Loại query, ví dụ sql hoặc influxql |
| query_text | Nội dung query |
| partitions | Số partition liên quan |
| parquet_files | Số Parquet file liên quan |
| plan_duration | Thời gian lập kế hoạch |
| permit_duration | Thời gian chờ quyền/slot thực thi |
| execute_duration | Thời gian thực thi |
| end2end_duration | Thời gian xử lý phía server từ đầu đến cuối |
| compute_duration | Thời gian compute |
| max_memory | Bộ nhớ tối đa được ghi nhận |
| success | Query có thành công không |
| running | Query còn đang chạy không |
| cancelled | Query có bị hủy không |

Schema có thể mở rộng theo release và storage engine. Trước khi xây dashboard production, kiểm tra schema bằng information_schema.columns hoặc xem output thực tế của system.queries trên đúng server.

### 7.2. Xem query đang chạy

Ví dụ:

```sql
SELECT
    id,
    issue_time,
    query_type,
    phase,
    execute_duration,
    end2end_duration,
    max_memory,
    running,
    cancelled
FROM system.queries
WHERE running = true
ORDER BY issue_time DESC
```

Query này cho biết các request còn ở trạng thái running theo system query log. Có thể xem query_text khi cần điều tra, nhưng cần hạn chế quyền truy cập và che literal nhạy cảm trước khi xuất ra log/dashboard.

### 7.3. Đếm query đang chạy

```sql
SELECT count(*) AS running_queries
FROM system.queries
WHERE running = true
```

Đây là phép đếm snapshot tại thời điểm truy vấn system table. Nếu dashboard lấy mẫu mỗi 15 giây, có thể bỏ lỡ một spike rất ngắn. Kết hợp với metrics scrape hoặc sampling interval ngắn hơn nếu cần theo dõi tải tức thời.

### 7.4. Xem query chậm gần đây

```sql
SELECT
    id,
    issue_time,
    query_type,
    phase,
    plan_duration,
    permit_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success,
    cancelled
FROM system.queries
WHERE issue_time > now() - INTERVAL '15 minutes'
ORDER BY end2end_duration DESC
LIMIT 20
```

Các duration được biểu diễn theo kiểu duration của engine, thường có dạng ISO 8601 như PT0.032S. Đọc đúng đơn vị trước khi đặt threshold. Không tự chuyển giá trị chuỗi thành số giây bằng cách cắt ký tự thủ công.

### 7.5. Tách queue wait và execution

Một query có:

- plan_duration cao: query planning hoặc xử lý metadata tốn thời gian.
- permit_duration cao: query chờ slot/concurrency admission.
- execute_duration cao: thời gian thực thi thực tế cao.
- end2end_duration cao nhưng execute_duration thấp: xem lại planning, queue, fetch và các overhead khác.
- max_memory cao: query tiêu thụ nhiều bộ nhớ, có nguy cơ làm giảm khả năng phục vụ query khác.

Ví dụ:

| Chỉ số | Query A | Query B |
|---|---:|---:|
| plan_duration | 100 ms | 100 ms |
| permit_duration | 4 s | 20 ms |
| execute_duration | 500 ms | 4 s |
| end2end_duration | 4,7 s | 4,2 s |

Query A chủ yếu chậm do chờ slot; Query B chủ yếu chậm do thực thi. Hai trường hợp cần hướng xử lý khác nhau.

### 7.6. Giới hạn kích thước query log

InfluxDB 3 có giới hạn số entry trong query log. Tên option hiện hành là --query-log-max-entries; tên cũ trước 3.11 là --query-log-size. Giá trị mặc định được tài liệu cấu hình ghi là 1.000 entry.

Khi vượt giới hạn, entry cũ bị loại để nhường chỗ cho query mới. Nếu cần điều tra lâu hơn, hãy export metrics/logs sang hệ thống quan sát riêng thay vì dựa vào system.queries như kho lưu trữ vĩnh viễn.

## 8. Query telemetry trong InfluxDB 3 Enterprise

Ngoài system.queries, tài liệu Enterprise có endpoint query telemetry để lấy thông tin thực thi chi tiết:

```http
GET /api/v3/query_sql_telemetry
```

Ví dụ:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

Response có thể gồm:

- query_id: định danh query.
- execution_time_us: thời gian thực thi tính bằng microsecond.
- chunks: thống kê theo chunk.
- cache_stats: tỷ lệ hit/miss theo loại cache.
- file_stats: thống kê đọc file.

Dùng query_id để đối chiếu với query log hoặc trace mà hệ thống cung cấp. Query telemetry hữu ích khi execute duration cao nhưng chưa rõ thời gian bị tiêu tốn ở chunk nào, cache hay file read.

Endpoint và các trường telemetry phụ thuộc edition/version. Nếu server không cung cấp endpoint này, dùng system.queries, EXPLAIN ANALYZE và metrics có sẵn; không giả định mọi bản Core đều có đầy đủ Enterprise query telemetry.

## 9. InfluxDB 3: giới hạn concurrency

### 9.1. Option max-concurrent-queries

InfluxDB 3 Core và Enterprise có option:

```text
--max-concurrent-queries
```

Option giới hạn số query được chạy đồng thời. Query vượt giới hạn sẽ chờ trong queue cho đến khi có slot trống.

Trên các bản InfluxDB 3.12 trở lên, mặc định đã chuyển sang giới hạn hữu hạn:

max(50, 4 × P)

Trong đó P là effective query parallelism, bằng giá trị nhỏ hơn giữa số CPU core được sử dụng và số DataFusion threads. Với Enterprise, số core còn phụ thuộc license.

Trước thay đổi ở 3.12, mặc định về concurrency query gần như không giới hạn. Vì vậy, khi nâng cấp cần kiểm tra tải thực tế và không giả định server vẫn nhận vô hạn query chạy song song.

### 9.2. Cấu hình khi khởi động

Ví dụ:

```bash
influxdb3 serve \
  --max-concurrent-queries=64 \
  --node-id=node0 \
  --object-store=file \
  --data-dir=~/.influxdb3
```

Ví dụ chỉ minh họa option; giữ các tham số node, object store và data directory đúng môi trường triển khai. Không dùng 64 như một giá trị mặc định cho mọi server. Chọn dựa trên CPU, DataFusion parallelism, memory pool, query mix và benchmark.

### 9.3. Runtime API trên Enterprise

InfluxDB 3 Enterprise cung cấp API để đọc, đổi và reset query concurrency limit:

| Method | Route | Tác dụng |
|---|---|---|
| GET | /api/v3/configure/query_concurrency_limit | Đọc limit hiện tại |
| PUT | /api/v3/configure/query_concurrency_limit | Đổi limit runtime |
| DELETE | /api/v3/configure/query_concurrency_limit | Reset về giá trị khởi động |

Đọc limit:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer ADMIN_TOKEN"
```

Đặt limit:

```bash
curl --request PUT \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer ADMIN_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{"max_concurrent_queries":32}'
```

Giá trị dưới 16 bị từ chối trừ khi request có force=true. Giá trị 0 không hợp lệ; bỏ trường hoặc đặt null để khôi phục limit khởi động theo API version. API này yêu cầu quyền quản trị và chỉ dùng trên Enterprise theo tài liệu Server information.

### 9.4. Chọn concurrency không chỉ dựa trên số CPU

Nếu tăng concurrency quá cao:

- Nhiều query tranh CPU và DataFusion threads.
- Query nặng cùng lúc làm tăng memory pressure.
- Object-store/file fetch có thể tăng đột biến.
- p95/p99 latency tăng dù số request được nhận nhiều hơn.

Nếu đặt concurrency quá thấp:

- Query nhẹ phải chờ dù tài nguyên còn trống.
- Dashboard có thể chậm do permit/queue duration.
- Throughput tổng có thể thấp hơn khả năng server.

Theo dõi executing count, queued count, permit duration, execute duration, max memory và CPU. Thay đổi từng bước rồi đo lại.

## 10. Timeout: phân biệt các lớp

Timeout không phải một cấu hình duy nhất. Một request có thể hết thời gian ở client, proxy, server hoặc backend storage.

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| Client timeout/deadline | Thời gian ứng dụng chờ response | SDK HTTP read timeout hoặc Flight deadline |
| Proxy/load balancer timeout | Thời gian proxy chờ upstream | Reverse proxy idle/read timeout |
| Server query timeout | Server dừng query khi quá thời gian cho phép | InfluxDB 1.x coordinator query-timeout |
| Admission/concurrency wait | Query chờ slot trước khi chạy | permit duration trong InfluxDB 3 |
| Object-store request timeout | Timeout cho một request đọc/ghi object store | --object-store-request-timeout trong InfluxDB 3 |
| Write timeout | Thời gian chờ thao tác ghi | Không phải query timeout |

Một lỗi client timeout không tự chứng minh server đã hủy query. Client có thể đã ngừng chờ trong khi server vẫn còn xử lý, tùy transport, driver và cách cancellation được triển khai. Sau timeout, kiểm tra server query log hoặc metrics để xác định query đã kết thúc, bị cancel hay còn chạy.

### 10.1. Timeout của InfluxDB 1.x

InfluxDB 1.x có server-side query-timeout trong section coordinator. Giá trị 0 tắt giới hạn; khi query vượt ngưỡng, server dừng query và trả query timeout reached.

Đồng thời, max-concurrent-queries kiểm soát số query chạy song song. Hai option giải quyết hai vấn đề khác nhau:

- query-timeout giới hạn thời gian một query có thể chiếm tài nguyên.
- max-concurrent-queries giới hạn số query cùng chiếm tài nguyên.

Không chỉ tăng timeout khi query chậm. Trước tiên xác định query có thực sự cần chạy lâu hay đang đọc quá nhiều dữ liệu, group quá nhiều series hoặc trả response quá lớn.

### 10.2. Timeout của InfluxDB 2.x

Với InfluxDB 2.x, cần phân biệt:

- Timeout trong client/HTTP stack.
- HTTP server timeout như http-write-timeout.
- Query execution metrics từ QC.
- Thời gian compile và execute của Flux profiler.

Các option HTTP như http-idle-timeout hoặc http-write-timeout điều khiển vòng đời kết nối/response; chúng không đồng nghĩa với một giới hạn query execution theo ngữ nghĩa coordinator query-timeout của InfluxDB 1.x.

InfluxDB 2.x không có bộ lệnh SHOW QUERIES/KILL QUERY tương đương cho Flux. Dùng client deadline, QC metrics, Flux profiler và log để điều tra. Không áp dụng option coordinator query-timeout của v1 vào file cấu hình v2.

### 10.3. Timeout của InfluxDB 3

Với InfluxDB 3, cần phân biệt deadline của SDK/client với concurrency limit của server. Cấu hình --max-concurrent-queries kiểm soát số query được cấp slot, không phải thời gian tối đa của từng query.

Python InfluxDB 3 client có thể truyền timeout cho Flight call:

```python
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
)

result = client.query(
    query="SELECT * FROM temperature WHERE time > now() - INTERVAL '1 hour'",
    timeout=5,
)
```

Giá trị timeout trong ví dụ là 5 giây và áp dụng cho FlightCallOptions của client. Đây là deadline phía client/transport; không nhầm với một option server-side query-timeout chung của InfluxDB 1.x.

Trong InfluxDB 3 Core/Enterprise, option object-store-request-timeout điều khiển HTTP request tới object store. Nó không phải thời gian tối đa của toàn bộ query. Query còn có planning, queue, DataFusion execution, file reads và serialization.

### 10.4. Timeout phân tầng theo loại query

Có thể dùng các mức khởi đầu theo loại workload, sau đó điều chỉnh bằng p95/p99 thực tế:

| Loại query | Timeout khởi đầu tham khảo | Ghi chú |
|---|---:|---|
| Dashboard tương tác | 10 giây | Người dùng cần phản hồi nhanh |
| API ứng dụng thông thường | 60 giây | Có thể dài hơn nếu query có SLA khác |
| Development/test hỗn hợp | 2 phút | Hữu ích khi điều tra query mới |
| Báo cáo/ETL nền | 5 phút | Query phân tích có thể cần thời gian dài hơn |

Các mức trên là khuyến nghị khởi đầu trong tài liệu Cloud Dedicated, không phải giá trị mặc định của InfluxDB OSS/Core/Enterprise tự host. Với self-hosted, đặt timeout tại client, gateway và service theo SLA của workload.

### 10.5. Retry khi timeout

Không retry ngay lập tức và vô hạn. Nếu hệ thống đang quá tải, retry đồng loạt có thể làm queue tăng thêm.

Dùng:

1. Exponential backoff.
2. Jitter để tránh nhiều client retry cùng thời điểm.
3. Giới hạn tổng thời gian của operation.
4. Circuit breaker khi tỷ lệ timeout hoặc lỗi tăng.
5. Giới hạn số retry.
6. Idempotency hoặc cơ chế bảo đảm query retry không gây tác dụng phụ.

Query SELECT thường an toàn hơn thao tác ghi hoặc tác vụ có side effect. Với request ghi, cần hiểu semantics retry và deduplication trước khi tự động thử lại.

## 11. Thiết kế dashboard giám sát query

Một dashboard vận hành nên có các panel sau:

| Panel | Metric hoặc nguồn dữ liệu | Mục đích |
|---|---|---|
| Query request rate | qc_requests_total hoặc HTTP query count | Biết tải query |
| Active queries | qc_executing_active hoặc system.queries running | Số query đang thực thi |
| Queued queries | qc_queueing_active hoặc permit duration | Phát hiện nghẽn concurrency |
| Query latency p50/p95/p99 | QC histogram hoặc system.queries duration | Theo dõi trải nghiệm |
| HTTP latency p95 | http_api_request_duration_seconds | Đo thời gian server trả response |
| Query failures | query request result/status hoặc success=false | Phát hiện lỗi |
| Client timeouts | Metrics từ ứng dụng | Biết người dùng đã hết thời gian chờ |
| Query memory | max_memory trong system.queries | Tìm query tiêu tốn RAM |
| Query type | query_type SQL/InfluxQL | Phân biệt workload |
| Node CPU/memory | OS metrics và InfluxDB metrics | Đối chiếu với saturation |

### 11.1. Alert theo xu hướng, không chỉ một sample

Ví dụ logic alert:

- p95 query latency vượt SLO trong 5 phút liên tục.
- Queue count lớn hơn 0 và permit duration tăng liên tục.
- Executing query count sát concurrency limit trong một khoảng đủ dài.
- Tỷ lệ timeout vượt baseline.
- Số query failed tăng cùng lúc CPU hoặc memory tăng.

Không đặt một con số chung cho mọi cụm. Baseline của một node 4 core khác cụm Enterprise có nhiều query nodes. Chọn threshold dựa trên SLA, tải giờ cao điểm và khả năng xử lý của deployment.

### 11.2. Phân biệt saturation và demand

Active query count tăng chưa chắc là sự cố. Nếu throughput tăng tương ứng và latency ổn định, hệ thống có thể đang phục vụ thêm tải bình thường.

Dấu hiệu saturation thường là:

- Queue count tăng.
- Permit duration tăng.
- p95/p99 latency tăng.
- Throughput không tăng dù request rate tăng.
- CPU hoặc memory gần giới hạn.
- Timeout/error rate tăng.

Theo dõi các chỉ số cùng nhau để tránh alert false positive.

## 12. Runbook: query latency tăng

Khi p95/p99 tăng:

1. Xác định thời điểm bắt đầu và workload bị ảnh hưởng.
2. Kiểm tra query request rate, active count và queue count.
3. Đối chiếu client latency với server execute duration.
4. Xác định query type, database, service và fingerprint phổ biến.
5. Xem top query theo end2end duration và max_memory nếu có system.queries.
6. Với InfluxDB 2.x, chạy Flux profiler cho query đại diện.
7. Với InfluxDB 3, chạy EXPLAIN ANALYZE và query telemetry khi có.
8. Kiểm tra time range, filter, group cardinality, aggregate window và projection.
9. Đối chiếu CPU, memory, cache, object-store latency và file count.
10. Chỉ thay đổi concurrency hoặc memory settings sau khi đã xác định bottleneck.

Không tăng max concurrency như phản xạ đầu tiên. Nếu query đang tiêu thụ nhiều memory, tăng số query chạy song song có thể làm OOM nhanh hơn.

## 13. Runbook: số query đang chạy hoặc queue tăng

### 13.1. InfluxDB 1.x

- Chạy SHOW QUERIES.
- Xác định query có duration bất thường.
- Kiểm tra database, user và query text.
- Nếu query gây quá tải, đánh giá trước khi dùng KILL QUERY qid.
- Xem coordinator settings và slow-query log.
- Rà lại client retry, dashboard refresh interval và scheduled jobs.

### 13.2. InfluxDB 2.x

- Scrape /metrics.
- So sánh qc_executing_active với qc_queueing_active.
- Xem qc_executing_duration_seconds và qc_queueing_duration_seconds.
- Kiểm tra HTTP query request rate và response status.
- Chạy Flux profiler cho các query đại diện.
- Rà dashboard refresh interval và Flux tasks có chạy chồng lịch hay không.

### 13.3. InfluxDB 3

- Truy vấn system.queries với running=true.
- So sánh permit_duration và execute_duration.
- Xem max_memory, query_type, issue_time và phase.
- Kiểm tra max-concurrent-queries và version 3.12+.
- Nếu Enterprise, đọc runtime concurrency limit qua API.
- Kiểm tra query node hoặc specialized node đang nhận request.
- Xem query telemetry khi cần điều tra chunk/cache/file statistics.

Nếu queue tăng nhưng execute duration ổn định, có thể limit quá thấp hoặc request burst. Nếu execute duration và max_memory cùng tăng, hãy điều tra query plan, file scans và resource contention trước khi nâng concurrency.

## 14. Bài thực hành: đo latency và phát hiện query timeout

Mục tiêu: một dashboard CPU có p95 latency mục tiêu 2 giây, tối đa 20 query đang thực thi, và timeout phía ứng dụng 10 giây.

### Bước 1 — Xác định query đại diện

Dùng cùng một query, database, time range và tag filter cho tất cả lần đo. Không so sánh hai query khác workload.

### Bước 2 — Đo baseline

Ghi lại:

- p50, p95, p99 client latency.
- Server execute duration.
- Số query executing và queueing.
- Tỷ lệ success/error/timeout.
- CPU và memory.

### Bước 3 — Tạo tải kiểm thử

Tăng số client đồng thời theo các mức 5, 10, 20, 30. Mỗi mức chạy đủ lâu để thu được histogram ổn định. Không dùng production để tạo tải nhân tạo gây quá tải.

### Bước 4 — Quan sát InfluxDB 2.x

Scrape /metrics và theo dõi:

```promql
sum(qc_executing_active)

sum(qc_queueing_active)

histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
```

### Bước 5 — Quan sát InfluxDB 3

Chạy:

```sql
SELECT
    count(*) AS query_count,
    avg(execute_duration) AS avg_execute_time,
    max(max_memory) AS peak_memory
FROM system.queries
WHERE issue_time > now() - INTERVAL '5 minutes'
  AND success = true
```

Đếm query đang chạy:

```sql
SELECT count(*) AS running_queries
FROM system.queries
WHERE running = true
```

### Bước 6 — Thử timeout phía client

Đặt timeout 10 giây cho client test. Dùng query có time range đủ lớn để vượt deadline trong môi trường test. Sau khi client báo timeout, kiểm tra system.queries hoặc server metrics để xác định query đã kết thúc, bị cancel hay còn running.

Không giả định client timeout đồng nghĩa server đã dừng xử lý.

### Bước 7 — Phân tích kết quả

- Nếu queue tăng trước execute duration: xem concurrency admission.
- Nếu execute duration tăng: xem query plan, data scan và compute.
- Nếu client timeout nhưng server query vẫn chạy: xem cancellation semantics, transport và deadline.
- Nếu server query kết thúc nhưng client timeout: xem response serialization, proxy hoặc network.

### Bước 8 — Ghi lại SLO và cấu hình

Lưu baseline, threshold, timeout, concurrency limit, version, query fingerprint và kết quả benchmark. Lặp lại sau mỗi lần nâng cấp server hoặc thay đổi workload lớn.

## 15. Những lỗi vận hành thường gặp

| Triệu chứng | Hiểu nhầm phổ biến | Cách xử lý |
|---|---|---|
| Client timeout | Nghĩ server chắc chắn đã hủy query | Kiểm tra query log/system.queries và cancellation behavior |
| p95 HTTP cao | Cho rằng query engine luôn chậm | So sánh HTTP latency với execute duration |
| Active count cao | Cho rằng luôn có quá tải | Kiểm tra queue, throughput, latency và CPU |
| Queue tăng | Chỉ tăng concurrency | Xem permit duration, execute duration và memory trước |
| InfluxDB 2.x Flux query chậm | Dùng SHOW QUERIES hoặc KILL QUERY | Dùng QC metrics, Flux profiler và client deadline |
| InfluxDB 3 query timeout | Dùng query-timeout của v1 | Dùng client/service deadline và concurrency control đúng phiên bản |
| Object store request timeout | Nhầm là toàn bộ query timeout | Phân biệt backend I/O timeout và client query deadline |
| Query log không còn query cũ | Nghĩ system.queries là lịch sử vĩnh viễn | Export metrics/logs ra hệ thống lưu trữ riêng |
| Query count tăng | Không phân biệt query mới và query retry | Đối chiếu request rate, query ID và client retry |
| p99 tăng nhưng average ổn định | Chỉ nhìn average | Theo dõi histogram p95/p99 |

## 16. Checklist production

- [ ] Đã xác định chính xác InfluxDB 1.x, 2.x hay 3.x.
- [ ] Đã phân biệt server query time với client request latency.
- [ ] Có histogram p50/p95/p99 cho workload query quan trọng.
- [ ] Có query request rate và success/error rate.
- [ ] Có active query count và queued query count.
- [ ] Đã phân biệt compile, queue, execute và end-to-end duration khi nguồn hỗ trợ.
- [ ] InfluxDB 1.x có SHOW QUERIES và runbook KILL QUERY.
- [ ] InfluxDB 1.x đã xem xét max-concurrent-queries, query-timeout và log-queries-after.
- [ ] InfluxDB 2.x scrape /metrics và QC metrics.
- [ ] InfluxDB 2.x dùng Flux profiler cho query đại diện.
- [ ] InfluxDB 3 dùng system.queries và query telemetry khi edition hỗ trợ.
- [ ] Đã kiểm tra max-concurrent-queries và hành vi queue theo version.
- [ ] Đã đặt client/SDK timeout theo loại workload.
- [ ] Đã phân biệt object-store timeout, proxy timeout và query deadline.
- [ ] Không retry vô hạn khi timeout hoặc overload.
- [ ] Alert dựa trên SLO và baseline, không dùng threshold tùy ý.
- [ ] Có runbook cho latency tăng, queue tăng và timeout.
- [ ] Query text được bảo vệ, không xuất literal nhạy cảm vào label metrics.
- [ ] Đã kiểm tra query log retention và nơi lưu lịch sử dài hạn.
- [ ] Đã benchmark sau khi đổi concurrency, timeout hoặc DataFusion threads.

## 17. Phạm vi phiên bản và lưu ý tương thích

| Phiên bản | Công cụ/đặc điểm cần nhớ |
|---|---|
| InfluxDB 1.x OSS | SHOW QUERIES, KILL QUERY; coordinator query-timeout, max-concurrent-queries và log-queries-after |
| InfluxDB 1.x Enterprise | SHOW/KILL QUERY theo node; cấu hình query management ở cluster/data node |
| InfluxDB 2.x OSS | /metrics có QC active/queueing/executing metrics và duration histograms; Flux profiler |
| InfluxDB 2.10+ | Query request metrics bao gồm legacy /query endpoint; kiểm tra labels của đúng release |
| InfluxDB 3 Core | system.queries, --max-concurrent-queries, client/Flight deadlines |
| InfluxDB 3 Enterprise | system.queries, query telemetry và runtime query concurrency API |
| InfluxDB 3.12+ | max-concurrent-queries có default hữu hạn; query vượt giới hạn chờ slot thay vì chạy ngay |

Các phiên bản InfluxDB 3 có thể đổi tên option, cấu trúc system table, metrics và hành vi query log. Từ 3.11, một số cấu hình được đổi tên; tên cũ có thể còn là alias deprecated. Trước khi thay đổi production, kiểm tra config options và release notes của đúng bản đang chạy.

## 18. Kết luận

Đo độ trễ truy vấn và số query đang chạy cần kết hợp số liệu client với số liệu nội bộ của InfluxDB. InfluxDB 1.x cung cấp SHOW QUERIES, KILL QUERY và coordinator timeout. InfluxDB 2.x cung cấp query-controller metrics qua /metrics và Flux profiler. InfluxDB 3 cung cấp system.queries, query telemetry và concurrency control theo edition/version.

Timeout cũng cần phân lớp. Query-timeout của InfluxDB 1.x là server-side execution limit; timeout của SDK/HTTP/Flight là deadline phía client; object-store request timeout chỉ áp dụng cho request backend. Với InfluxDB 3.12+, concurrency limit hữu hạn và queue giúp kiểm soát số query được thực thi đồng thời, nhưng không thay thế deadline của ứng dụng. Khi điều tra, hãy tách planning, queue wait, execution và response time để tìm đúng nguyên nhân trước khi tăng tài nguyên hoặc thay timeout.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 1 OSS — InfluxQL query management, SHOW QUERIES, KILL QUERY và coordinator settings: https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/
2. InfluxDB 1 OSS — Configuration options, max-concurrent-queries, query-timeout và log-queries-after: https://docs.influxdata.com/influxdb/v1/administration/config/
3. InfluxDB 2 OSS — Internal metrics, QC active/queueing/executing và duration histograms: https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/
4. InfluxDB 2 OSS — Metrics API, GET /metrics: https://docs.influxdata.com/influxdb/v2/api/metrics/
5. InfluxDB 2 OSS — Optimize Flux queries and Flux profiler: https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/
6. InfluxDB 3 Core — Query system data and recently executed queries: https://docs.influxdata.com/influxdb3/core/admin/query-system-data/
7. InfluxDB 3 Enterprise — Query system data and query telemetry: https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/
8. InfluxDB 3 Core — Configuration options and max-concurrent-queries: https://docs.influxdata.com/influxdb3/core/reference/config-options/
9. InfluxDB 3 Enterprise — Query concurrency limit API: https://docs.influxdata.com/influxdb3/enterprise/api/server-information/
10. InfluxDB 3 Enterprise — Performance tuning and monitoring principles: https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/
11. InfluxDB 3 Cloud Dedicated — Query timeout best practices: https://docs.influxdata.com/influxdb3/cloud-dedicated/query-data/troubleshoot-and-optimize/query-timeout-best-practices/
12. InfluxDB 3 Enterprise — Python client timeout option: https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/python/
13. InfluxDB 3 Enterprise — Release notes, query concurrency behavior in 3.12+: https://docs.influxdata.com/influxdb3/enterprise/release-notes/
