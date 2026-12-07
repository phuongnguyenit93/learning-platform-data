# pivot() để đưa nhiều field về cùng một bản ghi

> **Chương:** Flux nâng cao (2.x). **Phạm vi:** Dùng hàm pivot() trong Flux của InfluxDB 2.x để chuyển dữ liệu từ dạng dài (mỗi field là một hàng) sang dạng rộng (mỗi field thành một cột), từ đó đưa nhiều field có cùng khóa thời gian và định danh vào một bản ghi để tính toán, lọc hoặc trả kết quả cho ứng dụng. Bài tập trung vào rowKey, columnKey, valueColumn, group key, timestamp, giá trị thiếu và hiệu năng. Đây là phép biến đổi khi truy vấn; nó không thay đổi schema dữ liệu đã lưu trong bucket.

## 1. Vì sao cần pivot?

Một point InfluxDB có thể chứa nhiều field, ví dụ một bộ điều khiển HVAC gửi supply_kw và return_kw tại cùng thời điểm. Khi truy vấn bằng Flux, dữ liệu thường ở dạng dài: tên field nằm trong cột _field, còn giá trị nằm trong _value.

| _time | device | _field | _value |
|---|---|---|---:|
| 10:00:00 | ahu-01 | supply_kw | 12.5 |
| 10:00:00 | ahu-01 | return_kw | 8.1 |
| 10:01:00 | ahu-01 | supply_kw | 13.2 |
| 10:01:00 | ahu-01 | return_kw | 8.4 |

Ở dạng này, một hàng chỉ có một giá trị _value. Muốn tính công suất chênh lệch, ta cần hai giá trị nằm trên cùng một hàng. pivot() xoay giá trị của _field thành tên cột:

| _time | device | supply_kw | return_kw |
|---|---|---:|---:|
| 10:00:00 | ahu-01 | 12.5 | 8.1 |
| 10:01:00 | ahu-01 | 13.2 | 8.4 |

Sau khi pivot, có thể tính net_kw = supply_kw - return_kw bằng map(), lọc các bản ghi thiếu một field hoặc đưa kết quả về dạng dễ sử dụng cho dashboard/API.

**Điều cần nhớ:** pivot() không tự tìm giá trị gần nhất, không nội suy timestamp và không ghi lại dữ liệu. Nó ghép các hàng theo khóa do bạn chọn; các timestamp phải khớp theo đúng giá trị thời gian nếu muốn nằm trên cùng một hàng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa dạng dài và dạng rộng trong kết quả Flux.
- Chọn đúng rowKey, columnKey và valueColumn.
- Dự đoán group key và các cột còn lại sau khi pivot.
- Giữ đúng tag như site, device, _measurement khi gom nhiều field.
- Tính toán giữa nhiều field sau pivot bằng map().
- Xử lý timestamp không trùng, field bị thiếu, cặp hàng/cột trùng và schema rộng.
- Biết khi nào dùng pivot(), khi nào cần join() hoặc chuẩn hóa thời gian trước.

## 2. Ba tham số quyết định hình dạng kết quả

Hàm có dạng:

```flux
data
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

### 2.1. rowKey: những cột xác định một hàng đầu ra

rowKey là danh sách cột dùng để nhận diện duy nhất một hàng trong từng bảng đầu ra. Thông thường, khi ghép nhiều field của cùng một point, rowKey là ["_time"].

Nếu mỗi thiết bị có dữ liệu riêng và group key vẫn chứa tag device, chỉ _time có thể đủ vì mỗi thiết bị nằm trong một bảng khác nhau. Nhưng nếu bạn đã bỏ device khỏi group key bằng group(), cần thêm device vào rowKey để không trộn các thiết bị:

```flux
|> group(columns: ["site"])
|> pivot(
    rowKey: ["_time", "_measurement", "device"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

Trong ví dụ, mỗi hàng được nhận diện bằng thời gian, measurement và thiết bị; site được giữ ở group key. Nếu bỏ device khỏi cả group key lẫn rowKey, hai thiết bị có cùng timestamp có thể bị dồn vào cùng một hàng và cùng một ô.

### 2.2. columnKey: giá trị nào sẽ trở thành tên cột?

columnKey xác định cột nguồn chứa các giá trị dùng để tạo cột mới. Với dữ liệu InfluxDB phổ biến, columnKey: ["_field"] biến:

- _field = "supply_kw" thành cột supply_kw.
- _field = "return_kw" thành cột return_kw.
- _field = "temperature_c" thành cột temperature_c.

Bạn cũng có thể dùng nhiều cột trong columnKey. Ví dụ:

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field", "phase"],
    valueColumn: "_value"
)
```

Nếu _field là voltage và phase là L1, tên cột đầu ra được tạo bằng cách ghép các giá trị với dấu gạch dưới: voltage_L1. Với nhiều columnKey, hãy thiết kế giá trị sao cho tên ghép không mơ hồ; hai tổ hợp khác nhau có thể tạo cùng một tên nếu giá trị đã chứa dấu gạch dưới.

### 2.3. valueColumn: giá trị nào điền vào ô?

valueColumn chỉ định cột chứa dữ liệu sẽ được đưa vào ô của bảng rộng. Khi đọc InfluxDB bằng from(), giá trị thường nằm trong _value, do đó dùng:

```flux
valueColumn: "_value"
```

Nếu stream đã được biến đổi và giá trị cần pivot nằm trong cột khác, có thể chỉ định tên cột đó. Cột valueColumn bị loại khỏi group key của bảng đầu ra và giá trị của nó được chuyển vào các cột mới.

### 2.4. Nhìn nhanh tác động của ba tham số

| Tham số | Câu hỏi cần trả lời | Ví dụ phổ biến |
|---|---|---|
| rowKey | Những giá trị nào làm hai bản ghi thuộc hai hàng khác nhau? | ["_time"] |
| columnKey | Giá trị nào quyết định tên cột mới? | ["_field"] |
| valueColumn | Lấy giá trị ở cột nào để điền vào ô? | "_value" |

Nếu chọn sai rowKey, nhiều thiết bị có thể bị gộp vào một hàng. Nếu chọn sai columnKey, dữ liệu không được xoay theo field như mong muốn. Nếu chọn sai valueColumn, cột đầu ra có thể chứa nhãn thay vì giá trị đo.

## 3. Group key quyết định dữ liệu nào được ghép cùng nhau

Đây là phần dễ gây nhầm nhất khi dùng pivot(). Flux xử lý một **stream gồm nhiều bảng**. Mỗi bảng có group key; các hàng trong một bảng có cùng giá trị ở các cột group key. from() mặc định thường nhóm theo series, bao gồm measurement, tag và field key.

### 3.1. pivot() giữ group key, trừ các cột dùng để xoay

Group key của bảng đầu ra bằng group key đầu vào sau khi loại các cột có trong columnKey và valueColumn. Với mẫu thông thường:

- _field bị loại khỏi group key vì được dùng làm columnKey.
- _value không còn là cột group key vì được dùng làm valueColumn.
- _measurement, site, device và các tag khác vẫn được giữ nếu chúng còn trong group key.
- Các cột không thuộc group key và cũng không nằm trong rowKey, columnKey, valueColumn sẽ bị loại khỏi kết quả.

Vì vậy, pivot theo _field có thể gom các hàng của nhiều field vào cùng một bảng đầu ra, trong khi các tag còn lại vẫn tách bảng theo thiết bị/địa điểm. Bạn không phải luôn gọi group() trước pivot(); hãy thay đổi group key khi muốn thay đổi cách phân vùng bảng.

### 3.2. Giữ từng thiết bị trong bảng riêng

Đây là pattern phổ biến và an toàn cho metrics:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "hvac" and
        (r._field == "supply_kw" or r._field == "return_kw")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Các tag như site và device vẫn nằm trong group key. Kết quả có một bảng cho mỗi nhóm measurement/tag còn lại; mỗi bảng chứa các field đã xoay thành cột. Khi tính toán, map() chạy trong từng bảng nên không trộn giá trị của thiết bị này với thiết bị khác.

### 3.3. Gom nhiều thiết bị vào một bảng nhưng vẫn giữ định danh

Nếu muốn một bảng cho mỗi site, hãy đặt group key theo site và đưa các chiều còn lại cần phân biệt vào rowKey:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "hvac")
    |> filter(fn: (r) =>
        r._field == "supply_kw" or r._field == "return_kw"
    )
    |> group(columns: ["site"])
    |> pivot(
        rowKey: ["_time", "_measurement", "device"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Ở đây:

- site là group key, nên mỗi site vẫn có bảng riêng.
- device không còn ở group key sau group(columns: ["site"]), vì vậy được thêm vào rowKey.
- _measurement cũng được giữ rõ ràng trong rowKey.
- _field trở thành tên cột.

Nếu dùng group() rỗng để đưa tất cả dữ liệu vào một bảng, rowKey phải chứa mọi chiều cần giữ, chẳng hạn ["_time", "_measurement", "site", "device"]. Chỉ làm vậy khi thật sự cần bảng chung; gom dữ liệu quá rộng có thể làm tăng bộ nhớ và số cột.

## 4. Mẫu thực hành: ghép field và tính toán trên cùng một bản ghi

### 4.1. Từ dữ liệu dài sang dữ liệu rộng

Giả sử một measurement hvac có hai field supply_kw và return_kw. Dữ liệu truy vấn trước pivot có dạng:

| _time | _measurement | site | device | _field | _value |
|---|---|---|---|---|---:|
| 10:00 | hvac | hcm | ahu-01 | supply_kw | 12.5 |
| 10:00 | hvac | hcm | ahu-01 | return_kw | 8.1 |
| 10:01 | hvac | hcm | ahu-01 | supply_kw | 13.2 |
| 10:01 | hvac | hcm | ahu-01 | return_kw | 8.4 |

Query đầy đủ:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "hvac" and
        (r._field == "supply_kw" or r._field == "return_kw")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        net_kw: r.supply_kw - r.return_kw
    }))
```

Kết quả sau pivot và map:

| _time | site | device | supply_kw | return_kw | net_kw |
|---|---|---|---:|---:|---:|
| 10:00 | hcm | ahu-01 | 12.5 | 8.1 | 4.4 |
| 10:01 | hcm | ahu-01 | 13.2 | 8.4 | 4.8 |

map() dùng record r của từng hàng. Cú pháp {r with ...} giữ các cột hiện có và thêm hoặc thay cột net_kw. Nếu chỉ viết một record mới mà không giữ r, các tag/metadata cần thiết có thể bị mất.

### 4.2. Chỉ truy vấn field cần dùng

Không nên pivot toàn bộ field của measurement nếu phép tính chỉ cần hai field. Lọc trước:

```flux
|> filter(fn: (r) =>
    r._field == "supply_kw" or
    r._field == "return_kw"
)
```

Điều này giảm số hàng phải xử lý, số cột sinh ra và bộ nhớ cần cho bảng rộng. Nếu cần thêm field sau này, thêm điều kiện rõ ràng thay vì bỏ filter.

### 4.3. Tính nhiều chỉ số từ các cột đã pivot

Sau khi có các cột supply_kw, return_kw, fan_kw, có thể tạo nhiều chỉ số:

```flux
|> map(fn: (r) => ({
    r with
    net_kw: r.supply_kw - r.return_kw,
    total_kw: r.supply_kw + r.fan_kw,
    efficiency_ratio: r.return_kw / r.supply_kw
}))
```

Các phép tính này yêu cầu field tương ứng tồn tại và có kiểu số tương thích. Nếu có khả năng field bị thiếu, cần xử lý trường hợp đó trước khi truy cập; không giả định mọi timestamp đều có đủ tất cả field.

## 5. Timestamp, giá trị thiếu và bản ghi trùng

### 5.1. Timestamp phải khớp để vào cùng một hàng

pivot() không ghép theo “gần nhau”. Với rowKey: ["_time"], hai field chỉ nằm trong cùng một hàng khi _time của chúng bằng nhau.

| _time | _field | _value |
|---|---|---:|
| 10:00:00.000 | supply_kw | 12.5 |
| 10:00:00.200 | return_kw | 8.1 |

Hai hàng này tạo ra hai timestamp khác nhau; kết quả không có một hàng đủ cả hai cột. Trường hợp thường gặp là hai collector lấy mẫu lệch nhịp hoặc timestamp được tạo độc lập ở các nguồn.

Có hai cách chuẩn hóa tùy ý nghĩa dữ liệu:

**Cắt timestamp về cùng độ phân giải** khi sai lệch nhỏ và việc gom vào cùng giây/phút là chấp nhận được:

```flux
data
    |> truncateTimeColumn(unit: 1s)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

truncateTimeColumn() đưa timestamp về đầu đơn vị thời gian được chọn. Cẩn thận: hai mẫu khác nhau có thể bị đưa về cùng một timestamp, tạo trùng cặp hàng/cột.

**Aggregate vào cửa sổ chung** khi mỗi field có tần suất lấy mẫu khác nhau hoặc cần giá trị đại diện theo phút:

```flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Chọn mean, last, max hoặc hàm phù hợp với nghiệp vụ. mean hợp với tín hiệu đo liên tục; last có thể hợp với trạng thái gần nhất; max hợp khi cần đỉnh. Không chuẩn hóa timestamp chỉ để query chạy nếu điều đó làm mất ý nghĩa thời gian của phép đo.

### 5.2. Field không tồn tại ở một timestamp tạo giá trị null

Nếu tại một thời điểm chỉ có supply_kw mà không có return_kw, cột return_kw trong hàng pivot sẽ là null. pivot() không tự điền 0, không lấy giá trị ở timestamp trước và không nội suy.

Có thể chỉ tính cho những hàng có đủ cả hai field:

```flux
|> filter(fn: (r) =>
    exists r.supply_kw and exists r.return_kw
)
|> map(fn: (r) => ({
    r with
    net_kw: r.supply_kw - r.return_kw
}))
```

exists kiểm tra field có giá trị trong hàng hay không. Cách lọc này loại hàng thiếu dữ liệu khỏi phép tính. Nếu cần giữ hàng để báo chất lượng dữ liệu, hãy giữ kết quả pivot riêng và đếm/đánh dấu hàng thiếu thay vì xóa chúng.

Không tự thay null bằng 0 nếu số 0 có nghĩa nghiệp vụ. Ví dụ return_kw = 0 có thể là một phép đo hợp lệ, trong khi null có nghĩa collector chưa gửi mẫu.

### 5.3. Nhiều giá trị cho cùng một cặp rowKey/columnKey

Mỗi ô đầu ra được xác định bởi tổ hợp rowKey và columnKey. Nếu input có nhiều hàng cùng tổ hợp này, pivot() dùng **giá trị cuối cùng gặp được** trong các hàng đầu vào cho ô đó.

Điều này có thể xảy ra khi:

- Hai nguồn được union() trước pivot và cùng tạo một field cho cùng device/time.
- Dữ liệu đã được biến đổi làm xuất hiện nhiều bản ghi cùng khóa.
- Timestamp bị truncateTimeColumn() làm hai mẫu khác nhau trùng nhau.
- rowKey bỏ sót một chiều phân biệt như device hoặc sensor_id.

Đừng dựa vào “giá trị cuối” để ngầm chọn mẫu mới nhất nếu thứ tự stream chưa được xác định theo ý nghĩa nghiệp vụ. Hãy chọn một quy tắc trước pivot: lọc nguồn, aggregate theo khóa, chọn last() theo group phù hợp hoặc bổ sung chiều nhận diện vào rowKey.

### 5.4. Field vắng mặt hoàn toàn trong khoảng truy vấn

Các cột pivot được tạo từ những giá trị columnKey xuất hiện trong dữ liệu đầu vào. Nếu khoảng thời gian truy vấn không có bất kỳ hàng nào của field return_kw, cột return_kw có thể không xuất hiện trong schema đầu ra. Khi viết map() tham chiếu cột đó, query có thể thất bại vì cột không tồn tại.

Hãy kiểm tra dữ liệu đầu vào và khoảng thời gian trước khi giả định một field luôn có mặt. Có thể kiểm tra riêng field bằng filter() hoặc giới hạn query theo các field mà pipeline yêu cầu. Với pipeline production, schema của measurement và hợp đồng giữa producer/consumer nên quy định field bắt buộc.

## 6. Tên cột sinh ra và schema động

### 6.1. columnKey có thể gồm nhiều chiều

Nếu columnKey chứa nhiều cột, Flux ghép các giá trị theo thứ tự tham số, ngăn cách bằng dấu gạch dưới:

| _field | phase | Tên cột đầu ra |
|---|---|---|
| voltage | L1 | voltage_L1 |
| voltage | L2 | voltage_L2 |
| current | L1 | current_L1 |

Ví dụ:

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field", "phase"],
    valueColumn: "_value"
)
```

Thứ tự các cột trong columnKey ảnh hưởng tên cột kết quả. Hãy giữ thứ tự ổn định giữa các phiên bản query.

### 6.2. Tránh tên cột mơ hồ

Vì tên cột được ghép bằng dấu gạch dưới, hai tổ hợp giá trị có thể va chạm:

| Tổ hợp 1 | Tổ hợp 2 | Tên ghép |
|---|---|---|
| ["a_b", "c"] | ["a", "b_c"] | a_b_c |

Nếu dữ liệu đầu vào có các giá trị như vậy, cột mới có thể không còn biểu diễn duy nhất tổ hợp ban đầu. Nên chọn một chiều columnKey nếu đủ dùng, hoặc chuẩn hóa/encode giá trị trước khi pivot để tránh va chạm tên.

Nếu một giá trị trong columnKey là null, nhãn cột dùng chuỗi null. Không dựa vào null làm một phần của tên cột nếu downstream cần schema ổn định.

### 6.3. Pivot làm bảng rộng và có thể tăng chi phí

Số cột mới tỷ lệ với số tổ hợp giá trị duy nhất của columnKey trong mỗi nhóm. Nếu columnKey là _field với 5 field cố định, schema thường dễ kiểm soát. Nếu là tag device_id có hàng chục nghìn giá trị, pivot có thể tạo bảng cực rộng và tiêu tốn nhiều bộ nhớ.

Nguyên tắc:

- Ưu tiên pivot theo tập field nhỏ, có ý nghĩa nghiệp vụ.
- Lọc time range, measurement, tag và field trước pivot.
- Không dùng ID có cardinality cao làm columnKey nếu mục tiêu chỉ là ghép vài field.
- Chỉ group() toàn bộ dữ liệu khi thực sự cần một bảng chung và đã xác định đầy đủ khóa hàng.
- Nếu dashboard chỉ cần vẽ từng field riêng, không pivot nếu không có phép tính/hiển thị nào cần dạng rộng.

## 7. Khi nào dùng pivot và khi nào dùng join?

| Nhu cầu | Công cụ phù hợp | Lý do |
|---|---|---|
| Nhiều field của cùng measurement, cùng device/time | pivot() | Xoay _field thành cột trong cùng stream |
| Một field có các giá trị phân loại cần thành cột | pivot() | columnKey chứa tag/nhãn phân loại |
| Hai nguồn độc lập, hai bucket hoặc hai measurement cần ghép theo khóa | join() | Hai stream có thể được chuẩn bị riêng rồi ghép theo cột chung |
| Chỉ nối các kết quả thành một stream, không căn hàng | union() | Không tự ghép giá trị vào cùng hàng |
| Tính toán giữa các field đã thành cột | pivot() rồi map() | map() truy cập trực tiếp các field trong cùng record |

pivot() không phải join tổng quát. Nó lấy một cột giá trị (valueColumn) và trải các nhãn trong columnKey thành các cột. Nếu dữ liệu đến từ hai stream độc lập với khóa ghép riêng, hãy chuẩn bị hai stream rồi dùng join() với điều kiện join tường minh.

Ngược lại, không cần join() hai truy vấn chỉ để ghép temperature và humidity nếu cả hai vốn là field của cùng measurement và có timestamp/series phù hợp. pivot() ngắn hơn và diễn đạt đúng thao tác chuyển dạng.

## 8. Lab tự chứa: pivot hai field cảm biến thành một bản ghi

Lab dùng array.from() để tạo dữ liệu Flux giả lập, không cần bucket hoặc token. Mục tiêu là quan sát dữ liệu dài, dữ liệu rộng, một hàng thiếu field và phép tính sau pivot.

### 8.1. Tạo dữ liệu mẫu

Chạy trong Flux Data Explorer của InfluxDB 2.x:

```flux
import "array"

data = array.from(rows: [
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "supply_kw", _value: 12.5},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "return_kw", _value: 8.1},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "supply_kw", _value: 13.2},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "return_kw", _value: 8.4},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "supply_kw", _value: 7.5},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "return_kw", _value: 5.2},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "supply_kw", _value: 8.0}
])

data
    |> yield(name: "long")
```

Kết quả long có bảy hàng: mỗi hàng là một field tại một timestamp của một thiết bị. Thiết bị ahu-02 ở 10:01 không có field return_kw.

### 8.2. Pivot và xem giá trị null

Tiếp tục trong cùng script:

```flux
wide = data
    |> group(columns: ["_measurement", "site", "device"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )

wide
    |> yield(name: "wide")
```

Kết quả mong đợi:

| device | _time | supply_kw | return_kw |
|---|---|---:|---:|
| ahu-01 | 10:00 | 12.5 | 8.1 |
| ahu-01 | 10:01 | 13.2 | 8.4 |
| ahu-02 | 10:00 | 7.5 | 5.2 |
| ahu-02 | 10:01 | 8.0 | null |

group() ở đây tạo một bảng cho mỗi tổ hợp measurement/site/device. pivot() bỏ _field khỏi group key, vì vậy các hàng supply_kw và return_kw trong cùng thiết bị được ghép với nhau. Tag device và site vẫn được giữ trong kết quả.

### 8.3. Chỉ tính khi đủ dữ liệu

```flux
wide
    |> filter(fn: (r) =>
        exists r.supply_kw and exists r.return_kw
    )
    |> map(fn: (r) => ({
        r with
        net_kw: r.supply_kw - r.return_kw
    }))
    |> yield(name: "complete_rows")
```

Kết quả:

| device | _time | supply_kw | return_kw | net_kw |
|---|---|---:|---:|---:|
| ahu-01 | 10:00 | 12.5 | 8.1 | 4.4 |
| ahu-01 | 10:01 | 13.2 | 8.4 | 4.8 |
| ahu-02 | 10:00 | 7.5 | 5.2 | 2.3 |

Hàng ahu-02 tại 10:01 bị loại khỏi phép tính vì thiếu return_kw; nó vẫn xuất hiện ở output wide để phục vụ kiểm tra chất lượng dữ liệu. Đây là cách tách việc quan sát dữ liệu thiếu khỏi quyết định tính toán.

### 8.4. Thử thay đổi khóa

Đổi:

```flux
|> group(columns: ["_measurement", "site", "device"])
```

thành:

```flux
|> group(columns: ["site"])
```

Khi đó mỗi site là một bảng. Vì device và _measurement không còn nằm trong group key, phải đưa chúng vào rowKey:

```flux
|> pivot(
    rowKey: ["_time", "_measurement", "device"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

Nếu bỏ device khỏi rowKey, hai thiết bị có cùng timestamp có thể bị gộp. Thử group() rỗng và quan sát vì sao phải đưa cả site và device vào rowKey nếu muốn giữ chúng.

## 9. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Sau pivot vẫn có nhiều bảng | Các tag còn trong group key chia dữ liệu thành từng bảng | Kiểm tra group key; chỉ thay bằng group()/group(columns: ...) nếu thực sự muốn gộp |
| Thiếu cột field mong đợi | Field không xuất hiện trong khoảng truy vấn hoặc bị filter mất | Kiểm tra _field trước pivot, measurement, time range và schema nguồn |
| Cột có nhưng giá trị null | Không có hàng tương ứng cho cặp rowKey + columnKey | Kiểm tra timestamp và field thiếu; không tự coi null là 0 |
| Không ghép được hai field | Timestamp không bằng nhau hoặc tag/group key khác nhau | So sánh _time, tags; chuẩn hóa timestamp hoặc aggregate vào cùng window |
| Dữ liệu hai thiết bị bị trộn | device bị loại khỏi group key nhưng không có trong rowKey | Thêm tag vào rowKey hoặc giữ nó trong group key |
| Giá trị ô bị ghi đè | Nhiều hàng cùng cặp rowKey/columnKey | Deduplicate/aggregate hoặc bổ sung chiều phân biệt trước pivot |
| Tên cột khó hiểu | Nhiều cột columnKey được ghép bằng dấu _ | Chuẩn hóa nhãn và kiểm tra collision |
| Query tốn bộ nhớ | Pivot quá nhiều field/giá trị column key hoặc gom toàn bộ group | Lọc sớm, giảm cột, giới hạn group và time range |
| map() báo không có field | Cột không được tạo trong schema của bảng | Kiểm tra field có xuất hiện trong query range; xử lý schema thiếu trước khi truy cập |
| Kết quả sai sau truncateTimeColumn() | Nhiều timestamp bị cắt về cùng thời điểm | Chọn đơn vị phù hợp; aggregate/deduplicate trước pivot |

## 10. Quy tắc tối ưu cho pipeline production

1. **Giới hạn dữ liệu trước pivot:** đặt range() sớm, lọc measurement, tag và _field cần thiết.
2. **Chọn khóa hàng có chủ đích:** thường là _time; thêm device, site, _measurement nếu chúng không được giữ trong group key.
3. **Không gộp group vô điều kiện:** group() rỗng có thể gom lượng dữ liệu lớn vào một bảng; chỉ dùng khi downstream cần cấu trúc đó.
4. **Giữ tập cột nhỏ:** tránh pivot các tag có cardinality cao thành hàng nghìn cột.
5. **Chuẩn hóa timestamp theo nghiệp vụ:** dùng truncateTimeColumn() hoặc aggregateWindow() chỉ khi chấp nhận được việc nhiều mẫu rơi vào cùng thời điểm/cửa sổ.
6. **Xử lý null rõ ràng:** phân biệt thiếu dữ liệu, số 0 và giá trị stale; chọn filter/fill phù hợp với ý nghĩa cảm biến.
7. **Đảm bảo một giá trị cho mỗi ô:** xác định quy tắc khi trùng cặp row/column trước khi pivot.
8. **Kiểm tra schema động:** các cột sinh ra phụ thuộc giá trị columnKey trong khoảng truy vấn; không giả định field luôn có mặt.
9. **Giữ record khi map:** dùng {r with ...} để không làm mất tag và metadata cần cho kết quả.
10. **Đo kết quả thực tế:** so sánh số hàng trước/sau, số hàng thiếu field, số bảng, số cột và thời gian query.

## 11. Bài tập củng cố

### Bài 1 — Chọn ba tham số

Bạn truy vấn hai field temperature_c và humidity_pct, muốn mỗi timestamp là một hàng, mỗi field là một cột và lấy giá trị từ _value. Viết lệnh pivot.

**Đáp án:**

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

### Bài 2 — Giữ tag thiết bị

Sau group(columns: ["site"]), bảng cần có một hàng cho mỗi timestamp và thiết bị. rowKey phải gồm những cột nào?

**Đáp án:** Tối thiểu ["_time", "device"]; nếu có nhiều measurement trong cùng bảng, thêm "_measurement". site vẫn nằm trong group key nên được giữ riêng theo bảng.

### Bài 3 — Giải thích giá trị null

Tại 10:00 có temperature_c, nhưng không có humidity_pct. Sau pivot, humidity_pct có giá trị 0 hay null? Vì sao?

**Đáp án:** null, vì không có hàng input nào cho cặp rowKey/columnKey đó. pivot() không tự thay giá trị thiếu bằng 0.

### Bài 4 — Timestamp lệch

Field A có timestamp 10:00:00.100, field B có timestamp 10:00:00.800. Với rowKey: ["_time"], hai field có ghép vào cùng hàng không?

**Đáp án:** Không. Timestamp khác nhau nên tạo hai row key khác nhau. Có thể cắt về cùng đơn vị thời gian hoặc aggregate vào cửa sổ chung, nhưng phải đánh giá nguy cơ nhiều mẫu bị dồn vào một khóa.

### Bài 5 — Trùng một ô

Có hai hàng cùng _time=10:00, _field="temp", device="d1" nhưng _value lần lượt là 28.1 và 28.4. Pivot sẽ chọn gì và nên làm gì?

**Đáp án:** pivot() dùng giá trị cuối cùng gặp được cho cùng cặp rowKey/columnKey. Không nên dựa vào thứ tự không được kiểm soát; hãy deduplicate, aggregate hoặc xác định nguồn ưu tiên trước khi pivot.

### Bài 6 — Chọn pivot hay join

Hai field supply_kw và return_kw thuộc cùng measurement, cùng thiết bị và timestamp. Chọn pivot() hay join()?

**Đáp án:** pivot() phù hợp vì đây là một stream với _field làm chiều cột. join() phù hợp hơn khi hai nguồn được chuẩn bị thành hai stream riêng và cần ghép theo các khóa cụ thể.

## 12. Checklist trước khi đưa pivot vào query

- [ ] Đã lọc đúng bucket, time range, measurement, tag và field.
- [ ] rowKey nhận diện duy nhất hàng trong từng bảng đầu ra.
- [ ] columnKey chỉ chứa các nhãn cần chuyển thành cột và không gây tên cột mơ hồ.
- [ ] valueColumn trỏ tới đúng cột giá trị.
- [ ] Đã hiểu group key trước/sau pivot và xác định tag nào được giữ.
- [ ] Timestamp của các field cần ghép khớp hoặc đã được chuẩn hóa có chủ đích.
- [ ] Đã xử lý field thiếu, null và duplicate row/column pair.
- [ ] Số cột sau pivot nằm trong giới hạn hợp lý.
- [ ] map() giữ record gốc và xử lý trường hợp field không có mặt.
- [ ] Đã so sánh số hàng/bảng và giá trị đầu ra với dữ liệu dài trước pivot.

## 13. Ghi nhớ và tài liệu tham khảo

- pivot() chuyển giá trị theo chiều dọc thành cột theo chiều ngang; dữ liệu chỉ thay đổi trong stream truy vấn.
- rowKey quyết định danh tính hàng; columnKey tạo tên cột; valueColumn cung cấp giá trị cho ô.
- Group key đầu ra giữ các cột group key đầu vào ngoại trừ columnKey và valueColumn. Các cột khác bị loại nếu không được giữ trong group key hoặc rowKey.
- Cặp rowKey/columnKey không có dữ liệu tạo null; nếu có nhiều giá trị cho cùng cặp, giá trị cuối cùng gặp được được dùng.
- Muốn tính giữa nhiều field, thường lọc field cần thiết, pivot theo _time/_field, rồi tính bằng map().
- Timestamp phải khớp để ghép vào cùng hàng; truncateTimeColumn() và aggregateWindow() có thể chuẩn hóa thời gian nhưng cần tránh làm mất ý nghĩa dữ liệu.
- Bài này áp dụng cho Flux trong InfluxDB 2.x; không suy rộng khả năng chạy Flux sang sản phẩm InfluxDB 3.

Tài liệu chính thức:

1. [Flux — pivot() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/) — tham số, group key đầu ra, null và cách xử lý cặp row/column trùng.
2. [InfluxDB OSS 2.x — Use multiple fields in a calculation](https://docs.influxdata.com/influxdb/v2/query-data/common-queries/multiple-fields-in-calculations/) — lọc field, pivot theo timestamp và tính toán bằng map.
3. [InfluxDB OSS 2.x — Flux data model](https://docs.influxdata.com/influxdb/v2/get-started/data-model/) — stream of tables, group key, table, row và column.
4. [InfluxDB OSS 2.x — Group data](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/) — thay đổi group key và phân vùng bảng.
5. [InfluxDB OSS 2.x — Operate on timestamps with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/operate-on-timestamps/) — chuẩn hóa timestamp bằng truncateTimeColumn() để hỗ trợ pivot/join.
6. [InfluxDB OSS 2.x — FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/) — khác biệt cấu trúc dữ liệu Flux và cách dùng pivot()/schema.fieldsAsCols().
