# Truy cập kho chuỗi thời gian theo phép đo, nhãn và khoảng thời gian

Một dịch vụ Java nhận nhiệt độ từ 50.000 thiết bị, mỗi thiết bị gửi một điểm đo sau 10 giây. API cần trả biểu đồ nhiệt độ của **thiết bị d42, tenant t1, trong 24 giờ**, chia thành các khoảng 5 phút. Người mới có thể viết “lấy tất cả bản ghi có `metric=temperature` rồi lọc theo thời gian ở Java”. Truy vấn vẫn có thể đúng với vài nghìn bản ghi mẫu, nhưng sẽ nhanh chóng đắt đỏ khi hệ thống lưu hàng tỷ điểm và nhiều thiết bị. Cách tiếp cận hiệu quả là xác định **phép đo nào**, **nhãn nào**, **phạm vi thời gian nào**, **độ phân giải nào** trước khi yêu cầu hệ thống trả dữ liệu.

Bài thuộc chương **Kho chuyên dụng** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module nghiên cứu cách ứng dụng Java truy cập các mô hình NoSQL như MongoDB (document), Redis (key–value), Cassandra (wide-column), Neo4j (graph), đồng thời đánh giá driver, thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Một kho chuỗi thời gian (time-series database, **TSDB**) không tự động thay thế tất cả các kho đó; nó bổ sung đường truy cập chuyên cho **giá trị biến thiên theo thời gian**.

Bài tập trung vào **measurement/metric, labels/tags, timestamp, time range**, truy vấn lọc và nhóm theo thời gian, chi phí cardinality, retention/downsampling, cùng ví dụ **TimescaleDB + JDBC**, **InfluxDB 2.x + Java client** và **Prometheus + HTTP/PromQL**. Ba hệ thống này có cú pháp và ngữ nghĩa khác nhau; các ví dụ được đánh dấu theo phiên bản, không xem chúng là API hoán đổi trực tiếp.

> **Nguyên tắc:** Một truy vấn chuỗi thời gian phải định nghĩa tối thiểu **phép đo, bộ nhãn được phép, khoảng thời gian hữu hạn, độ phân giải và giới hạn kết quả**. Chỉ định “nhiệt độ của mọi thiết bị trong toàn bộ lịch sử” không phải truy vấn mặc định phù hợp cho một endpoint dashboard.

## 1. Dữ liệu chuỗi thời gian là gì?

Một **time series** là chuỗi các quan sát gắn với thời điểm, thường dùng để mô tả một thực thể hoặc một nhóm thực thể qua thời gian. Ví dụ:

- Nhiệt độ của một cảm biến: `temperature_celsius`.
- Tỷ lệ lỗi của API: `http_requests_total` theo `service` và `status`.
- Mức dùng CPU của một node: `cpu_usage_percent` theo `cluster` và `node`.
- Số bài học hoàn tất mỗi phút: `lesson_completion_events` theo `course`.
- Độ trễ truy vấn Cassandra/MongoDB/Neo4j được exporter ghi lại theo `operation`.

Một điểm đo điển hình gồm:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Measurement / metric** | Tên đại lượng hoặc loại phép đo | `device_temperature` |
| **Timestamp** | Thời điểm quan sát | `2026-11-29T07:30:00Z` |
| **Labels / tags / dimensions** | Bộ thuộc tính định danh/nhóm một series | `tenant=t1`, `device=d42`, `site=hcm` |
| **Fields / value** | Giá trị số hoặc payload được đo | `value=26.4` |
| **Unit** | Đơn vị đo | `°C` |
| **Quality / metadata** | Trạng thái đo, nguồn, phiên bản sự kiện | `quality=OK`, `eventId=e900` |

Ví dụ một series theo các điểm quan sát:

```text
measurement: device_temperature
labels: {tenant=t1, device=d42, site=hcm}
timestamp (UTC)           value (°C)
2026-11-29T07:30:00Z      26.4
2026-11-29T07:30:10Z      26.6
2026-11-29T07:30:20Z      26.3
2026-11-29T07:30:30Z      26.8
```

Điểm khác biệt với một bảng dữ liệu giao dịch thông thường không chỉ là có cột `created_at`. TSDB thường tối ưu theo các đặc tính: **ghi nối tiếp theo thời gian**, lọc theo khoảng thời gian, nhóm theo nhãn, tính toán cửa sổ thời gian, nén/chia dữ liệu thành chunk, và áp chính sách giữ lại dữ liệu cũ.

### 1.1. Sơ đồ truy cập từ ứng dụng Java

```mermaid
flowchart LR
    S["Thiết bị / metrics exporter"] --> I["Ingest: validation, timestamps, tags"]
    I --> W["Kho chuỗi thời gian"]
    API["Java query API"] --> Q["Measurement + labels + [start,end)"]
    Q --> W
    W --> A["Lọc điểm và aggregate theo bucket"]
    A --> D["DTO: timestamp, value, quality"]
    D --> C["Dashboard / alert / báo cáo"]
```

Việc thu thập dữ liệu và API truy vấn có thể là hai luồng khác nhau. Một hệ thống có thể dùng Kafka/queue để nhận sự kiện, Redis cache cho biểu đồ nóng, Cassandra/MongoDB làm nguồn sự kiện gốc và TSDB làm **read model chuyên cho thời gian**. Phải xác định kho nào là **source of truth** và dữ liệu trong TSDB có thể trễ bao lâu.

## 2. Phép đo, nhãn và giá trị: không phải thứ gì cũng nên là label

Cùng một đại lượng có thể được quan sát ở nhiều series. Trong hệ thống metrics như Prometheus, một series được nhận diện bởi **tên metric + tập label values**. Trong InfluxDB, các khái niệm measurement, tag set và field key cùng timestamp tạo đường tổ chức dữ liệu đặc thù theo phiên bản engine; TimescaleDB dùng **bảng, cột và index SQL**.

Một cách nghĩ độc lập hệ thống:

```text
series identity ≈ measurement + label set (+ field key tùy TSDB)
point           = series identity + timestamp + value(s)
query           = measurement + label predicates + time window
```

Ví dụ:

```text
device_temperature{tenant="t1",device="d42",site="hcm"}
device_temperature{tenant="t1",device="d43",site="hcm"}
device_temperature{tenant="t2",device="d42",site="hn"}
```

Đây là **ba series khác nhau** vì bộ nhãn khác nhau. Nếu mỗi event có `eventId` riêng được lưu thành label, hệ thống có thể tạo **một series cho mỗi event**, thay vì một chuỗi điểm theo thiết bị.

### 2.1. Chọn label và field theo cách truy cập

| Thuộc tính | Có nên dùng label/tag? | Vì sao |
| --- | --- | --- |
| `environment=prod/staging` | Thường có | Giá trị ít, thường lọc/nhóm |
| `service=learning-api` | Thường có | Chiều truy vấn quan trọng |
| `region=ap-southeast-1` | Thường có | Giá trị ít, hữu ích cho dashboard |
| `deviceId` | Tùy loại TSDB và quy mô | Hữu ích để chọn thiết bị, nhưng có thể tạo rất nhiều series |
| `userId` | Rất thận trọng, nhất là Prometheus metrics | Giá trị tăng lớn, rủi ro cardinality và quyền riêng tư |
| `eventId` / `requestId` | **Không** nên là label của monitoring metric | Gần như giá trị duy nhất mỗi event |
| `rawPayload` / stack trace | Không | Payload lớn, không phục vụ nhóm/index |
| `value=26.4` | Không | Giá trị đo biến thiên liên tục, thuộc field/sample |
| `sensorModel` | Tùy độ chọn lọc | Nếu ít giá trị và thường lọc có thể là tag |

**Đừng đồng nhất** mọi TSDB: TimescaleDB có thể lưu `device_id` là cột và index tùy nhu cầu, còn Prometheus metrics có cảnh báo rất mạnh với label có hàng triệu giá trị. Khả năng lưu được dữ liệu không đồng nghĩa chi phí vận hành sẽ hợp lý.

### 2.2. Ước lượng cardinality

Giả sử một metric có các nhãn độc lập:

```text
environment:       3 giá trị
region:            6 giá trị
service:          40 giá trị
instance:         50 giá trị / service-region
status:            5 giá trị

Số series theo biên tối đa gần đúng
= 3 × 6 × 40 × 50 × 5
= 180.000 series
```

Đây là **ước lượng cận trên dựa trên tổ hợp**, không phải số chính xác nếu có tổ hợp không tồn tại. Thêm `requestId` với hàng triệu giá trị có thể biến thiết kế từ quản lý được thành cực kỳ tốn RAM/index/storage. Cardinality còn thay đổi theo **sự luân chuyển series (churn)**: container/pod/thiết bị mới xuất hiện liên tục tạo series mới dù tổng instance hoạt động tại một thời điểm không tăng.

### 2.3. Label còn là một vấn đề bảo mật

Nếu cho người dùng truyền nguyên văn biểu thức lọc label, họ có thể cố truy vấn tenant khác hoặc tạo query rộng. Dịch vụ Java phải nhận tenant từ auth context và xây **đường truy vấn được phép**, không cho client tùy ý chọn namespace/project/measurement và nhiều nhãn không giới hạn. Không ghi ID cá nhân vào label Prometheus nếu có thể thay bằng logging/tracing hoặc event storage.

## 3. Thời điểm quan sát, thời điểm nhận và múi giờ

Một hệ thống cảm biến có thể phát sinh dữ liệu tại `07:30:00Z` nhưng tới server lúc `07:31:15Z` do mất mạng. Hai thời điểm khác nhau:

- **Event time / observed_at:** khi phép đo thực sự xảy ra.
- **Ingest time / received_at:** khi backend nhận và lưu.
- **Processing time:** khi worker tính toán/aggregate.

Các phép tính như “nhiệt độ trung bình 07:30–07:35” thường dùng **event time**. Điều hành pipeline cần cả ingest time để phát hiện dữ liệu đến muộn và đo độ trễ ingest.

```mermaid
sequenceDiagram
    participant Sensor as Cảm biến d42
    participant Queue as Buffer/Queue
    participant Java as Java ingest service
    participant TS as TSDB
    Sensor->>Queue: Event observed_at=07:30:00Z
    Note over Queue: Mất mạng, dữ liệu đến muộn
    Queue->>Java: Receive at 07:31:15Z
    Java->>TS: Write event timestamp=07:30:00Z
    Note over TS: Bucket theo event time nếu hợp đồng yêu cầu
```

### 3.1. Dùng UTC và khoảng nửa mở

Với các truy vấn/thiết kế SQL và Flux trong bài, chọn hợp đồng thời gian:

\[
[start,\,end)
\]

Tức **bao gồm start, loại trừ end**. Ví dụ một ngày UTC:

```text
start = 2026-11-29T00:00:00Z
end   = 2026-11-30T00:00:00Z

Include: 2026-11-29T00:00:00Z
Include: 2026-11-29T23:59:59.999Z
Exclude: 2026-11-30T00:00:00Z
```

Ưu điểm: hai cửa sổ liên tiếp `[00:00, 01:00)` và `[01:00, 02:00)` **không trùng điểm ở ranh giới**. Khi UI dùng múi giờ `Asia/Ho_Chi_Minh`, ngày địa phương phải được chuyển sang **hai instant UTC tương ứng**; không giả định “00:00 UTC” là 00:00 địa phương.

**Chú ý khác biệt API:** Prometheus HTTP `query_range` đánh giá PromQL tại các thời điểm bước `start, start+step, ... ≤ end` (bao gồm mốc `end` nếu nằm đúng lưới bước); đây là *lưới thời điểm evaluation*, không hoàn toàn giống lọc raw points SQL bằng `ts < end`. Muốn trả đúng một hợp đồng API `[start,end)`, Java phải xác định/điều chỉnh lưới evaluation và xử lý ranh giới rõ ràng.

### 3.2. Không truyền timestamp dạng chuỗi mơ hồ

Tránh `2026-11-29 07:30` vì chưa có timezone. Trong Java, ưu tiên:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate localDay = LocalDate.of(2026, 11, 29);

Instant start = localDay.atStartOfDay(userZone).toInstant();
Instant end = localDay.plusDays(1)
    .atStartOfDay(userZone).toInstant();

// Với local day 2026-11-29 tại Việt Nam:
// start = 2026-11-28T17:00:00Z
// end   = 2026-11-29T17:00:00Z
```

Không tính ngày tiếp theo bằng `start.plus(Duration.ofDays(1))` nếu hợp đồng là **ngày địa phương ở khu vực có DST**; một ngày lịch có thể dài 23/25 giờ. Việt Nam hiện không đổi giờ theo DST, nhưng code nền tảng có thể phục vụ nhiều timezone.

## 4. Xác định truy vấn từ access pattern

Trước khi chọn TSDB, viết những câu hỏi API cần trả lời:

| Use case | Measurement | Labels/keys | Time window | Dạng kết quả |
| --- | --- | --- | --- | --- |
| Biểu đồ cảm biến | `device_temperature` | tenant + device | 24 giờ | 288 điểm trung bình 5 phút |
| P95 độ trễ API | `http_server_duration_seconds` / histogram phù hợp | service + region | 1 giờ | p95 theo mỗi phút |
| Tỷ lệ lỗi HTTP | `http_requests_total` | service + status | 15 phút | requests/sec |
| Hoạt động hoàn thành | `lesson_completed_events` | tenant + course | 7 ngày | số event theo giờ |
| Phát hiện thiết bị im lặng | `heartbeat` | tenant + device | 10 phút | thời điểm gần nhất |
| Xuất dữ liệu điều tra | `device_temperature` | một nhóm thiết bị xác định | một tháng | job có checkpoint, không phải HTTP 200 ms |

Mỗi API cần nêu **độ mới được chấp nhận**, số series tối đa, số raw points tối đa, cách xử lý missing data và độ phân giải. Một endpoint “lấy tất cả dữ liệu để Java tự tính” khó kiểm soát chi phí và kết quả.

### 4.1. Tránh truy vấn không có thời hạn

```text
SAI: SELECT tất cả value WHERE metric=temperature;
TỐT: SELECT temperature cho tenant=t1, device=d42,
     2026-11-29T00:00:00Z <= ts < 2026-11-30T00:00:00Z,
     bucket 5 phút, tối đa 288 điểm kết quả.
```

Ngay cả khi có time range, một query trên **mọi** device/tenant vẫn có thể đọc lượng dữ liệu rất lớn. Phải giới hạn cả **series scope** lẫn **time scope**.

## 5. Kiến trúc lựa chọn kho chuyên dụng

Không có một engine dùng chung một ngôn ngữ query cho tất cả TSDB. Ba hướng phổ biến:

| Kho | Mô hình truy cập | Điểm mạnh cần khai thác | Cần lưu ý |
| --- | --- | --- | --- |
| **TimescaleDB** (PostgreSQL extension) | SQL/JDBC, hypertable/chunks theo thời gian | SQL filtering/join, index, aggregate theo bucket, transaction PostgreSQL trong phạm vi hỗ trợ | Thiết kế chunk/index, retention, ingest throughput, SQL plan |
| **InfluxDB 2.x** | Measurement, tags, fields; line protocol + Flux | Ingest chuỗi thời gian, truy vấn theo measurement/tag/time, window aggregation | High tag cardinality, Flux/2.x lifecycle, phiên bản InfluxDB 3.x dùng API/ngôn ngữ khác |
| **Prometheus** | Metric name + label set; PromQL + HTTP API | Monitoring metrics, counter rate, alert/recording rules, query_range | Cardinality/churn; không phù hợp làm kho event nghiệp vụ theo user ID; retention/HA |
| **Cassandra** | Partition/bucket theo khóa và thời gian | Lượng event lớn với access pattern định trước | Tự thiết kế bucket, aggregation/retention và partition size |
| **MongoDB time series collections** | Measurement documents, metadata và time field | Tích hợp document model cùng ứng dụng, aggregation pipeline | Quy tắc metadata/index/schema/transaction phụ thuộc phiên bản |
| **Redis** | Cache kết quả biểu đồ hoặc latest value | Truy cập nhanh cho window đã tính | Không tự là nguồn giữ lịch sử dài hạn nếu không dùng kiểu/module phù hợp |

Trong module này, các mục MongoDB/Redis/Cassandra/Neo4j vẫn có vai trò riêng; ví dụ Neo4j lưu quan hệ tiên quyết giữa kỹ năng, không phải engine mặc định cho trung bình nhiệt độ 5 phút. Lựa chọn cần dựa vào **câu query thật, cardinality, độ mới, độ bền, vòng đời dữ liệu và chi phí vận hành**, không chỉ benchmark ingest có nhiều điểm/giây.

### 5.1. Luồng dữ liệu có nguồn chuẩn

```mermaid
flowchart LR
    A["Client / thiết bị / event producer"] --> B["Ingest + validation"]
    B --> C["Queue/outbox, eventId + version"]
    C --> D["Timeseries projection"]
    D --> E["Java query API [start,end)"]
    C --> F["Archive/source of truth"]
    E --> G["Dashboard"]
    D -. "replay/đối soát" .-> F
```

Nếu TSDB là nguồn chuẩn, cần backup/retention và recovery phù hợp. Nếu TSDB là projection có thể rebuild, cần lưu watermark, event ID và cách replay trong thời hạn retention. **Không** suy một lần ghi thành công ở TSDB làm các transaction trong MongoDB, Cassandra, Redis hoặc Neo4j tự commit.

## 6. TimescaleDB: bảng và hypertable cho dữ liệu đo

Ví dụ sử dụng TimescaleDB 2.x theo cú pháp hypertable hiện đại; kiểm tra edition/phiên bản extension đang chạy. Bảng lưu một điểm theo timestamp và event ID:

```sql
CREATE TABLE telemetry_points (
    tenant_id     text NOT NULL,
    device_id     text NOT NULL,
    metric_name   text NOT NULL,
    ts            timestamptz NOT NULL,
    event_id      uuid NOT NULL,
    value_double  double precision NOT NULL,
    unit          text NOT NULL,
    attributes    jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (tenant_id, device_id, metric_name, ts, event_id)
);

-- API hypertable hiện đại; kiểm tra version extension.
SELECT create_hypertable(
    'telemetry_points',
    by_range('ts'),
    if_not_exists => TRUE
);
```

**Hai ý quan trọng:**

- `ts` là thời điểm event ở UTC về mặt ứng dụng, lưu bằng kiểu `timestamptz`. PostgreSQL lưu instant, hiển thị theo timezone của session.
- Hypertable chia dữ liệu theo các chunk thời gian. Truy vấn có `ts >= start AND ts < end` có thể giảm tập chunk cần xem (*chunk pruning*), trong khi query thiếu điều kiện thời gian có thể chạm rất nhiều chunk.

PK chứa `ts` vì unique index trên hypertable thời gian phải bao gồm các cột partitioning liên quan theo quy tắc TimescaleDB. `event_id` giúp phân biệt hai event cùng timestamp cho một metric/device và hỗ trợ chống trùng khi replay; **không** đồng nghĩa event ID duy nhất toàn bảng nếu PK còn các cột khác.

### 6.1. Chỉ mục cho access pattern

```sql
CREATE INDEX telemetry_lookup_time
ON telemetry_points (
    tenant_id, device_id, metric_name, ts DESC, event_id DESC
);
```

Index này phục vụ truy vấn lọc equality tenant/device/metric rồi đọc theo thời gian, nhưng trùng một phần với index backing PK. Cần dùng `EXPLAIN (ANALYZE, BUFFERS)` trong môi trường thử nghiệm để quyết định liệu index bổ sung có đáng chi phí ghi/lưu trữ không; **không tạo mọi index gợi ý chỉ vì nhìn giống access pattern**.

Nếu muốn tìm `metric_name` theo mọi device của tenant, đường index trên còn tùy độ chọn lọc và thứ tự cột; có thể cần một read model/index khác. Trong TimescaleDB, ngoài time chunk pruning, cách query sử dụng index vẫn theo nguyên tắc PostgreSQL planner.

### 6.2. Truy vấn một series trong khoảng nửa mở

```sql
SELECT ts, event_id, value_double, unit
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = $3
  AND ts >= $4
  AND ts < $5
ORDER BY ts ASC, event_id ASC
LIMIT $6;
```

Cú pháp `$1...$6` biểu diễn PostgreSQL parameters ở ví dụ SQL; trong Java JDBC `PreparedStatement` dùng dấu `?`. Giới hạn số raw points tránh trả hàng trăm nghìn điểm chỉ để vẽ biểu đồ rộng 1.000 pixel.

## 7. Từ raw points đến bucket: phép toán phải phù hợp loại metric

Truy vấn biểu đồ 24 giờ thường không cần trả tất cả sample 10 giây. Một cách phổ biến là **time bucketing/downsampling**: gom các điểm vào các khoảng 5 phút.

```sql
SELECT
    time_bucket('5 minutes', ts) AS bucket_start,
    avg(value_double) AS avg_celsius,
    min(value_double) AS min_celsius,
    max(value_double) AS max_celsius,
    count(*) AS sample_count
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = 'device_temperature'
  AND ts >= $3
  AND ts < $4
GROUP BY bucket_start
ORDER BY bucket_start;
```

`time_bucket` thuộc TimescaleDB extension. Khoảng query nửa mở và bucket theo thời gian UTC giúp xác định ranh giới; với nghiệp vụ bucket theo ngày địa phương, cần xử lý timezone/origin rõ ràng thay vì “cộng 24 giờ” tùy tiện.

### 7.1. Gauge, counter và event không cùng aggregation

| Dạng metric | Ví dụ | Phép toán hay dùng | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Gauge** | Nhiệt độ, CPU %, dung lượng hiện tại | `avg`, `min`, `max`, last sample | Cộng mọi sample thành tổng nhiệt độ |
| **Counter** tăng dần | Tổng số request từ lúc process chạy | `rate`/`increase` có xử lý reset | Lấy trung bình giá trị tích lũy để suy số request |
| **Event** | Một bài học hoàn thành | `count` theo bucket, dedupe event ID | Đếm retry duplicate như event mới |
| **Histogram** | Phân bố latency request | bucket/quantile phù hợp | Tính trung bình các percentile của nhiều nhóm |
| **State change** | Thiết bị chuyển OFFLINE | last-known state, khoảng trạng thái | `avg` trên mã trạng thái như số liên tục |

**Không** dùng cùng một phép `avg` cho mọi đại lượng. Khi query tổng số HTTP requests theo phút, counter có thể reset sau restart; hiệu giữa hai sample âm không có nghĩa server “phục vụ -100 request”. Prometheus có `rate`/`increase` giải quyết nhiều tình huống counter reset theo mô hình của nó.

### 7.2. Missing samples không phải zero

Nếu sensor mất mạng 10 phút, khoảng đó có thể không có sample. Trả về `0°C` là kết luận sai nếu chưa đo được. Các chính sách có thể gồm:

- Giữ khoảng trống/null để UI thể hiện missing data.
- Carry-forward giá trị gần nhất **chỉ khi** nghiệp vụ cho phép và có giới hạn freshness.
- Linear interpolation cho một số phân tích kỹ thuật, **không** áp cho counter/event tùy tiện.
- Trả thêm `sample_count`/`quality` để người đọc phân biệt trung bình trên 1 sample và 30 samples.

Một bucket trung bình hợp lệ về cú pháp SQL vẫn có thể **không đủ chất lượng đo**. API cần công bố ý nghĩa của xử lý missing/outlier.

## 8. Java JDBC truy vấn TimescaleDB có giới hạn

Vì TimescaleDB tương thích PostgreSQL ở nhiều mặt, Java có thể dùng JDBC, HikariCP và `PreparedStatement` theo nguyên tắc quen thuộc. Ví dụ dưới minh họa **một time range**, không tạo pool mới theo request:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

record Sample(Instant time, double value, String unit) {}

final class TimeSeriesRepository {
    private final DataSource dataSource;

    TimeSeriesRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<Sample> findRaw(
            String tenantId,
            String deviceId,
            String metricName,
            Instant startInclusive,
            Instant endExclusive,
            int requestedLimit) throws SQLException {

        if (startInclusive == null || endExclusive == null ||
            !startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException("Invalid range");
        }

        int limit = Math.min(Math.max(1, requestedLimit), 1000);

        String sql = """
            SELECT ts, value_double, unit
            FROM telemetry_points
            WHERE tenant_id = ?
              AND device_id = ?
              AND metric_name = ?
              AND ts >= ?
              AND ts < ?
            ORDER BY ts ASC, event_id ASC
            LIMIT ?
            """;

        List<Sample> result = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, deviceId);
            statement.setString(3, metricName);
            statement.setObject(4,
                OffsetDateTime.ofInstant(
                    startInclusive, ZoneOffset.UTC));
            statement.setObject(5,
                OffsetDateTime.ofInstant(
                    endExclusive, ZoneOffset.UTC));
            statement.setInt(6, limit);
            statement.setQueryTimeout(2);

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    result.add(new Sample(
                        rs.getObject(
                            "ts", OffsetDateTime.class).toInstant(),
                        rs.getDouble("value_double"),
                        rs.getString("unit")
                    ));
                }
            }
        }
        return List.copyOf(result);
    }
}
```

**Điều đã được bảo vệ và chưa được bảo vệ:**

1. Query có tenant, device, metric và `[start,end)`, không quét lịch sử tùy ý.
2. `PreparedStatement` bind data, không ghép user input vào SQL.
3. `LIMIT 1000` bảo vệ số rows trả, **không bảo đảm** query luôn chỉ đọc 1000 row hoặc dưới 2 giây khi kế hoạch index kém.
4. `setQueryTimeout(2)` là giới hạn theo khả năng driver/JDBC; cần overall HTTP deadline, pool acquire timeout, cancellation và retry budget.
5. `tenantId` phải xuất phát từ auth context, và có thể cần row-level security/role phù hợp; ví dụ này **chưa** bao gồm cơ chế auth hoàn chỉnh.
6. Hàm đọc này chỉ lấy **1.000 sample đầu theo thứ tự tăng**, chưa phải pagination đầy đủ cho export. Với nhiều điểm cần cursor/keyset, không tăng LIMIT đến hàng triệu.
7. Nếu `value_double` có thể null hoặc kiểu dữ liệu đặc biệt, cần mapping nullable và quality policy; ví dụ schema đã đặt `NOT NULL`.

### 8.1. Keyset pagination theo time + event ID

`OFFSET` lớn thường buộc engine đi qua nhiều hàng trước khi bỏ chúng. Với `ORDER BY ts ASC, event_id ASC`, có thể lưu cursor gồm `lastTs` và `lastEventId`:

```sql
SELECT ts, event_id, value_double
FROM telemetry_points
WHERE tenant_id = $1
  AND device_id = $2
  AND metric_name = $3
  AND ts >= $4 AND ts < $5
  AND (ts, event_id) > ($6, $7)
ORDER BY ts ASC, event_id ASC
LIMIT $8;
```

Cursor này dùng khi đã nhận được page trước; page đầu **bỏ điều kiện cursor**. Có thể cần encode/sign/encrypt cursor HTTP gắn tenant/device/metric/range, và xử lý bản ghi đến muộn giữa các page. Keyset pagination không tự tạo snapshot bất biến, nhưng tránh offset-skip đắt đỏ trong nhiều bài toán.

## 9. InfluxDB 2.x: measurement, tags, fields và timestamp

InfluxDB có line protocol: một điểm đo gồm measurement, tag set, field set và timestamp. Ví dụ:

```text
device_temperature,tenant=t1,device=d42,site=hcm value=26.4 1795937400000000000
```

Dòng này minh họa **cấu trúc** `measurement,tags fields timestamp`; timestamp dạng số có thể là **nanoseconds** nếu protocol được cấu hình precision ns (giá trị số ở đây chỉ dùng để minh họa, không được suy nó tương ứng chính xác với thời điểm từ văn bản). Trong Java nên dùng `Instant` và chỉ định `WritePrecision` rõ thay vì tự nhân timestamp thiếu kiểm tra.

**Khác biệt tag và field trong mô hình InfluxDB 2.x:**

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Measurement | `device_temperature` | Loại phép đo |
| Tag | `tenant=t1`, `device=d42` | Đặc tính định danh series và lọc/nhóm hiệu quả |
| Field | `value=26.4` | Giá trị phép đo cần tính toán |
| Timestamp | `2026-11-29T07:30:00Z` | Vị trí trong chuỗi thời gian |
| Bucket | `telemetry-retained-30d` | Phạm vi lưu trữ và retention do InfluxDB quản lý |
| Organization | `learning-platform` | Phạm vi quản trị/query/ủy quyền theo InfluxDB 2.x |

Trong InfluxDB 2.x, tag được dùng nhiều cho điều kiện lọc/nhóm; biến mọi event ID thành tag có thể khiến **series cardinality** tăng rất mạnh. Field không được lập chỉ mục giống tag theo mọi phiên bản/engine; không xem chúng hoán đổi cho nhau. Những khác biệt với **InfluxDB 3.x** (engine/ngôn ngữ SQL/InfluxQL và API tương ứng) cần được đánh giá riêng, không copy Flux query của 2.x rồi khẳng định chạy mọi phiên bản.

### 9.1. Truy vấn Flux theo measurement, tag và range

```flux
from(bucket: "telemetry-retained-30d")
  |> range(
       start: 2026-11-29T00:00:00Z,
       stop:  2026-11-30T00:00:00Z
     )
  |> filter(fn: (r) =>
       r._measurement == "device_temperature" and
       r._field == "value" and
       r.tenant == "t1" and
       r.device == "d42"
     )
  |> aggregateWindow(
       every: 5m,
       fn: mean,
       createEmpty: false
     )
  |> yield(name: "mean_5m")
```

Trong Flux, `range(start, stop)` lấy **start inclusive, stop exclusive**; `_measurement` và `_field` lọc loại phép đo và field, còn `tenant`/`device` là các tag được ghi cùng point. `aggregateWindow` nhóm theo từng cửa sổ thời gian và giữ các group keys có liên quan; nếu còn nhiều series khác nhau do các tag khác, có thể nhận **nhiều bảng/series** thay vì một chuỗi được hợp nhất.

Đừng cho client đưa **raw Flux expression** vào endpoint. Flux là ngôn ngữ query, không phải một giá trị được bind như JDBC `?`. Server nên chọn query template và xác thực/escape các giá trị truyền vào, hoặc dùng query API/AST/pattern phù hợp và quyền bucket tối thiểu.

### 9.2. Truy vấn nhiều tag có thể tạo nhiều group

Nếu không lọc `device`, Flux có thể giữ từng device thành một group khác nhau. `aggregateWindow(mean)` thường tạo **trung bình mỗi device**, không mặc nhiên là một trung bình gộp toàn tenant. Nếu nghiệp vụ yêu cầu một giá trị tổng hợp trên tất cả thiết bị, phải **thay đổi group keys/aggregation semantics** chủ động và xét trọng số điểm đo.

Không lấy trung bình đơn giản của các trung bình theo device nếu mỗi device có số samples khác nhau, trừ khi muốn mỗi device có trọng số bằng nhau theo yêu cầu nghiệp vụ.

## 10. Java InfluxDB 2.x: ghi và đọc với API có phạm vi rõ

Java client cho InfluxDB 2.x thường có package `com.influxdb.client`. Ví dụ giả định đã có token, organization, bucket từ secret/config; không hardcode token vào source:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;

String url = config.influxUrl();       // ví dụ https://influx.example
char[] token = config.influxToken();   // secret, không log
String org = config.influxOrg();
String bucket = config.influxBucket();

try (InfluxDBClient client =
         InfluxDBClientFactory.create(url, token, org, bucket)) {

    Point point = Point.measurement("device_temperature")
        .addTag("tenant", "t1")
        .addTag("device", "d42")
        .addTag("site", "hcm")
        .addField("value", 26.4)
        .time(Instant.now().toEpochMilli(), WritePrecision.MS);

    WriteApiBlocking write = client.getWriteApiBlocking();
    write.writePoint(bucket, org, point);
}
```

**Giải thích:**

- `Point` giúp tạo line protocol đúng format và escape các thành phần thay vì tự ghép chuỗi không kiểm soát.
- Timestamp ở đây dùng **ingest/observed time hiện tại chỉ để demo**; production nên lấy event time từ dữ liệu đã xác thực, xử lý clock skew và late arrivals.
- `addTag("device",...)` tạo label chọn series. Với hàng triệu device, phải tính trước cardinality và throughput.
- `WriteApiBlocking` phù hợp demo/đường đồng bộ; ingestion lớn có thể cần batching và backpressure với API async theo client/version. Không dùng blocking ghi từng điểm trong callback HTTP nóng nếu không có budget.
- Tạo InfluxDB client ở composition root và đóng khi shutdown trong production; `try-with-resources` ở đây minh họa lifecycle của một demo độc lập.
- Đảm bảo token chỉ được cấp quyền bucket cần thiết. Một write thành công không bảo đảm projector/alerts đã đọc hoặc các kho khác đã cập nhật.

### 10.1. Query từ Java: giữ window và group rõ ràng

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import java.util.List;

String flux = """
    from(bucket: "telemetry-retained-30d")
      |> range(start: 2026-11-29T00:00:00Z,
                stop: 2026-11-30T00:00:00Z)
      |> filter(fn: (r) =>
           r._measurement == "device_temperature" and
           r._field == "value" and
           r.tenant == "t1" and
           r.device == "d42")
      |> aggregateWindow(every: 5m,
           fn: mean, createEmpty: false)
    """;

List<FluxTable> tables = client.getQueryApi().query(flux, org);

for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        // record.getTime() cho timestamp;
        // record.getValue() cho giá trị (kiểm tra kiểu/null).
    }
}
```

`client` và `org` là các dependency đã cấu hình từ ví dụ trước; snippet tập trung vào truy vấn. `getQueryApi().query` có thể materialize kết quả trong Java theo implementation. **Không** chạy query toàn bucket với thời gian vô hạn rồi gom mọi table/record vào heap; cần time window, lượng series và hàng trả về hữu hạn, timeout và tùy chọn streaming khi quy mô lớn.

**Bảo mật:** trong snippet, giá trị tag được cố định để dễ đọc. Khi nhận giá trị động, không ghép raw input vào Flux; áp allowlist/bộ dựng expression an toàn và quyền bucket/tenant. API surface của InfluxDB 2.x và 3.x khác nhau; ví dụ này không bảo đảm dùng nguyên cho 3.x.

## 11. Prometheus: metric + label set và PromQL theo cửa sổ

**Prometheus** là kho time-series và hệ truy vấn đặc biệt phổ biến cho **monitoring/alerting**, không phải nơi tự nhiên để lưu từng sự kiện nghiệp vụ gắn với `userId`/`eventId` vô hạn. Mỗi series thường là **metric name + tập labels**; samples gồm giá trị số và timestamp.

Ví dụ một metric counter:

```text
http_requests_total{
  service="learning-api",
  environment="prod",
  status="200",
  region="ap-southeast-1"
}
```

Sự kết hợp mỗi label value tạo series khác nhau. Nếu `user_id` được đưa vào nhãn, số series tăng theo số user và churn, làm khó lưu trữ và query. Chọn nhãn hữu hạn như service, route đã chuẩn hóa, status code group, environment; **không đặt request ID hoặc raw URL có ID biến thiên thành label**.

### 11.1. Query gauge trong 5 phút gần thời điểm đánh giá

```promql
avg_over_time(
  device_temperature_celsius{
    tenant="t1",
    device="d42"
  }[5m]
)
```

Biểu thức tính trung bình các samples trong **5 phút nhìn ngược từ từng thời điểm evaluation**. Nếu gọi `query_range` với step 1 phút, ta nhận **các cửa sổ trượt 5 phút chồng lấn nhau**, không phải 5 phút/bucket rời nhau như một câu `GROUP BY time_bucket('5 minutes', ...)` mặc định.

Một điểm quan trọng về ý nghĩa toán học: trung bình theo samples cho thiết bị cập nhật không đều **không mặc nhiên bằng trung bình có trọng số theo thời gian**. Nếu sensor mất mẫu hoặc tần suất gửi thay đổi, phải xác định cách tính phù hợp nghiệp vụ.

### 11.2. Counter: tính tốc độ thay vì lấy trung bình mức tích lũy

```promql
sum by (service) (
  rate(
    http_requests_total{
      service="learning-api",
      environment="prod"
    }[5m]
  )
)
```

`rate` ước lượng tốc độ tăng counter theo **giây** từ samples trong cửa sổ 5 phút và có xử lý reset counter theo semantics PromQL. `sum by (service)` cộng các tốc độ của những series khác nhau (instance/status/region) để được tổng theo service.

**Đừng lấy `avg_over_time(http_requests_total[5m])` rồi xem là requests/second.** Giá trị counter là mức tổng lũy kế, không phải rate. Khi cần số request tăng trong một cửa sổ, dùng `increase` (và hiểu cơ chế ngoại suy của PromQL) hoặc thiết kế aggregate sự kiện phù hợp.

Thứ tự xử lý quan trọng: trong phần lớn tình huống, áp `rate` **trước** `sum` để engine nhận diện reset của từng counter series. `rate(sum(http_requests_total)[5m])` không đơn giản tương đương và nhiều hình thức không hợp lệ về kiểu range-vector nếu viết như vậy.

### 11.3. Histogram latency và p95

Với **classic histogram** được instrument tạo các series `_bucket` có label `le`:

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(
      http_server_request_duration_seconds_bucket{
        service="learning-api"
      }[5m]
    )
  )
)
```

`histogram_quantile` tính xấp xỉ phân vị từ các bucket của classic histogram. Nếu ứng dụng dùng **native histogram** hoặc metric name/instrumentation khác, biểu thức phải được điều chỉnh cho loại histogram và phiên bản Prometheus. **Không** cộng/trung bình p95 của nhiều instance rồi coi đó là p95 tổng chính xác; phân vị không cộng gộp theo cách đó.

### 11.4. Những phép nhóm thường dùng trong PromQL

| Mục tiêu | PromQL minh họa | Cảnh báo |
| --- | --- | --- |
| CPU từng instance | `process_cpu_seconds_total{service="learning-api"}` | Đây là counter thời gian CPU; muốn tỷ lệ CPU phải tính `rate` |
| Tốc độ request theo service | `sum by(service)(rate(http_requests_total[5m]))` | Nhãn có cardinality lớn làm sum đắt |
| Số instance đang phục vụ | `count by(service)(up{job="learning-api"})` | `up=0` vẫn là series; muốn số healthy dùng `sum by(service)(up{...})` khi có label |
| Nhiệt độ trung bình từng thiết bị | `avg_over_time(device_temperature_celsius[5m])` | Window trượt theo evaluation step |
| Số mẫu trong 5 phút | `count_over_time(device_temperature_celsius[5m])` | Đếm samples, không phải số event đã dedupe |

Các metric names và labels trong ví dụ là **giả định** của ứng dụng. Chúng phải khớp exporter/instrumentation thực tế. Prometheus còn có semantics về stale/missing series và khoảng scrape; không suy “không có sample” nghĩa giá trị bằng 0.

## 12. HTTP `query_range`: thời điểm đánh giá và độ phân giải

Prometheus HTTP API có endpoint:

```text
GET /api/v1/query_range
  ?query=<encoded PromQL>
  &start=<RFC3339 or Unix timestamp>
  &end=<RFC3339 or Unix timestamp>
  &step=<duration or seconds>
```

Trong đó:

- `query` là biểu thức PromQL **đã URL-encode**, không phải raw string do user tự gửi.
- `start` là thời điểm evaluation đầu tiên.
- `end` là thời điểm evaluation cuối được yêu cầu; điểm ở `end` có thể xuất hiện nếu nằm trên lưới step.
- `step` là khoảng cách giữa các lần evaluation. Thời gian quá dài + step quá nhỏ tạo rất nhiều điểm trả về.

Ví dụ: cửa sổ 24 giờ, step 60 giây tạo khoảng **1.441 evaluation timestamps** nếu bao gồm cả hai đầu và toàn bộ step khớp. Nếu API ứng dụng muốn tối đa 1.440 mẫu và hợp đồng `[start,end)`, cần chủ động chọn `endExclusive - step` hoặc lọc những evaluation timestamps `< endExclusive`, đồng thời xét tính căn chỉnh lưới thời gian. Không được áp công thức máy móc khi step không chia hết duration.

### 12.1. Hợp đồng phản hồi API

Một response thành công điển hình (lược bớt):

```json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "service": "learning-api"
        },
        "values": [
          [1795900000, "12.4"],
          [1795900060, "13.1"]
        ]
      }
    ]
  }
}
```

Số epoch ở đây minh họa cấu trúc JSON; không dùng để suy giá trị thời điểm từ nội dung bài. Sample value được trả dưới dạng **chuỗi** trong JSON để hỗ trợ biểu diễn các giá trị đặc biệt. Trong Java cần parse cả `NaN`/`+Inf`/`-Inf` và thiếu samples theo ngữ nghĩa UI. `resultType` có thể khác giữa instant query và range query; không ép response bất kỳ thành matrix.

Một HTTP 200 không miễn việc kiểm tra JSON `status`/`errorType`/`error` theo API. Dữ liệu có thể còn warnings/infos tùy version; log chúng ở mức phù hợp và không trả raw query/địa chỉ máy chủ nhạy cảm cho end user.

### 12.2. Java 17 HttpClient gọi Prometheus an toàn theo template

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;

final class PrometheusReader {
    private final HttpClient http;
    private final URI baseUri;

    PrometheusReader(HttpClient http, URI baseUri) {
        this.http = http;
        this.baseUri = baseUri; // trusted config, không nhận từ user
    }

    String queryRequestRate(
            String service,
            Instant start,
            Instant end,
            Duration step)
            throws IOException, InterruptedException {

        if (!service.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException("Invalid service label");
        }
        if (!start.isBefore(end) ||
            Duration.between(start, end).compareTo(
                Duration.ofHours(24)) > 0 ||
            step.compareTo(Duration.ofSeconds(30)) < 0 ||
            step.compareTo(Duration.ofMinutes(15)) > 0) {
            throw new IllegalArgumentException("Invalid query range");
        }

        String promql = """
            sum by (service) (
              rate(http_requests_total{
                service="%s"
              }[5m])
            )
            """.formatted(service);

        // Vì query_range gồm cả mốc end nếu có evaluation ở đó,
        // API gọi này tự định nghĩa end là mốc evaluation cuối,
        // không quảng cáo end-exclusive cho response thô.
        String queryParams =
              "query=" + encode(promql)
            + "&start=" + encode(start.toString())
            + "&end=" + encode(end.toString())
            + "&step=" + encode(step.toSeconds() + "s");

        URI endpoint = baseUri.resolve(
            "/api/v1/query_range?" + queryParams);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                "Prometheus HTTP status " + response.statusCode());
        }
        return response.body();
        // Production: parse JSON, verify status=success,
        // validate resultType, series count, values and warnings.
    }

    private static String encode(String value) {
        return URLEncoder.encode(
            value, StandardCharsets.UTF_8);
    }
}
```

**Giới hạn cần nắm:**

1. `baseUri` phải là URL được cấu hình và cho phép; không nhận từ user để tránh SSRF.
2. Truy vấn PromQL được dựng theo **template cố định**, với `service` giới hạn ký tự; không cho client gửi raw PromQL tùy ý.
3. Code trả raw JSON để minh họa HTTP, **chưa phải adapter hoàn chỉnh**: production cần parse/sanitize và áp max series, max datapoints, response bytes, deadline tổng, error taxonomy.
4. `HttpRequest.timeout` không thay overall HTTP deadline, retries, queue/pool và thời gian chuyển JSON thành DTO.
5. Truy vấn có nhiều labels/series trả về có thể rất lớn dù chỉ có 1.441 evaluation timestamps. Cần giới hạn **số series** ngoài **số bước thời gian**.
6. API này không biến data scrape thành transaction; hai lần query có thể ra dữ liệu khác nhau khi samples mới tới, staleness hoặc recording rules thay đổi.

### 12.3. Prometheus không thay kho event nghiệp vụ

Metric `lesson_completions_total{course="c17"}` hữu ích cho alert/trend; nhưng nếu cần liệt kê **ai đã hoàn thành bài nào**, chính xác một lần theo `eventId`, có audit và rollback, cần nguồn event/transaction phù hợp như MongoDB/Cassandra/SQL hoặc event store, không gán `userId` và `eventId` vào nhãn Prometheus.

## 13. Thiết kế API Java thống nhất: DTO thay vì rò chi tiết engine

Dù TimescaleDB, InfluxDB và Prometheus khác query language, API phía product có thể trả các DTO thống nhất **khi ý nghĩa số liệu tương thích**:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

record MetricSelector(
    String metric,
    Map<String, String> labels
) {}

record TimeWindow(
    Instant startInclusive,
    Instant endExclusive
) {}

record TimePoint(
    Instant bucketStart,
    Double value,
    Long sampleCount,
    String quality
) {}

record TimeSeriesPage(
    MetricSelector selector,
    TimeWindow window,
    String unit,
    String aggregation,
    List<TimePoint> points,
    String nextCursor
) {}
```

**Hợp đồng đề xuất:**

- `metric` được chọn trong một **catalog/allowlist** (loại metric, đơn vị, aggregation hợp lệ).
- `labels` không phải một map tùy ý từ request; server chỉ chấp nhận tập key/values đã định nghĩa, với tenant từ auth context.
- `window` có start/end rõ và giới hạn độ dài theo loại metric, retention và quyền.
- `aggregation` phải có kiểu phù hợp: mean/min/max cho gauge, rate/increase cho counter, count cho event.
- `points` giới hạn số lượng và bytes, có mốc bucket UTC và metadata quality.
- `nextCursor` chỉ có ý nghĩa khi API **thật sự có cơ chế pagination**; không giả cursor cho một query chỉ trả aggregate 288 điểm.
- `sampleCount` có thể không khả dụng hoặc có ý nghĩa khác tùy backend; không invent giá trị nếu backend chưa trả.

### 13.1. Validation trước query

Ví dụ request:

```json
{
  "metric": "device_temperature",
  "device": "d42",
  "start": "2026-11-28T07:30:00Z",
  "end": "2026-11-29T07:30:00Z",
  "resolutionSeconds": 300,
  "aggregation": "avg"
}
```

Hãy xác minh:

1. Người dùng có quyền xem device `d42` trong tenant từ auth context.
2. Metric có tồn tại trong catalog và device có quyền đọc.
3. `end > start`, và khoảng thời gian không vượt retention/chính sách.
4. `resolutionSeconds` trong dải cho phép; không cho `resolution=1ms` trên 1 năm.
5. Số điểm mong muốn ≈ `ceil(duration/resolution)` nằm dưới max datapoints.
6. Số series (nếu query wildcard) nằm dưới max series và memory.
7. Aggregation/đơn vị phù hợp loại metric; tránh cộng gauge hoặc lấy mean counter raw.
8. Độ mới/consistency và missing-data policy được công bố.

### 13.2. Phép đo là API, không chỉ là tên field

Một metric catalog tối thiểu có thể ghi:

| Metric | Loại | Unit | Label keys cho phép | Aggregations |
| --- | --- | --- | --- | --- |
| `device_temperature` | gauge | °C | tenant, device, site | avg/min/max/last |
| `http_requests_total` | counter | requests | service, region, status | rate/increase |
| `lesson_completed_event` | event | events | tenant, course | count |
| `cpu_usage_percent` | gauge | % | cluster, node | avg/max |
| `request_latency` | histogram | seconds | service, route-template | p50/p95/p99 theo histogram semantics |

Có catalog giúp tránh người dùng chọn metric tùy ý tạo query quá rộng, lẫn lộn unit hoặc truy cập series chứa nhãn ngoài quyền.

## 14. Lựa chọn độ phân giải: số điểm trên biểu đồ không phải số raw samples

Với một thiết bị gửi mỗi 10 giây:

- Một giờ có khoảng 360 samples.
- Một ngày có khoảng 8.640 samples.
- 30 ngày có khoảng 259.200 samples.

Nếu biểu đồ hiển thị tối đa 1.000 pixel ngang, không nhất thiết cần trả 259.200 điểm cho một device. Có thể chọn buckets 5 phút hoặc 15 phút và trả count/min/max/avg để giữ thông tin quan trọng. Nhưng **downsampling mất thông tin**: một spike nhiệt độ trong 1 phút có thể bị mean 15 phút che đi. Với cảnh báo vượt ngưỡng, cần giữ `max` hoặc raw window phù hợp.

### 14.1. Ước lượng số điểm trả về

Đặt:

- `W` = độ dài cửa sổ tính bằng giây.
- `r` = độ phân giải bucket tính bằng giây.
- `S` = số series được phép trả.

Ước lượng số điểm:

\[
P \approx S \cdot \left\lceil \frac{W}{r} \right\rceil
\]

Ví dụ 20 devices × 24 giờ × độ phân giải 5 phút:

\[
P \approx 20 \times \frac{86\,400}{300} = 5\,760
\]

Đó mới là **số điểm kết quả**, chưa tính số raw samples phải đọc, bytes series metadata và thời gian aggregate. Nếu cho phép 50.000 devices cùng lúc, kết quả có thể lên tới 14,4 triệu điểm ở cùng độ phân giải — không phù hợp với đa số HTTP dashboard.

### 14.2. Cơ chế chọn resolution tự động

API có thể chọn độ phân giải từ tập:

```text
1m, 5m, 15m, 1h, 1d
```

với điều kiện `numberOfBuckets × maxSeries ≤ responsePointBudget`. Nhưng phải để người dùng biết resolution thực được chọn; không âm thầm trả điểm 1 giờ khi UI nhãn là mỗi phút. Nếu cần so sánh nhiều series, các bucket phải có cùng ranh giới và timezone semantics.

### 14.3. Không downsample bất kỳ metric thành một scalar

Histogram latency có thể cần buckets/native histogram data để tái tính percentile đúng; không thể lấy `avg(p95)` của 10 instance rồi gọi là global p95. Counter cần rate/increase xử lý reset, không lấy mean các giá trị tích lũy. Event count cần loại trùng theo event ID ở nguồn nếu at-least-once delivery.

## 15. Ingest: event-time, retry, dedupe và dữ liệu đến muộn

Một thiết bị có thể phát lại event sau khi mạng khôi phục. Nếu service nhận hai lần cùng payload, kết quả lưu phụ thuộc key/engine:

| Engine | Điều cần xác minh khi replay |
| --- | --- |
| **TimescaleDB** | Có PK/unique constraint chứa khóa event cần dedupe? `INSERT ... ON CONFLICT` có policy đúng? |
| **InfluxDB 2.x** | Điểm có cùng measurement/tag set/timestamp và field keys có thể hợp nhất/ghi đè theo semantics của engine; không coi đây là exactly-once cho mọi payload |
| **Prometheus** | Samples thường đến qua scrape/remote-write; duplicate/out-of-order timestamps có quy tắc ingest riêng theo receiver/version |
| **Cassandra** | Partition/time bucket, timestamp và TTL/tombstone semantics cần xét khi replay |
| **MongoDB time series** | Cần kiểm tra khả năng unique/dedup trên schema/collection theo version, không giả index tùy ý luôn hỗ trợ |
| **Redis cache** | Retry ghi cache có thể làm bản cũ thắng bản mới nếu không dùng version/checkpoint |

### 15.1. Khác biệt giữa event ID và series identity

`eventId=e900` giúp phân biệt **hai lần gửi cùng sự kiện**. Nó không nhất thiết phải là **tag** của time series. Trong PostgreSQL/TimescaleDB có thể lưu event ID làm cột và tạo ràng buộc trong phạm vi keys; trong InfluxDB 2.x cần thiết kế khả năng đối soát/idempotency ngoài đường ghi raw point khi muốn exactly-once semantics; với Prometheus không dùng event ID thành label.

### 15.2. Dữ liệu đến muộn và bucket bị thay đổi

```text
T0: 10:00 bucket được tính từ các điểm đã nhận.
T1: 10:04 dashboard đã đọc mean của 10:00–10:05.
T2: 10:07 event observed_at=10:02 mới tới.
T3: Mean của 10:00–10:05 cần tính lại hoặc đánh dấu finality.
```

Nếu dashboard cần số liệu **gần thời gian thực**, chấp nhận bucket gần hiện tại là provisional. Nếu báo cáo phải chính xác, dùng watermark/late-arrival window, recompute/refresh aggregate theo engine và checkpoint, không giả bucket đã đóng là bất biến khi còn event tới muộn.

### 15.3. Đồng hồ thiết bị lệch

Không chấp nhận mọi timestamp từ client vô điều kiện:

- Timestamp quá xa tương lai có thể khiến điểm nằm ngoài dashboard và làm hỏng cảnh báo.
- Timestamp quá cũ có thể nằm ngoài retention hoặc chèn sửa một báo cáo đã chốt.
- Sensor mất GPS/NTP có thể phát dữ liệu sai ngày.
- Hai point khác nhau có thể có cùng timestamp; cần định nghĩa tie-break/event ID/dedupe.
- Ingestion nên lưu observed_at, received_at và quality khi sản phẩm cần kiểm toán.

Một policy có thể là từ chối, đưa vào quarantine, hoặc chấp nhận kèm quality flag tùy nghiệp vụ; không thay observed_at bằng ingest time mà không ghi nhận bản gốc nếu phải tra cứu lịch sử.

## 16. Retention, nén và aggregate không thể thay thế nhau

Một kho time-series thường lưu:

1. **Raw samples** cho thời gian ngắn, ví dụ 30 ngày.
2. **Rollup/downsample** 5 phút cho vài tháng.
3. **Tổng hợp ngày/tuần** cho báo cáo năm.
4. **Archive** hoặc xóa theo yêu cầu dữ liệu/quy định.

Ví dụ một chính sách minh họa:

| Tầng dữ liệu | Độ phân giải | Retention | Use case |
| --- | --- | --- | --- |
| Raw | 10 giây | 30 ngày | Điều tra sensor, chi tiết lỗi |
| Rollup | 5 phút | 180 ngày | Dashboard 6 tháng |
| Daily summary | 1 ngày | 3 năm | Trend/báo cáo |
| Event log chuẩn | Theo event | Theo nghiệp vụ/pháp lý | Replay, audit hoặc tái tạo projection |

**Retention** quy định khi nào dữ liệu không còn cần được giữ trong một tầng; **compression/columnar storage** giảm dung lượng/chi phí đọc; **downsampling** chuyển nhiều sample thành ít điểm hơn theo phép toán. Ba cơ chế **không tương đương**.

### 16.1. TimescaleDB: chunk lifecycle

TimescaleDB có cơ chế hypertable chunks, retention policies, compression/columnstore và continuous aggregates theo phiên bản, nhưng cú pháp/đặc tính thay đổi theo version/edition. Khi thiết kế:

- Chọn chunk interval phù hợp thời gian và kích thước ingest.
- Đảm bảo dashboard sử dụng time predicate để pruning chunk.
- Chạy aggregate/refresh theo độ trễ event thực tế.
- Duy trì raw đủ lâu cho sửa số liệu/backfill.
- Chỉ xóa/drop chunk sau khi hiểu backup, legal hold và dependency của rollups.

Đừng copy các lệnh retention/compression từ một version không khớp rồi chạy trên production. Một job retention/DDL có thể xóa dữ liệu thật; cần backup/test và quy trình phê duyệt riêng.

### 16.2. InfluxDB buckets và retention

InfluxDB 2.x tổ chức data bằng bucket với retention policy; đo write/query qua đúng bucket và organization. Nếu dữ liệu đến muộn nằm ngoài retention, có thể bị loại/không còn tồn tại theo policy. Cần biết retention của bucket trước khi hứa endpoint có thể trả “toàn bộ năm trước”.

**Đừng đặt bucket 30 ngày rồi yêu cầu một query 365 ngày trả raw samples đầy đủ.** Nếu cần một năm, phải có rollup bucket/source archive và policy query chọn tầng dữ liệu.

### 16.3. Prometheus retention và recording rules

Prometheus thường lưu local TSDB theo retention time/size; recording rules tính sẵn series tổng hợp để giảm chi phí query lặp và giúp dashboard ổn định. Nhưng:

- Recording rule tạo series mới và có thêm cardinality/storage.
- Rule evaluation có độ trễ và phụ thuộc tính sẵn có của input samples.
- Retention local có thể ngắn; truy vấn 1 năm cần remote storage/federation/long-term solution được cấu hình, không giả server có dữ liệu.
- Một recorded `rate` không thay nguồn event nghiệp vụ cho audit exactly-once.

Trước khi xóa raw, hãy xác định liệu rollup đã có thể tái tính các câu hỏi tương lai; một mean duy nhất không giữ được min/max/quantiles/events để phân tích lại.

## 17. Truy vấn nhiều series: fan-out và “cardinality × time” là ngân sách

Giả sử một dashboard chọn `device_temperature` của 5.000 device trong một năm, độ phân giải một phút:

```text
5.000 series
× 365 ngày
× 1.440 phút/ngày
= 2.628.000.000 điểm kết quả lý thuyết
```

Ngay cả nếu engine có thể aggregate, trả hàng tỷ điểm qua HTTP là không thực tế. Giải pháp không phải chỉ nâng timeout lên 5 phút. Hãy thay đổi **phạm vi và output**:

1. Dashboard tổng quan: aggregate theo site/tenant/region và hiển thị số điểm hữu hạn.
2. Drill-down: cho phép chọn một hoặc vài device khi cần chi tiết.
3. Cửa sổ dài: dùng rollup/bucket lớn, không trả raw 10 giây suốt một năm.
4. Export lớn: job nền có checkpoint, giới hạn tải và lưu thành file/stream có quyền truy cập.
5. High-cardinality labels: phân tích series count/churn, không group theo mọi user/event.
6. Giới hạn request: `maxSeries`, `maxTimeRange`, `maxDatapoints`, `maxQueryCost` và concurrency.

### 17.1. Cảnh báo “aggregation quá muộn”

Trong SQL, một query như `WHERE tenant_id=? AND ts >=...` rồi `GROUP BY device` có thể vẫn đọc điểm của **mọi device** trong tenant để tạo aggregate. Trong PromQL, `sum by(region)` có thể reduce số series output nhưng engine vẫn phải xử lý các series input theo label selector. Trong Flux, `group()` có thể làm dữ liệu từ rất nhiều tag sets thành một tập aggregation lớn.

**Ít điểm đầu ra không đồng nghĩa ít dữ liệu đầu vào.** Cần đo read bytes, rows scanned, samples processed, query latency và memory chứ không chỉ `response.items.size()`.
## 18. Lỗi, timeout và partial results: không biến “không có điểm” thành “hệ thống hỏng”

Trong truy vấn time-series, `0`, `null`, **không có sample**, **truy vấn chưa hoàn tất** và **lỗi backend** là những trạng thái khác nhau:

| Tình huống | Ý nghĩa | Hành vi API nên có |
| --- | --- | --- |
| Query trả đủ 288 buckets | Có dữ liệu theo hợp đồng resolution | Trả DTO với unit và quality |
| Bucket không có sample | Thiếu phép đo trong khoảng đó | Trả null/gap hoặc policy interpolation đã công bố |
| Một series không còn tồn tại | Không có series khớp labels tại thời điểm/query window | Trả empty set, không tự coi là thiết bị hỏng |
| Query kết thúc vì max rows/series | Hết ngân sách, dữ liệu có thể còn | Partial/truncated metadata hoặc cursor phù hợp |
| PostgreSQL/JDBC timeout | Chưa hoàn tất trong thời hạn | Phân loại timeout, giảm scope, retry nếu an toàn |
| InfluxDB query timeout/overload | Backend không trả đủ | Không trả dữ liệu thiếu như kết quả đầy đủ |
| Prometheus HTTP 422 | PromQL/input không hợp lệ | Sửa query/validation, không retry y nguyên |
| Prometheus HTTP 503 hoặc timeout | Backend quá tải/tạm lỗi | Retry hữu hạn hoặc degraded theo SLO |
| Dữ liệu projection trễ | Query hợp lệ nhưng chưa có event mới | Trả freshness/lag nếu sản phẩm yêu cầu |
| Late arrival đổi bucket cũ | Điểm aggregate đã từng hiển thị thay đổi | Đánh dấu số liệu có thể được điều chỉnh lại |
| Ghi đã xử lý nhưng mất ACK | Outcome có thể chưa rõ | Dedupe/version, đối soát trước retry |
| Lỗi quyền truy cập tenant/bucket | Không được phép đọc hoặc ghi | Trả lỗi quyền; không fallback sang tenant khác |

### 18.1. Một retry có thể tăng tải lên hệ thống đang chậm

Các query đọc thuần thường **không có side effect**, nên retry có thể được xem xét khi lỗi tạm thời. Nhưng đọc 10 triệu samples lần thứ hai vẫn tiêu CPU, memory và I/O, có thể làm sự cố quá tải nặng hơn. Retry policy cần:

- Tổng số attempts hữu hạn, ví dụ tối đa hai khi còn deadline.
- Exponential backoff + jitter thay vì retry dồn dập.
- Bulkhead và số query đồng thời tối đa theo operation class.
- Retry chỉ lỗi có khả năng transient; không retry query validation sai hoặc không có quyền.
- Không nới time window một cách âm thầm khi không có dữ liệu.
- Không tự dùng dữ liệu cache cũ cho kết quả mang nhãn “real-time” nếu freshness không đạt.

Nếu query là export lớn, có thể chia thành nhiều khoảng thời gian có checkpoint và replay từng khoảng. Điều này khác với gửi lại **cả năm dữ liệu** sau một timeout ở page cuối.

### 18.2. Timeout mỗi lần gọi khác deadline API

```text
HTTP request SLO/deadline:          1.200 ms
Validation/auth + query build:        80 ms
Pool/queue allowance:                 70 ms
Backend queries + retry budget:      800 ms
Transform/serialize DTO:             150 ms
Safety margin:                       100 ms
```

Một backend query dùng timeout 2 giây đã vượt tổng budget 1,2 giây. Nếu cần tải nhiều chunks/series hoặc phải gọi backend hai lần, mọi lượt phải nằm trong **deadline còn lại**. Timeout ở client có thể kết thúc việc đợi response nhưng không chứng minh mọi computation phía server đã ngừng ngay lập tức.

### 18.3. Backpressure cho ingest và query là hai luồng riêng

Ingestion của 50.000 sensor gửi điểm/10 giây tạo trung bình 5.000 điểm/giây; trong một ngày:

\[
50\,000 / 10 \times 86\,400 = 432\,000\,000 \text{ điểm}
\]

Con số còn tăng nếu một thiết bị gửi nhiều measurements/fields. Cần capacity planning cho batch, partition/chunks, nhãn, retention, nén và query concurrent. Nếu queue backlog tăng, phải đo ingest lag và có retry/dead-letter/quarantine hợp lý; đừng chỉ tăng throughput writer bằng cách bỏ validation và event ID.

Một hệ thống có thể ingest thành công 99% nhưng dashboard vẫn chậm vì truy vấn wildcard trên nhiều series. Bảo vệ **đường ingest** và **đường query** bằng concurrency budgets khác nhau.

## 19. Observability: đo số series, samples, buckets và freshness

Không thể tối ưu TSDB chỉ nhìn p95 HTTP. Một query có thể trả 300 điểm sau aggregate nhưng phải đọc hàng trăm triệu raw samples.

| Metric / log được chuẩn hóa | Câu hỏi trả lời |
| --- | --- |
| `queryLatencyP50/P95/P99` theo operation | Endpoint nào chậm và ở độ phân giải nào? |
| `queryWindowSeconds` | Người dùng đang đòi cửa sổ dài bao nhiêu? |
| `selectedSeriesCount` | Có bao nhiêu series thật sự tham gia query? |
| `returnedDatapoints` | Bao nhiêu điểm sau aggregation? |
| `rawSamplesScanned/processed` nếu engine hỗ trợ | Chi phí thực trước khi downsample? |
| `dbReadBytes`, query execution time | Có full scan hay chunk pruning hoạt động? |
| `cardinalityByMetric` | Metric nào sinh nhiều series? |
| `seriesChurn` | Nhãn nào thay giá trị liên tục? |
| `ingestRate`/`writeFailures` | Hệ thống đang nhận bao nhiêu điểm/s? |
| `ingestLagSeconds` | Event time và ingest time đang lệch bao lâu? |
| `lateEventCount` | Bao nhiêu bucket cũ có thể cần recompute? |
| `bucketMissingRatio` | Dữ liệu có đủ sample để trả kết luận đáng tin không? |
| `retentionCoverage`/`rollupCoverage` | Query lịch sử có đúng tầng dữ liệu cần thiết? |
| `queryTimeouts` và `retryAttempts` | Có đang tăng tải bởi retry không? |
| `projectionCheckpointLag` | Read model chậm hơn source of truth bao nhiêu? |
| `responseBytes` và `memoryPressure` | API có trả quá nhiều series/points không? |

**Không dùng raw `deviceId`/`userId`/`eventId` làm nhãn của chính hệ thống monitoring** nếu gây cardinality bùng nổ. Dùng nhóm metric theo route/template, loại query và bucket độ dài cửa sổ; log chi tiết đã ẩn danh/làm sạch ở nơi có quyền truy cập phù hợp.

### 19.1. Câu hỏi khi `p99` tăng

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| Chậm khi chọn một device nhưng time range một năm | Chunk pruning, rollup, retention, số điểm raw |
| Chậm khi query mọi device một ngày | Series fan-out, high-cardinality group, aggregation sớm/muộn |
| PromQL báo quá nhiều samples | Label selector rộng, subquery/step nhỏ, recording rules |
| Flux tạo rất nhiều tables | Group keys/tag sets nhiều, query chưa lọc measurement/field/device |
| SQL `EXPLAIN` quét nhiều chunks | Thiếu time predicate/index, planner/statistics |
| Biểu đồ có “0” bất thường | Missing sample bị ép thành zero? |
| Lệch số liệu sau backfill | Event-time vs ingest-time, bucket refresh, duplicates |
| Timeout tăng khi load spike | Pool/queue, backend capacity, retry amplification |
| Dữ liệu dashboard cũ dù nguồn có event mới | Ingest queue, projector lag, caching, scrape delay |
| Dung lượng tăng dù retention ngắn | Index/series cardinality, compression/retention jobs và backup |

## 20. Kiểm thử chức năng, tích hợp và hiệu năng

Bảng test dưới tách **ngữ nghĩa dữ liệu** khỏi **chi phí thực thi**:

| Test | Dữ liệu tạo | Điều cần xác minh |
| --- | --- | --- |
| Một series có đủ 3 điểm | Cùng metric/labels, ba timestamp | Query đúng thứ tự và unit |
| Hai tenant trùng device ID | `tenant=t1,d42` và `tenant=t2,d42` | T1 không đọc hoặc aggregate dữ liệu T2 |
| Half-open boundary | Điểm tại start, trước end, đúng end | Bao gồm start, loại trừ end ở SQL/Flux |
| Ngày theo timezone | Local day Việt Nam so với UTC | Chuyển đúng hai instant UTC |
| Một bucket không có sample | Sensor mất mạng 5 phút | Null/gap, không tự trả 0 |
| Gauge có spike | Một điểm rất cao trong 5 phút | Avg và max khác nhau; UI không che cảnh báo |
| Counter reset | Process restart giữa hai samples | PromQL `rate` xử lý reset theo semantics |
| Event duplicate | Cùng event ID gửi 2 lần | Không đếm đôi nếu invariant yêu cầu dedupe |
| Out-of-order event | Version 8 tới trước version 7 | Không ghi lùi projection/bucket khi có version |
| Late arrival | Event observed_at cũ đến sau | Bucket cập nhật hoặc được đánh dấu finality |
| Timestamp quá xa tương lai | Sensor clock skew | Reject/quarantine theo policy |
| Query một năm, resolution 1 giây | Rất nhiều datapoints | Validation chặn hoặc chọn rollup rõ ràng |
| Label `requestId` khác nhau mỗi event | Cardinality tăng mạnh | Cảnh báo/chặn label ở metric catalog |
| Root query thiếu tenant | Query wildcard | Authorization/validation chặn |
| Prometheus query_range 24h, step 1m | Timestamp đầu/cuối có thể đều xuất hiện | Không nhầm lưới inclusive với `[start,end)` |
| Flux nhiều group keys | Nhiều device có cùng measurement | Mapping không lẫn series |
| SQL keyset pagination | Hai rows cùng timestamp, UUID khác | Không trùng/mất item ở ranh giới trang |
| Aggregate có count khác nhau | Bucket 1 có 30 samples, bucket 2 có 1 | Không coi hai mean có độ tin cậy như nhau |
| Backend timeout | Query chậm/fault injection | Deadline và retry budget hoạt động |
| Backend permission denied | Token không có quyền bucket | Không lộ data/secret, không fallback sai |
| Projection lag | Source v9, TSDB mới v8 | API công bố freshness hoặc fallback đúng |
| Retention vượt yêu cầu | Truy vấn 365 ngày, raw chỉ 30 ngày | Chọn rollup/ghi rõ không đủ coverage |

### 20.1. Test đơn vị cho range validation

```java
import java.time.Duration;
import java.time.Instant;

static void validateWindow(
        Instant start, Instant end,
        Duration maxWindow) {
    if (start == null || end == null ||
        !start.isBefore(end) ||
        Duration.between(start, end).compareTo(
            maxWindow) > 0) {
        throw new IllegalArgumentException(
            "Invalid time window");
    }
}

// Test cases:
// 1. start == end  -> invalid
// 2. start > end   -> invalid
// 3. window > max  -> invalid
// 4. start < end <= max -> valid
```

Unit test có thể chứng minh validation và mapping. Nhưng nó **không** chứng minh TimescaleDB đã chunk-prune đúng, InfluxDB Flux query dùng group keys phù hợp hay Prometheus `query_range` đã trả sample tại end. Cần test tích hợp trên **đúng phiên bản engine/driver** và đo benchmark với dữ liệu gần production.

### 20.2. Benchmark workload đại diện

- **Point/window lookup:** 1 device × 24 giờ × raw 10 giây.
- **Dashboard:** 20 devices × 7 ngày × bucket 5 phút.
- **High-cardinality:** 50.000 devices, tag churn qua nhiều tháng.
- **Long range:** 1 năm trên rollup, không trên raw mặc định.
- **Late events:** 5% điểm tới muộn 30 phút, kiểm tra aggregate refresh.
- **Concurrent queries:** nhiều tenant nhỏ và một tenant có tải rất lớn.
- **Failure:** một backend node bị chậm hoặc HTTP reset giữa query, đo retry storm.
- **Retention:** raw quá hạn, rollup vẫn còn; xác minh lựa chọn query tier.

Benchmark cả **cold/warm cache**, read bytes/samples scanned, p95/p99, memory và writer throughput. Một query chạy dưới 50 ms với 1000 points không chứng minh nó giữ mức đó khi có 432 triệu points/ngày.

## 21. Bài tập thiết kế: 50.000 thiết bị và dashboard 24 giờ

Một nền tảng quản lý phòng học có **50.000 sensor**, mỗi sensor gửi nhiệt độ 10 giây/lần. Mỗi sensor thuộc một tenant, một site và có ID ổn định. Có **200 tenant**; một số tenant lớn chiếm gần 30% toàn bộ devices. Đầu ra cần:

1. Xem raw nhiệt độ của một device trong 15 phút.
2. Xem biểu đồ 24 giờ với resolution 5 phút của một device.
3. Xem nhiệt độ trung bình và cực đại của 20 devices cùng site trong 7 ngày.
4. Cảnh báo thiết bị không gửi sample trong 10 phút.
5. Tính request rate và p95 latency của Java API theo service/region.
6. Xuất dữ liệu toàn tenant một năm để đối soát bên ngoài HTTP request.
7. Giữ raw 30 ngày, rollup 5 phút 180 ngày và summary ngày 3 năm.

### 21.1. Câu hỏi thực hành

1. Đề xuất measurement/metric cho nhiệt độ, kiểu giá trị, đơn vị và labels cần thiết.
2. Vì sao `eventId` không nên là Prometheus label cho từng điểm?
3. Tính số points/giây và số points/ngày ở mức lý thuyết khi mọi device đều hoạt động.
4. Tính số raw samples cho một device trong 24 giờ và số output buckets 5 phút.
5. Viết hợp đồng `[start,end)` cho ngày 29/11/2026 theo UTC.
6. Chuyển ngày 29/11/2026 theo `Asia/Ho_Chi_Minh` thành UTC instants.
7. Viết SQL TimescaleDB `WHERE tenant_id=? AND device_id=? AND metric_name=? AND ts>=? AND ts<?`.
8. Viết SQL `time_bucket('5 minutes', ts)` với `avg/min/max/count`.
9. Viết Flux InfluxDB 2.x lọc `_measurement`, `_field`, `tenant`, `device` và range.
10. Viết PromQL `rate(http_requests_total[5m])` gộp theo service; vì sao rate phải xử lý counter reset?
11. Viết classic histogram p95 dùng `histogram_quantile`; vì sao không lấy trung bình p95 từng instance?
12. Nếu Prometheus query_range có start=00:00, end=01:00 và step=60s, có bao nhiêu evaluation times nếu tính cả hai đầu?
13. Nếu bucket 10:00–10:05 có dữ liệu đến muộn lúc 10:07, xử lý rollup thế nào?
14. Tại sao màn hình nhiệt độ cần phân biệt missing bucket với `0°C`?
15. Nếu dashboard cho phép 1000 devices × 1 năm × resolution 10 giây, nên giới hạn theo tiêu chí nào?
16. Thiết kế endpoint Java với allowlist metric, auth tenant, max window, max series, max datapoints và typed DTO.
17. Với TimescaleDB JDBC, vì sao dùng `PreparedStatement`, `timestamptz` và keyset pagination?
18. Với InfluxDB, khi nào việc thêm tag `deviceId` là hợp lý, khi nào cardinality quá lớn?
19. Với Prometheus, tại sao không dùng raw URL path hoặc request ID làm labels?
20. Nếu TSDB chỉ là projection từ MongoDB event outbox, làm sao đối soát freshness và replay?
21. Đề xuất tối thiểu 5 integration tests cho boundary, multi-tenant, counter reset, late data và retention.
22. Xác định khi nào dùng Redis cache cho aggregate, Cassandra cho event history và Neo4j cho quan hệ thay vì cố lưu tất cả trong một TSDB.

### 21.2. Gợi ý lời giải

- **Khóa truy cập:** measurement `device_temperature`; labels ít và có ý nghĩa như tenant/device/site; value là gauge °C. Với số device lớn, phân tích cardinality riêng theo engine, không thêm event ID vào label.
- **Thông lượng:** 50.000/10 = **5.000 points/s**, 5.000 × 86.400 = **432 triệu points/ngày** trong điều kiện gửi đều. Chi phí còn phụ thuộc số field/labels, replication và retention.
- **24 giờ:** một device gửi khoảng **8.640 raw samples** (nếu không mất mẫu); bucket 5 phút có **288 điểm**. Query trả một đoạn hữu hạn và có quality.
- **Timezone:** `2026-11-29 00:00` tại Việt Nam tương ứng `2026-11-28T17:00:00Z`; ngày kế tiếp kết thúc tại `2026-11-29T17:00:00Z`.
- **Prometheus range:** từ 00:00 đến 01:00 mỗi 60s có **61 evaluation timestamps** nếu cả hai mốc đều được đánh giá. Đây không phải 60 khoảng nửa mở một phút.
- **Loại phép đo:** gauge dùng avg/min/max, counter dùng rate/increase, latency histogram dùng bucket/native histogram semantics, event count cần dedupe.
- **Bảo vệ:** giới hạn wildcard labels, time range, max series, resolution, deadlines và concurrency; không chỉ dựa vào `LIMIT`/JSON size cuối cùng.
- **Lateness:** giữ raw đủ lâu và refresh rollup cho cửa sổ chịu late arrival; ghi nhận quality và watermark trước khi chốt báo cáo.
- **Hệ nhiều kho:** nguồn chuẩn và TSDB projection có thể khác thời điểm; Redis cache không làm TSDB tự mới hơn, Neo4j graph dùng cho quan hệ, Cassandra/MongoDB lưu event theo access pattern đã được chọn.

## 22. Checklist triển khai Java–time-series

1. **Metric catalog:** tên phép đo, kiểu gauge/counter/event/histogram, đơn vị và aggregation hợp lệ được định nghĩa?
2. **Labels:** tag/label keys có allowlist, giới hạn cardinality và bảo vệ thông tin cá nhân?
3. **Tenant:** tenant ID từ auth context, mọi query ghi/đọc không vượt scope?
4. **Time:** event time, ingest time, timezone và semantics `[start,end)` rõ ràng?
5. **Biên giới API:** Prometheus evaluation end inclusive đã được xử lý riêng khi client hứa `endExclusive`?
6. **Range:** max time window theo metric/retention, từ chối start ≥ end?
7. **Resolution:** bucket size có giới hạn, kết quả không vượt max points × max series?
8. **Loại phép toán:** không avg counter raw, không avg percentiles, không biến missing data thành 0?
9. **TimescaleDB:** time predicate, chunk pruning, index/PK, `EXPLAIN ANALYZE` và plan trên dataset thật?
10. **InfluxDB 2.x:** phân biệt tags/fields, bucket, Flux group keys và client/API theo version?
11. **Prometheus:** PromQL selector, range-vector vs instant evaluation, label churn và scrape interval phù hợp?
12. **Java client:** JDBC prepared statement/HTTP query template, không ghép SQL/Flux/PromQL thô từ input?
13. **Connection lifecycle:** driver/client/connection pools được tái sử dụng và đóng đúng lúc?
14. **Paging/export:** không dùng offset lớn hoặc materialize toàn bộ lịch sử trong HTTP path?
15. **Ingest:** event ID, timestamp validation, clock skew, dedupe, retry và late data policy?
16. **Retention:** raw/rollup/archive coverage và khả năng restore/audit rõ ràng?
17. **Freshness:** query từ source of truth hay projection, watermark/checkpoint được theo dõi?
18. **Timeout:** backend timeout, overall deadline, retry budget và bulkhead có đồng bộ?
19. **Error taxonomy:** missing sample, empty series, timeout, permission, unknown write và partial/truncated phân biệt rõ?
20. **Observability:** series count, churn, samples scanned, read bytes, p99, ingest lag, retry và response bytes?
21. **Test:** đa tenant, range boundary, counter reset, histogram aggregation, super-high cardinality, late arrival và retention?
22. **Multi-store:** lý do chọn TSDB thay Redis/Cassandra/MongoDB/Neo4j cho truy vấn này được ghi nhận?

## 23. Kết luận

**Kho chuỗi thời gian giúp truy cập dữ liệu theo phép đo, nhãn và khoảng thời gian**, nhưng sức mạnh của nó phụ thuộc vào **đường truy cập có phạm vi rõ ràng**. Khi query từ Java, cần biết measurement nào, tag/label nào, cửa sổ `[start,end)` nào, số series tối đa và độ phân giải trả về. Một query chỉ trả 288 điểm có thể vẫn rất tốn kém nếu phía backend phải quét hàng trăm triệu samples; ngược lại, một access pattern theo đúng khóa, time range và rollup phù hợp có thể đáp ứng dashboard với chi phí dự đoán được.

TimescaleDB cho Java dùng SQL/JDBC, chunk pruning và `time_bucket`; InfluxDB 2.x dùng measurement, tags/fields, bucket và Flux; Prometheus dùng metrics/labels, PromQL và HTTP `query_range` với **ngữ nghĩa evaluation step riêng**. Ba công cụ không thể hoán đổi cú pháp hoặc tính nhất quán. Từng loại metric cũng đòi phép tính đúng: gauge có thể dùng mean/min/max, counter cần rate/increase, histogram cần phương pháp phân vị thích hợp, còn event nghiệp vụ cần dedupe và audit theo ID.

Với nền tảng kết hợp MongoDB, Redis, Cassandra, Neo4j và TSDB, hãy xác định **nguồn chuẩn**, thời gian dữ liệu có thể chậm, cách replay khi lỗi, và cách bảo vệ quyền tenant. Thiết kế tốt là khi người dùng có thể xem biểu đồ nhanh **mà không khiến hệ thống đọc tràn toàn bộ lịch sử, bùng nổ cardinality hoặc trả số liệu thiếu như thể đã đầy đủ**.

### Tài liệu tham khảo định hướng

- TimescaleDB Documentation — Hypertables và data model: https://docs.timescale.com/
- TimescaleDB Documentation — `time_bucket`, continuous aggregates, retention và compression/columnstore (theo phiên bản): https://docs.timescale.com/api/latest/
- PostgreSQL Documentation — `timestamptz`, query plans, JDBC parameters: https://www.postgresql.org/docs/current/
- InfluxDB 2.x Documentation — Line protocol và measurement/tag/field: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
- InfluxDB 2.x Documentation — Flux queries, range/filter/aggregateWindow: https://docs.influxdata.com/flux/v0/
- InfluxDB Java Client — Documentation/examples theo phiên bản: https://github.com/influxdata/influxdb-client-java
- Prometheus Documentation — Data model và metric types: https://prometheus.io/docs/concepts/data_model/
- Prometheus Documentation — Querying basics/functions: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus Documentation — HTTP API query_range: https://prometheus.io/docs/prometheus/latest/querying/api/
- Prometheus Documentation — Metric naming và labels: https://prometheus.io/docs/practices/naming/





