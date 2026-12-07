# Cấu trúc plugin, dữ liệu đầu vào và API được cung cấp

> **Chương:** Processing Engine (3.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Processing Engine của InfluxDB 3 Core 3.x. Bài mô tả cấu trúc plugin Python, cách gắn plugin với trigger, dữ liệu đầu vào của từng loại trigger và API runtime để đọc, ghi, lưu trạng thái, ghi log và trả lời HTTP. Các endpoint quản trị được nêu ở mức cần thiết để hiểu vòng đời plugin.

## 1. Processing Engine mở rộng InfluxDB như thế nào?

Processing Engine là môi trường thực thi Python được nhúng trong tiến trình InfluxDB 3. Thay vì chuyển mọi xử lý sang một ứng dụng riêng, người vận hành có thể đặt mã Python trong thư mục plugin và cấu hình trigger để InfluxDB gọi mã đó khi có sự kiện phù hợp.

Các tình huống sử dụng phổ biến:

- Kiểm tra và làm giàu dữ liệu ngay khi dữ liệu được ghi.
- Tính metric dẫn xuất hoặc phát hiện giá trị vượt ngưỡng.
- Tổng hợp định kỳ, kiểm tra dữ liệu bị gián đoạn hoặc tạo báo cáo.
- Cung cấp endpoint HTTP cho ứng dụng gọi để tra cứu hoặc thực hiện một thao tác.
- Gọi dịch vụ bên ngoài để tích hợp cảnh báo hoặc quy trình vận hành.
- Lưu trạng thái nhỏ giữa các lần thực thi bằng cache của engine.

Processing Engine có ba khái niệm cần phân biệt:

| Khái niệm | Vai trò |
| --- | --- |
| Plugin | Mã Python định nghĩa một hoặc nhiều hàm entry point tương thích với trigger |
| Trigger | Cấu hình gắn plugin với database, thời điểm chạy, đối số và cách xử lý lỗi |
| Runtime API | Các đối tượng/hàm engine inject vào plugin để query, write, log và cache |

Plugin không tự chạy chỉ vì file Python đã nằm trong thư mục. Trigger xác định khi nào và trong database nào plugin được gọi. Một plugin có thể được dùng bởi nhiều trigger nếu chữ ký hàm và logic của nó phù hợp với từng loại đầu vào.

Bài tập trung vào InfluxDB 3 Core 3.x. Các bản InfluxDB 3 Enterprise cũng có Processing Engine, nhưng chi tiết triển khai theo cluster, quyền và cấu hình cần được đối chiếu tài liệu đúng edition/release. Không áp dụng các khái niệm trigger Python này cho Continuous Query của InfluxDB 1.x hoặc Flux Task của InfluxDB 2.x.

## 2. Kích hoạt Processing Engine và thư mục plugin

### 2.1. Điều kiện kích hoạt

Processing Engine được kích hoạt khi server được cấu hình bằng cờ dòng lệnh hoặc biến môi trường plugin directory.

Ví dụ chạy server:

~~~bash
influxdb3 serve \
  --node-id node-01 \
  --object-store file \
  --plugin-dir /var/lib/influxdb3/plugins
~~~

Đường dẫn plugin có thể là đường dẫn tuyệt đối hoặc tương đối với working directory của tiến trình influxdb3.

Theo tài liệu InfluxDB 3 Core hiện hành, trạng thái mặc định tùy kiểu cài đặt:

| Kiểu triển khai | Trạng thái mặc định | Cấu hình thường gặp |
| --- | --- | --- |
| Docker image | Đã bật | INFLUXDB3_PLUGIN_DIR=/plugins |
| DEB/RPM | Đã bật | /var/lib/influxdb3/plugins |
| Binary/source | Tắt nếu chưa cấu hình | Cần --plugin-dir hoặc INFLUXDB3_PLUGIN_DIR |

Nếu cài thủ công từ tar archive, giữ thư mục python/ cạnh binary influxdb3; runtime Python đi kèm cần được đặt đúng cấu trúc cài đặt. Không di chuyển riêng binary ra khỏi thư mục chứa Python runtime.

### 2.2. Quyền truy cập thư mục

Tiến trình InfluxDB cần quyền đọc các plugin và thư viện hỗ trợ. Nếu triển khai bằng container, mount thư mục plugin vào đúng đường dẫn đã cấu hình và bảo đảm user chạy container có thể đọc file.

Không nên cho nhiều quy trình triển khai ghi đồng thời vào cùng plugin directory. Một lần cập nhật plugin nhiều file nên được triển khai như một đơn vị nhất quán để tránh entry point import một phiên bản helper khác phiên bản đang chạy.

### 2.3. Hai kiểu cấu trúc plugin

**Plugin một file** phù hợp với logic nhỏ:

~~~text
plugins/
  cpu_alert.py
  scheduled_health.py
  http_status.py
~~~

Mỗi file chứa entry point có chữ ký tương thích với trigger được gắn vào nó.

**Plugin nhiều file** phù hợp khi cần tách xử lý, cấu hình và helper:

~~~text
plugins/
  sensor_pipeline/
    __init__.py
    validators.py
    transforms.py
    settings.py
~~~

File __init__.py là entry point bắt buộc của thư mục plugin nhiều file. Hàm trigger phải được định nghĩa hoặc được import và công khai trong __init__.py; các file còn lại chứa helper thông thường.

Ví dụ:

~~~python
# sensor_pipeline/__init__.py
from .transforms import normalize_row

def process_writes(influxdb3_local, table_batches, args=None):
    for table_batch in table_batches:
        for row in table_batch["rows"]:
            normalized = normalize_row(row)
            # Xử lý hoặc ghi dữ liệu dẫn xuất tại đây.
~~~

~~~python
# sensor_pipeline/transforms.py
def normalize_row(row):
    temperature = row.get("temperature_c")
    if temperature is None:
        return None
    return {"temperature_c": float(temperature)}
~~~

Khi tạo trigger cho plugin nhiều file, đường dẫn trỏ tới tên thư mục chứa __init__.py, không trỏ trực tiếp tới một file helper.

## 3. Trigger quyết định loại đầu vào

InfluxDB 3 Core hỗ trợ ba nhóm trigger chính:

| Loại | Trigger specification | Entry point | Dữ liệu được chuyển vào |
| --- | --- | --- | --- |
| WAL rows / data write | table:TABLE_NAME hoặc all_tables | process_writes() | Các batch row vừa được ghi, nhóm theo table |
| Scheduled | every:DURATION hoặc cron:EXPRESSION | process_scheduled_call() | Thời điểm lịch chạy và trigger arguments |
| HTTP request | request:REQUEST_PATH | process_request() | Query parameters, headers, body và trigger arguments |

Trigger gắn với một database. Khi tạo trigger, cấu hình còn xác định plugin filename, tên trigger, arguments và settings.

### 3.1. WAL rows trigger

- table:cpu chỉ gọi plugin khi dữ liệu được ghi vào table cpu.
- table:sensor_readings chỉ nhận dữ liệu của table cảm biến đó.
- all_tables nhận write events từ mọi table trong database gắn với trigger.

WAL rows trigger được gọi khi dữ liệu được flush vào Write-Ahead Log (WAL). Tài liệu Core mô tả chu kỳ flush mặc định khoảng một giây. Vì vậy đây là xử lý theo batch/WAL flush, không phải cam kết một lần gọi Python cho từng point riêng lẻ ngay khi client gửi request.

Dùng trigger theo table cụ thể khi plugin chỉ xử lý một luồng dữ liệu. all_tables hữu ích cho bộ xử lý dùng chung nhưng cần kiểm tra tên table trước khi đọc cột; các table khác nhau có thể có schema khác nhau.

### 3.2. Scheduled trigger

Có hai dạng:

- every:DURATION: chạy theo khoảng thời gian, ví dụ every:30s, every:5m, every:1h, every:1d.
- cron:EXPRESSION: chạy theo lịch cron mở rộng gồm sáu trường: giây, phút, giờ, ngày trong tháng, tháng và ngày trong tuần.

Ví dụ cron:

~~~text
cron:0 0 6 * * 1-5
~~~

Lịch trên biểu thị 06:00:00 vào các ngày thứ Hai đến thứ Sáu theo cách diễn giải lịch của server. Không sao chép biểu thức cron năm trường của một scheduler khác mà bỏ trường giây.

Khoảng every: hỗ trợ giây, phút, giờ, ngày, tuần, tháng và năm; giới hạn tối đa theo tài liệu API là một năm. Scheduled trigger phù hợp với việc tổng hợp định kỳ, kiểm tra deadman và báo cáo.

### 3.3. HTTP request trigger

Trigger:

~~~text
request:device-summary
~~~

tạo endpoint:

~~~text
/api/v3/engine/device-summary
~~~

Ứng dụng gọi endpoint này để yêu cầu plugin thực thi theo yêu cầu. Endpoint có thể nhận query string, request headers và request body. Plugin có thể trả JSON, text hoặc response tuple theo contract được mô tả ở phần API.

HTTP trigger phù hợp với endpoint nội bộ cần đọc dữ liệu InfluxDB hoặc điều phối một tác vụ nhỏ. Nó không tự biến plugin thành một web framework đầy đủ; cần giới hạn input, xác thực request và thời gian xử lý.

## 4. Chữ ký entry point và dữ liệu đầu vào

Runtime truyền influxdb3_local làm đối số đầu tiên cho mọi entry point. Đối tượng này cung cấp API của InfluxDB 3. Plugin không import influxdb3_local từ package Python.

### 4.1. Data write: process_writes()

Chữ ký:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    pass
~~~

- influxdb3_local: API runtime được engine inject.
- table_batches: sequence các TableBatch, mỗi batch ứng với một table.
- args: mapping từ chuỗi sang chuỗi chứa trigger arguments; có thể là None.

Cấu trúc TableBatch là dictionary, không phải object có attribute:

~~~python
{
    "table_name": "sensor_readings",
    "rows": [
        {
            "time": 1796630400000000000,
            "site": "plant-a",
            "sensor_id": "s-17",
            "temperature_c": 23.7,
            "humidity_pct": 61.2
        }
    ]
}
~~~

Mỗi row cũng là dictionary với tên cột làm key. Row có các cột thuộc schema table, bao gồm tag, field và time. Nếu một cột không có giá trị trong row, giá trị trả về là None. Timestamp time được biểu diễn bằng số nguyên nanosecond.

Các điểm cần nhớ:

- Dùng table_batch["table_name"] và table_batch["rows"], không dùng table_batch.table_name.
- Một lần gọi có thể nhận nhiều batch nếu trigger dùng all_tables.
- Với trigger table:..., batch chỉ đến từ table được chọn.
- Không giả định mọi row có đủ mọi field.
- Kiểm tra None trước khi ép kiểu hoặc thực hiện phép tính.
- Đối số args cũng là string-to-string; chuyển đổi và xác thực kiểu trong plugin.

Ví dụ đọc an toàn:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    threshold_text = (args or {}).get("threshold", "80")
    threshold = float(threshold_text)

    for batch in table_batches:
        table_name = batch["table_name"]

        if table_name != "cpu":
            continue

        for row in batch["rows"]:
            usage = row.get("usage_system")
            if usage is None:
                continue

            if float(usage) >= threshold:
                influxdb3_local.warn(
                    "CPU threshold exceeded",
                    row.get("host"),
                    usage
                )
~~~

### 4.2. Scheduled: process_scheduled_call()

Chữ ký theo Python API reference:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    pass
~~~

schedule_time là datetime không có timezone (naive datetime). Engine tạo giá trị bằng datetime.fromtimestamp(), vì vậy thời gian được biểu diễn theo timezone cục bộ của server và bị cắt tới độ chính xác giây.

Không tự giả định schedule_time luôn là UTC. Nếu logic nghiệp vụ cần UTC, hãy chuyển đổi có chủ đích và thống nhất timezone giữa server, nguồn dữ liệu và báo cáo. Nếu cần độ chính xác dưới giây, không thể lấy phần đó từ schedule_time của trigger.

Ví dụ:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    influxdb3_local.info(
        "Scheduled run at",
        schedule_time.isoformat()
    )

    results = influxdb3_local.query(
        "SELECT count(*) AS sample_count "
        "FROM sensor_readings "
        "WHERE time >= now() - INTERVAL '5 minutes'"
    )

    influxdb3_local.info("Rows returned", len(results))
~~~

Scheduled trigger nhận args theo cấu hình trigger, không nhận table_batches. Nếu cần xử lý dữ liệu, plugin chủ động query database qua API.

### 4.3. HTTP request: process_request()

Chữ ký:

~~~python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    pass
~~~

Đầu vào:

| Tham số | Kiểu | Nội dung |
| --- | --- | --- |
| query_params | Mapping chuỗi → chuỗi | Query parameters trên URL |
| request_headers | Mapping chuỗi → chuỗi | Header của request; tên header đã chuyển thành chữ thường |
| request_body | bytes | Nội dung thô của request body |
| args | Mapping chuỗi → chuỗi hoặc None | Trigger arguments |

Header Authorization của client bị loại bỏ trước khi plugin nhận request. Không viết plugin dựa vào giả định rằng có thể đọc lại bearer token gốc từ request_headers. Nếu cần định danh caller hoặc quyền ở mức ứng dụng, hãy thiết kế cơ chế xác thực/ủy quyền phù hợp ở lớp gọi và chỉ truyền thông tin cần thiết.

Ví dụ nhận JSON:

~~~python
import json

def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    if request_headers.get("content-type", "").startswith("application/json"):
        payload = json.loads(request_body.decode("utf-8"))
    else:
        return {"error": "Content-Type application/json is required"}, 400

    device_id = str(payload.get("device_id", "")).strip()
    if not device_id:
        return {"error": "device_id is required"}, 400

    return {
        "status": "accepted",
        "device_id": device_id,
        "query": query_params,
    }
~~~

Body là bytes; phải decode trước khi parse JSON. Xử lý lỗi JSON và giới hạn kích thước payload ở lớp ứng dụng để request sai không làm plugin thất bại ngoài dự kiến.

## 5. API runtime được inject: influxdb3_local

influxdb3_local là đối tượng API chính của plugin. Runtime cung cấp nó khi gọi entry point; plugin không cần tự tạo kết nối client tới chính database để gọi các API nội bộ này.

Các nhóm API:

| API | Mục đích |
| --- | --- |
| info(), warn(), error() | Ghi log plugin |
| query() | Chạy SQL và nhận rows dạng Python dictionary |
| write(), write_to_db() | Xếp hàng write line protocol |
| write_sync(), write_sync_to_db() | Ghi đồng bộ qua write buffer |
| cache | Lưu trạng thái trong bộ nhớ giữa các lần chạy |

### 5.1. Logging

~~~python
influxdb3_local.info("Processed rows:", 120)
influxdb3_local.warn("Sensor has no recent samples:", "s-17")
influxdb3_local.error("Unable to query source table")
~~~

Các hàm chuyển đối số thành chuỗi, nối bằng dấu cách và ghi theo cấp INFO, WARN, ERROR. Log được lưu trong table hệ thống system.processing_engine_logs và cũng xuất hiện trong kết quả influxdb3 test.

Không ghi token, mật khẩu, dữ liệu cá nhân hoặc toàn bộ request body vào log. Log nên chứa mã tương quan, tên table, trigger và thông tin đủ để điều tra mà không làm lộ bí mật.

### 5.2. Query dữ liệu bằng SQL

Chữ ký:

~~~python
rows = influxdb3_local.query(
    query,
    args=None,
    database=None,
)
~~~

- query: câu SQL.
- args: mapping giá trị tham số có tên; tên tham số được tham chiếu trong SQL bằng $.
- database: database cần query; mặc định là database mà trigger gắn vào.

Ví dụ:

~~~python
rows = influxdb3_local.query(
    "SELECT host, usage_system "
    "FROM cpu "
    "WHERE host = $host "
    "AND time >= now() - INTERVAL '10 minutes'",
    {"host": "edge-07"},
)
~~~

Các giá trị trong args phải là chuỗi. Truyền int hoặc float trực tiếp sẽ gây TypeError; hãy chuyển thành chuỗi sau khi xác thực dữ liệu đầu vào.

API query() thực thi SQL và trả về list[dict]. Không truyền Flux pipeline hoặc giả định API này thực thi InfluxQL. Đây là API query nội bộ cho SQL trong Processing Engine.

Kiểu dữ liệu kết quả:

- Integer, unsigned integer, float, boolean và string trở thành kiểu Python tương ứng.
- Timestamp nanosecond trở thành integer.
- Tag column được materialize thành nhãn chuỗi.
- SQL NULL trở thành None.
- Một số Arrow type ngoài danh sách được hỗ trợ có thể khiến query ném ValueError.

Query lỗi, SQL không hợp lệ hoặc database không tồn tại có thể phát sinh QueryError. Lớp exception native này không được import trực tiếp trong plugin; nếu cần bắt lỗi tổng quát, bắt Exception và kiểm tra type(err).__name__.

### 5.3. Ghi dữ liệu bằng LineBuilder

LineBuilder được cài vào Python builtins trước khi plugin chạy; không cần import. Nó tạo line protocol và xử lý escaping cho tag/field, timestamp nanosecond.

Ví dụ:

~~~python
line = LineBuilder("cpu_alerts")
line.tag("host", "edge-07")
line.tag("severity", "warning")
line.float64_field("observed_usage", 92.4)
line.string_field("rule", "cpu_usage_threshold")
line.time_ns(1796630400000000000)

influxdb3_local.write(line)
~~~

Các method chính:

| Method | Kiểu field được thêm |
| --- | --- |
| tag(key, value) | Tag; value được chuyển thành chuỗi |
| int64_field(key, value) | Signed integer |
| uint64_field(key, value) | Unsigned integer; giá trị âm bị từ chối |
| float64_field(key, value) | Float64 |
| string_field(key, value) | String; quote và backslash được escape |
| bool_field(key, value) | Boolean |
| time_ns(timestamp_ns) | Timestamp nanosecond |
| build() | Render line protocol thành chuỗi |

Tên measurement không được chứa dấu cách. Tag key và field key không được rỗng hoặc chứa dấu cách, dấu phẩy hay dấu bằng. build() thất bại nếu line không có field nào.

Các method tag/field trả lại cùng đối tượng LineBuilder nên có thể chain:

~~~python
line = (
    LineBuilder("derived_metrics")
    .tag("service", "checkout")
    .tag("region", "ap-southeast-1")
    .float64_field("error_ratio", 0.012)
    .int64_field("sample_count", 250)
)
influxdb3_local.write(line)
~~~

Thứ tự gọi tag() phải nhất quán cho các line thuộc cùng table theo quy ước schema của InfluxDB 3. Không dùng tag để lưu số đo thay đổi theo thời gian; hãy giữ số đo ở field.

### 5.4. write() và write_to_db(): xếp hàng write

~~~python
influxdb3_local.write(line)
influxdb3_local.write_to_db("analytics", line)
~~~

write() xếp hàng line protocol để ghi vào database gắn với trigger. write_to_db() xếp hàng vào database được chỉ định. Các write đang chờ được flush khi plugin kết thúc.

Điều này hữu ích khi plugin tạo một hoặc nhiều point dẫn xuất: engine gom write và thực hiện sau khi hàm plugin trả về. Nếu plugin gọi cả write đồng bộ và write xếp hàng, các write xếp hàng được flush sau những lệnh write_sync mà plugin đã gọi.

Các API write không cho phép ghi vào database _internal; thao tác này phát sinh exception.

### 5.5. write_sync() và write_sync_to_db(): ghi đồng bộ

~~~python
influxdb3_local.write_sync(line, no_sync=False)

influxdb3_local.write_sync_to_db(
    "analytics",
    line,
    no_sync=False,
)
~~~

Tham số no_sync là bắt buộc. Đặt no_sync=True nghĩa là bỏ qua việc chờ WAL synchronization. Chỉ chọn chế độ này khi đã hiểu yêu cầu durability và chấp nhận trade-off tương ứng.

Dùng write đồng bộ khi logic cần hoàn tất thao tác ghi ngay trong lúc plugin đang chạy. Tuy nhiên, đồng bộ không tự làm cho một workflow gồm nhiều bước trở thành transaction nguyên tử. Nếu cần bảo đảm chống ghi trùng, hãy thiết kế khóa/idempotency và xử lý retry ở cấp nghiệp vụ.

### 5.6. Cache giữa các lần thực thi

influxdb3_local.cache cung cấp cache trong bộ nhớ:

~~~python
influxdb3_local.cache.put(
    "last_seen_sensor_s17",
    "1796630400000000000",
    ttl=3600,
)

last_seen = influxdb3_local.cache.get(
    "last_seen_sensor_s17",
    default=None,
)

removed = influxdb3_local.cache.delete("last_seen_sensor_s17")
~~~

Có hai phạm vi:

- Trigger-local cache: mặc định, phạm vi theo cặp database và trigger.
- Global cache: dùng chung giữa các trigger trong cùng tiến trình bằng use_global=True.

Cache bị xóa khi server restart. Trong môi trường production, entry không tự hết hạn nếu không đặt TTL; trong influxdb3 test, cache test mặc định TTL 30 phút khi không chỉ định. Hãy đặt TTL rõ ràng và không dùng cache như kho dữ liệu bền vững hoặc nguồn trạng thái duy nhất cho quy trình quan trọng.

Cache phù hợp với trạng thái nhỏ, bộ đếm tạm thời hoặc dấu mốc gần đây. Dữ liệu cần phục hồi sau restart nên được ghi vào database hoặc một hệ lưu trữ bền vững phù hợp.

## 6. API phản hồi HTTP của process_request()

process_request() phải trả về một dạng response được engine hỗ trợ:

1. Tuple theo quy ước Flask: (body, status, headers). Status và headers là tùy chọn.
2. String.
3. Dictionary hoặc list.
4. Iterator được engine ghép thành body.
5. Một response object kiểu Flask-compatible theo duck typing với __flask_response__(), status_code, headers và get_data() trả về string.

Dictionary và list được JSON-encode với Content-Type: application/json. String và iterable khác mặc định dùng text/html. Status mặc định là 200.

Ví dụ trả mã 404:

~~~python
def process_request(
    influxdb3_local,
    query_params,
    request_headers,
    request_body,
    args=None,
):
    device_id = query_params.get("device_id")
    if not device_id:
        return {"error": "device_id is required"}, 400

    rows = influxdb3_local.query(
        "SELECT time, temperature_c "
        "FROM sensor_readings "
        "WHERE sensor_id = $sensor_id "
        "ORDER BY time DESC LIMIT 1",
        {"sensor_id": device_id},
    )

    if not rows:
        return {"error": "sensor not found"}, 404

    return {"sensor_id": device_id, "latest": rows[0]}
~~~

Không trả None hoặc một object tùy ý không thuộc các dạng hỗ trợ; engine sẽ trả lỗi 500 với thông báo unsupported return type. Dù bytes được chấp nhận như iterable, body có thể rỗng vì các phần tử bytes là integer. Hãy decode/encode thành string nếu muốn trả nội dung văn bản.

## 7. Trigger arguments và cấu hình thực thi

### 7.1. Truyền đối số cho plugin

Khi tạo trigger, có thể truyền các cặp key/value:

~~~text
threshold=90,region=ap-southeast-1,output_table=cpu_alerts
~~~

Plugin nhận các giá trị này trong args. Đây là mapping chuỗi sang chuỗi; không có tự động ép kiểu sang integer, float hoặc boolean.

Mẫu đọc và xác thực:

~~~python
def read_threshold(args):
    raw = (args or {}).get("threshold", "90")
    try:
        threshold = float(raw)
    except ValueError:
        raise ValueError("threshold must be numeric")

    if not 0 <= threshold <= 100:
        raise ValueError("threshold must be between 0 and 100")

    return threshold
~~~

Không đặt bí mật dài hạn như password hoặc token vào trigger arguments nếu có thể tránh; hạn chế quyền đọc cấu hình và không log nguyên mapping.

### 7.2. Error behavior

Trigger settings có thể quy định cách xử lý khi plugin thất bại:

| Giá trị | Hành vi |
| --- | --- |
| log | Ghi lỗi và giữ trigger hoạt động; đây là mặc định |
| retry | Thử lại với exponential backoff tối đa 5 lần rồi ghi lỗi; lỗi được nhận diện là permanent không được retry |
| disable | Vô hiệu hóa trigger cho tới khi người vận hành bật lại |

Chọn retry cần cân nhắc side effect. Một lần chạy có thể đã gọi dịch vụ ngoài hoặc ghi một phần dữ liệu trước khi lỗi xảy ra; retry có thể lặp lại side effect đó. Thiết kế thao tác idempotent hoặc có khóa chống trùng.

### 7.3. run_async và thực thi đồng thời

run_async=false chạy các invocation tuần tự: invocation tiếp theo chờ invocation hiện tại kết thúc.

run_async=true cho phép invocation chạy đồng thời, giới hạn bởi --async-trigger-concurrency-limit; giá trị mặc định tài liệu là 8.

Khi cho phép đồng thời:
- Không giả định thứ tự hoàn tất trùng với thứ tự trigger được phát.
- Cache dùng chung có thể được nhiều invocation cập nhật.
- Các phép cộng bộ đếm hoặc cập nhật trạng thái cần đồng bộ/idempotency phù hợp.
- Không dùng thứ tự write để suy ra thứ tự nghiệp vụ nếu chưa có timestamp hoặc sequence rõ ràng.

## 8. Quản lý plugin và trigger qua CLI

Một vòng đời triển khai thường gồm:

1. Bật Processing Engine bằng plugin directory.
2. Tạo plugin file hoặc thư mục plugin.
3. Kiểm tra cú pháp và dependency.
4. Chạy thử plugin.
5. Tạo trigger gắn plugin với database.
6. Enable trigger.
7. Theo dõi log, query output và lỗi.
8. Cập nhật, disable hoặc xóa trigger theo quy trình thay đổi.

Ví dụ tạo trigger cho table cpu:

~~~bash
influxdb3 create trigger \
  --token "$INFLUX_TOKEN" \
  --database telemetry \
  --path cpu_alert.py \
  --trigger-spec "table:cpu" \
  --trigger-arguments "threshold=90,output_table=cpu_alerts" \
  cpu_alert_trigger
~~~

Với plugin nhiều file, --path là tên thư mục có __init__.py. Nếu không dùng upload option, server resolve đường dẫn tương đối với --plugin-dir.

Enable trigger:

~~~bash
influxdb3 enable trigger \
  --token "$INFLUX_TOKEN" \
  --database telemetry \
  cpu_alert_trigger
~~~

Để kiểm tra plugin WAL trước khi gắn trigger, dùng CLI test:

~~~bash
influxdb3 test wal_plugin \
  --database telemetry \
  --token "$INFLUX_TOKEN" \
  --lp "cpu,host=edge-07 usage_system=92.4" \
  --input-arguments "threshold=90" \
  cpu_alert.py
~~~

Trong test, query của plugin vẫn chạy trên server được chỉ định, nhưng write không được gửi để lưu thật; kết quả write được trả về để kiểm tra. Test vì vậy giúp xem plugin định ghi gì mà không làm thay đổi dữ liệu đích.

Với scheduled plugin, dùng influxdb3 test schedule_plugin và cung cấp database, plugin filename, schedule/arguments theo CLI help của đúng phiên bản.

## 9. Quản lý trigger và plugin qua HTTP API

### 9.1. Tạo trigger

Endpoint:

~~~http
POST /api/v3/configure/processing_engine_trigger
Authorization: Bearer <ADMIN_TOKEN>
Content-Type: application/json
~~~

Ví dụ body:

~~~json
{
  "db": "telemetry",
  "disabled": false,
  "plugin_filename": "cpu_alert.py",
  "trigger_arguments": {
    "threshold": "90",
    "output_table": "cpu_alerts"
  },
  "trigger_name": "cpu_alert_trigger",
  "trigger_settings": {
    "error_behavior": "retry",
    "run_async": false
  },
  "trigger_specification": "table:cpu"
}
~~~

Các trường quan trọng:
- db: database gắn trigger.
- plugin_filename: file plugin hoặc thư mục plugin tương đối với --plugin-dir.
- trigger_specification: loại sự kiện và điều kiện chạy.
- trigger_arguments: mapping string-to-string chuyển vào args.
- trigger_settings: error_behavior, run_async và các thiết lập được phiên bản hỗ trợ.
- disabled: tạo trigger ở trạng thái disabled nếu đặt true.

Endpoint cần quyền phù hợp; tài liệu API yêu cầu token quản trị cho các thao tác quản lý Processing Engine.

### 9.2. Bật, tắt và xóa trigger

Các endpoint quản trị gồm:

~~~http
POST /api/v3/configure/processing_engine_trigger/enable?db=telemetry&trigger_name=cpu_alert_trigger

POST /api/v3/configure/processing_engine_trigger/disable?db=telemetry&trigger_name=cpu_alert_trigger

DELETE /api/v3/configure/processing_engine_trigger?db=telemetry&trigger_name=cpu_alert_trigger
~~~

Mặc định thao tác delete có thể thất bại nếu trigger đang có invocation hoạt động; API có tùy chọn force để yêu cầu xóa ngay cả khi đang thực thi. Chỉ dùng force khi đã đánh giá ảnh hưởng tới lần chạy hiện tại.

### 9.3. Gọi HTTP plugin

Sau khi trigger request:device-summary được cấu hình và enable, client gọi:

~~~http
GET /api/v3/engine/device-summary?device_id=s-17
Authorization: Bearer <API_TOKEN>
~~~

Hoặc gửi body JSON:

~~~http
POST /api/v3/engine/device-summary
Authorization: Bearer <API_TOKEN>
Content-Type: application/json

{"device_id":"s-17"}
~~~

API có thể trả 200 khi plugin xử lý thành công, 400 khi request sai, 401 khi xác thực thất bại, 404 khi không tìm thấy plugin và 500 khi xử lý thất bại. Chi tiết body response phụ thuộc plugin và API version.

### 9.4. Upload và cập nhật plugin qua API

Một số endpoint quản trị hữu ích:

| Endpoint | Mục đích |
| --- | --- |
| POST /api/v3/plugins/files | Tạo/upload một plugin file trước khi tạo trigger |
| PUT /api/v3/plugins/files | Cập nhật file plugin đang được trigger tham chiếu |
| PUT /api/v3/plugins/directory | Thay toàn bộ nội dung thư mục plugin nhiều file |
| POST /api/v3/configure/plugin_environment/install_packages | Cài Python packages vào plugin environment |
| POST /api/v3/configure/plugin_environment/install_requirements | Cài packages từ requirements file |

Cập nhật thư mục plugin nhiều file là thao tác thay thế danh sách file trong directory. Hãy gửi đầy đủ file cần có, bao gồm __init__.py và helper modules. Endpoint cập nhật file không cập nhật plugin được tham chiếu bằng prefix gh:; với plugin remote, làm theo quy trình refresh/disable/enable của phiên bản.

Việc cài package là thao tác đồng bộ và có thể chặn cho tới khi cài xong. Một số release có thể trả status thành công dù package installation thất bại ở bên trong; sau cài đặt phải thử import package trong plugin test trước khi phụ thuộc vào nó.

## 10. Dependency Python và môi trường thực thi

Plugin có thể dùng module chuẩn của Python và package bên thứ ba đã được cài vào plugin environment.

Ví dụ file requirements:

~~~text
requests==2.32.3
python-dateutil==2.9.0.post0
~~~

Cài package bằng API install_packages hoặc cài từ file requirements.txt bằng install_requirements. Đường dẫn requirements có thể tuyệt đối hoặc tương đối với plugin directory theo API contract.

Nguyên tắc quản lý dependency:

- Pin version cho package quan trọng để giảm thay đổi ngoài dự kiến.
- Chỉ cài package plugin thực sự cần.
- Kiểm tra khả năng import bằng test plugin sau cài đặt.
- Kiểm tra compatibility giữa package, Python runtime đi kèm và bản InfluxDB.
- Không giả định package cài trên máy host tự động có mặt trong embedded plugin environment.
- Lập kế hoạch cập nhật dependency như một thay đổi production có thể rollback.

## 11. Thiết kế plugin an toàn và dễ vận hành

### 11.1. Tránh vòng lặp write trigger

Một plugin được gắn với all_tables và lại ghi vào database có thể kích hoạt chính nó khi output được flush. Điều này có thể tạo vòng lặp write.

Cách hạn chế:
- Ưu tiên table:source_table thay vì all_tables nếu chỉ cần một nguồn.
- Nếu dùng all_tables, bỏ qua output table ngay đầu hàm.
- Đặt output vào table riêng và không gắn trigger xử lý output.
- Đặt tag/field source rõ ràng để điều tra dữ liệu dẫn xuất.

Ví dụ bỏ qua output table:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    for batch in table_batches:
        if batch["table_name"] == "cpu_alerts":
            continue
        # Xử lý các table nguồn còn lại.
~~~

### 11.2. Idempotency và retry

Một plugin có thể chạy lại do retry, do request client gửi lại hoặc do dữ liệu được flush theo nhiều batch. Không giả định mỗi event chỉ được xử lý đúng một lần nếu API contract không cam kết điều đó.

Với side effect quan trọng:
- Tạo event key hoặc idempotency key từ dữ liệu nguồn.
- Ghi nhận trạng thái xử lý bền vững nếu cần chống lặp qua restart.
- Tránh gửi cảnh báo trùng khi invocation retry.
- Không dựa vào cache trong RAM làm bằng chứng duy nhất rằng event đã được xử lý.

### 11.3. Giới hạn thời gian và khối lượng

Plugin chạy trong tiến trình database nên xử lý kéo dài có thể ảnh hưởng tài nguyên server. Hãy:
- Giới hạn số row và time range query.
- Dùng filter theo timestamp và tag phù hợp.
- Tránh tải toàn bộ lịch sử vào một invocation.
- Đặt timeout khi gọi dịch vụ ngoài.
- Không chạy vòng lặp vô hạn hoặc chờ đồng bộ lâu.
- Chọn run_async dựa trên mức độ độc lập và khả năng chịu tải.

### 11.4. Cẩn thận với cache và đồng thời

Cache là bộ nhớ dùng chung theo phạm vi trigger hoặc global. Nếu run_async=true, nhiều invocation có thể đọc/ghi cùng key đồng thời. Hãy dùng key có namespace, TTL phù hợp và logic xử lý race condition.

Cache bị xóa khi server restart. Không dùng cache thay cho bảng trạng thái nếu trạng thái cần tồn tại bền vững hoặc cần audit.

### 11.5. Xử lý cancellation đúng cách

Khi server shutdown hoặc trigger bị disable/delete, invocation đang chạy có thể bị hủy. Các API logging, query và write có thể ném KeyboardInterrupt. Đây là lớp kế thừa BaseException, không phải Exception.

Không viết:

~~~python
try:
    run_long_task()
except BaseException:
    pass
~~~

Mẫu trên có thể nuốt cả tín hiệu hủy của engine. Nếu cần cleanup, dùng try/finally; không chặn cancellation hoặc giữ tiến trình chạy vô hạn.

### 11.6. Bảo vệ HTTP endpoint và log

- Dùng token có quyền tối thiểu phù hợp và không hardcode token vào plugin.
- Không giả định Authorization header có trong request_headers; engine loại bỏ header đó trước khi plugin chạy.
- Xác thực query parameters và JSON body trước khi query/write.
- Không dùng input trực tiếp để ghép SQL; dùng named parameters trong influxdb3_local.query.
- Không log token, secret hoặc payload nhạy cảm.
- Chỉ expose HTTP trigger khi có nhu cầu và giới hạn caller theo mô hình bảo mật của deployment.

## 12. Ví dụ tổng hợp: cảnh báo CPU từ WAL rows

Plugin sau nhận batch từ table cpu, kiểm tra ngưỡng và ghi cảnh báo sang cpu_alerts. Nó giữ timestamp nguồn để cảnh báo gắn với thời điểm đo:

~~~python
def process_writes(influxdb3_local, table_batches, args=None):
    args = args or {}
    threshold = float(args.get("threshold", "90"))
    output_table = args.get("output_table", "cpu_alerts")

    for batch in table_batches:
        if batch["table_name"] != "cpu":
            continue

        for row in batch["rows"]:
            usage = row.get("usage_system")
            if usage is None or float(usage) < threshold:
                continue

            line = LineBuilder(output_table)
            host = row.get("host")
            if host is not None:
                line.tag("host", str(host))

            line.float64_field("observed_usage", float(usage))
            line.float64_field("threshold", threshold)
            line.string_field("alert_type", "cpu_high")

            timestamp_ns = row.get("time")
            if timestamp_ns is not None:
                line.time_ns(int(timestamp_ns))

            influxdb3_local.write(line)
~~~

Tạo trigger:

~~~bash
influxdb3 create trigger \
  --database telemetry \
  --path cpu_alert.py \
  --trigger-spec "table:cpu" \
  --trigger-arguments "threshold=90,output_table=cpu_alerts" \
  cpu_alert_trigger
~~~

Nếu cần chạy thử, dùng influxdb3 test wal_plugin với một line protocol mẫu trước khi enable trigger. Khi test, kiểm tra plugin có đọc đúng tên cột và tạo output line mong muốn hay không.

Lưu ý: ví dụ tập trung vào cấu trúc API. Nếu cùng một row có thể được xử lý nhiều lần hoặc cảnh báo có side effect ngoài database, cần bổ sung idempotency key và chính sách chống gửi trùng.

## 13. Ma trận chọn trigger và API

| Nhu cầu | Trigger | Đầu vào chính | API thường dùng |
| --- | --- | --- | --- |
| Kiểm tra từng batch ghi vào table | table:TABLE_NAME | table_batches | query, write, info/warn/error |
| Xử lý chung nhiều table | all_tables | Nhiều TableBatch | query, write, cache |
| Tạo báo cáo theo giờ | every:1h | schedule_time, args | query, write, cache |
| Chạy kiểm tra theo lịch làm việc | cron:... | schedule_time, args | query, logging |
| API tra cứu thiết bị | request:device-summary | query params, headers, body | query, response return |
| Webhook nhập sự kiện | request:event-ingest | headers và JSON body | LineBuilder, write |
| Chia sẻ trạng thái nhỏ giữa trigger | Tùy trigger | Dữ liệu theo invocation | cache.put/get/delete |
| Chẩn đoán plugin | Test CLI/API | Input mô phỏng | Log, kết quả write test |

Không có một entry point duy nhất nhận mọi loại dữ liệu. Chữ ký hàm phải khớp trigger specification; nếu gắn nhầm loại trigger, plugin không nhận được các tham số mà code mong đợi.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plugin không được load | Chưa cấu hình plugin directory hoặc sai đường dẫn | Kiểm tra --plugin-dir, quyền đọc và file tồn tại |
| Binary cài tay không khởi tạo Python | Thiếu thư mục python/ cạnh binary | Khôi phục cấu trúc cài đặt đúng |
| Trigger tạo được nhưng invocation lỗi | Entry point không khớp trigger | Kiểm tra đúng process_writes, process_scheduled_call hoặc process_request |
| table_batch.table_name lỗi | TableBatch là dictionary | Dùng table_batch["table_name"] |
| Lỗi ép kiểu row | Giá trị cột là None hoặc kiểu khác | Kiểm tra None và validate trước cast |
| Timestamp hiển thị sai | Nhầm nanosecond với second/millisecond | Xử lý time như integer nanosecond |
| Query báo lỗi tham số | args truyền số thay vì chuỗi | Chuyển giá trị bind thành string |
| Query không chạy Flux | Runtime query API chỉ hỗ trợ SQL | Viết SQL phù hợp hoặc gọi hệ thống khác theo kiến trúc |
| Write chưa thấy ngay | write() xếp hàng đến khi plugin kết thúc | Kiểm tra sau invocation; dùng sync API nếu thật sự cần |
| Write vào _internal thất bại | Runtime không cho plugin ghi database này | Chọn database đích do ứng dụng quản lý |
| HTTP response rỗng | Trả bytes hoặc kiểu không được hỗ trợ | Trả string/dict/list hoặc tuple hợp lệ |
| Header Authorization không có | Engine strip header trước khi plugin chạy | Không dựa vào header này trong plugin |
| Trigger bị disable sau lỗi | error_behavior=disable | Xem log, sửa lỗi và enable lại |
| Side effect bị lặp | Retry hoặc invocation chạy lại | Thiết kế idempotency và chống trùng |
| Plugin bị gọi đồng thời | run_async=true | Đánh giá race condition và cache |
| Cache mất sau restart | Cache chỉ nằm trong RAM | Ghi trạng thái cần bền vững vào database |
| Plugin không import package | Package chưa cài vào plugin environment | Cài dependency và kiểm tra import trong test |

### 14.1. Quy trình điều tra

1. Xác nhận InfluxDB 3 Core version và Processing Engine đã được kích hoạt.
2. Kiểm tra --plugin-dir/INFLUXDB3_PLUGIN_DIR, quyền file và cấu trúc plugin.
3. Kiểm tra đúng entry point và chữ ký hàm.
4. Chạy influxdb3 test phù hợp với loại plugin.
5. Xem log INFO, WARN, ERROR và lỗi invocation.
6. Kiểm tra trigger database, plugin filename, specification và arguments.
7. Kiểm tra schema row, None, timestamp nanosecond và kiểu tham số SQL.
8. Kiểm tra write output, vòng lặp trigger và retry.
9. Kiểm tra run_async, thời gian xử lý và cache TTL.
10. Sau khi sửa, test lại rồi enable trigger và xác minh output.

## 15. Bài thực hành có đáp án

**Bài 1 — Chọn trigger.** Cần xử lý mỗi batch ghi vào table sensor_readings. Dùng trigger nào và entry point nào?

**Đáp án:** Dùng table:sensor_readings; entry point là process_writes(influxdb3_local, table_batches, args=None).

**Bài 2 — Cấu trúc TableBatch.** Làm thế nào đọc tên table và các row?

**Đáp án:** Dùng batch["table_name"] và batch["rows"]. TableBatch là dictionary.

**Bài 3 — Giá trị thiếu.** Một row không có field temperature_c. Plugin nhận gì khi gọi row.get("temperature_c")?

**Đáp án:** None. Cần kiểm tra trước khi ép kiểu hoặc tính toán.

**Bài 4 — Timestamp.** Giá trị row["time"] có đơn vị gì?

**Đáp án:** Integer nanosecond từ Unix epoch; không coi đó là second.

**Bài 5 — Lịch cron.** Trigger chạy 06:00 sáng các ngày trong tuần dùng specification nào?

**Đáp án:** cron:0 0 6 * * 1-5 theo cron sáu trường gồm giây ở vị trí đầu.

**Bài 6 — Query API.** influxdb3_local.query() nhận SQL hay Flux? Giá trị bind host cần kiểu gì?

**Đáp án:** API này thực thi SQL; giá trị bind phải là chuỗi, ví dụ {"host": "edge-07"}.

**Bài 7 — Ghi line protocol.** Tạo field nhiệt độ float và tag sensor bằng API nào?

**Đáp án:** Dùng LineBuilder("sensor_derived").tag("sensor_id", "s-17").float64_field("temperature_c", 23.7) rồi gọi influxdb3_local.write(line).

**Bài 8 — Write queued.** Khi nào influxdb3_local.write(line) được flush?

**Đáp án:** Các write xếp hàng được flush khi plugin trả về. Nếu cần ghi đồng bộ trong lúc plugin đang chạy, dùng write_sync() với no_sync được chỉ định rõ.

**Bài 9 — Cache durability.** Có thể dùng cache làm nơi lưu trạng thái cần tồn tại qua server restart không?

**Đáp án:** Không. Cache bị xóa khi server restart; trạng thái bền vững phải được lưu trong database hoặc storage phù hợp.

**Bài 10 — HTTP response.** Vì sao return None không phải response hợp lệ?

**Đáp án:** Engine chỉ chấp nhận response object tương thích, tuple, string, dictionary, list hoặc iterator. Giá trị không được hỗ trợ gây lỗi 500.

## 16. Checklist trước khi đưa plugin vào vận hành

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Engine | Processing Engine đã bật? | Có plugin directory hợp lệ |
| Plugin layout | Single-file hay multi-file? | Đúng filename hoặc __init__.py |
| Entry point | Hàm có khớp trigger? | Chữ ký đúng API reference |
| Input | Đã kiểm tra None và schema? | Không giả định mọi cột luôn có giá trị |
| Timestamp | Đã xác định nanosecond/local time? | Không nhầm precision hoặc timezone |
| Arguments | Đã validate string-to-string args? | Không cast mù |
| Query | Có dùng SQL và bind parameters? | Không ghép input trực tiếp vào SQL |
| Write | Đã chọn queued hay synchronous? | Đúng yêu cầu durability/latency |
| LineBuilder | Có field và tag hợp lệ? | Có field; key hợp lệ |
| Cache | Có TTL và phạm vi cache phù hợp? | Không dùng cache làm durable store |
| Trigger settings | error_behavior, run_async phù hợp? | Retry và concurrency được đánh giá |
| Side effects | Có idempotency? | Retry không tạo tác động trùng ngoài ý muốn |
| HTTP | Đã kiểm tra content type/body/response? | Trả kiểu được hỗ trợ |
| Security | Không log token/secret? | Input được xác thực |
| Testing | Đã chạy test plugin? | Write test không làm thay đổi dữ liệu thật |
| Monitoring | Có log và kiểm tra output? | Lỗi có thể được điều tra |

## 17. Phạm vi phiên bản và phân biệt với các cơ chế khác

Bài này mô tả Processing Engine của InfluxDB 3 Core 3.x theo Python API reference và API specification hiện hành:

- Plugin là mã Python trong plugin directory.
- Trigger nối plugin với WAL rows, lịch hoặc HTTP request.
- Runtime inject influxdb3_local và LineBuilder.
- query() dùng SQL và trả list các row dictionary.
- Write API tạo line protocol và có cả queued/synchronous modes.
- Cache là bộ nhớ runtime, bị xóa khi server restart.
- HTTP request plugin trả response theo các dạng được hỗ trợ.

Phân biệt các thế hệ:

| Sản phẩm | Cơ chế mở rộng/xử lý |
| --- | --- |
| InfluxDB OSS 1.x | InfluxQL Continuous Query; không có Python Processing Engine theo mô hình này |
| InfluxDB OSS 2.x | Flux Tasks và hệ sinh thái TSM; không dùng các entry point process_writes() của InfluxDB 3 |
| InfluxDB 3 Core | Embedded Python Processing Engine, plugin và trigger |
| InfluxDB 3 Enterprise | Có Processing Engine; kiểm tra tài liệu Enterprise và cấu hình cluster theo release đang chạy |

Không nhầm:
- Trigger là cấu hình thời điểm gọi plugin.
- Entry point là hàm Python được gọi.
- table_batches là dữ liệu đầu vào của WAL trigger.
- schedule_time là thời điểm đầu vào của scheduled trigger.
- query_params, request_headers, request_body là đầu vào của HTTP trigger.
- influxdb3_local là API runtime; LineBuilder tạo line protocol.
- Trigger HTTP endpoint /api/v3/engine/... khác endpoint quản trị /api/v3/configure/....

## 18. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Processing engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — bật engine, cấu trúc plugin, loại trigger, tạo và quản lý plugin.
2. [InfluxDB 3 Core — Process data](https://docs.influxdata.com/influxdb3/core/get-started/process/) — quy trình tạo plugin, test, tạo trigger và enable.
3. [InfluxDB 3 Core — Processing engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — chữ ký entry point, TableBatch, LineBuilder, query, write, cache và exceptions.
4. [InfluxDB 3 Core — Extend plugins with API features and state management](https://docs.influxdata.com/influxdb3/core/plugins/extend-plugin/) — query/write, logging và cache.
5. [InfluxDB 3 Core — Processing engine API](https://docs.influxdata.com/influxdb3/core/api/processing-engine/) — trigger management, HTTP request endpoint, plugin test và dependency installation.
6. [InfluxDB 3 Core — Processing engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/) — bật/tắt engine và các hành vi runtime.

> **Nguyên tắc thiết kế:** plugin là mã xử lý; trigger quyết định lúc chạy và dữ liệu đầu vào; influxdb3_local cung cấp API runtime. Chọn đúng entry point, kiểm tra kiểu và giá trị thiếu, dùng SQL parameters, quản lý write/cache có chủ đích, đồng thời thiết kế retry và concurrency sao cho side effect không bị lặp.
