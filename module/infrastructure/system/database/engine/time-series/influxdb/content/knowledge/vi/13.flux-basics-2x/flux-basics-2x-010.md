# first(), last(), findRecord() và lấy giá trị đơn

## Mục tiêu: chọn bản ghi đầu/cuối và đưa kết quả Flux về record hoặc scalar

Trong hệ thống giám sát, nhiều câu hỏi không cần toàn bộ chuỗi thời gian. Người vận hành chỉ cần biết cảm biến gửi **giá trị đầu tiên** trong ca, **giá trị mới nhất** của từng thiết bị, hoặc lấy một con số từ truy vấn để dùng tiếp trong phép tính. Flux cung cấp ba hàm quan trọng cho các tác vụ này:

- `first()` chọn bản ghi đầu tiên có giá trị hợp lệ trong mỗi input table.
- `last()` chọn bản ghi cuối cùng có giá trị hợp lệ trong mỗi input table.
- `findRecord()` tìm table theo group key rồi lấy một hàng ở vị trí chỉ định dưới dạng record.

Sau khi có record hoặc array, có thể truy cập một trường như `_value` để lấy giá trị đơn (scalar). Đây là bước cần thiết khi muốn dùng kết quả truy vấn làm biến trong một Flux script khác, hoặc muốn trả một giá trị đã trích xuất thành một bảng kết quả.

Bài này thuộc chương **Flux cơ bản (2.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Các ví dụ dùng Flux trong InfluxDB OSS 2.x; cú pháp kết nối bucket và cách chạy query phụ thuộc môi trường, còn ý nghĩa của các hàm được giải thích theo mô hình stream-of-tables của Flux.

Sau bài học, bạn có thể phân biệt lựa chọn đầu/cuối theo từng table với lựa chọn toàn cục, dùng predicate của `findRecord()` đúng theo group key, lấy giá trị từ record/array, xử lý kết quả rỗng và tránh nhầm bản ghi cuối với giá trị lớn nhất hoặc lần ghi cuối cùng.

## 1. Trước hết: Flux xử lý stream gồm nhiều table

Một truy vấn `from()` thường không trả về một bảng phẳng duy nhất. Flux biểu diễn kết quả thành **stream of tables**. Mỗi table có schema, các hàng và một **group key** xác định nhóm dữ liệu mà table đại diện.

Với dữ liệu InfluxDB, group key thường chứa các cột nhận diện series như:

- `_measurement`: measurement.
- `_field`: tên field đang được truy vấn.
- Các tag như `site`, `device`, `line`.

Ví dụ một bucket có nhiệt độ của hai cảm biến:

| _time | _measurement | _field | site | device | _value |
|---|---|---|---|---|---:|
| 08:00 | environment | temperature_c | plant-a | sensor-01 | 26.1 |
| 08:01 | environment | temperature_c | plant-a | sensor-01 | 26.4 |
| 08:02 | environment | temperature_c | plant-a | sensor-01 | 26.2 |
| 08:00 | environment | temperature_c | plant-a | sensor-02 | 27.0 |
| 08:01 | environment | temperature_c | plant-a | sensor-02 | 27.3 |
| 08:02 | environment | temperature_c | plant-a | sensor-02 | 27.1 |

Flux thường tách dữ liệu trên thành hai table, mỗi table đại diện một group key khác nhau:

```text
Table A: _measurement=environment, _field=temperature_c,
         site=plant-a, device=sensor-01
08:00  26.1
08:01  26.4
08:02  26.2

Table B: _measurement=environment, _field=temperature_c,
         site=plant-a, device=sensor-02
08:00  27.0
08:01  27.3
08:02  27.1
```

Các transformation và selector thường xử lý từng table độc lập. Vì vậy, `first()` trên stream này trả **hai hàng**: hàng đầu của sensor-01 và hàng đầu của sensor-02. Nó không tự gộp toàn bộ thiết bị để chọn một hàng đầu tiên duy nhất.

Đây là nguyên tắc nền tảng của bài: hãy xác định dữ liệu đang có bao nhiêu table và group key của chúng trước khi quyết định muốn lấy đầu/cuối theo từng thiết bị hay trên toàn bộ tập dữ liệu.

## 2. Dùng first() để lấy bản ghi đầu tiên

`first()` trả về bản ghi đầu tiên có giá trị khác null trong **mỗi input table**. Hàm giữ toàn bộ các cột của hàng được chọn, gồm timestamp, tags, field name và field value.

### 2.1. Cú pháp và ví dụ cơ bản

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> first()
```

Kết quả là một hàng đầu tiên cho mỗi table/series còn lại sau filter. Nếu bucket có nhiều thiết bị, query có thể trả nhiều hàng, mỗi hàng mang tag thiết bị tương ứng.

`first()` có tham số `column` tùy chọn; mặc định là `_value`:

```flux
data
    |> first(column: "_value")
```

Nếu chỉ định một cột khác, hàm dùng cột đó để xác định hàng có giá trị hợp lệ. Thông thường dữ liệu InfluxDB được pivot chưa thực hiện, nên `_value` là cột cần chọn.

### 2.2. Dữ liệu nào được xem là đầu tiên?

`first()` tuân theo **thứ tự hàng đang có trong từng table**. Trong truy vấn InfluxDB thông thường, dữ liệu được trả theo thời gian tăng dần, vì vậy hàng đầu thường là point sớm nhất trong khoảng `range()`. Tuy nhiên, các transformation như `sort()` hoặc `group()` có thể thay đổi thứ tự hoặc cấu trúc table.

Nếu cần bảo đảm thứ tự thời gian tăng dần trước khi chọn:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"])
    |> first()
```

Ví dụ này làm rõ ý định: chọn timestamp nhỏ nhất trong mỗi table. `sort()` sắp xếp hàng bên trong từng table; nó không gộp các table thành một.

### 2.3. first() không phải min()

Hai hàm trả lời hai câu hỏi khác nhau:

| Hàm | Chọn theo | Ví dụ |
|---|---|---|
| `first()` | Vị trí/thứ tự hàng đầu vào | Nhiệt độ ở lần đo đầu tiên |
| `min()` | Giá trị nhỏ nhất của cột | Nhiệt độ thấp nhất trong ca |

Giả sử các giá trị theo thời gian là `26.1, 29.4, 24.8`:

- `first()` trả `26.1`.
- `min()` trả `24.8`.

Không dùng `first()` để tìm giá trị nhỏ nhất hoặc dùng `min()` để tìm lần đo đầu tiên. Khi cần biết **thời điểm** của cực trị, cần chọn hàm/chuỗi transformation giữ lại record tương ứng, không chỉ giá trị số.

## 3. Dùng last() để lấy bản ghi cuối cùng

`last()` trả về bản ghi cuối cùng có giá trị khác null trong **mỗi input table**. Nếu table được sắp xếp theo thời gian tăng dần, kết quả thường là lần đo mới nhất của từng series.

### 3.1. Cú pháp cơ bản

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> last()
```

Nếu có 200 cảm biến và mỗi cảm biến tương ứng một table, kết quả có thể có tối đa 200 hàng: mỗi cảm biến một bản ghi cuối trong khoảng một giờ, với điều kiện table có dữ liệu hợp lệ.

### 3.2. Thứ tự đầu vào quyết định last()

`last()` không tìm timestamp lớn nhất bằng cách bỏ qua thứ tự. Nó lấy hàng cuối theo **thứ tự hiện tại** của table. Với dữ liệu InfluxDB chưa bị sắp xếp lại, thứ tự thời gian mặc định thường là tăng dần. Nếu pipeline có thao tác làm thay đổi thứ tự, hãy sắp xếp tường minh:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"])
    |> last()
```

Có thể viết tương đương bằng cách sắp xếp giảm dần rồi lấy hàng đầu:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

Hai cách trên chọn timestamp mới nhất trong mỗi table. `sort()` có thể cần sắp xếp nhiều hàng, nên chỉ thêm khi pipeline trước đó có thể làm mất thứ tự hoặc khi cần thể hiện rõ logic truy vấn.

### 3.3. last() mặc định bỏ qua giá trị null

Tham số `column` mặc định là `_value`. Nếu hàng cuối cùng có `_value = null`, `last()` lùi về hàng trước đó có `_value` khác null. Điều này hữu ích khi muốn lấy **giá trị đo hợp lệ gần nhất**, nhưng không tương đương với lấy hàng có timestamp mới nhất bất kể field value.

Nếu cần hàng cuối cùng theo timestamp dù `_value` có thể null, có thể chọn cột timestamp làm cột kiểm tra:

```flux
data
    |> last(column: "_time")
```

Vì `_time` của một point hợp lệ thường không null, selector có thể giữ hàng cuối theo thời gian ngay cả khi field value của hàng đó là null. Chỉ dùng cách này khi pipeline thực sự có thể tạo giá trị null và nghiệp vụ cần giữ lại hàng đó.

### 3.4. last() không phải max()

| Hàm | Chọn theo | Ví dụ |
|---|---|---|
| `last()` | Hàng cuối theo thứ tự đầu vào | Giá trị đo mới nhất |
| `max()` | Giá trị số lớn nhất | Nhiệt độ cao nhất |

Với chuỗi `26.1, 29.4, 24.8` theo thời gian:

- `last()` trả `24.8`.
- `max()` trả `29.4`.

Nếu câu hỏi là “thiết bị hiện đang báo bao nhiêu?”, dùng `last()`. Nếu câu hỏi là “nhiệt độ cao nhất trong ca là bao nhiêu?”, dùng `max()`.

## 4. Chọn đầu/cuối theo từng thiết bị hay trên toàn bộ dữ liệu?

Sự khác biệt này đến từ group key. `first()` và `last()` chạy riêng trên mỗi table; muốn thay đổi cấp nhóm, phải thay đổi group key trước selector.

### 4.1. Mỗi thiết bị một giá trị mới nhất

Giữ group key mặc định sau khi lọc measurement và field:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> last()
```

Kết quả giữ riêng các tag như `device`. Đây là mẫu phù hợp cho bảng trạng thái “nhiệt độ mới nhất của từng cảm biến”.

### 4.2. Một giá trị mới nhất trên toàn site

Nếu muốn một bản ghi mới nhất chung cho cả site, cần gộp các table rồi sắp xếp:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

`group()` không có danh sách cột sẽ bỏ group key và hợp nhất dữ liệu thành một table. Sau đó `sort(desc: true)` đưa timestamp mới nhất lên đầu và `first()` lấy đúng một hàng. Ví dụ đã lọc một measurement/field có kiểu dữ liệu thống nhất trước khi gộp để tránh trộn các cột `_value` có kiểu khác nhau.

### 4.3. Một giá trị mới nhất cho mỗi site

Muốn gộp các thiết bị nhưng vẫn giữ từng site:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

`group(columns: ["site"])` tạo một table cho mỗi site. Mỗi table chứa point của các thiết bị trong site đó; sort giảm dần rồi first chọn cảm biến có point mới nhất trong site. Nhớ rằng `group()` có thể làm mất thứ tự hàng, vì vậy đặt `sort()` sau `group()` trước khi dùng selector.

### 4.4. Sơ đồ lựa chọn

```mermaid
flowchart TD
    A["Stream từ from()"] --> B["range() và filter()"]
    B --> C{"Muốn kết quả ở cấp nào?"}
    C -->|"Mỗi series/thiết bị"| D["Giữ group key hiện tại"]
    C -->|"Mỗi site"| E["group(columns: [site])"]
    C -->|"Toàn bộ tập dữ liệu"| F["group()"]
    D --> G["sort theo _time nếu cần"]
    E --> G
    F --> G
    G --> H["first() hoặc last()/first(desc)"]
```

## 5. findRecord(): tìm table bằng group key và lấy một hàng

`findRecord()` trích xuất một hàng từ stream-of-tables và trả về hàng đó dưới dạng **record**. Hàm nhận ba thông tin:

- `fn`: predicate kiểm tra group key của từng table.
- `idx`: chỉ số hàng cần lấy, bắt đầu từ 0.
- Input stream: stream chứa các table cần tìm.

Hàm chọn **table đầu tiên khớp predicate**, sau đó lấy hàng tại `idx` trong table đó. `fn` không được chạy trên từng row; tham số `key` là record chứa các giá trị trong **group key** của table.

### 5.1. Lấy hàng đầu của một thiết bị cụ thể

```flux
latestInfo =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findRecord(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            idx: 0,
        )

latestInfo
```

Nếu table của sensor-01 có dữ liệu, record có thể chứa:

```text
{
    _time: 2026-12-07T08:59:00Z,
    _measurement: "environment",
    _field: "temperature_c",
    site: "plant-a",
    device: "sensor-01",
    _value: 26.8
}
```

Có thể truy cập từng thuộc tính:

```flux
latestInfo._value
latestInfo._time
latestInfo.device
```

`latestInfo._value` là giá trị nhiệt độ; `latestInfo._time` là thời điểm của hàng được chọn. Đây là record, nên có thể dùng cả giá trị và metadata của hàng mà không cần truy vấn lại.

### 5.2. Predicate phải xác định đúng group key

Một lỗi phổ biến là viết:

```flux
data
    |> findRecord(fn: (key) => true, idx: 0)
```

Predicate `true` khớp mọi table. Vì thứ tự table không được đảm bảo, hàm có thể lấy table bất kỳ trong stream. Điều này chỉ an toàn khi input đã được lọc/biến đổi để chắc chắn chỉ còn một table.

Tốt hơn, chọn table theo tag và field nằm trong group key:

```flux
data
    |> findRecord(
        fn: (key) =>
            key._field == "temperature_c" and
            key.site == "plant-a" and
            key.device == "sensor-01",
        idx: 0,
    )
```

Chỉ kiểm tra những key thực sự có trong group key. Nếu một cột đã bị loại khỏi group key bằng `group()` hoặc chưa được giữ trong dữ liệu đầu vào, không thể giả định `key.column` đó tồn tại.

### 5.3. idx là chỉ số hàng, không phải chỉ số table

`idx: 0` lấy hàng đầu tiên của table đã khớp. `idx: 1` lấy hàng thứ hai; `idx: 2` lấy hàng thứ ba. Chỉ số bắt đầu từ 0.

Nếu muốn lấy hàng mới nhất, đừng mặc định `idx: -1` hoặc chọn một chỉ số lớn. Hãy sắp xếp table theo `_time` giảm dần rồi lấy `idx: 0`:

```flux
latestRow =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c" and
            r.device == "sensor-01"
        )
        |> sort(columns: ["_time"], desc: true)
        |> findRecord(
            fn: (key) => key.device == "sensor-01",
            idx: 0,
        )
```

### 5.4. findRecord() có thể trả record rỗng

Theo hợp đồng của hàm, `findRecord()` trả **empty record** nếu:

- Không có table nào khớp predicate.
- `idx` nằm ngoài phạm vi số hàng của table đã chọn.

Đây không phải record chứa các giá trị mặc định. Nếu truy cập một thuộc tính không có trong record, script có thể lỗi do thiếu label. Vì vậy:

- Lọc đúng measurement/field/time và tag trước khi gọi.
- Đảm bảo table có hàng ở vị trí cần lấy.
- Nếu kết quả có thể rỗng, cân nhắc `findColumn()` và kiểm tra độ dài array trước khi truy cập phần tử.

## 6. Lấy giá trị đơn (scalar) từ kết quả Flux

Flux query API của InfluxDB 2.x trả về **stream of tables**, không trả một scalar thô như một số SQL client. Để lấy một giá trị đơn trong script, trước hết trích xuất array hoặc record, sau đó tham chiếu giá trị bên trong.

### 6.1. Lấy một cột thành array bằng findColumn()

`findColumn()` tương tự `findRecord()` nhưng trích toàn bộ giá trị của một cột từ table đầu tiên khớp predicate, trả về array:

```flux
temperatures =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )

temperatures
```

Kết quả có thể là:

```text
[26.1, 26.4, 26.2, 26.8]
```

Array dùng chỉ số bắt đầu từ 0:

```flux
firstTemperature = temperatures[0]
lastTemperature = temperatures[3]
```

Nếu cần hàng đầu/cuối thay vì toàn bộ array, có thể đặt `first()` hoặc `last()` trước `findColumn()`:

```flux
latestTemperatureValues =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )
```

Sau `last()`, table phù hợp chỉ còn một hàng; array kết quả thường có một phần tử.

### 6.2. Kiểm tra array rỗng trước khi truy cập

`findColumn()` trả array rỗng nếu không tìm thấy table phù hợp hoặc cột không tồn tại. Truy cập `values[0]` khi array rỗng sẽ gây lỗi index.

Dùng `length()` để kiểm tra:

```flux
values =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-99",
            column: "_value",
        )

hasValue = length(arr: values) > 0
temperature =
    if hasValue then
        values[0]
    else
        -999.0
```

Trong ví dụ, `-999.0` chỉ là sentinel minh họa. Trong ứng dụng thật, không được coi sentinel đó là nhiệt độ đo. Luôn giữ cờ `hasValue` hoặc dùng kiểu kết quả riêng để phân biệt “không có dữ liệu” với “giá trị đo bằng 0”.

### 6.3. Lấy scalar từ record của findRecord()

Nếu đã xác định chắc chắn table và hàng tồn tại:

```flux
latest =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c" and
            r.device == "sensor-01"
        )
        |> last()
        |> findRecord(
            fn: (key) => key.device == "sensor-01",
            idx: 0,
        )

latestTemperature = latest._value
latestTemperature
```

`latestTemperature` là scalar trong môi trường Flux script. Tuy nhiên, nếu chạy query qua `/api/v2/query`, UI hoặc `influx query`, endpoint vẫn yêu cầu kết quả dạng stream-of-tables; một scalar đứng riêng không phải định dạng output mà API này trả trực tiếp.

### 6.4. Đưa scalar trở lại stream-of-tables

Muốn hiển thị giá trị đơn trong InfluxDB UI/API/CLI, bọc nó trong một record rồi dùng `array.from()`:

```flux
import "array"

array.from(
    rows: [
        {
            has_value: hasValue,
            temperature_c: temperature,
        },
    ],
)
```

Kết quả là một table có một hàng, gồm cờ có dữ liệu và giá trị. Nếu chỉ cần hiển thị biểu diễn của array hoặc record để debug, có thể dùng `display()`:

```flux
import "array"

array.from(
    rows: [
        {
            output: display(v: temperatures),
        },
    ],
)
```

`display()` biến giá trị thành dạng hiển thị văn bản; phù hợp debug hoặc trình bày, không nên dùng thay cho cột số có kiểu nếu downstream cần tiếp tục tính toán.

## 7. Phân biệt findRecord(), findColumn() và getRecord()

Ba hàm có vai trò gần nhau nhưng nhận đầu vào và trả đầu ra khác nhau:

| Hàm | Đầu vào | Đầu ra | Khi nào dùng |
|---|---|---|---|
| `findRecord()` | Stream of tables + predicate group key + index | Một record từ hàng đã chọn | Cần nhiều cột của một hàng |
| `findColumn()` | Stream of tables + predicate group key + tên cột | Array các giá trị của cột | Cần một dãy scalar hoặc một giá trị theo index |
| `getRecord()` | Một table đã được chọn + index | Một record | Đã có table đơn và cần lấy hàng theo vị trí |

Ví dụ `getRecord()` thường được dùng sau một thao tác tìm table như `tableFind()`. Khác với `findRecord()`, `getRecord()` nhận một table đã chọn; nếu index ngoài phạm vi, hàm trả lỗi. `findRecord()` gộp thao tác chọn table theo group key và lấy row, đồng thời trả empty record khi không tìm được table hoặc index.

### Khi nào chọn hàm nào?

- Cần timestamp, tag và value cùng lúc: chọn `findRecord()`.
- Chỉ cần các giá trị của `_value` để lấy phần tử thứ 0 hoặc tính tiếp: chọn `findColumn()`.
- Đã có một table duy nhất từ `tableFind()`: có thể dùng `getRecord()`.
- Không chắc kết quả có dữ liệu: `findColumn()` thuận tiện vì array rỗng có thể kiểm tra bằng `length()`.

## 8. Các lỗi logic thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| `first()` trả nhiều hàng | Input có nhiều table/group key | Xác định muốn từng series hay toàn cục; dùng `group()`/`group(columns:)` nếu cần đổi cấp nhóm |
| `last()` không trả hàng có timestamp mới nhất | Thứ tự table đã bị thay đổi | `sort(columns: ["_time"])` rồi dùng `last()` hoặc sort giảm dần rồi `first()` |
| `last()` trả giá trị cũ hơn hàng cuối | Hàng cuối có `_value` null nên selector bỏ qua | Dùng `last(column: "_time")` nếu cần giữ hàng cuối bất kể value |
| `first()` trả số nhỏ hơn mong đợi | Nhầm first với min | Dùng `min()` để tìm cực tiểu |
| `last()` trả số nhỏ hơn max | Nhầm last với max | Dùng `max()` để tìm cực đại |
| `findRecord()` lấy sai thiết bị | Predicate quá rộng như `key => true` | Kiểm tra group key và thêm tag/field key phân biệt |
| `findRecord()` trả record rỗng | Không có table khớp hoặc index ngoài phạm vi | Kiểm tra filter, predicate và số hàng; tránh truy cập field trên record rỗng |
| `findColumn()` trả array rỗng | Không có table khớp hoặc tên cột sai | Kiểm tra group key/cột; dùng `length()` trước khi lấy phần tử |
| `values[0]` gây lỗi | Array không có phần tử | Kiểm tra `length(arr: values) > 0` trước khi index |
| `findRecord(fn: (key) => true)` không ổn định | Có nhiều table và thứ tự table không được bảo đảm | Lọc về một table hoặc predicate cụ thể |
| `idx: 1` trả hàng không mong muốn | Hiểu nhầm idx là chỉ số table hoặc timestamp | Nhớ idx là vị trí hàng, bắt đầu từ 0, trong table đã khớp |
| UI không hiển thị scalar | Query trả raw scalar thay vì table | Dùng `array.from()` để bọc giá trị thành một hàng |
| Kết quả mới nhất khác dashboard | Dashboard dùng range khác hoặc tag filter khác | Đồng bộ `range()`, filter, group key và timezone |

## 9. Quy trình xây dựng truy vấn an toàn

Khi viết query lấy đầu/cuối hoặc scalar, đi theo trình tự sau:

1. **Giới hạn nguồn:** chọn đúng bucket, measurement và field bằng `from()`, `range()`, `filter()`.
2. **Xác định cấp nhóm:** giữ group key mặc định cho từng series; dùng `group(columns:)` để nhóm theo site; dùng `group()` để gộp toàn bộ.
3. **Ổn định thứ tự:** nếu pipeline có thể thay đổi thứ tự, dùng `sort(columns: ["_time"])` trước selector.
4. **Chọn record:** dùng `first()`/`last()` để lấy một hàng mỗi table; hoặc `findRecord()` khi cần chọn một table cụ thể.
5. **Trích giá trị:** dùng `record._value` hoặc `findColumn()` và index array.
6. **Xử lý rỗng:** kiểm tra table/array có kết quả; không giả định query luôn có dữ liệu.
7. **Định dạng output:** nếu cần trả scalar qua InfluxDB query API, bọc vào table bằng `array.from()`.
8. **Kiểm chứng:** chạy với một thiết bị có dữ liệu, một thiết bị không có dữ liệu và một khoảng thời gian rỗng.

## 10. Bài thực hành: trạng thái đầu ca và mới nhất của cảm biến

### Tình huống

Bucket `factory_metrics` lưu measurement `environment`, field `temperature_c` và tags `site`, `line`, `device`. Dashboard cần:

- Giá trị đầu tiên của mỗi cảm biến trong 8 giờ vừa qua.
- Giá trị mới nhất của mỗi cảm biến.
- Một giá trị mới nhất chung của toàn site `plant-a`.
- Một scalar nhiệt độ của cảm biến `sensor-01` để dùng trong biểu thức Flux.

### A. Đầu tiên của từng cảm biến

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> first()
```

### B. Mới nhất của từng cảm biến

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> last()
```

### C. Mới nhất chung của site

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

### D. Trích scalar của sensor-01 và trả thành một hàng

```flux
import "array"

values =
    from(bucket: "factory_metrics")
        |> range(start: -8h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )

hasValue = length(arr: values) > 0
temperature = if hasValue then values[0] else -999.0

array.from(
    rows: [
        {
            device: "sensor-01",
            has_value: hasValue,
            temperature_c: temperature,
        },
    ],
)
```

Ở ví dụ D, `findColumn()` chỉ chọn table có group key khớp site và device. Sau `last()`, array thường có một phần tử. Nếu không có dữ liệu, `has_value` là false; giá trị sentinel không được diễn giải là phép đo thật.

### Câu hỏi tự đánh giá

1. Nếu có 50 thiết bị và giữ nguyên group key, `last()` thường trả bao nhiêu hàng?
2. Muốn chỉ lấy một hàng mới nhất trong toàn site, cần làm gì trước `first()`?
3. Predicate của `findRecord()` nhận record của row hay group key?
4. `idx: 0` có nghĩa gì?
5. `findColumn()` không tìm thấy table thì trả gì?
6. Vì sao query API không trả trực tiếp một scalar đơn?

**Đáp án:**

1. Tối đa 50 hàng, mỗi table/series có dữ liệu hợp lệ trả một hàng.
2. Gộp table bằng `group()`, sắp xếp `_time` giảm dần, rồi `first()`.
3. Nhận record group key của từng table.
4. Lấy hàng đầu tiên của table khớp.
5. Array rỗng.
6. InfluxDB `/api/v2/query` và các client tương ứng trả stream-of-tables; muốn xuất scalar phải bọc nó thành một table.

## 11. Checklist trước khi dùng trong dashboard/script

- [ ] Đã xác định query có bao nhiêu table và group key gồm những cột nào.
- [ ] Đã xác định cần đầu/cuối cho từng series, từng site hay toàn bộ dữ liệu.
- [ ] Đã lọc đúng measurement, field, tag và time range.
- [ ] Đã bảo đảm thứ tự hàng trước `first()`/`last()` nếu pipeline có thể thay đổi thứ tự.
- [ ] Không nhầm `first()/last()` với `min()/max()`.
- [ ] Đã hiểu `first()/last()` mặc định bỏ qua hàng có giá trị null trong cột được kiểm tra.
- [ ] Predicate `findRecord()` chỉ rõ group key cần chọn; không dùng `true` khi còn nhiều table.
- [ ] `idx` là chỉ số hàng zero-based và nằm trong phạm vi table.
- [ ] Đã xử lý record rỗng hoặc array rỗng trước khi truy cập field/index.
- [ ] Nếu cần output scalar qua API/UI, đã bọc thành stream-of-tables.
- [ ] Đã thử cả trường hợp có dữ liệu và không có dữ liệu.

## Tài liệu chính thức để đối chiếu

1. [InfluxDB OSS v2 — Query first and last values](https://docs.influxdata.com/influxdb/v2/query-data/flux/first-last/) — ví dụ `first()`/`last()`, thứ tự hàng và kết quả theo table.
2. [Flux — first() function](https://docs.influxdata.com/flux/v0/stdlib/universe/first/) — first non-null record, tham số column và empty table.
3. [Flux — last() function](https://docs.influxdata.com/flux/v0/stdlib/universe/last/) — last non-null record, tham số column và empty table.
4. [Flux — findRecord() function](https://docs.influxdata.com/flux/v0/stdlib/universe/findrecord/) — predicate group key, row index và empty record.
5. [Flux — findColumn() function](https://docs.influxdata.com/flux/v0/stdlib/universe/findcolumn/) — trích cột thành array và trường hợp array rỗng.
6. [InfluxDB OSS v2 — Extract scalar values in Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/scalar-values/) — dùng findColumn/findRecord, truy cập record/array và bọc scalar thành table.
7. [Flux — sort() function](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/) và [group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — thứ tự hàng và thay đổi group key.
8. [Flux — length() function](https://docs.influxdata.com/flux/v0/stdlib/universe/length/) — kiểm tra số phần tử trong array.

**Ghi nhớ:** `first()` và `last()` chọn record theo thứ tự hàng trong từng table; group key quyết định ranh giới của từng lần chọn. `findRecord()` tìm table theo group key rồi lấy một hàng bằng index. Muốn lấy scalar, trích giá trị từ record hoặc array; khi kết quả có thể rỗng, kiểm tra trước khi truy cập. Với InfluxDB 2.x, query API vẫn cần stream-of-tables, vì vậy hãy bọc scalar vào một hàng nếu cần hiển thị hoặc trả kết quả qua API.
