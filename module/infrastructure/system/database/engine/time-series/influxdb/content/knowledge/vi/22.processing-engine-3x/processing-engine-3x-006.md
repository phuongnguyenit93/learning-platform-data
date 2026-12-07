# Đọc, biến đổi và ghi dữ liệu tổng hợp từ plugin

> **Chương:** Processing Engine (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB; thực hành thu thập, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Processing Engine và luồng xử lý dữ liệu

Trong InfluxDB 3 Core và Enterprise, Processing Engine là môi trường Python được nhúng trong server. Plugin Python được gọi khi trigger tương ứng xảy ra; plugin có thể đọc batch vừa ghi, truy vấn dữ liệu hiện có, biến đổi kết quả và ghi point mới bằng API được runtime cung cấp.

Một luồng xử lý điển hình:

```mermaid
flowchart LR
    A["Telegraf / application"] --> B["InfluxDB 3 write"]
    B --> C["WAL flush"]
    C --> D["Trigger"]
    D --> E["Python plugin"]
    E --> F["Read batch or SQL query"]
    F --> G["Transform / aggregate"]
    G --> H["LineBuilder"]
    H --> I["influxdb3_local.write"]
    I --> J["Derived table"]
```

Plugin không cần tạo một kết nối client mới về chính server để ghi dữ liệu. Runtime truyền đối tượng `influxdb3_local` vào hàm entry point; đối tượng này cung cấp query, write và logging. `LineBuilder` cũng được cài sẵn trong Python builtins, vì vậy không import từ package bên ngoài. <sup>[1], [2]</sup>

### 1.1. Ba loại trigger và mục đích

| Trigger specification | Entry point | Khi chạy | Phù hợp với |
| --- | --- | --- | --- |
| `table:<TABLE_NAME>` | `process_writes()` | Khi table được flush vào WAL | Biến đổi/enrich dữ liệu vừa ghi, tạo thống kê theo batch |
| `all_tables` | `process_writes()` | Khi dữ liệu từ các table được flush vào WAL | Xử lý nhiều table có schema tương thích hoặc lọc theo tên table |
| `every:<DURATION>` hoặc `cron:<EXPRESSION>` | `process_scheduled_call()` | Theo lịch | Đọc một khoảng thời gian rồi tổng hợp định kỳ |
| `request:<PATH>` | `process_request()` | Khi có HTTP request | Tạo endpoint gọi xử lý theo yêu cầu |

Với bài toán tổng hợp time-series, thường chọn một trong hai kiểu:

- **WAL/write trigger:** cần phản hồi gần thời điểm ingest và phép biến đổi dựa trên batch mới nhận.
- **Scheduled trigger:** cần gom dữ liệu trong một khoảng 5 phút, 1 giờ hoặc ngày rồi ghi một điểm tổng hợp cho mỗi nhóm.

Không nhầm WAL batch với time window. Một lần `process_writes()` nhận các hàng được flush trong một batch; batch có thể chỉ bao phủ khoảng ngắn và không đại diện cho toàn bộ 5 phút nghiệp vụ. <sup>[1], [3]</sup>

## 2. Bật Processing Engine và tổ chức plugin

Processing Engine được kích hoạt khi server được cấu hình `--plugin-dir` hoặc biến môi trường `INFLUXDB3_PLUGIN_DIR`.

| Cách cài đặt | Trạng thái mặc định |
| --- | --- |
| Docker image | Đã bật; thư mục mặc định `/plugins` |
| DEB/RPM | Đã bật; thư mục mặc định `/var/lib/influxdb3/plugins` |
| Binary/source | Tắt cho tới khi cấu hình plugin directory |

Ví dụ khởi động thủ công:

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --plugin-dir ~/.influxdb3/plugins
```

Đường dẫn plugin là thư mục trên máy chủ InfluxDB, không phải đường dẫn local của client gửi write. Nếu cài từ tar archive, giữ thư mục `python/` cạnh binary `influxdb3` theo cấu trúc cài đặt; runtime cần Python đi kèm để thực thi plugin. <sup>[1]</sup>

### 2.1. Single-file và multi-file plugin

Plugin đơn giản có thể nằm trong một file:

```text
plugins/
└── sensor_rollup.py
```

Plugin lớn có thể tổ chức thành package:

```text
plugins/
└── sensor_rollup/
    ├── __init__.py       # Entry point của trigger
    ├── aggregate.py      # Hàm tổng hợp
    └── validation.py     # Kiểm tra dữ liệu
```

Với multi-file plugin, entry point tương thích trigger phải nằm trong `__init__.py`. Các module còn lại chứa helper để tách logic đọc, kiểm tra và biến đổi. <sup>[1]</sup>

## 3. Đọc dữ liệu vừa ghi qua TableBatch

Data-write plugin dùng đúng chữ ký:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    ...
```

`table_batches` là một sequence các dictionary. Mỗi dictionary đại diện cho một table:

| Key | Nội dung |
| --- | --- |
| `table_name` | Tên table chứa batch |
| `rows` | Danh sách các row vừa ghi |

Mỗi row là dictionary có các cột trong schema của table, bao gồm tag, field và time. Giá trị không có ở một row là `None`; timestamp được biểu diễn bằng số nguyên nanosecond. Đọc theo key, không dùng attribute access như `table_batch.table_name`. <sup>[4]</sup>

Ví dụ kiểm tra và ghi log batch:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        table_name = table_batch["table_name"]
        rows = table_batch["rows"]

        influxdb3_local.info(
            "table:", table_name,
            "rows:", len(rows),
        )

        for row in rows:
            device_id = row.get("device_id")
            temperature = row.get("temperature_c")

            if device_id is None or temperature is None:
                continue

            # Transform hoặc validate row tại đây.
```

### 3.1. WAL trigger không phải callback cho từng point

WAL trigger chạy khi InfluxDB flush dữ liệu vào Write-Ahead Log. Mặc định flush khoảng mỗi giây, nên một trigger có thể nhận nhiều row trong một batch; nó không nhất thiết được gọi một lần cho mỗi point hoặc mỗi HTTP write request.

Batch có thể chứa một hoặc nhiều table tùy trigger. Với `table:sensor_raw` chỉ nhận table đã chỉ định; với `all_tables` phải kiểm tra `table_name` trước khi giả định schema. <sup>[3]</sup>

### 3.2. Tổng hợp theo batch và tổng hợp theo time window khác nhau

Giả sử một batch có 20 mẫu nhiệt độ của thiết bị A. Tính mean của 20 mẫu đó tạo **batch mean**. Nếu 5 phút có 300 mẫu và được chia thành nhiều WAL batch, mean của batch cuối không phải mean của toàn bộ 5 phút.

| Kiểu xử lý | Input | Ý nghĩa kết quả |
| --- | --- | --- |
| Batch aggregate | Row nhận trong một lần trigger | Thống kê của batch đó |
| Time-window aggregate | Tất cả row thuộc khoảng thời gian được query | Thống kê của cửa sổ 5 phút/1 giờ/ngày |

Nếu cần một kết quả cho cả time window, dùng scheduled trigger để query nguồn theo time bounds rõ ràng, hoặc duy trì trạng thái tích lũy có checkpoint và quy tắc xử lý late data. Không gắn nhãn batch mean là hourly mean.

## 4. Biến đổi batch và ghi dữ liệu dẫn xuất

Ví dụ sau tính mean nhiệt độ theo thiết bị trong **mỗi WAL batch**. Nó phù hợp khi cần thống kê gần thời điểm ingest, chẳng hạn batch mean hoặc số mẫu vừa nhận:

```python
def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        # Chỉ xử lý nguồn; bỏ qua table khác.
        if table_batch["table_name"] != "sensor_raw":
            continue

        totals = {}
        for row in table_batch["rows"]:
            device_id = row.get("device_id")
            temperature = row.get("temperature_c")
            timestamp_ns = row.get("time")

            if device_id is None or temperature is None:
                continue

            key = str(device_id)
            state = totals.setdefault(
                key,
                {"sum": 0.0, "count": 0, "latest_time": 0},
            )
            state["sum"] += float(temperature)
            state["count"] += 1

            if timestamp_ns is not None:
                state["latest_time"] = max(
                    state["latest_time"],
                    int(timestamp_ns),
                )

        for device_id, state in totals.items():
            if state["count"] == 0:
                continue

            line = LineBuilder("sensor_batch_summary")
            line.tag("device_id", device_id)
            line.float64_field(
                "mean_temperature_c",
                state["sum"] / state["count"],
            )
            line.int64_field("sample_count", state["count"])

            if state["latest_time"] > 0:
                line.time_ns(state["latest_time"])

            influxdb3_local.write(line)

```

Kết quả là một point cho mỗi device có dữ liệu trong batch. Timestamp được lấy từ thời điểm mới nhất của các row đã gộp; nếu không có timestamp, server gán thời gian ghi theo cơ chế mặc định của line protocol.

### 4.1. Vì sao ví dụ lọc table trước khi ghi?

Trigger ở ví dụ này được tạo cho `table:sensor_raw`. Vì vậy, point ghi vào `sensor_batch_summary` không kích hoạt lại chính trigger đó. Nếu dùng `all_tables`, phải loại trừ table đích trong plugin trước khi xử lý; nếu không, output có thể trở thành input của lần chạy tiếp theo và tạo vòng lặp hoặc số liệu bị tổng hợp lặp.

### 4.2. Đặt tên và schema cho dữ liệu dẫn xuất

Thiết kế output như một measurement/table riêng:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Table | `sensor_batch_summary` | Phân biệt dữ liệu dẫn xuất với raw |
| Tag | `device_id` | Lọc/nhóm theo thiết bị |
| Field float | `mean_temperature_c` | Giá trị trung bình |
| Field integer | `sample_count` | Số mẫu đã gộp |
| Timestamp | Latest source row time | Gắn kết quả với thời điểm dữ liệu |

Giữ tag set ổn định, tránh đưa request ID hoặc giá trị duy nhất cho mỗi point thành tag nếu không cần truy vấn theo chiều đó. Kiểm tra kiểu field trước khi ghi; cùng một field không nên lúc là string, lúc là float.

## 5. Đọc dữ liệu bằng influxdb3_local.query()

Plugin có thể query dữ liệu trong database bằng API:

```python
rows = influxdb3_local.query(
    "SELECT device_id, temperature_c "
    "FROM sensor_raw "
    "WHERE time >= now() - INTERVAL '10 minutes'"
)

for row in rows:
    device_id = row.get("device_id")
    temperature = row.get("temperature_c")
```

Các điểm cần nhớ:

- API plugin hỗ trợ **SQL** cho `influxdb3_local.query()`; không truyền Flux hoặc InfluxQL vào đây.
- Mặc định query database mà trigger gắn vào; có thể truyền tên database riêng qua tham số `database`.
- Kết quả là list các dictionary; tên cột là key.
- Tag được trả về dưới dạng chuỗi; timestamp trả về là số nguyên nanosecond.
- SQL NULL trở thành Python `None`.
- Các kiểu Arrow ngoài tập được hỗ trợ có thể làm query raise `ValueError`. <sup>[5]</sup>

### 5.1. Dùng parameterized query

Khi giá trị lọc đến từ trigger arguments hoặc cấu hình, dùng parameter thay vì nối chuỗi:

```python
params = {"device": "pump-07"}
rows = influxdb3_local.query(
    """
    SELECT time, temperature_c
    FROM sensor_raw
    WHERE device_id = $device
      AND time >= now() - INTERVAL '15 minutes'
    """,
    params,
)
```

Giá trị parameter phải là string theo Python API hiện hành. Parameter dùng cho giá trị trong biểu thức SQL, không thay thế tên table/cột hoặc interval literal. Tên bảng và cột nên được cố định trong plugin hoặc kiểm tra bằng allowlist trước khi đưa vào query. <sup>[5], [6]</sup>

### 5.2. Query theo time window cố định

Scheduled trigger cung cấp `schedule_time` là datetime không có timezone, biểu diễn local timezone của server và được cắt tới giây. Có thể chuyển nó sang UTC, tính start/end, rồi truyền hai timestamp dạng string vào query:

```python
from datetime import timedelta, timezone

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    window_end = schedule_time.astimezone(timezone.utc)
    window_start = window_end - timedelta(minutes=5)

    rows = influxdb3_local.query(
        """
        SELECT
            device_id,
            AVG(temperature_c) AS mean_temperature_c,
            COUNT(*) AS sample_count
        FROM sensor_raw
        WHERE time >= $start_time
          AND time < $end_time
        GROUP BY device_id
        """,
        {
            "start_time": window_start.isoformat(),
            "end_time": window_end.isoformat(),
        },
    )
```

Hai mốc dùng khoảng nửa mở `[start, end)`: điểm đúng tại end thuộc cửa sổ kế tiếp, tránh tính hai lần ở ranh giới khi các cửa sổ liền nhau. API parameterized query chấp nhận timestamp literal ở dạng string RFC3339/RFC3339-like. <sup>[7], [8]</sup>

Tiếp tục trong cùng hàm `process_scheduled_call()` để biến kết quả SQL thành các point tổng hợp:

```python
    window_end_ns = int(window_end.timestamp()) * 1_000_000_000

    for row in rows:
        device_id = row.get("device_id")
        mean_temperature = row.get("mean_temperature_c")
        sample_count = row.get("sample_count")

        # SQL NULL được trả về thành None.
        if device_id is None or mean_temperature is None:
            continue
        if sample_count is None:
            continue

        line = LineBuilder("sensor_5m_rollup")
        line.tag("device_id", str(device_id))
        line.float64_field(
            "mean_temperature_c",
            float(mean_temperature),
        )
        line.int64_field("sample_count", int(sample_count))
        line.time_ns(window_end_ns)

        influxdb3_local.write(line)

    influxdb3_local.info(
        "sensor rollup rows:", len(rows),
        "window end:", window_end.isoformat(),
    )
```

Ở đây timestamp của mỗi point là mốc kết thúc cửa sổ, không phải thời điểm plugin hoàn tất. Với cùng measurement, tag set và timestamp, lần chạy lại cùng cửa sổ sẽ ghi lại cùng series/window; hãy giữ phép biến đổi xác định để backfill không làm thay đổi kết quả ngoài dự kiến.

## 6. LineBuilder và kiểu dữ liệu khi ghi

`LineBuilder` tạo line protocol cho point mới. Runtime cung cấp sẵn class này; không cần cài hoặc import client riêng.

| Phương thức | Kiểu field/tag | Lưu ý |
| --- | --- | --- |
| `tag(key, value)` | Tag string | Value được chuyển thành string |
| `int64_field(key, value)` | Signed 64-bit integer | Ví dụ số mẫu, số lỗi |
| `uint64_field(key, value)` | Unsigned 64-bit integer | Không chấp nhận số âm |
| `float64_field(key, value)` | Float64 | Giá trị nguyên vẫn được ghi dưới dạng float |
| `string_field(key, value)` | String | Quote và backslash được escape |
| `bool_field(key, value)` | Boolean | Ghi true/false theo line protocol |
| `time_ns(timestamp_ns)` | Timestamp | Nanosecond epoch |

Ví dụ:

```python
line = LineBuilder("pump_5m")
line.tag("device_id", "pump-07")
line.tag("site", "factory-a")
line.float64_field("flow_mean_lpm", 18.72)
line.int64_field("sample_count", 300)
line.bool_field("above_limit", False)
line.time_ns(1765000000000000000)

influxdb3_local.write(line)
```

### 6.1. Điều kiện hợp lệ

- Measurement không được chứa khoảng trắng.
- Tag/field key không được rỗng hoặc chứa khoảng trắng, dấu phẩy hay dấu bằng.
- Mỗi line phải có ít nhất một field; chỉ có tag và timestamp là không hợp lệ.
- Dùng đúng kiểu builder với schema đích; đừng ghi số lượng mẫu bằng float hoặc trạng thái bằng string nếu downstream mong đợi integer/boolean.
- Timestamp truyền vào `time_ns()` phải là nanosecond, không phải giây hoặc millisecond.

`line.build()` có thể dùng trong lúc debug để xem line protocol mà builder tạo ra; nó raise lỗi nếu chưa thêm field. <sup>[5]</sup>

## 7. Thứ tự ghi và flush dữ liệu

Hai API ghi thường dùng:

| API | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `influxdb3_local.write(line)` | Xếp line vào write queue của plugin | Cách mặc định khi ghi một hoặc nhiều point dẫn xuất |
| `influxdb3_local.write_to_db(db, line)` | Xếp line vào queue của database được chỉ định | Ghi kết quả sang database khác |
| `write_sync(line, no_sync=...)` | Ghi đồng bộ trong lúc plugin vẫn chạy | Chỉ dùng khi logic thực sự cần kết quả write ngay |
| `write_sync_to_db(db, line, no_sync=...)` | Ghi đồng bộ vào database khác | Trường hợp đặc biệt cần thứ tự đồng bộ |

`write()` và `write_to_db()` chỉ queue dữ liệu. InfluxDB flush các line này khi plugin kết thúc; các queued writes được flush sau những lệnh `write_sync`/`write_sync_to_db` mà plugin đã gọi. API đồng bộ yêu cầu tham số `no_sync`; đặt `no_sync=True` bỏ qua việc chờ WAL synchronization. <sup>[5]</sup>

Mẫu thông thường:

```python
for row in rows:
    line = LineBuilder("derived_metrics")
    line.tag("host", str(row["host"]))
    line.float64_field("cpu_mean", float(row["cpu_mean"]))
    influxdb3_local.write(line)

# Các line được queue ở trên sẽ flush khi hàm plugin kết thúc.
```

Không gọi `write_sync` cho từng row trong một vòng lặp lớn nếu không cần xác nhận đồng bộ cho từng point; cách đó làm tăng latency của plugin và write path. Không ghi vào database nội bộ `_internal`; write API từ chối target này.

## 8. Tạo trigger và kiểm thử plugin

Quy trình cơ bản:

1. Bật Processing Engine và đặt file plugin trong plugin directory.
2. Viết entry point đúng chữ ký trigger.
3. Test plugin bằng CLI trước khi tạo trigger production.
4. Tạo trigger gắn plugin với database và thời điểm chạy.
5. Kiểm tra logs, output table và trạng thái trigger.

### 8.1. Test scheduled plugin

```bash
influxdb3 test schedule_plugin \
  --database sensors \
  --token "$AUTH_TOKEN" \
  --schedule "0 0/5 * * * ?" \
  sensor_rollup.py
```

`--schedule` trong lệnh test nhận Quartz cron 6 trường; ví dụ trên mô phỏng mỗi 5 phút. Lệnh test thực thi plugin nhưng không tạo trigger production. Query vẫn chạy trên server được chỉ định; các write không được commit mà được trả về để kiểm tra kết quả. <sup>[9]</sup>

### 8.2. Test data-write plugin

```bash
influxdb3 test wal_plugin \
  --database sensors \
  --token "$AUTH_TOKEN" \
  --lp "sensor_raw,device_id=pump-07 temperature_c=28.4 1765000000000000000" \
  sensor_batch.py
```

`--lp` truyền một line protocol mẫu để test plugin WAL. Dùng dữ liệu đại diện cho schema thật, bao gồm tag, field và timestamp; xem plugin trả về point nào, log gì và lỗi nào trước khi gắn trigger. <sup>[3]</sup>

### 8.3. Tạo scheduled trigger

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --error-behavior log \
  sensor_rollup
```

Trigger `every:5m` gọi `process_scheduled_call()` theo chu kỳ năm phút. Có thể dùng Quartz cron sáu trường nếu cần lịch cụ thể:

```bash
influxdb3 create trigger \
  --database sensors \
  --path daily_rollup.py \
  --trigger-spec "cron:0 0 2 * * ?" \
  daily_rollup
```

Cron trigger dùng thứ tự trường: giây, phút, giờ, ngày trong tháng, tháng, thứ trong tuần. Đây là cú pháp mở rộng sáu trường của Processing Engine, không nhầm với cron năm trường thường gặp trong Linux crontab. <sup>[10]</sup>

### 8.4. Tạo write trigger

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_batch.py \
  --trigger-spec "table:sensor_raw" \
  --error-behavior log \
  sensor_batch_transform
```

Chọn `table:sensor_raw` nếu chỉ cần xử lý một nguồn cụ thể. Dùng `all_tables` khi plugin có thể xử lý nhiều schema và đã lọc table không liên quan. Write trigger được gọi khi dữ liệu của table được flush vào WAL, mặc định khoảng mỗi giây. <sup>[3], [10]</sup>

### 8.5. Trigger arguments và execution mode

Có thể truyền cấu hình vào plugin khi tạo trigger:

```bash
influxdb3 create trigger \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --trigger-arguments "window_minutes=5,target_table=sensor_5m" \
  --error-behavior log \
  sensor_rollup
```

Plugin nhận `args` dưới dạng mapping string-to-string. Parse và kiểm tra giá trị trước khi dùng; không nối trực tiếp chuỗi không tin cậy vào SQL identifier hoặc code.

Trigger mặc định chạy đồng bộ: một lần chạy chờ lần trước hoàn tất. Có thể bật `--run-asynchronous` để nhiều instance chạy đồng thời; chỉ bật khi plugin an toàn khi concurrent execution, không ghi đè/chồng lấn dữ liệu và không phụ thuộc state mutable dùng chung. <sup>[10]</sup>

## 9. Logging, cache và xử lý lỗi

### 9.1. Ghi log từ plugin

Dùng các mức log được runtime cung cấp:

```python
influxdb3_local.info("Rollup completed", "rows:", 12)
influxdb3_local.warn("No samples found for this window")
influxdb3_local.error("Query or transform failed")
```

Ba mức INFO, WARN và ERROR được ghi vào `system.processing_engine_logs` trong database gắn với trigger và xuất hiện trong output của lệnh test. Có thể query để điều tra:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Tránh log toàn bộ row hoặc payload lớn ở production; ưu tiên trigger name, table, row count, time window và mã lỗi để giữ log dễ đọc. <sup>[5]</sup>

### 9.2. Dùng cache cho trạng thái ngắn hạn

`influxdb3_local.cache` lưu Python object giữa các lần chạy plugin. Cache mặc định thuộc phạm vi database + trigger; có thể chọn global cache dùng chung trong process.

```python
# Lưu số lần quan sát gần đây, tự hết hạn sau 10 phút.
influxdb3_local.cache.put(
    "sensor_rollup:last_count",
    300,
    ttl=600,
)

previous_count = influxdb3_local.cache.get(
    "sensor_rollup:last_count",
    default=0,
)
```

Cache có giới hạn quan trọng:

- Cache được giữ trong bộ nhớ và bị xóa khi server restart.
- Trong production, entry không tự hết hạn nếu không đặt `ttl`.
- Cache test mặc định có TTL 30 phút khi không chỉ định.
- Global cache được chia sẻ giữa các trigger trong cùng process; tránh dùng key chung thiếu namespace.

Vì vậy, cache phù hợp cho state tạm, dedup window ngắn hoặc counter phục vụ xử lý; không dùng nó làm nguồn dữ liệu bền vững duy nhất cho tổng hợp cần khôi phục sau restart. Nếu cần state lâu dài, ghi checkpoint/aggregate vào table riêng rồi query lại. <sup>[5]</sup>

### 9.3. Chính sách lỗi của trigger

Khi tạo trigger, chọn một trong ba hành vi:

| Giá trị | Hành vi | Dùng khi |
| --- | --- | --- |
| `log` | Ghi lỗi và tiếp tục lịch/trigger | Mặc định; phù hợp khi cần quan sát rồi xử lý |
| `retry` | Thử chạy lại ngay sau lỗi | Chỉ phù hợp với lỗi transient có khả năng tự hết |
| `disable` | Tự động disable trigger khi có lỗi | Phù hợp khi chạy tiếp có thể gây hại hoặc cần can thiệp |

Không cấu hình retry vô điều kiện cho lỗi logic như SQL sai, schema mismatch hoặc type error; lỗi deterministic sẽ lặp lại. Khi plugin bị cancel do server shutdown hoặc trigger bị disable/delete, các API query/write/log có thể raise `KeyboardInterrupt`. Không bắt `BaseException` để nuốt tín hiệu hủy; để plugin thoát gọn. <sup>[5], [10]</sup>

## 10. Chạy Processing Engine trong Enterprise cluster

Trong InfluxDB 3 Enterprise cluster, nên chạy Processing Engine trên một **standalone process node**:

- Khởi động node với `--mode=process` và `--plugin-dir`.
- Process node không nhận write dữ liệu và không phục vụ query trực tiếp.
- WAL trigger đọc WAL files của từng ingest node từ object storage rồi gọi `process_writes()`.
- Scheduled trigger gọi `process_scheduled_call()` theo lịch.
- Plugin query thông qua internode protocol tới query node; write và log được chuyển tới ingest node.
- Các ingest node và query node cần cấu hình `--internode-bind-addr`.

Sơ đồ:

```mermaid
flowchart LR
    W["Client / Telegraf"] --> I["Ingest node"]
    I --> O["Object storage / WAL"]
    O --> P["Standalone process node"]
    P --> Q["Query node"]
    Q --> P
    P --> I
    I --> D["Derived table"]
```

Trong cluster, tạo trigger trên đúng process node bằng `--node-spec nodes:<PROCESS_NODE_ID>`. Mặc định `--node-spec all` áp dụng lên mọi process node; nếu chọn nhiều process node, WAL/scheduled trigger có thể chạy nhiều lần cho cùng event. Đây là nguyên nhân gây duplicate rollup nếu không pin trigger hoặc thiết kế idempotent. <sup>[11]</sup>

Ví dụ tạo scheduled trigger trên một process node:

```bash
influxdb3 create trigger \
  --host http://PROCESS_HOST:8181 \
  --database sensors \
  --path sensor_rollup.py \
  --trigger-spec "every:5m" \
  --node-spec "nodes:PROCESS_NODE_ID" \
  sensor_rollup
```

### 10.1. Giới hạn theo sản phẩm

- **InfluxDB 3 Core:** Processing Engine chạy trong server process; plugin directory bật runtime.
- **InfluxDB 3 Enterprise:** hỗ trợ Processing Engine trên single node hoặc process node riêng trong cluster.
- **InfluxDB 3 Cloud:** sản phẩm managed có giới hạn khác với self-managed Enterprise; tài liệu hiện hành chỉ cho phép scheduled triggers (`every`/`cron`), không có table WAL trigger hoặc request trigger. Việc upload plugin và dùng plugin repository cũng bị giới hạn theo dịch vụ. Kiểm tra đúng sản phẩm/plan trước khi thiết kế luồng ingest-trigger. <sup>[1], [11], [12]</sup>

## 11. Tính đúng đắn và hiệu năng của rollup

### 11.1. Dùng cửa sổ nửa mở và timestamp ổn định

Với các cửa sổ liên tiếp, nên dùng:

\[
[start, end)
\]

Tức là lấy point có `time >= start` và `time < end`. Point ở ranh giới end chỉ thuộc cửa sổ kế tiếp, tránh đếm hai lần khi query hai khoảng liền nhau.

Timestamp của rollup thường là thời điểm bắt đầu hoặc kết thúc cửa sổ; chọn một quy ước và giữ nhất quán. Không dùng thời điểm plugin kết thúc ngẫu nhiên nếu dashboard cần căn theo ranh giới 5 phút hoặc giờ.

### 11.2. Thiết kế ghi lặp an toàn

Một plugin có thể được test lại, retry sau lỗi hoặc chạy lại cùng time window. Thiết kế output theo identity ổn định:

- Measurement/table đích.
- Bộ tag xác định series, ví dụ `device_id` và `site`.
- Field có kiểu ổn định.
- Timestamp xác định bucket.

Khi cùng một series và timestamp được ghi lại, hãy tính lại từ nguồn và ghi cùng bộ field thay vì cộng thêm vào rollup cũ. Nếu dùng `write` queue, không giả định plugin có transaction exactly-once bao trùm query và write; hãy kiểm thử retry và manual rerun trên dữ liệu mẫu.

### 11.3. Tránh vòng lặp trigger

Nếu trigger dùng `all_tables` và plugin ghi vào cùng database, output table cũng có thể kích hoạt trigger. Cách phòng tránh:

1. Dùng `table:<source>` thay vì `all_tables` nếu chỉ có một nguồn.
2. Nếu bắt buộc dùng `all_tables`, bỏ qua table đích ngay đầu vòng lặp.
3. Tách raw và derived tables.
4. Không để output plugin có schema khiến plugin hiểu nhầm là raw input.

Không chỉ dựa vào việc trigger đang chạy đồng bộ để tránh loop; output đã queue sẽ flush sau khi plugin hoàn tất và có thể trở thành input của WAL flush sau đó.

### 11.4. Giảm dữ liệu phải đọc và chuyển qua Python

- Đưa time predicate và tag filter vào SQL.
- Chỉ chọn các cột cần cho phép tính; tránh `SELECT *` trên table rộng.
- Dùng SQL `GROUP BY` và aggregate như `AVG`, `COUNT`, `MIN`, `MAX` để database giảm số row trước khi trả về Python.
- Giữ query range hữu hạn; tránh quét toàn bộ lịch sử ở mỗi lần scheduled trigger.
- Với batch trigger, chỉ duyệt row một lần và tích lũy trong dictionary theo key cần nhóm.
- Tránh log từng row khi volume lớn.

Ví dụ aggregate ngay trong SQL:

```sql
SELECT
    device_id,
    AVG(temperature_c) AS mean_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c,
    COUNT(*) AS sample_count
FROM sensor_raw
WHERE time >= $start_time
  AND time < $end_time
GROUP BY device_id;
```

Python chỉ nhận một row cho mỗi device thay vì phải tải tất cả mẫu thô về process.

### 11.5. Tránh xử lý nặng trong write trigger

Write trigger thường chạy trên đường xử lý dữ liệu ingest. Nếu plugin thực hiện query rộng, gọi API ngoài chậm hoặc tính toán CPU lớn, nó có thể làm tăng thời gian xử lý trigger và backlog. Dùng write trigger cho phép biến đổi nhẹ theo batch; chuyển aggregation nhiều phút/giờ hoặc báo cáo lớn sang scheduled trigger. Chỉ bật asynchronous khi đã thiết kế chống chạy chồng lấn.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Plugin không được nạp | Chưa cấu hình `--plugin-dir` hoặc sai đường dẫn | Kiểm tra plugin directory và trạng thái Processing Engine |
| Trigger không gọi đúng hàm | Sai entry point so với trigger spec | WAL dùng `process_writes`; schedule dùng `process_scheduled_call` |
| `table_batch.table_name` báo lỗi | TableBatch là dictionary | Dùng `table_batch["table_name"]` |
| Batch aggregate nhỏ hơn số liệu 5 phút | Mỗi trigger chỉ nhận WAL batch hiện tại | Dùng scheduled SQL query theo time window |
| Query không chạy với Flux/InfluxQL | `influxdb3_local.query()` chỉ hỗ trợ SQL | Viết lại query bằng SQL |
| Parameter query raise TypeError | Truyền int/float vào mapping args | Chuyển giá trị parameter thành string |
| Row thiếu tag/field | SQL NULL thành `None` | Kiểm tra null trước khi cast hoặc ghi |
| `LineBuilder` báo InvalidLineError | Chưa thêm field | Thêm ít nhất một field trước khi write/build |
| Ghi lỗi kiểu dữ liệu | Builder method không khớp schema field | Dùng `float64_field`, `int64_field`, `bool_field` hoặc `string_field` đúng kiểu |
| Output bị nhân đôi | Retry, concurrent trigger hoặc nhiều process node chạy cùng trigger | Dùng timestamp/tag ổn định, idempotent write và pin trigger vào process node |
| Plugin tự kích hoạt lại | Trigger all_tables nhận cả derived table | Dùng table-specific trigger hoặc loại trừ output table |
| Query trong plugin không thấy line vừa write | `write()` chỉ queue tới khi plugin kết thúc | Không đọc lại queued output trong cùng lần chạy; chỉ dùng write_sync khi cần đồng bộ |
| Trigger bị retry liên tục | Lỗi SQL/schema deterministic | Sửa lỗi trước; chọn error behavior phù hợp |
| Plugin mất state sau restart | Cache là in-memory | Lưu checkpoint bền vững trong table và nạp lại bằng query |
| Query raise ValueError với cột Arrow lạ | API chỉ hỗ trợ một tập kiểu dữ liệu | Cast/select kiểu được hỗ trợ trong SQL hoặc điều chỉnh schema |

## 13. Bài tập tự kiểm tra có đáp án

**Câu 1.** `process_writes()` nhận dữ liệu ở thời điểm nào?  
**Đáp án:** Khi dữ liệu của table được flush vào WAL; mặc định khoảng mỗi giây, không phải một lần gọi cho mỗi point.

**Câu 2.** `table_batches` chứa gì?  
**Đáp án:** Sequence các dictionary; mỗi dictionary có `table_name` và `rows`, mỗi row là dictionary các cột của table.

**Câu 3.** Khi nào nên dùng scheduled trigger thay cho WAL trigger?  
**Đáp án:** Khi cần tổng hợp toàn bộ một time window cố định như 5 phút hoặc 1 giờ, thay vì thống kê trong batch mới nhận.

**Câu 4.** `influxdb3_local.query()` hỗ trợ ngôn ngữ nào?  
**Đáp án:** SQL.

**Câu 5.** Query parameters trong Python API phải có kiểu gì?  
**Đáp án:** Giá trị string; timestamp cũng có thể truyền dưới dạng string RFC3339/RFC3339-like.

**Câu 6.** SQL NULL được trả về Python dưới dạng gì?  
**Đáp án:** `None`.

**Câu 7.** `LineBuilder` có bắt buộc import không?  
**Đáp án:** Không. Runtime cài class vào Python builtins trước khi plugin chạy.

**Câu 8.** `influxdb3_local.write()` flush dữ liệu lúc nào?  
**Đáp án:** Queue các line và flush khi plugin hoàn tất.

**Câu 9.** Vì sao trigger all_tables có thể gây loop?  
**Đáp án:** Plugin ghi output vào table khác; WAL flush của table đích lại kích hoạt cùng trigger nếu không lọc.

**Câu 10.** Cache có phải nơi lưu trạng thái bền vững qua server restart không?  
**Đáp án:** Không. Cache trong bộ nhớ bị xóa khi server restart; state cần phục hồi phải lưu bền vững trong database.

**Câu 11.** Trong Enterprise cluster, vì sao cần pin trigger vào process node?  
**Đáp án:** Tránh cùng WAL/schedule event được xử lý trên nhiều process node và tạo rollup trùng.

**Câu 12.** Vì sao nên dùng `[start, end)` cho time window?  
**Đáp án:** Point đúng tại ranh giới end chỉ thuộc cửa sổ kế tiếp, tránh tính lặp giữa hai khoảng liền nhau.

## 14. Checklist triển khai plugin đọc, biến đổi và ghi dữ liệu

- [ ] Xác minh sản phẩm InfluxDB 3 Core, Enterprise hay Cloud và loại trigger được hỗ trợ.
- [ ] Bật Processing Engine bằng plugin directory.
- [ ] Chọn đúng trigger: WAL batch cho xử lý ingest; schedule cho time-window aggregation.
- [ ] Định nghĩa entry point đúng chữ ký.
- [ ] Dùng `table_batches` theo dictionary keys; kiểm tra table name và NULL.
- [ ] Dùng SQL qua `influxdb3_local.query()`; giới hạn time range và cột cần đọc.
- [ ] Dùng parameterized query với giá trị string; không parameter hóa table/column identifier.
- [ ] Dùng `LineBuilder` với field type và timestamp nanosecond đúng.
- [ ] Dùng time window `[start, end)` và timestamp output ổn định.
- [ ] Thiết kế idempotent khi retry, manual run hoặc backfill.
- [ ] Tránh trigger loop bằng table-specific trigger hoặc filter output table.
- [ ] Hiểu queued writes chỉ flush khi plugin hoàn tất.
- [ ] Theo dõi logs, trigger error behavior và queue delay.
- [ ] Trong Enterprise cluster, chạy process node riêng và pin trigger vào một node.
- [ ] Test bằng `influxdb3 test wal_plugin` hoặc `influxdb3 test schedule_plugin` trước khi enable production.
- [ ] Lưu state quan trọng vào database, không phụ thuộc cache qua restart.

### Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/): kiến trúc, bật engine, plugin và trigger.
2. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/): luồng WAL, scheduled, HTTP triggers, ví dụ query/transform/write.
3. [InfluxDB 3 Core — Create a data-write plugin](https://docs.influxdata.com/influxdb3/core/plugins/): `process_writes()`, table trigger và batch rows.
4. [InfluxDB 3 Core — Python API reference: TableBatch](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): cấu trúc batch và row dictionaries.
5. [InfluxDB 3 Core — Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/): query, write, LineBuilder, logs, cache và exceptions.
6. [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): parameter values, timestamp string và giới hạn identifier.
7. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): timestamp literals và SQL syntax.
8. [InfluxDB 3 Core — SQL cast types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/): cast timestamp và kiểu dữ liệu.
9. [InfluxDB 3 Core — Test schedule plugin](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/test/schedule_plugin/): test plugin schedule, Quartz cron và input arguments.
10. [InfluxDB 3 Core — Create trigger CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/create/trigger/): trigger specification, cron sáu trường và error behavior.
11. [InfluxDB 3 Enterprise — Run plugins in a cluster](https://docs.influxdata.com/influxdb3/enterprise/plugins/): process node, WAL/query/write routing và node pinning.
12. [InfluxDB 3 Cloud — CLI limitations](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/): các trigger type được dịch vụ Cloud hỗ trợ.

**Ghi nhớ:** WAL plugin xử lý batch vừa flush; scheduled plugin phù hợp đọc và tổng hợp một time window. Dùng SQL để giảm dữ liệu trước khi đưa sang Python, `LineBuilder` để tạo point có schema ổn định và `influxdb3_local.write()` để queue kết quả. Thiết kế time window nửa mở, timestamp/tag identity ổn định, tránh trigger loop và kiểm thử retry/concurrency trước khi triển khai production.
