# Xây dựng luồng cảm biến: thiết bị giả lập, schema và Line Protocol

## 1. Mục tiêu và kiến trúc thực hành

Bài thực hành dựng một luồng dữ liệu cảm biến hoàn chỉnh: tạo thiết bị giả lập, xác định schema, sinh Line Protocol, gửi batch tới InfluxDB, đọc lại dữ liệu và tùy chọn để Telegraf thu thập định kỳ. Cùng một payload được dùng để so sánh endpoint ghi của InfluxDB 1.x, 2.x và 3.x.

```mermaid
flowchart LR
    A["Thiết bị cảm biến giả lập"] --> B["Schema: tag + field + timestamp"]
    B --> C["Line Protocol"]
    C --> D["Batch sensor.lp"]
    D --> E["HTTP write API"]
    E --> F["InfluxDB"]
    F --> G["Query xác minh"]
    C -. "stdout định kỳ" .-> H["Telegraf inputs.exec"]
    H --> I["Telegraf output"]
    I --> F
```

Sau bài này, người học có thể:

- Chọn tag, field và timestamp phù hợp với một cảm biến.
- Sinh dữ liệu mô phỏng có kiểu dữ liệu và timestamp rõ ràng.
- Đọc, kiểm tra và tạo Line Protocol đúng cú pháp.
- Ghi cùng một batch qua API tương ứng với từng thế hệ InfluxDB.
- Xác minh dữ liệu bằng InfluxQL, Flux hoặc SQL.
- Dùng Telegraf để chạy simulator theo chu kỳ và chuyển output thành metrics.

Trong lab, dùng một measurement/table tên `sensor_reading`. Phần ghi trực tiếp bằng HTTP là luồng chính; Telegraf là phương án thay thế để tự động hóa thu thập. Không chạy cả hai luồng cùng lúc trên cùng timestamp/tag set nếu chưa chủ động xử lý duplicate.

## 2. Chuẩn bị môi trường và đích ghi

### 2.1. Chọn đúng thế hệ trước khi cấu hình

| Thế hệ | Container dữ liệu | API ghi Line Protocol | Cơ chế xác thực thường dùng |
|---|---|---|---|
| InfluxDB OSS 1.x | Database + retention policy | `POST /write?db=...` | Basic auth nếu bật authentication |
| InfluxDB OSS/Cloud 2.x | Organization + bucket | `POST /api/v2/write?org=...&bucket=...` | Token trong header `Authorization: Token ...` |
| InfluxDB 3 Core/Enterprise | Database | `POST /api/v3/write_lp?db=...` | Bearer database token |

Các ví dụ dưới đây giả định server chạy local. Thay host, port, TLS, tên database/bucket, organization và token bằng giá trị của môi trường lab. Không đặt token thật trực tiếp trong script simulator hoặc Git.

### 2.2. Tạo nơi lưu dữ liệu

Chọn đúng một nhánh tương ứng với server đang chạy.

**InfluxDB 1.x**

```sql
CREATE DATABASE telemetry;

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
DEFAULT;
```

Nếu database và retention policy đã tồn tại, kiểm tra bằng `SHOW DATABASES` và `SHOW RETENTION POLICIES ON "telemetry"` thay vì tạo lại.

**InfluxDB 2.x**

```bash
influx bucket create \
  --name telemetry \
  --org operations \
  --retention 30d

influx org list
influx bucket list --org operations
```

**InfluxDB 3 Core/Enterprise**

```bash
influxdb3 create database \
  --retention-period 30d \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry
```

InfluxDB 3 Core đặt retention ở database; Enterprise có thể bổ sung table retention. Trong lab này, giữ cấu hình đơn giản ở cấp database. Đảm bảo database token có quyền ghi vào `telemetry`.

## 3. Thiết kế schema cho cảm biến

### 3.1. Mô hình dữ liệu

Một thiết bị gửi một mẫu đo mỗi 10 giây. Mỗi point gồm:

| Thành phần | Tên | Ví dụ | Lý do |
|---|---|---|---|
| Measurement/table | `sensor_reading` | `sensor_reading` | Nhóm các mẫu đo có cùng cấu trúc |
| Tag | `device_id` | `TH-014` | Nhận diện thiết bị, thường dùng để filter |
| Tag | `sensor_model` | `thermo-v2` | Phân nhóm theo model, số giá trị tương đối ổn định |
| Tag | `site` | `plant-a` | Phân tích theo vị trí lắp đặt |
| Field float | `temperature_c` | `23.45` | Nhiệt độ theo Celsius |
| Field float | `humidity_pct` | `61.2` | Độ ẩm theo phần trăm |
| Field integer | `battery_mv` | `3610i` | Điện áp pin, millivolt |
| Field boolean | `alarm` | `false` | Trạng thái cảnh báo |
| Field string | `status` | `"ok"` | Trạng thái đọc được của thiết bị |
| Field integer | `sequence` | `1042i` | Số thứ tự mẫu trong thiết bị |
| Timestamp | Unix epoch ns | `1760000000123456789` | Thời điểm thiết bị lấy mẫu |

Tag là metadata nhận diện và lọc/group; field là giá trị đo hoặc thuộc tính biến thiên. Không đưa `sequence`, UUID của từng lần gửi, request ID hoặc giá trị đo vào tag chỉ để “cho đủ khóa”. Trên TSM, tag cardinality cao có thể làm index tốn bộ nhớ; ở InfluxDB 3, tag set tham gia primary key nên cần giữ số tag hợp lý.

### 3.2. Quy ước schema cần giữ nhất quán

- Tên measurement/table và key phân biệt chữ hoa, chữ thường; chọn một kiểu đặt tên và giữ nguyên.
- `device_id`, `sensor_model`, `site` là tag; các phép đo là field.
- `battery_mv` và `sequence` là integer nên phải có hậu tố `i` trong Line Protocol.
- `alarm` là boolean, không đặt trong dấu nháy.
- `status` là string nên đặt trong dấu nháy kép.
- Timestamp biểu diễn thời điểm quan sát (event time), không phải thời điểm server nhận request.
- Mỗi point phải có ít nhất một field. Tag value rỗng nên được bỏ khỏi tag set thay vì ghi `key=`.

Nếu thiết bị có thể phát hai mẫu độc lập cùng `device_id`, cùng tag set và cùng timestamp, hãy xác định cách phân biệt trước khi ghi. Với InfluxDB 1.x/2.x, point identity là measurement + tag set + timestamp; với InfluxDB 3, table + tag set + timestamp là primary key của row. Field `sequence` không làm thay đổi identity. Trong lab, simulator tạo timestamp khác nhau cho mỗi mẫu của từng thiết bị.

## 4. Hiểu cú pháp Line Protocol

Line Protocol là định dạng văn bản theo từng dòng:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
```

Ví dụ hoàn chỉnh:

```text
sensor_reading,device_id=TH-014,sensor_model=thermo-v2,site=plant-a temperature_c=23.45,humidity_pct=61.2,battery_mv=3610i,alarm=false,sequence=1042i,status="ok" 1760000000123456789
```

Một dòng có ba vùng, được ngăn cách bởi hai dấu cách chưa escape:

1. Measurement và tag set.
2. Field set.
3. Timestamp (tùy chọn).

Không chèn khoảng trắng tùy ý vào trong tag set hoặc field set. Mỗi dòng là một point; nhiều dòng được ngăn bằng newline `\n`. Nếu không gửi timestamp, server gán thời gian nhận theo đồng hồ của server, làm mất event time của thiết bị. Với dữ liệu cảm biến, nên gửi timestamp rõ ràng.

### 4.1. Quy tắc kiểu dữ liệu

| Giá trị | Line Protocol | Kiểu được ghi |
|---|---|---|
| Số thực | `temperature_c=23.45` | Float 64-bit |
| Số nguyên có dấu | `battery_mv=3610i` | Integer 64-bit |
| Số nguyên không dấu | `counter=3610u` | Unsigned integer 64-bit trên phiên bản hỗ trợ |
| Boolean | `alarm=false` | Boolean |
| Chuỗi | `status="ok"` | String |
| Timestamp | `1760000000123456789` | Unix nanoseconds nếu API được đặt precision ns |

Số không có hậu tố thường được diễn giải là float. `3610` và `3610i` không giống nhau về kiểu. Tương tự, `alarm=false` là boolean còn `alarm="false"` là string. Không thay đổi kiểu của một field tùy ý giữa các batch; InfluxDB 1.x/2.x TSM có thể báo field type conflict trong cùng shard, còn schema cột của InfluxDB 3 cần kiểu nhất quán.

### 4.2. Escape ký tự đặc biệt

Trong measurement/table, escape dấu phẩy và dấu cách. Trong tag key, tag value và field key, escape dấu phẩy, dấu bằng và dấu cách. Trong string field value, escape dấu nháy kép và dấu gạch chéo ngược. Line Protocol không hỗ trợ newline bên trong tag hoặc field value.

Ví dụ tag value chứa dấu phẩy:

```text
sensor_reading,device_id=TH-014,site=plant\,north temperature_c=23.45 1760000000123456789
```

Ví dụ string field chứa dấu nháy:

```text
sensor_event,device_id=TH-014 message="sensor reported \"high temperature\"" 1760000000123456789
```

Nên tránh đưa dữ liệu tự do chưa được escape vào Line Protocol. Hãy chuẩn hóa và escape từng thành phần trước khi ghép dòng; không dùng phép nối chuỗi trực tiếp với payload không tin cậy.

### 4.3. Timestamp và precision

Timestamp trong Line Protocol là số nguyên Unix time. Các API v1/v2 mặc định hiểu timestamp là nanosecond nếu không khai báo precision; API v3 hỗ trợ `auto` nhưng trong lab vẫn chỉ định precision rõ ràng để tránh suy đoán.

| Đơn vị timestamp trong file | Giá trị ví dụ | Precision API |
|---|---:|---|
| Giây | `1760000000` | v1/v2: `s`; v3: `second` |
| Millisecond | `1760000000000` | v1/v2: `ms`; v3: `millisecond` |
| Microsecond | `1760000000000000` | v1: `u` hoặc `µ`; v2: `us`; v3: `microsecond` |
| Nanosecond | `1760000000000000000` | v1/v2: `ns`; v3: `nanosecond` |

Không khai báo `precision=ns` cho timestamp tính bằng giây. Sai precision làm điểm dữ liệu rơi vào mốc thời gian cách xa hàng nghìn hoặc hàng triệu lần. Đồng bộ đồng hồ của thiết bị và máy chủ bằng NTP; nếu thiết bị có clock lệch, hãy ghi nhận độ lệch thay vì âm thầm thay event time.

## 5. Tạo thiết bị cảm biến giả lập

Script dưới đây chỉ dùng Python standard library. Nó tạo ba thiết bị ở hai site, mỗi thiết bị phát sáu mẫu, cách nhau 10 giây. Dữ liệu được sinh trong một khoảng thời gian kết thúc gần thời điểm chạy script, để query `range(start: -1h)` hoặc `time >= now() - INTERVAL '1 hour'` có thể đọc được.

Lưu nội dung thành `sensor_simulator.py`:

```python
import argparse
import math
import sys
import time


DEVICES = [
    ("TH-014", "plant-a", "thermo-v2"),
    ("TH-015", "plant-a", "thermo-v2"),
    ("TH-021", "plant-b", "thermo-v3"),
]


def escape_tag(value):
    """Escape backslash, comma, equals sign and space in tag components."""
    value = str(value)
    return (
        value.replace("\\", "\\\\")
        .replace(",", "\\,")
        .replace("=", "\\=")
        .replace(" ", "\\ ")
    )


def quote_string(value):
    """Encode a Line Protocol string field; newline is not allowed."""
    value = str(value).replace("\r", " ").replace("\n", " ")
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + value + '"'


def make_line(device, sample_index, device_index, timestamp_ns):
    device_id, site, model = device
    tags = {
        "device_id": device_id,
        "sensor_model": model,
        "site": site,
    }
    tag_set = ",".join(
        f"{escape_tag(key)}={escape_tag(value)}"
        for key, value in sorted(tags.items())
    )

    temperature = 22.0 + device_index * 0.7 + 0.5 * math.sin(sample_index / 2)
    humidity = 55.0 + 3.0 * math.cos(sample_index / 3 + device_index)
    battery_mv = 3700 - sample_index * 2 - device_index * 7
    alarm = temperature >= 23.5
    status = "alarm" if alarm else "ok"
    sequence = device_index * 1000 + sample_index + 1

    fields = (
        f"temperature_c={temperature:.2f},"
        f"humidity_pct={humidity:.2f},"
        f"battery_mv={battery_mv}i,"
        f"alarm={str(alarm).lower()},"
        f"sequence={sequence}i,"
        f"status={quote_string(status)}"
    )
    return f"sensor_reading,{tag_set} {fields} {timestamp_ns}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=6)
    parser.add_argument("--interval-seconds", type=int, default=10)
    parser.add_argument("--output", default="-", help="Output file, or - for stdout")
    args = parser.parse_args()

    if args.samples < 1 or args.interval_seconds < 1:
        parser.error("--samples and --interval-seconds must be positive")

    interval_ns = args.interval_seconds * 1_000_000_000
    first_timestamp_ns = time.time_ns() - (args.samples - 1) * interval_ns
    lines = []

    for sample_index in range(args.samples):
        timestamp_ns = first_timestamp_ns + sample_index * interval_ns
        for device_index, device in enumerate(DEVICES):
            lines.append(
                make_line(device, sample_index, device_index, timestamp_ns)
            )

    payload = "\n".join(lines) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        with open(args.output, "w", encoding="utf-8", newline="\n") as output_file:
            output_file.write(payload)


if __name__ == "__main__":
    main()
```

Chạy simulator và lưu batch Line Protocol:

```bash
python sensor_simulator.py --samples 6 --interval-seconds 10 --output sensor.lp
```

File `sensor.lp` có 18 dòng (3 thiết bị × 6 mẫu). Mở một vài dòng đầu để kiểm tra:

```bash
head -n 5 sensor.lp
```

Trên PowerShell có thể dùng `Get-Content -TotalCount 5 sensor.lp`. Kiểm tra:

- Mỗi dòng bắt đầu bằng `sensor_reading`.
- Tag được sắp xếp theo key: `device_id`, `sensor_model`, `site`.
- `battery_mv` và `sequence` có hậu tố `i`.
- `alarm` là boolean không có dấu nháy.
- `status` là string có dấu nháy kép.
- Timestamp là số nguyên nanosecond, không có dấu nháy.

## 6. Gửi batch Line Protocol tới InfluxDB

Chọn đúng một endpoint. Các lệnh nhiều dòng dưới đây dùng cú pháp Bash/Git Bash. Trên Windows PowerShell, gọi `curl.exe` để tránh alias `curl` của PowerShell 5.1 và viết lệnh trên một dòng hoặc thay dấu nối dòng `\\` bằng backtick PowerShell.

### 6.1. InfluxDB 1.x

Endpoint v1-compatible là `/write`. `db` là bắt buộc; `rp` có thể chỉ rõ retention policy. Nếu authentication bật, dùng Basic authentication:

```bash
curl --fail --request POST \
  "http://localhost:8086/write?db=telemetry&rp=raw_30d&precision=ns" \
  --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

Nếu authentication không bật, bỏ tùy chọn `--user`. Xác nhận RP `raw_30d` tồn tại; nếu không dùng RP riêng, bỏ `rp=raw_30d` và để server dùng RP mặc định.

### 6.2. InfluxDB 2.x

Endpoint `/api/v2/write` cần organization, bucket và precision. Token phải có quyền ghi vào bucket đích:

```bash
curl --fail --request POST \
  "http://localhost:8086/api/v2/write?org=operations&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

Nếu organization hoặc bucket sai, request có thể bị từ chối hoặc ghi vào một đích khác khi cấu hình được thay đổi. Hãy xác minh lại bằng query trên đúng organization và bucket.

### 6.3. InfluxDB 3 Core/Enterprise

Endpoint v3-native là `/api/v3/write_lp`. Dùng tên precision đầy đủ; đặt `accept_partial=false` trong lab để request không được coi là thành công một phần:

```bash
curl --fail --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @sensor.lp
```

Nếu dùng `precision=auto`, Core suy luận đơn vị dựa trên độ lớn timestamp. Cơ chế này tiện cho dữ liệu không đồng nhất nhưng có thể đoán sai khi timestamp nằm gần ngưỡng; lab chọn `nanosecond` tường minh để dễ kiểm tra. API v3 cũng hỗ trợ `second`, `millisecond` và `microsecond`.

### 6.4. Đọc kết quả HTTP

Không chỉ nhìn việc `curl` không in body rồi kết luận ghi thành công. Kiểm tra exit code và HTTP status:

- HTTP 2xx: request được chấp nhận; vẫn cần query xác minh số điểm.
- HTTP 400/422: thường là cú pháp Line Protocol, kiểu dữ liệu hoặc batch có điểm không hợp lệ.
- HTTP 401/403: token, username/password hoặc quyền truy cập không phù hợp.
- HTTP 404: sai endpoint, database, bucket hoặc route theo phiên bản.
- HTTP 5xx: kiểm tra server log, WAL/storage và trạng thái dịch vụ trước khi retry.

Khi retry, dùng lại cùng payload và timestamp chỉ khi đã hiểu duplicate semantics. Với TSM 1.x/2.x, point cùng measurement + tag set + timestamp sẽ hợp nhất field set; field trùng tên được giá trị mới ghi đè. Với InfluxDB 3, không dựa vào duplicate write để điều khiển giá trị nào thắng khi field xung đột. Simulator tạo timestamp mới ở mỗi lần chạy để tránh vô tình kiểm thử bằng duplicate.

## 7. Xác minh dữ liệu đã được ghi

### 7.1. InfluxDB 1.x bằng InfluxQL

```sql
USE telemetry;

SELECT
  temperature_c,
  humidity_pct,
  battery_mv,
  alarm,
  status
FROM sensor_reading
WHERE time > now() - 30m
  AND device_id = 'TH-014'
ORDER BY time DESC
LIMIT 20;
```

Nếu query không trả dòng, kiểm tra database/RP, time range và tag `device_id`. Có thể dùng `SHOW MEASUREMENTS` và `SHOW TAG KEYS FROM sensor_reading` để kiểm tra cấu trúc đã xuất hiện.

### 7.2. InfluxDB 2.x bằng Flux

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r.device_id == "TH-014"
  )
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 20)
```

Để xem các thiết bị đã phát dữ liệu:

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "sensor_reading")
  |> keep(columns: ["_time", "device_id", "site", "_field", "_value"])
  |> group(columns: ["device_id", "site"])
  |> last()
```

### 7.3. InfluxDB 3 bằng SQL

```sql
SELECT
  time,
  device_id,
  site,
  temperature_c,
  humidity_pct,
  battery_mv,
  alarm,
  status
FROM sensor_reading
WHERE time >= now() - INTERVAL '30 minutes'
  AND device_id = 'TH-014'
ORDER BY time DESC
LIMIT 20;
```

Trong SQL của InfluxDB 3, table tương đương measurement ở các thế hệ trước. Xác minh tên cột thời gian và kiểu dữ liệu qua schema thực tế nếu database được tạo với explicit schema hoặc có dữ liệu từ nguồn khác.

### 7.4. Đối soát số lượng và phạm vi

Simulator mặc định tạo 18 point. Nếu gửi một lần vào bucket/database trống, kiểm tra:

- Có đủ ba `device_id`: `TH-014`, `TH-015`, `TH-021`.
- Có hai `site`: `plant-a`, `plant-b`.
- Mỗi thiết bị có sáu timestamp khác nhau.
- `temperature_c`, `humidity_pct`, `battery_mv`, `alarm`, `sequence`, `status` có đúng kiểu.
- Min/max timestamp nằm trong khoảng thời gian simulator vừa chạy.

Đừng chỉ dựa vào một query trả về một dòng để kết luận toàn bộ batch hợp lệ. Kiểm tra cả thiết bị, khoảng thời gian, field và kiểu dữ liệu.

## 8. Tích hợp Telegraf để thu thập định kỳ

Telegraf `inputs.exec` chạy lệnh theo interval và parse output bằng data format đã chọn. Vì simulator đã in Line Protocol ra stdout, plugin có thể đọc trực tiếp mà không cần chuyển đổi JSON.

Ví dụ cấu hình cho Telegraf v1 ghi vào InfluxDB 2.x:

```toml
[agent]
  interval = "30s"
  round_interval = false

[[inputs.exec]]
  commands = [
    "python3 /opt/sensor/sensor_simulator.py --samples 3 --interval-seconds 10"
  ]
  timeout = "5s"
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
```

Telegraf thay biến môi trường trong TOML bằng cú pháp `${INFLUX_TOKEN}`. Đặt biến này trong môi trường của tiến trình Telegraf trước khi khởi động; với token production, ưu tiên Telegraf secret store thay vì ghi token dạng rõ vào file.

Đặt biến môi trường `INFLUX_TOKEN` cho tiến trình Telegraf thông qua secret manager hoặc service environment. Không commit token vào file cấu hình. Đảm bảo user chạy service Telegraf có quyền thực thi Python và đọc file simulator. Trên Windows, thay lệnh bằng đường dẫn Python và script phù hợp, ví dụ `python C:\\sensor\\sensor_simulator.py --samples 3 --interval-seconds 10`.

`inputs.exec` chạy script mỗi 30 giây; mỗi lần script sinh 3 mẫu cho ba thiết bị. Nếu cần chạy chương trình liên tục và gửi metrics khi nhận tín hiệu, cân nhắc `inputs.execd`; plugin này giữ process chạy dài hạn. Không dùng `inputs.exec` để khởi chạy một tiến trình vô hạn vì Telegraf chờ command kết thúc trong timeout.

Đối với InfluxDB 1.x, dùng output plugin tương ứng `outputs.influxdb` và cấu hình database/RP. Với InfluxDB 3, có thể dùng endpoint tương thích v1/v2 hoặc output plugin hỗ trợ đúng API của bản Telegraf đang triển khai; xác minh tài liệu plugin và server version trước khi triển khai production. Không giả định một cấu hình output v2 sẽ tự động đúng cho mọi edition/phiên bản v3.

Chỉ chọn một đường ghi trong cùng lab:

- HTTP trực tiếp: phù hợp để học cú pháp Line Protocol và kiểm tra API.
- Telegraf: phù hợp để mô phỏng một agent thu thập chạy định kỳ.

Chạy đồng thời cả hai có thể tạo point trùng hoặc tăng gấp đôi tốc độ ingest nếu chúng dùng chung timestamp và tag set.

## 9. Kiểm tra lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và sửa |
|---|---|---|
| HTTP 400, parse error | Thiếu dấu cách phân tách, dấu phẩy/dấu bằng chưa escape, string chưa đóng quote | Kiểm tra từng dòng Line Protocol; giữ đúng ba vùng measurement/tag, fields, timestamp |
| Field type conflict | Cùng field có lúc là float, lúc integer/string/boolean | Chốt schema; sửa simulator và tạo field mới hoặc chuyển dữ liệu có kiểm soát |
| Dữ liệu nằm sai năm | Gửi timestamp giây nhưng khai báo ns hoặc ngược lại | Kiểm tra precision ở URL và đơn vị timestamp |
| Query không thấy dữ liệu vừa ghi | Sai org/bucket/database, time range hoặc tag filter | Query trực tiếp, mở rộng time range, bỏ filter tag để khoanh vùng |
| Có measurement nhưng thiếu field | Batch bị partial/rejected hoặc script không phát field | Kiểm tra HTTP response và so sánh từng dòng |
| Telegraf không có metric | Service user không chạy được script, timeout hoặc sai interpreter | Xem Telegraf log, chạy script bằng đúng service account, kiểm tra timeout |
| Telegraf ghi lặp | Cả HTTP và Telegraf cùng phát một batch hoặc script dùng timestamp cố định | Chọn một đường ghi và tạo timestamp mới cho mỗi lần chạy |
| Tag cardinality tăng bất thường | Dùng sequence, UUID hoặc timestamp làm tag | Chuyển giá trị biến thiên theo từng point thành field nếu không cần tham gia filter/identity |
| String field bị query như boolean | Ghi `alarm="false"` thay vì `alarm=false` | Bỏ dấu nháy cho boolean |
| Integer bị query như float | Bỏ hậu tố `i` | Ghi integer với hậu tố `i` |

## 10. Bài tập mở rộng

1. Thêm một thiết bị mới ở `plant-c` và xác nhận nó xuất hiện trong query group theo `site`.
2. Thêm field `pressure_kpa` kiểu float nhưng giữ nguyên tag set và measurement/table.
3. Thêm một tag có tập giá trị nhỏ như `floor`; so sánh khả năng filter theo tag với việc lưu nó thành field.
4. Thử đưa `sequence` thành tag trong môi trường thử, quan sát số series ở TSM và giải thích vì sao không nên làm như vậy trong hệ thống ghi liên tục.
5. Chuyển timestamp simulator sang millisecond và đổi precision API cho đúng; xác nhận thời gian query không bị lệch.
6. Cố ý gửi `battery_mv` một lần dưới dạng float và một lần dưới dạng integer trong database thử; ghi lại phản hồi theo phiên bản.
7. Chạy Telegraf 30 giây một lần, tắt agent rồi bật lại; xác minh khoảng trống và thời gian bắt đầu có dữ liệu trở lại.

## 11. Tiêu chí hoàn thành lab

- [ ] Đã chọn đúng phiên bản InfluxDB và tạo database/bucket/retention policy tương ứng.
- [ ] Đã xác định schema `sensor_reading` gồm tag, field và timestamp.
- [ ] Đã chạy simulator và sinh được 18 dòng Line Protocol.
- [ ] Đã kiểm tra escape, kiểu số, boolean, string và timestamp.
- [ ] Đã ghi thành công qua đúng endpoint của server đang dùng.
- [ ] Đã query lại dữ liệu bằng ngôn ngữ phù hợp với phiên bản.
- [ ] Đã đối soát đủ ba thiết bị, hai site và sáu mẫu mỗi thiết bị.
- [ ] Đã thử Telegraf `inputs.exec` hoặc giải thích được luồng HTTP trực tiếp.
- [ ] Đã xác định cách xử lý duplicate và tránh ghi hai lần ngoài ý muốn.

## 12. Ghi nhớ

- Line Protocol có thứ tự và whitespace có ý nghĩa: measurement/tag set, field set, timestamp.
- Tag là metadata lọc/group; field là dữ liệu đo. Đừng đưa giá trị thay đổi theo từng điểm vào tag nếu không cần.
- Integer cần hậu tố `i`; unsigned integer dùng `u` trên phiên bản hỗ trợ; string field phải có dấu nháy kép; boolean không có dấu nháy.
- Timestamp phải có đơn vị rõ ràng. API v1/v2 mặc định ns; API v3 có auto detection nhưng nên khai báo precision tường minh trong pipeline kiểm soát.
- InfluxDB 1.x/2.x dùng measurement, InfluxDB 3 gọi cấu trúc tương ứng là table.
- Telegraf `inputs.exec` chạy command theo interval và parse stdout; command cần kết thúc trong timeout. Dùng `inputs.execd` cho chương trình chạy dài hạn.
- Luôn xác minh sau write bằng query và đối soát; HTTP 2xx chưa thay thế kiểm tra nội dung dữ liệu.

## 13. Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — cú pháp, kiểu dữ liệu, escape và timestamp.
2. [InfluxDB 1 OSS — Write data using the HTTP API](https://docs.influxdata.com/influxdb/v1/api/write/) — endpoint `/write`, database, RP và precision.
3. [InfluxDB OSS 2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — tag, field, escape, kiểu và duplicate point.
4. [InfluxDB OSS 2 — Write data](https://docs.influxdata.com/influxdb/v2/get-started/write/) — tạo bucket và gửi Line Protocol.
5. [InfluxDB OSS 2 — Write API](https://docs.influxdata.com/influxdb/v2/api/write-data/) — `/api/v2/write`, organization, bucket và precision.
6. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table, tag set, field set và timestamp.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/) — các endpoint v1/v2/v3 và precision tương ứng.
8. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — database, token, precision và partial writes.
9. [Telegraf — Exec input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/exec/) — chạy command theo interval và parse output.
10. [Telegraf — InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — ghi metrics vào organization và bucket.
11. [Telegraf — Use environment variables in configurations](https://docs.influxdata.com/telegraf/v1/configuration/environment-variables/) — cú pháp thay biến môi trường và cách cấp giá trị cho tiến trình.
