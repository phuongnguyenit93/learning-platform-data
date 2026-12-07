# `join()` và `union()`: điều kiện ghép, group key và dữ liệu thiếu

> **Chương:** Flux nâng cao (2.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Kết hợp hai stream Flux bằng phép join hoặc union trong InfluxDB OSS 2.x; hiểu khóa ghép, group key, cách tạo record đầu ra, ý nghĩa các kiểu join và cách xử lý record không có đối tác.

## 1. Bài toán: kết hợp hai nguồn đo mà không làm mất dữ liệu

Một hệ thống giám sát máy bơm lưu nhiệt độ và áp suất ở hai field. Nhiệt độ được gửi mỗi 10 giây, áp suất được gửi mỗi 30 giây. Người vận hành muốn xem hai giá trị cạnh nhau theo thiết bị và thời điểm để phát hiện tình trạng nhiệt độ tăng khi áp suất giảm.

Flux có hai nhóm thao tác thường được nhắc đến khi kết hợp dữ liệu:

- `join`: ghép các record từ hai stream dựa trên giá trị khóa chung, tạo record mới có cột từ cả hai phía.
- `union`: nối nhiều stream thành một stream; giữ nguyên các record, không tự tìm khóa để ghép hai hàng thành một hàng.

Chọn sai thao tác có thể làm mất record hoặc tạo kết quả khó hiểu. `join.inner()` chỉ giữ các record có cặp khớp; nếu cảm biến không gửi áp suất đúng cùng timestamp, phép inner join sẽ loại điểm nhiệt độ không có đối tác. `union()` giữ cả hai loại record nhưng dữ liệu vẫn ở dạng dài; muốn đặt nhiệt độ và áp suất thành hai cột, thường cần thêm `pivot()`.

Sau bài, người học có thể:

1. Chọn `join` hay `union` theo hình dạng dữ liệu và mục đích kết hợp.
2. Chuẩn bị hai input stream có schema, group key và khóa ghép phù hợp.
3. Viết `on` và `as` đúng yêu cầu của package `join`.
4. Phân biệt inner, left, right, full outer join và hiểu record mặc định có giá trị null.
5. Xử lý dữ liệu thiếu, timestamp không trùng và group key instance không tương ứng.
6. Chẩn đoán lỗi thường gặp và tối ưu số table/record phải xử lý.

## 2. Phân biệt `join` với `union`

### 2.1. Join ghép record theo khóa

Giả sử stream bên trái có nhiệt độ:

| `device_id` | `_time` | `temperature_c` |
| --- | --- | ---: |
| pump-07 | 08:00:00Z | 38.4 |
| pump-07 | 08:00:10Z | 38.6 |
| pump-07 | 08:00:20Z | 38.5 |

Stream bên phải có áp suất:

| `device_id` | `_time` | `pressure_bar` |
| --- | --- | --- |
| pump-07 | 08:00:00Z | 2.1 |
| pump-07 | 08:00:20Z | 2.0 |

Nếu ghép theo `device_id` và `_time`, inner join tạo:

| `device_id` | `_time` | `temperature_c` | `pressure_bar` |
| --- | --- | ---: | ---: |
| pump-07 | 08:00:00Z | 38.4 | 2.1 |
| pump-07 | 08:00:20Z | 38.5 | 2.0 |

Điểm nhiệt độ ở 08:00:10Z không xuất hiện vì không có record áp suất cùng khóa. Join không tự tìm timestamp gần nhất, không nội suy và không điền số đo còn thiếu.

### 2.2. Union nối record, không ghép ngang

Nếu union hai stream trên, kết quả vẫn giữ các record riêng:

| `device_id` | `_time` | `_field` | `_value` |
| --- | --- | --- | ---: |
| pump-07 | 08:00:00Z | temperature_c | 38.4 |
| pump-07 | 08:00:10Z | temperature_c | 38.6 |
| pump-07 | 08:00:20Z | temperature_c | 38.5 |
| pump-07 | 08:00:00Z | pressure_bar | 2.1 |
| pump-07 | 08:00:20Z | pressure_bar | 2.0 |

Không có cột `temperature_c` và `pressure_bar` nằm cạnh nhau sau `union()`. Muốn đổi dạng dài thành dạng rộng theo timestamp, có thể dùng `pivot()` sau khi union các field có schema phù hợp.

### 2.3. Bảng chọn nhanh

| Nhu cầu | Nên dùng | Lý do |
| --- | --- | --- |
| Ghép record từ hai nguồn theo `device_id`, `time`, mã máy hoặc khóa nghiệp vụ | `join` | Cần tạo record mới từ các cột hai phía |
| Giữ mọi record của hai stream trong cùng luồng xử lý | `union` | Nối stream, không yêu cầu cặp khóa khớp |
| Kết hợp hai field từ cùng bucket để tạo cột ngang theo timestamp | `union()` rồi `pivot()` | Tránh join hai stream cùng schema nếu chỉ cần đổi dạng dữ liệu |
| Ghép InfluxDB với SQL/CSV hoặc stream có schema khác nhau | `join` | Hai phía có thể đến từ các data source khác nhau |
| Chỉ muốn nối các đợt dữ liệu cùng cấu trúc, rồi sort/aggregate tiếp | `union` | Giữ nguyên record và group key hiện có |

Tài liệu InfluxData khuyến nghị cân nhắc `union()` và `pivot()` khi hai stream đến từ cùng nguồn với schema tương tự; `join` phù hợp hơn khi schema khác nhau hoặc dữ liệu đến từ các nguồn khác nhau.

## 3. Điều kiện tiên quyết trước khi join

Package `join` ghép **stream of tables**, không chạy một phép so sánh toàn cục trên hai bảng phẳng. Có hai lớp cần khớp: group key của table và predicate của record.

### 3.1. Hai stream phải có cột khóa chung

Mỗi input cần có một hoặc nhiều cột chứa giá trị có thể so sánh. Tên cột hai phía không nhất thiết giống nhau, nhưng giá trị phải tương thích:

```flux
on: (l, r) => l.device_id == r.sensor_id
```

Hoặc ghép theo nhiều cột:

```flux
on: (l, r) =>
    l.device_id == r.device_id and
    l._time == r._time
```

Với các hàm trong package `join`, thân hàm `on` phải là biểu thức boolean gồm một hoặc nhiều phép so sánh bằng (`==`) nối bằng `and`. Không đặt điều kiện lớn hơn/nhỏ hơn, phép tính khoảng cách thời gian hay biểu thức OR tùy ý vào `on`; hãy chuẩn hóa dữ liệu trước hoặc lọc stream theo cách khác.

### 3.2. Group key của hai input phải giống nhau

Đây là điều kiện thường bị bỏ qua. Package `join` sử dụng group key để xác định table nào ở bên trái được ghép với table nào ở bên phải. Hai stream phải có **cùng tập cột group key**, và các table cần ghép phải có cùng **group key instance** (cùng giá trị tại các cột khóa).

Ví dụ, dữ liệu InfluxDB thường có group key mặc định chứa:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

Nếu stream trái đã lọc `_field == "temperature_c"` còn stream phải lọc `_field == "pressure_bar"`, mỗi phía có giá trị `_field` khác nhau. Dù hai bên có cùng `_time`, `site` và `device_id`, table vẫn không có group key instance tương ứng để ghép.

### 3.3. Dùng `group()` để chuẩn hóa hai phía

Hãy chủ động đặt group key giống nhau trước join. Ví dụ giữ group theo `site` và `device_id`:

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> group(columns: ["site", "device_id"])

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> group(columns: ["site", "device_id"])
```

Hai stream giờ có group key `[site, device_id]`. Các table có cùng `site` và `device_id` được xem xét ghép với nhau; `on` tiếp tục kiểm tra `_time` để tìm record tương ứng.

Không dùng `group()` một cách máy móc. Nếu group key có `device_id`, hai table của hai thiết bị khác nhau sẽ không bao giờ được ghép, kể cả khi muốn giữ record không khớp từ một thiết bị chỉ có ở một phía. Nếu mục tiêu là outer join để giữ cả những nhóm chỉ xuất hiện ở một stream, cần bỏ các chiều phân nhóm gây mất cặp table và đưa chúng vào `on`, hoặc chuẩn bị một group key chung nhỏ hơn. Việc gom quá nhiều dữ liệu vào một table có thể tăng bộ nhớ và chi phí join.

### 3.4. `as` phải giữ nguyên các cột group key

Các hàm `join.inner()`, `join.left()`, `join.right()` và `join.full()` yêu cầu `as` tạo record đầu ra. Những cột thuộc group key phải được trả lại với cùng giá trị như ở cả hai input; không đổi hoặc bỏ chúng.

Ví dụ, nếu group key là `[site, device_id]`, output phải giữ `site` và `device_id`. Cách dùng record update `{l with ...}` thường tiện vì giữ lại các cột bên trái, rồi thêm hoặc ghi đè cột cần lấy từ bên phải:

```flux
as: (l, r) => ({
    l with
    pressure_bar: r._value,
})
```

Nếu tự tạo record mới, nhớ đưa đầy đủ các cột group key vào record. Nếu thiếu hoặc thay đổi giá trị group key, join có thể báo lỗi hoặc không tạo được kết quả đúng.

## 4. Các kiểu join và cách chọn

Package `join` hiện đại (Flux 0.172.0 trở lên) cung cấp bốn kiểu join chính. Import package:

```flux
import "join"
```

| Kiểu | Giữ record nào? | Khi nào dùng? |
| --- | --- | --- |
| `join.inner()` | Chỉ record có cặp khớp ở cả hai phía | Chỉ phân tích các thời điểm có đủ cả hai phép đo |
| `join.left()` | Mọi record phía trái; phía phải được thêm nếu khớp | Lấy toàn bộ lịch đo chính, bổ sung thông tin phụ nếu có |
| `join.right()` | Mọi record phía phải; phía trái được thêm nếu khớp | Lấy toàn bộ danh sách sự kiện/thiết bị phía phải |
| `join.full()` | Mọi record từ cả hai phía; ghép các cặp khớp | Đối soát hai nguồn và tìm dữ liệu chỉ có ở một bên |

### 4.1. Inner join: chỉ giữ cặp đầy đủ

Tiếp tục ví dụ nhiệt độ và áp suất. Hai stream đã được lọc và chuẩn hóa group key như mục 3:

```flux
import "join"

join.inner(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

`on` chỉ kiểm tra timestamp vì `site` và `device_id` đã nằm trong group key; table bên trái chỉ được ghép với table bên phải có cùng group key instance. Nếu group key không bao gồm các tag định danh, phải đưa các tag đó vào `on` để tránh ghép nhầm hai thiết bị.

Inner join phù hợp khi phép phân tích cần đủ cả hai giá trị, chẳng hạn tính tương quan nhiệt độ/áp suất tại cùng thời điểm. Nó không phù hợp nếu mục tiêu là phát hiện bản tin bị thiếu, vì những record không có đối tác bị loại khỏi kết quả.

### 4.2. Left outer join: giữ toàn bộ stream bên trái

Nếu nhiệt độ là lịch đo chính và áp suất chỉ là dữ liệu bổ sung:

```flux
join.left(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

Kết quả vẫn có hàng tại 08:00:10Z. Cột `pressure_bar` ở hàng đó là null vì không có record áp suất tương ứng. Với left join, `l` luôn là record thật; `r` có thể là record mặc định với các cột ngoài group key là null. Vì thế hãy lấy các cột cần giữ từ `l`, và chấp nhận cột lấy từ `r` có thể null.

### 4.3. Right outer join: giữ toàn bộ stream bên phải

Right join đối xứng với left join. Ví dụ nếu stream áp suất là lịch cần bảo toàn:

```flux
join.right(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: r._time,
        site: r.site,
        device_id: r.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
```

Ở right join, `r` luôn là record thật; `l` có thể là record mặc định. Vì vậy output nên lấy các khóa và cột nền tảng từ `r`; giá trị `l._value` có thể null.

### 4.4. Full outer join: giữ cả hai phía

Full outer join giữ record từ cả hai stream. Khi không có cặp khớp, một phía được thay bằng default record. Ví dụ dưới đây dùng hai bảng nhỏ để thấy rõ record chỉ xuất hiện một phía:

```flux
import "array"
import "join"

left =
    array.from(rows: [
        {_time: 2026-12-07T08:00:00Z, device_id: "pump-07", temperature_c: 38.4},
        {_time: 2026-12-07T08:00:10Z, device_id: "pump-08", temperature_c: 39.1},
    ])
        |> group()

right =
    array.from(rows: [
        {_time: 2026-12-07T08:00:00Z, device_id: "pump-07", pressure_bar: 2.1},
        {_time: 2026-12-07T08:00:20Z, device_id: "pump-09", pressure_bar: 1.9},
    ])
        |> group()

join.full(
    left: left,
    right: right,
    on: (l, r) =>
        l.device_id == r.device_id and
        l._time == r._time,
    as: (l, r) => {
        device = if exists l.device_id then l.device_id else r.device_id
        timestamp = if exists l._time then l._time else r._time

        return {
            _time: timestamp,
            device_id: device,
            temperature_c: l.temperature_c,
            pressure_bar: r.pressure_bar,
        }
    },
)
    |> sort(columns: ["_time"])
```

Kết quả có ba hàng:

| `device_id` | `_time` | `temperature_c` | `pressure_bar` |
| --- | --- | ---: | ---: |
| pump-07 | 08:00:00Z | 38.4 | 2.1 |
| pump-08 | 08:00:10Z | 39.1 | null |
| pump-09 | 08:00:20Z | null | 1.9 |

Với full join, cả `l` và `r` đều có thể là default record tùy hàng. Không được giả định một phía luôn tồn tại; dùng `exists` để lấy khóa từ record có giá trị. Các field đo không có đối tác vẫn để null để thể hiện rõ dữ liệu thiếu.

## 5. Join theo thời gian và dữ liệu có tần suất khác nhau

### 5.1. `join.time()` là phép so khớp timestamp chính xác

Nếu hai stream đều có cột `_time`, có thể dùng helper `join.time()`:

```flux
import "join"

join.time(
    left: temperature,
    right: pressure,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
```

`join.time()` là dạng tiện ích của join theo điều kiện `l._time == r._time`; mặc định dùng inner join và có thể chọn method `left`, `right` hoặc `full`. Hai stream vẫn phải có group key tương thích.

**Không có cơ chế tự ghép timestamp gần nhau trong `join.time()`.** Điểm ở 08:00:10Z không khớp với 08:00:00Z chỉ vì chúng cách nhau 10 giây. Nếu thiết bị có clock lệch, gửi theo chu kỳ khác nhau hoặc timestamp có độ chính xác khác nhau, join chính xác sẽ để lại record không khớp.

### 5.2. Chuẩn hóa tần suất trước khi ghép

Khi nghiệp vụ chấp nhận so sánh theo cửa sổ 30 giây, có thể aggregate mỗi stream về cùng cửa sổ trước:

```flux
temperature30s =
    from(bucket: "factory")
        |> range(start: -6h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
        |> group(columns: ["site", "device_id"])

pressure30s =
    from(bucket: "factory")
        |> range(start: -6h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
        |> group(columns: ["site", "device_id"])
```

Sau đó join hai stream theo `_time`. Chọn `every`, `fn` và quy tắc đóng/mở cửa sổ theo ý nghĩa nghiệp vụ; trung bình 30 giây có thể che mất một đỉnh nhiệt độ ngắn. `createEmpty: false` không tự tạo hàng cho cửa sổ không có dữ liệu, vì vậy vẫn có thể xuất hiện null hoặc thiếu cặp.

Nếu cần ghép theo thời điểm gần nhất trong một dung sai (ví dụ ±5 giây), `join.time()` không thực hiện nearest-neighbor join. Cần chuẩn hóa timestamp/window trước, hoặc xử lý phép ghép theo tolerance bằng hệ thống/ngôn ngữ phù hợp. Không tự làm tròn timestamp tùy tiện nếu độ lệch thời gian mang ý nghĩa đo lường.

### 5.3. Kiểm tra khóa ghép có duy nhất không

Nếu nhiều record ở mỗi phía cùng có `device_id` và `_time`, một khóa có thể khớp với nhiều record. Khi đó join có thể tạo nhiều tổ hợp hàng cho cùng khóa, làm số hàng tăng ngoài dự kiến. Trước khi join, hãy xác định grain của dữ liệu:

- Một record cho mỗi thiết bị và timestamp?
- Hay có thêm sensor/channel/phase cần đưa vào khóa?
- Có cần aggregate/deduplicate trước không?

Khóa ghép phải phản ánh đúng danh tính của một quan sát. Đừng chỉ ghép theo `_time` nếu nhiều thiết bị cùng gửi dữ liệu ở thời điểm đó.

## 6. Union: nối nhiều stream mà không ghép cặp

### 6.1. `union()` giữ nguyên record

`union()` nhận hai hoặc nhiều stream:

```flux
union(tables: [streamA, streamB])
```

Hàm tạo một stream đầu ra có schema là hợp của schema đầu vào. Nó không ghép các hàng có cùng khóa, không loại record trùng và không tự sắp xếp kết quả. Các record vẫn giữ giá trị ban đầu; các table được tổ chức theo group key vốn có.

Nếu hai stream có group key instance khác nhau, chúng vẫn có thể nằm trong các table riêng sau union. Nếu muốn hợp nhất record vào cùng table, phải điều chỉnh group key một cách có chủ đích bằng `group()`. Khi hai input có cột cùng tên, hãy bảo đảm kiểu dữ liệu tương thích; nếu một phía thiếu cột, giá trị của cột đó có thể là null ở các record tương ứng.

### 6.2. Nối hai field rồi pivot thành bảng rộng

Đây là cách phổ biến khi hai field đến từ cùng bucket, cùng measurement và cần đặt cạnh nhau:

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> group(columns: ["site", "device_id"])

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> group(columns: ["site", "device_id"])

union(tables: [temperature, pressure])
    |> group(columns: ["site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

`union()` nối các record nhiệt độ và áp suất; `pivot()` dùng giá trị trong `_field` làm tên cột và `_value` làm giá trị ô. Vì group key chỉ gồm `site` và `device_id`, các field có thể xuất hiện trong cùng table để pivot theo timestamp.

Nếu áp suất không có record tại một timestamp nhiệt độ, cột `pressure_bar` ở hàng đó sẽ null sau pivot. `union()` không tạo một phép inner join nên không tự loại hàng nhiệt độ thiếu áp suất.

### 6.3. Union nhiều nguồn cùng schema

Ví dụ có hai bucket theo vùng, cùng cấu trúc measurement/field:

```flux
north =
    from(bucket: "factory_north")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "cpu")
        |> set(key: "region", value: "north")

south =
    from(bucket: "factory_south")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "cpu")
        |> set(key: "region", value: "south")

union(tables: [north, south])
    |> group(columns: ["region", "host", "_field"])
    |> sort(columns: ["_time"])
```

Mỗi record vẫn là một metric CPU; tag `region` cho biết nguồn. Nếu muốn tổng hợp hai vùng cùng nhau, thay group key bằng những chiều cần giữ. Đừng dùng `group()` rỗng nếu không có chủ đích gom tất cả thiết bị/field vào một table lớn.

### 6.4. Thứ tự kết quả sau union

`union()` không bảo toàn thứ tự hàng trong các table. Nếu downstream cần thứ tự theo thời gian, dùng `sort(columns: ["_time"])` sau union và sau các bước group có thể làm thay đổi thứ tự. Không suy luận rằng stream đầu tiên luôn xuất hiện trước stream thứ hai trong output.

## 7. Dữ liệu thiếu, null và table không có đối tác

### 7.1. Phân biệt ba tình huống

| Tình huống | Ý nghĩa | Biểu hiện |
| --- | --- | --- |
| Không có record khớp | Có record ở một phía nhưng không có hàng đối tác thỏa `on` | Inner join loại record; outer join có thể giữ và điền null phía thiếu |
| Cột có giá trị null | Record tồn tại nhưng giá trị cột không biết/không có | Phép tính và so sánh có thể trả null |
| Không có table/group key instance ở phía kia | Stream không có table tương ứng với group key instance đang xét | Join có thể không ghép table đó; outer join không tự tạo table group còn thiếu |

Null không phải số 0, chuỗi rỗng hay giá trị mặc định của ứng dụng. Nếu thay null bằng 0, phải có quy tắc nghiệp vụ xác định rằng “không có phép đo” tương đương “đo được 0”; đa số telemetry không có giả định đó.

### 7.2. Default record của outer join

Trong left/right/full outer join, khi một record không có đối tác, package `join` truyền vào hàm `as` một **default record**. Record mặc định có cùng schema với table tương ứng, nhưng chỉ các cột group key có giá trị; các cột còn lại là null.

Hệ quả:

- Với `join.left()`, `l` luôn là record thật; `r` có thể là default record.
- Với `join.right()`, `r` luôn là record thật; `l` có thể là default record.
- Với `join.full()`, cả `l` hoặc `r` đều có thể là default record, nhưng không đồng thời cả hai.

Do đó, ở full join, nếu `device_id` hoặc `_time` không thuộc group key, hãy kiểm tra `exists` trước khi chọn giá trị từ một phía:

```flux
as: (l, r) => {
    id = if exists l.device_id then l.device_id else r.device_id
    ts = if exists l._time then l._time else r._time

    return {
        _time: ts,
        device_id: id,
        left_value: l._value,
        right_value: r._value,
    }
}
```

Các cột `left_value` và `right_value` vẫn có thể null vì chúng biểu diễn dữ liệu thực sự bị thiếu; chỉ khóa dùng để định danh hàng mới cần lấy từ phía có giá trị.

### 7.3. Outer join chỉ xử lý table pair có group key instance tương ứng

Một điểm dễ nhầm: outer join giữ record không có đối tác **bên trong các table được ghép**. Package `join` chỉ so sánh table có cùng group key instance. Nếu `device_id` nằm trong group key và toàn bộ table của pump-09 không tồn tại ở stream trái, không có table pair để thực hiện outer join cho pump-09.

Nếu cần giữ cả những nhóm chỉ tồn tại ở một stream, hãy cân nhắc:

1. Dùng group key chung nhỏ hơn (ví dụ bỏ `device_id` khỏi group key) để các table được ghép, rồi đưa `device_id` vào `on`.
2. Dùng full outer join để giữ record không có đối tác.
3. Sau join, nếu cần, group lại theo `device_id`.

Cách này có thể tạo table lớn hơn; hãy lọc thời gian và giảm cột/record trước khi ungroup hoặc gom nhóm.

### 7.4. Một stream rỗng là tình huống riêng

Nếu một trong hai input là stream rỗng hoàn toàn (không có table), hàm trong package `join` có thể báo lỗi `cannot join on an empty table`. Đây không giống một table có vài record nhưng không có cặp khớp.

Trước hết hãy xác minh tại sao stream rỗng: time range quá hẹp, filter sai, measurement/field không tồn tại, hoặc nguồn chưa gửi dữ liệu. Chỉ khi nghiệp vụ thực sự cần join với một phía rỗng, có thể tạo một dummy table bằng `array.from()` và `union()` rồi lọc dummy record sau join. Dummy table phải có các cột group key phù hợp với stream còn lại; đây là kỹ thuật xử lý nâng cao, không nên dùng để che lỗi filter hoặc nguồn dữ liệu.

## 8. Chẩn đoán lỗi join và union

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Join trả stream rỗng dù hai phía đều có dữ liệu | Group key khác nhau hoặc không có group key instance tương ứng | Kiểm tra group key; dùng `group()` để chuẩn hóa hai phía |
| Join hai field từ cùng measurement không ra hàng | `_field` còn nằm trong group key và có giá trị khác nhau ở hai stream | Loại `_field` khỏi group key trước khi join |
| Cột từ phía phải toàn null trong left join | Không có record cùng khóa hoặc timestamp; hoặc group key không khớp | Kiểm tra group key instance và điều kiện `on` |
| Lỗi `table is missing column` | `on` tham chiếu cột không có ở một input | Kiểm tra schema hai stream và tên cột |
| Lỗi `record is missing label` | `on` hoặc `as` đọc cột không có trong record/default record | Với outer join, dùng `exists` trước khi lấy giá trị có thể thiếu |
| Lỗi `cannot join on an empty table` | Một input là stream rỗng, không có table | Kiểm tra filter/time range; chỉ tạo dummy table khi có chủ đích |
| Join có số hàng lớn bất ngờ | Khóa không duy nhất, một khóa khớp nhiều record ở cả hai phía | Xác định grain; thêm khóa phân biệt hoặc aggregate trước |
| Union trả nhiều table | Group key instance vẫn khác nhau | Dùng `group()` với các chiều muốn giữ chung |
| Union/pipeline cho thứ tự thời gian lộn xộn | `union()` và `group()` không bảo đảm sort order | Thêm `sort(columns: ["_time"])` sau biến đổi |
| Full join làm mất ID hoặc timestamp | Output `as` chỉ lấy giá trị từ một phía | Dùng `exists` để chọn khóa từ phía có giá trị |

### 8.1. Kiểm tra group key bằng `keys()`

Khi không rõ tại sao hai stream không ghép được, kiểm tra group key của từng phía:

```flux
temperature
    |> keys()

pressure
    |> keys()
```

`keys()` trả về các tên cột thuộc group key của mỗi table. So sánh kết quả hai phía; nếu có `_field` ở cả hai nhưng giá trị group key khác nhau, hoặc một phía còn `_measurement`/`_start` trong khi phía kia đã loại, hãy chuẩn hóa trước khi join.

### 8.2. Kiểm tra từng lớp, không thay mọi thứ cùng lúc

1. Chạy riêng `temperature` và `pressure` để xác nhận mỗi stream có record.
2. Xem group key bằng `keys()`.
3. Xác nhận các cột dùng trong `on` có tồn tại và cùng kiểu tương thích.
4. Kiểm tra số record và tính duy nhất của khóa.
5. Thử inner join với một khóa đơn giản, rồi thêm điều kiện còn lại.
6. Khi inner join đúng, mới đổi sang left/full outer nếu cần giữ record thiếu.
7. Kiểm tra `as` có giữ group key và xử lý default record đúng không.

Quy trình này giúp phân biệt lỗi dữ liệu nguồn với lỗi ghép table hoặc lỗi tạo schema đầu ra.

## 9. Lựa chọn phương pháp và tối ưu hiệu năng

### 9.1. Chọn join khi thật sự cần ghép ngang

Dùng package `join` khi:

- Hai stream có schema khác nhau và cần kết hợp thành record mới.
- Dữ liệu đến từ hai nguồn, ví dụ InfluxDB và SQL/CSV.
- Cần giữ record không có đối tác bằng left/right/full outer join.
- Khóa ghép là khóa nghiệp vụ rõ ràng như ID thiết bị, mã đơn hàng, timestamp.

Dùng `union()` khi:

- Muốn nối nhiều stream có schema tương thích.
- Cần giữ nguyên các record và xử lý chúng như một luồng.
- Hai field từ cùng nguồn cần chuyển dạng bằng `pivot()`.
- Không cần đối chiếu một hàng bên trái với một hàng bên phải.

### 9.2. Giảm dữ liệu trước khi ghép

Join phải so sánh các table và record của hai phía. Hãy giảm công việc trước khi gọi join:

1. Đặt `range()` sớm để giới hạn khoảng thời gian.
2. Lọc `_measurement`, `_field`, tag và các điều kiện nghiệp vụ càng sớm càng tốt.
3. Dùng `keep()` hoặc `drop()` để loại cột không cần cho khóa hoặc output.
4. Aggregate trước nếu nghiệp vụ cần dữ liệu theo cửa sổ thay vì từng điểm thô.
5. Chuẩn hóa group key thành tập cột nhỏ nhất nhưng vẫn giữ đủ định danh.
6. Đảm bảo khóa ghép đủ phân biệt record, tránh join nhiều-nhiều ngoài ý muốn.

Không loại cột group key trước khi xác định tác động của nó đến table pairing và hàm `as`. Nếu output cần một tag để nhận diện thiết bị, giữ tag đó trong group key hoặc record đầu ra theo đúng thiết kế.

### 9.3. Tránh ungroup quá sớm

`group()` không có tham số hoặc `group(columns: [])` tạo một group key rỗng, gom dữ liệu vào một table. Điều này hữu ích khi muốn outer join giữ cả các nhóm chỉ có ở một phía, nhưng có thể tạo table rất lớn.

Chỉ ungroup sau khi:

- Đã giới hạn time range và lọc dữ liệu.
- Đã giảm số field/cột không cần thiết.
- Đã xác định join key có thể so sánh ở cấp record.
- Đã đo kích thước stream và tài nguyên thực tế.

Nếu chỉ cần ghép theo từng site, giữ `site` trong group key thay vì gom tất cả site vào một table.

### 9.4. Không giả định union đã sort

Sau `union()`, `group()` hoặc các phép biến đổi khác, thứ tự record có thể không như đầu vào. Nếu cần biểu đồ hoặc thuật toán dựa vào thứ tự thời gian, đặt `sort(columns: ["_time"])` ở bước cuối. Sort toàn bộ stream lớn có chi phí; chỉ sort sau khi đã lọc và giảm dữ liệu.

## 10. `join()` cũ và package `join` trong Flux 2.x

Flux có hàm `join()` cũ trong namespace universe, nhưng hàm này đã bị deprecated từ Flux 0.172.0 để chuyển sang package `join`:

```flux
import "join"

join.inner(
    left: leftStream,
    right: rightStream,
    on: (l, r) => l.id == r.id,
    as: (l, r) => ({l with extra: r.extra}),
)
```

Package mới có các hàm `join.inner()`, `join.left()`, `join.right()`, `join.full()` và `join.time()`. Hàm `join()` cũ chỉ hỗ trợ kiểu inner join và có semantics/schema đầu ra khác; không nên trộn cú pháp cũ với package mới trong cùng ví dụ.

Các hàm package `join` yêu cầu Flux 0.172.0 trở lên. InfluxDB OSS 2.x có các bản phát hành dùng Flux runtime khác nhau; khi triển khai trên server cũ, kiểm tra phiên bản Flux được tích hợp và khả năng hỗ trợ trước khi dùng API mới. `union()` là hàm chuẩn có từ Flux 0.7.0.

## 11. Bài lab: ghép nhiệt độ, áp suất và danh mục thiết bị

Lab dùng bucket thử nghiệm `factory` trong InfluxDB OSS 2.x. Cần có measurement `sensor_readings` với tag `site`, `device_id` và field `temperature_c`, `pressure_bar`. Tất cả truy vấn dưới đây chỉ đọc dữ liệu.

### Bước 1 — Tạo hai stream và xem group key

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")

temperature |> keys()
pressure |> keys()
```

Ghi lại group key hai phía. Xác định vì sao `_field` khác nhau có thể khiến join không ghép được table dù các tag và timestamp trùng.

### Bước 2 — Chuẩn hóa group key và chạy inner join

```flux
import "join"

temperature =
    temperature
        |> group(columns: ["site", "device_id"])

pressure =
    pressure
        |> group(columns: ["site", "device_id"])

join.inner(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

Ghi lại số hàng đầu ra và so sánh với số hàng của từng stream. Giải thích vì sao những timestamp không có cặp khớp bị loại.

### Bước 3 — Đổi inner join thành left join

Giữ nguyên input và đổi hàm thành `join.left()`. Tìm timestamp có nhiệt độ nhưng không có áp suất. Kiểm tra giá trị `pressure_bar` ở hàng đó là null hay không.

### Bước 4 — Thử union và pivot

```flux
union(tables: [temperature, pressure])
    |> group(columns: ["site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

So sánh số hàng và schema với kết quả inner join/left join. Giải thích vì sao union giữ record của cả hai field, còn pivot chỉ đổi cách trình bày thành cột.

### Bước 5 — Mô phỏng lỗi group key

Trong stream `pressure`, bỏ `group(columns: ["site", "device_id"])` nhưng giữ group ở stream `temperature`. Chạy join và quan sát kết quả. Khôi phục group key giống nhau, sau đó thử giữ `_field` trong group key của cả hai stream để thấy hai group key instance không trùng.

### Bước 6 — Trả lời câu hỏi vận hành

1. Nếu nhiệt độ và áp suất có tần suất khác nhau, inner join có phù hợp để tính cảnh báo không? Vì sao?
2. Nếu cần giữ mọi phép đo nhiệt độ, nên dùng left join hay full join?
3. Nếu muốn tìm thiết bị chỉ gửi một loại metric, group key nên giữ `device_id` hay đưa nó vào predicate? Phân tích đánh đổi về kích thước table.
4. Nếu một input không có table nào trong time range, cần kiểm tra gì trước khi thêm dummy table?
5. Khi hai stream cùng schema và chỉ cần ghép record theo chiều dọc, vì sao union thường đơn giản hơn join?

## 12. Tài liệu chính thức để kiểm chứng

1. [Join data with Flux](https://docs.influxdata.com/flux/v0/join-data/): yêu cầu input stream, group key, predicate `on`, output function `as` và các kiểu join.
2. [Flux join package](https://docs.influxdata.com/flux/v0/stdlib/join/): `join.inner()`, `join.left()`, `join.right()`, `join.full()`, default record và null.
3. [Troubleshoot join operations](https://docs.influxdata.com/flux/v0/join-data/troubleshoot-joins/): group key không khớp, thiếu cột/label và lỗi input stream rỗng.
4. [join.time() function](https://docs.influxdata.com/flux/v0/stdlib/join/time/): join theo giá trị `_time` và các method inner/left/right/full.
5. [union() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/union/): schema đầu ra, group key, thứ tự kết quả và so sánh union với join.
6. [group() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/group/): thay đổi group key và lưu ý `group()` không bảo đảm sort order.
7. [Perform a full outer join](https://docs.influxdata.com/flux/v0/join-data/full-outer/): xử lý default record và chọn khóa từ phía có giá trị.
8. [Flux join() function (deprecated)](https://docs.influxdata.com/flux/v0/stdlib/universe/join/): lịch sử hàm `join()` cũ và khuyến nghị dùng package `join`.

**Ghi nhớ:** `join` ghép record theo khóa nhưng chỉ so sánh các table có cùng group key instance; `on` xác định record nào khớp và `as` định nghĩa schema đầu ra. Inner join loại record thiếu đối tác; outer join giữ record nhưng các cột phía thiếu có thể null. `union()` nối stream và giữ nguyên record, không ghép hàng theo khóa hay bảo đảm thứ tự; dùng `sort()` khi cần. Khi hai field cùng nguồn cần đặt cạnh nhau, cân nhắc `union()` + `pivot()` trước khi xây một join phức tạp.
