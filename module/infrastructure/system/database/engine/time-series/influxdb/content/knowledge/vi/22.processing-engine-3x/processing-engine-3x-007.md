# Trạng thái trong bộ nhớ, vòng đời và giới hạn khi khởi động lại

> **Chương: Processing Engine (3.x).** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào trạng thái mà Python plugin của InfluxDB 3 Processing Engine giữ trong RAM, cách trạng thái đó sống qua các lần trigger, điều gì xảy ra khi server khởi động lại, và khác biệt giữa InfluxDB 3 Core với InfluxDB 3 Enterprise khi phục hồi scheduler. Trọng tâm là chọn đúng nơi lưu state, tránh giả định cache là dữ liệu bền vững, và thiết kế plugin an toàn khi một invocation có thể chạy lại.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt biến cục bộ của một lần chạy, cache của Processing Engine, dữ liệu bền vững trong database và scheduler restart state.
2. Dùng cache trigger-local và global đúng phạm vi.
3. Chọn TTL phù hợp, hiểu cache test và production có default TTL khác nhau.
4. Khôi phục cache sau restart bằng cách nạp lại từ nguồn dữ liệu bền vững.
5. Giải thích vòng đời của write trigger, scheduled trigger và request trigger.
6. Xử lý trigger chạy đồng thời, cache key bị cập nhật cạnh tranh và trạng thái cũ.
7. Phân biệt hành vi restart của InfluxDB 3 Core single-node với Enterprise dedicated process node từ 3.12.
8. Hiểu checkpoint scheduler, WAL replay, missed schedule ticks, pending retries và request không được replay.
9. Thiết kế plugin idempotent để chịu được at-least-once execution.
10. Giám sát watermark, queue, log và restart checkpoint để phát hiện trigger bị tụt sau outage.

## 2. Phạm vi phiên bản

Bài này mô tả Processing Engine của InfluxDB 3.x, chủ yếu theo tài liệu hiện hành của InfluxDB 3 Core và các khả năng riêng của InfluxDB 3 Enterprise:

- **InfluxDB 3 Core:** Processing Engine chạy trong server process. Plugin cache tồn tại giữa các lần thực thi plugin nhưng bị xóa khi server restart. Core không có kiến trúc dedicated process node của Enterprise.
- **InfluxDB 3 Enterprise 3.12 trở lên:** có thể chạy Processing Engine trên process node riêng trong cluster. Process node lưu scheduler state vào object storage để phục hồi lịch, vị trí đọc WAL và retry sau restart.
- **Enterprise scheduler checkpoint không phải plugin cache persistence:** checkpoint giữ trạng thái điều phối trigger; nó không biến cache Python trong RAM thành kho lưu trữ bền vững. Python cache vẫn được xóa khi server process restart theo Python API reference.

Không lấy semantics restart của Enterprise process node áp dụng cho Core single-node. Cũng không suy ra dữ liệu cache được lưu xuống Parquet chỉ vì database sử dụng object storage.

## 3. Năm loại trạng thái cần phân biệt

Một plugin có thể làm việc với nhiều loại state. Chúng có vòng đời và mức độ bền vững khác nhau.

| Loại trạng thái | Ví dụ | Phạm vi sống | Sau server restart |
|---|---|---|---|
| Biến trong invocation | Biến local, list tạm, kết quả tính toán | Một lần gọi hàm | Mất khi invocation kết thúc |
| Processing Engine cache | Counter, last lookup, response cache | Giữa các invocation trong cùng process; có thể có TTL | Bị xóa |
| Dữ liệu lưu trong database | Cursor đã xử lý, trạng thái thiết bị, kết quả tổng hợp | Theo retention và chính sách lưu trữ database | Còn nếu write đã được lưu bền vững |
| Trigger configuration/state | Plugin path, lịch, disabled/enabled, error behavior | Theo cấu hình trigger | Cấu hình trigger tồn tại; trạng thái disabled được giữ từ Core 3.11 |
| Enterprise scheduler restart state | WAL watermark, schedule ticks, pending retries | Process node trong cluster | Được lưu object storage và phục hồi theo giới hạn của Enterprise |

Có hai câu hỏi khác nhau khi thiết kế state:

1. **State có cần tồn tại giữa hai lần chạy plugin không?** Nếu có, cache có thể phù hợp.
2. **State có phải sống sót qua restart, crash, thay node hoặc outage dài không?** Nếu có, cần một nguồn bền vững như database hoặc cơ chế checkpoint được phiên bản hỗ trợ.

Cache phù hợp để tăng tốc hoặc giữ state tạm thời. Database/object storage phù hợp để giữ dữ liệu mà hệ thống phải khôi phục chính xác sau sự cố.

## 4. Vòng đời của một plugin invocation

Processing Engine là Python VM nhúng trong InfluxDB 3. Trigger gọi plugin khi có sự kiện ghi dữ liệu, lịch đến hạn hoặc HTTP request.

```mermaid
flowchart TD
    A["Trigger event"] --> B["Load plugin và tạo invocation context"]
    B --> C["Đọc arguments và state"]
    C --> D["Query / xử lý / gọi dịch vụ"]
    D --> E["Ghi kết quả hoặc cập nhật cache"]
    E --> F["Invocation hoàn tất"]
    F --> G["Engine chờ trigger tiếp theo"]
    H["Server restart"] --> I["RAM cache bị xóa"]
    I --> J["Plugin chạy lại và warm cache"]
    K["Enterprise process restart"] --> L["Đọc scheduler checkpoint"]
    L --> M["Replay lịch / tiếp tục WAL / retry"]
```

Ba loại entry point phổ biến:

| Trigger | Entry point | Khi chạy |
|---|---|---|
| WAL/write | process_writes() | Khi dữ liệu được flush vào WAL cho table được chọn |
| Scheduled | process_scheduled_call() | Theo every hoặc cron |
| HTTP request | process_request() | Khi client gọi endpoint /api/v3/engine/... |

Mỗi invocation nhận đối tượng influxdb3_local để query, write, log và truy cập cache. Sau khi invocation hoàn tất, biến local của hàm không còn là nơi lưu state cho lần chạy tiếp theo. Muốn giữ giá trị giữa các invocation, dùng cache hoặc lưu dữ liệu ra database.

### 4.1. Trạng thái trong hàm không tự tồn tại qua lần gọi tiếp

Ví dụ sau chỉ giữ counter trong một invocation:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    counter = 0
    counter += 1
    influxdb3_local.info("counter:", counter)
```

Mỗi lần hàm chạy, counter lại bắt đầu từ 0. Việc module Python được giữ trong plugin directory không có nghĩa các biến local của một invocation được lưu như database record.

Nếu muốn counter tồn tại giữa các invocation trong cùng process, dùng cache. Nếu muốn counter tồn tại qua restart, ghi checkpoint vào database hoặc một kho bền vững khác.

## 5. Cache API của Processing Engine

Plugin truy cập cache qua đối tượng chia sẻ influxdb3_local:

```python
cache = influxdb3_local.cache
```

Cache hỗ trợ ba thao tác chính:

| Method | Tham số | Kết quả |
|---|---|---|
| put(key, value, ttl=None, use_global=False) | Key, Python object, TTL giây, chọn namespace | Lưu giá trị |
| get(key, default=None, use_global=False) | Key, giá trị mặc định, namespace | Trả giá trị hoặc default/None |
| delete(key, use_global=False) | Key và namespace | True nếu xóa được, False nếu không có |

Ví dụ:

```python
cache = influxdb3_local.cache

cache.put("last_successful_run", "2026-12-07T08:00:00")
last_run = cache.get("last_successful_run", default=None)

if last_run is None:
    influxdb3_local.info("Cache is empty; initialize state")

deleted = cache.delete("temporary_lookup")
influxdb3_local.info("deleted:", deleted)
```

Cache có thể lưu Python object. Tuy nhiên, hãy giữ object nhỏ, có cấu trúc rõ và có thể tạo lại. Tránh lưu cả dataset lớn, kết quả query khổng lồ hoặc dữ liệu nhạy cảm không cần thiết.

## 6. Hai namespace: trigger-local và global

Cache có hai namespace với phạm vi khác nhau.

| Namespace | Cách chọn | Phạm vi | Dùng khi |
|---|---|---|---|
| Trigger-local | Mặc định, use_global=False | Một cặp database và trigger | Counter, cursor tạm, lookup riêng cho trigger |
| Global | use_global=True | Tất cả trigger trong cùng process | Cấu hình hoặc lookup dùng chung |

### 6.1. Ưu tiên trigger-local

Mỗi trigger thường có logic và vòng đời riêng. Dùng namespace mặc định giúp tránh một plugin vô tình ghi đè key của plugin khác.

Ví dụ:

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    count = cache.get("run_count", default=0)
    count += 1
    cache.put("run_count", count)

    influxdb3_local.info("This trigger has run", count, "times")
```

Nếu trigger khác cũng dùng key run_count nhưng không bật use_global, state của nó được cô lập theo trigger.

### 6.2. Chỉ dùng global khi thực sự cần chia sẻ

Ví dụ nhiều trigger cần dùng cùng một bảng ánh xạ mã thiết bị:

```python
# Trigger A: nạp lookup vào global namespace
influxdb3_local.cache.put(
    "device_lookup_v1",
    {"sensor-01": "hcm", "sensor-02": "danang"},
    ttl=3600,
    use_global=True,
)

# Trigger B: đọc lookup từ global namespace
lookup = influxdb3_local.cache.get(
    "device_lookup_v1",
    default={},
    use_global=True,
)
```

Global nghĩa là chia sẻ giữa các trigger trong cùng process. Trong Enterprise cluster có nhiều process node, không coi global cache là distributed cache dùng chung giữa các node. Mỗi process có vùng nhớ riêng; dữ liệu không tự đồng bộ sang process node khác.

Nếu nhiều process node cần cùng cấu hình, hãy tải từ database/object storage hoặc nguồn cấu hình dùng chung, rồi cache cục bộ trên từng node.

## 7. TTL và vòng đời của cache entry

TTL (time-to-live) là thời gian tính bằng giây mà một cache entry được phép tồn tại.

Ví dụ cache response API trong 5 phút:

```python
influxdb3_local.cache.put(
    "weather_api_response",
    response_data,
    ttl=300,
)
```

Các quy tắc cần nhớ:

- TTL không truyền nghĩa là không đặt thời hạn tự hết hạn.
- Trong production, entry không có TTL có thể tồn tại đến khi server process restart hoặc bị xóa rõ ràng.
- Trong test cache dùng influxdb3 test, TTL mặc định khi không truyền là 30 phút.
- Entry đã hết hạn sẽ bị loại khi đọc; việc truy cập cache cũng kích hoạt expiry sweep theo chu kỳ dọn.
- TTL âm, NaN hoặc giá trị quá lớn không biểu diễn được sẽ bị từ chối.

Không nhầm TTL với retention period của database. TTL chỉ áp dụng cho cache entry trong RAM; retention quản lý dữ liệu đã ghi trong database.

### 7.1. Chọn TTL theo tính chất dữ liệu

| Dữ liệu cache | TTL gợi ý để bắt đầu | Lý do |
|---|---:|---|
| Token phụ trợ hoặc API response ngắn hạn | 1–5 phút | Giảm gọi dịch vụ ngoài |
| Lookup thiết bị ít thay đổi | 15–60 phút | Giảm query lặp |
| Kết quả tính toán đắt | Theo chu kỳ thay đổi dữ liệu | Tránh tính lại không cần thiết |
| Counter tạm của một trigger | Không TTL hoặc TTL theo thời gian quan sát | Tùy mục đích và dung lượng |
| Cursor phải sống qua restart | Không dùng cache làm nguồn chính | Cần lưu bền vững |

TTL dài không biến cache thành durable storage. Một entry không hết hạn sau một ngày vẫn mất khi server restart.

## 8. Warm cache sau khi khởi động

Vì cache bị xóa khi server restart, plugin phải xử lý trường hợp cache miss như một trạng thái bình thường. Với dữ liệu có thể tải lại, hãy khởi tạo lại khi cần.

Ví dụ warm global lookup:

```python
def load_device_lookup(influxdb3_local):
    rows = influxdb3_local.query(
        "SELECT device_id, site FROM device_registry"
    )
    return {
        row["device_id"]: row["site"]
        for row in rows
    }

def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    lookup = cache.get(
        "device_lookup_v1",
        default=None,
        use_global=True,
    )

    if lookup is None:
        lookup = load_device_lookup(influxdb3_local)
        cache.put(
            "device_lookup_v1",
            lookup,
            ttl=1800,
            use_global=True,
        )

    influxdb3_local.info("lookup entries:", len(lookup))
```

Đây là lazy initialization: chỉ tải dữ liệu khi key chưa tồn tại. Với dữ liệu cần có sẵn ngay khi trigger chạy, có thể tạo một scheduled trigger khởi tạo cache trước, nhưng các trigger khác vẫn phải xử lý cache miss vì process có thể restart hoặc cache entry hết TTL.

Không dùng một giá trị falsey như số 0 hoặc dictionary rỗng để tự kết luận cache miss nếu đó là giá trị hợp lệ. Kiểm tra None hoặc dùng sentinel riêng để phân biệt “không có key” với “key có giá trị rỗng”.

## 9. Cache không phải kho dữ liệu bền vững

Python API reference xác định rõ server xóa cả trigger-local cache và global cache khi restart.

Điều này áp dụng cho InfluxDB 3 Core và cache của plugin trên process node. Ngay cả khi Enterprise có scheduler restart checkpoint, checkpoint đó không lưu nội dung Python cache.

| Sự kiện | Plugin cache | Dữ liệu database | Enterprise scheduler checkpoint |
|---|---|---|---|
| Invocation kết thúc | Còn | Còn | Không đổi |
| TTL hết hạn | Entry bị loại | Không ảnh hưởng | Không ảnh hưởng |
| Trigger bị disable | Cache entry không phải durable; không dựa vào nó để lưu state | Còn | Trigger disabled state được giữ |
| Server/process restart | Bị xóa | Còn nếu write đã được lưu bền vững | Enterprise process node có thể phục hồi checkpoint |
| Cache key bị delete | Key mất | Không ảnh hưởng | Không ảnh hưởng |
| Object store/database không truy cập được | Cache có thể còn trong process đang chạy | Không thể đọc/ghi bình thường | Enterprise có thể không đọc/ghi checkpoint |

Một thiết kế tốt coi cache là bản sao tăng tốc của state có nguồn gốc bền vững. Khi cache mất, plugin có thể query database, đọc cấu hình hoặc tái tạo state mà không làm mất tính đúng đắn.

## 10. Lưu state quan trọng vào database

Nếu plugin phải nhớ “đã xử lý đến timestamp nào”, “đã gửi alert nào” hoặc “counter tích lũy qua restart”, hãy lưu checkpoint thành dữ liệu trong database.

Ví dụ tạo một point checkpoint cho một processor:

```python
def save_checkpoint(influxdb3_local, cursor_ns, checkpoint_time_ns):
    line = LineBuilder("processor_checkpoint")
    line.tag("processor", "temperature_alerts")
    line.int64_field("last_processed_ns", cursor_ns)
    line.time_ns(checkpoint_time_ns)

    # Chờ write đi qua WAL synchronization.
    influxdb3_local.write_sync(line, no_sync=False)
```

Đọc checkpoint gần nhất:

```python
def load_checkpoint(influxdb3_local):
    rows = influxdb3_local.query(
        """
        SELECT last_processed_ns
        FROM processor_checkpoint
        WHERE processor = 'temperature_alerts'
        ORDER BY time DESC
        LIMIT 1
        """
    )

    if not rows:
        return None

    return rows[0]["last_processed_ns"]
```

Khi khởi động hoặc cache miss:

1. Đọc checkpoint từ database.
2. Nếu chưa có checkpoint, chọn mốc khởi tạo theo yêu cầu nghiệp vụ.
3. Query dữ liệu từ mốc đó đến hiện tại.
4. Xử lý theo batch có giới hạn.
5. Ghi kết quả đầu ra.
6. Sau khi kết quả đầu ra được ghi thành công, cập nhật checkpoint.
7. Lưu cursor vào cache để các lần chạy kế tiếp đọc nhanh hơn.

Nếu output và checkpoint là hai write khác nhau, hãy xác định thứ tự rõ. Không cập nhật checkpoint trước khi kết quả cần bảo vệ được ghi thành công; nếu crash giữa hai bước, có thể bỏ qua dữ liệu chưa xử lý.

### 10.1. Vì sao phải chấp nhận xử lý lặp?

Nếu plugin ghi output thành công nhưng crash trước khi ghi checkpoint, lần chạy tiếp theo có thể đọc lại cùng dữ liệu. Đây là hành vi an toàn hơn việc checkpoint trước và làm mất dữ liệu.

Để xử lý lặp không tạo kết quả sai:

- Dùng khóa nghiệp vụ ổn định như processor, device_id và event timestamp.
- Ghi kết quả có cùng measurement, tag set, field key và timestamp khi tính lại cùng một event.
- Nếu cần lưu từng sự kiện riêng, dùng event ID duy nhất và cơ chế dedup phù hợp.
- Không cộng dồn một lần nữa vào counter chỉ vì invocation được retry.
- Ghi checkpoint sau khi output đã được xác nhận.

Đây là thiết kế at-least-once có khả năng chịu lặp, không phải cam kết exactly-once.

## 11. Trigger lifecycle và cách lỗi ảnh hưởng state

Trigger có ba error behavior chính:

| error_behavior | Khi invocation lỗi |
|---|---|
| log | Ghi log và giữ trigger hoạt động |
| retry | Thử lại với exponential backoff theo giới hạn phiên bản |
| disable | Disable trigger; cần sửa nguyên nhân và enable lại |

Mặc định là log. Trong tài liệu hiện hành, retry có thể thử tối đa 5 lần; lỗi được xác định là permanent không được retry.

Nếu chọn disable, trạng thái disabled được giữ qua restart từ InfluxDB 3 Core 3.11.0. Đây là trạng thái cấu hình trigger, khác với dữ liệu trong cache.

### 11.1. Invocation đồng bộ và bất đồng bộ

Với run_async=false, invocation của một trigger chạy tuần tự: lần sau đợi lần trước hoàn tất. Đây là lựa chọn dễ suy luận hơn khi plugin cập nhật state chung.

Với run_async=true, nhiều invocation có thể chạy đồng thời theo giới hạn concurrency được cấu hình. Khi đó, hai invocation có thể cùng đọc một cache key rồi ghi hai giá trị mới, khiến một cập nhật ghi đè cập nhật kia.

Ví dụ read-modify-write counter không an toàn khi chạy đồng thời:

```python
count = influxdb3_local.cache.get("counter", default=0)
count += 1
influxdb3_local.cache.put("counter", count)
```

Nếu hai invocation cùng đọc 10, cả hai đều tính 11 và ghi 11. Kết quả cuối là 11 thay vì 12. Cache API không nên được xem là một transaction counter nguyên tử.

Với state có cập nhật cạnh tranh:

- Ưu tiên trigger tuần tự nếu throughput cho phép.
- Chia key theo thiết bị/partition để giảm tranh chấp.
- Không dùng global cache cho dữ liệu có nhiều writer nếu không có cơ chế đồng bộ.
- Dùng database và thiết kế idempotent nếu state phải sống lâu hoặc cần audit.
- Đặt concurrency limit phù hợp với khả năng xử lý và semantics dữ liệu.

## 12. Cancellation khi server shutdown hoặc trigger bị disable

Khi server đang shutdown hoặc trigger bị disable/delete, invocation hiện tại có thể bị cancel. Các API log, write và query của influxdb3_local có thể raise KeyboardInterrupt.

KeyboardInterrupt kế thừa BaseException, không phải Exception. Vì vậy, handler:

```python
try:
    run_long_job()
except Exception:
    recover()
```

không bắt KeyboardInterrupt. Không dùng except BaseException để nuốt cancellation, vì plugin có thể tiếp tục chạy trong khi server cần dừng.

Nếu plugin cần cleanup, dùng finally cho tài nguyên tạm và để cancellation truyền ra ngoài. Không giả định cache write cuối cùng sẽ được flush xuống disk khi shutdown; cache vẫn là RAM và sẽ mất sau restart.

### 12.1. Queued write và synchronous write

Python API có hai nhóm write:

- write() và write_to_db() xếp hàng dữ liệu; queue được flush khi plugin return.
- write_sync() và write_sync_to_db() ghi đồng bộ qua write buffer trong lúc plugin đang chạy.

Nếu queued write thất bại sau khi plugin return, engine có thể discard các dòng đã queue và plugin không bắt được lỗi đó. Với thao tác cần biết kết quả ghi ngay để quyết định cập nhật checkpoint, dùng write_sync() hoặc write_sync_to_db() và xử lý exception.

Ví dụ:

```python
line = LineBuilder("derived_metric")
line.tag("device_id", "sensor-01")
line.float64_field("temperature_c", 29.4)

try:
    influxdb3_local.write_sync(line, no_sync=False)
except Exception as err:
    influxdb3_local.error("write failed:", err)
    raise
```

write_sync với no_sync=False chờ WAL synchronization theo semantics của API. Điều này không thay thế việc thiết kế idempotent, nhưng giúp plugin biết write đồng bộ có lỗi hay không.

## 13. InfluxDB 3 Core: giới hạn khi restart

Core chạy Processing Engine trong server process. Sau restart:

- Trigger cache bị xóa.
- Global cache cũng bị xóa.
- Plugin phải tự warm cache hoặc đọc lại state từ database.
- Không dùng cache để giữ cursor duy nhất, số lần đã gửi alert hoặc trạng thái giao dịch quan trọng.
- Nếu trigger bị disable bởi error_behavior=disable, trạng thái disabled được giữ qua restart từ 3.11.0.
- Không mặc định rằng mọi scheduled call bị lỡ trong thời gian server down sẽ tự được replay. Với tác vụ cần xử lý đủ dữ liệu, lưu cursor bền vững và query backlog khi trigger chạy lại.

Trong Core 3.12.3, shutdown được sửa để không chờ vô hạn một plugin mắc kẹt trong blocking call: server chờ tối đa 2 giây cho plugin thread và 5 giây cho query thread chưa dừng. Đây là giới hạn thời gian shutdown, không phải bảo đảm invocation đang chạy đã hoàn tất hoặc cache đã được lưu bền vững.

### 13.1. Ví dụ phục hồi Core bằng durable cursor

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    cache = influxdb3_local.cache

    cursor_ns = cache.get("last_processed_ns")

    if cursor_ns is None:
        cursor_ns = load_checkpoint(influxdb3_local)

    if cursor_ns is None:
        influxdb3_local.warn("No durable cursor; initialize from policy")
        cursor_ns = initial_cursor_ns()

    rows = query_unprocessed_rows(influxdb3_local, cursor_ns)

    new_cursor = process_rows_idempotently(influxdb3_local, rows)

    if new_cursor is not None:
        save_checkpoint(
            influxdb3_local,
            new_cursor,
            current_time_ns(),
        )
        cache.put("last_processed_ns", new_cursor)
```

Đây là khung kiến trúc minh họa; các hàm query, xử lý và timestamp phải được triển khai theo schema thực tế. Điểm quan trọng là khi cache miss, plugin có thể lấy lại cursor từ database rồi tiếp tục.

## 14. InfluxDB 3 Enterprise 3.12+: scheduler restart checkpoint

Trong Enterprise 3.12 trở lên, Processing Engine có thể chạy trên dedicated process node. Process node không nhận write trực tiếp và không phục vụ query dữ liệu; nó chạy plugin, còn ingest/query node đảm nhận ghi và đọc.

Process node lưu scheduler state vào object storage tại đường dẫn:

```text
<cluster-id>/<node-id>/processing_engine/restart-state.postcard
```

Checkpoint được ghi:

- Theo chu kỳ cấu hình bởi --processing-engine-restart-state-snapshot-interval.
- Mặc định: 1 giây.
- Một lần nữa khi process node shutdown.

Đây là state của scheduler, không phải nội dung cache Python. Nó hỗ trợ phục hồi việc điều phối trigger khi process node restart.

### 14.1. Những gì được phục hồi

Sau restart, Enterprise process node:

| Thành phần | Hành vi |
|---|---|
| WAL triggers | Tiếp tục đọc WAL của ingest node từ vị trí đã lưu, nếu WAL cần thiết còn tồn tại |
| Schedule triggers | Chạy các schedule tick đến hạn trong thời gian node down |
| Pending retries | Giữ retry đang chờ |
| Trigger disabled/deleted khi node down | Giữ nguyên trạng thái disabled/deleted |
| Request trigger đang chạy | Không replay request |

Các schedule tick được replay và WAL run có thể chạy lại nếu process node dừng đúng lúc invocation đang chạy hoặc vừa hoàn tất. Vì thế, không giả định mỗi event chỉ chạy đúng một lần.

### 14.2. At-least-once và idempotence

Enterprise restart checkpoint phục hồi tiến trình điều phối, nhưng không tạo exactly-once transaction bao trùm plugin, database và hệ thống bên ngoài.

Một WAL trigger hoặc scheduled call có thể được chạy lại sau restart. Plugin cần idempotent:

- Ghi cùng kết quả với cùng point identity và timestamp.
- Dùng event ID/natural key để phát hiện sự kiện đã xử lý.
- Tránh gửi email hoặc thanh toán lần thứ hai chỉ vì invocation được replay.
- Nếu gọi API ngoài, truyền idempotency key nếu dịch vụ hỗ trợ.
- Chỉ cập nhật cursor sau khi output đã được ghi hoặc xác nhận theo chính sách đã chọn.

Ví dụ: alert theo device và bucket 5 phút nên có khóa gồm alert_type, device_id và window_start. Nếu invocation chạy lại cho cùng cửa sổ, plugin có thể nhận ra alert đã phát hoặc ghi lại cùng một bản ghi trạng thái thay vì tạo alert mới.

## 15. Giới hạn phục hồi của Enterprise process node

Scheduler checkpoint không thể phục hồi dữ liệu mà nguồn WAL đã xóa, và không thể replay một request HTTP mà client không gửi lại.

### 15.1. WAL đã hết hạn trong thời gian process node down

Nếu process node ngừng hoạt động lâu hơn thời gian ingest node giữ WAL files:

- WAL file cần thiết có thể đã bị xóa.
- Process node không còn dữ liệu log để replay những write bị bỏ lỡ.
- WAL trigger có thể ngừng xử lý write mới sau khi restart.
- Có trường hợp node không ghi log rõ ràng về việc đã tụt WAL.

Tài liệu known issues đề xuất theo dõi metric watermark:

```text
influxdb3_processing_engine_wal_processed_watermark
```

Nếu watermark không tăng sau restart, điều tra process node, WAL availability và log. Workaround được tài liệu nêu cho tình huống WAL trigger bị dừng sau outage dài là restart process node lần nữa; không coi đây là cơ chế khôi phục dữ liệu WAL đã bị xóa.

### 15.2. Process node mới không replay WAL cũ

Khi thêm một process node mới vào Enterprise cluster, node bắt đầu đọc WAL của ingest node từ vị trí hiện tại. Nó không tự chạy trigger cho những write đã tồn tại trong WAL trước khi node bắt đầu theo dõi. Nếu mọi write lịch sử đều phải được xử lý, hãy lập kế hoạch backfill từ dữ liệu đã lưu trong database hoặc tạm dừng ingest trong lúc chuyển đổi và xác minh process node trước khi tiếp tục.

Trong cluster có nhiều process node, cấu hình node ownership cũng ảnh hưởng số lần trigger chạy. Với node-spec=all, mỗi process node có scheduler sở hữu trigger; WAL/schedule trigger có thể chạy một lần trên mỗi process node cho cùng sự kiện. Nếu yêu cầu chỉ một lần xử lý cho mỗi WAL flush, chọn node-spec phù hợp và kiểm tra cấu hình trigger trước khi mở rộng số process node.

### 15.3. Queue WAL bị tụt phía sau

Một WAL trigger có thể đã được xếp hàng nhưng chưa bắt đầu chạy. Nếu ingest node xóa WAL file trước khi invocation đọc file đó, invocation có thể thất bại với thông báo WAL object is no longer available. Lỗi có thể chỉ xuất hiện trong log của process node.

Để giảm nguy cơ:

- Theo dõi độ trễ giữa WAL processed watermark và write activity.
- Giữ process node đủ tài nguyên để xử lý queue.
- Không để outage kéo dài vượt WAL retention.
- Thiết kế backfill từ dữ liệu database nếu nghiệp vụ yêu cầu tái xử lý các khoảng đã bỏ lỡ.

### 15.4. Request trigger không được replay

Request trigger là lời gọi do client khởi phát, không phải event có thể tái tạo chắc chắn từ WAL hoặc schedule.

Khi process node shutdown graceful, request đang chạy có thể trả HTTP 503 với thông báo server đang shutdown. Khi forced stop, kết nối có thể bị ngắt. Client phải retry theo chính sách của ứng dụng.

Không dùng request trigger như một queue bền vững nếu client không lưu và retry request thất bại.

### 15.5. Checkpoint bị hỏng

Nếu restart-state.postcard bị corrupt, process node có thể không khởi động được. Tài liệu Enterprise hướng dẫn:

1. Sao lưu object restart-state.postcard trước.
2. Xác nhận đúng cluster ID và node ID.
3. Chỉ sau khi đã lưu bản sao, mới xóa object gốc theo quy trình khôi phục được hỗ trợ.
4. Khởi động lại process node.
5. Ghi nhận rằng queued runs, pending retries và saved WAL positions sẽ bị mất nếu khởi động không có checkpoint đó.
6. Đối chiếu dữ liệu nguồn và backfill các khoảng cần thiết.

Không tự xóa checkpoint chỉ để “làm sạch” trạng thái. Đó là state điều phối có ý nghĩa đối với phục hồi.

## 16. Queue, retry và concurrency trong Enterprise

Tài liệu Enterprise process node nêu các giới hạn sau:

| Cấu hình/giới hạn | Giá trị mặc định | Ý nghĩa |
|---|---:|---|
| --processing-engine-restart-state-snapshot-interval | 1s | Chu kỳ lưu scheduler state |
| --trigger-retry-max-attempts | 5 | Số lần thử tối đa với trigger dùng error_behavior=retry |
| --trigger-work-silence-timeout | 60s | Thời gian scheduler chờ node im lặng trước khi bỏ invocation |
| Pending queue mỗi trigger | 60 | Số invocation chờ tối đa |

Khi request trigger queue đầy, endpoint /api/v3/engine/<path> trả HTTP 503 với thông báo trigger queue is full. Client cần retry có backoff, không gửi lặp liên tục không giới hạn.

Retry không phải bảo đảm thành công cuối cùng. Sau số lần thử tối đa, invocation thất bại được ghi nhận và bỏ theo chính sách. Hãy có cảnh báo và quy trình backfill cho các trigger quan trọng.

## 17. Theo dõi state và phát hiện restart không hoàn tất

Có thể quan sát log plugin trong system.processing_engine_logs và log server. Với Enterprise cluster, các metric Processing Engine giúp theo dõi scheduler và tiến độ đọc WAL.

| Metric family | Ý nghĩa |
|---|---|
| influxdb3_processing_engine_scheduler_* | Invocation pending, running, retrying và tự động disable |
| influxdb3_processing_engine_wal_*_watermark | Tiến độ mỗi process node đã theo dõi WAL |
| influxdb3_processing_engine_timer_*_watermark_unix_seconds | Tiến độ clock/schedule đã được xử lý |
| influxdb3_processing_engine_restart_state_checkpoints | Số/trạng thái checkpoint scheduler đã lưu |

Ví dụ câu hỏi vận hành:

- Pending tăng liên tục: invocation đang tích lũy nhanh hơn tốc độ xử lý?
- Retrying tăng: plugin có lỗi tạm thời hoặc phụ thuộc ngoài không ổn định?
- Auto-disabling tăng: trigger có lỗi lặp khiến nó tự disable?
- WAL watermark không tăng: process node có đang đọc được WAL?
- Timer watermark đứng yên: scheduler có đang tiến qua các tick?
- Restart state checkpoint không tăng: process node có đang lưu state vào object storage?

Có thể query log:

```sql
SELECT *
FROM system.processing_engine_logs
ORDER BY time DESC
LIMIT 100;
```

Trong Enterprise process node, log plugin có thể được ghi qua ingest node và xuất hiện trễ trong system table. Python traceback cũng có thể chỉ nằm trong log của process node. Vì vậy, cần kiểm tra cả SQL system table và server log.

## 18. Ví dụ thiết kế: đếm số cảnh báo cảm biến qua restart

Yêu cầu: plugin chạy theo lịch mỗi phút, đếm số lần cảm biến vượt ngưỡng, hiển thị counter và giữ đúng tổng sau restart.

### 18.1. Thiết kế không an toàn

```python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    count = influxdb3_local.cache.get("alert_count", default=0)
    count += 1
    influxdb3_local.cache.put("alert_count", count)
    influxdb3_local.info("alert_count:", count)
```

Counter này chỉ tồn tại trong cache. Core restart sẽ xóa cache và counter bắt đầu lại từ 0. Enterprise process node restart cũng xóa Python cache dù scheduler checkpoint được phục hồi.

### 18.2. Thiết kế có nguồn dữ liệu bền vững

Một cách tốt hơn:

1. Query raw measurements trong khoảng chưa xử lý.
2. Tính số alert và tạo bản ghi alert với natural key.
3. Ghi alert record đồng bộ hoặc theo cách có thể phát hiện lỗi.
4. Ghi checkpoint cursor vào database.
5. Cập nhật cache để lần chạy tiếp theo nhanh hơn.
6. Nếu restart, đọc cursor từ database và tái tạo cache.

Cache chỉ là bản sao của cursor; database mới là nguồn sự thật.

### 18.3. Xử lý lặp an toàn

Giả sử mỗi cảnh báo có key gồm device_id và time bucket. Khi cùng một cửa sổ được xử lý lại, plugin ghi lại cùng point identity thay vì tạo một event mới không kiểm soát.

Nếu hệ thống gửi thông báo tới dịch vụ ngoài, dùng idempotency key theo cùng natural key. Nếu dịch vụ ngoài không hỗ trợ idempotency, lưu trạng thái delivery và có quy trình reconciliation để tránh gửi trùng.

## 19. Quy trình kiểm thử restart

Không nên chỉ kiểm tra plugin chạy thành công một lần. Hãy kiểm thử vòng đời state:

1. Ghi một key vào trigger-local cache.
2. Đọc lại key trong invocation tiếp theo và xác nhận giá trị còn.
3. Ghi một key global và xác nhận trigger khác trong cùng process có thể đọc.
4. Đặt TTL ngắn, chờ hết hạn và xác nhận get trả default.
5. Restart server Core; xác nhận cache miss và plugin warm lại từ database.
6. Restart Core khi có trigger error_behavior=disable; xác nhận disabled state không tự bật lại trên phiên bản từ 3.11.0.
7. Chạy hai invocation bất đồng bộ cùng cập nhật một key; kiểm tra race condition.
8. Với Enterprise 3.12+ process node, tạo WAL/schedule trigger, dừng node và khởi động lại.
9. Xác nhận scheduler replay tick đã đến hạn, WAL resume nếu WAL còn, pending retry được phục hồi.
10. Xác nhận request trigger đang chạy không tự replay; client retry.
11. Thử outage dài hơn WAL retention trong môi trường kiểm thử; theo dõi watermark và xử lý backfill.
12. Sao lưu restart-state.postcard trong quy trình backup; kiểm thử khôi phục ở môi trường staging.

Không thử xóa checkpoint hoặc làm mất WAL trong production để kiểm tra hành vi.

## 20. Bảng so sánh Core và Enterprise

| Chủ đề | InfluxDB 3 Core | InfluxDB 3 Enterprise 3.12+ |
|---|---|---|
| Processing Engine | Embedded trong server process | Embedded hoặc chạy trên dedicated process node |
| Plugin cache | RAM; bị xóa khi restart | RAM; vẫn bị xóa khi process restart |
| Global cache | Chia sẻ trong cùng process | Chia sẻ trong từng process node, không phải distributed cache |
| Scheduler restart checkpoint | Không áp dụng kiến trúc dedicated process node | Có, lưu object storage mỗi 1s mặc định và lúc shutdown |
| Missed schedule tick | Không giả định được replay; dùng durable cursor/catch-up | Replay schedule tick đến hạn trong downtime |
| WAL position | Không có cluster process-node follower checkpoint như Enterprise | Resume WAL position nếu WAL files còn |
| Request đang chạy khi restart | Client cần xử lý retry; không dựa vào cache | Request trigger không replay; graceful stop có thể trả 503 |
| Pending retries | Theo trigger behavior trong process hiện tại | Scheduler checkpoint giữ pending retries |
| At-least-once replay | Thiết kế plugin chịu chạy lại nếu ứng dụng retry | WAL/schedule run có thể lặp sau restart |
| Process node queue limit | Không áp dụng dedicated process node queue | 60 pending invocations mỗi trigger theo tài liệu |

Khác biệt cốt lõi: Core cần tự phục hồi state ứng dụng từ dữ liệu bền vững. Enterprise có thêm scheduler checkpoint để phục hồi điều phối trigger, nhưng vẫn không biến plugin cache thành durable state và không đảm bảo exactly-once execution.

## 21. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lưu cursor duy nhất trong cache | Restart làm mất vị trí xử lý | Ghi cursor vào database/object store |
| Cho rằng TTL dài đồng nghĩa durable | Server restart vẫn xóa entry | Phân biệt TTL với persistence |
| Dùng global cache thay cho shared database | Node khác không thấy cache của process này | Lưu state dùng chung vào nguồn bền vững |
| Dùng một key cho nhiều trigger | Plugin ghi đè state nhau | Dùng trigger-local hoặc key namespace rõ |
| Cập nhật counter bằng get rồi put trong async runs | Race condition, mất increment | Serialize, partition key hoặc dùng durable event state |
| Coi Enterprise scheduler checkpoint là cache backup | Python cache vẫn mất sau restart | Rehydrate cache từ database |
| Cho rằng schedule tick luôn chạy đúng một lần | Replay có thể tạo invocation lặp | Thiết kế idempotent |
| Cho rằng WAL checkpoint có thể đọc WAL đã bị xóa | Mất khoảng sự kiện trong outage dài | Theo dõi WAL retention/watermark và backfill |
| Không retry request trigger sau 503 | Mất request do client không gửi lại | Client retry có giới hạn và idempotency key |
| Nuốt KeyboardInterrupt | Plugin cản shutdown/disable | Để cancellation truyền ra ngoài |
| Chỉ dùng queued write cho checkpoint quan trọng | Lỗi write có thể xuất hiện sau khi plugin return | Dùng write_sync khi cần bắt lỗi |
| Xóa restart-state.postcard không backup | Mất queue, retry và WAL positions | Backup object trước khi recovery |
| Bỏ qua trigger tự disable | Plugin ngừng chạy sau lỗi | Giám sát disabled state và sửa nguyên nhân |

## 22. Checklist thiết kế state

- [ ] Đã phân biệt biến invocation, plugin cache, database state và scheduler checkpoint.
- [ ] Đã xác định state nào chỉ cần tồn tại giữa các lần chạy.
- [ ] Đã lưu cursor quan trọng vào database/object storage.
- [ ] Đã chọn trigger-local namespace nếu không cần chia sẻ.
- [ ] Chỉ dùng global cache khi cần chia sẻ trong cùng process.
- [ ] Đã đặt TTL cho entry có thể hết hạn.
- [ ] Đã xử lý cache miss như trạng thái bình thường.
- [ ] Có logic warm cache sau restart.
- [ ] Không lưu dataset lớn trong cache nếu có thể query lại.
- [ ] Đã xem xét concurrency và race condition của get/put.
- [ ] Đã xác định trigger chạy tuần tự hay bất đồng bộ.
- [ ] Plugin không dựa vào exactly-once execution.
- [ ] Output có natural key/idempotency key để chịu replay.
- [ ] Checkpoint chỉ cập nhật sau khi output cần bảo vệ đã được ghi.
- [ ] Đã xử lý cancellation bằng KeyboardInterrupt đúng cách.
- [ ] Dùng write_sync cho write cần phát hiện lỗi ngay.
- [ ] Với Enterprise process node, đã biết thời gian lưu WAL và checkpoint interval.
- [ ] Có cảnh báo khi WAL/timer watermark không tiến.
- [ ] Có quy trình retry cho request trigger và HTTP 503.
- [ ] Có backup restart-state.postcard và quy trình recovery.
- [ ] Đã kiểm thử restart và outage trong staging.

## 23. Bài tập thực hành có lời giải

### Bài tập 1 — Cache có sống qua restart không?

Plugin gọi cache.put("counter", 10) trong production, không đặt TTL. Server restart. Giá trị có còn không?

**Đáp án:** không. Production không có TTL nghĩa là entry không tự hết hạn theo thời gian, nhưng server restart vẫn xóa cả trigger-local và global cache.

### Bài tập 2 — Trigger-local và global khác nhau thế nào?

**Đáp án:** trigger-local mặc định cô lập theo database/trigger pair. Global được chia sẻ giữa các trigger trong cùng process. Global không phải cache phân tán giữa nhiều process node.

### Bài tập 3 — Có nên lưu cursor xử lý duy nhất trong cache?

**Đáp án:** không nếu cần khôi phục qua restart. Cache chỉ nên là bản tăng tốc; cursor chuẩn phải được ghi vào database hoặc nguồn bền vững.

### Bài tập 4 — Hai invocation cùng tăng counter

Cả hai cùng đọc 10, cùng tăng 1 và cùng put 11. Kết quả là bao nhiêu?

**Đáp án:** 11, không phải 12. Đây là race condition của read-modify-write khi invocation chạy đồng thời.

### Bài tập 5 — Enterprise process node restart

Những trigger nào được replay?

**Đáp án:** schedule ticks đến hạn được replay; WAL trigger tiếp tục từ vị trí đã lưu nếu WAL cần thiết còn tồn tại; pending retries được giữ. Request trigger không replay.

### Bài tập 6 — At-least-once có nghĩa gì?

**Đáp án:** cùng một WAL/schedule event có thể được xử lý lại sau restart. Plugin phải idempotent hoặc deduplicate để không tạo kết quả trùng.

### Bài tập 7 — WAL đã bị xóa trong outage dài

Process node restart nhưng WAL watermark không tiến. Nguyên nhân có thể là gì?

**Đáp án:** process node có thể đã ngừng lâu hơn thời gian ingest node giữ WAL, khiến file cần replay không còn. Cần kiểm tra watermark, log và backfill từ database nếu cần.

### Bài tập 8 — Checkpoint Enterprise có giữ Python cache không?

**Đáp án:** không. Scheduler checkpoint giữ điều phối lịch/WAL/retry. Python cache vẫn bị xóa khi server process restart.

### Bài tập 9 — Request trigger trả 503 khi graceful shutdown

Client nên làm gì?

**Đáp án:** retry có giới hạn và backoff, tốt nhất kèm idempotency key. Request không tự replay từ scheduler checkpoint.

### Bài tập 10 — error_behavior=disable

Trigger tự disable rồi server restart. Trigger có tự bật lại không?

**Đáp án:** không từ InfluxDB 3.11.0; disabled trigger state được giữ qua restart. Sửa nguyên nhân và enable trigger theo quy trình.

## 24. Kết luận

Processing Engine cache giúp plugin giữ state giữa các lần thực thi, nhưng cache vẫn là RAM. Trigger-local namespace phù hợp với state riêng của plugin; global namespace chia sẻ trong cùng process. TTL kiểm soát thời gian sống của entry, nhưng không bảo vệ entry khỏi server restart.

Với InfluxDB 3 Core, hãy lưu state quan trọng vào database và dùng cache như bản tăng tốc có thể tái tạo. Với InfluxDB 3 Enterprise 3.12+ dedicated process node, scheduler checkpoint bổ sung khả năng phục hồi schedule tick, WAL position và pending retry; tuy vậy replay có thể chạy lặp, request không replay, và WAL hết hạn có thể tạo khoảng trống không thể tự phục hồi. Thiết kế plugin idempotent, lưu cursor bền vững, theo dõi watermark và kiểm thử restart là các điều kiện quan trọng để Processing Engine hoạt động đáng tin cậy.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — Processing Engine Python API reference, cache methods, TTL, restart clearing, plugin cancellation và write behavior: https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/
2. InfluxDB 3 Core — Extend plugins with API features and state management, cache namespace, TTL, warm cache và limitations: https://docs.influxdata.com/influxdb3/core/plugins/extend-plugin/
3. InfluxDB 3 Core — Processing engine reference, embedded Python VM, trigger lifecycle, memory management và architecture: https://docs.influxdata.com/influxdb3/core/reference/processing-engine/
4. InfluxDB 3 Core — Processing engine and Python plugins, trigger types, plugin lifecycle và error behavior: https://docs.influxdata.com/influxdb3/core/plugins/
5. InfluxDB 3 Core — Release notes, v3.11 disabled trigger state persistence và retry behavior; v3.12.3 shutdown fix: https://docs.influxdata.com/influxdb3/core/release-notes/
6. InfluxDB 3 Enterprise — Configure a standalone process node, restart checkpoint, WAL resume, schedule replay, request limitations và recovery: https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/
7. InfluxDB 3 Enterprise — Run the Processing Engine in a cluster, at-least-once replay, idempotence và request queue limits: https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine-cluster/
8. InfluxDB 3 Core — Processing Engine API, trigger settings, retry, concurrency và trigger specifications: https://docs.influxdata.com/influxdb3/core/api/processing-engine/
