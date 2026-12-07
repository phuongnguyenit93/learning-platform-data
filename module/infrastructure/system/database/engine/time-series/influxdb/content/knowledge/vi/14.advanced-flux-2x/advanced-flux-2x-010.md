# Khám phá schema, xử lý chuỗi và biểu thức chính quy

> **Chương:** Flux nâng cao (2.x)  
> **Phạm vi:** Khám phá cấu trúc dữ liệu InfluxDB bằng package `influxdata/influxdb/schema`, xử lý văn bản bằng package `strings` và lọc/biến đổi chuỗi theo mẫu bằng regex và package `regexp`. Trọng tâm là đọc schema đang tồn tại, chuẩn hóa nhãn/tag và nhận diện chuỗi trong pipeline Flux; không đi sâu vào thiết kế schema hoặc các phép tổng hợp thời gian.
>
> **Kết quả cần đạt:** Liệt kê measurement, field key, tag key và tag value; giới hạn khoảng thời gian khám phá; chuẩn hóa chuỗi; viết regex lọc measurement/tag/field; và xác nhận khả năng tương thích theo phiên bản Flux đi kèm InfluxDB 2.x.

## 1. Ba nhóm công cụ giải quyết ba câu hỏi

Trong hệ thống metrics, cảm biến và sự kiện, cấu trúc dữ liệu thường thay đổi theo thời gian. Một Telegraf agent mới có thể gửi thêm measurement; firmware mới có thể thêm tag; tên host hoặc trạng thái sự kiện có thể không đồng nhất chữ hoa/thường. Trước khi xây dashboard hay truy vấn vận hành, cần trả lời:

1. **Bucket đang có những thành phần nào?** Measurement, field key, tag key và tag value.
2. **Giá trị văn bản cần được chuẩn hóa ra sao?** Bỏ khoảng trắng, đổi kiểu chữ, tìm chuỗi con hoặc thay literal.
3. **Chuỗi có tuân theo một mẫu định danh không?** Ví dụ host có dạng edge-01, mã sensor có ba chữ số hoặc measurement có prefix nhất định.

| Nhu cầu | Package/cú pháp | Vai trò |
| --- | --- | --- |
| Khám phá schema | `influxdata/influxdb/schema` | Liệt kê measurement, field key, tag key, tag value |
| Xử lý chuỗi | `strings` | Chuẩn hóa, tìm, tách và thay thế văn bản |
| Biểu thức chính quy | Regex literal và `regexp` | Nhận diện pattern, tìm phần khớp và thay theo pattern |

~~~mermaid
flowchart TD
    A["Chọn bucket và time range"] --> B["Khám phá schema"]
    B --> C["Xác định measurement / field / tag"]
    C --> D["Đọc dữ liệu bằng from()"]
    D --> E["Lọc sớm theo time và điều kiện chính xác"]
    E --> F["Chuẩn hóa chuỗi bằng strings"]
    F --> G["Nhận diện pattern bằng regex"]
    G --> H["Trả kết quả hoặc tạo cột mới"]
~~~

Schema discovery trả lời dữ liệu có những thành phần nào. Các hàm chuỗi và regex xử lý giá trị văn bản của từng dòng. Ví dụ, `schema.tagValues()` liệt kê giá trị tag hiện có, còn `strings.toLower()` biến đổi chuỗi trong bảng dữ liệu đang truy vấn.

---

## 2. Khám phá schema bằng package influxdata/influxdb/schema

### 2.1. Import package và các hàm chính

Trong Flux của InfluxDB 2.x, import package:

~~~flux
import "influxdata/influxdb/schema"
~~~

Các hàm schema phổ biến:

| Hàm | Dữ liệu được liệt kê |
| --- | --- |
| `schema.measurements()` | Measurement trong bucket |
| `schema.fieldKeys()` | Field key trong bucket |
| `schema.measurementFieldKeys()` | Field key trong một measurement |
| `schema.tagKeys()` | Tag key trong bucket |
| `schema.measurementTagKeys()` | Tag key trong một measurement |
| `schema.tagValues()` | Giá trị của một tag key |
| `schema.measurementTagValues()` | Giá trị tag key trong một measurement |

Các hàm liệt kê này thường trả về stream bảng có một cột `_value`; mỗi dòng chứa một tên measurement, field key, tag key hoặc tag value.

Package schema có từ Flux 0.88.0+. InfluxDB OSS 2.0 đi kèm Flux 0.131.0 theo ma trận phiên bản của InfluxData, do đó đã vượt mốc tối thiểu của package. Với bản build tùy chỉnh hoặc dịch vụ managed, vẫn cần xác nhận phiên bản Flux thực tế.

### 2.2. Liệt kê measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
)
~~~

Kết quả minh họa:

| _value |
| --- |
| cpu |
| disk |
| http_requests |
| sensor_temperature |
| system_memory |

Mỗi giá trị `_value` là tên measurement. Đây là bước hữu ích khi nhận một bucket mới hoặc cần xác minh Telegraf đang ghi đúng tên measurement.

Có thể giới hạn khoảng thời gian:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
    stop: now(),
)
~~~

`start` là thời điểm sớm nhất được tính vào kết quả. `stop` là thời điểm kết thúc loại trừ; điểm có thời gian bằng stop không được đưa vào. Nếu không chỉ định, các hàm schema thường mặc định `start: -30d` và `stop: now()`.

**Điểm cần nhớ:** Measurement không có dữ liệu trong 30 ngày gần nhất có thể không xuất hiện. Nếu bucket giữ dữ liệu lâu hơn và cần tìm measurement cũ, hãy mở rộng start phù hợp với retention.

### 2.3. Liệt kê field key trong bucket

~~~flux
import "influxdata/influxdb/schema"

schema.fieldKeys(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Kết quả minh họa:

| _value |
| --- |
| bytes_sent |
| cpu_usage |
| disk_used_percent |
| request_count |
| temperature_c |

`schema.fieldKeys()` cho biết field key được tìm thấy trong bucket theo khoảng thời gian. Hàm không cho biết từng field có kiểu dữ liệu nào trong mọi measurement. Khi cần thu hẹp theo measurement, dùng `schema.measurementFieldKeys()`.

### 2.4. Liệt kê field key trong một measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
    bucket: "factory_metrics",
    measurement: "sensor_temperature",
    start: -30d,
)
~~~

Ví dụ kết quả:

| _value |
| --- |
| battery_voltage |
| temperature_c |

Giới hạn theo measurement giúp phân biệt field có tên giống nhau ở các nguồn khác nhau. Ví dụ field `value` có thể xuất hiện trong nhiều measurement với ý nghĩa và đơn vị khác nhau.

### 2.5. Liệt kê tag key trong bucket

~~~flux
import "influxdata/influxdb/schema"

schema.tagKeys(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Ví dụ:

| _value |
| --- |
| device_id |
| host |
| interface |
| region |
| service |

Đây là cách kiểm tra các chiều phân loại hiện có trước khi viết điều kiện `filter()` hoặc `group()`.

### 2.6. Liệt kê tag key trong một measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Ví dụ:

| _value |
| --- |
| host |
| method |
| region |
| service |
| status_code |

Không mặc định mọi measurement đều có cùng tag key. Measurement sensor có thể có `device_id`, trong khi measurement HTTP có `method`, `status_code` và `service`.

### 2.7. Liệt kê các giá trị của một tag

`schema.tagValues()` nhận bucket và tag key. Có thể thêm predicate để chỉ lấy giá trị từ một measurement hoặc một tập bản ghi phù hợp.

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "host",
    start: -7d,
)
~~~

Ví dụ kết quả:

| _value |
| --- |
| edge-01 |
| edge-02 |
| edge-03 |
| gateway-01 |

Giới hạn theo measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "host",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

Predicate nhận record có các cột metadata như `_measurement`, `_field`, `_time`, `_start`, `_stop` và các tag liên quan. Kết quả chỉ chứa tag value phù hợp predicate.

### 2.8. Liệt kê tag value trong một measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagValues(
    bucket: "factory_metrics",
    measurement: "http_requests",
    tag: "service",
    start: -30d,
)
~~~

Ví dụ:

| _value |
| --- |
| checkout |
| inventory |
| payment |
| search |

Hàm này hữu ích khi cần biết một measurement đang có những service, host, region hoặc device nào.

### 2.9. Khoảng thời gian và giới hạn schema functions

| Hàm | Tham số nhận diện chính | Khoảng mặc định |
| --- | --- | --- |
| `measurements()` | bucket | -30d đến now() |
| `fieldKeys()` | bucket | -30d đến now() |
| `measurementFieldKeys()` | bucket, measurement | -30d đến now() |
| `tagKeys()` | bucket | -30d đến now() |
| `measurementTagKeys()` | bucket, measurement | -30d đến now() |
| `tagValues()` | bucket, tag, predicate tùy chọn | -30d đến now() |
| `measurementTagValues()` | bucket, measurement, tag | -30d đến now() |

Các hàm schema không tự đọc toàn bộ lịch sử bucket nếu khoảng thời gian không yêu cầu. Chúng cũng không phải catalog vĩnh viễn của mọi dữ liệu từng được ghi.

Một số giới hạn cần nhớ:

- Hàm trong package `schema` cần chạy trong ngữ cảnh InfluxDB; chúng **không được hỗ trợ trong Flux REPL**.
- Measurement hoặc tag value có thể không xuất hiện nếu không có dữ liệu trong time range.
- Không dùng danh sách tag value trong một khoảng ngắn để suy ra cardinality của toàn bộ lịch sử.
- Quyền đọc bucket và phạm vi dữ liệu của token ảnh hưởng tới những gì query có thể khám phá.

---

## 3. Từ schema discovery sang truy vấn dữ liệu

Sau khi tìm được measurement, field và tag key, dùng `from()` để đọc dữ liệu. Ví dụ measurement `http_requests` có field `request_count` và các tag `host`, `service`, `region`:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
~~~

Kết quả có các cột chuẩn như `_time`, `_measurement`, `_field`, `_value` cùng các tag. Các bước lọc chính xác theo measurement, field và time range nên được thực hiện trước các bước biến đổi chuỗi trên từng dòng.

Ví dụ giữ các tag để kiểm tra service:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> keep(columns: ["_time", "service", "host", "_value"])
    |> group(columns: ["service"])
~~~

Đây là truy vấn dữ liệu. Khác với `schema.tagValues()` chỉ trả danh sách giá trị duy nhất, truy vấn trên trả các dòng metrics theo thời gian.

---

## 4. Xử lý chuỗi bằng package strings

### 4.1. Import và phạm vi

Flux có package chuẩn `strings` để thao tác trên chuỗi UTF-8:

~~~flux
import "strings"
~~~

Package này có từ Flux 0.18.0+. Những hàm thường dùng:

| Hàm | Tác dụng |
| --- | --- |
| `strings.toLower()` | Chuyển chuỗi thành chữ thường |
| `strings.toUpper()` | Chuyển chuỗi thành chữ hoa |
| `strings.trimSpace()` | Bỏ khoảng trắng ở đầu và cuối |
| `strings.trimPrefix()` | Bỏ tiền tố xác định |
| `strings.trimSuffix()` | Bỏ hậu tố xác định |
| `strings.hasPrefix()` | Kiểm tra chuỗi có tiền tố |
| `strings.hasSuffix()` | Kiểm tra chuỗi có hậu tố |
| `strings.containsStr()` | Kiểm tra có chứa chuỗi con |
| `strings.replace()` | Thay thế chuỗi theo số lần chỉ định |
| `strings.replaceAll()` | Thay tất cả chuỗi con literal |
| `strings.split()` | Tách chuỗi thành mảng theo dấu phân cách |
| `strings.substring()` | Lấy một đoạn chuỗi theo chỉ số |
| `strings.strlen()` | Độ dài chuỗi theo byte |

Các hàm nhận và trả giá trị chuỗi. Khi dùng trong pipeline, cần đảm bảo cột được truyền vào thực sự là string. Không truyền trực tiếp field số hoặc boolean vào `strings.toLower()`.

### 4.2. Chuẩn hóa chữ hoa/chữ thường

Ví dụ hai host được ghi dưới dạng `EDGE-01` và `edge-01`. Nếu cần tạo cột chuẩn hóa để hiển thị hoặc nhóm:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests")
    |> map(fn: (r) => ({
        r with
        host_normalized: strings.toLower(v: r.host)
    }))
    |> keep(columns: ["_time", "host", "host_normalized", "_field", "_value"])
~~~

`map()` tạo cột mới `host_normalized`. Cột `host` gốc vẫn còn để đối chiếu.

Chuẩn hóa trong query là biến đổi ở thời điểm truy vấn; nó không sửa dữ liệu đã lưu trong bucket.

### 4.3. Bỏ khoảng trắng đầu và cuối

Nguồn sự kiện có thể ghi ` alarm `, `alarm` hoặc `ALARM`. Có thể loại khoảng trắng thừa trước khi kiểm tra nội dung:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -6h)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "state_text")
    |> map(fn: (r) => ({
        r with
        state_clean: strings.trimSpace(v: r._value)
    }))
~~~

Nếu cần chuẩn hóa chữ hoa/thường cùng lúc:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -6h)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "state_text")
    |> map(fn: (r) => ({
        r with
        state_clean: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
~~~

Ví dụ chuyển đổi:

| Giá trị đầu vào | state_clean |
| --- | --- |
| ` ALARM ` | `alarm` |
| `Warning` | `warning` |
| ` normal ` | `normal` |

Cột mới hữu ích cho phân tích đồng nhất. Nếu cần sửa vĩnh viễn dữ liệu, phải có quy trình ghi dữ liệu đã chuẩn hóa vào đích phù hợp; `map()` không ghi ngược lại bucket nguồn.

### 4.4. Kiểm tra tiền tố, hậu tố và chuỗi con

Các hàm boolean có thể dùng trong `filter()`:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        strings.hasPrefix(v: r.host, prefix: "edge-")
    )
~~~

Chỉ giữ host bắt đầu bằng `edge-`.

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        strings.hasSuffix(v: r._measurement, suffix: "_events")
    )
~~~

Chỉ giữ measurement có hậu tố `_events`.

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._field == "message" and
        strings.containsStr(v: r._value, substr: "timeout")
    )
~~~

`containsStr()` phân biệt chữ hoa/thường. Nếu muốn tìm `timeout`, `Timeout` và `TIMEOUT` như nhau, hãy chuẩn hóa trước bằng `strings.toLower()` hoặc dùng regex có flag không phân biệt hoa/thường.

### 4.5. Thay thế literal bằng strings.replaceAll()

`strings.replaceAll()` thay tất cả lần xuất hiện của một chuỗi con literal. Ví dụ chuẩn hóa dấu gạch dưới thành dấu gạch ngang:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "device_inventory" and r._field == "device_label")
    |> map(fn: (r) => ({
        r with
        label_normalized: strings.replaceAll(
            v: r._value,
            t: "_",
            u: "-"
        )
    }))
~~~

Nếu `r._value` là `sensor_room_01`, giá trị mới là `sensor-room-01`.

Đây là thay thế literal. Ký tự dấu chấm trong `strings.replaceAll()` là dấu chấm bình thường, không có nghĩa “mọi ký tự” như trong regex.

### 4.6. Tách chuỗi thành các phần

`strings.split()` nhận chuỗi cần tách và dấu phân cách, trả về mảng chuỗi:

~~~flux
import "strings"

strings.split(
    v: "plant-a/line-02/sensor-17",
    t: "/"
)
~~~

Kết quả minh họa:

~~~text
["plant-a", "line-02", "sensor-17"]
~~~

Có thể dùng để phân tích tag hoặc field có quy ước phân cấp. Nếu giá trị có thể chứa dấu phân cách hoặc định dạng thay đổi, hãy kiểm tra số thành phần trước khi truy cập chỉ số; đừng giả định mọi dòng đều có đủ phần.

### 4.7. Biến đổi field string mà vẫn giữ record

Khi dùng `map()`, dạng:

~~~flux
|> map(fn: (r) => ({r with column_new: expression}))
~~~

giữ lại các cột hiện có của record và thêm hoặc cập nhật cột được chỉ định. Nếu chỉ trả về `{column_new: ...}`, các cột khác có thể bị loại khỏi kết quả.

Ví dụ:

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "severity_text"
    )
    |> map(fn: (r) => ({
        r with
        severity_normalized: strings.toUpper(v: strings.trimSpace(v: r._value))
    }))
    |> keep(columns: ["_time", "device_id", "_value", "severity_normalized"])
~~~

Bản ghi giữ nguyên `_value` để đối chiếu và có thêm `severity_normalized` cho bước tiếp theo.

### 4.8. Chú ý kiểu dữ liệu và group key

- Chỉ dùng hàm chuỗi trên cột có kiểu string.
- Nếu field cùng tên từng được ghi với kiểu khác nhau, kiểm tra schema và dữ liệu trước khi áp dụng biểu thức string.
- Khi biến đổi một tag đang là group key, hãy chủ động xác định cách nhóm kết quả ở bước sau.
- Nếu muốn gộp các giá trị khác chữ hoa/thường vào cùng nhóm, tạo cột chuẩn hóa rồi dùng `group(columns: ["host_normalized"])`.
- `map()` là bước biến đổi trên dữ liệu truy vấn; không thay thế quy trình sửa tag trong nguồn.

Ví dụ gộp host theo dạng chữ thường:

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests" and r._field == "request_count")
    |> map(fn: (r) => ({
        r with
        host_normalized: strings.toLower(v: r.host)
    }))
    |> group(columns: ["host_normalized"])
    |> sum()
~~~

Chỉ dùng cách gộp này khi `EDGE-01` và `edge-01` thực sự đại diện cho cùng một host. Nếu chúng là hai định danh khác nhau, chuẩn hóa sẽ làm mất phân biệt.

---

## 5. Biểu thức chính quy trong Flux

### 5.1. Regex literal và cú pháp Go

Flux dùng kiểu dữ liệu regular expression. Regex literal được đặt giữa hai dấu gạch chéo:

~~~flux
/^sensor_[a-z]+$/
~~~

Flux sử dụng implementation và cú pháp regexp của Go. Một số thành phần thường dùng:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `^` | Đầu chuỗi | `/^edge-/` |
| `$` | Cuối chuỗi | `/_total$/` |
| `.` | Một ký tự bất kỳ | `/sensor./` |
| `*` | Lặp 0 hoặc nhiều lần | `/ab*/` |
| `+` | Lặp 1 hoặc nhiều lần | `/ab+/` |
| `?` | Tùy chọn | `/colou?r/` |
| `[abc]` | Một ký tự trong tập | `/[abc]/` |
| `[0-9]` | Một chữ số | `/sensor-[0-9]+/` |
| `(a|b)` | Một trong các nhánh | `/(cpu|memory)/` |
| `{n}` | Lặp đúng n lần | `/[0-9]{3}/` |

Regex literal có thể dùng flag:

- `(?i)` không phân biệt chữ hoa/chữ thường.
- `(?m)` bật chế độ nhiều dòng.
- `(?s)` để dấu chấm khớp cả ký tự xuống dòng.
- `(?U)` chuyển sang chế độ lặp không tham lam.

Cú pháp Go regexp không hỗ trợ mọi tính năng có trong PCRE hoặc JavaScript regex. Không dựa vào lookbehind, backreference hoặc cú pháp riêng của engine khác; hãy kiểm tra cú pháp Go regexp trước khi đưa pattern vào query.

### 5.2. Dùng =~ và !~ trong predicate

Trong `filter()`, dùng `=~` để kiểm tra khớp regex và `!~` để kiểm tra không khớp:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement =~ /^sensor_(temperature|humidity)$/)
~~~

Truy vấn chỉ giữ measurement `sensor_temperature` và `sensor_humidity`.

Lọc host theo định dạng:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r.host =~ /^edge-[0-9]{2}$/)
~~~

Lọc bỏ interface có tiền tố `lo`:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r.interface !~ /^lo/)
~~~

**Regex không tự neo đầu/cuối chuỗi.** `/edge/` khớp một phần chuỗi có chứa edge; `/^edge-[0-9]{2}$/` yêu cầu toàn bộ chuỗi đúng định dạng.

### 5.3. Regex so với so sánh chuỗi chính xác

| Nhu cầu | Cách viết | Khi nên dùng |
| --- | --- | --- |
| Khớp đúng measurement | `r._measurement == "cpu"` | Giá trị cố định |
| Khớp một trong nhiều giá trị | `contains(value: r._measurement, set: ["cpu", "mem"])` | Danh sách nhỏ, xác định trước |
| Khớp theo mẫu | `r._measurement =~ /^host_.+/` | Tên có cấu trúc hoặc prefix |
| Loại theo mẫu | `r.host !~ /^test-/` | Bỏ các dòng theo pattern |

Ưu tiên so sánh chính xác khi biết trước giá trị. Regex hữu ích khi cần nhận diện một nhóm tên theo quy tắc. Không dùng regex rộng thay cho điều kiện chính xác nếu có thể lọc sớm bằng equality.

### 5.4. Dùng package regexp

Import package:

~~~flux
import "regexp"
~~~

Package `regexp` có từ Flux 0.33.0+. Các hàm hữu ích:

| Hàm | Tác dụng |
| --- | --- |
| `regexp.matchRegexpString()` | Kiểm tra chuỗi có chứa phần khớp regex |
| `regexp.findString()` | Lấy phần khớp đầu tiên |
| `regexp.findStringIndex()` | Lấy vị trí phần khớp đầu tiên |
| `regexp.replaceAllString()` | Thay tất cả phần khớp regex |
| `regexp.quoteMeta()` | Escape ký tự đặc biệt để chuỗi được hiểu như literal |
| `regexp.compile()` | Biên dịch chuỗi pattern thành giá trị regexp |

### 5.5. Kiểm tra chuỗi bằng regexp.matchRegexpString()

~~~flux
import "regexp"

regexp.matchRegexpString(
    r: /^sensor-[0-9]{3}$/,
    v: "sensor-017",
)
~~~

Kết quả là `true`.

Dùng trong pipeline:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "device_code"
    )
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /^sensor-[0-9]{3}$/,
            v: r._value
        )
    )
~~~

`matchRegexpString()` kiểm tra chuỗi có chứa phần khớp với pattern. Nếu cần toàn bộ chuỗi phải tuân thủ định dạng, hãy dùng `^` và `$`.

### 5.6. Trích phần khớp bằng regexp.findString()

~~~flux
import "regexp"

regexp.findString(
    r: /[0-9]{3}$/,
    v: "sensor-017",
)
~~~

Kết quả là chuỗi `017`. Hàm trả phần khớp đầu tiên; nó không tự trả về toàn bộ các nhóm capture như một parser CSV/JSON.

Có thể thêm cột mã thiết bị rút gọn:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "device_code")
    |> map(fn: (r) => ({
        r with
        numeric_suffix: regexp.findString(
            r: /[0-9]+$/,
            v: r._value
        )
    }))
~~~

Nếu chuỗi không có phần khớp, kết quả không tạo ra mã hợp lệ; hãy xác thực pattern trước khi dùng cột mới làm khóa phân nhóm.

### 5.7. Thay thế theo pattern bằng regexp.replaceAllString()

Khác với `strings.replaceAll()`, hàm này thay các đoạn khớp regex:

~~~flux
import "regexp"

regexp.replaceAllString(
    r: /[^A-Za-z0-9_-]+/,
    v: "Room 2 / Sensor #17",
    t: "_",
)
~~~

Kết quả minh họa:

~~~text
Room_2_Sensor_17
~~~

Áp dụng vào field:

~~~flux
import "regexp"

from(bucket: "factory_events")
    |> range(start: -1d)
    |> filter(fn: (r) => r._measurement == "device_events" and r._field == "device_label")
    |> map(fn: (r) => ({
        r with
        label_safe: regexp.replaceAllString(
            r: /[^A-Za-z0-9_-]+/,
            v: r._value,
            t: "_"
        )
    }))
~~~

Ví dụ này giữ chữ cái ASCII, chữ số, dấu gạch dưới và dấu gạch ngang; các cụm ký tự còn lại được thay bằng `_`. Nếu hệ thống dùng nhãn Unicode hoặc tiếng Việt, pattern cần được thiết kế phù hợp thay vì mặc định chỉ giữ ASCII.

### 5.8. Escape chuỗi động bằng regexp.quoteMeta()

Giả sử người dùng nhập tên host `edge-01.prod`. Dấu chấm trong giá trị này là dấu chấm literal, nhưng trong regex `.` có nghĩa một ký tự bất kỳ.

Nếu muốn tìm chuỗi nhập vào như literal, escape metacharacters:

~~~flux
import "regexp"

regexp.quoteMeta(v: "edge-01.prod")
~~~

Kết quả là một pattern đã escape dấu chấm. Có thể biên dịch pattern động:

~~~flux
import "regexp"

literalHost = "edge-01.prod"
escapedHost = regexp.quoteMeta(v: literalHost)
pattern = regexp.compile(v: "^" + escapedHost + "$")

regexp.matchRegexpString(
    r: pattern,
    v: "edge-01.prod",
)
~~~

Dùng `quoteMeta()` khi đầu vào là dữ liệu người dùng hoặc tên tag cần khớp nguyên văn. Nếu mục tiêu là nhận pattern do người dùng chủ động cung cấp, không escape toàn bộ pattern vì sẽ biến ký hiệu regex thành ký tự literal.

---

## 6. Kết hợp schema discovery, strings và regex

### 6.1. Khám phá host của dịch vụ checkout

Bước đầu, tìm measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Tiếp theo, tìm tag key của measurement:

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Sau đó, liệt kê các service:

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "service",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

Khi xác định `service` và `host` là tag cần dùng, truy vấn dữ liệu và lọc host theo pattern:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.service == "checkout"
    )
    |> filter(fn: (r) => r.host =~ /^edge-[0-9]{2}$/)
~~~

### 6.2. Chuẩn hóa nhãn trạng thái sự kiện

Dữ liệu nguồn có thể gửi `ALARM`, ` alarm `, `Alarm` hoặc `normal`.

~~~flux
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "state_text"
    )
    |> map(fn: (r) => ({
        r with
        state_normalized: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
    |> filter(fn: (r) => r.state_normalized == "alarm")
~~~

Pipeline lọc measurement/field, bỏ khoảng trắng, chuyển về chữ thường rồi giữ trạng thái `alarm`. Không cần ghi lại dữ liệu nguồn để có kết quả đồng nhất trong truy vấn.

### 6.3. Tìm mã cảm biến theo mẫu và tạo nhãn chuẩn

~~~flux
import "regexp"
import "strings"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_inventory" and
        r._field == "device_label"
    )
    |> map(fn: (r) => ({
        r with
        label_clean: strings.trimSpace(v: r._value)
    }))
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /^sensor-[0-9]{3}$/,
            v: r.label_clean
        )
    )
    |> map(fn: (r) => ({
        r with
        device_code: regexp.findString(
            r: /[0-9]{3}$/,
            v: r.label_clean
        )
    }))
~~~

Kết quả chỉ giữ nhãn có dạng `sensor-` theo sau bởi ba chữ số, rồi tạo thêm `device_code`.

---

## 7. Phân biệt các cách tìm kiếm chuỗi

| Nhu cầu | Công cụ phù hợp | Ghi chú |
| --- | --- | --- |
| Tìm chuỗi con literal | `strings.containsStr()` | Không dùng cú pháp regex |
| Kiểm tra prefix/suffix | `strings.hasPrefix()`, `strings.hasSuffix()` | Dễ đọc cho điều kiện đơn giản |
| Thay chuỗi literal | `strings.replaceAll()` | Ký tự regex không có ý nghĩa đặc biệt |
| Lọc theo pattern | `=~`, `!~` | Dùng trực tiếp trong predicate |
| Kiểm tra pattern trong chuỗi | `regexp.matchRegexpString()` | Hữu ích trong map/filter |
| Thay phần khớp regex | `regexp.replaceAllString()` | Hỗ trợ pattern phức tạp |
| Dùng chuỗi đầu vào như literal regex | `regexp.quoteMeta()` | Tránh diễn giải nhầm metacharacter |
| Biên dịch pattern từ chuỗi | `regexp.compile()` | Dùng khi pattern được tạo động |

Ví dụ phân biệt literal và regex:

~~~flux
import "strings"
import "regexp"

literalMatch = strings.containsStr(
    v: "sensor.room.01",
    substr: ".",
)

regexMatch = regexp.matchRegexpString(
    r: /sensor.room.01/,
    v: "sensorXroomY01",
)
~~~

`literalMatch` là `true` vì chuỗi có dấu chấm thực. `regexMatch` cũng là `true` vì dấu `.` trong regex khớp một ký tự bất kỳ. Nếu muốn dấu chấm literal trong regex, viết `\.`:

~~~flux
import "regexp"

regexp.matchRegexpString(
    r: /sensor\.room\.01/,
    v: "sensor.room.01",
)
~~~

---

## 8. Hiệu năng và tính đúng đắn

### 8.1. Giới hạn thời gian khám phá

Schema functions mặc định xem dữ liệu trong 30 ngày gần nhất. Khi kết quả thiếu measurement hoặc tag value:

1. Kiểm tra bucket name.
2. Xác nhận dữ liệu có tồn tại trong khoảng truy vấn.
3. Mở rộng `start` nếu cần lịch sử dài hơn.
4. Xác nhận token có quyền đọc bucket.
5. Kiểm tra measurement/tag có được ghi dưới tên khác hay không.

Không mặc định bucket không có schema chỉ vì truy vấn 30 ngày trả rỗng.

### 8.2. Lọc dữ liệu trước khi biến đổi chuỗi

Nên đặt các điều kiện thu hẹp dữ liệu ở đầu pipeline:

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "http_requests")
    |> filter(fn: (r) => r._field == "request_count")
    |> filter(fn: (r) => r.region == "ap-southeast")
    |> map(fn: (r) => ({
        r with
        service_normalized: strings.toLower(v: r.service)
    }))
~~~

Các điều kiện time range, measurement, field và tag chính xác giúp giới hạn dữ liệu trước khi chạy `map()` và regex. Biến đổi chuỗi trên toàn bộ bucket rồi mới lọc thường tốn công hơn và khó kiểm soát.

### 8.3. Không dùng regex rộng khi đã biết giá trị chính xác

Nếu chỉ cần measurement `cpu`, dùng:

~~~flux
|> filter(fn: (r) => r._measurement == "cpu")
~~~

Không cần thay bằng regex:

~~~flux
|> filter(fn: (r) => r._measurement =~ /cpu/)
~~~

Regex trên khớp mọi measurement có chứa `cpu`, có thể kéo thêm `cpu_temperature`, `cpu_frequency` hoặc tên khác ngoài ý định.

### 8.4. Regex phải thể hiện đúng ranh giới

- `/edge/` khớp chuỗi có chứa edge.
- `/^edge/` khớp chuỗi bắt đầu bằng edge.
- `/edge$/` khớp chuỗi kết thúc bằng edge.
- `/^edge-[0-9]{2}$/` khớp toàn bộ chuỗi đúng định dạng.

Thiếu `^` hoặc `$` là nguyên nhân phổ biến khiến bộ lọc trả nhiều dòng hơn dự kiến.

### 8.5. Phân biệt dữ liệu gốc và dữ liệu đã chuẩn hóa

Khi tạo cột `host_normalized`, `state_clean` hoặc `label_safe`:

- Giữ cột gốc để kiểm tra và truy vết.
- Chỉ dùng cột chuẩn hóa cho mục tiêu cụ thể.
- Không coi kết quả `map()` là thay đổi đã lưu vào InfluxDB.
- Nếu cần sửa dữ liệu lâu dài, thực hiện quy trình ghi sang bucket/measurement đích có kiểm soát.

### 8.6. Tránh gộp nhầm tag khác nhau

`EDGE-01` và `edge-01` có thể là cùng một host được ghi không đồng nhất, nhưng cũng có thể là hai định danh khác nhau. Trước khi dùng `toLower()` rồi `group()`, cần xác nhận quy ước định danh của nguồn.

Tương tự, không tự ý xóa dấu chấm, dấu gạch hoặc ký tự Unicode trong mã thiết bị nếu chúng có ý nghĩa trong danh mục định danh.

### 8.7. Cẩn thận với pattern động

Nếu regex được tạo từ dữ liệu đầu vào:

- Nếu đầu vào là literal, escape bằng `regexp.quoteMeta()`.
- Nếu đầu vào là pattern do người dùng chủ động nhập, xác thực và kiểm soát pattern trước khi biên dịch.
- Không nối chuỗi tùy tiện để tạo regex rồi giả định ký tự đặc biệt sẽ được hiểu như văn bản thường.
- Ghi rõ regex có yêu cầu khớp toàn chuỗi hay chỉ cần chứa một đoạn khớp.

---

## 9. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `schema.measurements()` trả danh sách thiếu | Khoảng mặc định chỉ 30 ngày hoặc bucket sai | Kiểm tra bucket, mở rộng `start` |
| Schema function báo không hỗ trợ trong REPL | Package schema cần ngữ cảnh InfluxDB | Chạy qua InfluxDB Data Explorer hoặc API query |
| Không thấy tag value mong muốn | Tag chưa có dữ liệu trong time range hoặc predicate quá chặt | Nới time range, kiểm tra predicate |
| `strings.toLower()` báo lỗi kiểu | Cột truyền vào không phải string | Kiểm tra `_field` và kiểu dữ liệu |
| `strings.containsStr()` không khớp | Khác biệt hoa/thường hoặc khoảng trắng | Dùng `trimSpace()` và chuẩn hóa chữ |
| `replaceAll()` thay sai nội dung | Nhầm literal với regex | Dùng `regexp.replaceAllString()` khi cần pattern |
| Regex khớp quá nhiều dòng | Thiếu neo `^`/`$` hoặc pattern rộng | Ràng buộc đầu/cuối và nhóm ký tự |
| Regex không nhận dạng pattern | Dùng cú pháp PCRE/JavaScript không có trong Go regexp | Chuyển sang cú pháp Go regexp được hỗ trợ |
| Cột sau `map()` mất các tag khác | Record trả về không giữ các cột ban đầu | Dùng `{r with new_column: ...}` |
| Group kết quả bị gộp sai | Chuẩn hóa tag tạo cùng giá trị cho các định danh khác nhau | Xác minh quy ước ID trước khi `group()` |
| Query chậm khi dùng regex | Regex được áp dụng trên tập dữ liệu quá rộng | Lọc time, measurement, field và tag chính xác trước |
| Không thấy hàm trong runtime | Flux version hoặc build không hỗ trợ package/function | Kiểm tra phiên bản Flux và ma trận hỗ trợ |

### 9.1. Trình tự điều tra ngắn

1. Kiểm tra bucket và khoảng thời gian.
2. Chạy schema function đơn giản để xác nhận package hoạt động.
3. Xác định measurement, field key và tag key.
4. Truy vấn raw data bằng `from()`, `range()` và equality filter.
5. Kiểm tra kiểu dữ liệu cột cần xử lý.
6. Thử một hàm `strings` với một chuỗi mẫu.
7. Thử regex độc lập với dữ liệu thực.
8. Đưa biểu thức vào pipeline và so sánh số dòng trước/sau.
9. Giữ lại giá trị gốc để đối chiếu kết quả.

---

## 10. Khác biệt phiên bản Flux và khả năng tương thích InfluxDB 2.x

Flux có phiên bản riêng, độc lập với số phiên bản InfluxDB. Một hàm được tài liệu ghi `Flux 0.88.0+` có nghĩa là cần runtime Flux từ 0.88.0 trở lên; không có nghĩa phải dùng InfluxDB 0.88.

Các mốc quan trọng:

| Thành phần | Phiên bản Flux tối thiểu |
| --- | --- |
| `strings` package | 0.18.0+ |
| `regexp` package | 0.33.0+ |
| `influxdata/influxdb/schema` | 0.88.0+ |

Ma trận tài liệu InfluxData ghi nhận một số bản OSS 2.x:

| InfluxDB OSS | Flux đi kèm theo ma trận tài liệu |
| --- | --- |
| 2.0 | 0.131.0 |
| 2.1 | 0.139.0 |
| 2.2 | 0.162.0 |
| 2.3 | 0.171.0 |
| 2.4 | 0.179.0 |
| 2.5 | 0.188.1 |
| 2.6 | 0.191.0 |
| 2.7 | 0.195.2 |

Các mốc trên cho thấy ba nhóm package của bài đã vượt phiên bản Flux tối thiểu trong những bản OSS 2.x được liệt kê. Với bản build, bản vá hoặc môi trường managed cụ thể, vẫn cần xác nhận phiên bản Flux và hỗ trợ package của runtime thực tế.

Không mặc định các truy vấn Flux này chạy được trên InfluxDB 3 chỉ vì sản phẩm 3.x có tài liệu Flux hoặc endpoint tương thích API v2. Phạm vi bài này là **InfluxDB 2.x và Flux đi kèm**; với sản phẩm khác, kiểm tra ma trận hỗ trợ riêng.

---

## 11. Bài thực hành: Khám phá và chuẩn hóa telemetry

Giả sử bucket `factory_metrics` có measurement `http_requests`, `sensor_temperature` và `device_events`.

### Bước 1 — Liệt kê measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "factory_metrics",
    start: -7d,
)
~~~

Ghi lại measurement liên quan tới telemetry và sự kiện.

### Bước 2 — Khám phá field và tag

~~~flux
import "influxdata/influxdb/schema"

schema.measurementFieldKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "factory_metrics",
    measurement: "http_requests",
    start: -7d,
)
~~~

Xác định field cần query và tag dùng để phân nhóm như `service`, `host`, `region`.

### Bước 3 — Tìm service đang có dữ liệu

~~~flux
import "influxdata/influxdb/schema"

schema.tagValues(
    bucket: "factory_metrics",
    tag: "service",
    predicate: (r) => r._measurement == "http_requests",
    start: -7d,
)
~~~

Đối chiếu danh sách với danh mục service của ứng dụng.

### Bước 4 — Chuẩn hóa nhãn service

~~~flux
import "strings"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count"
    )
    |> map(fn: (r) => ({
        r with
        service_normalized: strings.toLower(v: strings.trimSpace(v: r.service))
    }))
    |> keep(columns: ["_time", "service", "service_normalized", "host", "_value"])
~~~

So sánh `service` gốc với `service_normalized`, xác định các giá trị khác nhau chỉ do cách viết.

### Bước 5 — Lọc host theo pattern

~~~flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "http_requests" and
        r._field == "request_count" and
        r.host =~ /^edge-[0-9]{2}$/
    )
~~~

Xác nhận chỉ những host đúng mẫu `edge-` cộng hai chữ số được giữ lại.

### Bước 6 — Chuẩn hóa nội dung cảnh báo

~~~flux
import "strings"
import "regexp"

from(bucket: "factory_events")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_events" and
        r._field == "message"
    )
    |> map(fn: (r) => ({
        r with
        message_clean: strings.toLower(v: strings.trimSpace(v: r._value))
    }))
    |> filter(fn: (r) =>
        regexp.matchRegexpString(
            r: /(alarm|overheat|sensor-failure)/,
            v: r.message_clean
        )
    )
~~~

Kết quả giữ sự kiện có nội dung khớp một trong các pattern cảnh báo. Với hệ thống thực tế, hãy điều chỉnh pattern theo từ vựng sự kiện đã thống nhất.

### Tiêu chí hoàn thành

- [ ] Liệt kê được measurement và field key trong bucket.
- [ ] Tìm được tag key và tag value theo measurement.
- [ ] Giải thích được giới hạn mặc định 30 ngày của schema functions.
- [ ] Chuẩn hóa được chữ hoa/thường và khoảng trắng.
- [ ] Phân biệt thay thế literal với thay thế regex.
- [ ] Dùng `=~` hoặc `regexp.matchRegexpString()` để lọc theo pattern.
- [ ] Giữ lại dữ liệu gốc khi tạo cột chuẩn hóa.
- [ ] Xác nhận phiên bản Flux và hỗ trợ package của runtime.

---

## 12. Checklist trước khi dùng trong dashboard hoặc task Flux

### Schema discovery

- [ ] Đúng bucket và token có quyền đọc.
- [ ] Đã chọn `start`/`stop` đủ rộng cho mục tiêu khám phá.
- [ ] Đã phân biệt measurement, field key, tag key và tag value.
- [ ] Đã kiểm tra predicate của `schema.tagValues()` khi cần giới hạn measurement.
- [ ] Không kết luận schema toàn lịch sử chỉ từ mặc định 30 ngày.
- [ ] Đang chạy schema functions trong ngữ cảnh InfluxDB, không phải Flux REPL.

### Xử lý chuỗi

- [ ] Cột đầu vào thực sự có kiểu string.
- [ ] Đã chọn đúng hàm: contains/prefix/suffix, trim, case conversion hoặc replacement.
- [ ] Dùng `strings.replaceAll()` cho literal và `regexp.replaceAllString()` cho pattern.
- [ ] Dùng `{r with ...}` để giữ các cột cần thiết.
- [ ] Giữ cột gốc để kiểm chứng dữ liệu sau chuẩn hóa.

### Biểu thức chính quy

- [ ] Pattern theo cú pháp Go regexp được Flux hỗ trợ.
- [ ] Có `^` và `$` khi cần khớp toàn chuỗi.
- [ ] Phân biệt `=~`/`!~` với so sánh equality.
- [ ] Dùng `regexp.quoteMeta()` nếu chuỗi động phải được coi như literal.
- [ ] Không giả định cú pháp PCRE/JavaScript đều chạy trong Flux.
- [ ] Đã thử pattern với một số giá trị đại diện trước khi chạy trên tập dữ liệu lớn.

**Ghi nhớ:** `schema` giúp khám phá những gì đang được lưu trong bucket; `strings` giúp chuẩn hóa và phân tích văn bản; regex giúp nhận diện cấu trúc chuỗi theo pattern. Kết quả tốt phụ thuộc vào đúng bucket, time range, kiểu dữ liệu, ranh giới pattern và phiên bản Flux mà InfluxDB 2.x thực sự chạy.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS 2.x — Explore your data schema with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/) — measurement, field key, tag key, tag value, giới hạn 30 ngày và Flux REPL.
2. [Flux — schema package](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/) — các hàm khám phá schema và phiên bản Flux tối thiểu.
3. [Flux — schema.measurements()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/measurements/) — bucket, start, stop và kết quả _value.
4. [Flux — schema.tagValues()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/tagvalues/) — tag values, predicate và time range.
5. [Flux — strings package](https://docs.influxdata.com/flux/v0/stdlib/strings/) — danh sách hàm chuỗi, UTF-8 và phiên bản Flux.
6. [Flux — strings.containsStr()](https://docs.influxdata.com/flux/v0/stdlib/strings/containsstr/) — tìm chuỗi con.
7. [Flux — strings.replaceAll()](https://docs.influxdata.com/flux/v0/stdlib/strings/replaceall/) — thay thế literal.
8. [Flux — strings.split()](https://docs.influxdata.com/flux/v0/stdlib/strings/split/) — tách chuỗi thành mảng.
9. [Flux — strings.toLower()](https://docs.influxdata.com/flux/v0/stdlib/strings/tolower/) — chuẩn hóa chữ thường.
10. [Flux — strings.trimSpace()](https://docs.influxdata.com/flux/v0/stdlib/strings/trimspace/) — bỏ khoảng trắng ở hai đầu.
11. [Flux — regexp package](https://docs.influxdata.com/flux/v0/stdlib/regexp/) — hàm regexp và phiên bản Flux tối thiểu.
12. [Flux — Work with regular expression types](https://docs.influxdata.com/flux/v0/data-types/basic/regexp/) — cú pháp Go regexp, flags, =~, !~ và compile pattern.
13. [Flux — regexp.matchRegexpString()](https://docs.influxdata.com/flux/v0/stdlib/regexp/matchregexpstring/) — kiểm tra chuỗi có chứa phần khớp.
14. [Flux — regexp.replaceAllString()](https://docs.influxdata.com/flux/v0/stdlib/regexp/replaceallstring/) — thay thế tất cả phần khớp regex.
15. [Flux — regexp.quoteMeta()](https://docs.influxdata.com/flux/v0/stdlib/regexp/quotemeta/) — escape metacharacters để khớp literal.
16. [Flux — Versions in InfluxDB](https://docs.influxdata.com/flux/v0/influxdb-versions/) — ma trận phiên bản Flux đi kèm các bản InfluxDB.
