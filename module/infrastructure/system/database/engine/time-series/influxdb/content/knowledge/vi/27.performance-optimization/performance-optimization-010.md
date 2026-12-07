# Đo bộ nhớ đệm nóng, bộ nhớ đệm lạnh và độ trễ phân vị

> **Chương:** Tối ưu hiệu năng  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xây dựng phép đo có thể lặp lại cho query latency trong InfluxDB, phân biệt hot/warm/cold cache, tính p50/p95/p99, đọc số liệu nội bộ và diễn giải theo storage engine. Ví dụ ưu tiên InfluxDB 3 Core 3.11+ với SQL; phần cuối đối chiếu TSM của InfluxDB 1.x/2.x.

## 1. Vì sao phải đo cache và latency theo phân vị?

Một câu query có thể chạy rất nhanh ở lần thứ mười nhưng chậm ở lần đầu tiên. Nếu chỉ ghi lại thời gian của một lần chạy hoặc lấy trung bình của cả ngày, người vận hành không biết nguyên nhân đến từ cache, storage, lập kế hoạch query, hàng đợi, mạng hay tải đồng thời.

Một phép đo hiệu năng cần trả lời bốn câu hỏi:

1. Query chạy nhanh đến đâu khi dữ liệu và metadata đã nằm trong vùng nhớ thường dùng?
2. Query chậm đến đâu khi dữ liệu chưa được nạp vào cache và phải đọc từ storage?
3. Phân bố độ trễ của nhiều request ra sao, đặc biệt ở phần đuôi p95 và p99?
4. Phần thời gian nằm ở client, hàng đợi, lập kế hoạch, thực thi, đọc Parquet/TSM hay truyền kết quả?

Các khái niệm này có liên hệ nhưng không đồng nghĩa:

- **Hot cache:** working set đã được nạp vào cache liên quan và được truy cập thường xuyên.
- **Warm cache:** một phần dữ liệu/metadata đã được nạp; phần còn lại vẫn cần đọc từ tầng lưu trữ.
- **Cold cache:** dữ liệu cần đo chưa có trong cache mục tiêu, nên lần đọc phải truy cập tầng lưu trữ sâu hơn.
- **Latency:** thời gian một thao tác cần để hoàn tất.
- **Percentile:** vị trí của một quan sát trong phân bố latency; p95 và p99 mô tả phần đuôi chậm của workload.

Không có một nút bấm chung để làm mọi cache trên máy chủ trở thành cold. Bộ nhớ đệm của InfluxDB, page cache của hệ điều hành, cache của object storage, cache ở proxy và kết nối HTTP có thể cùng ảnh hưởng tới một request.

## 2. Phân biệt các lớp cache

Một query có thể đi qua nhiều lớp lưu trữ và cache:

~~~mermaid
flowchart TD
    A["Client / connection pool"] --> B["InfluxDB query admission và planner"]
    B --> C["Cache trong InfluxDB"]
    C --> D["OS page cache / filesystem"]
    D --> E["SSD / local disk"]
    D --> F["Object storage"]
    C --> G["TSM hoặc Parquet data files"]
    B --> H["LVC / DVC cho query chuyên biệt"]
~~~

| Lớp | Dữ liệu được giữ | Tác động thường thấy | Cách kiểm tra |
| --- | --- | --- | --- |
| Client/HTTP connection | DNS, TCP/TLS, connection keep-alive | Request đầu có thể chậm hơn request tái sử dụng kết nối | Đo client wall-clock, so sánh kết nối mới và connection reuse |
| Query planner/metadata | Thông tin schema, index và kế hoạch | Query lặp có thể giảm chi phí chuẩn bị | Đọc planning duration nếu phiên bản cung cấp |
| Cache của storage engine | Dữ liệu mới ghi hoặc data file gần đây | Giảm đọc WAL/TSM/Parquet từ storage | Dùng metric và cấu hình đúng engine |
| OS page cache | Block/file vừa đọc từ filesystem | Đọc lại file có thể tránh I/O vật lý | Theo dõi RAM, page fault và disk I/O |
| Object-store/proxy cache | Object hoặc response đã truy cập | Giảm round-trip và tải object storage | Theo dõi latency, request và byte của object store |
| Last Value Cache (LVC) | Giá trị mới nhất hoặc N giá trị của từng series | Tăng tốc truy vấn last-value phù hợp | So sánh query raw với `last_cache()` |
| Distinct Value Cache (DVC) | Tổ hợp giá trị distinct của các cột | Tăng tốc tra cứu metadata/distinct | So sánh query raw với `distinct_cache()` |

Hai điểm cần nhớ:

- Một query nhanh hơn sau lần đầu chưa chứng minh InfluxDB đã có query-result cache. OS page cache, metadata, TLS connection hoặc object-store cache cũng có thể đã ấm lên.
- Không được dùng tên một metric cache để suy ra cache hit ratio nếu metric đó chỉ đo bộ nhớ đang dùng, số snapshot hoặc tốc độ ghi.

## 3. Hot, warm và cold là trạng thái của working set

Cache chỉ có ý nghĩa khi gắn với tập dữ liệu và kiểu query cụ thể.

Ví dụ hệ thống giám sát nhà máy có:
- Dashboard tổng quan đọc 30 phút dữ liệu mới nhất.
- Dashboard xu hướng đọc 24 giờ.
- Báo cáo ngày đọc dữ liệu của ba tháng trước.
- Query metadata liệt kê các `site` và `sensor_id` hiện có.

Nếu dashboard tổng quan được refresh mỗi 15 giây, phần dữ liệu 30 phút gần nhất có thể trở thành working set nóng. Báo cáo ba tháng trước có thể là cold workload dù cùng database và cùng measurement.

| Trạng thái | Điều kiện thực tế | Ví dụ |
| --- | --- | --- |
| Hot | Cùng working set được đọc lặp lại và nằm trong cache mục tiêu | Lặp lại query của dashboard 30 phút gần nhất |
| Warm | Cache đã chứa một phần dữ liệu hoặc metadata | Query 24 giờ có 30 phút mới nóng, phần còn lại chưa được đọc |
| Cold | Dữ liệu của query chưa có trong cache mục tiêu | Query một khoảng Parquet/TSM chưa từng đọc trên node thử nghiệm |

Một lần chạy đầu tiên chỉ được gọi là cold khi bạn biết rõ cache nào đã được làm lạnh. Nếu chỉ restart InfluxDB, OS page cache có thể vẫn còn dữ liệu. Nếu chỉ xóa cache của InfluxDB, object store hoặc proxy có thể vẫn giữ object. Vì vậy, luôn ghi lại định nghĩa cold cache trong báo cáo benchmark.

## 4. p50, p95 và p99 biểu diễn điều gì?

Giả sử đo được 1.000 request và sắp xếp latency từ thấp tới cao:

- **p50:** trung vị; khoảng một nửa request nhanh hơn hoặc bằng giá trị này.
- **p95:** khoảng 95% request nhanh hơn hoặc bằng giá trị này; 5% còn lại chậm hơn.
- **p99:** khoảng 99% request nhanh hơn hoặc bằng giá trị này; 1% còn lại chậm hơn.

Ví dụ:

| Chỉ số | Latency |
| --- | ---: |
| p50 | 18 ms |
| p95 | 75 ms |
| p99 | 240 ms |
| Maximum | 1.800 ms |

Median 18 ms cho thấy phần lớn query khá nhanh, nhưng p99 240 ms và maximum 1.800 ms cho thấy vẫn có các request chậm. Người dùng dashboard có thể cảm nhận các request này thành panel tải lâu hoặc refresh không đều.

### 4.1. Không thay percentile bằng trung bình

Mean latency có thể bị kéo lên bởi vài outlier và cũng có thể che giấu một nhóm request rất chậm. Hãy báo cáo ít nhất:

- Số mẫu thành công và số mẫu lỗi/timeout.
- p50, p95, p99 và maximum.
- Throughput hoặc số request mỗi giây.
- Concurrency tại thời điểm đo.
- Kích thước response hoặc số dòng trả về.
- Tỷ lệ query timeout/cancelled.

Không lấy trung bình p95 của nhiều cửa sổ rồi gọi đó là p95 của toàn bộ dữ liệu. Muốn gộp nhiều cửa sổ, cần histogram buckets có thể cộng được hoặc tập mẫu thô đã được gộp đúng cách.

### 4.2. Số mẫu cần đủ lớn

p99 trên 100 request chỉ được quyết định bởi khoảng một mẫu ở phần đuôi. Kết quả sẽ dao động mạnh giữa các lần chạy. Để đánh giá p99 ổn định hơn, nên thu thập hàng nghìn đến hàng chục nghìn mẫu cho từng loại workload, chạy lặp ở nhiều thời điểm và giữ riêng các nhóm query khác nhau.

Không trộn query đọc một series với query tổng hợp hàng triệu điểm trong cùng một phân bố. Hãy phân loại theo endpoint, query shape, time range, database, concurrency và kích thước kết quả.

## 5. Đo hai loại latency riêng biệt

Một benchmark tốt đo cả thời gian client nhìn thấy và thời gian server ghi nhận.

**Client wall-clock latency** bắt đầu ngay trước khi gửi request và kết thúc sau khi nhận đầy đủ response body. Nó bao gồm:
- DNS/TCP/TLS nếu tạo kết nối mới.
- Thời gian mạng tới server.
- Xác thực và chờ admission/permit.
- Planning và execution.
- Serialize kết quả.
- Truyền response qua mạng và đọc body ở client.

**Server query duration** được InfluxDB ghi nhận bên trong quá trình xử lý. Tùy phiên bản, có thể có các thành phần như planning, permit/queueing và execution.

| Quan sát | Cách diễn giải |
| --- | --- |
| Client p95 tăng, server execute duration ổn định | Kiểm tra mạng, TLS, proxy, response size và client |
| Server plan duration tăng | Kiểm tra cardinality, schema, tag filter và query planning |
| Permit/queue duration tăng | Có thể đang chạm giới hạn concurrency hoặc cạnh tranh tài nguyên |
| Execute duration tăng cùng parquet_files/partitions | Query đọc nhiều file/partition hoặc I/O chậm |
| Execute duration tăng cùng CPU cao | Có thể query compute-bound hoặc concurrency quá lớn |
| Cold p95 cao, hot p95 thấp | Cache/storage path có ảnh hưởng đáng kể |
| Hot p99 vẫn cao | Có thể có contention, compaction, GC, queueing hoặc query outlier |

Đừng so sánh client latency của một benchmark với `execute_duration` rồi kết luận server sai số. Hai số đo bao phủ hai khoảng thời gian khác nhau.

## 6. Chuẩn bị workload trước khi benchmark

Trước khi đo cache, cố định các yếu tố có thể làm kết quả thay đổi:

1. Ghi rõ phiên bản InfluxDB, edition, build và query language.
2. Ghi rõ cấu hình cache, execution memory, thread, storage và object-store.
3. Dùng cùng dataset hoặc các partition tương đương về số dòng, cardinality và kích thước.
4. Dùng cùng query, cùng time range và cùng filter.
5. Giữ ổn định số cột, kiểu dữ liệu, số dòng trả về và format response.
6. Chạy benchmark client trên cùng máy hoặc cùng network path.
7. Tách thử nghiệm tải nhàn rỗi khỏi thử nghiệm có concurrent writes.
8. Ghi nhận CPU, RAM, swap, disk I/O, network, object-store latency và background compaction.
9. Chạy warm-up riêng, không đưa warm-up vào mẫu thống kê.
10. Lặp benchmark nhiều vòng và ghi timestamp của từng vòng.

Ví dụ workload cảm biến:

~~~sql
SELECT
    sensor_id,
    AVG(temperature_c) AS avg_temp_c,
    MAX(temperature_c) AS max_temp_c
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
  AND site = 'plant-a'
GROUP BY sensor_id
ORDER BY sensor_id
~~~

Dùng time range cố định khi so sánh nhiều lần để tránh mỗi request đọc một lượng dữ liệu khác nhau. Nếu muốn kiểm tra workload thực tế với cửa sổ trượt, hãy chạy nó thành một nhóm benchmark riêng.

## 7. Quy trình đo hot-cache latency

Mục tiêu là đo hiệu năng sau khi working set đã được nạp vào cache mục tiêu.

Quy trình:

1. Chọn query đại diện cho dashboard hoặc API.
2. Chạy query một số lần để nạp metadata, data file và kết nối.
3. Loại bỏ các lần warm-up khỏi mẫu.
4. Chạy ít nhất hàng trăm đến hàng nghìn request theo concurrency đã chọn.
5. Đọc hết response body để client latency bao gồm thời gian truyền dữ liệu.
6. Ghi latency từng request, response bytes và trạng thái thành công.
7. Tính p50, p95, p99 riêng cho từng query.
8. Lặp lại ở concurrency dự kiến của production.

Không tăng concurrency trong cùng một đợt rồi gộp tất cả mẫu. Hãy đo lần lượt concurrency 1, 5, 10, 20 hoặc các mức thực tế của hệ thống; khi concurrency tăng, cache contention và query queueing cũng thay đổi.

## 8. Quy trình đo cold-cache latency

Cold-cache benchmark khó tái lập hơn vì phải kiểm soát cache mục tiêu. Chọn một trong các phương pháp và ghi rõ nó đo lớp nào.

### 8.1. Kiểm tra cold data-file cache của InfluxDB 3

Trên node thử nghiệm riêng, có thể so sánh cấu hình bật file cache với cấu hình tắt file cache:

- Chạy benchmark với cấu hình file cache mặc định hoặc đã đặt.
- Ghi lại kết quả.
- Dừng node thử nghiệm theo quy trình triển khai.
- Khởi động node thử nghiệm với `--disable-file-cache`.
- Chạy cùng query trên cùng dataset và so sánh.

Phép thử này cô lập tác động của data-file cache bên trong InfluxDB 3 ở mức nhất định. Nó **không** làm OS page cache, filesystem cache hoặc object-store cache trở thành cold. Cấu hình tắt file cache cũng không đại diện cho production nếu production bật cache.

### 8.2. Kiểm tra cold OS page cache

Muốn đo trường hợp phải đọc từ thiết bị lưu trữ, cần một host benchmark chuyên dụng và quy trình OS-specific để làm lạnh page cache. Việc này có thể gây I/O burst và ảnh hưởng mọi tiến trình trên máy.

- Chỉ thực hiện trên máy thử nghiệm được cô lập.
- Không xóa page cache hoặc restart storage trên node production để tạo số liệu.
- Ghi rõ loại filesystem, thiết bị, object store và trạng thái cache trước mỗi lần đo.
- Nếu không thể bảo đảm trạng thái cold, gọi kết quả là “first-read” hoặc “uncached-by-InfluxDB”, không khẳng định đó là cold hoàn toàn.

### 8.3. Lấy nhiều mẫu cold một cách có ý nghĩa

Một query cold đầu tiên sẽ làm ấm cache cho những request tiếp theo. Vì vậy, chạy 1.000 lần liên tục sau một lần reset không tạo ra 1.000 cold samples.

Để lấy nhiều mẫu cold:
- Lặp lại chu trình làm lạnh trên môi trường test trước mỗi mẫu; hoặc
- Dùng các tập data file/partition tương đương chưa được truy cập, đồng thời kiểm soát OS/object cache; hoặc
- Chỉ báo cáo first-read latency theo nhiều lần chạy độc lập nếu không thể tạo cold state ổn định.

Không trộn mẫu cold đầu tiên với hàng trăm mẫu hot phía sau rồi báo một p95 chung. Cách đó chỉ mô tả một hỗn hợp workload khó diễn giải.

## 9. Script đo client latency và tính percentile

Ví dụ sau dùng Python `requests` để gọi InfluxDB 3 Core HTTP SQL API. Mỗi mẫu tính từ trước lúc gửi request tới khi response body đã được đọc xong.

~~~python
import math
import os
import time
import requests

URL = "http://localhost:8181/api/v3/query_sql"
DATABASE = "telemetry"
TOKEN = os.environ["INFLUXDB3_AUTH_TOKEN"]

QUERY = """
SELECT sensor_id, AVG(temperature_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
  AND site = 'plant-a'
GROUP BY sensor_id
"""

session = requests.Session()
headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
}
payload = {
    "db": DATABASE,
    "q": QUERY,
    "format": "jsonl",
}

def run_once():
    start = time.perf_counter()
    response = session.post(
        URL,
        headers=headers,
        json=payload,
        timeout=60,
        stream=False,
    )
    response.raise_for_status()
    body = response.content
    elapsed_ms = (time.perf_counter() - start) * 1000
    return elapsed_ms, len(body)

def nearest_rank(values, percentile):
    ordered = sorted(values)
    rank = math.ceil(percentile * len(ordered))
    return ordered[rank - 1]

# Warm-up: không đưa các lần này vào thống kê.
for _ in range(50):
    run_once()

latencies_ms = []
response_bytes = []

for _ in range(2000):
    latency, size = run_once()
    latencies_ms.append(latency)
    response_bytes.append(size)

print(f"samples={len(latencies_ms)}")
print(f"mean_ms={sum(latencies_ms) / len(latencies_ms):.2f}")
print(f"p50_ms={nearest_rank(latencies_ms, 0.50):.2f}")
print(f"p95_ms={nearest_rank(latencies_ms, 0.95):.2f}")
print(f"p99_ms={nearest_rank(latencies_ms, 0.99):.2f}")
print(f"max_ms={max(latencies_ms):.2f}")
print(f"avg_response_bytes={sum(response_bytes) / len(response_bytes):.0f}")
~~~

Đây là ví dụ đo tuần tự với một HTTP session được tái sử dụng. Nó không mô phỏng concurrency. Nếu production có nhiều query đồng thời, hãy dùng load generator hỗ trợ concurrency và giữ nguyên cách thu thập raw latency.

Đối với cold-cache test, không chạy vòng lặp trên như thể mọi mẫu đều cold. Hãy áp dụng quy trình reset/partition riêng trước từng mẫu cold hoặc báo cáo first-read latency theo từng lần chạy độc lập.

## 10. Đọc `system.queries` trong InfluxDB 3 Core

InfluxDB 3 Core có system table `system.queries` để xem các query gần đây và thời gian xử lý. Bảng này hữu ích để phân tích từng request nhưng là trạng thái tạm thời trong bộ nhớ; không coi nó là kho lịch sử percentile bền vững.

Ví dụ:

~~~sql
SELECT
    issue_time,
    query_type,
    phase,
    partitions,
    parquet_files,
    plan_duration,
    permit_duration,
    execute_duration,
    end2end_duration,
    max_memory,
    success
FROM system.queries
WHERE issue_time >= now() - INTERVAL '15 minutes'
ORDER BY issue_time DESC
LIMIT 100
~~~

Ý nghĩa các trường thường dùng:

| Trường | Diễn giải |
| --- | --- |
| `issue_time` | Thời điểm query được gửi |
| `query_type` | SQL, InfluxQL hoặc loại query được ghi nhận |
| `phase` | Trạng thái xử lý |
| `partitions` | Số partition liên quan |
| `parquet_files` | Số Parquet file được truy cập |
| `plan_duration` | Thời gian lập kế hoạch |
| `permit_duration` | Thời gian chờ được cấp quyền thực thi |
| `execute_duration` | Thời gian thực thi |
| `end2end_duration` | Thời gian query end-to-end được server ghi nhận |
| `max_memory` | Bộ nhớ tối đa được ghi nhận cho query |
| `success` | Query có thành công hay không |

Các duration được hiển thị dưới dạng ISO-8601 duration, ví dụ `PT0.033115S`. Đọc chúng theo giây hoặc chuyển đổi nhất quán trước khi so sánh.

### 10.1. Diễn giải planning, permit và execution

- `plan_duration` tăng: kiểm tra độ phức tạp query, số series/partition, schema và filter.
- `permit_duration` tăng: query có thể đang chờ tài nguyên hoặc giới hạn concurrency.
- `execute_duration` tăng: tập trung vào data scan, compute, memory, disk/object-store và query shape.
- `end2end_duration` tăng nhưng `execute_duration` không tăng tương ứng: xem planning/permit và các bước server khác.
- `parquet_files` tăng mạnh: query có thể phải mở nhiều file hơn, kéo theo I/O và memory overhead.
- `max_memory` cao cùng query chậm: kiểm tra aggregation, sort, join, cardinality và execution memory pool.

Không kết luận cache hit/miss chỉ từ `parquet_files`. Số file được truy cập không cho biết file đã nằm trong RAM hay phải đọc từ object storage.

## 11. Đo cache và query latency trong InfluxDB 1.x

InfluxDB 1.x dùng storage engine TSM. Khi ghi, dữ liệu đi qua WAL và in-memory cache; cache được snapshot thành TSM files. Query đọc dữ liệu có thể hợp nhất phần đang nằm trong cache với dữ liệu trên TSM.

Điểm quan trọng: TSM cache là một phần của write/storage path, không phải một query-result cache tổng quát. Vì vậy, `memBytes` không phải dung lượng query cache nóng và `cacheAgeMs` không phải thời gian kể từ lần query gần nhất.

### 11.1. Các metric `tsm1_cache`

InfluxDB 1.x có thể ghi runtime metrics vào database `_internal`. Các field quan trọng:

| Field | Ý nghĩa |
| --- | --- |
| `memBytes` | Bộ nhớ của TSM in-memory cache |
| `diskBytes` | Kích thước snapshot trên đĩa |
| `cacheAgeMs` | Thời gian từ lần snapshot gần nhất tại thời điểm ghi metric; phản ánh mức hoạt động của cache ghi |
| `snapshotCount` | Số snapshot đang hoạt động |
| `cachedBytes` | Số byte đã được ghi vào snapshot |
| `WALCompactionTimeMs` | Thời gian commit lock được giữ khi compact snapshot |
| `writeDropped` | Số write bị drop do timeout |
| `writeErr` | Số write lỗi |
| `writeOk` | Số write thành công |

Ví dụ InfluxQL:

~~~sql
SELECT
    max(memBytes) AS cache_mem_bytes,
    max(diskBytes) AS snapshot_disk_bytes,
    max(cacheAgeMs) AS cache_age_ms,
    max(snapshotCount) AS active_snapshots
FROM "_internal"."monitor"."tsm1_cache"
WHERE time > now() - 1h
GROUP BY time(1m), path
~~~

Theo dõi đồng thời tốc độ snapshot, `memBytes`, `diskBytes` và `snapshotCount`. Nếu tốc độ dữ liệu đi vào cache vượt tốc độ snapshot/compact trong thời gian dài, cache có thể tích tụ và gây áp lực write.

InfluxData không khuyến nghị ghi `_internal` trực tiếp trên production cluster bận vì overhead tự giám sát có thể làm tải tăng thêm. Với production, nên scrape metrics ra hệ thống monitor bên ngoài bằng Telegraf hoặc Prometheus-compatible monitoring.

### 11.2. Query executor không cung cấp p95 trực tiếp

`_internal.monitor.queryExecutor.queryDurationNs` là tổng wall time tích lũy của các query, không phải histogram từng request. Có thể dùng chênh lệch counter để theo dõi tổng thời gian query trong một khoảng, nhưng không thể suy ra p95/p99 chính xác từ tổng đó.

Muốn có p95/p99, hãy đo từng request ở client hoặc thu histogram ở lớp HTTP/monitoring có bucket phù hợp.

## 12. Đo latency trong InfluxDB OSS 2.x

InfluxDB OSS 2.x vẫn dùng storage engine TSM. WAL, in-memory cache, TSM files và TSI vẫn ảnh hưởng tới đường đọc/ghi. Đừng chuyển nguyên thuật ngữ file cache của InfluxDB 3 sang InfluxDB 2.

InfluxDB OSS 2.x cung cấp endpoint `/metrics` ở Prometheus exposition format. Có thể scrape bằng Prometheus hoặc Telegraf và lưu histogram/counter để theo dõi theo thời gian.

Một số metric liên quan:

- `http_api_request_duration_seconds_bucket`: histogram thời gian xử lý HTTP API request.
- `http_query_request_count`: số query request.
- `http_query_response_bytes`: số byte response query.
- `qc_executing_duration_seconds_bucket`: histogram thời gian query ở trạng thái executing.
- `qc_queueing_duration_seconds_bucket`: histogram thời gian query ở trạng thái queueing.
- `qc_requests_total`: số query request theo kết quả.

Ví dụ PromQL tính p95 thời gian query execution:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
~~~

Ví dụ p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(qc_executing_duration_seconds_bucket[5m])
  )
)
~~~

Đây là phân vị của histogram execution do query controller cung cấp, không bao gồm toàn bộ thời gian client nhận response. Để theo dõi request HTTP từ đầu tới cuối, dùng histogram HTTP request duration và lọc đúng path/method của query endpoint theo labels mà phiên bản đang xuất.

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_api_request_duration_seconds_bucket{
        path="/api/v2/query",
        method="POST"
      }[5m]
    )
  )
)
~~~

Tên label/path có thể khác theo phiên bản hoặc endpoint compatibility đang dùng. Kiểm tra output thực tế của `/metrics` trước khi triển khai dashboard; không giả định mọi build đều có cùng labels.

## 13. InfluxDB 3 Core: file cache cho Parquet

InfluxDB 3 Core dùng Parquet files và object-store/local-file storage. Query path có in-memory data file cache để giữ các file được truy cập thường xuyên.

Trong InfluxDB 3.11 trở lên, các option hiện hành gồm:

- `--file-cache-size`: ngân sách tổng cho in-memory data file cache; mặc định 20% bộ nhớ khả dụng.
- `--file-cache-recency`: khoảng thời gian dữ liệu gần đây được xem xét để cache; mặc định 5 giờ.
- `--disable-file-cache`: tắt in-memory data file cache; mặc định cache được bật.

Ví dụ cấu hình:

~~~bash
influxdb3 serve \
  --file-cache-size=4gb \
  --file-cache-recency=5h \
  --object-store=file \
  --data-dir=/var/lib/influxdb3
~~~

Tên option được đổi ở InfluxDB 3.11:
- `--file-cache-size` thay tên cũ `--parquet-mem-cache-size`.
- `--file-cache-recency` thay tên cũ `--parquet-mem-cache-query-path-duration`.
- `--disable-file-cache` thay tên cũ `--disable-parquet-mem-cache` và alias `--disable-data-file-cache`.

Tên mới không được nhận diện ở các bản trước 3.11. Khi nâng cấp cấu hình, kiểm tra version trước khi đổi tên option. Giá trị size cần có unit rõ ràng như `gb`, `mb` hoặc `%`.

### 13.1. Chọn recency theo truy vấn thực tế

`file-cache-recency` dựa trên timestamp của dữ liệu trong file, không phải chỉ dựa trên thời điểm file vừa được đọc.

Ví dụ:
- Dashboard thường đọc 2 giờ gần nhất: recency 5 giờ có thể bao phủ working set.
- Báo cáo đọc 30 ngày: phần lớn file cũ hơn 5 giờ sẽ không thuộc cửa sổ cache recency.
- Truy vấn lịch sử ngẫu nhiên: tăng file cache size chưa chắc giúp nhiều nếu working set quá rộng và thay đổi liên tục.

Không tăng cache chỉ vì một cold query chậm. Hãy kiểm tra `parquet_files`, số partition, kích thước dữ liệu và object-store latency trước.

### 13.2. Cân đối RAM

`--file-cache-size` là ngân sách của cache file, còn execution memory pool, WAL buffer, metadata, LVC, DVC và OS page cache cũng cần RAM.

Khi tổng nhu cầu vượt bộ nhớ:
- Cache bị prune thường xuyên và hiệu quả hot-cache giảm.
- OS bắt đầu reclaim page cache.
- Có thể xuất hiện swap hoặc OOM.
- p99 tăng dù p50 vẫn tốt.

Không cộng tất cả phần trăm cấu hình thành một ngân sách RAM duy nhất mà bỏ qua overhead của process và hệ điều hành. Hãy theo dõi RSS, available memory, swap, cache prune và query max memory.

## 14. Last Value Cache trong InfluxDB 3 Core

LVC lưu N giá trị gần nhất của các field cho mỗi tổ hợp key columns. Nó phù hợp với query kiểu:
- Giá trị mới nhất của mỗi sensor.
- N lần đo gần nhất cho mỗi thiết bị.
- Trạng thái hiện tại của từng host hoặc máy móc.

Ví dụ tạo LVC:

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --key-columns site,sensor_id \
  --value-columns temperature_c,humidity_pct \
  --count 1 \
  --ttl 30m \
  sensorLastCache
~~~

Truy vấn LVC bằng SQL:

~~~sql
SELECT
    site,
    sensor_id,
    temperature_c,
    humidity_pct,
    time
FROM last_cache('sensor_readings', 'sensorLastCache')
WHERE site = 'plant-a'
~~~

LVC chỉ có ích khi query khớp các cột và mục đích đã cấu hình. `last_cache()` là SQL function; InfluxQL không hỗ trợ function này.

Key columns thường là tag để định danh series, nhưng InfluxDB 3 Core cũng cho phép kiểu String, Integer, Unsigned Integer và Boolean. `count` nhận giá trị từ 1 đến 10, mặc định là 1; TTL mặc định là 4 giờ. Value columns thường là field, nhưng cũng có thể là tag.

### 14.1. Ước tính kích thước LVC

Cardinality của key columns là tích số giá trị duy nhất của từng key column. Số hàng cache ước lượng:

~~~text
number_of_rows = key_column_cardinality × count
~~~

Ví dụ:
- 200 site.
- 500 sensor cho mỗi site.
- `count=3`.

Cardinality tổ hợp có thể tới 100.000 key; cache có thể cần lưu khoảng 300.000 hàng, chưa kể overhead cấu trúc và giá trị. Không đưa tag có cardinality rất cao vào key columns nếu query không cần nó.

LVC ở trong memory và được flush khi server dừng. Tài liệu InfluxDB 3 Core nêu rằng dữ liệu lịch sử được nạp khi tạo cache và cache được nạp lại khi server restart; tuy vậy cache cần thời gian khởi động/nạp dữ liệu. Hãy kiểm tra trạng thái cache và không mặc định query đầu tiên sau restart đã có hot-cache latency.

## 15. Distinct Value Cache trong InfluxDB 3 Core

DVC lưu các giá trị distinct của một hoặc nhiều cột. Nó hữu ích cho:
- Liệt kê site hoặc sensor hiện có.
- Tạo danh sách dimension cho dashboard.
- Query metadata distinct theo nhóm cột.
- Tra cứu tổ hợp country/city hoặc building/floor/room.

Tạo DVC:

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,sensor_id \
  --max-cardinality 10000 \
  --max-age 24h \
  sensorDimensions
~~~

Truy vấn DVC:

~~~sql
SELECT
    site,
    sensor_id
FROM distinct_cache('sensor_readings', 'sensorDimensions')
WHERE site = 'plant-a'
~~~

`distinct_cache()` chỉ dùng với SQL; InfluxQL không hỗ trợ function này.

### 15.1. Cardinality và dữ liệu sau restart

DVC có giới hạn `max-cardinality` và `max-age`. Cardinality càng lớn, RAM càng tăng và query DVC có thể chậm hơn. Null cũng được xem là một giá trị distinct trong cache.

DVC là in-memory cache. Sau khi server dừng, cache bị flush; sau restart, các giá trị mới được ghi lại khi có write mới. Vì vậy có thể có khoảng thời gian mà một số giá trị lịch sử chưa xuất hiện trong DVC. Nếu ứng dụng cần danh sách đầy đủ ngay sau restart, hãy có phương án fallback query bảng gốc hoặc chờ quá trình cache được bổ sung.

## 16. Đọc thông tin cấu hình cache

InfluxDB 3 Core cung cấp system table để kiểm tra cache đã tạo.

Ví dụ CLI:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches

influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
~~~

Dùng thông tin này để đối chiếu:
- Cache có gắn đúng database và table không?
- Key columns/value columns có khớp query không?
- `count`, TTL, `max-age` và `max-cardinality` có phù hợp không?
- Có nhiều cache trùng mục đích đang cùng tiêu thụ RAM không?
- Query đã gọi đúng `last_cache()` hoặc `distinct_cache()` chưa?

Đừng giả định một cache đã được tạo thì mọi query tương đương tự động sử dụng nó. Query phải dùng đúng SQL function và tên cache.

## 17. So sánh hot/cold với query thường và query cache chuyên biệt

Khi benchmark InfluxDB 3 Core, tách các loại query:

| Query | Đường xử lý | Mục tiêu đo |
| --- | --- | --- |
| `SELECT ... FROM sensor_readings` lặp lại | SQL scan thông thường, có thể dùng file cache | Hot/cold data-file behavior |
| Query trên time range mới | Đọc file Parquet gần đây | File-cache recency |
| Query trên time range lịch sử | Đọc file ngoài recency window | Historical/cold read |
| `SELECT ... FROM last_cache(...)` | LVC | Last-value lookup |
| `SELECT ... FROM distinct_cache(...)` | DVC | Distinct metadata lookup |

Để so sánh công bằng:
- Không so query raw quét một giờ với LVC trả một giá trị.
- Giữ số series, số dòng và output size tương đương khi đánh giá hai cấu hình file cache.
- Ghi rõ query nào dùng cache function.
- Đo cold và hot riêng.
- Đo cả latency lẫn số dòng/bytes để tránh query nhanh giả tạo do trả ít dữ liệu hơn.

LVC/DVC là tối ưu cho query shape cụ thể, không phải cache thay thế toàn bộ dữ liệu hay query result cache tổng quát.

## 18. Ma trận benchmark đề xuất

Một ma trận nhỏ giúp tìm bottleneck mà không thay đổi quá nhiều biến cùng lúc:

| Vòng | Cache InfluxDB 3 | Query | Concurrency | Mục tiêu |
| --- | --- | --- | ---: | --- |
| A | File cache bật | Query raw, lần đầu | 1 | First-read baseline |
| B | File cache bật | Cùng query lặp lại | 1 | Hot file-cache latency |
| C | File cache tắt | Cùng query | 1 | Tác động riêng của file cache |
| D | File cache bật | Query raw | 10 | Hot-cache dưới tải đồng thời |
| E | File cache bật | Query lịch sử ngoài recency | 1 | Cold/historical read |
| F | LVC bật | Query last value | 1 | LVC latency |
| G | DVC bật | Query distinct | 1 | DVC latency |

Chạy mỗi vòng nhiều lần, có warm-up đúng mục tiêu và ghi lại server/client latency. Vòng A không tự động là cold hoàn toàn vì OS page cache và object-store cache có thể đã ấm. Ghi tên trạng thái chính xác thay vì gọi tất cả first-run là cold.

Chỉ đổi một tham số mỗi lần, ví dụ file cache size, recency hoặc concurrency. Nếu đổi cùng lúc cache, thread, memory pool và query, bạn không biết yếu tố nào tạo ra khác biệt.

## 19. Phân tích kết quả và tìm nguyên nhân

Một số mẫu kết quả thường gặp:

| Kết quả | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| Cold p95 cao, hot p95 thấp | Storage/object-store read chiếm tỷ trọng lớn | Kiểm tra file cache, disk/object latency và working set |
| Hot p95 tốt, p99 rất cao | Một số request bị queue, compaction hoặc contention | Đối chiếu query concurrency, permit duration, CPU và I/O |
| p50/p95/p99 cùng tăng | Năng lực nền giảm hoặc workload thay đổi | Kiểm tra CPU, RAM, disk, network và query shape |
| `plan_duration` cao | Planning/cardinality/metadata | Kiểm tra tag filter, số series, schema và partition count |
| `permit_duration` cao | Query admission/queueing | Kiểm tra concurrency, giới hạn query và request burst |
| `execute_duration` cao | Compute hoặc I/O | Kiểm tra file count, partitions, max memory và storage |
| `parquet_files` tăng cùng p95 | Query mở nhiều file | Giảm time range, kiểm tra compaction/partition strategy |
| p99 tăng khi concurrent writes | Cạnh tranh CPU, I/O, memory hoặc compaction | Chạy mixed workload và theo dõi tài nguyên |
| LVC nhanh nhưng thiếu giá trị sau restart | Cache chưa được nạp/ghi đầy đủ | Kiểm tra trạng thái cache và thời gian warm-up |
| DVC thiếu distinct values | Cache chưa được bổ sung sau restart hoặc max-age/cardinality | Fallback query bảng gốc, kiểm tra cache configuration |

Không tối ưu bằng cách tăng cache size ngay khi thấy p95 tăng. Nếu bottleneck nằm ở query planner, cardinality hoặc response serialization, thêm RAM cho file cache có thể không thay đổi đáng kể.

## 20. Những sai lầm thường gặp khi đo cache

1. Gọi lần query đầu tiên là cold dù OS page cache hoặc object-store cache đã nóng.
2. Đo warm-up rồi đưa cả warm-up vào percentile.
3. Gộp cold và hot samples trong cùng một p95.
4. Chỉ báo cáo mean hoặc median mà không có p95/p99.
5. So sánh query có result size khác nhau.
6. So sánh server execution duration với client wall-clock như cùng một metric.
7. Dùng TSM `memBytes` làm chỉ số query cache hit.
8. Dùng `queryDurationNs` tổng tích lũy để suy ra p99.
9. Dùng LVC/DVC cho query không gọi đúng SQL cache function.
10. Tăng file cache, execution memory và concurrency cùng lúc nên không xác định được nguyên nhân.
11. Dùng cache quá lớn làm hệ điều hành thiếu RAM hoặc swap.
12. Xóa OS page cache trên production để tạo cold benchmark.
13. Dùng `system.queries` như kho lịch sử bền vững.
14. Tính percentile bằng cách lấy trung bình các percentile của từng batch.

## 21. Quy trình vận hành sau khi tối ưu

Sau khi chọn được cấu hình:
- Lưu lại phiên bản InfluxDB, cấu hình cache, storage và query.
- Lưu benchmark script, dataset version, query text và số mẫu.
- Ghi p50/p95/p99 trước và sau thay đổi.
- Theo dõi memory, cache pruning, swap và I/O trong thời gian cao điểm.
- Định kỳ đo lại khi retention, cardinality hoặc tỷ lệ hot/cold workload thay đổi.
- Đặt ngưỡng cảnh báo theo p95/p99 của từng nhóm query thay vì một con số chung cho mọi dashboard.
- Giữ baseline riêng cho query interactive, query báo cáo và query metadata.

Một thay đổi chỉ được xem là cải thiện nếu latency tốt hơn mà error rate, write throughput, memory pressure và các workload khác vẫn trong ngưỡng chấp nhận.

## 22. Bài thực hành có đáp án

**Bài 1 — Cache nào đang nóng?** Một query chạy lần thứ hai nhanh hơn lần đầu. Có thể kết luận InfluxDB đã có query-result cache không?

**Đáp án:** Không. Connection reuse, planner/metadata cache, OS page cache, file cache hoặc object-store cache đều có thể làm lần thứ hai nhanh hơn. Cần xác định lớp cache và thiết kế thử nghiệm riêng.

**Bài 2 — TSM cache.** `memBytes` trong `tsm1_cache` đo điều gì?

**Đáp án:** Dung lượng bộ nhớ của TSM in-memory cache trong storage engine. Nó không phải query-result cache size hay cache hit ratio.

**Bài 3 — Percentile.** p95 bằng 120 ms có nghĩa gì?

**Đáp án:** Khoảng 95% mẫu có latency không vượt quá 120 ms; khoảng 5% còn lại chậm hơn.

**Bài 4 — Sample size.** Có 100 request và p99 được báo là 900 ms. Vì sao cần thận trọng?

**Đáp án:** p99 gần như phụ thuộc vào một mẫu ở phần đuôi của tập 100 request, nên dao động lớn và chưa đủ ổn định để quyết định production.

**Bài 5 — Client và server.** Client p95 tăng nhưng `execute_duration` của InfluxDB 3 không đổi. Nên kiểm tra gì?

**Đáp án:** Network, TLS, proxy, queue/permit, response serialization, response bytes và client connection pool.

**Bài 6 — File cache.** Dashboard chỉ đọc 15 phút gần nhất nhưng cấu hình `file-cache-recency` quá ngắn. Có thể xảy ra điều gì?

**Đáp án:** Các Parquet file cần thiết có thể nằm ngoài cửa sổ recency và không được hưởng lợi từ file cache dù cache size còn trống.

**Bài 7 — LVC.** Có 1.000 tổ hợp key và `count=5`. Ước lượng cần cache bao nhiêu hàng?

**Đáp án:** Khoảng 5.000 hàng, theo công thức key-column cardinality nhân với count; RAM thực tế còn phụ thuộc overhead và kích thước giá trị.

**Bài 8 — DVC.** Sau restart, DVC chưa liệt kê đủ các giá trị lịch sử. Cần kiểm tra gì?

**Đáp án:** DVC là cache in-memory và có thể thiếu một số giá trị cho tới khi có write mới; kiểm tra max-age, max-cardinality và dùng bảng gốc làm fallback nếu cần đầy đủ ngay.

**Bài 9 — p99 dưới tải.** p50 vẫn 20 ms nhưng p99 tăng từ 100 ms lên 900 ms khi concurrency tăng. Điều này gợi ý gì?

**Đáp án:** Phần lớn query vẫn nhanh nhưng một nhóm request phải chờ hoặc tranh chấp tài nguyên. Kiểm tra queue/permit, I/O, CPU, memory và compaction.

**Bài 10 — Chọn metric.** InfluxDB 2.x có `/metrics` histogram `qc_executing_duration_seconds_bucket`. Có thể dùng gì để tính p95?

**Đáp án:** Dùng `histogram_quantile(0.95, sum by (le) (rate(qc_executing_duration_seconds_bucket[5m])))` trong Prometheus-compatible query engine.

## 23. Checklist benchmark và production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đã xác định TSM hay InfluxDB 3 Core/Enterprise? | Dùng đúng tên và semantics cache |
| Workload | Query, time range, result size và concurrency đã cố định? | So sánh cùng điều kiện |
| Cold state | Đã định nghĩa cache nào được làm lạnh? | Không gọi first-run là cold tùy tiện |
| Hot state | Có warm-up riêng và loại khỏi mẫu? | Hot percentile không lẫn warm-up |
| Client latency | Đo tới khi response body đã đọc xong? | Bao gồm thời gian truyền dữ liệu |
| Server latency | Có phân biệt planning/permit/execution? | Biết phần thời gian nằm ở đâu |
| Sample count | Đủ mẫu cho p95/p99? | Có hàng nghìn hoặc hàng chục nghìn mẫu cho p99 ổn định hơn |
| Percentile | Có p50/p95/p99 và max? | Không chỉ báo cáo mean |
| InfluxDB 1.x | Có theo dõi `tsm1_cache` và query executor đúng nghĩa? | Không nhầm write cache với query cache |
| InfluxDB 2.x | Có scrape `/metrics` histogram? | p95/p99 lấy từ histogram phù hợp |
| InfluxDB 3 Core | Có đọc `system.queries` và cache system tables? | Dùng đúng query duration và cache metadata |
| File cache | Size/recency phù hợp working set? | Không gây memory pressure |
| LVC | Key columns, value columns, count, TTL hợp lý? | Cardinality × count nằm trong ngân sách |
| DVC | Max cardinality và max age hợp lý? | Không cache dimension không cần thiết |
| Storage | Có theo dõi disk/object-store latency? | Biết cold-read bottleneck |
| OS | Có theo dõi available memory, swap và page cache? | Không gây áp lực RAM |
| Mixed workload | Đã thử đồng thời write và query? | p99 đáp ứng SLA trong tải thực |
| Safety | Cold-cache test chạy trên môi trường cô lập? | Không làm lạnh cache production |
| Reproducibility | Có lưu config, query, dataset và raw samples? | Có thể lặp lại và đối chiếu |

## 24. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — baseline, memory pool, file cache, thread, monitoring và validation.
2. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `file-cache-size`, `file-cache-recency`, tên option trước/sau 3.11 và giới hạn query file.
3. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/) — `system.queries`, `plan_duration`, `execute_duration`, `end2end_duration`, `parquet_files` và `max_memory`.
4. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — cấu hình LVC, key cardinality, count, TTL và query.
5. [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/) — cấu hình DVC, max-cardinality, max-age và giới hạn bộ nhớ.
6. [InfluxDB 3 Core — Query a Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/query/) — `last_cache()` SQL function.
7. [InfluxDB 3 Core — Query a Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/query/) — `distinct_cache()` SQL function.
8. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL, in-memory cache, TSM, TSI và query merge.
9. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — `/metrics`, HTTP request histogram và query-controller histogram.
10. [InfluxDB 1 OSS — Internal measurements](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — `tsm1_cache`, `queryExecutor`, runtime metrics và giới hạn khi dùng `_internal` trong production.

> **Nguyên tắc đo lường:** xác định đúng lớp cache, đo hot và cold riêng, ghi từng request, tính p50/p95/p99 từ mẫu phù hợp, đồng thời đối chiếu client wall-clock với server query durations. Chỉ thay đổi cache sau khi biết bottleneck nằm ở data file, OS/storage, planning, queueing hay execution.
