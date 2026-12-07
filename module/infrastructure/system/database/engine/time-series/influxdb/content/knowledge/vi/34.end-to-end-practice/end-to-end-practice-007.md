# Đo tải, tìm điểm nghẽn và so sánh trước, sau tối ưu

## Mục tiêu và phạm vi

Tối ưu InfluxDB phải bắt đầu từ một câu hỏi có thể đo được: ở cùng một workload, hệ thống phục vụ được bao nhiêu write và query, độ trễ ở mức nào, tài nguyên nào đang bão hòa và thay đổi cấu hình có cải thiện kết quả hay không?

Bài thực hành sử dụng InfluxDB 3 Enterprise làm đích triển khai. Ta dựng workload đại diện cho hệ thống cảm biến, đo baseline, đọc chỉ số server và object storage, tìm bottleneck, thay đổi từng yếu tố, chạy lại đúng workload và so sánh kết quả.

Nội dung gồm thiết kế workload tái lập; đo write throughput, query latency, error rate và tài nguyên; tách tải ghi, tải truy vấn và tải hỗn hợp; đọc system tables và query telemetry; nhận diện CPU, memory, disk/object storage, WAL, compaction, cache và query bottleneck; tuning theo storage engine; so sánh trước/sau và xác định tiêu chí rollback.

Mục tiêu không phải đạt một con số benchmark cao nhất trong một lần chạy. Mục tiêu là biết hệ thống đáp ứng workload thực tế đến đâu, hiểu giới hạn hiện tại và chứng minh một thay đổi có tác dụng bằng số liệu có thể lặp lại.

## 1. Nguyên tắc của một phép đo có giá trị

### 1.1. Đo cùng điều kiện

Một phép so sánh chỉ có ý nghĩa khi các điều kiện trước và sau gần như giống nhau:

- Cùng phiên bản InfluxDB, edition và storage engine.
- Cùng số node, CPU, RAM, disk, network và license.
- Cùng object store, region, bucket/container và đường mạng.
- Cùng database, retention, schema, tag cardinality và lượng dữ liệu.
- Cùng workload ghi, batch size, số writer và concurrency.
- Cùng bộ query, tham số, time range, response format và concurrency.
- Cùng trạng thái cache: so warm-cache với warm-cache, cold-cache với cold-cache.
- Cùng thời lượng warm-up, steady-state và thời điểm thu thập số liệu.

Nếu thay đổi đồng thời schema, batch size, cache và số node, bạn không thể biết yếu tố nào tạo ra kết quả. Hãy thay một biến chính trong mỗi thí nghiệm.

### 1.2. Tách throughput và latency

Throughput cho biết hệ thống xử lý được bao nhiêu công việc trong một đơn vị thời gian. Latency cho biết một request phải chờ bao lâu. Hai chỉ số này không thay thế cho nhau.

Tăng batch size có thể tăng points/second nhưng làm request latency cao hơn. Một hệ thống có throughput tốt nhưng p99 latency quá lớn vẫn có thể làm dashboard hoặc ứng dụng tương tác bị chậm.

### 1.3. Đo cả kết quả và tài nguyên

Chỉ đo points/second không cho biết hệ thống còn bao nhiêu headroom. Mỗi lần chạy phải ghi đồng thời:

- Kết quả: write throughput, query latency, query throughput, errors, timeouts.
- CPU: mức dùng toàn máy, theo core và theo thread.
- Memory: RSS/heap, query execution memory, cache, swapping và OOM.
- Storage/network: disk latency, IOPS, IO wait, object-store latency, request throttling và network throughput.
- Storage engine: WAL backlog, snapshots, Gen0 files, compaction lag và cache hit/miss khi các chỉ số đó áp dụng.

### 1.4. Không trộn benchmark với kiểm tra độ bền

Trong InfluxDB 3, tùy chọn write có thể thay đổi thời điểm server xác nhận request so với lúc WAL persistence hoàn tất. Ví dụ, no_sync=true hoặc Telegraf sync=false có thể giảm write latency nhưng làm giảm bảo đảm durability tại thời điểm acknowledgement.

Nếu workload production yêu cầu xác nhận sau khi WAL persistence hoàn tất, benchmark phải giữ chế độ đồng bộ tương ứng. Nếu muốn đo riêng giới hạn ingest không chờ persistence, chạy thành một profile khác và ghi rõ điều kiện đó. Không so sánh một baseline đồng bộ với một kết quả sau tối ưu dùng no_sync=true rồi kết luận cấu hình mới nhanh hơn trong cùng hợp đồng durability.

## 2. Xác định phiên bản và storage engine trước khi đo

### 2.1. Phân biệt hai storage engine

InfluxDB 3 Enterprise có hai nhánh cần phân biệt khi đọc tài liệu tuning:

| Trạng thái cluster | Engine | Cách hiểu |
|---|---|---|
| Cluster mới từ 3.11 trở lên | Upgraded storage engine | Mặc định cho cluster mới; dữ liệu đi qua WAL, snapshot và Gen0 trước khi compaction |
| Cluster bắt đầu từ 3.10 trở xuống, chưa chạy storage engine upgrade | Parquet engine | Vẫn dùng cách flush/persist và compaction theo kiến trúc Parquet cũ |
| Cluster cũ đã upgrade | Upgraded storage engine | Đọc tài liệu cấu hình upgraded engine; kiểm tra trạng thái chuyển đổi nếu còn dữ liệu hybrid |

Không suy ra engine chỉ từ số phiên bản binary. Cluster cũ có thể nâng binary lên release mới nhưng vẫn giữ Parquet engine nếu chưa thực hiện storage engine upgrade.

### 2.2. Ghi manifest môi trường

Trước baseline, lưu lại một manifest gồm:

| Nhóm | Thông tin cần ghi |
|---|---|
| Software | InfluxDB version/build, edition, Telegraf version, SDK/client version |
| Engine | Parquet hoặc upgraded; trạng thái hybrid query nếu đang upgrade |
| Cluster | Số ingest/query/compact nodes, node modes, licensed cores |
| Compute | CPU model/core, RAM, container limits, CPU/memory requests |
| Storage | Object-store provider, region, bucket/container, storage class, request limits |
| Network | Vị trí load generator, latency tới server và object store |
| Data | Database, tables, retention, row count, tag/field schema, time span |
| Workload | Batch size, writer concurrency, write rate, query mix, query concurrency |
| Durability | no_sync, WAL flush settings và acknowledgement semantics |
| Cache | File cache size/recency, LVC/DVC/file indexes nếu dùng |

Giữ manifest cùng báo cáo benchmark. Nếu thay đổi một thông số môi trường giữa hai lần chạy, ghi rõ và coi đó là một biến trong thí nghiệm.

### 2.3. Lưu ý về thread defaults từ 3.11+

Trên upgraded storage engine, IO runtime và DataFusion runtime mặc định mỗi loại dùng số core được license cho phép. Số thread đặt cao hơn licensed core count bị giới hạn và server ghi cảnh báo khi startup.

Các ví dụ phân bổ num-io-threads và num-datafusion-threads theo tỷ lệ ingest/query trong tài liệu Parquet engine không được áp dụng máy móc sang upgraded engine. Nếu cluster 3.11+ đã mang theo các giá trị thread cũ từ cấu hình Parquet, chúng có thể vô tình giới hạn throughput. Xác nhận effective configuration trước khi tuning.

## 3. Chọn chỉ số và công thức

### 3.1. Write throughput

Đo số points được server chấp nhận trong khoảng thời gian đo:

```text
write throughput = accepted points / elapsed seconds
```

Đơn vị thường dùng là points/second. Khi so sánh, ghi thêm bytes/second vì hai batch có cùng số points nhưng payload size khác nhau có thể tạo tải rất khác.

Không tính các request lỗi là points đã ghi. Với partial write, cần đếm số dòng thực sự được chấp nhận hoặc dùng batch hợp lệ hoàn toàn cho benchmark throughput cơ bản.

### 3.2. Request latency

Đo thời gian từ khi load generator bắt đầu gửi request đến khi nhận được acknowledgement:

- p50: một nửa request nhanh hơn hoặc bằng giá trị này.
- p95: 95% request hoàn tất không chậm hơn giá trị này.
- p99: 99% request hoàn tất không chậm hơn giá trị này.
- max: request chậm nhất trong cửa sổ đo.

Luôn ghi p95/p99 bên cạnh average. Average có thể che giấu một nhóm request bị chậm mạnh do object storage, compaction, queue hoặc GC.

### 3.3. Query latency và query throughput

Với mỗi query template, đo p50/p95/p99, số query hoàn tất mỗi giây, số rows trả về, bytes trả về và error/timeout rate. Phân nhóm theo query type thay vì trộn tất cả query vào một con số:

- Last-value/single-series lookup.
- Time-range scan có tag predicate chọn lọc.
- Aggregation theo time window.
- Group-by nhiều tag.
- Query lịch sử rộng.
- Query dashboard đồng thời với write traffic.

Hai query có thời gian chạy khác nhau không thể so sánh nếu time range, số rows, số cột hoặc output format khác nhau.

### 3.4. Error rate

```text
error rate (%) = failed requests / total requests * 100
```

Ghi riêng HTTP 4xx do request/schema/authentication; HTTP 429 do resource exhaustion hoặc concurrency limit; HTTP 5xx và 503; client timeout, connection reset và retry exhaustion; partial write hoặc rejected lines.

Một cấu hình tăng throughput nhưng tăng lỗi hoặc mất dữ liệu không phải là cải thiện hợp lệ.

### 3.5. Mức cải thiện trước và sau

```text
throughput improvement (%) =
  (after - before) / before * 100

latency change (%) =
  (after - before) / before * 100
```

Với throughput, số dương là tốt hơn. Với latency, số âm thể hiện latency giảm. Ví dụ throughput tăng từ 40.000 lên 50.000 points/s là tăng 25%; p95 query giảm từ 400 ms xuống 300 ms là latency giảm 25%.

Không dùng một chỉ số tổng hợp duy nhất để che mất trade-off. Báo cáo cần cho thấy throughput, p95/p99, error rate và tài nguyên cùng lúc.

## 4. Thiết kế workload đại diện

### 4.1. Dữ liệu phải giống ứng dụng thật

Một workload cảm biến tham khảo có table sensor_readings:

| Loại cột | Tên | Ví dụ |
|---|---|---|
| Tag | site | plant-a |
| Tag | device_id | device-0042 |
| Tag | sensor_type | temperature |
| Field | temperature_c | 26.4 |
| Field | humidity_pct | 61.2 |
| Field | rpm | 1200i |
| Timestamp | time | Unix nanoseconds |

Schema này cho phép thử lookup theo device, filter theo site, tổng hợp theo khoảng thời gian và truy vấn hỗn hợp.

Đừng dùng một tag set duy nhất cho toàn bộ benchmark nếu production có hàng nghìn thiết bị. Ngược lại, đừng tạo tag value ngẫu nhiên không giới hạn nếu production thực tế chỉ có vài trăm giá trị. Cardinality, số tag columns, field types và tỷ lệ null phải phản ánh workload cần đo.

### 4.2. Query templates

**Lookup gần nhất của một thiết bị**

```sql
SELECT time, temperature_c
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
ORDER BY time DESC
LIMIT 1;
```

**Đọc một time range có filter chọn lọc**

```sql
SELECT time, temperature_c, humidity_pct
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 1000;
```

**Tổng hợp dữ liệu theo site**

```sql
SELECT
    site,
    AVG(temperature_c) AS avg_temperature,
    MAX(temperature_c) AS max_temperature,
    COUNT(*) AS samples
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY site;
```

**Quét lịch sử rộng**

```sql
SELECT
    sensor_type,
    MIN(temperature_c) AS min_temperature,
    MAX(temperature_c) AS max_temperature,
    AVG(temperature_c) AS avg_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '30 days'
GROUP BY sensor_type;
```

Giữ nguyên các query này giữa baseline và after. Nếu cần thử query tối ưu hơn, tạo một experiment riêng, ví dụ bổ sung tag predicate, giảm projection columns hoặc dùng cache phù hợp.

### 4.3. Tỷ lệ workload hỗn hợp

Một profile hỗn hợp mẫu:

| Thành phần | Tỷ trọng request mẫu |
|---|---:|
| Write batches | 60% |
| Single-device lookups | 20% |
| Time-range reads | 10% |
| Aggregations | 8% |
| Historical scans | 2% |

Đây chỉ là tỷ lệ minh họa. Hãy lấy tỷ lệ thật từ ứng dụng, gateway logs hoặc load capture nếu có. Một dashboard chủ yếu đọc dữ liệu sẽ cần profile khác với hệ thống IoT chỉ ghi liên tục.

### 4.4. Các mức tải

Thiết kế ít nhất năm profile:

| Profile | Mục đích | Ví dụ |
|---|---|---|
| Smoke | Kiểm tra đường ghi/query và dữ liệu | 1 writer, ít query |
| Ramp | Tìm điểm bắt đầu bão hòa | Tăng concurrency theo từng bậc |
| Steady state | Đo hiệu năng ổn định | Giữ tải mục tiêu 15–30 phút |
| Burst | Kiểm tra khả năng chịu đỉnh | Tăng gấp đôi write rate trong thời gian ngắn |
| Soak | Phát hiện backlog tích lũy | Giữ tải production-like trong 1–4 giờ |

Các thời lượng trên là ví dụ cho môi trường thử nghiệm. Chọn thời gian đủ để WAL, snapshot và compaction thể hiện hành vi ổn định; một phép đo 30 giây có thể chỉ phản ánh buffer ban đầu.

## 5. Thu thập tải thực tế bằng Telegraf

Telegraf giúp tạo và gửi workload metrics thực tế. InfluxDB 3 Enterprise hỗ trợ output plugin influxdb_v3 từ Telegraf 1.38 trở lên; plugin này ghi qua native HTTP endpoint /api/v3/write_lp.

Ví dụ cấu hình thu thập CPU, memory, disk, disk I/O và network:

```toml
[agent]
  interval = "10s"
  round_interval = true
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  flush_interval = "5s"
  flush_jitter = "1s"

[[inputs.cpu]]
  percpu = true
  totalcpu = true
  collect_cpu_time = false
  report_active = true

[[inputs.mem]]

[[inputs.disk]]
  ignore_fs = ["tmpfs", "devtmpfs", "overlay"]

[[inputs.diskio]]

[[inputs.net]]

[[outputs.influxdb_v3]]
  urls = ["http://influxdb3.example.internal:8181"]
  token = "TOKEN_FROM_SECRET_STORE"
  database = "benchmark_observability"
  sync = true
```

Đặt token trong secret store hoặc environment theo cơ chế triển khai; không commit token vào file cấu hình. sync=true giữ acknowledgement sau khi WAL persistence hoàn tất. Nếu thử sync=false, ghi thành một profile riêng vì độ trễ và durability contract đã thay đổi.

Để thu thập Prometheus metrics bằng Telegraf:

```toml
[[inputs.prometheus]]
  urls = ["http://service-under-test:9100/metrics"]
  metric_version = 1
```

Với InfluxDB 3 Enterprise, dùng metric_version = 1 cho Prometheus input để mỗi metric name thành table riêng. Metric version 2 có thể đưa nhiều metric names thành fields trong một table rộng và thưa, làm thay đổi workload lưu trữ và query.

Telegraf dùng input plugins để thu thập metrics và output plugin để gửi đến InfluxDB. Nếu dùng Telegraf cũ hơn 1.38 hoặc cấu hình v1/v2 có sẵn, có thể dùng output influxdb_v2 hoặc influxdb qua compatibility API; ghi rõ endpoint được dùng trong manifest benchmark.

## 6. Tạo workload ghi có thể tái lập

### 6.1. Quy tắc của load generator

Một load generator đơn giản cần:

- Sinh dữ liệu có schema và tag cardinality ổn định.
- Tạo timestamp tường minh và duy nhất cho mỗi point.
- Chia batch theo kích thước cố định.
- Điều khiển số writer đồng thời.
- Ghi nhận latency từng request và status code.
- Tính points/s từ số points thành công, không phải số points đã định gửi.
- Dừng hoặc đánh dấu batch lỗi; không âm thầm bỏ qua response.

Đặt load generator trên máy riêng hoặc ít nhất theo dõi CPU của nó. Nếu máy phát tải bão hòa trước InfluxDB, kết quả không phản ánh giới hạn database.

### 6.2. Ví dụ Python gửi batch qua native v3 API

Ví dụ sau tạo 200 batches, mỗi batch 1.000 points, dùng 8 writers đồng thời. Các giá trị là tham số thử nghiệm; thay bằng profile production-like trước khi dùng để kết luận.

```python
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

BASE_URL = "http://localhost:8181"
TOKEN = "DATABASE_TOKEN"
DATABASE = "benchmark"
BATCHES = 200
BATCH_SIZE = 1000
CONCURRENCY = 8

BASE_NS = time.time_ns() - BATCHES * BATCH_SIZE * 1_000_000
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "text/plain",
}

def send_batch(batch_id):
    first = batch_id * BATCH_SIZE
    lines = []

    for offset in range(BATCH_SIZE):
        seq = first + offset
        device = seq % 1000
        timestamp = BASE_NS + seq * 1_000_000
        temperature = 20.0 + (seq % 100) / 10
        rpm = 1000 + (seq % 500)
        lines.append(
            "sensor_readings,"
            f"site=plant-a,device_id=device-{device:04d},"
            "sensor_type=temperature "
            f"temperature_c={temperature:.1f},rpm={rpm}i "
            f"{timestamp}"
        )

    payload = "\n".join(lines) + "\n"
    started = time.perf_counter()
    response = requests.post(
        f"{BASE_URL}/api/v3/write_lp",
        params={"db": DATABASE, "precision": "nanosecond"},
        headers=HEADERS,
        data=payload.encode("utf-8"),
        timeout=30,
    )
    elapsed = time.perf_counter() - started
    return {
        "batch_id": batch_id,
        "points": BATCH_SIZE,
        "elapsed": elapsed,
        "status": response.status_code,
        "body": response.text,
    }

started = time.perf_counter()
results = []
with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
    futures = [
        pool.submit(send_batch, batch_id)
        for batch_id in range(BATCHES)
    ]
    for future in as_completed(futures):
        results.append(future.result())

total_elapsed = time.perf_counter() - started
successful = [r for r in results if r["status"] == 204]
failed = [r for r in results if r["status"] != 204]
accepted_points = sum(r["points"] for r in successful)
throughput = accepted_points / total_elapsed
latencies = sorted(r["elapsed"] for r in successful)

def percentile(values, fraction):
    if not values:
        return None
    index = int((len(values) - 1) * fraction)
    return values[index]

print("accepted_points:", accepted_points)
print("failed_batches:", len(failed))
print("elapsed_seconds:", round(total_elapsed, 3))
print("points_per_second:", round(throughput, 1))
print("request_p50_ms:", round(percentile(latencies, 0.50) * 1000, 2))
print("request_p95_ms:", round(percentile(latencies, 0.95) * 1000, 2))
print("request_p99_ms:", round(percentile(latencies, 0.99) * 1000, 2))

for result in failed[:10]:
    print("failed_batch:", result["batch_id"],
          result["status"], result["body"][:500])
```

Đây là harness minh họa cho batch hợp lệ, không phải benchmark suite đầy đủ. Với workload thật, bổ sung warm-up, nhiều lần chạy, query mix, error classification, payload bytes, retry policy và lưu kết quả vào report. Không tự động retry lỗi 400/401/403/413/422.

### 6.3. Không để dữ liệu benchmark tự xung đột

Mỗi run nên có tag run_id hoặc benchmark_id riêng nếu schema cho phép, hoặc dùng database riêng. Nếu dùng timestamp cố định, bảo đảm mỗi batch có dải timestamp riêng. Điều này giúp tránh ghi lặp giữa các lần chạy, query riêng dữ liệu một run, so sánh row counts/time ranges và dọn dữ liệu thử nghiệm sau khi hoàn tất.

## 7. Quy trình chạy baseline

### 7.1. Kiểm tra hệ thống trước khi chạy

1. Xác nhận mọi node ở trạng thái healthy và ready.
2. Xác nhận object storage không có lỗi/throttling bất thường.
3. Kiểm tra database/table đã tạo và token có đúng quyền.
4. Kiểm tra thời gian hệ thống đồng bộ giữa load generator, InfluxDB và monitoring.
5. Kiểm tra không có backup, import lớn, compaction thủ công hoặc workload nền không thuộc benchmark đang chạy.
6. Ghi manifest, cấu hình server và cấu hình Telegraf.
7. Chạy smoke test write/query nhỏ để xác nhận đường đi.

### 7.2. Warm-up và steady state

Warm-up cho phép kết nối, cache, WAL và query path vào trạng thái có thể quan sát. Không tính warm-up vào kết quả steady-state.

Một lịch chạy mẫu:

| Giai đoạn | Thời lượng mẫu | Hành động |
|---|---:|---|
| Smoke | 1–2 phút | Gửi tải nhỏ, kiểm tra dữ liệu |
| Warm-up | 5 phút | Tăng tải từ từ, không lấy số liệu |
| Ramp | 10 phút | Tăng concurrency từng bậc |
| Steady state | 20 phút | Giữ mức tải mục tiêu |
| Burst | 2 phút | Tăng tải đỉnh đã định |
| Cool-down | 5 phút | Giảm tải, theo dõi backlog |

Với soak test, kéo dài steady state đủ lâu để thấy WAL/compaction backlog và memory growth. Ghi lại thời điểm bắt đầu/kết thúc từng giai đoạn.

### 7.3. Tách warm-cache và cold-cache

Query lần đầu có thể phải đọc dữ liệu từ object storage; query lặp lại có thể hưởng lợi từ file cache hoặc cache chuyên dụng. Không trộn các lần query đầu tiên và các lần query warm-cache vào cùng một percentile.

Chạy hai profile riêng:

- Cold/first-touch: query trên time range chưa được cache hoặc sau quy trình chuẩn hóa trạng thái cache.
- Warm/repeated: lặp lại cùng query và dataset sau khi cache đã được nạp.

Không xóa cache hoặc restart server giữa baseline và after chỉ để làm kết quả đẹp hơn. Nếu phải làm lạnh cache, áp dụng cùng quy trình cho cả hai bên.

## 8. Thu thập chỉ số từ máy chủ và InfluxDB

### 8.1. Chỉ số hệ điều hành

Trên Linux, dùng các công cụ phù hợp:

```bash
# CPU theo thread
top -H -p $(pgrep influxdb3)

# CPU/memory tổng thể
htop
free -h

# Disk latency, utilization và IO wait
iostat -x 1

# Network interface counters
ip -s link
```

Trên container/Kubernetes, thu thập thêm CPU throttling, memory working set, OOM kills, pod restarts, network drops và storage volume latency. CPU limit quá thấp có thể tạo throttling dù node vật lý còn CPU trống.

### 8.2. Query telemetry

InfluxDB 3 Enterprise cung cấp endpoint query telemetry:

```bash
curl --request GET "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

Response có các thông tin như query_id, execution_time_us, chunks, cache_stats và file_stats. Dùng telemetry để biết query tốn thời gian ở khâu nào và có đọc nhiều file/dữ liệu hơn cần thiết không. Ghép query_id với log ứng dụng và thời điểm chạy benchmark để đối chiếu.

### 8.3. Truy vấn các query gần đây

Enterprise lưu thông tin query trong system.queries. Có thể truy vấn qua SQL API hoặc CLI:

```sql
SELECT
    id,
    issue_time,
    query_type,
    plan_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success,
    cancelled
FROM system.queries
ORDER BY issue_time DESC
LIMIT 20;
```

Các trường thời gian giúp phân biệt query mất thời gian ở khâu planning, permit/wait hay execution. Đây là dữ liệu vận hành hữu ích nhưng có thể là trạng thái gần đây/ephemeral; lưu report benchmark ra ngoài nếu cần lịch sử lâu dài.

### 8.4. Theo dõi thread utilization

Enterprise có system table system.threads. Ví dụ tìm thread có CPU usage cao:

```sql
SELECT *
FROM system.threads
WHERE cpu_usage > 90
ORDER BY cpu_usage DESC;
```

Nếu một số thread bão hòa trong khi nhiều core nhàn rỗi, kiểm tra thread pool và node role. Đừng tăng số thread theo cảm tính; trước tiên xác nhận engine, licensed cores và effective config.

### 8.5. WAL và Gen0 trên upgraded storage engine

Cluster dùng upgraded storage engine từ 3.11+ cung cấp các system tables:

```sql
SELECT
    node_id,
    COUNT(*) AS wal_files,
    SUM(size_bytes) AS wal_bytes,
    SUM(row_count) AS wal_rows
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id;
```

Để xem Gen0 files:

```sql
SELECT
    node_id,
    generation,
    COUNT(*) AS file_count,
    SUM(size_bytes) AS total_bytes,
    SUM(row_count) AS total_rows
FROM system.pt_ingest_files
GROUP BY node_id, generation
ORDER BY node_id, generation;
```

Các bảng này chỉ áp dụng cho upgraded storage engine. system.pt_ingest_files từ 3.12.1 sau restart liệt kê file từ snapshot manifest mới nhất của node cộng các snapshot tạo từ khi node khởi động; nó không liệt kê mọi file của manifest cũ hơn. Khi so sánh sau restart, phải tính đến thay đổi phạm vi hiển thị này.

### 8.6. Theo dõi compaction

Các bảng system của upgraded storage engine giúp nhận diện compaction lag và job đang chờ:

```sql
SELECT *
FROM system.pt_compaction_ingest_nodes;

SELECT *
FROM system.pt_compaction_active_jobs;

SELECT *
FROM system.pt_compaction_deferred_snapshots;
```

deferred_snapshot_count khác 0 cho biết snapshot chưa được compact và đang tích lũy. Danh sách deferred snapshots tăng liên tục là dấu hiệu cần điều tra lỗi compaction hoặc thiếu capacity, không chỉ là một con số backlog bình thường.

### 8.7. Đọc Prometheus metrics

Trong deployment Enterprise, endpoint /metrics cung cấp metrics để scrape bằng Prometheus-compatible collector. Thu thập từng node riêng để không che mất một ingest/query/compact node đang bão hòa.

Nhóm metric cần theo dõi tùy engine và release:

- CPU, memory, HTTP requests và request duration.
- WAL flush/snapshot và file cache.
- Compaction progress, Gen0 backlog và worker state.
- Replication lag của query nodes.
- Object-store request/error/latency nếu provider hoặc exporter cung cấp.

Tên metrics có thể thay đổi theo release; pin dashboard và alert rules theo version đang triển khai.

## 9. Ngưỡng quan sát cho upgraded storage engine

Tài liệu Performance tuning của InfluxDB 3 Enterprise nêu các ngưỡng định hướng sau cho upgraded storage engine:

| Metric | Vùng tốt tham khảo | Cảnh báo tham khảo | Hướng điều tra |
|---|---:|---:|---|
| File cache hit rate | Trên 80% | Dưới 60% | Working set, cache size, recency |
| Rows read / rows returned | Dưới 100:1 | Trên 1000:1 | Predicate, time range, projection |
| WAL file count | Dưới 50 | Trên 100 | WAL flush concurrency, object storage |
| Gen0 file count | Dưới 100 | Trên 200 | Compaction budget, write rate, snapshot size |

Đây là ngưỡng tham khảo của tài liệu, không phải SLO hoặc giới hạn cứng. Đánh giá xu hướng và thời gian tồn tại của trạng thái cảnh báo, không phản ứng với một mẫu tức thời.

Ví dụ, WAL count tăng trong một burst ngắn nhưng giảm sau cool-down có thể chấp nhận được. WAL count tiếp tục tăng trong steady state và không giảm khi hạ tải cho thấy flush/merge không theo kịp tốc độ ingest hoặc object storage đang chậm.

Không áp dụng các ngưỡng WAL/Gen0 này cho Parquet engine. Với Parquet engine, theo dõi các chỉ số Parquet files, compaction, cache và system metrics phù hợp với engine đó.

## 10. Chẩn đoán bottleneck theo dấu hiệu

| Dấu hiệu đo được | Bottleneck có thể | Cách xác minh |
|---|---|---|
| CPU toàn node cao, throughput chững | CPU compute/parse bão hòa | CPU theo core/thread, query execution, line protocol parsing |
| Một vài core 100%, core khác nhàn | Thread pool hoặc cấu hình node lệch | system.threads, effective thread settings, storage engine |
| Write latency tăng, WAL files tích lũy | WAL flush hoặc object storage | system.pt_ingest_wal, flush concurrency, object-store latency |
| Gen0 files tăng liên tục | Compaction không theo kịp ingest | system.pt_ingest_files, compaction tables, input budget |
| Query p95 cao, cache hit thấp | Cache working set không phù hợp | cache_stats, file stats, query time ranges |
| Rows read/returned rất cao | Query đọc quá nhiều dữ liệu | Tag/time predicates, selected columns, query template |
| Query OOM hoặc swapping | Query memory pool/cache tranh RAM | max_memory, RSS, execution pool, cache budgets |
| Disk IO wait cao | Local disk hoặc volume bị giới hạn | iostat, storage latency, volume throughput |
| Object-store latency cao | Mạng, provider throttling hoặc connection pool | Request latency/error, network path, provider metrics |
| Query nodes trả dữ liệu cũ | WAL replication lag | Replication settings, replica queue, object-store access |
| Load generator CPU cao | Máy phát tải là bottleneck | CPU/network trên load generator, tăng máy phát tải |
| Throughput thấp nhưng CPU thấp | Client, network, batch quá nhỏ hoặc concurrency thấp | Batch size, connection reuse, RTT, writer count |

Một bottleneck có thể là hệ quả của bottleneck khác. Ví dụ compaction chậm làm Gen0 tăng, làm query phải đọc nhiều file hơn, từ đó query latency tăng. Hãy xác định chuỗi nguyên nhân thay vì chỉ tăng query memory để che dấu compaction backlog.

## 11. Chẩn đoán write bottleneck

### 11.1. Batch size và số writer

Batch quá nhỏ làm tăng HTTP overhead, request parsing và round trips. Batch quá lớn làm tăng memory per request, latency và rủi ro retry tốn kém.

Chạy ma trận batch size, ví dụ 100, 500, 1.000, 5.000 points/request, trong khi giữ nguyên payload shape và concurrency. Tìm vùng throughput tăng nhưng p95 và error rate vẫn nằm trong SLO.

Thay số writer riêng với batch size. Nếu tăng writer concurrency không tăng throughput mà latency tăng mạnh, server hoặc network có thể đã bão hòa.

### 11.2. Telegraf flush và buffer

Trong Telegraf, metric_batch_size, metric_buffer_limit, flush_interval và flush_jitter ảnh hưởng đến kích thước batch và nhịp gửi. Tăng batch có thể cải thiện throughput, nhưng cần theo dõi memory của agent và thời gian chờ flush.

Không thay đồng thời batch size của Telegraf và WAL flush interval của InfluxDB. Thử từng thay đổi để biết tác động đến request latency, WAL pressure và points/second.

### 11.3. WAL flush và persistence

Trên InfluxDB 3 Enterprise, wal-flush-interval mặc định là 1s. Flush thường xuyên hơn có thể giảm thời gian chờ persistence nhưng tăng I/O overhead. Flush ít thường xuyên hơn có thể tạo file lớn hơn và giảm số lần ghi, nhưng tăng thời gian dữ liệu nằm trong buffer trước khi flush.

Với upgraded storage engine, các option liên quan còn có:

| Option | Vai trò | Giá trị mặc định tham khảo |
|---|---|---|
| wal-flush-interval | Chu kỳ flush WAL | 1s |
| wal-flush-concurrency | Số flush workers song song | max(io_threads - 2, 2) |
| wal-buffer-size | Ngưỡng buffer kích hoạt flush theo dung lượng | 15MB |

Chỉ tăng flush concurrency khi có bằng chứng flush backlog hoặc IO runtime còn capacity. Nếu object store đang throttling, tăng concurrency có thể làm tình trạng tệ hơn.

### 11.4. Kiểm tra acknowledgement mode

Telegraf influxdb_v3 output mặc định sync=true. sync=false xác nhận write trước khi WAL persistence hoàn tất, giảm latency nhưng tăng rủi ro mất dữ liệu nếu node gặp sự cố trước khi persistence xong.

Đo hai chế độ thành hai profile khác nhau. Không dùng sync=false để đạt mục tiêu latency nếu yêu cầu ứng dụng là acknowledgement bền vững.

## 12. Chẩn đoán query bottleneck

### 12.1. Thu hẹp time range và projection

Query nên lọc time và tag có chọn lọc, đồng thời chỉ chọn cột cần dùng:

```sql
SELECT time, temperature_c
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'device-0042'
  AND time >= now() - INTERVAL '1 hour';
```

So sánh với query đọc 30 ngày, không filter device và SELECT *. Chênh lệch cho biết chi phí scan rộng và tầm quan trọng của predicates.

### 12.2. Kiểm tra rows read so với rows returned

Nếu query trả 100 rows nhưng engine phải đọc hàng trăm nghìn rows, predicate có thể chưa đủ chọn lọc hoặc query đang scan nhiều file. Dùng query telemetry để kiểm tra file/chunk statistics và rows read.

Trên upgraded storage engine, tỷ lệ rows read/returned trên 1000:1 là tín hiệu cảnh báo trong hướng dẫn tuning. Đây là gợi ý điều tra, không phải bằng chứng duy nhất rằng query sai.

### 12.3. Cache theo kiểu query

Không phải mọi query đều hưởng lợi từ cùng một cache:

- File cache giữ các data files được truy cập thường xuyên.
- Last Value Cache (LVC) phù hợp query giá trị gần nhất của các field/series đã cấu hình.
- Distinct Values Cache (DVC) phù hợp lookup các giá trị distinct của tag/column.
- File indexes có thể cải thiện một số single-series queries.

Trước khi bật cache, xác định query pattern cụ thể và working set. Một cache tăng hit rate nhưng chiếm RAM của query execution có thể làm aggregation lớn chậm hơn.

### 12.4. Query concurrency và memory

Tăng query concurrency có thể tăng số query hoàn tất trong một giây nhưng cũng làm tăng memory pressure và tail latency. Chạy từng mức concurrency và theo dõi query p50/p95/p99, số query queued/running, query memory và OOM, CPU DataFusion, rows read và error/429/timeout rate.

Nếu p95 tăng nhanh khi concurrency vượt một mức, giới hạn concurrency hoặc scale query nodes có thể tốt hơn tăng memory pool vô điều kiện.

## 13. Chẩn đoán compaction và object storage

### 13.1. Nhận diện compaction backlog

Trên upgraded storage engine, theo dõi Gen0 file count, snapshot count, compaction lag và deferred snapshots. Nếu Gen0 tăng đều trong steady state, compactor đang xử lý chậm hơn tốc độ dữ liệu mới được tạo.

Các nguyên nhân thường gặp:

- compactor-input-size-budget thấp so với write volume.
- Snapshot quá lớn tạo Gen0 files lớn.
- Object storage có latency hoặc throttling.
- Compact node thiếu CPU/RAM/network.
- Ingest rate tăng cao hơn công suất compaction bền vững.

Đừng chỉ nhìn một lần đếm file. So sánh slope qua nhiều cửa sổ thời gian và xem backlog có giảm trong cool-down hay không.

### 13.2. Kiểm tra object storage

Trong kiến trúc diskless, object storage là thành phần của đường ghi, query và compaction. Khi latency object store tăng, throughput và query latency có thể xấu đi dù CPU của InfluxDB chưa bão hòa.

Ghi nhận GET/PUT/LIST request latency; error, retry và throttling từ provider; network RTT và throughput; connection pool saturation; region và storage class.

Giữ cùng object store/region trong baseline và after. Không so sánh local file object store với S3 rồi quy toàn bộ khác biệt cho một tham số server.

### 13.3. Khi nào scale compact node

Nếu workload là multi-node Enterprise và compaction backlog là bottleneck bền vững, cân nhắc dedicated compact node hoặc distributed compaction theo khả năng engine/release. Với Parquet engine, quy tắc compactor khác upgraded engine; không bật nhiều compact writers tùy tiện.

Distributed compaction là tính năng beta của upgraded storage engine trong Enterprise 3.12. Trước khi đưa vào benchmark production, kiểm tra đúng release, dispatch target, worker connectivity và failure behavior; không coi đây là lựa chọn mặc định cho mọi cluster.

## 14. Tuning theo storage engine và release

### 14.1. Parquet engine

Cluster còn chạy Parquet engine có thread-pool behavior và tuning guidance riêng. IO threads xử lý HTTP và line protocol; DataFusion threads thực thi query và một số công việc snapshot/compaction.

Tài liệu performance tuning nêu Parquet engine thường có IO thread mặc định thấp; workload nhiều concurrent writers có thể cần đánh giá num-io-threads. Query-heavy workload có thể cần phân bổ nhiều DataFusion threads hơn.

Chỉ thay thread settings sau khi xem CPU per thread và xác nhận node không bị giới hạn bởi license, container CPU limit hoặc object storage.

### 14.2. Upgraded storage engine từ 3.11+

Cluster mới từ 3.11+ mặc định dùng upgraded storage engine. IO và DataFusion runtimes mặc định mỗi loại dùng licensed core count. Không sao chép các ví dụ Parquet engine dùng 2 IO threads/28 DataFusion threads sang engine này.

Theo dõi các option đặc thù:

- WAL: wal-flush-interval, wal-flush-concurrency, wal-buffer-size.
- Snapshot: snapshot-size, snapshot-duration.
- Gen0: giới hạn rows/file và bytes/file.
- File cache: file-cache-size, file-cache-recency.
- Compactor: compactor-input-size-budget, concurrency và dispatch.
- Query replica: replication interval, fetch concurrency, queue và replica buffer.

Tên option cũ có prefix pt- đã bị loại bỏ khỏi upgraded engine hiện hành; cờ pt-* cũ gây startup error. Kiểm tra influxdb3 serve --help-all và storage engine configuration reference của release đang chạy trước khi sửa service unit hoặc Helm values.

### 14.3. File cache trong 3.12.3+

Trên upgraded storage engine, tài liệu cấu hình ghi nhận mặc định file-cache-size từ 3.12.3 là khoảng 30–60% tùy lượng RAM của node; trước đó mặc định là 20%. Vì default thay đổi theo release, không kết luận một cache size cụ thể là mặc định của InfluxDB 3 nếu chưa pin version.

Khi so sánh upgrade version, ghi lại effective cache budget. Nếu baseline và after dùng hai default khác nhau, cần tách ảnh hưởng version khỏi ảnh hưởng tuning.

### 14.4. Memory pool

exec-mem-pool-size điều khiển bộ nhớ dành cho query execution. Tăng pool có thể giúp query lớn nhưng để lại ít RAM hơn cho OS, file cache, replica buffer và các tác vụ nền.

Thay đổi memory pool theo từng bước nhỏ, theo dõi RSS, swapping, OOM, cache hit rate và query max memory. Không dùng phần trăm cao như 90% chỉ vì query benchmark hiện tại chạy nhanh hơn; phải chạy mixed workload và soak test để xác nhận không gây áp lực memory dài hạn.

## 15. So sánh trước và sau tối ưu

### 15.1. Chạy lại đúng workload

Sau một thay đổi:

1. Ghi lại config diff và lý do thay đổi.
2. Khởi động/reload theo quy trình được hỗ trợ.
3. Xác nhận node ready, storage engine và effective config.
4. Chạy smoke test.
5. Chạy warm-up cùng thời lượng.
6. Chạy đúng ramp/steady/burst profile của baseline.
7. Thu thập cùng metrics, query templates và thời lượng.
8. Chạy ít nhất ba lần nếu môi trường cho phép; so sánh median và độ phân tán.
9. Chạy soak test để phát hiện backlog hoặc memory growth.

Nếu kết quả biến động mạnh giữa các lần chạy, chưa đủ bằng chứng để kết luận. Tìm nguồn nhiễu như background compaction, cache state, network variation hoặc load generator saturation.

### 15.2. Bảng báo cáo

| Chỉ số | Baseline | Sau tối ưu | Thay đổi | Đạt mục tiêu? |
|---|---:|---:|---:|---|
| Write points/s | 40.000 | 50.000 | +25% | Có |
| Write p95 | 80 ms | 72 ms | -10% | Theo SLO |
| Query p95 | 400 ms | 300 ms | -25% | Có |
| Query p99 | 900 ms | 650 ms | -27,8% | Có |
| Error rate | 0,20% | 0,05% | Giảm | Có |
| CPU peak | 92% | 88% | -4 điểm % | Có |
| Memory peak | 70% | 76% | +6 điểm % | Theo dõi |
| WAL backlog | Tăng | Ổn định | Cải thiện | Có |

Các số liệu trong bảng chỉ là ví dụ minh họa, không phải kết quả benchmark thực tế hay cam kết hiệu năng của InfluxDB.

### 15.3. Phân tích trade-off

Ví dụ:

- Throughput tăng 25%, nhưng p99 write latency tăng 40%: cấu hình có thể phù hợp batch ingest nhưng không phù hợp ứng dụng nhạy latency.
- Query p95 giảm 30%, nhưng memory peak tăng đến sát giới hạn: cần soak test và kiểm tra concurrency.
- WAL count giảm, nhưng write p95 tăng: flush có thể đang diễn ra thường xuyên hơn và làm tăng I/O overhead.
- Cache hit tăng, nhưng query memory OOM: cache đang cạnh tranh ngân sách với execution pool.

Chỉ chấp nhận thay đổi khi các SLO quan trọng cùng đạt và tài nguyên còn headroom phù hợp.

### 15.4. Tiêu chí rollback

Rollback hoặc hủy thí nghiệm nếu error rate hoặc rejected writes tăng; có dấu hiệu mất dữ liệu hoặc acknowledgement semantics thay đổi ngoài dự kiến; p95/p99 vượt SLO; OOM, swapping, restart hoặc throttling tăng; WAL/Gen0/compaction backlog tiếp tục tăng trong steady state; query replica lag vượt giới hạn; throughput tăng nhưng tổng chi phí tài nguyên tăng không tương xứng; hoặc không tái lập được mức cải thiện trong các lần chạy lặp.

Giữ bản config trước thay đổi và ghi rõ quy trình khôi phục. Với thay đổi storage engine hoặc catalog/version migration, dùng quy trình upgrade/rollback riêng; không xem việc khôi phục một flag là đủ.

## 16. Bài thực hành tổng hợp

### Bối cảnh

Một hệ thống nhà máy có 2.000 cảm biến, mỗi cảm biến gửi 1 point mỗi giây. Dashboard hiển thị dữ liệu gần nhất và biểu đồ trung bình theo phút. Sau khi số cảm biến tăng, write p95 tăng và dashboard có lúc chậm.

### Bước 1 — Tính tải mục tiêu

```text
2,000 sensors * 1 point/second = 2,000 points/second
```

Nếu mỗi point có 3 fields và 3 tags, ghi nhận payload size thực tế để ước lượng bytes/second. Không lấy số points/s làm đại diện cho toàn bộ chi phí nếu schema và line length thay đổi.

### Bước 2 — Dựng workload

- Tạo table sensor_readings với tags site, device_id, sensor_type.
- Fields gồm temperature_c, humidity_pct, rpm.
- Sinh timestamp tường minh, tăng đều và không trùng giữa các batch.
- Dùng 2.000 points/s làm tải mục tiêu ban đầu.
- Tăng lên 2.500 và 3.000 points/s để tìm vùng bão hòa.
- Chạy lookup latest-value và aggregation theo time window đồng thời với writes.

### Bước 3 — Đo baseline

Ghi write throughput, p50/p95/p99, error rate, CPU per core, memory, disk/object-store latency, query p95, query memory và các chỉ số WAL/compaction nếu dùng upgraded engine.

Chạy steady state tối thiểu 20 phút sau warm-up. Ghi lại cache state và config manifest.

### Bước 4 — Tìm bottleneck

Giả sử quan sát thấy CPU chưa bão hòa; write p95 tăng theo số writer; WAL file count tăng trong khi object-store PUT latency cao; query p95 cũng tăng vì Gen0/compaction backlog.

Kết luận sơ bộ: đường persistence/merge hoặc object storage có thể là bottleneck; chưa đủ bằng chứng để chỉ tăng CPU hoặc query threads.

### Bước 5 — Thử một thay đổi

Kiểm tra object-store latency và WAL flush metrics trước. Sau đó thử một thay đổi có giả thuyết rõ ràng, ví dụ điều chỉnh WAL flush concurrency hoặc buffer theo engine/version. Không đồng thời đổi batch size, cache và compactor budget.

Chạy lại đúng workload. Nếu WAL backlog giảm nhưng write p95 xấu đi, đánh giá trade-off và thử giá trị khác trong một lượt experiment mới.

### Bước 6 — Tối ưu query riêng

Kiểm tra query dashboard: query có giới hạn time range chưa; có filter site/device_id phù hợp không; có đang SELECT * trong khi chỉ cần 2 fields không; rows read/returned và file stats ra sao; query lặp lại có phù hợp LVC, DVC hoặc file index không?

Thay query template hoặc cache thành experiment riêng và đo cả warm/cold query.

### Bước 7 — Xác nhận sau tối ưu

Chạy lại mixed workload và soak test. Chỉ kết luận thành công khi write và query p95/p99 đạt SLO; throughput đạt tải mục tiêu có headroom; error rate không tăng; memory không tăng dần không kiểm soát; WAL/Gen0/compaction backlog ổn định hoặc giảm sau cool-down; query nodes không bị stale; kết quả lặp lại được qua nhiều lần chạy.

## 17. Các lỗi thường gặp khi benchmark

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đo average latency | Che giấu tail latency | Báo p50/p95/p99 |
| Không ghi storage engine | Dùng sai tuning guidance | Xác định engine trước baseline |
| So cold-cache với warm-cache | Kết luận sai về cache | Tách hai profile |
| Chỉ chạy vài giây | Chưa thấy WAL/compaction backlog | Có steady-state và soak |
| Load generator bão hòa | Đánh giá thấp server | Giám sát máy phát tải |
| Đổi nhiều tham số cùng lúc | Không biết thay đổi nào có tác dụng | One-variable-at-a-time |
| Dùng dữ liệu schema quá đơn giản | Không đại diện workload thật | Giữ tag/field cardinality và payload thực tế |
| Dùng sync=false sau tối ưu | So sánh sai durability contract | Tách profile acknowledgement |
| Chỉ đo write, bỏ qua query | Bỏ sót contention hỗn hợp | Chạy read/write mixed profile |
| Không kiểm tra errors/side effects | Throughput có thể tính cả dữ liệu bị từ chối | Xác minh accepted points và query lại |
| Dùng Parquet thread recipe cho upgraded engine | Có thể giới hạn runtime hoặc áp dụng sai option | Đọc config reference đúng engine/release |
| Nhìn một snapshot WAL/Gen0 | Phản ứng với burst tạm thời | Đo xu hướng qua nhiều cửa sổ |

## 18. Checklist benchmark production-like

- [ ] Đã xác định InfluxDB version, edition và storage engine.
- [ ] Đã ghi node roles, licensed cores, CPU/RAM và container limits.
- [ ] Đã ghi object store, region, storage class và network path.
- [ ] Đã giữ schema, retention, tag cardinality và data volume đại diện.
- [ ] Đã xác định write rate, batch size, writer concurrency và payload bytes.
- [ ] Đã chọn query templates và query mix đại diện.
- [ ] Đã tách cold-cache và warm-cache.
- [ ] Đã thống nhất acknowledgement/durability mode.
- [ ] Đã chạy smoke, warm-up, ramp, steady-state, burst và soak.
- [ ] Đã đo points/s, bytes/s, p50/p95/p99 và error rate.
- [ ] Đã thu thập CPU per core/thread, memory, disk IO và network.
- [ ] Đã đọc query telemetry và system.queries.
- [ ] Đã đọc WAL/Gen0/compaction tables nếu dùng upgraded engine.
- [ ] Đã theo dõi object-store latency và throttling.
- [ ] Đã xác nhận load generator không phải bottleneck.
- [ ] Đã thay một tham số chính trong mỗi experiment.
- [ ] Đã chạy lại cùng workload ít nhất ba lần khi điều kiện cho phép.
- [ ] Đã so sánh throughput, latency, errors và tài nguyên cùng lúc.
- [ ] Đã ghi config diff, kết luận và rollback plan.

## 19. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baseline metrics, thread/memory/cache tuning, bottleneck symptoms và validation.
2. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — WAL, snapshot, Gen0, file cache, replication và compactor options của upgraded engine.
3. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — system.queries, storage-engine tables, compaction state và query telemetry.
4. [InfluxDB 3 Enterprise — Configure Telegraf](https://docs.influxdata.com/influxdb3/enterprise/write-data/use-telegraf/configure/) — Telegraf 1.38+, influxdb_v3 output và Prometheus metric version.
5. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — phân bổ workload ingest/query/compact theo node role và storage engine.
6. [InfluxDB 3 Enterprise — Query data](https://docs.influxdata.com/influxdb3/enterprise/api/query-data/) — HTTP query API và query telemetry.
7. [InfluxDB 3 Enterprise — Data durability](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — write buffer, WAL, query availability, persistence và acknowledgement trade-offs.
8. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — schema width, tag set và ảnh hưởng đến ingest/query.
9. [InfluxDB 3 Enterprise — Manage Last Value Cache](https://docs.influxdata.com/influxdb3/enterprise/admin/last-value-cache/) — tối ưu query last values theo series.
10. [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-indexes/) — index strategy cho các query theo series.

**Ghi nhớ:** Đo baseline trước khi tuning; dùng workload, schema, cache state và durability contract giống nhau; tìm bottleneck bằng số liệu CPU, memory, IO, query telemetry và storage-engine state; thay một biến mỗi lần; chạy lại và so sánh throughput, p95/p99, error rate cùng headroom. Tuning chỉ thành công khi kết quả cải thiện có thể tái lập mà không làm giảm độ bền dữ liệu hoặc đẩy backlog sang một thành phần khác.
