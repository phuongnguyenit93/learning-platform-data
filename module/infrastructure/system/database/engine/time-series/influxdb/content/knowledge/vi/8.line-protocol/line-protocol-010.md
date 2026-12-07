# Chuyển JSON, CSV hoặc bản ghi ứng dụng sang Line Protocol

> **Chương:** Line Protocol  
> **Phạm vi:** Chuyển dữ liệu nguồn có cấu trúc (JSON, CSV, object/record từ ứng dụng) thành InfluxDB Line Protocol (LP) để ghi metrics, cảm biến và sự kiện theo thời gian. Trọng tâm là mapping, chuẩn hóa kiểu, timestamp, xử lý giá trị thiếu, escaping và kiểm tra đầu ra.
>
> **Mục tiêu:** Thiết kế được hợp đồng chuyển đổi; biến mỗi record thành một hoặc nhiều dòng LP đúng cú pháp; chọn parser Telegraf phù hợp; kiểm soát timestamp precision; xác minh batch trước khi ghi vào InfluxDB 1.x, 2.x hoặc 3.x.

## 1. Luồng chuyển đổi: Từ dữ liệu nguồn đến một dòng LP

JSON, CSV và object của ứng dụng là **định dạng đầu vào**. InfluxDB nhận dữ liệu ghi theo **Line Protocol** (hoặc client SDK biểu diễn cùng cấu trúc point). Pipeline chuyển đổi thường gồm:

~~~mermaid
flowchart LR
    A["JSON / CSV / App record"] --> B["Parse và kiểm tra cấu trúc"]
    B --> C["Mapping: measurement, tags, fields, time"]
    C --> D["Chuẩn hóa kiểu và đơn vị"]
    D --> E["Escape và serialize Line Protocol"]
    E --> F["Validate từng dòng / batch"]
    F --> G["HTTP write API / Telegraf output / SDK"]
    G --> H["InfluxDB"]
~~~

Một record nguồn không nhất thiết tương ứng đúng một dòng LP:

- Một object JSON đại diện một phép đo → thường tạo **một dòng**.
- Một mảng JSON chứa 50 cảm biến → thường tạo **50 dòng**, mỗi cảm biến một point.
- Một hàng CSV chứa nhiều đại lượng của cùng cảm biến tại cùng thời điểm → thường tạo **một dòng có nhiều fields**.
- Một record ứng dụng có danh sách ổ đĩa → có thể tạo nhiều dòng cùng measurement hoặc measurement riêng, tùy ngữ nghĩa.

**Không serialize JSON nguyên khối rồi gửi thẳng vào write API.** JSON cần được phân tích và ánh xạ thành measurement/table, tag set, field set và timestamp trước khi tạo LP.

### 1.1. Hợp đồng mapping phải rõ trước khi viết converter

Ví dụ hợp đồng cho dữ liệu cảm biến:

| Thành phần nguồn | Đích LP | Quy tắc |
| --- | --- | --- |
| Loại quan sát sensor_reading | Measurement (1.x/2.x) hoặc table (3.x) | Tên ổn định, không lấy từ giá trị ngẫu nhiên |
| sensor_id | Tag device_id | Định danh thiết bị có kiểm soát |
| site | Tag site | Chiều lọc/nhóm ổn định |
| temperature_c | Field float | Đơn vị °C |
| humidity_pct | Field float | Có thể thiếu nếu nguồn chưa đo |
| battery_pct | Field integer hoặc float theo hợp đồng | Không trộn kiểu tùy từng record |
| alarm | Field boolean | true/false, không phải chuỗi |
| firmware | Field string hoặc tag có kiểm soát | Chọn theo nhu cầu lọc và cardinality |
| observed_at | Timestamp | Thời điểm quan sát, đổi về Unix theo precision khai báo |

Đây là quyết định quan trọng: **không để converter tự đoán mọi giá trị thành tag hoặc field**. Tag luôn là chuỗi; field mang số đo/trạng thái có kiểu. Một trường có thể vắng mặt ở một số thiết bị nhưng vẫn có tên và kiểu đã được quy định trong hợp đồng.

### 1.2. Phân biệt ba loại thời gian

| Thời gian | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| **Event/observed time** | Lúc sensor đo hoặc sự kiện thực sự xảy ra | Nên dùng cho time-series |
| **Received time** | Lúc gateway/Telegraf nhận record | Dùng khi không có thời điểm quan sát; có thể lưu riêng để đo độ trễ |
| **Ingest time** | Lúc InfluxDB nhận/ghi dữ liệu | Có thể do hệ thống tự gán nếu LP không có timestamp |

Nếu thiết bị offline 10 phút rồi gửi bù, received time không còn đại diện thời điểm đo. Với dữ liệu lịch sử, giữ observed_at và chuyển thành timestamp đúng precision. Nếu bỏ timestamp khỏi LP, InfluxDB gán thời gian của máy chủ nhận dữ liệu (UTC).

---

## 2. Mapping JSON sang Line Protocol

### 2.1. JSON object phẳng: Một object thành một point

Đầu vào:

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "temperature_c": 24.5,
  "humidity_pct": 61.2,
  "battery_pct": 93,
  "alarm": false,
  "firmware": "3.2"
}
~~~

Mapping:

- Measurement: sensor_reading.
- Tags: device_id=s01, site=hcm.
- Fields: temperature_c=24.5, humidity_pct=61.2, battery_pct=93i, alarm=false, firmware="3.2".
- Timestamp: observed_at → Unix nanoseconds.

Đầu ra LP:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=93i,firmware="3.2",humidity_pct=61.2,temperature_c=24.5 1704067200000000000
~~~

Dòng này chứa một point với năm fields. Thứ tự tag/field được chuẩn hóa để đầu ra dễ so sánh; không dùng thứ tự key trong JSON làm một phần danh tính.

**Lưu ý kiểu số:** Trong LP, số 93 không hậu tố được diễn giải là float; 93i là integer có dấu. JSON phân biệt integer và decimal về mặt cú pháp, nhưng converter cần quy định kiểu đích cố định, đặc biệt khi cùng field có lúc 93, lúc 93.5.

### 2.2. JSON có null, trường vắng mặt và giá trị zero

Đầu vào:

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:01:00Z",
  "temperature_c": 24.8,
  "humidity_pct": null,
  "battery_pct": 0,
  "alarm": false
}
~~~

Mapping đúng:

- humidity_pct: null → **không phát field** humidity_pct.
- battery_pct: 0 → phát battery_pct=0i nếu hợp đồng quy định integer.
- alarm: false → phát alarm=false.
- Tag site hoặc sensor_id bị null/rỗng → bỏ tag và ghi nhận lỗi dữ liệu nếu tag đó bắt buộc.

Đầu ra:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=0i,temperature_c=24.8 1704067260000000000
~~~

Không thay null bằng 0, false, chuỗi "null" hoặc sentinel -1 trừ khi hợp đồng nghiệp vụ quy định rõ ý nghĩa. LP không có literal field NULL. Một field không xuất hiện ở point nghĩa là **không có giá trị được ghi ở point đó**.

Nếu không còn field nào sau khi loại null, record không tạo được point LP hợp lệ vì mỗi point phải có ít nhất một field. Khi đó nên bỏ qua record và ghi metric/log chất lượng dữ liệu, hoặc tạo một field trạng thái thực sự có ý nghĩa như read_ok=false nếu nghiệp vụ cần lưu sự kiện lỗi.

### 2.3. JSON lồng nhau: Chọn flatten, map rõ hoặc tách point

Đầu vào:

~~~json
{
  "device": {
    "id": "s01",
    "site": "hcm",
    "firmware": {"version": "3.2"}
  },
  "reading": {
    "temperature": {"value": 24.5, "unit": "C"},
    "humidity_pct": 61.2
  },
  "observed_at": "2024-01-01T00:00:00Z"
}
~~~

Có thể map tường minh:

| Đường dẫn JSON | Đích |
| --- | --- |
| device.id | Tag device_id |
| device.site | Tag site |
| device.firmware.version | Field string firmware_version |
| reading.temperature.value | Field float temperature_c |
| reading.humidity_pct | Field float humidity_pct |
| observed_at | Timestamp |

LP:

~~~text
sensor_reading,device_id=s01,site=hcm firmware_version="3.2",humidity_pct=61.2,temperature_c=24.5 1704067200000000000
~~~

Có ba cách xử lý object lồng:

1. **Flatten có kiểm soát:** device.firmware.version thành firmware_version. Phải có quy tắc đổi tên để tránh va chạm, ví dụ a.b_c và a_b.c cùng bị flatten thành a_b_c.
2. **Mapping tường minh:** chọn từng path và đổi thành tên field/tag chuẩn; phù hợp khi schema cần ổn định.
3. **Lưu JSON như một field string:** chỉ khi payload là tài liệu opaque để truy dấu, không cần lọc/tính toán từng thuộc tính bên trong. Serialize JSON gọn, escape chuỗi đúng LP.

Không tự động biến mọi khóa JSON thành tên field. Nếu một nguồn tạo key theo serial number hoặc tên người dùng, schema sẽ phình ra và khó truy vấn. Hãy giữ danh sách field được cho phép hoặc quy tắc flatten có kiểm soát.

### 2.4. JSON array: Một phần tử đo lường, một metric

Đầu vào:

~~~json
{
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "sensors": [
    {"id": "s01", "temp_c": 24.5, "humidity_pct": 61.2},
    {"id": "s02", "temp_c": 25.1, "humidity_pct": 59.8}
  ]
}
~~~

Thông thường, mỗi phần tử trong sensors là một record riêng:

~~~text
sensor_reading,device_id=s01,site=hcm humidity_pct=61.2,temperature_c=24.5 1704067200000000000
sensor_reading,device_id=s02,site=hcm humidity_pct=59.8,temperature_c=25.1 1704067200000000000
~~~

Hai dòng có cùng timestamp nhưng tag device_id khác nhau, nên đại diện hai cảm biến. Không đưa cả mảng vào một field string nếu cần phân tích từng sensor.

Nếu mảng chứa các phần tử cùng thuộc một phép đo (ví dụ ba trục X/Y/Z), có thể ghi thành ba fields accel_x, accel_y, accel_z trong **một point**. Quyết định dựa vào ngữ nghĩa: một bộ quan sát đồng thời hay nhiều đối tượng đo độc lập.

---

## 3. Mapping CSV sang Line Protocol

### 3.1. CSV dạng rộng (wide): Một hàng là một point

Dữ liệu đầu vào:

~~~csv
measurement,time,device_id,site,temp_c,humidity_pct,alarm
sensor_reading,2024-01-01T00:00:00Z,s01,hcm,24.5,61.2,false
sensor_reading,2024-01-01T00:00:10Z,s01,hcm,24.7,,false
sensor_reading,2024-01-01T00:00:00Z,s02,hcm,25.1,59.8,true
~~~

Quy ước:

- measurement: tên measurement.
- time: timestamp RFC3339.
- device_id, site: tags.
- temp_c, humidity_pct, alarm: fields.
- Ô humidity_pct trống: bỏ field ở point đó, không đổi thành zero.

Dòng thứ nhất:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,humidity_pct=61.2,temp_c=24.5 1704067200000000000
~~~

Dòng thứ hai:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,temp_c=24.7 1704067210000000000
~~~

Dòng thứ ba:

~~~text
sensor_reading,device_id=s02,site=hcm alarm=true,humidity_pct=59.8,temp_c=25.1 1704067200000000000
~~~

Định dạng wide phù hợp khi mỗi hàng chứa các đại lượng cùng một chu kỳ đo và có một timestamp chung.

### 3.2. CSV dạng dài (long): Phải quyết định cách biểu diễn metric

Đầu vào:

~~~csv
time,device_id,site,metric,value
2024-01-01T00:00:00Z,s01,hcm,temperature_c,24.5
2024-01-01T00:00:00Z,s01,hcm,humidity_pct,61.2
~~~

Có hai cách chuyển đổi:

**Cách A — Pivot về wide trước khi ghi.** Ghép các hàng có cùng (time, device_id, site) thành một record, rồi ghi một point với fields temperature_c=24.5, humidity_pct=61.2. Cách này phù hợp khi tập metric cố định và các giá trị thuộc cùng một phép đo.

**Cách B — Mỗi metric là một point riêng.** Dùng tên metric làm tag có tập giá trị giới hạn:

~~~text
sensor_metric,device_id=s01,site=hcm,metric=temperature_c value=24.5 1704067200000000000
sensor_metric,device_id=s01,site=hcm,metric=humidity_pct value=61.2 1704067200000000000
~~~

Cách B thuận tiện cho dữ liệu có danh mục metric rõ ràng nhưng mọi truy vấn phải lọc/group theo tag metric. Không dùng tên metric tùy ý do người dùng gửi làm tag vô hạn; cần kiểm soát vocabulary. Nếu bỏ tag metric và luôn ghi field key value, hai dòng cùng measurement + tags + timestamp sẽ đụng cùng danh tính; lần ghi sau có thể ghi đè field value trên TSM 1.x/2.x hoặc tạo kết quả không xác định trên InfluxDB 3.

### 3.3. Cấu hình Telegraf đọc CSV

Telegraf có CSV input parser. Ví dụ:

~~~toml
[[inputs.file]]
  files = ["./sensors.csv"]
  data_format = "csv"
  csv_header_row_count = 1
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
  csv_skip_values = [""]

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

- csv_header_row_count = 1: dùng hàng đầu làm header.
- csv_measurement_column: lấy tên measurement từ cột measurement.
- csv_tag_columns: các cột này trở thành tags, giá trị luôn là chuỗi.
- csv_timestamp_column và csv_timestamp_format: dùng timestamp của dữ liệu, không dùng thời điểm parser đọc file.
- csv_skip_values = [""]: bỏ qua giá trị rỗng ở field, thay vì ép thành 0 hoặc chuỗi rỗng.
- outputs.file với data_format = "influx" giúp xem LP sinh ra trước khi nối tới output InfluxDB.

Telegraf tự xác định kiểu field từ giá trị CSV nếu không cấu hình kiểu riêng. Cần kiểm tra các cột số có lúc 25, lúc 25.5, lúc "N/A"; chuẩn hóa và bỏ giá trị không hợp lệ trước khi ghi. Tên cột tag/field cần được chuẩn hóa giống nhau giữa các file.

---

## 4. Mapping record từ ứng dụng

Ứng dụng thường đã có object nội bộ thay vì file JSON/CSV. Ví dụ record:

~~~json
{
  "kind": "temperature_sample",
  "sensor": {"id": "s01", "site": "hcm"},
  "measured_at": "2024-01-01T00:00:00Z",
  "values": {
    "temperature_c": 24.5,
    "humidity_pct": null,
    "battery_pct": 0,
    "alarm": false
  }
}
~~~

Nên tạo một lớp **mapping riêng** giữa object nghiệp vụ và LP:

| Thuộc tính record | Mapping |
| --- | --- |
| kind | Có thể chọn measurement từ danh mục cho phép |
| sensor.id | Tag device_id |
| sensor.site | Tag site |
| values.temperature_c | Field float |
| values.humidity_pct | Bỏ nếu null |
| values.battery_pct | Field integer, zero được giữ |
| values.alarm | Field boolean |
| measured_at | Timestamp UTC, nanosecond |

Không dùng trực tiếp kind hoặc một chuỗi do client tùy ý gửi để tạo measurement mà không validate. Measurement name, tag key và field key là **một phần schema**; cần allowlist và mapping version.

### 4.1. Ví dụ serializer tối giản bằng Python

Ví dụ dưới đây minh họa cách chuyển **một record đã chuẩn hóa** thành một dòng LP. Mã không gửi HTTP; nó chỉ serialize để có thể kiểm thử/ghi file trước khi write.

~~~python
import json
import math

def escape_token(value, special_chars):
    text = str(value).replace("\\", "\\\\")
    for char in special_chars:
        text = text.replace(char, "\\" + char)
    return text

def escape_string_field(value):
    text = str(value)
    if "\n" in text or "\r" in text:
        raise ValueError("Line protocol string fields cannot contain newlines")
    text = text.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + text + '"'

def format_field(value):
    if value is None:
        return None
    if isinstance(value, bool):       # bool phải xét trước int trong Python
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value) + "i"
    if isinstance(value, float):
        if not math.isfinite(value):  # NaN và Infinity không hợp lệ
            raise ValueError("Non-finite float")
        return repr(value)
    if isinstance(value, (dict, list)):
        # Chỉ dùng nếu chấp nhận lưu payload như một field string opaque.
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(value, str):
        return escape_string_field(value)
    raise TypeError("Unsupported field type: " + type(value).__name__)

def to_line_protocol(record):
    measurement = record["measurement"]
    if not measurement or measurement.startswith("_"):
        raise ValueError("Invalid measurement name")
    measurement = escape_token(measurement, ", ")

    tag_parts = []
    for key, value in sorted(record.get("tags", {}).items()):
        if value is None or str(value) == "":
            continue
        if not key or key.startswith("_"):
            raise ValueError("Invalid tag key")
        tag_parts.append(
            escape_token(key, ",= ") + "=" +
            escape_token(str(value), ",= ")
        )

    field_parts = []
    for key, value in sorted(record.get("fields", {}).items()):
        if value is None:
            continue
        if not key or key.startswith("_"):
            raise ValueError("Invalid field key")
        encoded = format_field(value)
        if encoded is not None:
            field_parts.append(escape_token(key, ",= ") + "=" + encoded)

    if not field_parts:
        raise ValueError("A point must contain at least one field")

    head = measurement
    if tag_parts:
        head += "," + ",".join(tag_parts)

    line = head + " " + ",".join(field_parts)
    timestamp_ns = record.get("timestamp_ns")
    if timestamp_ns is not None:
        if isinstance(timestamp_ns, bool) or not isinstance(timestamp_ns, int):
            raise TypeError("timestamp_ns must be an integer")
        line += " " + str(timestamp_ns)
    return line

record = {
    "measurement": "sensor_reading",
    "tags": {"device_id": "s01", "site": "hcm"},
    "fields": {
        "temperature_c": 24.5,
        "humidity_pct": None,
        "battery_pct": 0,
        "alarm": False
    },
    "timestamp_ns": 1704067200000000000
}

print(to_line_protocol(record))
~~~

Đầu ra:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=0i,temperature_c=24.5 1704067200000000000
~~~

Đây là **serializer minh họa**, không phải thư viện chính thức của InfluxData. Trong production cần bổ sung giới hạn độ dài, kiểm tra tên theo schema ứng dụng, xử lý lỗi từng record, unit conversion và test với parser LP của đúng phiên bản. Nếu dùng SDK chính thức, ưu tiên API tạo point/tag/field/timestamp của SDK để thư viện xử lý serialization.

### 4.2. Chuyển RFC3339 sang Unix nanoseconds

Nếu ứng dụng nhận observed_at dạng RFC3339, phải parse timezone rồi chuẩn hóa UTC. Ví dụ Python cho timestamp có độ chính xác tới microsecond:

~~~python
from datetime import datetime, timezone

def rfc3339_to_ns(value):
    # Ví dụ: 2024-01-01T07:00:00+07:00
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include a timezone or be assigned one explicitly")

    dt = dt.astimezone(timezone.utc)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    delta = dt - epoch

    return (
        (delta.days * 86400 + delta.seconds) * 1_000_000_000
        + delta.microseconds * 1_000
    )

assert rfc3339_to_ns("2024-01-01T07:00:00+07:00") == 1704067200000000000
~~~

datetime chuẩn của Python chỉ giữ microsecond; ví dụ này không bảo toàn ba chữ số nanosecond cuối nếu nguồn có độ chính xác 9 chữ số. Nếu cần nanosecond chính xác, giữ phần epoch integer từ nguồn hoặc dùng parser thời gian có hỗ trợ nanosecond; **không** chuyển qua float seconds vì có thể mất độ chính xác.

---

## 5. Chuẩn hóa kiểu dữ liệu trước khi serialize

LP hỗ trợ field float, integer, unsigned integer (tùy phiên bản), string và boolean. Chuyển đổi phải dựa trên **hợp đồng field**, không dựa vào việc parser tình cờ đoán đúng.

| Giá trị nguồn | Field LP | Ý nghĩa |
| --- | --- | --- |
| JSON 24.5 | temperature_c=24.5 | Float |
| JSON 93 theo hợp đồng integer | battery_pct=93i | Integer có dấu |
| JSON true | alarm=true | Boolean |
| JSON "overheat" | status="overheat" | String field |
| JSON null | Bỏ field | Không có giá trị |
| JSON 0 | counter=0i hoặc value=0.0 | Zero thực, chọn type theo contract |
| JSON NaN/Infinity | Từ chối hoặc đánh dấu lỗi | Không serialize thành LP float hợp lệ |

### 5.1. Boolean phải xử lý trước integer trong một số ngôn ngữ

Trong Python, bool là lớp con của int. Nếu code kiểm tra isinstance(value, int) trước boolean, True có thể bị serialize thành 1i, làm sai ngữ nghĩa. Hãy kiểm tra boolean trước integer như ví dụ serializer ở mục 4.

### 5.2. Không biến tất cả số thành float

Một bộ đếm request_count=120 có thể nên là integer 120i; tỷ lệ cpu_pct=12.5 là float. Nếu parser JSON mặc định chuyển tất cả số thành float, hãy chọn parser có kiểm soát kiểu hoặc dùng converter. Kiểu phải nhất quán giữa các lần ghi để tránh field type conflict trên TSM 1.x/2.x và schema conflict trên sản phẩm 3.

### 5.3. Không dùng tag để lưu số cần tính toán

Tag values luôn là chuỗi. Nếu temperature_c trở thành tag, truy vấn không thể áp dụng MEAN, MAX như field số. Ngược lại, device_id thường là tag để lọc và nhóm. Quy tắc chuyển đổi nên được khai báo rõ trong mapping.

### 5.4. Chuẩn hóa đơn vị trước khi tạo LP

Hai nguồn gửi temperature=77 nhưng một nguồn dùng °F, nguồn kia dùng °C. Cả hai đều là số hợp lệ, nhưng trộn chung field temperature khiến thống kê sai. Hãy đổi về đơn vị chuẩn hoặc đặt tên field phân biệt:

~~~text
sensor_reading,device_id=s01 temperature_c=25.0 1704067200000000000
sensor_reading,device_id=s02 temperature_c=25.0 1704067200000000000
~~~

Không đổi tên field hoặc đơn vị tùy tiện sau khi đã ghi lịch sử; converter phải biết nguồn và version schema.

---

## 6. Escaping: Phần bắt buộc khi giá trị chứa ký tự đặc biệt

LP là định dạng text có dấu phẩy, dấu cách và dấu = mang ý nghĩa phân tách. Nếu không escape, parser có thể hiểu sai ranh giới measurement/tag/field.

| Thành phần | Ký tự cần escape bằng backslash |
| --- | --- |
| Measurement | Dấu phẩy, dấu cách |
| Tag key | Dấu phẩy, dấu bằng, dấu cách |
| Tag value | Dấu phẩy, dấu bằng, dấu cách |
| Field key | Dấu phẩy, dấu bằng, dấu cách |
| String field value | Dấu nháy kép và backslash |
| Timestamp | Không đặt trong dấu nháy; chỉ số Unix theo precision |

Ví dụ nguồn:

~~~json
{
  "measurement": "room sensor",
  "tags": {"site": "floor 1, east", "device_id": "s=01"},
  "fields": {"status_text": "door says \"open\""}
}
~~~

LP:

~~~text
room\ sensor,device_id=s\=01,site=floor\ 1\,\ east status_text="door says \"open\""
~~~

**Không đặt dấu nháy quanh measurement/tag/key để thay cho escaping.** Trong LP, dấu nháy quanh tên có thể trở thành một phần tên. Chỉ string field value mới dùng dấu nháy kép theo cú pháp field.

### 6.1. Newline và dữ liệu văn bản nhiều dòng

Một dòng LP đại diện một point. Newline phân tách các point; không đưa newline thật vào tag value hoặc field value. Nếu ứng dụng có nội dung log nhiều dòng:

- Chuẩn hóa thành một dòng nếu việc thay newline bằng dấu cách không làm mất ngữ nghĩa.
- Encode nội dung thành JSON string/Base64 nếu thực sự cần lưu payload opaque.
- Tốt hơn, lưu nội dung log trong hệ thống log/object storage và chỉ ghi metric/event metadata cần phân tích vào InfluxDB.

Không serialize trực tiếp stack trace nhiều dòng thành field LP rồi kỳ vọng parser hiểu đó là một point.

### 6.2. Unicode

LP có thể chứa Unicode trong tên/giá trị nếu các ký tự phân tách được xử lý đúng. Nên chuẩn hóa encoding UTF-8 và quy tắc Unicode (ví dụ NFC) giữa các nguồn để tránh hai chuỗi hiển thị giống nhau nhưng có byte khác nhau. Đừng dùng tên tag/field tùy ý lấy từ dữ liệu người dùng.

### 6.3. Kiểm tra số dấu cách

Một dòng LP:

~~~text
sensor,device_id=s01 temperature_c=24.5 1704067200000000000
~~~

- Dấu cách thứ nhất phân cách measurement/tag set và field set.
- Dấu cách thứ hai phân cách field set và timestamp.
- Các fields cùng point phân cách bằng dấu phẩy, không phải dấu cách.
- Các tags cùng measurement phân cách bằng dấu phẩy, không phải dấu cách.

Lỗi chỉ cần một dấu cách sai có thể khiến parser hiểu một field là timestamp và trả lỗi bad timestamp.

---

## 7. Chọn parser Telegraf phù hợp

Telegraf chia pipeline thành **input parser → Telegraf metric → output serializer**. Parser chuyển JSON/CSV thành metric nội bộ; output InfluxDB serialize metric thành LP.

### 7.1. Chọn parser JSON

| Parser | Phù hợp | Hành vi đáng lưu ý |
| --- | --- | --- |
| json | JSON phẳng, schema đơn giản | Số thành float; string/boolean bị bỏ trừ khi khai báo tag_keys hoặc json_string_fields; object lồng được flatten |
| json_v2 | Cấu hình cần chọn path bằng GJSON | Chọn riêng field/tag, định kiểu từng field; có optional |
| xpath_json | JSON lồng và mảng, cấu hình mới | XPath 1.0, chọn từng phần tử array, điều khiển tag/field/timestamp và kiểu |

Tài liệu Telegraf hiện khuyến nghị **xpath_json cho cấu hình mới**, đặc biệt khi xử lý arrays; json vẫn phù hợp cho dữ liệu phẳng không cần kiểm soát kiểu chi tiết.

Ví dụ JSON phẳng bằng parser json:

~~~toml
[[inputs.file]]
  files = ["./sensor.json"]
  data_format = "json"
  json_name_key = "measurement"
  tag_keys = ["sensor_id", "site"]
  json_string_fields = ["firmware", "status"]
  json_time_key = "observed_at"
  json_time_format = "2006-01-02T15:04:05Z07:00"

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
~~~

Trong parser json, numeric fields mặc định thành float; string/boolean chỉ được giữ khi cấu hình tương ứng. Nếu cần integer chính xác cho counter hoặc chọn kiểu riêng từng trường, chuyển sang json_v2/xpath_json hoặc chuẩn hóa trước parser.

Ví dụ json_v2 với kiểu field rõ:

~~~toml
[[inputs.file]]
  files = ["./sensor.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "sensor_reading"

    [[inputs.file.json_v2.tag]]
      path = "sensor_id"
      rename = "device_id"

    [[inputs.file.json_v2.tag]]
      path = "site"

    [[inputs.file.json_v2.field]]
      path = "temperature_c"
      type = "float"

    [[inputs.file.json_v2.field]]
      path = "battery_pct"
      type = "int"
      optional = true
~~~

optional = true cho phép path không xuất hiện trong một số JSON mà không báo lỗi parser. Chỉ dùng khi field thực sự tùy chọn; nếu một field bắt buộc bất ngờ biến mất, nên để parser báo lỗi để phát hiện sớm schema drift.

### 7.2. Chọn parser CSV

CSV parser phù hợp với dữ liệu có header ổn định. Cần chỉ định rõ:

- Hàng header và tên cột.
- Cột measurement nếu file chứa nhiều loại metric.
- Cột tag; không tự coi tất cả chuỗi là tag.
- Cột timestamp và format/timezone.
- Giá trị rỗng cần bỏ qua hay báo lỗi.
- Kiểu cột và cách xử lý dòng lỗi.

Ví dụ cấu hình CSV ở mục 3.3 có thể được kiểm tra bằng telegraf --config telegraf.conf --test. Chế độ test giúp nhìn metric/LP parser tạo ra; để xác minh ghi tới database cần chạy output thật và đọc lại dữ liệu.

### 7.3. Serialize ra LP để kiểm tra trước khi ghi

Dùng outputs.file với data_format = "influx" để quan sát chính xác payload. Đây là bước hữu ích khi:

- Tag bị đưa nhầm vào field.
- Boolean hoặc integer bị đổi kiểu.
- Timestamp không đúng precision.
- Field string bị mất dấu nháy hoặc escape sai.
- Một dòng nguồn tạo ra nhiều metric hơn dự kiến.

Sau khi đầu ra đã đúng, thay outputs.file bằng output InfluxDB phù hợp với phiên bản đích hoặc cấu hình thêm output song song trong môi trường thử nghiệm.

---

## 8. Timestamp và precision trong quá trình chuyển đổi

Timestamp trong LP là Unix time; đơn vị không được thể hiện trực tiếp trong con số mà được quyết định bởi **precision của write API**.

| Nguồn | Ví dụ | Precision |
| --- | ---: | --- |
| Unix seconds | 1704067200 | s |
| Unix milliseconds | 1704067200000 | ms |
| Unix microseconds | 1704067200000000 | us |
| Unix nanoseconds | 1704067200000000000 | ns |
| RFC3339 | 2024-01-01T07:00:00+07:00 | Parse timezone rồi chuyển về Unix |

Cùng số 1704067200 nếu bị hiểu là nanoseconds sẽ nằm gần năm 1970, thay vì 2024. Vì vậy **không chỉ tạo con số timestamp; phải ghi rõ precision trong request**.

### 8.1. Precision theo write API

| Sản phẩm / endpoint | Precision seconds | Mặc định nếu bỏ precision |
| --- | --- | --- |
| InfluxDB 1.x POST /write | precision=s | Nanoseconds |
| InfluxDB 2.x POST /api/v2/write | precision=s | Nanoseconds |
| InfluxDB 3 Core native POST /api/v3/write_lp | precision=second | auto (tự đoán theo độ lớn) |
| InfluxDB 3 Core v1/v2 compatibility | Dùng ký hiệu precision của endpoint tương thích | Nanoseconds |

Trong native API v3, auto có thể đoán đơn vị từ độ lớn timestamp. Đây là tiện ích, không nên thay thế hợp đồng timestamp giữa các hệ thống. Để pipeline dễ kiểm toán, hãy gửi precision tường minh. Nếu dùng API v3 native, tên precision là second, millisecond, microsecond, nanosecond; API v1/v2 dùng ký hiệu như s, ms, us, ns.

### 8.2. Timestamp không có timezone

Chuỗi 2024-01-01 07:00:00 không đủ thông tin để biết đó là UTC hay giờ địa phương. Converter cần quy định timezone nguồn, ví dụ Asia/Ho_Chi_Minh, rồi đổi sang UTC. Không lấy timezone của máy chạy Telegraf làm mặc định ngầm cho dữ liệu có nguồn từ nhiều quốc gia.

### 8.3. Chọn precision đủ dùng

Dùng precision thô nhất nhưng vẫn giữ được thứ tự/độ phân giải cần thiết. Nếu cảm biến chỉ đo mỗi 10 giây, nanosecond thường không mang thêm thông tin; milliseconds hoặc seconds có thể đủ. Nhưng nếu nhiều event trong cùng giây cần phân biệt, không được cắt timestamp xuống giây.

Không dùng float để chuyển Unix nanoseconds vì số nguyên rất lớn có thể mất độ chính xác. Hãy giữ timestamp integer xuyên suốt.

---

## 9. Ghi batch LP theo đúng API của phiên bản

Sau khi converter tạo ra nhiều dòng, nối các dòng bằng newline thành request body. Mỗi dòng hợp lệ là một point. Không đưa header CSV, JSON braces hoặc dấu phẩy CSV vào payload LP.

Ví dụ file batch.lp:

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,temperature_c=24.5 1704067200000000000
sensor_reading,device_id=s02,site=hcm alarm=true,temperature_c=25.1 1704067200000000000
~~~

### 9.1. InfluxDB 1.x

~~~bash
curl --request POST \
  'http://localhost:8086/write?db=factory&rp=raw_30d&precision=ns' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

- db: database đích.
- rp: retention policy (có thể bỏ để dùng default).
- precision=ns: timestamp trong payload là nanoseconds.
- API write v1 thành công thường trả HTTP 204 No Content.

### 9.2. InfluxDB 2.x OSS / Cloud TSM

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns' \
  --header 'Authorization: Token YOUR_WRITE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

Thay host bằng URL Cloud khi dùng dịch vụ. Token cần quyền ghi bucket; giữ token trong secret manager/biến môi trường, không commit vào file cấu hình.

### 9.3. InfluxDB 3 Core native API

~~~bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=factory&precision=nanosecond&accept_partial=false' \
  --header 'Authorization: Bearer YOUR_DATABASE_TOKEN' \
  --header 'Content-Type: text/plain' \
  --data-binary @batch.lp
~~~

Native v3 dùng db và có thể tự phát hiện precision nếu để auto; ví dụ chủ động đặt nanosecond. accept_partial=false yêu cầu **toàn batch bị từ chối nếu có dòng lỗi**. Mặc định native v3 có thể chấp nhận các dòng hợp lệ và trả lỗi partial write cho các dòng bị từ chối; do đó không chỉ kiểm tra HTTP code mà còn đọc response body để biết dòng nào lỗi.

**Không thay host của ví dụ Core là đủ để dùng cho mọi sản phẩm InfluxDB 3.** Cloud Serverless, Dedicated và Clustered có API compatibility khác nhau; hãy chọn write endpoint và authentication theo đúng sản phẩm.

---

## 10. Kiểm tra chất lượng đầu ra trước khi gửi

Một converter tốt phải phát hiện lỗi **trước khi batch tới InfluxDB**. Dùng checklist sau cho từng record và batch:

| Kiểm tra | Điều kiện đạt | Lỗi cần ngăn |
| --- | --- | --- |
| Measurement/table | Tên hợp lệ, thuộc allowlist | Key động tạo vô hạn measurement |
| Tag keys | Tên ổn định, value là chuỗi, không rỗng | Tag null/empty, tag cardinality không kiểm soát |
| Field set | Ít nhất một field sau khi lọc null | Point rỗng |
| Field types | Kiểu thống nhất theo data contract | Integer/float/string lẫn nhau |
| String escaping | Quote/backslash đúng, không newline | LP parse error hoặc tách sai dòng |
| Numeric values | Không NaN/Infinity, đúng range/đơn vị | Field bị từ chối hoặc thống kê sai |
| Timestamp | Có nguồn, timezone và precision rõ | Dữ liệu rơi về 1970/tương lai |
| Duplicate input | Quy tắc dedup rõ | Retry làm ghi trùng không mong muốn |
| Batch | Có giới hạn số dòng/bytes và xử lý partial | Một lỗi không được phát hiện làm mất dòng |

### 10.1. Ví dụ các lỗi chuyển đổi

| Dữ liệu/LP sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| sensor,site=hcm temp=24.5, alarm=true | Dấu cách sau dấu phẩy có thể làm sai cú pháp | temp=24.5,alarm=true |
| sensor device_id=s01 temperature_c=24.5 | device_id thành field, không phải tag | sensor,device_id=s01 temperature_c=24.5 |
| sensor,site= temp=24.5 | Tag value rỗng | Bỏ tag hoặc từ chối record |
| sensor temp_c="24.5" | Số bị ghi thành string | temp_c=24.5 |
| sensor alarm="false" | Boolean bị ghi thành string | alarm=false |
| sensor count=10 | Mặc định float | count=10i nếu hợp đồng là integer |
| sensor temp=NaN | Giá trị không hữu hạn | Loại và ghi nhận lỗi |
| sensor text="line 1 + newline + line 2" | Newline phá ranh giới point | Chuẩn hóa hoặc encode payload |
| sensor temp=24.5 "1704067200" | Timestamp bị quote | sensor temp=24.5 1704067200 và precision đúng |

### 10.2. Duplicate record và retry phụ thuộc phiên bản

Nếu converter gửi lại cùng measurement/table, tag set và timestamp:

- **InfluxDB 1.x/2.x TSM:** point trùng được hợp nhất field set; field key trùng có thể nhận giá trị từ lần ghi sau.
- **InfluxDB 3 Core:** không bảo đảm lần ghi cuối thắng khi field trùng; hai lần ghi duplicate có thể cho kết quả không xác định.

Vì vậy converter không nên dựa vào duplicate write để cập nhật trạng thái mới. Nếu hai event cần lưu riêng, phải có timestamp riêng hoặc mô hình append-only thích hợp. Đối với retry, giữ nguyên dữ liệu gốc và có cơ chế theo dõi batch/record ID ở tầng ứng dụng.

### 10.3. Batch và partial write

- Chia batch theo giới hạn bytes/dòng phù hợp, không gom file không giới hạn vào một request.
- Giữ ánh xạ từ dòng LP về record nguồn (ví dụ batch ID và record index) để điều tra lỗi.
- Với native v3, cân nhắc accept_partial=false nếu nghiệp vụ yêu cầu tất cả dòng trong batch cùng được chấp nhận hoặc cùng bị từ chối; nếu cho phép partial, phải phân tích response và retry **chỉ các dòng lỗi**.
- Không retry mù toàn batch khi một phần đã ghi thành công, đặc biệt nếu duplicate semantics của sản phẩm không bảo đảm last-write-wins.

---

## 11. Thực hành tổng hợp: Từ JSON và CSV tới cùng một schema

Mục tiêu là hai nguồn khác nhau tạo ra cùng measurement/tag/field/time contract.

### 11.1. Nguồn JSON

~~~json
{
  "sensor_id": "s01",
  "site": "hcm",
  "observed_at": "2024-01-01T00:00:00Z",
  "temp_c": 24.5,
  "humidity_pct": 61.2,
  "battery_pct": 93,
  "alarm": false
}
~~~

### 11.2. Nguồn CSV

~~~csv
measurement,time,device_id,site,temp_c,humidity_pct,battery_pct,alarm
sensor_reading,2024-01-01T00:00:00Z,s01,hcm,24.5,61.2,93,false
~~~

### 11.3. Hợp đồng chung

| Đích | Giá trị |
| --- | --- |
| Measurement | sensor_reading |
| Tags | device_id=s01, site=hcm |
| Fields | temp_c=24.5, humidity_pct=61.2, battery_pct=93i, alarm=false |
| Timestamp | 1704067200000000000 ns |

Cả JSON và CSV phải tạo ra cùng một dòng LP (thứ tự key có thể được chuẩn hóa khác nhau):

~~~text
sensor_reading,device_id=s01,site=hcm alarm=false,battery_pct=93i,humidity_pct=61.2,temp_c=24.5 1704067200000000000
~~~

**Tiêu chí kiểm tra:**

1. Cùng một phép đo từ hai nguồn cho ra cùng measurement, tag set, field names/types và timestamp.
2. Một nguồn thiếu humidity_pct thì chỉ bỏ field đó; không tự ghi zero.
3. battery_pct luôn theo kiểu integer đã chọn, không có nguồn nào gửi float tùy tiện.
4. Timestamp có timezone và precision đúng.
5. Khi một record lỗi, converter ghi log record nguồn và lý do; không âm thầm đổi giá trị để request được chấp nhận.

---

## 12. Quy trình đưa converter vào vận hành

1. **Lấy mẫu dữ liệu nguồn:** thu thập JSON/CSV/app records từ nhiều thiết bị và firmware, bao gồm trường hợp thiếu/null/sai kiểu.
2. **Viết mapping contract:** measurement, tag keys, field keys, kiểu, đơn vị, timestamp và cách xử lý missing.
3. **Tạo fixture kiểm thử:** mỗi loại nguồn có record chuẩn, record thiếu trường, Unicode, dấu cách/dấu phẩy, số âm, zero, boolean và timestamp lệch timezone.
4. **Serialize thành LP:** lưu output mẫu, đọc bằng parser/Telegraf test, kiểm tra từng dòng.
5. **Kiểm thử API đích:** chọn endpoint/precision theo InfluxDB 1.x, 2.x hay 3.x; xác nhận token và database/bucket.
6. **Đối chiếu end-to-end:** ghi một batch nhỏ, đọc lại theo time range, kiểm tra tag/field/type/time.
7. **Triển khai theo pha:** tăng số nguồn, quan sát parse errors, write errors, partial writes, timestamp drift và số lượng point.
8. **Version mapping:** khi đổi tên field/đơn vị hoặc cách flatten JSON, tạo version contract và migration có kiểm soát; không âm thầm thay nghĩa field cũ.

### 12.1. Khi nào dùng Telegraf, khi nào dùng converter trong ứng dụng?

| Trường hợp | Lựa chọn phù hợp |
| --- | --- |
| File JSON/CSV hoặc plugin input Telegraf đã hỗ trợ | Telegraf parser |
| MQTT/HTTP payload có schema ổn định, cần gom metrics tập trung | Telegraf với JSON parser phù hợp |
| Logic nghiệp vụ cần join record, tra đơn vị, validate theo registry thiết bị | Converter trong ứng dụng/service |
| Payload array/nested phức tạp, cần chọn nhiều node | xpath_json hoặc parser chuyên dụng |
| Ứng dụng đã dùng SDK InfluxDB | SDK point builder, để SDK serialize |
| Cần giữ nguyên payload lớn để điều tra | Lưu payload ở log/object storage; InfluxDB nhận các metrics cần phân tích |

Không nhất thiết tự viết serializer nếu Telegraf hoặc SDK đã đáp ứng. Tự tạo LP hữu ích khi cần tích hợp batch, kiểm soát schema, hoặc chuẩn hóa dữ liệu từ nhiều nguồn trong một dịch vụ trung gian.

---

## 13. Checklist nhanh cho mỗi dòng Line Protocol

- [ ] Một measurement/table đúng loại dữ liệu.
- [ ] Tags chỉ chứa chiều định danh/lọc có kiểm soát; tag values là chuỗi không rỗng.
- [ ] Fields là các giá trị đo/trạng thái; có ít nhất một field.
- [ ] JSON null/CSV empty được xử lý theo hợp đồng, không nhầm với zero/false.
- [ ] Số nguyên có hậu tố i; float không có hậu tố; boolean không quote; string dùng quote.
- [ ] Tên measurement/tag/field và giá trị string được escape đúng vị trí.
- [ ] Không có newline thực trong một point.
- [ ] Timestamp dùng event time, timezone rõ và precision khớp API.
- [ ] Không biến dynamic key/ID thành measurement/field/tag tùy ý.
- [ ] Batch có kiểm soát kích thước, theo dõi lỗi từng record và partial write.
- [ ] Đã kiểm tra output LP trước khi đưa vào production.

**Ghi nhớ:** Chuyển JSON, CSV hay record ứng dụng sang LP là quá trình **chuẩn hóa ngữ nghĩa**, không chỉ đổi dấu ngoặc thành dấu phẩy. Mapping đúng phải bảo toàn nguồn đo, kiểu, đơn vị, giá trị thiếu và thời điểm quan sát. Khi nhiều hệ thống cùng phát ra một schema ổn định, InfluxDB mới có thể lưu và phân tích metrics/sensor/event một cách nhất quán.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — cú pháp LP, kiểu field, escaping và timestamp.
2. [InfluxDB 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — kiểu dữ liệu, ký tự đặc biệt, duplicate points.
3. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table, tag/field, duplicate write và khác biệt với TSM.
4. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — endpoint v3, precision, partial write và API tương thích.
5. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — batching và tối ưu đường ghi.
6. [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — lựa chọn parser, mapping tags/fields và timestamp.
7. [Telegraf — JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/) — JSON phẳng, tag_keys, json_string_fields, time key.
8. [Telegraf — JSON v2 input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/) — GJSON path, kiểu field và optional path.
9. [Telegraf — XPath JSON input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/) — JSON lồng, arrays và kiểm soát kiểu.
10. [Telegraf — CSV input format](https://docs.influxdata.com/telegraf/v1/data_formats/input/csv/) — header, tag columns, measurement column, timestamp và skip values.
11. [Telegraf — Data formats](https://docs.influxdata.com/telegraf/v1/data_formats/) — parser đầu vào và serializer đầu ra.
12. [Telegraf — Parse incoming data examples](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — ví dụ chuyển JSON/CSV thành metric và LP.
