# Các cột `_time`, `_measurement`, `_field`, `_value`, `_start` và `_stop`

> **Chương:** Flux cơ bản (2.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Hiểu sáu cột hệ thống thường gặp trong kết quả Flux khi đọc InfluxDB OSS 2.x; biết cột nào mô tả điểm đo, cột nào mô tả schema, cột nào là biên của truy vấn; đọc cấu trúc stream of tables và dự đoán thay đổi sau `range()`, `filter()`, `group()` và `pivot()`.

## 1. Vì sao kết quả Flux có nhiều cột bắt đầu bằng dấu gạch dưới?

Một cảm biến ở nhà máy gửi hai phép đo: nhiệt độ và áp suất. Trong InfluxDB, một điểm có timestamp, measurement, tag set và các field. Khi truy vấn bằng Flux, dữ liệu thường không hiện thành một hàng có cả `temperature_c` lẫn `pressure_bar` như bảng quan hệ. Thay vào đó, Flux trả về một **stream gồm nhiều table**; mỗi hàng biểu diễn giá trị của một field tại một thời điểm, còn các cột hệ thống cho biết hàng đó thuộc measurement nào, field nào và nằm trong khoảng truy vấn nào.

Ví dụ truy vấn:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
```

Kết quả có các cột quen thuộc:

| Cột | Vai trò |
| --- | --- |
| `_time` | Thời điểm của **điểm dữ liệu** |
| `_measurement` | Tên measurement chứa điểm |
| `_field` | Tên field đang được biểu diễn ở hàng đó |
| `_value` | Giá trị của field tại `_time` |
| `_start` | Biên bắt đầu của khoảng `range()` |
| `_stop` | Biên kết thúc của khoảng `range()` |

Các cột tag như `site`, `device_id`, `host` cũng xuất hiện trong kết quả. Tên tag được giữ nguyên, không tự thêm tiền tố `_`. Sáu cột trên thường được gọi là **system columns** vì Flux và các hàm chuẩn sử dụng chúng để hiểu dữ liệu.

Sau bài, người học có thể đọc một hàng Flux mà không nhầm thời điểm đo với biên truy vấn; hiểu vì sao `_value` đổi kiểu theo `_field`; nhận biết group key khiến kết quả chia thành nhiều table; và biết lúc nào cần `pivot()` để chuyển dữ liệu dạng dài thành dạng rộng.

## 2. Flux trả về stream of tables, không phải một bảng phẳng duy nhất

Mô hình dữ liệu Flux gồm **record**, **column**, **table** và **stream of tables**:

- **Record:** một tập giá trị có tên, tương ứng với một hàng dữ liệu.
- **Column:** có tên và kiểu dữ liệu, ví dụ `_time: time`, `_field: string`, `_value: float`.
- **Table:** tập các record có cùng schema và cùng giá trị ở những cột thuộc group key.
- **Stream:** luồng gồm một hoặc nhiều table; mỗi table được phân biệt bằng group key.

Group key là danh sách cột dùng để chia stream thành các table. Mọi hàng trong cùng một table có cùng giá trị tại tất cả cột của group key. Ví dụ hai thiết bị khác nhau có thể tạo hai table vì `device_id` là tag và nằm trong group key.

Khi gọi `from()` trên bucket InfluxDB, dữ liệu thường được nhóm theo **series**: measurement, tag set và field. Sau `range()`, group key mặc định thường gồm:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

Danh sách tag thực tế phụ thuộc schema của dữ liệu. `_time` và `_value` thường **không** nằm trong group key mặc định: chúng thay đổi giữa các hàng trong một table.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A["from(bucket)"] --> B["Stream of tables"]
    B --> C["Table: measurement + tag set + field"]
    C --> D["Records / rows"]
    D --> E["_time: thời điểm điểm đo"]
    D --> F["_value: giá trị field"]
    C --> G["Group key: _start, _stop, _measurement, _field, tags"]
    H["range(start, stop)"] --> I["_start và _stop được thêm vào"]
    I --> G
```

**Điểm quan trọng:** một stream có thể có nhiều table ngay cả khi tất cả table cùng measurement. Đừng đọc kết quả Flux như một CSV phẳng rồi bỏ qua thông tin table/group key; nhiều phép tổng hợp được thực hiện riêng trên từng table.

## 3. Sáu cột hệ thống và ý nghĩa chính xác

### 3.1. `_time` — thời điểm của điểm dữ liệu

`_time` có kiểu `time`, lưu timestamp của **mỗi record/điểm đo**. Đây là thời điểm sự kiện hoặc phép đo được ghi nhận trong InfluxDB; giá trị thường hiển thị theo RFC3339 UTC và được lưu với độ chính xác nanosecond.

Ví dụ:

| `_time` | `_field` | `_value` |
| --- | --- | ---: |
| `2026-12-07T08:00:00Z` | `temperature_c` | 38.4 |
| `2026-12-07T08:00:10Z` | `temperature_c` | 38.6 |
| `2026-12-07T08:00:20Z` | `temperature_c` | 38.5 |

Ba hàng là ba thời điểm đo khác nhau. Khi lọc thời gian bằng `range()`, Flux kiểm tra giá trị `_time` của từng record. `_time` không có nghĩa là thời điểm query chạy hoặc thời điểm dữ liệu được đọc khỏi bucket.

### 3.2. `_measurement` — tên measurement

`_measurement` là cột kiểu `string`, chứa tên measurement của điểm. Ví dụ `sensor_readings`, `cpu`, `http_requests`. Một bucket có thể chứa nhiều measurement; lọc `_measurement` để chỉ lấy đúng loại dữ liệu:

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
```

Không nhầm `_measurement` với tên bucket. Bucket là nguồn dữ liệu chỉ định ở `from(bucket: ...)`; measurement là một thuộc tính của từng record bên trong nguồn đó.

### 3.3. `_field` — tên field được biểu diễn

`_field` là cột kiểu `string`, chứa **field key** của record đang xem. Nếu measurement có các field `temperature_c`, `pressure_bar`, `online`, mỗi field được biểu diễn thành các hàng riêng trong mô hình kết quả Flux dạng dài.

Ví dụ:

| `_time` | `_measurement` | `_field` | `_value` |
| --- | --- | --- | --- |
| `08:00:00Z` | `sensor_readings` | `temperature_c` | 38.4 |
| `08:00:00Z` | `sensor_readings` | `pressure_bar` | 2.1 |
| `08:00:00Z` | `sensor_readings` | `online` | true |

Lọc `_field` trước khi thực hiện phép tính để bảo đảm dữ liệu có kiểu phù hợp:

```flux
|> filter(fn: (r) => r._field == "temperature_c")
```

### 3.4. `_value` — giá trị của field

`_value` chứa **giá trị thực** của field tại `_time`. Kiểu của `_value` phụ thuộc field đang được biểu diễn:

| `_field` | Ví dụ `_value` | Kiểu thường gặp |
| --- | --- | --- |
| `temperature_c` | `38.4` | float |
| `packet_count` | `125` | integer |
| `online` | `true` | boolean |
| `state` | `"running"` | string |

Vì nhiều field có thể được truy vấn cùng lúc, các table khác nhau có thể có `_value` với kiểu khác nhau. Không giả định `_value` luôn là float. Ví dụ `mean()` chỉ phù hợp với dữ liệu số; nếu giữ field string hoặc boolean trong stream rồi áp dụng hàm tổng hợp số, truy vấn có thể lỗi kiểu hoặc không có kết quả như mong muốn.

### 3.5. `_start` — biên bắt đầu của truy vấn thời gian

`_start` được `range()` thêm vào, mang giá trị thời điểm bắt đầu của khoảng truy vấn. Đây **không phải timestamp của record**. Với truy vấn `range(start: -1h)`, `_start` đại diện cho mốc một giờ trước thời điểm đánh giá `now()`.

Trong cùng một table, `_start` thường có cùng giá trị ở mọi hàng vì nó là một phần group key. Nếu query chạy cho nhiều khoảng khác nhau hoặc stream được chia nhóm lại, giá trị này có thể khác giữa các table.

### 3.6. `_stop` — biên kết thúc của truy vấn thời gian

`_stop` là biên kết thúc của khoảng `range()`. Nếu không truyền `stop`, `range()` mặc định dùng `now()`. `_stop` cũng không phải timestamp của điểm cuối cùng trong kết quả.

Ví dụ một truy vấn:

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T09:00:00Z,
    )
```

Trong các table được tạo, `_start` là `08:00:00Z`, `_stop` là `09:00:00Z`; `_time` của từng record có thể là `08:05:00Z`, `08:17:10Z` hoặc một thời điểm bất kỳ nằm trong khoảng đó.

## 4. Phân biệt `_time` với `_start` và `_stop`

Đây là nhầm lẫn phổ biến nhất khi đọc kết quả Flux:

| Cột | Trả lời câu hỏi | Thay đổi theo từng hàng? |
| --- | --- | --- |
| `_time` | Điểm đo/sự kiện xảy ra lúc nào? | Thường có |
| `_start` | Khoảng truy vấn bắt đầu ở đâu? | Thường không đổi trong cùng table |
| `_stop` | Khoảng truy vấn kết thúc ở đâu? | Thường không đổi trong cùng table |

Giả sử truy vấn:

```flux
from(bucket: "factory")
    |> range(start: 2026-12-07T08:00:00Z, stop: 2026-12-07T09:00:00Z)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
```

Một phần kết quả minh họa:

| `_start` | `_stop` | `_time` | `_measurement` | `_field` | `_value` |
| --- | --- | --- | --- | --- | ---: |
| 08:00Z | 09:00Z | 08:05Z | sensor_readings | temperature_c | 38.4 |
| 08:00Z | 09:00Z | 08:17Z | sensor_readings | temperature_c | 38.6 |
| 08:00Z | 09:00Z | 08:42Z | sensor_readings | temperature_c | 38.5 |

Ba hàng có cùng `_start`/`_stop` nhưng ba `_time` khác nhau. Nếu biểu đồ vẽ `_start` thay cho `_time`, tất cả điểm có thể bị dồn vào một mốc; nếu dùng `_stop` làm timestamp, dữ liệu sẽ hiển thị ở biên truy vấn thay vì thời điểm đo.

`range()` dùng khoảng **bao gồm start, loại trừ stop**: record có `_time == start` được giữ; record có `_time == stop` bị loại. Quy tắc này giúp nối các cửa sổ liền nhau mà không đếm lặp điểm tại ranh giới.

## 5. Các cột xuất hiện cùng nhau trong một bảng kết quả

Sáu cột hệ thống không hoạt động tách rời. Chúng phối hợp để mô tả **điểm nào**, **thuộc loại dữ liệu nào**, **đo cái gì**, **giá trị bao nhiêu** và **được lấy trong khoảng thời gian nào**.

Giả sử một bucket `factory` có dữ liệu sau:

| `_time` | `_measurement` | `site` | `device_id` | `_field` | `_value` |
| --- | --- | --- | --- | --- | ---: |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | temperature_c | 38.4 |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | pressure_bar | 2.1 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | temperature_c | 38.6 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | pressure_bar | 2.2 |

Đây là cách biểu diễn dạng dài: một hàng chỉ mang một field value. Khi đọc hàng đầu tiên:

- `_time = 08:00:00Z`: phép đo xảy ra lúc 08:00.
- `_measurement = sensor_readings`: điểm thuộc measurement cảm biến.
- `site = plant-a`, `device_id = pump-07`: tag xác định vị trí và thiết bị.
- `_field = temperature_c`: hàng đang mô tả field nhiệt độ.
- `_value = 38.4`: giá trị nhiệt độ tại thời điểm đó.
- `_start` và `_stop`: nếu query dùng `range()`, hai cột này cho biết giới hạn thời gian của query; chúng không phải dữ liệu đo.

Ví dụ truy vấn để tạo bảng:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r.site == "plant-a")
    |> filter(fn: (r) => r.device_id == "pump-07")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> keep(columns: [
        "_start", "_stop", "_time", "_measurement",
        "site", "device_id", "_field", "_value",
    ])
    |> sort(columns: ["_time"])
```

Truy vấn giữ lại sáu cột hệ thống cùng hai tag để người đọc thấy rõ nguồn gốc từng giá trị. `sort()` được đặt ở cuối để sắp thứ tự theo thời gian sau các phép lọc/biến đổi.

## 6. Group key: vì sao Flux chia dữ liệu thành nhiều table?

### 6.1. Group key quyết định ranh giới table

Mỗi table có group key riêng. Với truy vấn InfluxDB thông thường, `from()` trả dữ liệu được nhóm theo series; `range()` thêm `_start` và `_stop` vào group key. Một group key ví dụ:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

Các record trong cùng table có chung `_start`, `_stop`, `_field`, `_measurement`, `site` và `device_id`. `_time` và `_value` thay đổi theo từng record nên không nằm trong group key mặc định.

Điều đó giải thích vì sao hai field của cùng một thiết bị vẫn thường nằm trong hai table khác nhau: `_field` là một phần group key. Tương tự, hai `device_id` khác nhau tạo table riêng vì tag value khác nhau.

### 6.2. `group()` thay đổi cách phân vùng

Hàm `group()` định nghĩa group key mới. Ví dụ gom dữ liệu theo thiết bị và field:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> group(columns: ["site", "device_id", "_field"])
```

Group key đầu ra là các cột `site`, `device_id` và `_field`. `_start` và `_stop` vẫn có thể còn là cột dữ liệu trong record, nhưng không còn thuộc group key mới vì không có trong danh sách `columns`.

Nếu dùng:

```flux
|> group(columns: ["_measurement", "site"])
```

Flux có thể gom các series/field thuộc cùng measurement và site vào một table, miễn schema đầu vào tương thích. Khi đó `_field` có thể thay đổi giữa các hàng; phải chú ý `_value` có thể mang kiểu khác nhau giữa các field. Không gom field float, string và boolean vào cùng phép tính số một cách tùy tiện.

### 6.3. Grouping không tự sắp xếp thời gian

Sau `group()`, không giả định các record luôn được sắp theo `_time`. Nếu bước tiếp theo cần thứ tự thời gian, thêm:

```flux
|> sort(columns: ["_time"])
```

Điều này đặc biệt quan trọng khi dùng hàm xử lý theo thứ tự bản ghi hoặc xuất chuỗi thời gian ra client.

## 7. Lọc và giữ các cột cần thiết

### 7.1. Lọc theo measurement, field và tag

Mỗi cột có vai trò riêng trong `filter()`:

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == "plant-a")
    |> filter(fn: (r) => r.device_id == "pump-07")
```

- `r._measurement`: chọn nhóm dữ liệu.
- `r._field`: chọn đại lượng đo.
- `r.site`, `r.device_id`: chọn tag value.
- `r._time`: có thể dùng để lọc timestamp, nhưng với truy vấn InfluxDB nên ưu tiên `range()` để giới hạn thời gian ở đầu pipeline.
- `r._value`: lọc theo giá trị field, ví dụ `r._value > 38.0`, sau khi đã lọc field số tương ứng.

Ví dụ lọc nhiệt độ cao:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r._value >= 38.0)
```

Lọc `_field` trước khi so sánh `_value` giúp tránh áp điều kiện số lên field string/boolean khác trong cùng measurement.

### 7.2. `keep()` và `drop()` có thể loại cột hệ thống

`keep()` giữ lại danh sách cột; `drop()` loại một số cột. Ví dụ:

```flux
|> keep(columns: ["_time", "_value", "_field", "device_id"])
```

Sau bước này, `_measurement`, `_start` và `_stop` không còn trong bảng kết quả. Nếu downstream cần dùng chúng để nhóm, kiểm tra hoặc hiển thị, đừng loại quá sớm.

Ngược lại:

```flux
|> drop(columns: ["_start", "_stop"])
```

có thể giúp bảng xuất ra gọn hơn khi không cần biên query nữa. Lưu ý thao tác loại cột cũng có thể làm thay đổi group key: cột bị loại không thể tiếp tục phân biệt các table ở đầu ra.

### 7.3. Cột không tồn tại và giá trị null

Không phải measurement nào cũng có mọi tag hoặc field. Khi truy cập cột không có trong record, Flux trả về `null`. Không nên kiểm tra null bằng `r.column == null`; Flux có toán tử `exists` để kiểm tra một giá trị có tồn tại:

```flux
|> filter(fn: (r) => exists r.device_id)
```

Nếu pipeline xử lý nhiều measurement có schema khác nhau, hãy kiểm tra sự tồn tại của tag/field trước khi dùng trong biểu thức. Một phép so sánh với `null` có thể cho kết quả chưa xác định thay vì `true` hoặc `false`.

## 8. Chuyển dạng dài sang dạng rộng bằng `pivot()`

### 8.1. Vì sao cần pivot?

Flux thường trả về dữ liệu dạng dài: `_field` chứa tên field, `_value` chứa giá trị. Với cảm biến có `temperature_c` và `pressure_bar`, hai phép đo tại cùng timestamp nằm ở các hàng khác nhau. Một số biểu đồ, bảng báo cáo hoặc phép tính cần một hàng có nhiều cột field; khi đó dùng `pivot()`.

Ví dụ:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> filter(fn: (r) => r.site == "plant-a")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
```

`pivot()` dùng:

- `rowKey`: cột xác định một hàng đầu ra, thường là `_time`.
- `columnKey`: giá trị trong cột `_field` trở thành tên cột mới.
- `valueColumn`: giá trị của cột `_value` được đặt vào ô tương ứng.

Kết quả minh họa:

| `_time` | `_measurement` | `site` | `device_id` | `temperature_c` | `pressure_bar` |
| --- | --- | --- | --- | ---: | ---: |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | 38.4 | 2.1 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | 38.6 | 2.2 |

Sau pivot, `_field` và `_value` được dùng để tạo các cột field riêng; chúng không còn đóng vai trò hai cột dài trong kết quả đã pivot. `_time`, `_measurement` và tag columns có thể vẫn còn để định danh hàng.

### 8.2. Chọn row key phù hợp

Nếu có nhiều thiết bị, chỉ dùng `_time` làm `rowKey` có thể không đủ để phân biệt các record cùng thời điểm thuộc những tag set khác nhau. Group key/tag columns có thể giữ các thiết bị trong các table riêng; nhưng khi đã regroup trước pivot, phải đảm bảo khóa hàng bao gồm đủ thông tin định danh như `_time`, `site`, `device_id` nếu cần.

Ví dụ khi muốn pivot trong từng thiết bị:

```flux
|> group(columns: ["_measurement", "site", "device_id"])
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value",
)
```

Group key ở đây tách table theo measurement và tag set của thiết bị; trong mỗi table, `_time` xác định hàng và `_field` xác định cột giá trị.

### 8.3. Không phải field nào cũng có giá trị ở mọi timestamp

Nếu cảm biến gửi nhiệt độ mỗi 10 giây nhưng áp suất chỉ mỗi 30 giây, sau pivot một số ô có thể là `null` vì không có record field tương ứng tại timestamp đó. `pivot()` không tự nội suy hay tạo giá trị đo còn thiếu. Muốn đồng bộ tần suất, cần xác định quy tắc nghiệp vụ riêng như window/aggregate, fill hoặc join; không được coi `null` là số 0.

## 9. `range()` tạo `_start` và `_stop` như thế nào?

### 9.1. `from()` chọn nguồn, `range()` giới hạn thời gian

Truy vấn Flux cho InfluxDB OSS 2.x thường bắt đầu bằng:

```flux
from(bucket: "factory")
    |> range(start: -1h)
```

`from()` chọn bucket; `range()` bắt buộc giới hạn khoảng thời gian cho truy vấn InfluxDB. Tham số `start` là bắt buộc; `stop` mặc định là `now()`. Có thể dùng thời gian tương đối, thời điểm tuyệt đối hoặc Unix timestamp theo giây:

```flux
// Một giờ gần nhất
|> range(start: -1h)

// Một khoảng thời gian tuyệt đối
|> range(
    start: 2026-12-07T08:00:00Z,
    stop: 2026-12-07T09:00:00Z,
)

// Unix timestamp tính theo giây
|> range(start: 1796630400, stop: 1796634000)
```

`range()` cần cột `_time` kiểu `time`. Các hàng có `_time` null bị loại; table không còn record nào trong khoảng cũng bị loại khỏi stream. Hàm thêm hai cột `_start` và `_stop`, đồng thời thêm chúng vào group key và điều chỉnh giá trị group key theo khoảng thời gian mới.

### 9.2. `_start`/`_stop` là biên của range, không phải min/max của dữ liệu

Giả sử query dùng `range(start: -1h, stop: now())`, nhưng thiết bị chỉ gửi một điểm ở giữa giờ. `_start` vẫn là mốc bắt đầu truy vấn, `_stop` vẫn là mốc kết thúc truy vấn. Chúng không tự đổi thành timestamp của điểm đầu và điểm cuối được tìm thấy.

Muốn tìm thời điểm dữ liệu đầu/cuối thực tế, phải dùng phép xử lý trên `_time` như `first()`/`last()` hoặc `min()`/`max()` phù hợp. Không lấy `_start` làm thời điểm bản ghi đầu tiên.

### 9.3. Khi nào `_start` và `_stop` không còn trong kết quả?

Hai cột này được thêm bởi `range()`, nhưng các transformation sau đó có thể loại chúng:

- `keep(columns: [...])` chỉ giữ cột được liệt kê.
- `drop(columns: [...])` loại cột chỉ định.
- `group(columns: [...])` thay đổi group key; `_start`/`_stop` có thể còn trong schema nhưng không còn là group key nếu không được liệt kê.
- `pivot()` có thể thay đổi hình dạng bảng và tập cột theo cấu hình pivot.

Vì vậy, nếu query sau `keep()` không còn `_start`/`_stop`, đó không có nghĩa `range()` không chạy. Hãy kiểm tra toàn bộ pipeline và vị trí transformation làm thay đổi schema.

## 10. Bài thực hành: đọc và biến đổi sáu cột

Lab dùng InfluxDB OSS 2.x, bucket `factory` và dữ liệu cảm biến đã có. Thay tên bucket, measurement, tag và field theo môi trường thực tế. Các truy vấn chỉ đọc dữ liệu.

### Bước 1 — Xem cấu trúc gốc sau `from()` và `range()`

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> limit(n: 10)
```

Quan sát:

1. `_time` là timestamp của từng record.
2. `_measurement` là tên measurement.
3. `_field` cho biết field key đang được biểu diễn.
4. `_value` chứa giá trị có kiểu.
5. `_start` và `_stop` có cùng giá trị trong các hàng cùng table.
6. Các tag như `site`, `device_id` có tên cột riêng.

### Bước 2 — Chỉ lấy một measurement và một field

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> keep(columns: [
        "_start", "_stop", "_time",
        "_measurement", "_field", "_value",
        "site", "device_id",
    ])
```

Giải thích vì sao `_value` ở đây là số, và vì sao `site`/`device_id` vẫn hiện dù không bắt đầu bằng dấu gạch dưới.

### Bước 3 — So sánh hai tag set

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> group(columns: ["site", "device_id", "_field"])
```

Kiểm tra group key đầu ra và giải thích vì sao `pump-07` và `pump-08` nằm ở các table khác nhau.

### Bước 4 — Chuyển sang bảng rộng

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> group(columns: ["_measurement", "site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

Đối chiếu số hàng trước và sau pivot. Hai field cùng timestamp có thể được đặt trên một hàng; nếu một field không có điểm tại timestamp đó, ô tương ứng có thể là null.

### Bước 5 — Giải thích tình huống

Một dashboard hiển thị tất cả điểm ở cùng một thời điểm dù cảm biến gửi cách nhau 10 giây. Người viết query đang chọn `_start` làm trục thời gian.

**Cách sửa:** dùng `_time` làm timestamp của điểm. `_start` chỉ là biên bắt đầu của khoảng truy vấn; `_stop` chỉ là biên kết thúc. Sau `pivot()`, vẫn giữ `_time` trong kết quả để biểu đồ có trục thời gian chính xác.

## 11. Lỗi thường gặp khi đọc sáu cột

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
| --- | --- | --- |
| Tất cả điểm bị dồn về một mốc | Dùng `_start` hoặc `_stop` làm timestamp | Dùng `_time` cho thời điểm từng record |
| Không hiểu vì sao query có nhiều table | Mỗi measurement/tag set/field có group key khác nhau | Xem group key; kiểm tra `_field` và tag columns |
| `mean()` báo lỗi kiểu | `_value` đang chứa string/boolean hoặc nhiều kiểu field | Lọc `_field` số trước khi aggregate |
| Sau `keep()` không còn `_measurement` hoặc `_start` | Cột không nằm trong danh sách giữ lại | Thêm cột cần dùng vào `keep()` |
| Sau `group()` thứ tự thời gian thay đổi | `group()` không bảo đảm sort theo `_time` | Thêm `sort(columns: ["_time"])` |
| `pivot()` tạo ô null | Không có field record tại timestamp tương ứng | Xác minh tần suất nguồn; chọn quy tắc window/fill/join nếu nghiệp vụ cần |
| Một thiết bị biến mất sau pivot | Group key/row key không giữ đủ tag định danh hoặc filter loại mất record | Giữ tag trong group key hoặc bổ sung tag vào row key khi phù hợp |
| `_start`/`_stop` không thấy | Chưa gọi `range()` hoặc transformation đã loại cột | Kiểm tra `range()`, `keep()`, `drop()`, `pivot()` |
| `_measurement` không phải tên bucket | Nhầm nguồn dữ liệu với measurement bên trong bucket | Kiểm tra tham số `from(bucket: ...)` và giá trị `_measurement` riêng |
| `_value` không phải số | Field được lưu kiểu string/boolean hoặc query chưa lọc `_field` | Kiểm tra `_field` và kiểu field trước khi tính toán |

### 11.1. Quy trình kiểm tra nhanh

1. Xác nhận đúng bucket trong `from()`.
2. Đặt `range()` ngay sau `from()` và kiểm tra khoảng start/stop.
3. Lọc `_measurement`, rồi `_field`.
4. Kiểm tra `_time` và `_value` trong kết quả thô trước khi pivot hoặc aggregate.
5. Xem tag columns và group key để hiểu vì sao dữ liệu chia thành nhiều table.
6. Chỉ dùng `keep()`, `drop()`, `group()` và `pivot()` sau khi đã xác định rõ cột cần giữ.
7. Nếu kết quả dùng cho biểu đồ, xác nhận trục thời gian là `_time`.

## 12. Tài liệu chính thức để kiểm chứng

1. [Query InfluxDB with Flux](https://docs.influxdata.com/flux/v0/query-data/influxdb/): cấu trúc kết quả từ `from()`/`range()` và sáu cột hệ thống.
2. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/): record, column, table, stream, group key và null.
3. [range() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/): `_start`, `_stop`, điều kiện lọc `_time`, start-inclusive/stop-exclusive.
4. [Group data in InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/): group key và cách `group()` phân vùng table.
5. [Process data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/process/): group, pivot và chuyển dữ liệu dạng dài thành dạng rộng.
6. [InfluxDB data elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/): timestamp, measurement, tag, field và mô hình điểm dữ liệu.

**Ghi nhớ:** `_time` là thời điểm của từng điểm; `_measurement` là tên measurement; `_field` là tên field; `_value` là giá trị field; `_start` và `_stop` là hai biên do `range()` đưa vào kết quả. Tag columns giữ tên tag gốc. Group key quyết định stream được chia thành những table nào; `pivot()` có thể đổi dạng dài thành dạng rộng. Khi đọc hoặc biến đổi Flux, hãy giữ đúng vai trò từng cột thay vì coi sáu cột này là những timestamp hay giá trị có thể thay thế cho nhau.
