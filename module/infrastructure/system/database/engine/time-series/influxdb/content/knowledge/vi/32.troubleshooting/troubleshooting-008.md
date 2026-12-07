# Truy vấn chậm, quá bộ nhớ, timeout và nghẽn đồng thời

> **Chương:** Xử lý sự cố  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn phù hợp; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu, cảnh báo và tối ưu vận hành.

## 1. Nhận diện đúng loại sự cố

Một truy vấn chậm không nhất thiết do thiếu CPU. Truy vấn có thể mất thời gian ở bước chờ slot thực thi, lập kế hoạch, đọc index/series, đọc block hoặc Parquet file, xử lý trong bộ nhớ, truyền kết quả về client. Khi nhiều truy vấn cùng chạy, một truy vấn tốn tài nguyên còn làm truy vấn khác chậm theo.

| Triệu chứng | Dấu hiệu thường thấy | Câu hỏi cần trả lời |
| --- | --- | --- |
| Truy vấn chậm | p95/p99 latency tăng, query chạy lâu nhưng không báo lỗi | Chậm ở planning, scan, aggregate, sort hay trả kết quả? |
| Quá bộ nhớ/OOM | Query bị từ chối, process restart, container bị OOM-kill, swap tăng | Một query quá lớn hay tổng tải đồng thời vượt ngân sách RAM? |
| Timeout | Client/proxy trả deadline exceeded, HTTP timeout hoặc server báo query timeout | Deadline hết ở client, proxy hay engine? Query có thực sự bị hủy không? |
| Nghẽn đồng thời | Queue duration tăng, max concurrent queries reached, request chờ dù CPU chưa luôn ở 100% | Slot thực thi, memory budget hay downstream object store đang giới hạn? |
| CPU cao | Một hoặc nhiều core bão hòa, query aggregate/join/pivot nặng | Có scan quá nhiều dữ liệu hoặc phép biến đổi không pushdown? |
| I/O cao | Disk latency, object-store GET, cache miss hoặc WAL/compaction contention tăng | Query đọc quá nhiều shard, block hoặc Parquet file? |

Phân biệt **latency end-to-end** với **execution time**. Người dùng có thể chờ lâu vì query nằm trong queue trước khi chạy. Ngược lại, server hoàn tất nhanh nhưng client nhận dữ liệu chậm do mạng, proxy hoặc response rất lớn.

## 2. Quy trình thu thập bằng chứng

Không tăng memory, timeout hoặc concurrency ngay khi nhận phản ánh. Trước tiên, lưu một mẫu tái hiện được và xác định bottleneck.

### 2.1. Ghi lại bối cảnh truy vấn

Với mỗi query lỗi hoặc chậm, ghi:

- InfluxDB generation, edition và phiên bản patch; query dùng InfluxQL, Flux hay SQL.
- Database/bucket, measurement/table, khoảng thời gian, filter/tag và các phép group/aggregate.
- Thời điểm bắt đầu, thời lượng, số lần lặp, số client đồng thời và kích thước response.
- Query text đã loại bỏ token/secret, bind parameters, client timeout và proxy timeout.
- CPU, RSS/working set, swap, disk latency, file descriptor, network và object-store latency.
- Query ID, trace/request ID, log tương ứng và lỗi nguyên văn.

So sánh một truy vấn khi chạy một mình với cùng truy vấn khi có tải. Nếu chạy riêng nhanh nhưng dưới tải lại chậm, ưu tiên điều tra queue, memory budget và concurrency thay vì sửa cú pháp truy vấn.

### 2.2. Lấy trạng thái truy vấn đang chạy

InfluxDB 1.x/Enterprise v1 hỗ trợ:

```sql
SHOW QUERIES
```

Kết quả cho biết query ID (qid), query text, database và thời lượng; một số bản mới còn có status/user. Dùng ID để dừng một truy vấn đang chiếm tài nguyên:

```sql
KILL QUERY 123
```

Chỉ hủy query đã xác định là bất thường; không dùng KILL QUERY như biện pháp giảm tải định kỳ. Trong Enterprise cluster, query chạy trên node dữ liệu từ xa có thể cần chỉ rõ host theo cú pháp được tài liệu phiên bản hỗ trợ. <sup>[1]</sup>

Với InfluxDB 2.x, kiểm tra log, endpoint /metrics, thời gian queue và query-controller metrics nếu được xuất bởi phiên bản đang chạy. Có thể bật log chi tiết cho Flux trong thời gian điều tra, nhưng phải cân nhắc kích thước log và dữ liệu query nhạy cảm. <sup>[6], [7], [8]</sup>

Với InfluxDB 3 Core/Enterprise, dùng EXPLAIN/EXPLAIN ANALYZE để lấy logical plan, physical plan và runtime metrics; kiểm tra log server và số Parquet file được scan. InfluxDB 3 Enterprise còn có query concurrency limit có thể đọc/chỉnh ở runtime qua API quản trị. <sup>[9], [10], [11]</sup>

## 3. Các nguyên nhân chung làm truy vấn chậm

### 3.1. Quét khoảng thời gian quá rộng

Truy vấn một năm dữ liệu ở độ phân giải một giây có thể đọc hàng chục triệu điểm trên mỗi series. Nếu filter chỉ chọn một field nhưng không giới hạn time range, engine vẫn có thể phải đọc rất nhiều shard/block/file trước khi aggregate.

Luôn đặt time bound hữu hạn và bắt đầu với khoảng ngắn nhất có thể trả lời câu hỏi. Dashboard realtime thường cần vài phút hoặc vài giờ; báo cáo xu hướng có thể cần ngày/tuần nhưng nên đọc dữ liệu đã downsample nếu không cần độ phân giải gốc.

### 3.2. Lọc muộn hoặc lọc không chọn lọc

Ưu tiên điều kiện time và tag/column có tính chọn lọc cao để thu hẹp tập dữ liệu sớm. Tránh SELECT tất cả field khi chỉ cần một hoặc hai field. Không dùng regex rộng hoặc filter không giới hạn nếu có thể lọc bằng giá trị cụ thể.

### 3.3. Cardinality và số nhóm kết quả quá lớn

Group theo nhiều tag có cardinality cao tạo ra nhiều series/table group. Kết quả có thể nhỏ về số dòng cuối cùng nhưng engine phải duyệt rất nhiều series, index entry hoặc partition trước đó. Không group theo request ID, session ID, UUID hoặc giá trị gần như duy nhất nếu không có yêu cầu phân tích cụ thể.

### 3.4. Phép biến đổi nặng và response quá lớn

Join, pivot, map, reduce, sort và union có thể giữ nhiều dữ liệu trong RAM hoặc buộc engine thực hiện thêm bước xử lý. Trả về hàng triệu dòng cũng tốn thời gian serialize/truyền tải ngay cả khi scan đã nhanh. Hãy aggregate ở server, giới hạn cột, giới hạn số dòng và phân trang/thu hẹp thời gian khi phù hợp.

## 4. Chẩn đoán InfluxDB 1.x bằng InfluxQL

### 4.1. Dùng EXPLAIN ANALYZE

InfluxQL hỗ trợ EXPLAIN ANALYZE để thực thi một câu SELECT và trả về thời gian planning/execution cùng thông tin iterator, cursor, series và block storage. Đây là điểm bắt đầu tốt để phân biệt chi phí lập kế hoạch với chi phí đọc dữ liệu. <sup>[2], [3]</sup>

```sql
EXPLAIN ANALYZE
SELECT mean("usage_idle")
FROM "cpu"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
  AND "host" = 'db-01'
GROUP BY time(5m)
```

Đọc kết quả theo thứ tự:

1. planning_time cao: kiểm tra số series/tag set cần enumerate, metadata/index và điều kiện lọc.
2. execution_time cao: kiểm tra số block, cursor, iterator và dữ liệu thực tế phải đọc.
3. Số series/iterator lớn: giảm tag group, thêm filter có chọn lọc hoặc xem lại cardinality.
4. Số block/bytes lớn: thu hẹp time range, chọn field cần thiết hoặc query aggregate/downsample.

Không kết luận chỉ từ một lần đo. Chạy cùng query vài lần để phân biệt cold-cache với warm-cache, nhưng ghi rõ điều kiện cache; không xóa cache hoặc restart production chỉ để tạo phép đo cold-cache.

### 4.2. Sửa query trước khi tăng giới hạn

Query kém hiệu quả:

```sql
SELECT *
FROM "cpu"
WHERE time >= now() - 30d
GROUP BY *
```

Query có phạm vi rõ hơn:

```sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time >= now() - 1h
  AND time < now()
  AND "host" = 'db-01'
GROUP BY time(5m), "host"
fill(none)
```

Ví dụ thứ hai chỉ đọc một field, một host và một giờ dữ liệu, đồng thời aggregate theo bucket năm phút. Nếu cần so sánh nhiều host, thêm tag group có chủ đích thay vì group by tất cả tag. Khoảng thời gian và interval phải phù hợp mục tiêu biểu đồ; bucket quá nhỏ trên time range dài sẽ tạo nhiều nhóm kết quả. <sup>[4]</sup>

### 4.3. Giới hạn truy vấn và dừng query

Trong [coordinator], InfluxDB 1.x có các thiết lập:

| Thiết lập | Chức năng | Mặc định |
| --- | --- | --- |
| max-concurrent-queries | Số query được chạy cùng lúc | 0 = không giới hạn |
| query-timeout | Thời gian tối đa trước khi server hủy query | 0s = không giới hạn |
| log-queries-after | Ngưỡng để ghi log Detected slow query | 0s = tắt |
| max-select-point | Số point tối đa một SELECT xử lý | 0 = không giới hạn |
| max-select-series | Số series tối đa một SELECT xử lý | 0 = không giới hạn |
| max-select-buckets | Số bucket GROUP BY time() tối đa | 0 = không giới hạn |

Ví dụ cấu hình minh họa (điều chỉnh theo RAM, CPU và baseline thực tế):

```toml
[coordinator]
  max-concurrent-queries = 12
  query-timeout = "30s"
  log-queries-after = "2s"
  max-select-point = 5000000
  max-select-series = 10000
  max-select-buckets = 20000
```

Các giới hạn trên là hàng rào bảo vệ, không phải cách làm query tốt hơn. Nếu đặt quá thấp, workload hợp lệ sẽ bị từ chối; nếu để 0, một truy vấn không giới hạn có thể chiếm tài nguyên rất lâu. Bắt đầu bằng quan sát thực tế, sau đó đặt ngưỡng có headroom và kiểm tra log sau khi thay đổi. <sup>[1], [2]</sup>

## 5. Chẩn đoán Flux và memory pressure trong InfluxDB 2.x

### 5.1. Giữ các bước pushdown ở đầu pipeline

Flux có thể đẩy một số thao tác xuống storage để giảm lượng dữ liệu phải nạp vào RAM. Khi một function không hỗ trợ pushdown chạy, các bước tiếp theo có thể phải xử lý dữ liệu trong bộ nhớ.

Query nên bắt đầu bằng source, range và filter có giá trị tĩnh:

```flux
from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.host == "db-01"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Các nguyên tắc tối ưu:

- Đặt `range()` trước các phép biến đổi để giới hạn dữ liệu đầu vào.
- Dùng filter với giá trị đã tính trước; tránh nối chuỗi hoặc tính toán động ngay trong predicate nếu điều đó làm mất pushdown.
- Tránh window quá ngắn trên khoảng thời gian dài; số cửa sổ tăng làm tăng compute và bộ nhớ.
- Hạn chế `map()`, `reduce()`, `join()`, `union()` và `pivot()` khi không thật sự cần.
- Nếu chỉ gán một giá trị tĩnh cho cột, ưu tiên `set()` thay vì `map()`.
- Với báo cáo dài ngày/tháng, tạo task downsample và query dữ liệu tổng hợp thay vì đọc toàn bộ dữ liệu gốc.

Ví dụ filter động có thể làm giảm khả năng pushdown:

```flux
region = v.provider + v.region

from(bucket: "metrics")
  |> range(start: -24h)
  |> filter(fn: (r) => r.region == region)
```

Tính giá trị trước filter giúp predicate giữ được dạng tĩnh hơn so với nối chuỗi trực tiếp trong biểu thức filter. Kiểm tra lại kết quả profiler vì khả năng pushdown còn phụ thuộc tổ hợp function và phiên bản InfluxDB. <sup>[5]</sup>

### 5.2. Đo thời gian và allocation bằng Flux profiler

Khi query vẫn chậm sau khi thu hẹp time range, dùng profiler để tách thời gian queue, compile, plan và execute, đồng thời xem allocation:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.host == "db-01"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Query profiler có thể cung cấp TotalDuration, QueueDuration, PlanDuration, ExecuteDuration, MaxAllocated, TotalAllocated và số byte/giá trị đã scan. Operator profiler cho biết bước nào tiêu tốn thời gian nhiều nhất. Nếu queue duration cao nhưng execute duration thấp, xử lý nghẽn concurrency trước; nếu execute và allocation cao, tối ưu pipeline hoặc giảm lượng dữ liệu. <sup>[5]</sup>

### 5.3. Đặt giới hạn memory và queue

InfluxDB OSS 2.x có các cấu hình riêng cho một query, tổng memory của query controller và số query được phép chờ:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `query-memory-bytes` | Memory tối đa cho một query |
| `query-initial-memory-bytes` | Memory cấp ban đầu cho một query |
| `query-max-memory-bytes` | Tổng memory tối đa cho các query |
| `query-concurrency` | Số Flux query được chạy đồng thời |
| `query-queue-size` | Số query được phép chờ trong queue |

Ví dụ cấu hình môi trường minh họa:

```bash
export INFLUXD_QUERY_CONCURRENCY=8
export INFLUXD_QUERY_QUEUE_SIZE=16
export INFLUXD_QUERY_INITIAL_MEMORY_BYTES=16777216
export INFLUXD_QUERY_MEMORY_BYTES=67108864
export INFLUXD_QUERY_MAX_MEMORY_BYTES=536870912
```

Ví dụ trên cấp 16 MiB ban đầu và tối đa 64 MiB cho mỗi query, tổng ngân sách 512 MiB với concurrency 8. Tổng memory phải đủ cho tích của concurrency và initial memory; nếu cấu hình không nhất quán, controller có thể không cấp được quota mong muốn. Các giá trị chỉ là ví dụ để minh họa cách tính, không phải sizing mặc định cho production.

Một số release InfluxDB 2.x đổi mặc định Flux query concurrency từ 10 sang 0 (không giới hạn). Vì vậy, không suy ra giới hạn hiện tại từ tài liệu cũ; đọc config đang chạy và kiểm tra release notes. Khi đặt queue size hữu hạn, query vượt quá số slot chạy và số slot chờ có thể bị từ chối thay vì tích tụ vô hạn. <sup>[6], [7]</sup>

## 6. Chẩn đoán SQL/InfluxQL trong InfluxDB 3

### 6.1. Xác nhận đúng ngôn ngữ truy vấn

InfluxDB 3 Core hỗ trợ SQL và InfluxQL; Flux không được hỗ trợ. Không chuyển nguyên pipeline Flux 2.x sang Core rồi tìm cách sửa timeout: cần viết lại thành SQL hoặc InfluxQL phù hợp với schema/table. <sup>[12]</sup>

### 6.2. Dùng EXPLAIN ANALYZE để tìm scan và operator tốn kém

```sql
EXPLAIN ANALYZE
SELECT
  room,
  avg(temp) AS avg_temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
  AND room = 'Kitchen'
GROUP BY room
```

`EXPLAIN` trả logical plan và physical plan mà không chạy query. `EXPLAIN ANALYZE` thực thi query và thêm runtime metrics, output rows và elapsed compute cho từng operator. `EXPLAIN ANALYZE VERBOSE` cung cấp thêm intermediate plan và danh sách file được scan; dùng khi cần tìm vì sao query đọc quá nhiều Parquet file. <sup>[10], [13]</sup>

Khi đọc plan:

- Xem node scan và số file/partition được đọc; quá nhiều file thường báo hiệu time range rộng hoặc file layout phân mảnh.
- Xem projection có chỉ lấy cột cần dùng không.
- Xem filter có được áp dụng sớm trước aggregate/sort không.
- Xem aggregate/sort có tạo lượng row trung gian lớn không.
- So sánh elapsed compute với tổng thời gian client quan sát; phần chênh có thể là queue, network hoặc serialization.

### 6.3. Hiểu query-file-limit của Core

InfluxDB 3 Core mặc định có `query-file-limit = 432`. Với `gen1-duration = 10m`, giới hạn này tương ứng khoảng 72 giờ dữ liệu trong trường hợp lý tưởng; thực tế có thể thấp hơn tùy thời điểm ingest và cách dữ liệu được chia file. Khi query vượt giới hạn, Core trả lỗi thay vì đọc không giới hạn.

Tăng query-file-limit có thể làm query chậm hơn, tăng memory và tạo nhiều object-store GET request; hệ thống có thể OOM. Trước khi tăng giới hạn, thử thu hẹp time range, lọc table/tag, giảm cột, aggregate và dùng dữ liệu downsample. InfluxDB 3 Enterprise có compaction/reorganization để tối ưu query dài hơn trên Parquet engine. <sup>[9]</sup>

### 6.4. Điều chỉnh memory pool và cache

InfluxDB 3 Core/Enterprise dùng DataFusion execution memory pool. Tùy phiên bản, tên option hiện hành là `--exec-mem-pool-size`; trước 3.11 dùng `--exec-mem-pool-bytes`. Mặc định pool là 20% RAM khả dụng. Từ 3.11, giá trị size cần có đơn vị như `8gb` hoặc phần trăm như `20%`; không dùng số trần theo thói quen cấu hình cũ.

Ví dụ giảm memory dành cho query khi host đang chịu memory pressure:

```bash
influxdb3 serve \
  --exec-mem-pool-size=15% \
  --node-id=node0 \
  --object-store=file \
  --data-dir=/var/lib/influxdb3/data
```

Ví dụ chỉ minh họa cách đặt option; trong production phải giữ nguyên các tham số node/object store hiện có và thay cấu hình qua đúng service manager. Giảm pool có thể làm query bị chậm hoặc thất bại sớm hơn; tăng pool có thể lấy mất RAM của OS cache, cache file và tiến trình khác. Điều chỉnh từng bước, theo dõi RSS, swap và query latency sau mỗi thay đổi. <sup>[8], [9], [14]</sup>

## 7. Phân biệt timeout và hủy truy vấn

Timeout có thể phát sinh ở nhiều lớp:

1. **Client deadline:** SDK, dashboard hoặc ứng dụng ngừng chờ sau thời gian cấu hình.
2. **Proxy/load balancer timeout:** kết nối bị đóng trước khi server trả xong response.
3. **Server query timeout:** engine chủ động kết thúc query theo cấu hình server (InfluxDB 1.x có cấu hình này).
4. **Resource/admission rejection:** query bị từ chối vì hết concurrency slot, memory quota hoặc vượt giới hạn file/point; đây không phải timeout thuần túy.

Nếu client báo timeout, không mặc định rằng server đã hủy query. Kiểm tra trạng thái query, log và metrics; nếu query vẫn chạy và chiếm tài nguyên, dùng cơ chế cancel/kill được hỗ trợ bởi generation/client.

### 7.1. InfluxDB 1.x

Thiết lập `query-timeout` trong `[coordinator]` để giới hạn thời gian server cho phép query chạy. Giá trị `0s` nghĩa là không giới hạn; `log-queries-after` giúp ghi log truy vấn vượt ngưỡng. Dùng `SHOW QUERIES` để lấy qid và `KILL QUERY` để dừng query cụ thể. <sup>[1], [2]</sup>

Không đặt server timeout thấp hơn thời gian hợp lệ của báo cáo dài; thay vào đó, tạo query/downsample riêng cho báo cáo nặng và giới hạn query interactive để tránh chiếm hết tài nguyên.

### 7.2. InfluxDB 2.x

Không áp dụng máy móc `query-timeout` của InfluxDB 1.x sang OSS 2.x. OSS 2.x có query concurrency, memory quota và queue size; thời hạn chờ ở SDK/proxy vẫn là một lớp riêng. UI Data Explorer có nút Cancel cho query đang chạy; với ứng dụng, dùng context/deadline của client và xác minh hành vi cancel của client library đang dùng. <sup>[6], [7]</sup>

Nếu client timeout trong khi query còn chạy, giảm request lặp và kiểm tra server load trước khi retry. Retry ngay nhiều lần có thể nhân đôi số query đang chiếm slot.

### 7.3. InfluxDB 3 Core/Enterprise

`query-file-limit` là giới hạn số file query được đọc, không phải timeout. `max-concurrent-queries` là giới hạn admission/concurrency, không phải thời gian chạy của một query. Nếu client/proxy hết deadline, kiểm tra server logs và runtime metrics để biết query có đang tiếp tục hay đã kết thúc; không giả định một HTTP timeout đồng nghĩa engine đã giải phóng tài nguyên. <sup>[9], [11]</sup>

Đặt client deadline theo loại workload: dashboard ngắn cần phản hồi nhanh; báo cáo batch có thể chạy lâu hơn và nên dùng job/queue riêng. Tránh tăng mọi timeout đồng loạt vì điều đó cho phép query lỗi giữ tài nguyên lâu hơn.

## 8. Xử lý nghẽn đồng thời và hàng đợi

Nghẽn concurrency xảy ra khi số query đến lớn hơn số slot engine có thể chạy trong khi vẫn giữ memory/CPU/IO trong giới hạn. Tăng concurrency không phải lúc nào cũng tăng throughput: nếu mỗi query dùng nhiều RAM hoặc đọc nhiều file, nhiều query cùng lúc sẽ làm cache churn, swap và latency tăng.

| Thế hệ | Cơ chế chính | Hành vi mặc định đáng chú ý |
| --- | --- | --- |
| InfluxDB 1.x | `max-concurrent-queries` trong `[coordinator]` | `0` = không giới hạn; vượt ngưỡng trả lỗi max concurrent queries reached |
| InfluxDB 2.x | `query-concurrency` và `query-queue-size` | `0` = không giới hạn; default Flux concurrency đổi từ 10 sang 0 ở release notes |
| InfluxDB 3 Core/Enterprise 3.12+ | `max-concurrent-queries` và admission queue | Có giới hạn hữu hạn mặc định; query vượt giới hạn sẽ chờ slot thay vì cùng chạy ngay |

Trong InfluxDB 3, mặc định query concurrency được tính theo effective parallelism P (giới hạn nhỏ hơn giữa CPU cores và DataFusion threads); tài liệu cấu hình hiện hành nêu công thức `max(50, 4 x P)`. Từ 3.12, query vượt giới hạn được đưa vào queue để chờ slot; nếu cấu hình explicit thấp hơn `max(16, P)`, server ghi startup warning. Giá trị quá thấp có thể serialize phần lớn query; quan sát queue và warning trước khi điều chỉnh. <sup>[7], [9], [11]</sup>

### 8.1. Đọc concurrency limit runtime của InfluxDB 3 Enterprise

API quản trị Enterprise cho phép đọc giới hạn hiện tại:

```bash
curl --request GET \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer $INFLUX_TOKEN"
```

Đặt giới hạn mới bằng PUT:

```bash
curl --request PUT \
  "http://localhost:8181/api/v3/configure/query_concurrency_limit" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"max_concurrent_queries": 32}'
```

Giá trị dưới 16 bị từ chối trừ khi thêm query parameter `force=true`. Gửi DELETE để khôi phục giá trị cấu hình lúc khởi động. Endpoint này chỉ có trên InfluxDB 3 Enterprise; không dùng cho Core. <sup>[15]</sup>

### 8.2. Chọn concurrency theo ngân sách tài nguyên

Đặt concurrency sau khi biết memory trung bình/cao của một query và ngân sách RAM còn lại cho engine, cache, OS và write path. Ví dụ, nếu một query nặng thường dùng 300 MiB và chỉ có 3 GiB dành cho query execution, không nên đặt 32 query đồng thời chỉ vì server có nhiều CPU.

Tăng concurrency từng bước và theo dõi:

- queue wait time và số query đang chờ;
- p95/p99 execution time và end-to-end latency;
- peak RSS, memory pool usage, swap và OOM;
- CPU utilization, disk/object-store latency và cache hit/miss;
- tỷ lệ query bị từ chối hoặc client timeout.

Nếu queue tăng cùng memory pressure, giảm concurrency hoặc giới hạn memory mỗi query. Nếu queue tăng trong khi CPU/RAM còn dư, kiểm tra cấu hình admission, số DataFusion threads và giới hạn license/edition trước khi tăng slot.

## 9. Ma trận triệu chứng và hướng xử lý

| Triệu chứng/lỗi | Nguyên nhân thường gặp | Hành động đầu tiên |
| --- | --- | --- |
| Query chậm dù chạy một mình | Time range rộng, filter muộn, scan nhiều series/file | Thu hẹp time range, field và tag filter; chạy EXPLAIN ANALYZE |
| Chậm chỉ khi có nhiều người dùng | Queue, concurrency hoặc memory contention | Đo queue duration, số query active, memory/query; đặt admission limit |
| InfluxQL báo query timeout reached | Vượt `query-timeout` ở v1 | Xem SHOW QUERIES/log; tối ưu query hoặc đặt timeout theo workload |
| InfluxQL báo max concurrent queries reached | Đã dùng hết slot v1 | Xem query đang chạy; hủy query bất thường hoặc điều chỉnh concurrency có kiểm soát |
| Flux query dùng RAM lớn | Pipeline mất pushdown, join/pivot/map, window quá nhỏ | Đưa range/filter lên đầu, bỏ phép biến đổi nặng, dùng profiler |
| Flux query bị từ chối do memory | Vượt per-query hoặc total memory quota | Kiểm tra query-memory-bytes, query-max-memory-bytes và concurrency |
| Flux queue tăng liên tục | Concurrency thấp hoặc queue size không phù hợp | Đo queue/execute duration; giảm workload hoặc tăng slot sau khi xác minh RAM |
| InfluxDB 3 Core query vượt file limit | Đọc quá nhiều Parquet file hoặc time range dài | Thu hẹp time range/filter; kiểm tra EXPLAIN; không tăng file limit ngay |
| InfluxDB 3 Core OOM khi tăng file limit | Nhiều file và object-store GET làm tăng memory/IO | Khôi phục giới hạn an toàn, chia query thành cửa sổ nhỏ hơn |
| InfluxDB 3 memory pool exhausted | Query/aggregate vượt execution pool | Xem memory pool, file cache và query concurrency; điều chỉnh từng ngân sách |
| Query chờ queue ở InfluxDB 3.12+ | Đã chạm max-concurrent-queries; query chờ slot | Đo queue duration/depth và số query active; không nhầm với timeout |
| HTTP 429 khi query ở InfluxDB 3 Enterprise upgraded engine | File access cache budget exhausted; từ 3.12.1 có thể trả 429 nếu lỗi xảy ra trước row đầu tiên | Đọc response body; kiểm tra file-cache-size và tổng ngân sách memory; không coi đây là queue admission |
| Client timeout nhưng CPU server vẫn cao | Query có thể tiếp tục sau khi caller hết deadline | Kiểm tra server-side query state/log; tránh retry dồn dập |
| Query trả ít dòng nhưng chạy lâu | Nhiều dữ liệu trung gian phải scan/aggregate | Đọc physical plan và số file/series scanned; thêm filter/projection sớm |

Không gộp mọi HTTP 429 thành query concurrency: InfluxDB 3 cũng dùng 429 cho một số điều kiện write backpressure. Đọc response body và endpoint trước khi chọn hướng xử lý.

## 10. Runbook xử lý một sự cố đang diễn ra

1. **Xác định phạm vi:** một query, một dashboard, một database hay toàn instance; ghi version/edition và ngôn ngữ query.
2. **Giữ bằng chứng:** lưu query text đã redaction, time range, parameters, request ID, client/proxy deadline và timestamp lỗi.
3. **Kiểm tra tải:** CPU, RAM, swap, disk, object store, query active/queue và số client đồng thời.
4. **Tái hiện nhỏ:** chạy cùng query trên khoảng thời gian ngắn hơn và ít cột hơn; so sánh với query gốc.
5. **Đo execution plan:** InfluxQL dùng EXPLAIN ANALYZE; Flux dùng profiler; SQL/InfluxQL 3 dùng EXPLAIN ANALYZE.
6. **Giảm tải an toàn:** tạm dừng job/report không thiết yếu, giới hạn client concurrency hoặc hủy query đã xác định là bất thường bằng cơ chế phù hợp.
7. **Sửa nguyên nhân:** pushdown/filter, time range, group cardinality, projection, downsampling, memory budget hoặc admission limit.
8. **Xác minh:** chạy lại cùng workload, so sánh p50/p95/p99, memory peak, queue và số hàng kết quả; bảo đảm dữ liệu trả về không đổi ngoài dự kiến.
9. **Theo dõi sau sự cố:** giữ alert và log đủ lâu để xác nhận không tái diễn; ghi lại cấu hình đã thay và giá trị rollback.

Không restart database như phản xạ đầu tiên. Restart có thể xóa dấu vết query đang chạy, làm cache lạnh và không sửa nguyên nhân gốc.

## 11. Phòng ngừa tái diễn

### 11.1. Chuẩn hóa query cho dashboard và ứng dụng

- Bắt buộc có time range hữu hạn cho query interactive; tránh query toàn lịch sử từ dashboard.
- Chỉ chọn field/cột cần thiết; tránh trả payload lớn rồi mới lọc ở client.
- Dùng tag/column filter có chọn lọc và group theo chiều phân tích có cardinality kiểm soát.
- Chuẩn hóa interval aggregate theo mục đích biểu đồ; không tạo hàng nghìn bucket vô ích.
- Dùng downsampling/continuous aggregation/task cho báo cáo dài hạn.
- Đặt client deadline và retry policy có backoff; không retry query nặng ngay lập tức sau timeout.
- Tách dashboard interactive khỏi batch report hoặc job phân tích nặng nếu chúng tranh cùng tài nguyên.

### 11.2. Thiết lập giới hạn theo workload

Đặt query concurrency, queue size, per-query memory và total query memory dựa trên số đo thực tế. Một queue hữu hạn giúp tạo backpressure có kiểm soát; queue vô hạn có thể làm request tích tụ và tăng latency cho tất cả người dùng.

Không sao chép nguyên giá trị cấu hình từ máy khác. Cùng một query có thể dùng memory khác nhau tùy cardinality, cache, file layout, time range, engine version và số query chạy cùng lúc. Ghi lại baseline trước/sau mỗi thay đổi.

### 11.3. Theo dõi chỉ số và cảnh báo

| Chỉ số | Cảnh báo khi | Ý nghĩa |
| --- | --- | --- |
| Query p95/p99 latency | Vượt SLO liên tục | Query hoặc queue đang chậm |
| Queue duration/depth | Tăng liên tục, không tự giảm | Admission limit hoặc năng lực xử lý bị nghẽn |
| Query active count | Chạm concurrency limit trong thời gian dài | Thiếu slot hoặc query giữ slot quá lâu |
| Query memory/peak RSS | Gần ngân sách hoặc tăng nhanh | Rủi ro OOM/swap |
| OOM kill/restart | Có sự kiện mới | Host/container đã hết memory khả dụng |
| Query error/timeout rate | Tăng so với baseline | Query plan, quota, deadline hoặc backend có vấn đề |
| Parquet files/scan bytes | Tăng mạnh cho cùng loại query | File layout hoặc time range/filter chưa phù hợp |
| CPU, disk, object-store latency | Bão hòa cùng query latency | Bottleneck tài nguyên phía dưới |

Không alert chỉ vì một query đơn lẻ chạy lâu. Dùng thời gian duy trì điều kiện, ngưỡng theo baseline và phân nhóm theo query class/endpoint; redaction query text nếu log có thông tin nhạy cảm.

### 11.4. Đánh giá thay đổi bằng cùng một phép thử

Mỗi lần sửa query hoặc cấu hình, dùng cùng dataset, time range, filter, số client đồng thời và điều kiện cache. So sánh:

- thời gian queue, planning và execution;
- số series/point/file/byte được scan;
- số row trả về và kích thước response;
- peak memory, CPU, disk/object-store I/O;
- tỷ lệ timeout, query rejected và retry.

Nếu latency giảm nhưng số row trả về thay đổi, xác minh lại logic query trước khi kết luận tối ưu thành công.

## 12. Checklist xử lý và bàn giao

- [ ] Xác nhận InfluxDB generation, edition, patch version và query language.
- [ ] Ghi query text đã redaction, time range, parameters, client deadline và request ID.
- [ ] Phân biệt queue wait, planning, execution và response/network time.
- [ ] Kiểm tra query đang chạy, log, CPU/RAM/swap, disk và object-store latency.
- [ ] Dùng công cụ đúng generation: InfluxQL EXPLAIN ANALYZE, Flux profiler hoặc SQL EXPLAIN ANALYZE.
- [ ] Thu hẹp time range, filter sớm, giảm field/column, group và response size.
- [ ] Kiểm tra memory quota, query-file-limit, query concurrency và queue size theo đúng version.
- [ ] Phân biệt timeout ở client/proxy/server và xác minh query đã được cancel hay chưa.
- [ ] Không retry dồn dập khi query cũ có thể vẫn đang chạy.
- [ ] Thay đổi một tham số mỗi lần, ghi giá trị cũ/mới và chuẩn bị rollback.
- [ ] Xác minh tính đúng của kết quả sau tối ưu, không chỉ so sánh latency.
- [ ] Ghi lại nguyên nhân gốc, biện pháp, baseline và alert ngăn tái diễn.

### Tài liệu tham khảo chính thức

1. [InfluxDB OSS v1 — Query management](https://docs.influxdata.com/influxdb/v1/troubleshooting/query_management/): SHOW QUERIES, KILL QUERY, timeout, slow-query logging và concurrency.
2. [InfluxDB OSS v1 — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): coordinator query limits, timeout và select limits.
3. [InfluxDB OSS v1 — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/): EXPLAIN ANALYZE, iterator và cursor statistics.
4. [InfluxDB OSS v1 — Explore data](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): GROUP BY tags, time intervals và fill.
5. [InfluxDB OSS v2 — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/): pushdowns, heavy functions, time range và profiler.
6. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): query memory, concurrency và queue settings.
7. [InfluxDB OSS v2 — Release notes](https://docs.influxdata.com/influxdb/v2/reference/release-notes/influxdb/): thay đổi default Flux query concurrency và queue configuration.
8. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/): execution memory pool, cache, CPU và query bottlenecks.
9. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): query-file-limit, memory pool và max-concurrent-queries.
10. [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/): logical/physical plan và runtime metrics.
11. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): execution memory, file cache và query concurrency.
12. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL support, Flux limitation và query range.
13. [InfluxDB 3 Core — GROUP BY](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/): time windows và grouping.
14. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): query, memory và CPU bottlenecks.
15. [InfluxDB 3 Enterprise — Query concurrency limit API](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/): read, update và reset runtime concurrency limit.

**Ghi nhớ:** Xử lý query chậm cần đo đúng giai đoạn trước khi tăng giới hạn. Tối ưu query và giảm lượng dữ liệu phải scan trước; sau đó mới đặt memory, timeout, concurrency và queue theo năng lực thực tế. Mỗi thế hệ InfluxDB có công cụ và mặc định riêng, vì vậy luôn xác nhận version/edition trước khi áp dụng lệnh hoặc cấu hình.
