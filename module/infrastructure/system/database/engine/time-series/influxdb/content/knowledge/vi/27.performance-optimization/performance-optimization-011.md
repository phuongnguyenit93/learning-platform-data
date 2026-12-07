# Thiết kế benchmark tái lập và kiểm tra kết quả đúng trước khi so tốc độ

> **Chương:** Tối ưu hiệu năng. **Phạm vi:** thiết kế phép đo InfluxDB có thể lặp lại giữa các lần chạy và các phiên bản; tạo dataset/query xác định; kiểm soát môi trường; kiểm tra tính đầy đủ và chính xác của dữ liệu; sau đó mới đo throughput, latency và resource. Nội dung phân biệt InfluxDB 1.x/2.x dùng TSM với InfluxDB 3 Core dùng WAL, Parquet và DataFusion.

Một benchmark chỉ có giá trị khi hai lần chạy thực sự làm cùng một công việc và trả về kết quả tương đương. Nếu lần A ghi ít point hơn lần B, query khác time range, schema khác tag order, một lần chạy warm cache còn lần kia cold cache, hoặc một engine âm thầm reject một phần batch, số points/s hay query latency không thể so sánh công bằng.

Quy trình đúng có hai cổng:

1. **Correctness gate:** xác nhận input giống nhau, dữ liệu được chấp nhận đầy đủ, timestamp/schema/point identity đúng và kết quả truy vấn khớp oracle độc lập.
2. **Performance gate:** chỉ sau khi correctness đạt mới đo write throughput, query latency, concurrency, CPU/RAM/I/O và độ ổn định qua nhiều lần chạy.

Không lấy tốc độ tối đa làm mục tiêu duy nhất. Một cấu hình ghi nhanh hơn nhưng mất point, đổi timestamp precision hoặc trả aggregate sai không phải là cải thiện hiệu năng có thể chấp nhận.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây benchmark plan có thể tái lập giữa các lần chạy.
2. Tạo dataset và query xác định bằng seed, generator version và manifest.
3. Ghi lại cấu hình server, client, schema, storage và network để kiểm soát biến môi trường.
4. Phân biệt benchmark write-only, query-only và mixed workload.
5. Kiểm tra số dòng đầu vào, số dòng được chấp nhận, số dòng bị reject và dữ liệu đọc lại.
6. Kiểm tra timestamp precision, timezone, type, tag set, duplicate point và boundary của time window.
7. So sánh kết quả InfluxQL, Flux và SQL bằng oracle độc lập.
8. Đặt tolerance phù hợp cho phép tính floating-point.
9. Kiểm soát warm-up, cold cache, warm cache, compaction và thứ tự thử nghiệm.
10. Đo throughput, p50/p95/p99, error rate và resource usage.
11. Phân biệt ngữ nghĩa write acknowledgment/durability giữa các chế độ ghi.
12. Dùng TSBS đúng phạm vi và biết khi nào cần custom mixed-load harness.
13. Lặp phép đo, tính độ phân tán và báo cáo giới hạn của kết quả.
14. Chỉ công nhận một thay đổi nhanh hơn khi correctness và điều kiện thử nghiệm đều tương đương.

## 2. Nguyên tắc của một benchmark có thể tái lập

### 2.1 Cố định câu hỏi cần trả lời

Trước khi chạy, viết một câu hỏi đo lường cụ thể. Ví dụ:

- Với schema telemetry đã định nghĩa, server có thể ingest 20.000 points/s trong 30 phút mà write p99 dưới 500 ms không?
- Với 10 triệu point và query dashboard theo site trong 24 giờ, p95 có dưới 1 giây không?
- Thay đổi batch size từ 1.000 lên 5.000 dòng có tăng throughput mà vẫn giữ nguyên số point và độ bền không?
- Bản build mới có cải thiện query latency trên cùng dataset và cùng cache state không?

Tránh câu hỏi chung chung như "server nào nhanh hơn". Mỗi benchmark phải xác định workload, điều kiện thành công và giới hạn chấp nhận được.

### 2.2 Một phép đo chỉ thay đổi một biến chính

Khi so sánh A/B, giữ nguyên:

- Dataset, seed, thứ tự ghi và số point.
- Measurement/table, field type, tag set và timestamp precision.
- Query text, time range, output format và số lần chạy.
- CPU/RAM, disk/object store, filesystem và network.
- InfluxDB configuration, durability mode, authentication và TLS.
- Client SDK/Telegraf version, batch size, flush interval và writer count.
- Cache state, warm-up và background jobs.

Nếu muốn đo tác động của batch size, chỉ đổi batch size. Không đồng thời đổi compression, client version và thread count; nếu đổi nhiều thứ thì không thể biết biến nào tạo ra chênh lệch.

### 2.3 Phân biệt benchmark tái lập và benchmark production-like

- **Microbenchmark:** đo một thao tác nhỏ trong điều kiện kiểm soát, ví dụ write một batch cố định.
- **Component benchmark:** đo một thành phần như ingest, query hoặc storage.
- **Workload benchmark:** mô phỏng hỗn hợp hoạt động của ứng dụng.
- **Production-like benchmark:** dùng schema, data distribution, concurrency và lịch job gần hệ thống thật.

Microbenchmark giúp cô lập nguyên nhân. Production-like benchmark giúp dự báo vận hành. Không dùng kết quả microbenchmark để tuyên bố capacity toàn hệ thống.
## 3. Tạo dataset xác định

### 3.1 Seed và generator version

Dùng pseudo-random generator với seed cố định. Cùng generator version và cùng seed phải tạo cùng dữ liệu, cùng thứ tự record và cùng query parameters.

Manifest cần ghi:

| Thuộc tính | Ví dụ |
|---|---|
| Generator | `telemetry-gen` |
| Generator version/commit | `1.4.2`, commit hash |
| PRNG seed | `20261207` |
| Dataset ID | `sensor-7d-v3` |
| Start time | `2026-12-01T00:00:00Z` |
| Duration | 7 ngày |
| Sample interval | 10 giây |
| Device count | 1.000 |
| Expected points | 60.480.000 |
| Timestamp precision | nanosecond |
| Schema version | `env-v2` |
| Late/out-of-order ratio | 0% hoặc tỷ lệ cố định |
| File checksum | SHA-256 từng file đầu vào |

Không chỉ ghi seed. Thay đổi thuật toán generator có thể làm cùng seed tạo ra dataset khác. Pin cả version/commit và cấu hình.

### 3.2 Manifest mẫu

```yaml
benchmark:
  id: sensor-7d-v3
  generator: telemetry-gen
  generator_version: 1.4.2
  generator_commit: 7a31d2c
  seed: 20261207

dataset:
  start: "2026-12-01T00:00:00Z"
  duration: 7d
  interval: 10s
  devices: 1000
  expected_points: 60480000
  timestamp_precision: ns
  schema_version: env-v2
  late_data_ratio: 0
  out_of_order_ratio: 0

schema:
  measurement: env_sensor
  tags: [site, device_id, firmware]
  fields:
    temperature_c: float
    humidity_pct: float
    battery_mv: integer
```

Manifest là đầu vào của cả generator, loader, verifier và query runner. Nếu một bước dùng cấu hình khác, benchmark phải dừng thay vì tiếp tục ghi kết quả có thể gây hiểu nhầm.

### 3.3 Tạo dữ liệu gần production

Dataset cần phản ánh:

- Số measurement/table và field.
- Tag cardinality và phân bố giá trị.
- Tỷ lệ point theo measurement.
- Kích thước Line Protocol trung bình và percentile.
- Tần suất sample và timestamp distribution.
- Tỷ lệ duplicate, late và out-of-order nếu workload thật có.
- Tỷ lệ field null/missing hoặc thiết bị ngừng gửi.
- Dải giá trị thực tế và phân bố skew.

Dữ liệu đồng đều hoàn toàn có thể làm query dễ hơn production. Ví dụ, nếu production có 70% point từ một site lớn và 30% phân tán ở nhiều site nhỏ, benchmark nên mô phỏng skew đó.

### 3.4 Tạo workload truy vấn cố định

Query suite phải được tạo trước hoặc lưu cùng benchmark manifest. Mỗi query cần có:

- Query ID và phiên bản.
- Query language và server compatibility.
- Tham số time range.
- Tag filter và field/column.
- Aggregation/window.
- Output format.
- Expected row count và checksum/oracle.

Không dùng `now()` tùy tiện nếu muốn hai lần chạy truy vấn cùng một khoảng dữ liệu. Dùng thời điểm start/stop cố định theo UTC hoặc cố định offset so với dataset.

## 4. Kiểm soát môi trường trước khi đo

### 4.1 Ghi lại phần cứng và storage

Lưu thông tin:

- CPU model, số core, số thread, clock và NUMA topology.
- RAM dung lượng, tốc độ, swap và giới hạn container.
- Disk type, filesystem, mount options, IOPS và latency.
- Object storage loại dịch vụ, region, endpoint và network path nếu dùng.
- Network bandwidth, RTT, packet loss và TLS termination.
- OS/kernel, container runtime và cgroup limits.

Không so sánh hai engine trên hai máy khác cấu hình rồi kết luận chênh lệch do engine. Nếu bắt buộc dùng hạ tầng khác, ghi rõ đây là so sánh toàn stack và không suy diễn riêng hiệu năng database.

### 4.2 Pin phiên bản và cấu hình

Ghi chính xác:

- InfluxDB product, edition, version và build.
- Telegraf/client SDK version.
- Grafana version nếu benchmark query từ dashboard.
- Query language và API endpoint.
- Batch size, flush interval, compression và timestamp precision.
- Thread pool, memory pool, cache và concurrency limits.
- Retention, shard settings hoặc generation/file settings theo engine.
- Write durability option và retry policy.

Không ghi "InfluxDB 3" chung chung. Core, Enterprise, Cloud và Clustered có khả năng, giới hạn và storage topology khác nhau.

### 4.3 Dọn trạng thái giữa các lần chạy

Mỗi trial phải bắt đầu từ trạng thái dữ liệu được xác định. Có thể:

- Tạo database/bucket riêng theo trial.
- Restore cùng snapshot/backup đã kiểm chứng.
- Recreate dataset theo seed và manifest.
- Dùng fresh instance hoặc storage namespace riêng khi cần đo cold start.

Không xóa dữ liệu rồi chỉ kiểm tra số row. Với TSM, shard/cache/compaction state có thể khác; với InfluxDB 3, Parquet files, WAL, snapshot và file cache có thể khác. Ghi lại cách reset và trạng thái storage.

### 4.4 Kiểm soát background activity

Tắt hoặc lên lịch cố định các tác vụ không thuộc workload đang đo: backup, export, retention deletion, downsampling, compaction ngoài dự kiến, antivirus scan, OS update và các job khác trên host.

Nếu compaction hoặc persistence là một phần hoạt động bình thường của production, không nên loại bỏ hoàn toàn. Hãy chạy thêm soak test đủ lâu để bao gồm hoạt động đó và ghi rõ pha nào được đo.
## 5. Correctness gate trước khi đo tốc độ

### 5.1 Kiểm tra đầu vào

Trước khi write, tính và lưu:

- Số dòng Line Protocol.
- Số point dự kiến theo measurement/table.
- Số tag set duy nhất dự kiến.
- Số field và type.
- Min/max timestamp.
- Số record theo từng time window.
- Checksum của file dữ liệu sau canonicalization.

Canonicalization phải xác định rõ cách sắp tag key, escape measurement/tag/field và format timestamp. Không thay đổi nội dung dữ liệu chỉ để làm checksum trùng.

### 5.2 Kiểm tra phản hồi write

Không coi HTTP 2xx là bằng chứng duy nhất rằng mọi point đã được ghi. Kiểm tra response theo API và product:

- InfluxDB 3 Core trả `204 No Content` khi toàn batch được ingest.
- InfluxDB 3 Core có thể trả `400 Bad Request` khi một phần hoặc toàn bộ dòng bị reject; response body chứa chi tiết lỗi bị từ chối, giới hạn số lỗi trả về.
- Với API/phiên bản khác, kiểm tra semantics partial write và response cụ thể của endpoint đó.

Đếm số dòng accepted/rejected từ client log và response. Lưu response status, error body, retry count và batch ID. Nếu client tự retry, phân biệt retry thành công với duplicate/replayed input.

### 5.3 Kiểm tra số point đọc lại

Sau write, query dữ liệu theo measurement/table và từng time window. So sánh:

- Tổng số point/row quan sát được với manifest.
- Count theo site/device/measurement.
- Min/max timestamp.
- Số tag value và field có mặt.
- Count trong từng bucket thời gian.
- Số series/table có dữ liệu.

Đừng dùng một count tổng duy nhất. Tổng count đúng vẫn có thể che giấu việc thiếu point ở một thiết bị và thừa point ở thiết bị khác.

### 5.4 Kiểm tra duplicate point

Trong TSM 1.x/2.x, point identity dựa trên measurement, tag set và timestamp; ghi lại cùng identity sẽ hợp nhất field set và giá trị field trùng thường lấy từ lần ghi mới. Vì vậy số dòng input không nhất thiết bằng số point identity duy nhất sau khi merge.

Trong InfluxDB 3, identity dựa trên table, tag set và timestamp. Nếu duplicate write có cùng field key nhưng giá trị khác nhau, không dựa vào thứ tự ghi để xác định giá trị cuối cùng. Benchmark phải xác định rõ duplicate policy và không tạo duplicate conflict ngoài ý muốn.

Giữ event ID trong manifest hoặc audit stream để phát hiện duplicate. Không nhất thiết biến event ID thành tag cho mọi point vì có thể làm cardinality tăng mạnh.

### 5.5 Kiểm tra timestamp và time boundary

Kiểm tra:

- Timestamp round-trip có đúng precision đã chọn không.
- Event time có bị hiểu nhầm thành ingest time không.
- Tất cả thời gian có được chuẩn hóa UTC không.
- Khoảng query có cùng semantics start/end không.
- Sample đúng tại ranh giới window được tính đúng một lần hay không.
- Timestamp ngoài dải hoặc clock skew có bị chấp nhận ngoài dự kiến không.

Dùng quy ước khoảng nửa mở [start, stop): start được tính, stop không được tính. Khi so sánh InfluxQL, Flux và SQL, xác nhận từng language thực hiện cùng quy tắc. Không để sample tại ranh giới bị tính hai lần trong hai window liền kề.

### 5.6 Kiểm tra schema và kiểu dữ liệu

So sánh field type theo measurement/table và database. Ví dụ field `battery_mv` phải là integer trong toàn bộ dataset; một dòng gửi string có thể bị reject hoặc gây type conflict tùy engine/API.

Kiểm tra cả:

- Field bị thiếu.
- Field null/empty.
- Boolean/string/numeric.
- Integer overflow hoặc float rounding.
- Tag bị escape sai hoặc bị chuyển thành field.
- Field name/case thay đổi.

Không benchmark bằng cách bỏ qua rejected points vì chúng làm giảm lượng dữ liệu thực sự được xử lý.
## 6. Oracle độc lập để xác minh kết quả truy vấn

### 6.1 Oracle là gì?

Oracle là kết quả mong đợi được tính độc lập với query đang benchmark. Nó có thể được tạo từ generator, một chương trình kiểm chứng riêng hoặc file expected-results đã lưu.

Ví dụ dataset có 1.000 sensor gửi một point mỗi 10 giây trong một giờ. Oracle có thể lưu:

- 360 samples/device.
- 360.000 samples toàn bộ.
- Min/max timestamp cho từng device.
- Count và mean temperature theo mỗi phút.
- Count theo site và firmware.
- Số event ID duy nhất.

Không dùng chính query đang benchmark để tự xác nhận nó đúng. Nếu query sai cùng cách ở mọi lần chạy, kết quả so sánh vẫn có thể trông ổn định.

### 6.2 So sánh exact và tolerance

| Kiểu kết quả | Cách so sánh |
|---|---|
| Count, tag, device ID, string, boolean | Exact equality |
| Timestamp integer/precision | Exact theo precision đã thống nhất |
| Min/max từ cùng tập input | Exact hoặc tolerance theo kiểu số và engine |
| Sum/mean/percentile floating point | Absolute/relative tolerance đã định nghĩa |
| Row order | Chỉ so thứ tự nếu query có ORDER BY |
| Empty/null bucket | So semantics fill/null/omission rõ ràng |

Floating-point aggregation có thể cộng theo thứ tự khác nhau do parallel execution, dẫn đến sai khác rất nhỏ. Định nghĩa sai số chấp nhận:

|actual - expected| <= absolute_tol + relative_tol * |expected|

Không tăng tolerance chỉ để cho một query sai vượt qua kiểm thử. Chọn tolerance theo độ chính xác cảm biến, kiểu dữ liệu, thuật toán aggregation và yêu cầu nghiệp vụ.

### 6.3 Kiểm tra kết quả theo nhiều chiều

Với mỗi query case, kiểm tra:

1. Số row trả về.
2. Danh sách group key.
3. Timestamp của từng bucket.
4. Count của mỗi bucket.
5. Min/max/mean hoặc aggregate cần dùng.
6. Null/empty behavior.
7. Output type và precision.
8. Checksum trên kết quả đã canonicalize.

Checksum chỉ hữu ích khi canonicalization xác định rõ sort order và format số. Nếu không có `ORDER BY`, hai kết quả đúng có thể được trả về theo thứ tự khác nhau.
## 7. So sánh truy vấn tương đương giữa InfluxQL, Flux và SQL

### 7.1 Định nghĩa một bài toán duy nhất

Ví dụ cần tính trung bình và số sample nhiệt độ theo site trong từng phút của khoảng [2026-12-01T00:00:00Z, 2026-12-01T01:00:00Z).

Điều kiện chung:

- Measurement/table: `env_sensor`.
- Field/column: `temperature_c`.
- Tag: `site`.
- Time window: 1 phút.
- Start inclusive, stop exclusive.
- Không điền bucket rỗng, trừ khi bài test yêu cầu fill.
- Chỉ so query nếu cùng dataset và cùng semantics.

### 7.2 InfluxQL

```sql
SELECT
  mean("temperature_c") AS "mean_temperature_c",
  count("temperature_c") AS "sample_count"
FROM "env_sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-01T01:00:00Z'
GROUP BY time(1m), "site"
fill(none)
```

Với InfluxQL, kiểm tra timezone/offset và `fill()` vì lựa chọn fill có thể làm thay đổi số bucket và row output. Không so query có `fill(0)` với query bỏ bucket rỗng.

### 7.3 Flux

```flux
from(bucket: "telemetry")
  |> range(
      start: 2026-12-01T00:00:00Z,
      stop: 2026-12-01T01:00:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> group(columns: ["site"])
  |> aggregateWindow(
      every: 1m,
      fn: mean,
      createEmpty: false
  )
```

Flux range có start inclusive và stop exclusive. Ví dụ trên tính mean; nếu cần sample_count, chạy thêm aggregate count hoặc dùng pipeline tạo hai kết quả và xác minh group/window alignment. Không gộp một query tính mean với một query tính count khác semantics rồi coi chúng tương đương.

### 7.4 SQL cho InfluxDB 3

```sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS window_start,
  site,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01 00:00:00'
  AND time < TIMESTAMP '2026-12-01 01:00:00'
GROUP BY date_bin(INTERVAL '1 minute', time), site
ORDER BY window_start, site;
```

Kiểm tra timezone mặc định và kiểu timestamp của endpoint/client. Nếu SQL query dùng macro Grafana, cố định time range và kiểm tra query sau khi macro được thay thế; khi benchmark engine trực tiếp, tránh để dashboard range tự thay đổi giữa các lần chạy.

### 7.5 So sánh kết quả trước, thời gian sau

Thứ tự bắt buộc:

1. Chạy query một lần trên dataset đã xác minh.
2. So số row, group key, bucket timestamp, count và aggregate với oracle.
3. Sửa query cho tới khi semantics tương đương.
4. Lưu query text cuối cùng và checksum output.
5. Chạy correctness suite sau mỗi thay đổi engine/schema.
6. Chỉ khi đạt mới chạy benchmark latency/throughput.

Không so tốc độ hai query có khác fill policy, time boundary, precision, timezone hoặc output columns.

## 8. Thiết kế write benchmark

### 8.1 Giữ input giống nhau

Mỗi trial dùng cùng file/stream Line Protocol, cùng thứ tự, batch boundaries và writer count. Nếu mục tiêu là đo batch size, có thể thay batch boundaries nhưng tổng record, ordering và payload phải giữ nguyên.

Ghi rõ:

- Total input lines.
- Accepted/rejected lines.
- Number of batches.
- Average/max bytes per batch.
- Client retry count.
- Write response latency.
- Time to queryability.
- Data count sau write.

### 8.2 Durability mode phải tương đương

InfluxDB 3 Core mặc định đợi WAL flush trước khi phản hồi; write response cho biết dữ liệu đã được ingest và queryable. Tùy chọn `no_sync=true` có thể trả lời sớm hơn nhưng tăng nguy cơ mất dữ liệu nếu tiến trình crash trước khi WAL được persistence.

Không benchmark một phương án với `no_sync=true` và phương án khác với durability mặc định rồi gọi kết quả là so sánh write performance công bằng. Nếu nghiên cứu durability trade-off, tạo hai profile riêng và ghi rõ semantics.

### 8.3 Partial write và rejected data

Với InfluxDB 3 Core, `204 No Content` biểu thị toàn bộ batch được ingest. `400 Bad Request` có thể có nghĩa một phần hoặc toàn bộ dòng bị reject; response body cung cấp lỗi cho các dòng bị từ chối.

Harness cần đánh dấu batch lỗi, parse error body và tính accepted points. Không tính cả batch là thành công chỉ vì một phần đã được ingest. Đặt `accept_partial` nhất quán giữa các trial.

### 8.4 Đo thời gian đến khi queryable

Định nghĩa rõ điểm kết thúc:

- **Acknowledgment latency:** từ lúc gửi request tới lúc nhận response.
- **Queryability latency:** từ lúc gửi request tới lúc point xuất hiện trong query.
- **Durability latency:** thời điểm dữ liệu đạt mức persistence/durability được cấu hình và tài liệu của product xác nhận.

Không thay thế ba số đo bằng một con số "write latency". Với InfluxDB 3 Core, default sync và `no_sync` có semantics khác nhau; ghi rõ đang đo thời điểm nào.
## 9. Thiết kế query benchmark

### 9.1 Lưu query suite

Mỗi query có ID ổn định, ví dụ:

| ID | Query class | Time range | Kết quả |
|---|---|---|---|
| Q01 | Last value | 5 phút | Một giá trị/device |
| Q02 | Aggregate by site | 1 giờ | Mean/count theo phút |
| Q03 | Drill-down | 24 giờ | Raw samples của một device |
| Q04 | Fleet overview | 7 ngày | Max/mean theo site |
| Q05 | Metadata | Cố định | Danh sách site/firmware |

Lưu query text, parameters, expected output row count, checksum và correctness tolerance cùng benchmark ID.

### 9.2 Giữ query result size cố định

Query trả 10 row không thể so trực tiếp với query trả 1 triệu row bằng latency đơn thuần. Ghi response bytes/rows và chia query theo class. Nếu so hai engine, cùng query phải trả cùng số row, cùng column và cùng precision.

### 9.3 Cache strategy

Tạo ít nhất hai profile:

- **Cold-cache:** dataset hoặc working set chưa nằm trong cache; ghi rõ cách tạo trạng thái cold.
- **Warm-cache:** chạy cùng query lặp lại tới khi cache state ổn định; đo sau warm-up.

Không giả định restart service luôn xóa hết cache: OS page cache, object store cache hoặc proxy cache có thể còn. Ghi cách kiểm soát cache và xác nhận bằng metric nếu có.

### 9.4 Query plan và tối ưu

Nếu query plan thay đổi giữa các phiên bản, lưu plan để giải thích chênh lệch. Với Flux dùng profiler; với InfluxDB 3 SQL có thể dùng `EXPLAIN ANALYZE VERBOSE`; với InfluxQL 1.x xem slow query log/query management nếu được bật.

Khi đo query throughput, không bật profiler/debug logging nặng trong trial chính trừ khi mục tiêu là đo overhead của chính profiler.

## 10. Warm-up, repetitions và thứ tự thử nghiệm

### 10.1 Các pha một trial

1. **Reset:** tạo namespace/dataset sạch hoặc restore snapshot đã xác minh.
2. **Load:** ghi dataset theo profile.
3. **Correctness:** kiểm tra response, counts, timestamps và query oracle.
4. **Warm-up:** chạy query/write ngắn để làm nóng connection/cache nếu profile yêu cầu.
5. **Ramp-up:** tăng concurrency từng nấc.
6. **Steady state:** giữ tải đủ lâu để metric ổn định.
7. **Peak/soak:** chạy burst và tải kéo dài.
8. **Recovery:** giảm tải, đo queue/backlog và latency hồi phục.
9. **Export results:** lưu log thô, manifest, metrics và cấu hình.

Correctness phải đạt trước khi bắt đầu ghi nhận số tốc độ dùng để so sánh.

### 10.2 Lặp lại và đảo thứ tự

Chạy ít nhất 3–5 trial cho mỗi cấu hình trong điều kiện có thể kiểm soát; nhiều hơn nếu biến động lớn. Không chạy tất cả trial A rồi mới chạy B nếu môi trường có xu hướng thay đổi theo thời gian. Dùng thứ tự luân phiên hoặc ngẫu nhiên, ví dụ A-B-B-A hoặc randomize theo seed.

Ghi nhận CPU background, storage latency và network trong từng trial. Nếu một trial bị backup hoặc maintenance chen vào, đánh dấu invalid theo tiêu chí đã định trước thay vì xóa kết quả bất lợi sau khi xem số liệu.

### 10.3 Báo độ phân tán

Báo median và p95/p99 cho latency; báo median throughput và độ phân tán giữa các trial. Có thể dùng confidence interval hoặc bootstrap khi số lần chạy đủ và phân phối không chuẩn.

Nếu throughput A = 100k points/s và B = 102k points/s nhưng biến động giữa trial ±5%, chưa đủ bằng chứng kết luận B nhanh hơn. Báo cả độ lớn cải thiện và độ không chắc chắn.

### 10.4 Tránh coordinated omission

Load generator dạng closed-loop chỉ gửi request tiếp theo khi request trước xong có thể tự giảm offered load khi server chậm. Điều này làm tail latency có vẻ thấp hơn thực tế đối với workload đến theo lịch cố định.

Chọn mô hình phát tải đúng với use case:

- Scheduled sensor writes: open-loop theo lịch phát sample.
- Dashboard người dùng: có thể closed-loop theo session/refresh.
- API backend: mô phỏng arrival distribution và burst thực tế.
- Alert evaluation: chạy theo chu kỳ cố định.

Báo offered load và achieved load cùng lúc. Nếu generator không giữ được tốc độ yêu cầu, trial không đại diện cho tải mục tiêu.
## 11. Công cụ benchmark và phạm vi sử dụng

### 11.1 TSBS

Time Series Benchmark Suite (TSBS) là bộ công cụ Go để tạo dataset và benchmark write/read cho một số time-series database, trong đó có InfluxDB. Dataset và query được tạo xác định bằng PRNG seed; dùng cùng seed giúp các database nhận cùng input và query.

TSBS phù hợp để tạo baseline và so sánh các workload đã được định nghĩa trong suite. Tuy nhiên, README hiện tại nêu TSBS chưa đo đồng thời insert và query. Nếu mục tiêu là mixed workload, cần custom harness hoặc công cụ khác có thể phát đồng thời write/query theo lịch.

Trước khi dùng TSBS với InfluxDB 3 hoặc một product cụ thể, xác minh adapter/API hỗ trợ đúng phiên bản đang benchmark. Không giả định một adapter InfluxDB cũ tự động tương thích với mọi endpoint của InfluxDB 3.

### 11.2 Custom harness

Một harness tối thiểu nên có:

- Dataset generator dùng seed cố định.
- Manifest và checksum.
- Loader có batch ID, retry policy và accepted/rejected accounting.
- Query runner lưu query ID, start/stop và output.
- Correctness verifier so với oracle.
- Load scheduler điều khiển arrival rate/concurrency.
- Metrics exporter ghi p50/p95/p99, throughput, error và resource.
- Report tổng hợp cùng version/config/environment.

Tách loader, verifier và benchmark runner để một lỗi trong phần đo không làm thay đổi dữ liệu kiểm chứng.

### 11.3 Đo phía client và server

Client đo thời gian end-to-end, gồm network, queue, server và response transfer. Server metrics giúp tách CPU, I/O, memory và queue. Dùng cả hai để xác định bottleneck.

Không chạy load generator trên cùng máy với database nếu mục tiêu là đo server capacity, trừ khi mô hình production thực sự chạy chung. Nếu chạy chung, ghi CPU/RAM của generator để không nhầm client bottleneck thành database bottleneck.
## 12. Khác biệt correctness theo thế hệ InfluxDB

### 12.1 InfluxDB 1.x và 2.x: TSM

TSM lưu point theo measurement, tag set và timestamp. Khi ghi duplicate point cùng identity, field set được hợp nhất; giá trị field trùng thường được lần ghi mới thay thế theo quy tắc duplicate point của TSM.

Vì vậy verifier phải phân biệt:

- Số input lines.
- Số point identity duy nhất.
- Số field values sau merge.
- Số duplicate cố ý trong dataset.

Nếu benchmark cố tình gửi duplicate, oracle phải mô tả kết quả sau merge, không đòi database trả lại nguyên số dòng đầu vào.

### 12.2 InfluxDB 3 Core

InfluxDB 3 Core nhận write qua WAL rồi đưa dữ liệu vào query path và persistence Parquet. Duplicate point identity vẫn dựa trên table, tag set và timestamp; nếu hai write cùng đặt một field key với giá trị khác nhau, không đảm bảo giá trị của lần ghi cuối sẽ thắng theo thứ tự gửi.

Do đó, dataset benchmark cần tránh conflicting duplicate ngoài ý muốn. Nếu test duplicate semantics, tách thành test case riêng và kiểm tra đúng hành vi được tài liệu product mô tả.

### 12.3 Partial write và type conflict

InfluxDB 3 Core có thể reject point do schema/type conflict trong khi các dòng hợp lệ khác của batch vẫn được ingest nếu partial writes được bật. Correctness verifier phải đếm accepted/rejected riêng và đối chiếu error response.

Đừng so throughput của một engine đã reject 2% dữ liệu với engine ingest đủ 100% mà không báo tỷ lệ reject. Throughput phải được tính trên số point hợp lệ thực sự được chấp nhận.

### 12.4 Timestamp precision

InfluxDB 3 Core hỗ trợ auto-detect timestamp magnitude trên một số write APIs; v1/v2 compatibility endpoints cần khai báo precision theo API. Để benchmark có thể tái lập, luôn khai báo precision rõ ràng và xác minh timestamp round-trip, ngay cả khi endpoint hỗ trợ auto.

Không trộn nanosecond với millisecond hoặc second mà không chuyển đổi. Timestamp sai bậc độ lớn có thể làm query range rỗng hoặc làm điểm rơi vào thời gian khác.

## 13. Ví dụ benchmark tái lập từ đầu đến cuối

Giả sử benchmark một workload cảm biến:

- 1.000 device.
- Mỗi device một point mỗi 10 giây.
- Thời lượng dataset 7 ngày.
- 60.480.000 point dự kiến.
- Field `temperature_c`, `humidity_pct`, `battery_mv`.
- Tags `site`, `device_id`, `firmware`.
- Timestamp UTC nanosecond.
- Seed cố định `20261207`.

### 13.1 Giai đoạn tạo dataset

1. Chốt generator version và seed.
2. Tạo Line Protocol theo manifest.
3. Canonicalize tag ordering và timestamp format.
4. Tính SHA-256 từng file.
5. Tính expected count theo measurement, site, device và time window.
6. Lưu query suite và expected aggregates.

### 13.2 Giai đoạn ghi

- Tạo database/bucket riêng cho trial.
- Pin InfluxDB build và client version.
- Ghi cùng thứ tự input và cùng timestamp precision.
- Giữ batch/durability profile giống nhau giữa A/B.
- Lưu status và error body của từng batch.
- Tính accepted/rejected points và write latency.

### 13.3 Giai đoạn correctness

Query lại:

- Tổng count.
- Count theo device/site.
- Min/max timestamp.
- Count theo từng phút.
- Min/max/mean temperature theo window.
- Field type và missing/null behavior.

So sánh với oracle độc lập. Nếu count hoặc aggregate sai, đánh dấu trial failed và không đưa latency vào bảng so sánh.

### 13.4 Giai đoạn performance

Sau correctness pass:

- Warm-up query và connection.
- Chạy 3–5 trial.
- Đo write throughput và p50/p95/p99.
- Chạy query suite với concurrency 1, 4, 8, 16.
- Chạy mixed workload theo lịch ingest và query đã định nghĩa.
- Chạy soak test.
- Ghi CPU, RAM, disk, network, queue và cache.
- Đo thời gian recovery sau peak.

### 13.5 Bảng kết quả mẫu

| Metric | Trial A | Trial B | Ghi chú |
|---|---:|---:|---|
| Accepted points | 60.480.000 | 60.480.000 | Phải bằng nhau |
| Rejected points | 0 | 0 | Nếu khác, correctness fail |
| Write throughput | 18.200 points/s | 20.100 points/s | Chỉ so khi accepted count giống |
| Write p95 | 180 ms | 165 ms | Cùng batch/durability profile |
| Query p95 | 820 ms | 760 ms | Cùng query suite và output |
| Query p99 | 2.4 s | 2.1 s | Cùng concurrency |
| Correctness | PASS | PASS | Oracle đã kiểm tra |
| CPU peak | 72% | 78% | Cùng host class |
| Memory peak | 11 GB | 12 GB | Cùng memory limit |

Các số trong bảng chỉ minh họa cách báo cáo, không phải benchmark thực tế hay cam kết hiệu năng của InfluxDB.

## 14. Tiêu chí loại một trial

Đặt tiêu chí trước khi chạy. Ví dụ trial bị loại khỏi so sánh chính nếu:

- Dataset checksum không khớp manifest.
- Server/client version hoặc config không đúng plan.
- Accepted point count không đạt expected count.
- Correctness oracle fail.
- Load generator không đạt offered load đã định.
- Có backup, antivirus scan hoặc job ngoài kế hoạch chen vào.
- CPU/network của load generator bão hòa.
- Server restart, OOM hoặc compaction backlog bất thường.
- Cache state không đúng profile cold/warm đã định.
- Log/metrics bị thiếu khiến không thể xác minh.

Không loại trial chỉ vì kết quả chậm hoặc không có lợi cho giả thuyết. Giữ raw result và lý do invalid để audit.

## 15. Báo cáo kết quả

Báo cáo benchmark nên gồm:

1. Câu hỏi và giả thuyết.
2. InfluxDB product/version/build.
3. Phần cứng, storage, network và OS.
4. Client/generator version, seed và manifest checksum.
5. Schema, cardinality, timestamp precision và dataset size.
6. Query suite, query language và expected output.
7. Write durability/partial-write settings.
8. Batch size, writer count và arrival model.
9. Query concurrency, time range và cache profile.
10. Correctness result: accepted/rejected, count, timestamp, aggregate và tolerance.
11. Throughput, p50/p95/p99, error rate và freshness.
12. CPU/RAM/disk/network/queue/cache metrics.
13. Số trial, median, spread và confidence interval nếu có.
14. Trial invalid và lý do.
15. Giới hạn áp dụng của kết quả và bước thử tiếp theo.

Kết luận phải nói rõ cấu hình nào nhanh hơn, nhanh hơn bao nhiêu trong workload nào, correctness có đạt không và kết quả có thể áp dụng tới phạm vi nào. Không suy ra "engine X nhanh hơn" từ một query hoặc một trial.

## 16. Checklist correctness và benchmark

- [ ] Câu hỏi benchmark và điều kiện pass/fail đã được viết rõ.
- [ ] Generator version, commit và seed được pin.
- [ ] Dataset manifest và checksum đã lưu.
- [ ] Schema, cardinality, field type và timestamp precision giống nhau.
- [ ] Query suite và parameters được cố định.
- [ ] Phần cứng, storage, network và software version được ghi lại.
- [ ] Cache profile và reset procedure được định nghĩa.
- [ ] Background jobs được kiểm soát hoặc mô phỏng có chủ đích.
- [ ] Số dòng input và expected point identity đã tính.
- [ ] Write response, accepted/rejected count và retry đã được ghi.
- [ ] Tổng count và count theo device/site/time window đã xác minh.
- [ ] Timestamp, timezone, precision và boundary đã kiểm tra.
- [ ] Field types, missing/null và duplicate semantics đã kiểm tra.
- [ ] Aggregate query khớp oracle độc lập trong tolerance đã định.
- [ ] InfluxQL/Flux/SQL dùng cùng semantics trước khi so tốc độ.
- [ ] Durability mode và partial-write policy giống nhau giữa các trial.
- [ ] Warm-up, ramp-up, steady-state, soak và recovery đã định nghĩa.
- [ ] Cold-cache và warm-cache được báo cáo tách biệt.
- [ ] Offered load và achieved load được ghi cùng nhau.
- [ ] Có ít nhất 3–5 trial hoặc giải thích số lần chạy khác.
- [ ] Thứ tự A/B được đảo hoặc ngẫu nhiên hóa.
- [ ] Báo median, p95/p99 và độ phân tán.
- [ ] Trial invalid được giữ lại cùng lý do loại.
- [ ] Chỉ so tốc độ sau khi correctness gate PASS.

## 17. Kết luận

Benchmark InfluxDB đáng tin cậy phải bắt đầu từ input và correctness, không phải từ đồng hồ bấm giờ. Pin generator, seed, manifest, schema, query suite và môi trường; xác nhận số point được chấp nhận, timestamp, field type, duplicate policy, time boundary và aggregate output bằng oracle độc lập. Chỉ khi kết quả đúng mới đo throughput, latency percentile, concurrency và resource.

TSM 1.x/2.x và InfluxDB 3 Core có khác biệt về duplicate point, write acknowledgment, partial write và timestamp precision. Giữ các semantics này cố định khi so sánh. Dùng TSBS cho workload mà suite hỗ trợ, nhưng bổ sung harness riêng nếu cần mixed write/query. Lặp nhiều trial, đảo thứ tự A/B, báo cache state và độ phân tán; một thay đổi chỉ được coi là nhanh hơn khi xử lý cùng công việc, trả kết quả đúng và đạt durability/SLO đã chọn.

### Tài liệu tham khảo chính thức và công cụ

- [Time Series Benchmark Suite (TSBS)](https://github.com/timescale/tsbs).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Troubleshoot rejected writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write Line Protocol API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Core — Write data and timestamp precision](https://docs.influxdata.com/influxdb3/core/write-data/).
- [InfluxDB 3 Core — Durability and ingest internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — SQL query basics](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB OSS 2.x — Duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — Storage engine internals](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 1.x — Line Protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).






