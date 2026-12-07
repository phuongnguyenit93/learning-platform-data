# Trigger theo ghi dữ liệu và quan hệ với WAL

> **Chương:** Processing Engine (3.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Giải thích data-write trigger của Processing Engine trong InfluxDB 3: trigger được kích hoạt khi dữ liệu được flush vào Write-Ahead Log (WAL), plugin nhận batch hàng đã ghi qua `process_writes()`, và cách cơ chế này liên hệ với durability, query availability, Parquet persistence, retry, replay và vận hành cluster.

## 1. Write trigger là gì?

Processing Engine của InfluxDB 3 là môi trường Python nhúng trong server. Plugin có thể được gọi bởi ba loại trigger:

| Loại trigger | Specification | Khi nào plugin chạy | Entry point |
|---|---|---|---|
| Ghi dữ liệu (WAL rows) | `table:TABLE_NAME` hoặc `all_tables` | Khi dữ liệu của table được flush vào WAL | `process_writes()` |
| Theo lịch | `every:DURATION` hoặc `cron:EXPRESSION` | Theo khoảng thời gian hoặc lịch cron | `process_scheduled_call()` |
| HTTP request | `request:REQUEST_PATH` | Khi client gọi endpoint đã cấu hình | `process_request()` |

Bài này tập trung vào trigger theo ghi dữ liệu, còn gọi là WAL trigger. Trigger loại này nhận các hàng dữ liệu vừa được InfluxDB ghi vào WAL và chuyển chúng cho Python plugin xử lý. Các trường hợp sử dụng điển hình:

- Kiểm tra ngưỡng của dữ liệu cảm biến ngay sau ingest.
- Chuẩn hóa hoặc làm giàu dữ liệu đầu vào.
- Tạo derived metrics hoặc bảng phụ.
- Ghi nhận sự kiện bất thường và phát cảnh báo.
- Đồng bộ một phần dữ liệu sang hệ thống khác.

Điểm quan trọng là trigger gắn với **WAL flush event**, không gắn trực tiếp với mỗi HTTP request hay mỗi dòng line protocol. Một lần flush có thể chứa nhiều hàng đã được gom từ nhiều write request; plugin nhận batch do engine chuyển, không nhận ranh giới request ban đầu.

## 2. WAL nằm ở đâu trong đường ghi của InfluxDB 3?

### 2.1. Các giai đoạn của write path

Khi client gửi dữ liệu vào InfluxDB 3, dữ liệu đi qua các giai đoạn chính:

~~~mermaid
flowchart TD
    A["Client gửi write request"] --> B["Validate line protocol và schema"]
    B --> C["Write buffer trong bộ nhớ"]
    C --> D["Flush buffer vào WAL trong object store"]
    D --> E["WAL write trigger nhận batch hàng mới"]
    D --> F["Dữ liệu chuyển sang queryable buffer"]
    F --> G["Query có thể đọc dữ liệu mới"]
    F --> H["Persistence định kỳ thành Parquet"]
    E --> I["Python plugin xử lý batch"]
    I --> J["Query / write derived data / log / external action"]
~~~

WAL (Write-Ahead Log) là lớp lưu bền cho dữ liệu mới trước khi dữ liệu được tổ chức thành file Parquet. InfluxDB 3 Core và Enterprise mặc định flush write buffer vào WAL trong object storage mỗi **1 giây**. Khoảng flush thực tế phụ thuộc cấu hình và có thể bị kích hoạt sớm hơn khi buffer đạt giới hạn.

Sau khi WAL persistence hoàn tất, dữ liệu được đưa vào queryable buffer để query có thể đọc các điểm mới. Việc chuyển dữ liệu thành Parquet là một bước persistence tiếp theo, mặc định diễn ra theo chu kỳ dài hơn (10 phút trong cấu hình Core được tài liệu mô tả).

### 2.2. Trigger được gọi ở thời điểm nào?

Với specification `table:sensor_readings`, Processing Engine gọi plugin khi dữ liệu của table `sensor_readings` được flush vào WAL. Với `all_tables`, plugin được gọi cho các table trong database được cấu hình.

Thứ tự khái niệm:

1. InfluxDB nhận write và kiểm tra dữ liệu.
2. Dữ liệu được giữ trong write buffer.
3. Buffer được flush thành WAL trong object storage.
4. WAL trigger nhận batch hàng tương ứng và gọi `process_writes()`.
5. Plugin xử lý hàng, có thể query, ghi dữ liệu mới hoặc ghi log.
6. InfluxDB tiếp tục quản lý queryable buffer và persistence sang Parquet theo write path.

Mốc kích hoạt là WAL flush, không phải lúc Parquet file được tạo. Không cần chờ compaction hoặc Parquet persistence mới có thể chạy plugin.

### 2.3. Không nhầm WAL trigger với hook đồng bộ trước khi ghi

WAL trigger không phải hook để chặn một write request rồi quyết định cho phép hoặc từ chối dữ liệu trước khi database nhận nó. Dữ liệu đã qua validation và được flush vào WAL trước khi plugin xử lý.

Vì vậy:

- Dùng write validation/schema để từ chối dữ liệu sai định dạng.
- Dùng write trigger để xử lý dữ liệu đã được nhận vào đường ingest.
- Nếu plugin phát hiện bất thường, nó có thể ghi cảnh báo hoặc dữ liệu kiểm tra; không nên giả định plugin sẽ rollback point nguồn.
- Nếu nghiệp vụ yêu cầu client chỉ nhận thành công sau khi một quy tắc Python tùy chỉnh chạy xong, WAL trigger không nên được xem là giao thức request-response đồng bộ cho yêu cầu đó.

## 3. Quan hệ giữa WAL flush, write acknowledgement và durability

### 3.1. Mặc định `no_sync=false`

Với InfluxDB 3 write API, mặc định `no_sync=false`. Server chỉ acknowledge write sau khi WAL được flush vào object storage. Điều này tăng độ trễ response nhưng giảm rủi ro mất dữ liệu khi server gặp sự cố trước khi persistence hoàn tất.

WAL trigger cũng được kích hoạt trên sự kiện flush đó. Tuy nhiên, không được suy ra rằng response của client chờ toàn bộ Python plugin hoàn tất. Write acknowledgement xác nhận trạng thái persistence của write theo semantics WAL; plugin execution là một công việc xử lý sau flush với cấu hình concurrency/error riêng.

### 3.2. Khi dùng `no_sync=true`

`no_sync=true` cho phép server trả response trước khi WAL persistence hoàn tất. Tùy chọn này giảm write latency nhưng tăng rủi ro mất dữ liệu nếu tiến trình gặp sự cố trước khi dữ liệu được persist vào object storage.

Điều này có nghĩa:

- HTTP client có thể đã nhận ACK trong khi WAL flush và WAL trigger chưa hoàn tất.
- Không dùng thời điểm HTTP response làm bằng chứng rằng plugin đã chạy.
- Nếu dữ liệu quan trọng hoặc cần xử lý downstream đáng tin cậy, cân nhắc giữ mặc định `no_sync=false`.
- Không dùng `no_sync=true` chỉ để làm dashboard có vẻ nhanh hơn nếu chưa đánh giá durability.

### 3.3. Bảng phân biệt các mốc

| Mốc | Ý nghĩa | Có chứng minh plugin đã hoàn tất? |
|---|---|---|
| Write request accepted | Server đã nhận/validate write theo response semantics | Không |
| WAL persisted | Dữ liệu đã được flush vào WAL object store | Không |
| WAL trigger invoked | Engine đã gọi entry point plugin cho batch | Chưa |
| Plugin completed | Hàm `process_writes()` kết thúc | Có, với invocation đó |
| Derived write persisted | Dữ liệu plugin ghi ra đã qua persistence theo API write sử dụng | Chỉ xác nhận phần output đó |
| Parquet persisted | Dữ liệu đã được tổ chức vào Parquet storage | Không liên quan đến việc trigger có chạy hay không |

WAL trigger là một điểm nối giữa ingest và xử lý ứng dụng. WAL durability và plugin completion là hai trạng thái khác nhau, cần được giám sát riêng.

## 4. Chọn trigger specification: một table hay mọi table?

### 4.1. `table:TABLE_NAME`

Dùng `table:TABLE_NAME` khi plugin chỉ xử lý một table cụ thể:

~~~bash
influxdb3 create trigger --trigger-spec "table:sensor_readings" --path "process_sensors.py" --database telemetry sensor_processor
~~~

Ưu điểm:

- Giới hạn phạm vi trigger ngay từ cấu hình.
- Ít invocation không liên quan.
- Giảm nguy cơ plugin xử lý nhầm bảng output hoặc bảng hệ thống.
- Dễ đo lưu lượng và chi phí xử lý của một luồng dữ liệu.

Đây thường là lựa chọn phù hợp khi một plugin xử lý một nguồn dữ liệu cụ thể.

### 4.2. `all_tables`

Dùng `all_tables` khi cùng một plugin phải áp dụng cho nhiều table trong database:

~~~bash
influxdb3 create trigger --trigger-spec "all_tables" --path "process_all_data.py" --database telemetry all_data_processor
~~~

Plugin cần kiểm tra `table_name` trước khi xử lý. Không nên giả định tất cả table có cùng schema hoặc cùng loại dữ liệu.

Nếu plugin ghi output vào một table trong cùng database, trigger `all_tables` có thể nhận cả write do chính plugin tạo. Nếu không loại output table, plugin có thể kích hoạt lại chính nó, tạo vòng lặp ghi dữ liệu.

Ví dụ filter sớm:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    excluded = {"sensor_alerts", "sensor_derived"}

    for table_batch in table_batches:
        table_name = table_batch["table_name"]

        if table_name in excluded:
            continue

        rows = table_batch["rows"]
        # Xử lý các table nguồn được phép.
~~~

Nếu chỉ cần theo dõi vài table, tạo trigger riêng cho từng table thường dễ vận hành hơn một trigger `all_tables` có danh sách loại trừ dài.

## 5. Plugin nhận dữ liệu gì qua `process_writes()`?

### 5.1. Entry point

Plugin cho WAL trigger phải định nghĩa hàm tương thích với entry point:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    pass
~~~

- `influxdb3_local`: đối tượng runtime cung cấp query, write, logging và cache API.
- `table_batches`: danh sách batch hàng đã ghi, được nhóm theo table.
- `args`: mapping các tham số trigger, key và value đều là chuỗi.

Không import `influxdb3_local` từ một package Python. Processing Engine inject đối tượng này khi gọi plugin.

### 5.2. Cấu trúc `TableBatch`

Mỗi phần tử `table_batches` là dictionary:

~~~python
{
    "table_name": "sensor_readings",
    "rows": [
        {
            "time": 1735689600000000000,
            "site": "plant-a",
            "device": "s07",
            "temp_c": 28.4,
            "humidity": 71.2
        }
    ]
}
~~~

Một `TableBatch` có hai key chính:

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `table_name` | string | Tên table chứa các hàng trong batch |
| `rows` | sequence các dictionary | Các hàng vừa được ghi vào WAL |

Mỗi row là dictionary có các cột thuộc schema table, bao gồm tag, field và time. Cột không có giá trị cho hàng đó có thể mang `None`. Giá trị cột time được cung cấp dưới dạng số nguyên nanosecond.

Đọc dictionary bằng key:

~~~python
table_name = table_batch["table_name"]
rows = table_batch["rows"]

for row in rows:
    timestamp_ns = row["time"]
    device = row.get("device")
    temperature = row.get("temp_c")
~~~

Không dùng `table_batch.table_name` như attribute. `TableBatch` là plain dictionary.

### 5.3. Một lần callback có thể chứa nhiều table batch

Với trigger `all_tables`, một lần callback có thể nhận nhiều batch, mỗi batch đại diện một table. Với trigger `table:sensor_readings`, batch được giới hạn vào table đó.

Không gắn logic nghiệp vụ với giả định:

- Một callback chỉ có đúng một row.
- Một callback tương ứng một HTTP write request.
- Mọi row trong batch có cùng giá trị tag.
- Tất cả cột đều khác `None`.
- Các batch luôn có kích thước cố định.

Thiết kế plugin để xử lý danh sách rỗng, batch lớn, giá trị thiếu và nhiều tổ hợp tag.

## 6. Xây dựng plugin xử lý dữ liệu vừa ghi

### 6.1. Ví dụ kiểm tra nhiệt độ và tạo alert table

Giả sử table `sensor_readings` có các cột `site`, `device`, `temp_c` và `time`. Khi nhiệt độ vượt 80°C, plugin ghi một event vào table `sensor_alerts`.

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold = float((args or {}).get("threshold", "80"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "sensor_readings":
            continue

        for row in table_batch["rows"]:
            temperature = row.get("temp_c")
            site = row.get("site")
            device = row.get("device")
            timestamp_ns = row.get("time")

            if temperature is None or site is None or device is None or timestamp_ns is None:
                continue

            if float(temperature) <= threshold:
                continue

            alert = LineBuilder("sensor_alerts")
            alert.tag("site", str(site))
            alert.tag("device", str(device))
            alert.float64_field("observed_temp_c", float(temperature))
            alert.float64_field("threshold_temp_c", threshold)
            alert.string_field("alert_type", "high_temperature")
            alert.time_ns(int(timestamp_ns))

            # Dùng write_sync để có thể bắt lỗi write ngay trong invocation.
            influxdb3_local.write_sync(alert)
~~~

Ví dụ này minh họa luồng xử lý:

1. Chỉ nhận batch của `sensor_readings`.
2. Bỏ qua row thiếu dữ liệu cần thiết.
3. So sánh nhiệt độ với ngưỡng cấu hình.
4. Tạo point cảnh báo có cùng timestamp của phép đo nguồn.
5. Ghi cảnh báo sang table riêng.

Trigger được cấu hình bằng `table:sensor_readings`, nên write sang `sensor_alerts` không kích hoạt lại trigger này. Nếu dùng `all_tables`, phải loại trừ `sensor_alerts` ngay đầu hàm.

### 6.2. Truyền tham số bằng trigger arguments

Không cần hard-code mọi ngưỡng hoặc tên table trong plugin. Có thể truyền cấu hình qua trigger arguments:

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --trigger-arguments "threshold=80" sensor_processor
~~~

Trong plugin:

~~~python
threshold = float((args or {}).get("threshold", "80"))
~~~

`args` là mapping string-to-string. Cần validate giá trị trước khi dùng: ngưỡng phải parse được thành số, tên table phải nằm trong allowlist và tham số thiếu phải có default rõ ràng.

### 6.3. Tạo trigger bằng HTTP API

Có thể tạo trigger qua endpoint:

`POST /api/v3/configure/processing_engine_trigger`

Ví dụ:

~~~bash
curl --request POST "http://localhost:8181/api/v3/configure/processing_engine_trigger" --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" --header "Content-Type: application/json" --data '{
  "db": "telemetry",
  "trigger_name": "sensor_processor",
  "plugin_filename": "process_sensors.py",
  "trigger_specification": "table:sensor_readings",
  "trigger_arguments": {
    "threshold": "80"
  },
  "trigger_settings": {
    "run_async": false,
    "error_behavior": "log"
  },
  "disabled": false
}'
~~~

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `db` | Database gắn với trigger |
| `trigger_name` | Tên trigger |
| `plugin_filename` | File Python trong plugin directory |
| `trigger_specification` | `table:...` hoặc `all_tables` cho WAL trigger |
| `trigger_arguments` | Tham số riêng của plugin |
| `trigger_settings` | Chính sách concurrency và error |
| `disabled` | Tạo trigger ở trạng thái disabled hay enabled |

Processing Engine phải được bật và plugin phải nằm trong `--plugin-dir` hoặc vị trí plugin repository được cấu hình. Với cài đặt Docker và DEB/RPM, plugin directory thường đã được cấu hình mặc định; với binary/source, cần bật bằng `--plugin-dir` hoặc `INFLUXDB3_PLUGIN_DIR`.

## 7. WAL trigger không phải là một consumer đọc raw WAL tùy ý

Tên WAL trigger dễ tạo cảm giác plugin tự mở file WAL hoặc nhận từng record WAL. Thực tế, plugin sử dụng entry point `process_writes()` và nhận các `TableBatch` đã được engine giải mã thành dictionary.

Phân biệt:

| WAL trigger | Consumer WAL tự triển khai |
|---|---|
| Engine quản lý WAL position và gọi plugin | Ứng dụng tự quản lý đọc file/offset/protocol |
| Plugin nhận batch hàng đã parse | Consumer có thể đọc record/format thấp hơn tùy giao thức |
| Entry point `process_writes()` | Không dùng API entry point này |
| Trigger cấu hình theo table hoặc all_tables | Cần cơ chế subscription/replication riêng |
| Phù hợp xử lý logic gần ingest trong InfluxDB | Phù hợp kiến trúc streaming/CDC chuyên biệt nếu sản phẩm cung cấp giao thức phù hợp |

Không đọc trực tiếp file WAL từ plugin để tự parse. Hãy dùng dữ liệu `table_batches` mà runtime cung cấp. Điều này giúp plugin tránh phụ thuộc vào định dạng nội bộ của WAL.

WAL trigger cũng không tự tạo một lịch sử audit đầy đủ cho mọi lần HTTP write. Nếu cần trace request, batch ID hoặc event ID từ producer, phải đưa các định danh đó vào dữ liệu nguồn hoặc metadata nghiệp vụ mà plugin có thể đọc.

## 8. Xử lý output write và tránh vòng lặp

### 8.1. `write()` và `write_sync()`

Processing Engine hỗ trợ ghi dữ liệu bằng `influxdb3_local.write()` và `write_sync()`:

- `write()` đưa line vào hàng đợi ghi của plugin và buffer các row cho tới khi hàm plugin hoàn tất.
- `write_sync()` chờ thao tác ghi hoàn tất và có thể phát sinh exception ngay tại vị trí gọi nếu write thất bại.

Khi cần biết chắc output đã được ghi thành công trước khi đánh dấu một invocation hoàn tất, `write_sync()` giúp plugin bắt và xử lý lỗi trực tiếp hơn. Với queued `write()`, lỗi ghi sau khi plugin return có thể không được bắt trong hàm; engine có thể loại các row lỗi và ghi thông tin ở server log.

Ví dụ xử lý lỗi:

~~~python
try:
    influxdb3_local.write_sync(alert)
except Exception as err:
    influxdb3_local.error(
        "write_sync failed",
        "error_type=" + type(err).__name__,
        "error=" + str(err)
    )
    raise
~~~

Không nuốt exception nếu trigger phải được retry hoặc phải báo thất bại. Nếu plugin chỉ ghi ERROR rồi return bình thường, engine có thể coi invocation đã kết thúc mà không áp dụng chính sách retry.

### 8.2. Tránh self-trigger

Một plugin dùng `all_tables` và ghi trở lại cùng database có thể tạo vòng lặp:

~~~text
source table write
      |
      v
all_tables trigger
      |
      v
plugin writes derived table
      |
      v
WAL flush for derived table
      |
      v
all_tables trigger fires again
~~~

Cách phòng tránh:

1. Ưu tiên `table:SOURCE_TABLE` khi chỉ xử lý một nguồn.
2. Nếu dùng `all_tables`, loại output table ngay đầu `process_writes()`.
3. Không ghi output vào chính table nguồn nếu không có thiết kế identity và điều kiện dừng rõ.
4. Dùng tên table output tách biệt, ví dụ `sensor_alerts` hoặc `sensor_derived`.
5. Theo dõi số invocation và write rate để phát hiện vòng lặp.

### 8.3. Đảm bảo ghi output có tính lặp an toàn

WAL trigger có thể được gọi lại do retry, restart hoặc cấu hình nhiều process node. Vì vậy plugin nên thiết kế output có tính idempotent:

- Dùng timestamp nguồn thay vì tạo timestamp mới ngẫu nhiên mỗi lần chạy.
- Dùng tag set ổn định để xác định output record.
- Tạo cùng một giá trị output khi xử lý lại cùng input.
- Với side effect bên ngoài như gửi email/webhook, dùng event ID/idempotency key và dedup ledger.
- Không giả định mỗi input point chỉ được plugin xử lý đúng một lần.

Nếu mỗi lần replay tạo một timestamp mới hoặc một UUID mới, dữ liệu output có thể bị nhân đôi dù input chỉ có một event logic.

## 9. Retry, concurrency và thứ tự xử lý

### 9.1. `run_async=false`

Khi `run_async=false`, các invocation của trigger chạy tuần tự; invocation tiếp theo phải chờ invocation trước kết thúc. Đây là lựa chọn dễ suy luận thứ tự hơn khi plugin cập nhật trạng thái hoặc ghi dữ liệu phụ thuộc lẫn nhau.

Nhược điểm là một batch xử lý chậm có thể làm các batch sau chờ lâu hơn. Theo dõi thời gian xử lý, kích thước batch và backlog nếu dữ liệu ingest tăng.

### 9.2. `run_async=true`

Khi `run_async=true`, các invocation có thể chạy đồng thời, tối đa theo `--async-trigger-concurrency-limit` của server (mặc định 8 trong tài liệu Processing Engine). Điều này tăng throughput nhưng có thể làm:

- Thứ tự hoàn tất khác thứ tự WAL flush.
- Nhiều invocation cùng cập nhật một state/cache.
- Nhiều batch cùng ghi một output key.
- Tài nguyên CPU/RAM bị cạnh tranh.

Chỉ bật concurrency khi plugin độc lập giữa các batch hoặc có cơ chế đồng bộ/idempotency phù hợp. Không dùng thứ tự callback như một bảo đảm thứ tự nghiệp vụ nếu chạy bất đồng bộ.

### 9.3. `error_behavior`

| Giá trị | Hành vi | Khi phù hợp |
|---|---|---|
| `log` | Ghi lỗi và giữ trigger active | Lỗi cần điều tra, không muốn tự retry |
| `retry` | Retry với exponential backoff tối đa 5 lần; lỗi permanent không retry | Lỗi tạm thời như dịch vụ phụ trợ gián đoạn |
| `disable` | Disable trigger sau lỗi; cần enable lại thủ công | Plugin có thể gây hại nếu tiếp tục chạy khi cấu hình sai |

Retry có thể khiến cùng một batch được xử lý lại. Plugin cần an toàn khi chạy lặp. Với lỗi schema hoặc tham số cố định sai, retry nhiều lần không giải quyết được nguyên nhân; nên validate cấu hình và dùng error handling phù hợp.

## 10. InfluxDB 3 Enterprise: WAL trigger trên process node trong cluster

### 10.1. Vì sao có process node riêng?

Trong cluster Enterprise, có thể chạy Processing Engine trên node riêng với `--mode process`. Node này không nhận ingest và không trả lời data query; nó đọc WAL của các ingest node và thực thi plugin.

Lợi ích:

- Tách CPU/RAM của Python plugin khỏi ingest/query nodes.
- Có thể restart hoặc giới hạn tài nguyên process node riêng.
- Một nơi quản lý plugin, Python packages và trigger execution.

Với InfluxDB 3 Enterprise **3.12.0 trở lên**, standalone process node có thể đọc WAL của các ingest node khác thông qua object storage. Trước 3.12.0, standalone process node không thể đọc WAL files từ node khác; WAL triggers trên process node riêng sẽ không chạy. Hãy kiểm tra đúng phiên bản trước khi triển khai kiến trúc này.

### 10.2. `node-spec` và nguy cơ chạy trùng

Trong Enterprise cluster, `node-spec` xác định process node nào sở hữu trigger. Nên chỉ định rõ node khi muốn một process node xử lý một sự kiện:

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --node-spec "nodes:process0" sensor_processor
~~~

Nếu `node-spec` chọn nhiều process node, WAL trigger có thể chạy nhiều lần cho cùng một event. Không mặc định rằng cluster tự chia một event duy nhất cho mọi node đã chọn. Chọn node ownership có chủ đích và thiết kế idempotency kể cả khi chỉ có một node.

### 10.3. Process node mới không tự replay toàn bộ lịch sử WAL

Khi process node lần đầu phát hiện một ingest node, nó bắt đầu đọc WAL từ vị trí hiện tại. WAL trigger không chạy lại cho dữ liệu đã được ghi trước vị trí bắt đầu đó.

Khi di chuyển plugin sang process node mới, nếu nghiệp vụ yêu cầu xử lý mọi write, cần lập kế hoạch migration: ghi lại vị trí chuyển đổi, tạm dừng write nếu cần, tạo trigger và xác minh plugin chạy trước khi tiếp tục ingest. Dữ liệu lịch sử bị bỏ qua phải được xử lý bằng quy trình backfill/query riêng, không trông chờ WAL trigger tự quét ngược.

### 10.4. Restart và khả năng replay

Process node lưu trạng thái trigger/WAL position vào object storage và định kỳ snapshot trạng thái. Sau restart, node tiếp tục đọc từ vị trí đã lưu nếu các WAL files cần thiết vẫn còn.

Một invocation đang chạy tại thời điểm restart có thể được chạy lại. Nếu process node dừng quá lâu và WAL files cần thiết không còn sẵn, không thể giả định mọi write trong thời gian gián đoạn đều được replay. Cần theo dõi server log, trạng thái node và đối chiếu dữ liệu nguồn để quyết định backfill.

### 10.5. Giao tiếp giữa các node

Trong kiến trúc process node:

| Hoạt động | Node đích |
|---|---|
| Gửi write dữ liệu | Ingest node |
| Query dữ liệu hoặc `system.processing_engine_logs` | Query node |
| Tạo trigger, cài Python package | Process node |
| Gọi request trigger `/api/v3/engine/...` | Process node |
| Enable/disable/delete trigger hoặc stop node | Có thể gửi tới node phù hợp theo API quản trị |

Plugin trên process node dùng internode protocol để query trên query node, write và gửi log qua ingest node. Nếu thiếu `--internode-bind-addr` hoặc `conn_info` không thể truy cập, query/write/log từ plugin có thể thất bại dù process node vẫn hiển thị đang chạy.

## 11. Quan sát và chẩn đoán WAL trigger

### 11.1. Xác nhận trigger đã được cấu hình

Xem danh sách trigger:

~~~sql
SELECT *
FROM system.processing_engine_triggers;
~~~

Kiểm tra:

- `trigger_name` đúng.
- Database gắn với trigger đúng.
- `trigger_specification` là `table:...` hoặc `all_tables`.
- `plugin_filename` trỏ tới file tồn tại trong plugin directory.
- `disabled` là false.
- `trigger_settings` phù hợp với concurrency/error behavior.

System table xác nhận cấu hình trigger; không nên dùng riêng nó để kết luận callback đã xử lý dữ liệu thành công.

### 11.2. Đọc log plugin

Plugin có thể ghi log:

~~~python
influxdb3_local.info("received sensor batch")
influxdb3_local.warn("temperature close to limit")
influxdb3_local.error("sensor transform failed")
~~~

Đọc log:

~~~sql
SELECT event_time, trigger_name, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_processor'
ORDER BY event_time DESC
LIMIT 100;
~~~

Log giúp biết plugin có được gọi và đã ghi thông điệp nào. Để xác nhận một batch cụ thể đã xử lý xong, nên ghi thêm batch/run identifier, số hàng nhận, số hàng bỏ qua, số hàng output và kết quả cuối.

Trong Enterprise, Python traceback có thể chỉ xuất hiện trong process node server log, không xuất đầy đủ trong `system.processing_engine_logs`. Log table cũng có thể xuất hiện trễ tới khoảng 50 giây sau invocation theo tài liệu Enterprise. Khi điều tra lỗi, kiểm tra cả log của process node và query node.

### 11.3. Các chỉ số vận hành nên ghi

Một plugin production nên phát ra các số liệu:

| Chỉ số | Ý nghĩa |
|---|---|
| `wal_trigger_invocations_total` | Tổng invocation đã bắt đầu |
| `wal_trigger_batches_total` | Số table batch đã nhận |
| `wal_trigger_rows_received_total` | Tổng hàng đầu vào |
| `wal_trigger_rows_processed_total` | Số hàng đã xử lý |
| `wal_trigger_rows_skipped_total` | Số hàng bị bỏ qua do thiếu/không phù hợp |
| `wal_trigger_rows_written_total` | Số hàng output ghi thành công |
| `wal_trigger_failures_total` | Số invocation lỗi |
| `wal_trigger_duration_ms` | Thời gian xử lý mỗi invocation |
| `wal_trigger_last_success_time` | Thời điểm thành công gần nhất |

Các metric này có thể được ghi vào bảng monitoring riêng hoặc hệ thống quan sát ngoài. Dùng tag có cardinality giới hạn như trigger_name/table_name; tránh dùng từng event ID làm tag metric nếu số lượng rất lớn.

### 11.4. Phân biệt lỗi WAL với lỗi plugin

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Không có callback mới | Kiểm tra write thực sự đã flush, trigger enabled và table specification |
| Callback chạy nhưng không có row | Kiểm tra table batch, schema và cách plugin đọc dictionary |
| Plugin báo ERROR | Đọc `processing_engine_logs` và process node log |
| Derived write không xuất hiện | Kiểm tra `write_sync()` exception, quyền write và table schema |
| Output liên tục kích hoạt plugin | Kiểm tra `all_tables` và loại trừ output table |
| Có dữ liệu bị xử lý trùng | Kiểm tra retry/restart/multi-node ownership và idempotency |
| Trigger không chạy trên process node riêng | Kiểm tra Enterprise version (3.12+ cho WAL đọc WAL từ node khác), node-spec và internode |
| Plugin chạy nhưng không xử lý dữ liệu cũ | WAL trigger không backfill; dùng query/backfill riêng |

## 12. Các giới hạn và nguyên tắc thiết kế

### 12.1. Không dùng WAL trigger thay cho scheduler

WAL trigger chạy khi có dữ liệu mới được flush. Nếu không có write, plugin không tự chạy để kiểm tra hệ thống im lặng. Muốn phát hiện “không có dữ liệu mới trong 10 phút”, dùng scheduled trigger hoặc cơ chế deadman monitoring để kiểm tra thời điểm cuối cùng.

### 12.2. Không dùng WAL trigger thay cho truy vấn lịch sử

WAL trigger nhận dữ liệu mới trong WAL flush. Nó không phải cơ chế tự động đọc toàn bộ lịch sử table. Khi triển khai plugin mới, cần backfill dữ liệu cũ bằng query hoặc job riêng nếu bài toán yêu cầu.

### 12.3. Giữ callback ngắn và giới hạn công việc

Một callback quá lâu có thể giữ hàng đợi invocation, đặc biệt khi `run_async=false`. Nên:

- Lọc table và row sớm.
- Tránh query toàn table cho mỗi row.
- Gom xử lý theo batch thay vì tạo nhiều query nhỏ.
- Giới hạn số row và thời gian gọi dịch vụ ngoài.
- Ghi log có chọn lọc, không log toàn bộ payload production.
- Đẩy công việc nặng sang queue/hệ thống downstream nếu cần xử lý lâu dài.

### 12.4. Quản lý side effect ngoài database

Nếu plugin gửi webhook, tạo ticket hoặc gửi cảnh báo, lỗi mạng có thể khiến retry gửi lặp. Dùng event ID hoặc idempotency key ở hệ thống đích; có thể lưu trạng thái đã xử lý trong ledger để tránh side effect trùng.

Không giả định một lần WAL flush tương ứng một transaction nghiệp vụ duy nhất. Một batch có thể chứa nhiều điểm, nhiều thiết bị hoặc nhiều write request đã được gom.

## 13. Bài thực hành: kích hoạt plugin khi cảm biến được ghi

### 13.1. Kịch bản

Database `telemetry` có table `sensor_readings` với các cột:

- Tag: `site`, `device`.
- Field: `temp_c`, `humidity`.
- Timestamp: `time`.

Khi một batch được flush vào WAL, plugin kiểm tra `temp_c`. Nếu nhiệt độ lớn hơn 80°C, plugin ghi một point vào table `sensor_alerts`.

### 13.2. Tạo plugin

Lưu file `process_sensors.py` trong plugin directory:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold = float((args or {}).get("threshold", "80"))

    for table_batch in table_batches:
        if table_batch["table_name"] != "sensor_readings":
            continue

        rows = table_batch["rows"]
        influxdb3_local.info(
            "sensor batch received",
            "rows=" + str(len(rows))
        )

        for row in rows:
            temp_c = row.get("temp_c")
            site = row.get("site")
            device = row.get("device")
            time_ns = row.get("time")

            if temp_c is None or site is None or device is None or time_ns is None:
                continue

            if float(temp_c) <= threshold:
                continue

            line = LineBuilder("sensor_alerts")
            line.tag("site", str(site))
            line.tag("device", str(device))
            line.float64_field("observed_temp_c", float(temp_c))
            line.float64_field("threshold_temp_c", threshold)
            line.string_field("alert_type", "high_temperature")
            line.time_ns(int(time_ns))

            influxdb3_local.write_sync(line)

    influxdb3_local.info("sensor batch processing finished")
~~~

Plugin chỉ ghi `sensor_alerts`, trong khi trigger được giới hạn ở `sensor_readings`. Điều này tránh trigger tự kích hoạt bởi output table.

### 13.3. Tạo trigger

~~~bash
influxdb3 create trigger --database telemetry --path process_sensors.py --trigger-spec "table:sensor_readings" --trigger-arguments "threshold=80" sensor_processor
~~~

Nếu dùng InfluxDB 3 Core cài từ binary/source, bật Processing Engine khi khởi động server bằng `--plugin-dir <PLUGIN_DIR>`. Với Docker và DEB/RPM, plugin directory thường được cấu hình sẵn.

### 13.4. Gửi dữ liệu thử

Ví dụ line protocol:

~~~text
sensor_readings,site=plant-a,device=s07 temp_c=83.5,humidity=65.2 1735689600000000000
sensor_readings,site=plant-a,device=s08 temp_c=74.1,humidity=68.0 1735689601000000000
~~~

Gửi dữ liệu bằng endpoint write phù hợp với server. Mặc định server flush WAL theo chu kỳ khoảng một giây; sau flush, plugin nhận batch. Không kỳ vọng plugin chạy ngay ở thời điểm client gửi dòng đầu tiên.

### 13.5. Xác minh

Query log:

~~~sql
SELECT event_time, log_level, log_text
FROM system.processing_engine_logs
WHERE trigger_name = 'sensor_processor'
ORDER BY event_time DESC
LIMIT 50;
~~~

Query output:

~~~sql
SELECT time, site, device, observed_temp_c, threshold_temp_c, alert_type
FROM sensor_alerts
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
ORDER BY time DESC;
~~~

Kỳ vọng:

- Batch có hai hàng được nhận.
- Hàng `s07` vượt ngưỡng và tạo alert.
- Hàng `s08` không vượt ngưỡng nên không tạo alert.
- Write vào `sensor_alerts` không kích hoạt lại trigger `table:sensor_readings`.

Nếu chưa thấy alert ngay, kiểm tra thời điểm WAL flush, trigger enabled, log, plugin path và quyền write của plugin.

## 14. Bài tập và lời giải

### Bài 1 — Trigger chạy theo request hay WAL flush?

Một client gửi 20 HTTP write request trong vòng 200 ms. Có thể kết luận plugin chạy đúng 20 lần không?

**Đáp án:** Không. WAL trigger được kích hoạt khi dữ liệu flush vào WAL; các write có thể được gom thành batch. Số invocation không nhất thiết bằng số HTTP request.

### Bài 2 — Khi nào dữ liệu mới được đưa cho plugin?

Server dùng WAL flush interval mặc định. Client vừa gửi một point nhưng chưa có callback ngay lập tức.

**Đáp án:** Dữ liệu trước hết được nhận và giữ trong write buffer; mặc định buffer flush vào WAL mỗi giây. Trigger nhận dữ liệu khi flush xảy ra, không phải nhất thiết ngay lúc HTTP request được gửi.

### Bài 3 — `no_sync=true` ảnh hưởng gì?

Client nhận HTTP response rất nhanh với `no_sync=true`. Có thể kết luận WAL trigger đã xử lý xong không?

**Đáp án:** Không. `no_sync=true` cho phép server acknowledge trước khi WAL persistence hoàn tất. Trigger chạy theo WAL flush và plugin completion là một mốc riêng.

### Bài 4 — `TableBatch` có cấu trúc nào?

Plugin nhận `table_batches`. Cách đọc tên table và rows đúng là gì?

**Đáp án:** Dùng `table_batch["table_name"]` và `table_batch["rows"]`. Đây là dictionary, không truy cập bằng attribute.

### Bài 5 — Vì sao `time` là số nguyên lớn?

Row nhận được có `time=1735689600000000000`.

**Đáp án:** Cột time trong `TableBatch` được cung cấp dưới dạng integer nanosecond. Dùng `LineBuilder.time_ns()` nếu cần giữ timestamp gốc khi tạo output.

### Bài 6 — Vì sao `all_tables` tạo vòng lặp?

Plugin nhận write từ `sensor_readings`, sau đó ghi `sensor_alerts`. Trigger dùng `all_tables` nên plugin lại được gọi cho `sensor_alerts`.

**Đáp án:** `all_tables` áp dụng cho mọi table trong database, bao gồm output table của plugin. Hãy dùng `table:sensor_readings` hoặc loại `sensor_alerts` sớm trong plugin.

### Bài 7 — Process node mới không xử lý dữ liệu cũ

Một Enterprise process node vừa được thêm vào cluster. WAL trigger không phát lại dữ liệu đã ghi từ hôm trước.

**Đáp án:** Process node bắt đầu đọc WAL từ vị trí hiện tại khi phát hiện ingest node; nó không tự replay các write trước vị trí đó. Dữ liệu lịch sử cần được backfill bằng query/job riêng.

### Bài 8 — Vì sao phải idempotent?

Một invocation đang chạy thì process node restart; sau restart plugin xử lý lại invocation đó.

**Đáp án:** WAL trigger có thể chạy lại sau restart/retry. Output nên có identity và timestamp ổn định; side effect ngoài database cần idempotency key hoặc dedup ledger.

### Bài 9 — Khi nào dùng `write_sync()`?

Plugin ghi cảnh báo và cần biết write thất bại để trả lỗi invocation.

**Đáp án:** Dùng `write_sync()` để lỗi được ném tại chỗ và plugin có thể bắt/raise lại. `write()` buffer output đến khi hàm kết thúc; lỗi queued write có thể không được bắt trong callback.

### Bài 10 — `run_async=true` có luôn tốt hơn?

Một plugin cập nhật cùng một trạng thái tổng hợp từ nhiều batch. Có nên bật concurrency ngay không?

**Đáp án:** Không. Invocation có thể hoàn tất khác thứ tự và cùng cập nhật state/output. Chỉ bật khi logic độc lập hoặc đã có cơ chế đồng bộ/idempotency.

### Câu hỏi tự kiểm tra

1. **WAL trigger là gì?** Trigger gọi Python plugin khi dữ liệu được flush vào WAL.
2. **Specification cho một table là gì?** `table:TABLE_NAME`.
3. **Specification cho mọi table trong database là gì?** `all_tables`.
4. **Entry point của write trigger là gì?** `process_writes()`.
5. **Callback nhận những đối số nào?** `influxdb3_local`, `table_batches` và `args` tùy chọn.
6. **Một TableBatch có những key chính nào?** `table_name` và `rows`.
7. **Giá trị time trong row có đơn vị gì?** Nanosecond integer.
8. **WAL flush mặc định mỗi bao lâu?** Một giây, nhưng có thể thay đổi theo cấu hình/buffer.
9. **WAL trigger có đợi Parquet persistence không?** Không; nó được kích hoạt khi dữ liệu flush vào WAL.
10. **Write acknowledgement mặc định liên hệ với WAL thế nào?** `no_sync=false` mặc định chờ WAL persistence trước khi acknowledge.
11. **`no_sync=true` thay đổi điều gì?** Server có thể acknowledge trước khi WAL persistence hoàn tất.
12. **WAL trigger có chạy một lần cho mỗi HTTP request không?** Không; trigger theo batch WAL flush.
13. **`all_tables` có thể nhận output của chính plugin không?** Có, nếu output table nằm trong database và không bị loại trừ.
14. **Cách tránh self-trigger là gì?** Dùng table-specific trigger hoặc loại output table sớm.
15. **`write()` khác `write_sync()` thế nào?** `write()` buffer output đến khi callback kết thúc; `write_sync()` chờ và báo lỗi tại chỗ.
16. **Vì sao plugin cần idempotent?** Retry/restart hoặc nhiều process node có thể khiến cùng dữ liệu được xử lý lại.
17. **`run_async=false` có nghĩa gì?** Invocation chạy tuần tự.
18. **`run_async=true` có rủi ro gì?** Chạy đồng thời, thứ tự hoàn tất khác nhau và tranh chấp state/output.
19. **Enterprise process node riêng cần phiên bản nào để đọc WAL node khác?** InfluxDB 3 Enterprise 3.12.0 trở lên.
20. **Process node mới có replay WAL lịch sử không?** Không; bắt đầu từ vị trí WAL hiện tại.
21. **Khi nào dùng scheduled trigger thay WAL trigger?** Khi cần chạy theo lịch hoặc kiểm tra deadman ngay cả khi không có write.
22. **WAL trigger có phải CDC consumer công khai đọc raw WAL không?** Không; engine chuyển batch hàng đã parse qua `process_writes()`.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/).
- [InfluxDB 3 Core — Process data and create a WAL rows plugin](https://docs.influxdata.com/influxdb3/core/get-started/process/).
- [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).
- [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/).
- [InfluxDB 3 Core — Write path and WAL durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
- [InfluxDB 3 Core — Write API and no_sync behavior](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Enterprise — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/enterprise/plugins/).
- [InfluxDB 3 Enterprise — Configure a standalone process node](https://docs.influxdata.com/influxdb3/enterprise/admin/processing-engine/).
- [InfluxDB 3 Enterprise — Write path and WAL durability](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/).

**Ghi nhớ:** WAL trigger trong InfluxDB 3 được gọi khi dữ liệu được flush vào WAL, mặc định mỗi giây, và plugin nhận các hàng đã parse theo table qua `process_writes()`. Đây là sự kiện xử lý sau ingest gắn với WAL persistence, không phải callback đồng bộ cho từng HTTP request và không phải sự kiện Parquet compaction. Hãy chọn đúng `table:` hoặc `all_tables`, tránh self-trigger, dùng `write_sync()` khi cần bắt lỗi output, thiết kế idempotent cho retry/replay và kiểm tra khác biệt process node theo phiên bản Enterprise.
