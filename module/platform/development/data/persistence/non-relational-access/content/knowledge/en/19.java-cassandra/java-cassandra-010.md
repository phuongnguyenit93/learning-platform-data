# Nhận diện truy vấn tốn nhiều phân vùng và thiết kế lại cách truy cập

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Giải thích **partition key**, **clustering key**, coordinator và replica trong Cassandra, từ đó phân biệt một query tìm đúng partition với một query phải thăm dò nhiều partition.
- Phát hiện mẫu **multi-partition fan-out**, token/range scan, partition quá rộng, hot partition, tombstone-heavy read và các cách sử dụng `ALLOW FILTERING` dễ gây chi phí cao.
- Đọc mẫu CQL, mô hình primary key, log/tracing và metric để dự đoán chi phí truy vấn trước khi tối ưu Java.
- Thiết kế bảng Cassandra **theo query pattern**: thay đổi partition key, time bucket, shard/bucket, bảng đọc chuyên dụng và giới hạn cửa sổ thời gian.
- Viết Java bằng **Apache Cassandra Java Driver 4** với prepared statement, paging có giới hạn, deadline, bounded fan-out, sort/merge và cơ chế trả kết quả từng phần rõ ràng.
- Hiểu tại sao `LIMIT`, `fetch size`, `paging state`, `IN` hay tăng consistency level **không tự biến** một truy vấn quét rộng thành truy vấn rẻ.
- Lập kế hoạch di trú từ bảng cũ sang read model mới, xử lý late event, version, TTL/tombstone và kiểm thử dựa trên dataset có độ lệch phân phối.

## 1. Bối cảnh: một API đơn giản có thể đánh thức cả cluster

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Chương **Java và Cassandra** quan tâm đến việc hiện thực những mẫu đọc/ghi phù hợp với mô hình phân tán của Cassandra.

Một hệ thống giám sát thiết bị lưu telemetry:

~~~text
tenantId      = factory-a
deviceId      = pump-07
observedAt    = 2026-11-29T08:30:00Z
temperatureC  = 41.7
eventId       = 550e8400-e29b-41d4-a716-446655440000
~~~

Yêu cầu API:

> Cho tôi **50 bản ghi nhiệt độ mới nhất** của thiết bị `pump-07` trong nhà máy `factory-a`.

Lập trình viên có thể nghĩ rằng:

~~~sql
SELECT *
FROM telemetry
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
ORDER BY observed_at DESC
LIMIT 50;
~~~

là truy vấn nhỏ vì chỉ trả 50 row. Nhưng **chi phí không do số row trả về quyết định một mình**. Nếu partition key không được ràng buộc hoặc các bản ghi phân bố vào quá nhiều partition, Cassandra có thể phải xét nhiều vùng dữ liệu, nhiều node hoặc nhiều tombstone trước khi tìm đủ 50 kết quả.

Một query có `LIMIT 50` nhưng cần thăm hàng nghìn partition **khác hẳn** một query lấy 50 row đầu từ một partition đã biết.

### 1.1. Hai loại chi phí cần quan sát

| Loại chi phí | Ví dụ | Tại sao nguy hiểm |
| --- | --- | --- |
| **Nhiều partition** | Query phân tán qua 90 ngày, nhiều shard, nhiều thiết bị | Nhiều request/replica, fan-out, điều phối và merge |
| **Một partition quá lớn** | Một thiết bị ghi 1.000 sự kiện/giây vào cùng partition cả ngày | Partition rộng/hot, SSTable/tombstone scan, memory và latency |

Thiết kế chỉ giảm số partition mà không kiểm soát **kích thước và độ nóng của mỗi partition** cũng có thể thất bại. Ngược lại, chia quá nhỏ khiến một trang kết quả phải đi qua quá nhiều partition.

### 1.2. Kết quả học tập cụ thể

Cuối bài, ta sẽ thay một thiết kế “lấy tất cả rồi lọc/sort ở Java” bằng:

~~~text
API: GET /tenants/me/devices/pump-07/readings?from=...&to=...
           |
           v
Java: xác thực tenant + giới hạn cửa sổ
           |
           v
Tính danh sách bucket_day hữu hạn (ví dụ tối đa 7 ngày)
           |
           v
Query từng partition (tenant, device, day) bằng prepared CQL
           |
           v
Giới hạn row, page size, số query đồng thời và deadline
           |
           v
Tạo response + cursor/hasMore có semantics rõ
~~~

## 2. Cassandra định tuyến dữ liệu theo partition như thế nào?

### 2.1. Partition key xác định nơi dữ liệu được đặt

Xét bảng:

~~~sql
CREATE TABLE readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    quality text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Giải thích:

- **Partition key:** `(tenant_id, device_id, bucket_day)` là bộ giá trị xác định partition.
- **Clustering columns:** `(observed_at, event_id)` sắp các row **bên trong partition** theo thứ tự đã định nghĩa.
- **Regular columns:** `temperature_c`, `quality` là payload.
- `event_id` tránh hai sự kiện cùng `observed_at` bị đè lên nhau do trùng toàn bộ primary key; nó còn tạo tie-breaker ổn định trong partition.

~~~text
Partition (factory-a, pump-07, 2026-11-29):
  08:30:02  event-3   41.7
  08:30:01  event-2   41.6
  08:30:00  event-1   41.5

Partition (factory-a, pump-07, 2026-11-28):
  23:59:59  event-9   40.8
  23:59:58  event-8   40.7
~~~

Trong cluster, một partition có **token** từ partition key. Cơ chế phân phối token và replication strategy chọn các replica chịu trách nhiệm. Driver hỗ trợ **token-aware routing** khi biết đầy đủ partition key và metadata phù hợp.

### 2.2. Query đúng partition

~~~sql
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
  AND bucket_day = '2026-11-29'
LIMIT 50;
~~~

Query có đầy đủ partition key, nên Cassandra có thể xác định token/replica tương ứng. Với clustering order đã khai báo, nó trả các row mới hơn trước **trong partition đó**.

Tất nhiên một partition cũng có thể quá lớn hoặc chứa rất nhiều tombstone. **Đúng partition là điều kiện cần cho một truy vấn trực tuyến rẻ, chưa phải bảo đảm độ trễ tốt trong mọi hoàn cảnh.**

### 2.3. Query thiếu một phần partition key

~~~sql
-- Sai mẫu truy vấn đối với bảng trên:
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
LIMIT 50;
~~~

`bucket_day` là **thành phần của partition key**. Query không thể đơn giản “bỏ qua” trường này rồi vẫn thực hiện một index seek đến một partition. Với schema trên, CQL có thể từ chối truy vấn thiếu điều kiện partition key; thêm `ALLOW FILTERING` không biến bài toán thành truy vấn một partition.

Trong Cassandra, một composite partition key **không giống prefix index trong RDBMS** để query trên một vài thành phần mà vẫn tự động truy cập hiệu quả tất cả partition liên quan.

### 2.4. Clustering key không thay partition key

~~~sql
-- Có thời gian, nhưng không đủ để tìm đúng partition:
SELECT *
FROM readings_by_device_day
WHERE observed_at >= '2026-11-29T08:00:00Z';
~~~

`observed_at` là clustering key, chỉ hữu ích **sau khi đã chọn partition**. Nó không phải một global index để tìm mọi thiết bị trong cluster theo thời gian.

Nếu API cần “50 event mới nhất **toàn nhà máy**”, cần một **bảng theo query pattern khác**, search engine hoặc read model đã tổng hợp. Đừng dùng bảng `readings_by_device_day` và kỳ vọng Cassandra tự JOIN/sort toàn bộ partition như một RDBMS.

### 2.5. Một query đụng bao nhiêu node?

Không nên khẳng định:

> Một partition luôn chỉ truy cập đúng một node.

Cassandra lưu **bản sao** của partition theo replication factor, và số replica được coordinator hỏi/nhận phản hồi phụ thuộc read consistency level, topology và tình trạng cluster.

Điều cần phân biệt:

- **Một logical partition:** tập row có cùng partition key.
- **Các replica của partition đó:** nhiều bản sao được đặt trên các node.
- **Fan-out nhiều partition:** query hoặc ứng dụng phải tìm nhiều partition key khác nhau.

Một truy vấn single-partition ở `LOCAL_QUORUM` vẫn có thể liên hệ nhiều replica, nhưng không cần quét mọi partition của tenant để biết row nào thuộc key đang hỏi.

## 3. Những mẫu query cảnh báo chi phí phân vùng cao

### 3.1. Ma trận nhận diện từ CQL

| Mẫu query | Dấu hiệu | Phân tích |
| --- | --- | --- |
| Equality trên **toàn bộ partition key** | `tenant_id=? AND device_id=? AND bucket_day=?` | Có thể định tuyến một partition |
| Range trên clustering key sau full partition key | `... AND observed_at>=? AND observed_at<?` | Thường tốt nếu phạm vi trong partition có cận |
| Bỏ thiếu thành phần partition key | Không có `bucket_day` | Không thể single-partition seek như mong muốn |
| Query chỉ theo non-key | `WHERE quality='BAD'` | Cần index/read table khác hoặc filtering tốn kém |
| `IN` chứa nhiều partition keys | `device_id IN (...)` trong mẫu được CQL hỗ trợ | Fan-out logic; không miễn phí vì là một statement |
| Nhiều bucket với một query cho mỗi bucket | App gọi 365 ngày liên tiếp | 365 partition visits; cần giới hạn cửa sổ |
| `token(...)` range scan | Đọc theo token range | Phù hợp batch/ETL có kiểm soát, không phải API top-N tương tác |
| `ALLOW FILTERING` | Planner có thể phải lọc sau khi đọc dữ liệu | Cảnh báo scan, không phải công tắc tối ưu |
| `LIMIT 20` nhưng không có partition predicate | Kết quả nhỏ mà scan lớn | LIMIT chỉ giới hạn kết quả, không định tuyến |
| `SELECT *` trên row/collection lớn | Payload lớn dù ít row | Cần projection và giới hạn result size |

**Quan trọng:** có một số phiên bản Cassandra/index như SAI và những kiểu query chuyên biệt có thể tìm theo non-partition fields hiệu quả hơn. Nhưng sự có mặt của một index **không tự bảo đảm** sort toàn cục, group-by hay đọc ít partition. Phải kiểm tra phiên bản, query plan/metrics và dữ liệu thực.

### 3.2. Ví dụ anti-pattern: phân trang bằng scan

Giả sử nhà phát triển viết:

~~~sql
SELECT tenant_id, device_id, observed_at, temperature_c
FROM readings_by_device_day
WHERE quality = 'BAD'
ALLOW FILTERING;
~~~

Cassandra không có đủ thông tin từ query để tìm một partition. Với trường `quality` chưa có index phù hợp, server có thể phải quét và lọc một lượng lớn dữ liệu.

Thêm:

~~~sql
LIMIT 20
~~~

chỉ nói “tối đa 20 row phù hợp được trả”, **không nói rằng chỉ 20 row/partition đã bị kiểm tra**. Nếu sự kiện `BAD` rất hiếm, có thể phải xét rất nhiều dữ liệu trước khi thấy đủ 20.

### 3.3. `ALLOW FILTERING` không phải giải pháp kiến trúc

Câu lệnh:

~~~sql
SELECT *
FROM readings_by_device_day
WHERE quality = 'BAD'
ALLOW FILTERING;
~~~

có thể được dùng trong thử nghiệm với dataset nhỏ, nhưng thường không thích hợp cho endpoint có SLO nghiêm ngặt và dữ liệu phát triển liên tục.

Các câu hỏi bắt buộc trước khi dùng:

1. Query có biết partition key không?
2. Có index chuyên dụng nào tương thích predicate không?
3. Dữ liệu cần xét để trả một kết quả là bao nhiêu?
4. Tần suất gọi và concurrency ra sao?
5. Dữ liệu lớn/giai đoạn sau migration có làm chi phí tăng đột ngột không?
6. Có thể tạo **bảng theo nhu cầu đọc** thay thế không?

Trường hợp lọc sau trên một **partition nhỏ đã biết** có thể chấp nhận trong một số bài toán giới hạn; không biến cảnh báo thành quy tắc “cấm mọi ALLOW FILTERING” nhưng cũng không dùng nó che vấn đề modeling.

### 3.4. `IN` trên partition key vẫn tạo fan-out

Giả sử ta có bảng:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    last_seen_at timestamp,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Một giao diện hiển thị 500 thiết bị có thể lấy chi tiết bằng nhiều query key:

~~~text
GET state(factory-a, pump-001)
GET state(factory-a, pump-002)
...
GET state(factory-a, pump-500)
~~~

Đây vẫn là **500 logical partitions**, dù Java gói qua một API method, dùng pipeline hay tạo một query dạng `IN` khi CQL hỗ trợ. Với composite key, cú pháp `IN` còn phụ thuộc vị trí thành phần key và phiên bản CQL; không giả định có thể truyền danh sách tuple tùy ý rồi bỏ qua routing.

Tối ưu nên bắt đầu từ việc **UI có thực sự cần 500 entity không**, có read model theo nhóm/site hay không, batch size bao nhiêu và giới hạn fan-out thế nào.

### 3.5. Một partition quá rộng cũng là anti-pattern

~~~sql
CREATE TABLE all_events_by_device (
    tenant_id text,
    device_id text,
    observed_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, device_id), observed_at, event_id)
);
~~~

Một thiết bị sản sinh telemetry liên tục **nhiều năm** khiến một partition tăng không giới hạn. Khi một device là “hot key”, tải ghi/đọc tập trung vào cùng tập replica. Cluster có thêm node không tự chia **một partition key đơn lẻ** thành nhiều token khác nhau.

Giải pháp thường gặp là **time bucketing**, và khi một bucket vẫn quá nóng thì thêm **deterministic sharding/bucketing** có chủ đích.

## 4. Quan sát bằng dữ liệu và chỉ số thay vì đoán

### 4.1. Viết “thẻ query pattern” cho từng endpoint

Trước khi sửa code, ghi:

~~~text
Tên: telemetry.latestByDevice
Caller: REST GET /devices/{id}/readings
Tenant: từ principal đã xác thực
Filter: tenantId, deviceId, [from,to)
Sort: observedAt DESC, eventId ASC
Limit: 50 (max 100)
SLO: mục tiêu p95 được đội vận hành định nghĩa
Dataset: 1 triệu thiết bị, traffic lệch mạnh theo thiết bị
Fan-out hiện tại: 1..365 day partitions
Authority: Cassandra readings table
Cache: có/không; độ mới cho phép
Kết quả khi một bucket lỗi: fail toàn request hoặc partial theo contract
~~~

Sau đó mới quyết định index, bucket size và giới hạn API. Không thể tối ưu một endpoint nếu không biết **phân bố kích thước và tần suất truy cập của partition**.

### 4.2. Dấu hiệu trên ứng dụng Java

Các metric và log cần có:

| Metric/thuộc tính | Dùng để trả lời |
| --- | --- |
| `partition_keys_per_request` | Một request hỏi bao nhiêu partition? |
| `days_or_buckets_per_request` | Cửa sổ thời gian rộng đến đâu? |
| `rows_returned_per_partition` | Mỗi partition đóng góp bao nhiêu row? |
| `partition_read_latency` p50/p95/p99 | Có tail latency do một bucket không? |
| `fanout_inflight_requests` | Có gây overload vì truy vấn song song không? |
| `driver_request_timeout_total` | Tần suất read timeout tăng không? |
| `driver_retry_count` | Driver đã retry bao nhiêu trước khi app retry? |
| `api_deadline_exceeded_total` | Deadline tổng bị vượt bao nhiêu? |
| `request_payload_bytes` | Ít row nhưng payload quá lớn không? |
| `partial_result_total` | Có trả thiếu dữ liệu và client biết không? |

Không dùng raw `tenantId`, `deviceId` hay partition key làm metric label có cardinality cao. Có thể dùng correlation ID trong trace/log nội bộ theo chính sách lưu giữ và bảo mật.

### 4.3. Truy vết CQL có chọn lọc

Trong `cqlsh` ở môi trường kiểm thử:

~~~text
TRACING ON;
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id='factory-a'
  AND device_id='pump-07'
  AND bucket_day='2026-11-29'
LIMIT 20;
TRACING OFF;
~~~

CQL tracing có thể cho biết coordinator, các bước tìm dữ liệu và trao đổi với replica. Nhưng tracing có overhead; **không bật đại trà trên production traffic** chỉ để “xem query nhanh hay chậm”.

Một Cassandra query không có `EXPLAIN` phổ quát giống MongoDB `explain("executionStats")` cho mọi mẫu CQL. Khi làm việc với Cassandra, kết hợp **schema, trace, driver metrics và node metrics** để phân tích phạm vi/chi phí.

### 4.4. Các phép đo phía node

Tùy phiên bản và deployment, có thể dùng công cụ/chỉ số như:

- `nodetool tablestats`: thống kê table, partition estimates, SSTables, read/write và các thông tin storage.
- `nodetool tablehistograms`: thống kê phân bố latency, partition/cell size theo khả năng phiên bản.
- Hệ metric Cassandra/JMX/Prometheus: read latency, SSTables-per-read, tombstone scanned, pending compactions, dropped messages và threadpool backlog.
- `system.size_estimates` hoặc metadata phân vùng phù hợp khi hệ hỗ trợ: **ước lượng**, không phải danh sách kích thước chính xác từng partition.
- Slow query logging/trace sampling khi có cấu hình và quyền vận hành.

Đừng tuyên bố “bảng có 10 triệu rows nên truy vấn chậm” nếu 10 triệu rows nằm ở nhiều partition nhỏ và API chỉ đọc đúng một partition. Ngược lại, bảng 100.000 rows có **một partition cực rộng** vẫn có thể gây vấn đề.

### 4.5. Công thức ước lượng rủi ro partition

Với workload ghi:

\[
\text{rows/partition} \approx
\text{events/second per entity}
\times \text{bucket seconds}
\div \text{number of shards}
\]

Và:

\[
\text{logical payload bytes} \approx
\text{rows/partition} \times
\text{average row payload bytes}
\]

Ví dụ một thiết bị ghi **1.000 events/giây**, mỗi event có khoảng **300 byte payload**:

| Thiết kế | Số row trên partition (ước tính) | Payload thuần, chưa gồm overhead |
| --- | ---: | ---: |
| Một partition/ngày, không shard | 86.400.000 | ~25,9 GB |
| Một partition/giờ, không shard | 3.600.000 | ~1,08 GB |
| Một partition/10 phút, không shard | 600.000 | ~180 MB |
| Một partition/10 phút, 8 shard | ~75.000 | ~22,5 MB |

Đây là **phép ước lượng hướng thiết kế**, không phải kích thước on-disk thực. Storage overhead, compression, tombstone, SSTable fragmentation, kiểu dữ liệu và distribution khiến kết quả thật khác. Đồng thời, 8 shard khiến query “50 event mới nhất” phải **đụng tối đa 8 partition cho cùng bucket**, trừ khi biết trước shard chứa dữ liệu cần đọc.

Không có một kích thước partition tối ưu cố định cho mọi Cassandra version, phần cứng và SLO. Phải đo với telemetry thật.

## 5. Quy trình thiết kế lại cách truy cập (*query-first modeling*)

### 5.1. Bước 1: phân biệt đường đọc

Một hệ telemetry thường có:

1. **Point lookup:** lấy một reading theo `eventId`.
2. **Latest by device:** 50 reading mới nhất của một device.
3. **Range by device:** tất cả readings của một device trong 15 phút.
4. **Alert by site:** thiết bị trong `site-2` có cảnh báo chưa xử lý.
5. **Daily aggregation:** count, min/max/average nhiệt độ theo site/ngày.
6. **Ad-hoc investigation:** tìm bất kỳ field bất kỳ xuyên nhiều tháng.

Một bảng duy nhất hiếm khi phục vụ tốt cả sáu đường đọc. Cassandra khuyến khích **bảng theo query**, có thể nhân bản dữ liệu có kiểm soát và chấp nhận chi phí write amplification.

### 5.2. Bước 2: xác định phạm vi khóa truy cập

| Query | Partition key ứng viên | Clustering |
| --- | --- | --- |
| Đọc reading theo event ID | `(tenant_id, event_id)` | Không cần clustering nếu một row |
| Latest/range của thiết bị theo ngày | `(tenant_id, device_id, bucket_day)` | `observed_at DESC, event_id` |
| Cảnh báo theo site và trạng thái | `(tenant_id, site_id, status, bucket_day)` | `triggered_at DESC, alert_id` |
| Kết quả tổng hợp theo site/ngày | `(tenant_id, site_id, bucket_day)` | Metric/device ID tùy query |
| Truy vấn ad-hoc nhiều field | Index/Search/analytics thích hợp | Không cố ép mọi thứ vào partition key |

Một partition key có quá nhiều cột **không tự là tốt**; nó phải xuất phát từ những trường **luôn được biết** ở thời điểm query. Nếu query không có `bucket_day`, ứng dụng phải tính được danh sách bucket hợp lệ từ khoảng thời gian yêu cầu.

### 5.3. Bước 3: đặt giới hạn truy cập trong API contract

Ví dụ:

~~~text
maxLookbackDays = 7
maxPageSize = 100
maxDistinctDevices = 20
maxBucketsPerRequest = 8
maxConcurrentPartitionReads = 4 per request
requestDeadline = theo ngân sách latency của API
~~~

Các con số trên chỉ là **ví dụ thiết kế**. Với một dịch vụ đọc dữ liệu cả năm, thay vì cho phép một request HTTP fan-out 365 ngày, có thể cung cấp **export job bất đồng bộ** và checkpoint có thể tiếp tục.

### 5.4. Bước 4: đo lại trên dữ liệu lệch phân phối

Dataset test cần ít nhất:

- Thiết bị hầu như không hoạt động.
- Thiết bị bình thường, ghi vài events/phút.
- Thiết bị “nóng” ghi hàng trăm hoặc hàng nghìn events/giây.
- Tenant lớn nhiều hơn tenant trung bình vài bậc độ lớn.
- Có nhiều tombstone/TTL và late events.
- Có replica lag hoặc read timeout trong môi trường test phân tán.

Đừng chỉ seed 1.000 rows phân bố đều rồi kết luận thiết kế dùng tốt khi một tenant có 80% traffic.

## 6. Thiết kế time bucket để giới hạn partition

### 6.1. Một bucket theo ngày

DDL:

~~~sql
CREATE TABLE readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    quality text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Insert:

~~~sql
INSERT INTO readings_by_device_day (
    tenant_id, device_id, bucket_day,
    observed_at, event_id, temperature_c, quality
)
VALUES (
    'factory-a', 'pump-07', '2026-11-29',
    '2026-11-29T08:30:00Z',
    550e8400-e29b-41d4-a716-446655440000,
    41.7, 'OK'
);
~~~

Một device–ngày ứng với một partition. Do `observed_at DESC`, các reading mới nhất trong ngày ở đầu thứ tự clustering; `event_id ASC` giải quyết trường hợp nhiều event cùng timestamp.

### 6.2. Query theo khoảng thời gian trong một partition

~~~sql
SELECT observed_at, event_id, temperature_c, quality
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
  AND bucket_day = '2026-11-29'
  AND observed_at >= '2026-11-29T08:00:00Z'
  AND observed_at < '2026-11-29T09:00:00Z'
LIMIT 100;
~~~

Predicate:

- Định vị một partition nhờ `(tenant_id, device_id, bucket_day)`.
- Giới hạn clustering range trong chính partition đó.
- Trả nhiều nhất 100 rows theo clustering order.

Chú ý đây là **nửa khoảng** `[from, until)`. Khi chia khoảng thành các bucket liền nhau, dùng biên loại trừ giúp hạn chế double count ở ranh giới.

### 6.3. Query một tuần là danh sách bucket có cận

~~~text
from = 2026-11-23T00:00:00Z
to   = 2026-11-30T00:00:00Z

7 ngày: 2026-11-23 ... 2026-11-29
=> 7 partition keys cho một device
~~~

Ứng dụng Java tự tính bucket days từ khoảng thời gian, giới hạn tối đa 7 hoặc 8 bucket. Nếu client yêu cầu 5 năm, API không im lặng tạo 1.826 query song song.

### 6.4. Tại sao bucket phải được tính nhất quán?

Với event:

~~~text
observedAt = 2026-11-29T23:59:59.900Z
~~~

Nếu writer tính ngày theo timezone địa phương còn reader tính ngày theo UTC, một event có thể nằm ở `bucket_day` khác dự đoán. Quy định:

- Chuẩn hóa timestamp và bucket theo **UTC** hoặc một timezone doanh nghiệp đã xác định rõ.
- Chọn bucket từ **event time** hay **ingest time** theo contract; đừng trộn hai loại.
- Khi event đến muộn, writer vẫn ghi đúng bucket của event time (nếu mô hình chọn event time).
- Khi đã đổi quy tắc bucket, cần data migration/read fallback có thời hạn.

### 6.5. Bucket ngày không đủ cho một thiết bị cực nóng

Với 1.000 events/giây, bucket ngày tạo partition cực rộng. Có thể đổi thành bucket giờ hoặc 10 phút:

~~~text
partition key = (tenant_id, device_id, bucket_start_utc)
~~~

`bucket_start_utc` là mốc cố định, ví dụ `2026-11-29T08:20:00Z` cho bucket 10 phút. Nó là **thành phần định danh partition**, không được tính khác nhau ở Java producer và consumer.

Đổi từ bucket ngày sang bucket 10 phút làm:

- Partition nhỏ hơn và ít nguy cơ hot partition.
- Số partition cần query trong cùng một khoảng thời gian **tăng**.
- Cursor và migration phức tạp hơn.

Không chọn bucket nhỏ nhất một cách máy móc. Chọn theo **tốc độ ghi, độ rộng query thường gặp, kích thước partition và fan-out chấp nhận được**.

### 6.6. Phân biệt data TTL với retention bucket

Nếu giữ readings 90 ngày, có thể dùng TTL tại insert/update theo chính sách:

~~~sql
INSERT INTO readings_by_device_day (
    tenant_id, device_id, bucket_day,
    observed_at, event_id, temperature_c, quality
)
VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

TTL theo **lần ghi** có thể khiến late event tồn tại lâu hơn dự kiến nếu ứng dụng luôn đặt TTL 90 ngày từ lúc ingest. Muốn giữ theo `observed_at` cần tính TTL còn lại theo policy và xử lý sự kiện quá cũ, tránh TTL không hợp lệ hoặc tạo dữ liệu quá retention.

TTL tạo expired cells/tombstones; nhiều xóa/truy vấn dài có thể làm read amplification tăng. Với telemetry, hãy xét compaction strategy phù hợp, retention, repair và late-arriving data trước khi quyết định.

## 7. Thiết kế bảng đọc chuyên dụng thay vì fan-out trạng thái

### 7.1. API “đơn hàng PAID mới nhất” là query khác

Giả sử Cassandra có:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    created_at timestamp,
    total_amount_minor bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Để liệt kê **20 đơn PAID mới nhất của một tenant**, query:

~~~sql
SELECT *
FROM orders_by_id
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
ALLOW FILTERING;
~~~

không tương đương với một index seek hiệu quả theo status/time. Primary key `(tenant_id, order_id)` phục vụ **lookup theo ID**, không phục vụ liệt kê theo status.

### 7.2. Read table theo query pattern

~~~sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id text,
    status text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total_amount_minor bigint,
    version bigint,
    PRIMARY KEY (
        (tenant_id, status, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Query một partition:

~~~sql
SELECT created_at, order_id, total_amount_minor, version
FROM orders_by_tenant_status_month
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
  AND month_bucket = '2026-11'
LIMIT 20;
~~~

Vì `month_bucket` đến từ `created_at`, ứng dụng có thể **traversal theo tháng giảm dần** để lấy các đơn mới nhất mà không cần fan-out mọi tháng cùng lúc. Ví dụ đọc tháng 11, nếu không đủ 20 thì đọc tiếp tháng 10.

### 7.3. Sự đánh đổi của partition theo status

`status` của đơn hàng là field có thể thay đổi. Khi đơn `NEW -> PAID`, bản ghi cần được **xóa khỏi partition `NEW` và thêm vào partition `PAID`**. Cassandra không tự chuyển row qua partition key; phải cập nhật projection theo cơ chế có kiểm soát.

Hai thao tác trên:

~~~text
DELETE from orders_by_tenant_status_month(status=NEW)
INSERT into orders_by_tenant_status_month(status=PAID)
~~~

có thể để lộ khoảng thời gian **thiếu hoặc trùng** trong read model, nhất là khi có retry/out-of-order events. Một logged batch không tự biến chúng thành một transaction có isolation cho nhiều reader và mọi partition; không dùng batch như cách “chữa” toàn bộ consistency.

Thiết kế vững hơn:

1. `orders_by_id` hoặc nguồn có thẩm quyền bảo vệ status/version bằng conditional update.
2. Phát `OrderStatusChanged(orderId, oldStatus, newStatus, version, operationId)`.
3. Consumer đọc sự kiện theo version và cập nhật read table.
4. Có tombstone/generation hoặc reconciliation tránh event cũ làm sống lại row đã xóa.
5. API danh sách công bố độ trễ projection; thao tác ra quyết định quan trọng đọc nguồn.

### 7.4. Tách query cần khóa khác

Các đường truy cập:

~~~text
order by ID          -> orders_by_id
order by customer    -> orders_by_customer_month
order by status/time -> orders_by_tenant_status_month
~~~

có thể hợp lý là **ba bảng** trong Cassandra. Đây là denormalization dựa trên query pattern, không phải lỗi thiết kế. Cái giá là write amplification, nhiều đường đồng bộ và nhu cầu reconciliation.

Không nên tạo một bảng cho mỗi biến thể filter tùy ý; hãy phân tích tần suất/cost của từng query rồi quyết định bảng nào đáng duy trì.

## 8. Trường hợp một bucket vẫn quá nóng: shard có kiểm soát

### 8.1. Thêm shard vào partition key

Khi một device tạo 1.000 events/giây và bucket 10 phút vẫn quá lớn, một bảng có thể dùng:

~~~sql
CREATE TABLE readings_by_device_10m_shard (
    tenant_id text,
    device_id text,
    bucket_start timestamp,
    shard smallint,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start, shard),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Writer chọn shard có tính xác định, ví dụ:

~~~text
shard = floorMod(hash(eventId), 8)
~~~

Giúp phân bố các event thuộc một bucket ra **8 logical partitions**. Nhưng query tất cả event của device trong 10 phút phải hỏi **tối đa 8 partitions**, sau đó merge theo `(observed_at DESC, event_id ASC)`.

### 8.2. Trade-off bảng shard

| Thuộc tính | Ít shard | Nhiều shard |
| --- | --- | --- |
| Kích thước partition | Lớn hơn | Nhỏ hơn |
| Hot partition | Rủi ro cao hơn | Có thể giảm |
| Số partition mỗi query | Ít | Nhiều |
| Fan-out/merge ở Java | Nhỏ hơn | Lớn hơn |
| Chi phí điều phối | Thường thấp hơn | Thường cao hơn |
| Khả năng scale ingest nóng | Có thể bị giới hạn | Có thể tốt hơn nếu phân bố đều |

Sharding theo event ID giúp phân tải ghi nhưng **không tạo một thứ tự toàn cục miễn phí**. Nếu kết quả cần `latest 20`, mỗi shard có thể đóng góp nhiều hoặc không góp row nào; application phải merge với bounded read và xử lý cursor cẩn thận.

### 8.3. Không biến shard count thành input tùy ý

Schema/protocol phải định nghĩa số shard hiệu lực, hàm băm, seed, cách đổi version:

~~~text
shardAlgorithmVersion=1
shardCount=8
sourceOfHash=eventId
~~~

Nếu producer dùng 8 shard nhưng reader dùng 16 shard, một phần dữ liệu có thể bị bỏ sót. Khi tăng shard count, cần **versioned bucket mapping** hoặc dual read/migration, không đổi hằng số rồi hy vọng dữ liệu cũ tự phân phối lại.

### 8.4. Chiến lược khác: phân tầng hot và cold

Có thể chọn:

- Dùng bucket nhỏ cho thiết bị cực nóng và lớn hơn cho thiết bị bình thường, với **metadata mapping** rõ cho reader.
- Giữ hot window ngắn ở Redis (Sorted Set/Streams với giới hạn), dữ liệu lâu dài ở Cassandra; đây là hai read models với độ mới khác nhau.
- Dùng tầng ingest ghi event log rồi materialize Cassandra views theo lưu lượng.
- Dùng analytics/search store cho truy vấn tổng hợp toàn tenant hoặc ad-hoc.

Mỗi lựa chọn làm tăng độ phức tạp. Không tối ưu nóng bằng cách tạo 1.000 shard cho mọi thiết bị, khiến phần lớn thiết bị thưa dữ liệu phải truy cập quá nhiều partition rỗng.

## 9. LIMIT, driver fetch size và paging state: ba thứ khác nhau

### 9.1. `LIMIT` hạn chế số row query trả

~~~sql
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
LIMIT 100;
~~~

Nó áp dụng cho kết quả CQL **sau khi đã định vị/đọc**, không tự làm giảm số partition cần tìm nếu predicate thiếu partition key. `LIMIT 100` trên một query tốt giúp hạn chế response size; trên một scan rộng nó không bảo đảm bounded work.

### 9.2. Fetch size là kích thước trang transport của driver

Trong Java Driver 4:

~~~java
BoundStatement bound = prepared.bind(
        "factory-a", "pump-07",
        java.time.LocalDate.parse("2026-11-29"))
        .setPageSize(50);
~~~

`setPageSize(50)` hướng dẫn driver/Cassandra về kích thước trang kết quả **trong một lần fetch**, không thay `LIMIT`, không giới hạn số partition của truy vấn. Nếu application iterate hết `ResultSet`, driver có thể **tự fetch các page tiếp theo**.

Không gọi `.all()` trên một query unbounded rồi nói rằng `setPageSize(50)` đã “an toàn bộ nhớ”. `.all()` vẫn có thể tải **toàn bộ kết quả**, chỉ qua nhiều đợt.

### 9.3. Paging state tiếp tục cùng một truy vấn

Driver cung cấp paging state cho việc tiếp tục một query có nhiều row. Trạng thái này thường gắn với **statement, protocol/driver và trạng thái server**, không phải một con số offset tự do có thể đổi filter tùy ý.

Nếu client đưa paging state vào API cursor:

- **Không tin/deserialize tùy ý** token do người dùng tạo.
- Gắn token với tenant, query signature, page size, version/schema và expiry.
- Ký hoặc lưu server-side; không chứa thông tin nhạy cảm ở dạng công khai.
- Không dùng paging state của query/partition này để tiếp tục query/partition khác.
- Có thể xảy ra lỗi token hết hiệu lực khi nâng phiên bản/đổi query; phải có hành vi dự phòng rõ.

Đối với **nhiều partition** được query độc lập, một paging state của Cassandra **không đại diện cho vị trí hợp nhất** của tất cả partition.

### 9.4. Ví dụ cursor khi duyệt từng bucket theo thời gian

Với bảng `readings_by_device_day` và sort mới trước:

~~~text
Cursor:
  bucketDay        = 2026-11-29
  pageStateForDay  = opaque bytes hoặc vị trí thích hợp
  lastReturnedKey  = (observedAt,eventId) nếu dùng seek
  filterFingerprint= hash(query canonical)
  formatVersion    = 1
  expiresAt        = server-defined
~~~

Với cursor dùng paging state, ứng dụng duyệt xong bucket ngày 29 rồi chuyển sang 28. Muốn có `hasMore` **chính xác** khi các bucket phía sau có thể rỗng, có thể cần đọc sentinel từ bucket tiếp theo hoặc công bố semantics `nextCursor` là “còn vùng để thử”, không khẳng định chắc có item.

Với keyset pagination tự xây, predicate phải phản ánh cả thứ tự `(observed_at DESC, event_id ASC)`. Cassandra CQL **không hỗ trợ tùy ý mọi dạng OR giữa clustering columns và chiều sort** như một query MongoDB. Không copy công thức `$or` của MongoDB sang CQL mà chưa kiểm tra hỗ trợ. Driver paging state cho một partition hoặc một khóa sort được thiết kế riêng có thể dễ đúng hơn.

### 9.5. Paging không đóng băng dữ liệu

Cassandra paging state **không mặc nhiên tạo snapshot bất biến** xuyên nhiều HTTP requests hoặc nhiều partitions. Event mới, TTL hết hạn, deletion hoặc replica lag có thể làm kết quả ở các page khác nhau.

Phải phân biệt:

- **Duyệt tuần tự theo partition và clustering order:** phù hợp feed lịch sử.
- **Trích xuất một báo cáo chính xác tại thời điểm T:** có thể cần chốt window/snapshot/event log hoặc job riêng.
- **Tính tổng không được thiếu/trùng:** không nên dựa vào lật trang của dataset động như một phép cộng exactly-once.

## 10. Java Driver 4: truy vấn một partition có giới hạn

### 10.1. Định nghĩa DTO và tham số

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

record Reading(
        Instant observedAt,
        UUID eventId,
        double temperatureC) {}

record DeviceQuery(
        String tenantId,
        String deviceId,
        LocalDate bucketDay,
        Instant fromInclusive,
        Instant untilExclusive,
        int maxRows) {

    DeviceQuery {
        if (tenantId == null || tenantId.isBlank()
                || deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("Tenant/device required");
        }
        if (bucketDay == null
                || fromInclusive == null
                || untilExclusive == null
                || !fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException("maxRows must be 1..100");
        }
    }
}
~~~

`tenantId` phải được tạo từ security context hoặc phạm vi tin cậy, không lấy tự do từ client trong hệ multi-tenant. `bucketDay` phải được tính và xác minh tương thích với `[fromInclusive, untilExclusive)`; nếu lấy trực tiếp từ input chưa kiểm tra, caller có thể yêu cầu bucket khác khoảng thời gian hợp lệ.

### 10.2. Prepared statement và paging hữu hạn

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class CassandraReadingQueries {
    private final CqlSession session;
    private final PreparedStatement byDeviceDay;

    CassandraReadingQueries(CqlSession session) {
        this.session = session;
        this.byDeviceDay = session.prepare("""
            SELECT observed_at, event_id, temperature_c
            FROM readings_by_device_day
            WHERE tenant_id = ?
              AND device_id = ?
              AND bucket_day = ?
              AND observed_at >= ?
              AND observed_at < ?
            LIMIT ?
            """);
    }

    List<Reading> readOneBucket(DeviceQuery query) {
        BoundStatement statement = byDeviceDay.bind(
                query.tenantId(),
                query.deviceId(),
                query.bucketDay(),
                query.fromInclusive(),
                query.untilExclusive(),
                query.maxRows())
                .setPageSize(Math.min(query.maxRows(), 50))
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setTimeout(Duration.ofSeconds(2))
                .setIdempotent(true);

        ResultSet result = session.execute(statement);
        List<Reading> items = new ArrayList<>();

        for (Row row : result) {
            // LIMIT đặt cận tổng số row của query.
            items.add(new Reading(
                    row.getInstant("observed_at"),
                    row.getUuid("event_id"),
                    row.getDouble("temperature_c")));
        }
        return List.copyOf(items);
    }
}
~~~

**Giả định và lưu ý:**

- Bảng/schema như mục 2, `tenant_id`/`device_id` là `text`, `bucket_day` là CQL `date`, `observed_at` là CQL `timestamp`, `event_id` là `uuid`.
- Trong Java Driver 4, `LocalDate` và `Instant` được bind theo codec phù hợp; không cần tự ép mọi thời gian thành string.
- `LOCAL_QUORUM` chỉ phù hợp khi topology/replication trong datacenter hỗ trợ; hãy chọn consistency từ yêu cầu đọc, không dùng mặc định mù quáng.
- `setIdempotent(true)` đúng với SELECT không có side effect, nhưng driver retry vẫn cần deadline và retry policy có kiểm soát.
- `LIMIT maxRows` giúp iterator không đọc vượt 100 row; fetch size là 50 để response chia đợt nhỏ hơn.
- Code không bắt `Exception` để trả danh sách rỗng khi Cassandra timeout. Một query lỗi không thể được coi là “không có readings”.

### 10.3. Tại sao không nên gọi `.all()` không giới hạn?

~~~java
// Phản ví dụ nếu statement không có LIMIT/range cụ thể:
var allRows = session.execute(unboundedStatement).all();
~~~

Driver có thể fetch nhiều pages và giữ chúng trong bộ nhớ Java, dẫn tới GC pressure, memory spike và tail latency. `setPageSize(50)` chỉ giới hạn từng lần fetch, không bảo đảm tổng số row hay số partition được hỏi.

Thiết kế tốt gồm **phạm vi partition đã biết**, **range trên clustering**, **limit tổng**, **page size** và **deadline**. Nếu cần export hàng triệu records, dùng job streaming/checkpoint có backpressure thay vì một request trả `List` vô hạn.

## 11. Java Driver 4: đọc bất đồng bộ theo page và kiểm soát backpressure

### 11.1. AsyncResultSet và current page

Java Driver 4 cung cấp `AsyncResultSet` để đọc các page không blocking trực tiếp một thread chờ I/O:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class AsyncBucketReader {
    private final CqlSession session;

    AsyncBucketReader(CqlSession session) {
        this.session = session;
    }

    CompletionStage<List<Reading>> read(
            BoundStatement statement,
            int maxRows) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException("maxRows must be 1..100");
        }
        return collect(
                session.executeAsync(statement),
                new ArrayList<>(), maxRows);
    }

    private CompletionStage<List<Reading>> collect(
            CompletionStage<AsyncResultSet> stage,
            List<Reading> output,
            int maxRows) {

        return stage.thenCompose(page -> {
            for (Row row : page.currentPage()) {
                if (output.size() == maxRows) {
                    break;
                }
                output.add(new Reading(
                        row.getInstant("observed_at"),
                        row.getUuid("event_id"),
                        row.getDouble("temperature_c")));
            }

            if (output.size() == maxRows
                    || !page.hasMorePages()) {
                return CompletableFuture.completedFuture(
                        List.copyOf(output));
            }
            return collect(
                    page.fetchNextPage(), output, maxRows);
        });
    }
}
~~~

Ví dụ tập trung vào **đọc từng trang của một statement đã được giới hạn query hợp lệ**. `maxRows` là giới hạn bên Java; khi build statement vẫn cần **partition key, range và LIMIT** phù hợp để server không thực hiện công việc lớn vô ích.

Callback của async result có thể chạy trên thread liên quan I/O của driver. Đừng đặt xử lý CPU nặng, sleep, blocking HTTP call hoặc synchronous DB access trong callback; hãy chuyển công việc nặng sang executor riêng có cận.

### 11.2. Backpressure không chỉ là async API

`executeAsync` **không tự giải quyết** việc một request gửi 10.000 queries tới Cassandra cùng lúc. Việc tạo nhiều future rồi `CompletableFuture.allOf` chỉ giúp quản lý kết quả, không tự áp dụng hạn chế in-flight.

Cần có:

- Hard cap số partition/bucket của một request.
- Global/per-request semaphore hoặc giới hạn concurrency từ executor/reactive pipeline.
- Hàng đợi hữu hạn và cơ chế từ chối khi quá tải.
- Deadline toàn request và per-query timeout hợp lý.
- Chính sách partial failure theo API contract.
- Theo dõi thực tế số query in-flight, retry và tail latency.

### 11.3. Cận fan-out ngay từ bước lập kế hoạch

~~~java
import java.time.LocalDate;
import java.util.List;

final class BucketPolicy {
    private static final int MAX_BUCKETS = 8;

    static void validateBuckets(List<LocalDate> days) {
        if (days == null || days.isEmpty()
                || days.size() > MAX_BUCKETS) {
            throw new IllegalArgumentException(
                    "Time range requires too many partitions");
        }
        if (days.stream().distinct().count() != days.size()) {
            throw new IllegalArgumentException(
                    "Duplicate day buckets");
        }
    }
}
~~~

Điểm quan trọng: **từ chối query quá rộng trước khi mở futures**. `MAX_BUCKETS=8` là ví dụ; nếu API có 100 devices × 8 days, số partition tối đa thực tế là **800**, không phải 8. Phải tính **tích tất cả chiều fan-out**.

### 11.4. Cận tổng công việc phải nằm ở nhiều cấp

~~~text
maxDevicesPerRequest = 20
maxBucketsPerDevice  = 8
maxShardsPerBucket   = 4

Upper bound logical partitions:
  20 × 8 × 4 = 640
~~~

640 partition có thể vẫn quá cao cho API latency-sensitive dù mỗi partition đọc 10 row. Cần phối hợp:

- Chặn bớt chiều tự do của request.
- Chia request thành batch nhỏ.
- Có endpoint aggregate/read model thay thế.
- Dùng background export cho phạm vi lớn.

**Không lấy tổng `LIMIT` chia 640 rồi mặc định Cassandra chỉ làm tổng 20 units công việc.** Có latency, coordinator/replica work và ít nhất một request cho từng partition.

## 12. Fan-out có kiểm soát và cách hợp nhất kết quả

### 12.1. Hai chiến lược khác nhau

**Chiến lược A — tuần tự theo bucket**: thích hợp với time bucket **không chồng thời gian** và sort từ mới đến cũ. Đọc bucket gần nhất, nếu chưa đủ thì mới đọc bucket trước; không cần k-way merge vì mọi timestamp của ngày 29 mới hơn ngày 28.

~~~text
Page size 20:
  ngày 29 -> lấy 12 readings
  ngày 28 -> lấy 8 readings
  dừng
~~~

Chi phí là tối đa số bucket cần để có đủ kết quả. Khi dữ liệu mới nhất dày, chỉ cần một bucket. Khi dữ liệu thưa, số bucket tăng; vì vậy vẫn cần `maxBucketsPerRequest`.

**Chiến lược B — song song rồi merge**: cần thiết khi mỗi bucket có nhiều shard và timestamp trộn lẫn giữa các shard. Query tối đa K shard, mỗi shard trả các phần tử sắp theo local order, sau đó merge top N bằng priority queue.

~~~text
shard 0: 10:00 09:58 09:51
shard 1: 09:59 09:55 09:53
shard 2: 10:01 09:56 09:50

merge DESC:
  10:01, 10:00, 09:59, 09:58, ...
~~~

**Không** ghép kết quả theo thứ tự futures hoàn thành, vì partition phản hồi nhanh không nhất thiết chứa event mới hơn.

### 12.2. So sánh thứ tự ở Java phải khớp Cassandra

Với bảng đã tạo:

~~~sql
WITH CLUSTERING ORDER BY (observed_at DESC, event_id ASC)
~~~

Java có thể sắp xếp:

~~~java
import java.util.Comparator;

Comparator<Reading> newestFirst =
        Comparator.comparing(
                Reading::observedAt, Comparator.reverseOrder())
        .thenComparing(
                Reading::eventId);
~~~

Với UUID, chú ý comparator Java `UUID.compareTo` so sánh giá trị các phần theo biểu diễn Java; thứ tự CQL của UUID/bytes có quy tắc encoding riêng và cần **test tie-breaker bằng dữ liệu thật** trước khi khẳng định hoàn toàn đồng nhất trong mọi trường hợp. Khi yêu cầu cursor và thứ tự chuẩn xác tuyệt đối, dùng ID/encoding có thứ tự được xác định thống nhất hoặc comparator được chứng minh phù hợp với CQL type.

Không tự suy rằng `row order` từ 10 shard có thể concat rồi thành thứ tự toàn cục.

### 12.3. Top-N có thể tối ưu số row đọc

Nếu cần **20 kết quả mới nhất** và có K shard với cùng sort order, một bound đơn giản là đọc **tối đa 20 item đầu ở mỗi shard**, rồi chọn top 20 toàn cục. Vì không shard nào có thể đóng góp hơn 20 item vào top 20, ta không cần tải toàn bộ lịch sử để quyết định trang đầu.

Tuy nhiên:

- Chi phí response có thể lên tới `K × 20` items.
- Với page kế tiếp, phải giữ **cursor riêng từng shard** và kiểm soát những item đã fetch nhưng chưa trả.
- Kết quả thay đổi đồng thời có thể làm snapshot giữa shards không đồng nhất.
- Một shard timeout không được âm thầm bỏ khỏi merge rồi trả danh sách “đủ” nếu API hứa đầy đủ dữ liệu.

### 12.4. Bài toán cursor hợp nhất nhiều shard

Giả sử mỗi shard fetch 20 row nhưng chỉ một số được trả cho client. Nếu ghi cursor bằng **vị trí fetch cuối** ở mỗi shard, các row đã fetch nhưng chưa tiêu thụ có thể bị **bỏ qua** ở trang sau.

Thiết kế đúng cần một trong các phương án:

1. Cursor chứa **vị trí đã tiêu thụ** của từng shard, không phải vị trí fetch.
2. Lưu **buffer chưa trả** trong server-side cursor state với TTL.
3. Thiết kế composite seek key được query đúng theo CQL của từng shard.
4. Giảm nhu cầu merge bằng cách duyệt bucket tuần tự hoặc tạo bảng read order phù hợp.

Không dùng một driver paging state duy nhất đại diện cho 8 partition. Mỗi statement có cursor/position riêng, và API phải gắn chúng vào cùng filter/sort contract.

### 12.5. Partial failures phải hiển thị rõ

~~~text
Bucket ngày 29: thành công, 8 items
Bucket ngày 28: timeout
Bucket ngày 27: thành công, 12 items
~~~

Nếu client nhận 20 items không kèm cảnh báo, họ có thể tưởng đây là **20 readings mới nhất**, trong khi ngày 28 có thể chứa dữ liệu mới hơn ngày 27.

Tùy API, có thể chọn:

- **Fail closed**: trả lỗi dependency timeout, không tuyên bố danh sách đầy đủ.
- **Partial result**: chỉ nếu contract cho phép, trả `partial=true`, thông tin bucket lỗi an toàn và cơ chế retry/resume.
- **Async export**: tiếp tục job sau và thông báo trạng thái riêng.

Không trả 404/page rỗng chỉ vì một partition timeout.

## 13. Điều chỉnh consistency, speculative execution và retry

### 13.1. Tăng consistency level không giảm fan-out

`LOCAL_QUORUM` có thể cung cấp mức độ giao nhau replica thích hợp cho các read/write trong một DC khi thiết kế đúng. Nhưng:

~~~text
1 partition ở LOCAL_QUORUM   -> đọc theo key, nhiều replica có thể phản hồi
640 partitions ở LOCAL_QUORUM -> nhiều logical reads, mỗi read lại có replica work
~~~

Đổi `ONE` thành `LOCAL_QUORUM` có thể thay độ mới và số replica cần phản hồi, **không làm 640 partition biến thành một**.

Với dữ liệu cần bảo đảm mạnh hoặc nhạy cảm, consistency là quyết định nghiệp vụ, không nên hạ xuống `ONE` chỉ để che latency do model dữ liệu sai.

### 13.2. Retry storm là rủi ro khi fan-out lớn

Một API hỏi 100 partition, mỗi partition có 1% xác suất timeout ngắn hạn, có thể kéo theo nhiều retry. Driver có retry policy; ứng dụng thêm vòng retry ngoài mà không có budget sẽ làm số request nhân lên.

Cần:

- Biết driver đã retry bao nhiêu attempt và trong trường hợp nào.
- Deadline tổng; không cho một request 2 giây sinh hàng trăm retries sau khi caller đã bỏ đi.
- Backoff và jitter khi phù hợp.
- Global/per-key concurrency caps để bảo vệ cluster.
- Circuit breaker khi dependency suy giảm.
- Phân loại read-only query là idempotent nếu đúng; cẩn trọng với write/counter/LWT.

### 13.3. Speculative execution chỉ dùng khi hiểu chi phí

Driver có thể hỗ trợ **speculative execution** cho một số request idempotent, gửi thêm attempt khi request đầu chậm. Trên query single-partition được tối ưu và tail latency lẻ tẻ, có thể cân nhắc theo telemetry.

Nhưng với fan-out 200 partition, speculation có thể nhân đôi tải ở lúc cluster đã chậm. Không bật speculation rộng rồi kỳ vọng nó sửa thiết kế quét nhiều partition.

### 13.4. Timeout sau read và timeout sau write khác nhau

Với read:

~~~text
Timeout -> chưa có kết quả đọc.
Không được suy ra row không tồn tại.
~~~

Với write/update:

~~~text
Timeout sau khi gửi -> có thể đã áp dụng ở một số replica.
Không mặc định retry nếu operation không idempotent.
~~~

Đường migration/read-model update ở các mục sau cần operation ID và version để không làm duplicate hoặc bỏ mất event khi gặp timeout.

## 14. Tombstone, TTL và scan trong một partition

### 14.1. Đúng partition vẫn có thể đọc rất nặng

Giả sử trong partition của `pump-07`, rất nhiều readings đã bị xóa hoặc hết TTL:

~~~text
10:00  live
09:59  tombstone
09:58  tombstone
...
00:01  tombstone
00:00  live
~~~

Một query `LIMIT 20` có thể cần xem nhiều dữ liệu/tombstones trước khi tìm đủ 20 live rows. Chi phí **partition read amplification** có thể lớn dù chỉ một logical partition.

### 14.2. Nguyên nhân tombstone nặng

- TTL đặt rất ngắn trên hàng triệu readings.
- Update/delete nhiều cột hoặc row trong một partition lớn.
- Late writes sau khi tombstone được tạo.
- Partition/bucket không phù hợp retention.
- Repair/compaction không theo nhịp mong muốn.
- Query quét nhiều dữ liệu đã hết hạn vì range không hẹp.

Cần cân nhắc compaction strategy, retention window, gc grace/repair, loại delete, SLA query, và phiên bản Cassandra. Không coi đặt `gc_grace_seconds=0` là tối ưu chung, vì có thể ảnh hưởng an toàn của deletion khi replica chậm hoặc restore.

### 14.3. Dọn theo bucket thường dễ hơn quét xóa lẻ

Đối với telemetry có retention theo thời gian, dùng **bucket theo ngày/giờ** và policy TTL hợp lý giúp giới hạn vùng dữ liệu cũ. Một số workload timeseries có thể phù hợp với TimeWindowCompactionStrategy (TWCS) và chiến lược TTL/bucket tương ứng.

Nhưng TWCS không sửa được:

- Query thiếu partition key.
- Một bucket còn quá lớn hoặc hot.
- Sự kiện đến trễ/backfill làm dữ liệu thời gian chồng chéo cửa sổ.
- Model cho phép truy vấn không giới hạn tenant/time.

Phải phối hợp **schema + query + TTL + compaction**, không chỉ bật một compaction option.

## 15. SAI/secondary index: khi nào cần và khi nào không?

### 15.1. Cassandra có index, nhưng index không phải “miễn phí”

Các phiên bản hiện đại có cơ chế index như **Storage-Attached Indexing (SAI)** ở những bản Cassandra/distribution hỗ trợ; cơ chế, phạm vi và khả năng query phụ thuộc phiên bản cụ thể. Ngoài ra còn tồn tại các dạng secondary index khác với trade-off khác nhau.

Ví dụ nhu cầu:

~~~text
Find all device_state rows with status = 'DISABLED'
~~~

Một index phù hợp có thể giúp tránh full-table scan trong một số tình huống, nhưng phải đánh giá:

- Độ chọn lọc của `status`: `ACTIVE` chiếm 99% khác `FAILED` chiếm 0,1%.
- Có filter tenant/site và độ rộng tập trả không?
- Query có cần sort/range global hay aggregate không?
- Index maintenance, write amplification, compaction và disk.
- Dữ liệu phân bố trên bao nhiêu node/partition.
- Khả năng page, LIMIT và consistency thực tế của index query.

### 15.2. Khi bảng query-specific tốt hơn index

Nếu dashboard cần `top 20 alerts by site` mỗi giây, một read table:

~~~sql
CREATE TABLE alerts_by_site_day (
    tenant_id text,
    site_id text,
    bucket_day date,
    triggered_at timestamp,
    alert_id uuid,
    severity text,
    device_id text,
    PRIMARY KEY (
        (tenant_id, site_id, bucket_day),
        triggered_at,
        alert_id
    )
) WITH CLUSTERING ORDER BY (
    triggered_at DESC,
    alert_id ASC
);
~~~

cho phép đọc đúng `(tenant, site, day)` và lấy top N theo thứ tự clustering. Với alert status thay đổi, cần thêm cơ chế materialized view/projection theo trạng thái nếu query yêu cầu “chỉ alert chưa xử lý”, kèm chính sách đồng bộ/version.

SAI có thể phù hợp với truy vấn filter linh hoạt và độ chọn lọc cao, còn bảng query-specific thường phù hợp hơn với **access pattern ổn định, throughput cao, sort/limit rõ**. Quyết định bằng benchmark.

### 15.3. Không đánh đồng token scan với secondary index

Đọc token ranges:

~~~text
Scan all partitions in token interval A..B
~~~

là cách phân phối **batch job** chứ không phải tìm kiếm bằng giá trị business field. Một cluster lớn có thể thực hiện scan theo nhiều token ranges có checkpoint để export/ETL, nhưng không nên đặt nó trong đường request HTTP top-20 đòi p95 thấp.

## 16. Migration từ thiết kế cũ sang read model mới

### 16.1. Không đổi primary key tại chỗ

Cassandra primary key là thành phần cốt lõi của storage layout; không thể đơn giản:

~~~sql
ALTER TABLE readings SET PRIMARY KEY (...);
~~~

để đổi cách phân vùng của các row đã lưu. Một migration thường cần **bảng mới** và cơ chế copy/backfill.

### 16.2. Quy trình chuyển đổi có kiểm soát

1. **Định nghĩa query pattern, SLO và schema đích** từ workload thực.
2. **Tạo bảng đích** (ví dụ `readings_by_device_day_v2`) với partition key/bucket/shard hợp lý.
3. **Cập nhật write path** để đưa event mới vào đích; tốt hơn phát event/idempotency từ nguồn để tránh hai write không đồng bộ.
4. **Backfill có checkpoint** theo phạm vi token/time/tenant nhỏ, bounded concurrency.
5. **Đảm bảo late events** rơi đúng bucket của đích, không bị bỏ sót vì đã backfill qua thời gian đó.
6. **So sánh dữ liệu và metric** ở những tenant/sample cụ thể: row count có cơ sở, checksum, latest event, latency.
7. **Dual-read/shadow-read có kiểm soát**, không áp tải full compare trên mọi request.
8. **Chuyển traffic đọc theo tỉ lệ** và theo dõi latency, timeout, missing/duplicate.
9. **Có đường rollback** đến read path cũ trong một cửa sổ thích hợp.
10. **Dọn bảng cũ** sau khi xác nhận retention, backup và quyền phụ thuộc; không xóa vội.

### 16.3. Đừng tạo duplicate khi replay

Nếu event identity là `(tenant,device,bucket_day,observed_at,event_id)`, replay cùng event với cùng khóa và payload có thể an toàn trong một số trường hợp. Nhưng nếu dùng random ID mới mỗi lần retry, **hai row** có thể xuất hiện.

Cần:

- Event ID ổn định do nguồn cấp.
- Quy tắc timestamp/write ordering không để event cũ ghi đè trạng thái mới ngoài ý muốn.
- Operation ID/version khi cập nhật projection mutable.
- Dedup/reconciliation nếu phát event lặp hoặc sai thứ tự.
- Cơ chế “delete/tombstone đã xử lý” ngăn event cũ tạo lại row đã xóa.

### 16.4. Dual-write không tự có transaction

~~~text
INSERT old_table   -> OK
INSERT new_table   -> TIMEOUT
~~~

Một timeout ở bảng mới **không chứng minh insert chưa xảy ra**. Hai table Cassandra, Redis cache hay MongoDB nguồn cũng không tự cùng commit/rollback như một transaction duy nhất.

Nếu cần triển khai đáng tin cậy, dùng event log/outbox, retry idempotent, checkpoint, đối soát và trạng thái migration được theo dõi. Với một số mutation cùng partition, Cassandra có batch semantics riêng, nhưng nó **không thay đổi** giới hạn isolation xuyên nhiều partition/hệ thống.

## 17. Kiểm thử truy vấn phân vùng và hiệu năng

### 17.1. Ma trận kiểm thử chức năng

| Tình huống | Cách kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Truy vấn một device–ngày | Full partition key + range | Đúng row và thứ tự |
| Thiếu `bucket_day` | Query sai schema | Bị từ chối hoặc yêu cầu giải pháp khác, không làm query rẻ giả |
| Cửa sổ 3 ngày | Query 3 partition tương ứng | Không đọc ngoài phạm vi đã tính |
| Cửa sổ 365 ngày | API max 7 ngày | Từ chối trước khi gửi query |
| Hai event cùng timestamp | `event_id` khác | Không overwrite; thứ tự xác định |
| Event ở ranh giới UTC | 23:59:59 và 00:00:00 | Đúng bucket, không trùng ở half-open range |
| Request 20 devices × 8 buckets | Planner | Tính đúng 160 logical partitions, áp limit |
| 8 shard với top N | Merge | Kết quả khớp reference order trên dataset cố định |
| Cursor ở giữa bucket | Paging state/seek | Không skip/duplicate do sentinel/fetch |
| Một shard timeout | Query k-way merge | Không báo kết quả đầy đủ giả |
| Tombstone-heavy partition | Test retention | Latency/read amplification được theo dõi |
| Late event | Writer bucket theo event time | Event có mặt trong bucket đúng |
| Retry insert cùng event ID | Idempotent write path | Không tạo row trùng |
| Tenant khác | Query/adapter | Không đọc ra event ngoài tenant được phép |

### 17.2. Benchmark tối thiểu

Đặt các profile khác nhau:

~~~text
Profile A:
  device lạnh: 1 event / 10 phút
  30 ngày retention

Profile B:
  device trung bình: 1 event / giây
  90 ngày retention

Profile C:
  device nóng: 1.000 events / giây
  7 ngày hot retention

Profile D:
  tenant có nhiều devices, phân bố Zipf/skew
~~~

Đo các thiết kế:

| Thiết kế | Đo |
| --- | --- |
| Một partition/device | Kích thước và hot partition |
| Partition/device/day | Số day visits, size per partition |
| Partition/device/10min | Fan-out tăng, size giảm |
| Partition/device/10min/shard | Tail latency, merge cost, hot slot |
| Read table theo site/status | Query cost và write amplification |

Chỉ chạy benchmark trên môi trường được phép, có dữ liệu đại diện, không làm ảnh hưởng cluster production. Sử dụng seed rõ ràng và deadline cố định để so sánh công bằng.

### 17.3. Kiểm thử bằng Java có mục tiêu

Một lớp kiểm tra query planning thuần Java:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class BucketPolicyTest {
    @Test
    void rejectTooWideRangeBeforeAnyDatabaseCall() {
        List<LocalDate> requested = List.of(
                LocalDate.parse("2026-11-21"),
                LocalDate.parse("2026-11-22"),
                LocalDate.parse("2026-11-23"),
                LocalDate.parse("2026-11-24"),
                LocalDate.parse("2026-11-25"),
                LocalDate.parse("2026-11-26"),
                LocalDate.parse("2026-11-27"),
                LocalDate.parse("2026-11-28"),
                LocalDate.parse("2026-11-29"));

        assertThrows(
                IllegalArgumentException.class,
                () -> BucketPolicy.validateBuckets(requested));
    }

    @Test
    void allowBoundedBucketList() {
        assertDoesNotThrow(() -> BucketPolicy.validateBuckets(
                List.of(
                    LocalDate.parse("2026-11-29"),
                    LocalDate.parse("2026-11-28"))));
    }
}
~~~

Đây là unit test cho **hard cap**, không chứng minh Cassandra routing thực sự tối ưu. Integration test phải chạy prepared CQL với Cassandra thật, kiểm tra tính đúng/sai của partition key, kết quả paging, CL, latency và lỗi driver.

### 17.4. Test fault injection

Ở môi trường test có nhiều replica:

- Một replica chậm hoặc offline khi đọc bucket.
- Timeout của một partition giữa k-way merge.
- Throttling/overload khi Java fan-out nhiều requests.
- Failover khi paging state đang được dùng.
- Timestamp/chuyển bucket và late event khi migration đang chạy.
- Các tombstone từ TTL/delete và read repair/compaction.

Test cần assert **semantic outcome**: thiếu bucket phải làm API biết rằng kết quả không đầy đủ; không chỉ assert rằng exception được ném đúng tên.

### 17.5. Không lấy mock làm bằng chứng hiệu năng

Mock có thể chứng minh Java dựng đúng 3 `BoundStatement`, nhưng không đo token-aware routing, SSTable, tombstone scan, partition size hay network fan-out. Các giả định về latency phải được kiểm tra qua data distribution thật và Cassandra cluster có topology phù hợp.

## 18. Bài tập tình huống: API telemetry đa tenant

Hệ thống có 300 nhà máy, 500.000 thiết bị và hai nhóm thiết bị:

- 95% phát một reading/phút.
- 5% phát 500 readings/giây khi hoạt động.

Người dùng muốn:

1. Xem **30 readings mới nhất** của một thiết bị.
2. Tìm readings theo **khoảng 2 giờ** của một thiết bị.
3. Xem **20 cảnh báo mới nhất** của một site.
4. Xuất toàn bộ 90 ngày dữ liệu của 100 thiết bị.
5. Tìm mọi reading có `temperature_c > 80` trong toàn bộ tenant.

Ban đầu chỉ có bảng:

~~~sql
CREATE TABLE telemetry_bad (
    tenant_id text,
    device_id text,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, device_id),
        observed_at,
        event_id
    )
);
~~~

### 18.1. Nhiệm vụ

1. Chỉ ra partition key và clustering key của bảng `telemetry_bad`.
2. Ước lượng rủi ro khi 5% thiết bị phát 500 readings/giây vào một partition không có bucket.
3. Thiết kế tối thiểu hai bảng/read models phù hợp với yêu cầu (1), (2), (3).
4. Đề xuất time bucket và/hoặc shard, nêu đánh đổi partition size/fan-out.
5. Thiết kế cách xử lý yêu cầu (4) để không block một HTTP request hoặc tạo hàng trăm nghìn futures.
6. Nêu vì sao yêu cầu (5) không tự giải quyết bằng `ALLOW FILTERING LIMIT 20`.
7. Chọn API Java Driver 4 cho đọc page hữu hạn và phân biệt `LIMIT` với `setPageSize`.
8. Khi một shard timeout, API có được trả “30 readings mới nhất” đầy đủ không?
9. Khi event đến trễ hoặc status alert đổi, read model được cập nhật thế nào?
10. Nêu ít nhất 5 chỉ số cần đo trước khi nói mô hình mới tốt hơn.

### 18.2. Hướng giải và đánh đổi

**Câu 1:** partition `(tenant_id, device_id)`; clustering `(observed_at, event_id)` theo thứ tự khai báo mặc định nếu không override. Nó hỗ trợ lookup theo device nhưng partition **không có cận thời gian**.

**Câu 2:** 500 events/giây × 86.400 giây = 43,2 triệu events/ngày cho một thiết bị nóng. Nếu không bucket, partition tiếp tục phình qua nhiều ngày/tháng; hot reads/writes tập trung vào một partition.

**Câu 3:** dùng `readings_by_device_day` hoặc `readings_by_device_10m_shard` cho (1)/(2), và `alerts_by_site_day` cho (3). Nếu alert “mới nhất” bao gồm trạng thái mutable, cần projection/status handling rõ.

**Câu 4:** thiết bị bình thường có thể dùng bucket ngày; thiết bị nóng cân nhắc bucket 10 phút hoặc ngắn hơn và vài shard, **theo số liệu đo**. Nếu có bucket động theo nhóm thiết bị, cần metadata mapping/version để reader tìm đúng.

**Câu 5:** tách thành job export async, xử lý token/bucket ranges theo batch nhỏ, checkpoint, throttling, lưu kết quả vào nơi tải xuống được theo chính sách bảo mật. Không dùng `GET` giữ connection HTTP tới khi đọc hết dữ liệu.

**Câu 6:** temperature là regular column, query toàn tenant không biết partition key; filtering có thể quét lượng lớn. Cân nhắc SAI/search/analytics, threshold event index hoặc bảng read pattern phù hợp với tần suất sử dụng.

**Câu 7:** prepared `SELECT ... WHERE full partition key ... LIMIT ?`, `.setPageSize(...)`, `AsyncResultSet` và `.fetchNextPage()` để giới hạn memory và tách pages. `setPageSize` không giới hạn tổng row.

**Câu 8:** không, nếu shard lỗi có thể chứa event mới hơn toàn bộ shards đã trả. Phải fail hoặc báo partial theo contract, không tuyên bố đủ 30 item.

**Câu 9:** dùng event ID/version, outbox/CDC hoặc pipeline ghi có khả năng dedup, cập nhật đúng bucket theo event time; với mutable status, consumer có tombstone/generation/reconciliation để tránh stale resurrection.

**Câu 10:** đo partition size, partitions/request, p95/p99, SSTables-per-read, tombstones scanned, driver timeouts, retry attempts, CPU/disk/compaction, cross-node load, số rows fetched/returned, chi phí merge và write amplification.

### 18.3. Câu hỏi mở rộng

Một đội muốn tăng shard của thiết bị nóng từ 4 lên 16 ngay trong ngày. Điều gì xảy ra nếu writer dùng 16 shard còn reader tiếp tục dùng 4? Hãy đề xuất cơ chế shard config version, dual-read cửa sổ di trú và đối soát để không mất events.

Một đội khác dùng paging state của một partition cho `nextCursor` của kết quả hợp nhất 16 shard. Hãy chứng minh bằng ví dụ có **prefetched but not emitted rows** rằng cursor này có thể làm bỏ sót event; rồi đề xuất cursor từng shard hoặc server-side buffered cursor.

## 19. Checklist trước khi phát hành đường truy vấn Java/Cassandra

1. **Có query pattern rõ** gồm tenant, partition keys, range, sort, limit và SLO.
2. **Mỗi CQL read biết chính xác partition key** hoặc đã đánh giá chi phí index/scatter-gather.
3. **Không dùng `ALLOW FILTERING` như phương án mặc định** cho API latency-sensitive.
4. **Không hiểu `LIMIT` là giới hạn partition visits**.
5. **Không hiểu driver `setPageSize` là giới hạn tổng rows**.
6. **Kiểm soát partition size và hot partition**, không chỉ tổng số rows của table.
7. **Tính kích thước bucket từ tốc độ ingest thực**, kiểm tra tenant/device cực nóng.
8. **Bucket time thống nhất** giữa writer và reader, có quy tắc late event.
9. **Mọi chiều fan-out đều có hard cap**: devices × days × shards.
10. **Cấu hình concurrency và deadline toàn request**, không tạo futures vô hạn.
11. **Merge shard theo sort key thật**, không theo thứ tự futures hoàn thành.
12. **Cursor của multi-partition không dùng một paging state đơn**; xử lý prefetched rows.
13. **API công bố độ mới và partial-result semantics**, không che timeout thành page rỗng.
14. **Đặt consistency level theo yêu cầu nghiệp vụ**, không hạ CL để che query xấu.
15. **Biết driver retry/speculative execution đang làm gì**, có retry budget.
16. **Kiểm tra tombstone/TTL/compaction** cho các partition được đọc thường xuyên.
17. **Nếu dùng index SAI/secondary index**, xác minh phiên bản, selectivity và benchmark.
18. **Read model trạng thái mutable có version/tombstone/reconciliation**.
19. **Migration dùng bảng mới, backfill checkpoint và cutover có rollback**, không đổi primary key tại chỗ.
20. **Authorization tenant nằm trong query construction**, không tin tenant từ cursor/raw input.
21. **Kiểm thử với Cassandra thật và phân bố lệch**, không dùng mock làm bằng chứng hiệu năng.
22. **Theo dõi p95/p99, partition counts, scan/tombstones, memory, retry và compaction**.
23. **Tách export/ad-hoc analytics khỏi endpoint tương tác** nếu chi phí phân vùng lớn.

## Kết luận

Trong Cassandra, một truy vấn tốt không chỉ “trả ít row” mà phải **xác định được ít partition, giữ partition có kích thước hợp lý và truy cập clustering range có cận**. Các dấu hiệu như thiếu partition key, nhiều bucket/shard, `ALLOW FILTERING`, hot partition, tombstone-heavy read hoặc `LIMIT` che giấu scan là lời nhắc phải xem lại **cách truy cập dữ liệu**, không chỉ đổi timeout trong Java. Hãy bắt đầu từ query pattern, thiết kế bảng theo đường đọc, tính time bucket/shard từ workload, đặt giới hạn fan-out và thực hiện đọc bằng prepared statement/paging có cận. Với kết quả từ nhiều partition, phải tính đúng global ordering, cursor và partial failures; với projection mutable, cần version và reconciliation. Chỉ khi **schema, Java Driver, consistency policy, kiểm thử và metric vận hành** cùng phù hợp thì API mới có thể mở rộng mà không biến mỗi lần xem một trang thành một đợt quét cả cluster.
