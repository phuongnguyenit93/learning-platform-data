# Stream of tables, group key và cách đọc kết quả

> **Chương: Flux cơ bản (2.x).** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào cách tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB. Nội dung này giải thích mô hình dữ liệu của Flux 2.x: một query tạo ra **stream of tables**, mỗi table có các hàng, cột và **group key**. Hiểu group key là điều kiện tiên quyết để đọc đúng kết quả và dự đoán tác động của `group()`, `aggregateWindow()`, `pivot()`, `sort()` và các selector.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả cấu trúc `stream → table → row/column` trong Flux.
2. Giải thích group key là tập cột có giá trị cố định trong mỗi table và dùng để phân chia stream thành các nhóm.
3. Nhận biết group key thường được tạo ra từ measurement, field, tags và các cột thời gian của `range()`.
4. Dự đoán một phép `filter()`, `group()`, `keep()`, `drop()` hoặc `pivot()` thay đổi số table và group key như thế nào.
5. Phân biệt thao tác chạy **trên từng table** với thao tác tổng hợp trên toàn bộ dữ liệu.
6. Giải thích vì sao `first()`, `last()`, `limit()` và `top()` có thể trả kết quả theo từng nhóm.
7. Đọc annotated CSV: `#datatype`, `#group`, `#default`, tên cột và `table` ID.
8. Viết query Flux có group key rõ ràng, sắp xếp lại sau khi regroup và kiểm tra kết quả bằng ví dụ cảm biến/metrics.

## 2. Mô hình dữ liệu Flux: stream of tables

Flux không xử lý toàn bộ dữ liệu như một bảng SQL duy nhất. Một query Flux thường trả về **stream of tables** (luồng gồm nhiều bảng). Mỗi table chứa:

- **Columns:** các cột như `_time`, `_measurement`, `_field`, `_value` và tags.
- **Rows:** các bản ghi có cùng cấu trúc cột.
- **Group key:** danh sách cột dùng để xác định nhóm; mọi hàng trong một table có cùng giá trị trên các cột thuộc group key.

Mô hình phân cấp:

```mermaid
flowchart TB
    S["Stream of tables"] --> T1["Table A<br/>group key: _measurement=cpu, host=web-01, _field=usage_idle"]
    S --> T2["Table B<br/>group key: _measurement=cpu, host=web-02, _field=usage_idle"]
    S --> T3["Table C<br/>group key: _measurement=cpu, host=web-01, _field=usage_user"]
    T1 --> R1["Rows: _time, _value, ..."]
    T2 --> R2["Rows: _time, _value, ..."]
    T3 --> R3["Rows: _time, _value, ..."]
```

Một stream có thể chứa một table hoặc hàng nghìn table. Số table phụ thuộc vào các tổ hợp giá trị group key trong dữ liệu và các phép biến đổi trước đó.

### 2.1. Ví dụ hai thiết bị, hai field

Giả sử bucket `factory_metrics` có các điểm:

| _time | _measurement | host | _field | _value |
|---|---|---|---|---:|
| 10:00 | cpu | web-01 | usage_idle | 82.1 |
| 10:10 | cpu | web-01 | usage_idle | 80.4 |
| 10:00 | cpu | web-02 | usage_idle | 76.2 |
| 10:10 | cpu | web-02 | usage_idle | 78.0 |
| 10:00 | cpu | web-01 | usage_user | 12.0 |
| 10:10 | cpu | web-01 | usage_user | 14.2 |

Nếu InfluxDB tạo bảng theo các series/field riêng, kết quả ban đầu thường có ba table:

- Table A: `_measurement=cpu`, `host=web-01`, `_field=usage_idle`.
- Table B: `_measurement=cpu`, `host=web-02`, `_field=usage_idle`.
- Table C: `_measurement=cpu`, `host=web-01`, `_field=usage_user`.

Các cột `_time` và `_value` thay đổi theo từng hàng; các cột group key có giá trị giống nhau trong mọi hàng của table tương ứng.

### 2.2. Group key không phải primary key của từng row

Group key nhận diện **một nhóm table**, không nhất thiết nhận diện duy nhất một hàng. Ví dụ, group key `_measurement=cpu, host=web-01, _field=usage_idle` có thể chứa hàng trăm timestamp. Trong một table, nhiều hàng có cùng measurement, host và field nhưng có `_time` khác nhau.

Đừng nhầm:

- **Group key:** xác định các hàng được xếp chung trong một table.
- **Row identity:** một hàng dữ liệu cụ thể, thường cần xem cả thời gian và các giá trị.
- **Series identity trong InfluxDB:** measurement cộng tag set; trong Flux, field cũng tham gia phân tách table ở kết quả truy vấn.

## 3. Group key được hình thành như thế nào?

### 3.1. Từ from() và range()

Một query cơ bản:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
```

- `from()` đọc dữ liệu từ bucket và trả stream các table được phân nhóm theo cấu trúc series/field.
- `range()` giới hạn thời gian, thêm các cột `_start` và `_stop` vào kết quả; chúng tham gia group key của các table sau range.
- `filter()` chọn các hàng phù hợp. Filter thông thường giữ group key hiện có; nếu toàn bộ hàng của một table bị loại, table đó không còn dữ liệu trong stream.

Trong InfluxDB 2.x, group key ban đầu thường chứa các cột nhận diện measurement, field và tag. Sau `range()`, group key còn có thể chứa `_start` và `_stop`. Tập cột chính xác phụ thuộc schema và các phép biến đổi đã chạy; hãy quan sát kết quả thay vì giả định mọi nguồn đều có cùng tags.

### 3.2. Vì sao _field thường tạo table riêng?

Line protocol có thể ghi nhiều field trong cùng một điểm, nhưng Flux thường biểu diễn mỗi field key thành các hàng có `_field` và `_value`. Vì `_field` thường nằm trong group key, `temperature_c` và `humidity_pct` có thể ở hai table khác nhau.

Điều này giải thích vì sao một query có filter field vẫn tạo nhiều table theo thiết bị, hoặc một phép pivot cần loại `_field` khỏi group key trước khi ghép field thành các cột.

## 4. Cách đọc một table và nhiều table

### 4.1. Đọc từng table như một nhóm dữ liệu

Ví dụ sau lọc CPU idle nhưng giữ riêng từng host:

```flux
from(bucket: "factory_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
```

Kết quả logic có thể là:

**Table 0 — _measurement=cpu, host=web-01, _field=usage_idle**

| _time | _value |
|---|---:|
| 10:00 | 82.1 |
| 10:10 | 80.4 |
| 10:20 | 81.0 |

**Table 1 — _measurement=cpu, host=web-02, _field=usage_idle**

| _time | _value |
|---|---:|
| 10:00 | 76.2 |
| 10:10 | 78.0 |
| 10:20 | 77.3 |

Đây là hai table trong cùng stream. Chúng có cùng tên cột nhưng group key khác nhau do `host` khác nhau.

### 4.2. Một stream không có nghĩa là một bảng duy nhất

Khi xem output trong Data Explorer hoặc CSV, người học có thể thấy nhiều table/group trong cùng một result. Annotated CSV thường đánh dấu từng table bằng cột `table`; khi schema table thay đổi, annotation và header có thể xuất hiện lại. Nếu chỉ nhìn các dòng mà bỏ qua group key, có thể hiểu sai vì sao một phép `last()` trả nhiều hàng hoặc `limit(n: 5)` trả hơn năm hàng.

Một phép biến đổi thông thường được áp dụng **cho từng table** trong stream. Muốn tính toán trên toàn bộ host, phải chủ động regroup để hợp nhất các nhóm cần thiết.

## 5. filter(): lọc hàng nhưng thường giữ group key

Ví dụ:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r.host == "web-01")
```

Filter thứ hai chỉ giữ dữ liệu của `web-01`. Các table thuộc host khác bị loại vì không còn hàng phù hợp. Table còn lại vẫn có group key chứa `host=web-01`; filter không tự gộp các table hoặc xóa tag khỏi group key.

Filter trên field:

```flux
|> filter(fn: (r) => r._field == "usage_idle" and r._value > 80.0)
```

Điều kiện này loại các hàng không đạt ngưỡng. Nó không đổi group key thành một nhóm chung. Nếu sau filter chỉ còn một table, đó là do dữ liệu không còn table khác, không phải filter đã regroup stream.

## 6. group(): chủ động thay đổi cách phân nhóm

`group()` là phép biến đổi cốt lõi để hiểu và điều khiển group key. Nó chia stream thành table theo các cột được chỉ định.

### 6.1. Group theo host và field

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
  |> group(columns: ["host", "_field"])
```

Group key sau bước này chính xác là `host` và `_field`. Các hàng của cùng host/field nằm trong một table. Nếu đầu vào đã có các table cùng group key, chúng có thể được gom lại thành table mới tương ứng.

### 6.2. Bỏ host khỏi group key để tổng hợp nhiều host

Nếu cần tính trung bình CPU idle của tất cả host, lọc measurement/field trước rồi gom về một group:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
  |> group(columns: [])
  |> mean()
```

`group(columns: [])` tạo một nhóm không có cột phân nhóm; các hàng còn lại được đưa vào một table để `mean()` tính trên toàn bộ tập đã lọc. Đây là khác biệt giữa trung bình toàn hệ thống và trung bình riêng từng host.

Nếu bỏ `group(columns: [])`, `mean()` chạy trên từng table ban đầu; mỗi host sẽ có trung bình riêng. Cả hai kết quả đều hợp lệ nhưng trả lời hai câu hỏi nghiệp vụ khác nhau.

### 6.3. Group theo tag, measurement và field

Ví dụ tính trung bình CPU idle theo từng site:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: ["_measurement", "_field", "site"])
  |> mean()
```

Host bị loại khỏi group key nên các host trong cùng site/measurement/field được gộp. Nếu vẫn muốn tách theo host, thêm `"host"` vào danh sách.

### 6.4. mode: "except"

Mặc định `group()` dùng `mode: "by"`: group theo các cột được liệt kê. `mode: "except"` có nghĩa group theo tất cả cột của input ngoại trừ các cột được chỉ định. Ví dụ, để loại các cột thay đổi theo từng hàng như `_time` và `_value` khỏi danh sách phân nhóm:

```flux
|> group(columns: ["_time", "_value"], mode: "except")
```

Ví dụ này nhóm theo các cột còn lại như `_start`, `_stop`, `_measurement`, `_field` và tags; group key có thể bao gồm cả cột vốn không thuộc group key ban đầu. Nếu quên loại `_time` hoặc field biến động theo từng hàng, số table có thể tăng mạnh. Dùng `mode: "by"` với danh sách rõ ràng khi muốn kiểm soát chặt số nhóm.

### 6.5. group() không bảo đảm thứ tự hàng

Sau `group()`, thứ tự các table và thứ tự hàng không được bảo đảm. Nếu cần xử lý theo thời gian, phải sắp xếp sau khi regroup:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"])
```

Đừng sort trước rồi group và giả định thứ tự vẫn còn sau group. Hãy đặt `sort()` tại vị trí mà thứ tự cần được đảm bảo.

## 7. keep() và drop(): thay đổi cột và group key

`keep()` giữ lại các cột được chỉ định; `drop()` loại bỏ các cột được chỉ định. Khi một cột thuộc group key bị loại khỏi table, nó cũng không còn là thành phần của group key mới.

### 7.1. Chỉ giữ các cột cần hiển thị

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keep(columns: ["_time", "_value", "_field", "host"])
```

Ví dụ này bỏ các cột không cần thiết để output dễ đọc. Các cột được giữ lại có thể vẫn là group key nếu chúng thuộc group key đầu vào.

### 7.2. Loại một tag khỏi kết quả

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> drop(columns: ["host"])
```

Nếu `host` là group key column, drop nó sẽ loại cột khỏi group key. Tuy nhiên, việc xóa cột không tự động gộp các table đã tách theo host thành một table duy nhất. Để hợp nhất dữ liệu, dùng `group(columns: [])` hoặc group theo tập cột mong muốn một cách tường minh.

### 7.3. Phân biệt drop column và regroup

Hai thao tác có mục tiêu khác nhau:

- `drop(columns: ["host"])`: bỏ cột `host` khỏi nội dung table và group key tương ứng; các table riêng có thể vẫn tồn tại.
- `group(columns: ["_field"])`: tạo lại các table theo `_field`, có thể hợp nhất dữ liệu từ nhiều host vào cùng group.

Khi muốn tổng hợp qua nhiều host, dùng group đúng cách rồi mới aggregate. Không dùng `drop()` như một cách thay thế cho `group()`.

## 8. Thao tác theo từng table: sort, limit, first, last, top

Nhiều hàm trong Flux hoạt động độc lập trên từng table. Nếu stream có 20 table, `limit(n: 5)` có thể giữ tối đa năm hàng **mỗi table**, không phải năm hàng trên toàn stream.

### 8.1. sort() sắp xếp trong mỗi table

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> sort(columns: ["_time"], desc: true)
```

Query sắp xếp hàng theo `_time` giảm dần bên trong từng table. Nó không tạo thứ tự toàn cục giữa tất cả table của stream.

Nếu muốn một bảng kết quả chứa các host đã trộn theo thời gian, regroup trước rồi sort:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
```

### 8.2. limit() là giới hạn theo table

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> limit(n: 5)
```

Nếu có 10 table, query có thể trả tối đa 50 hàng. Để giới hạn năm hàng trên toàn stream:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 5)
```

### 8.3. first() và last() chọn hàng trong mỗi table

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> sort(columns: ["_time"])
  |> first()
```

Vì `first()` chạy trên từng table, query trên có thể trả một hàng đầu tiên cho mỗi host. `last()` tương tự nhưng chọn hàng cuối của từng table. Mặc định, hai hàm xét cột `_value`; hãy sort trước nếu pipeline đã thay đổi thứ tự hàng hoặc nếu muốn xác định rõ thứ tự theo `_time`.

Muốn một hàng mới nhất toàn hệ thống:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
  |> first()
```

Sau khi group thành một table và sort giảm dần, `first()` trả hàng có timestamp mới nhất trong tập đã lọc.

### 8.4. top() và bottom() cũng chịu ảnh hưởng group key

Ví dụ:

```flux
from(bucket: "factory_metrics")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
  |> top(n: 3, columns: ["_value"])
```

Query trả tối đa ba hàng có `_value` lớn nhất **trên mỗi table**. Nếu muốn ba điểm lớn nhất toàn bộ host, thêm:

```flux
|> group(columns: [])
|> top(n: 3, columns: ["_value"])
```

Nếu cần top 3 riêng cho từng host, giữ `host` trong group key. Chọn group key trước `top()` là cách quyết định phạm vi xếp hạng.

## 9. aggregateWindow(): mỗi group có các cửa sổ riêng

`aggregateWindow()` tạo các cửa sổ thời gian và áp dụng aggregate hoặc selector lên mỗi table/group.

Ví dụ tính trung bình CPU idle mỗi 5 phút, riêng từng host:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Nếu group key vẫn chứa `host`, mỗi host có chuỗi cửa sổ riêng. Nếu muốn trung bình chung tất cả host trong mỗi cửa sổ, group trước:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

### 9.1. _time sau aggregateWindow()

`aggregateWindow()` thường dùng `_stop` làm nguồn thời gian mặc định (`timeSrc`) và ghi kết quả vào `_time` (`timeDst`). Vì vậy timestamp sau aggregate có thể là mốc cuối cửa sổ, không phải timestamp của một phép đo gốc.

Có thể cấu hình rõ:

```flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    timeSrc: "_start",
    timeDst: "_time",
    createEmpty: false
  )
```

Chọn `timeSrc` theo cách dashboard muốn gắn nhãn cửa sổ. Không dùng timestamp window label như timestamp của sensor event.

### 9.2. createEmpty và selector

`createEmpty: true` có thể tạo các table/cửa sổ rỗng cho aggregate functions có thể trả kết quả rỗng. Selector functions như `first()` và `last()` không tạo giá trị giả cho cửa sổ không có điểm theo cùng cách aggregate functions làm; cửa sổ rỗng có thể bị loại khỏi output.

Ví dụ:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
```

Khi dashboard cần phân biệt “không có mẫu” với “giá trị bằng 0”, đừng tự điền 0 nếu chưa có quy tắc nghiệp vụ. Kiểm tra xem table/window có thực sự tồn tại và dùng trạng thái thiếu dữ liệu riêng.

## 10. pivot(): chuyển field thành cột và tác động group key

Dữ liệu InfluxDB thường ở dạng long/tall: mỗi field là một hàng với `_field` và `_value`. `pivot()` có thể chuyển các field thành các cột để dễ đọc nhiều đại lượng tại cùng timestamp.

### 10.1. Trước pivot: mỗi field ở table riêng

Ví dụ dữ liệu cảm biến:

| _time | site | device_id | _field | _value |
|---|---|---|---|---:|
| 10:00 | hcm | s01 | temperature_c | 28.4 |
| 10:00 | hcm | s01 | humidity_pct | 66.0 |
| 10:10 | hcm | s01 | temperature_c | 28.7 |
| 10:10 | hcm | s01 | humidity_pct | 65.5 |

Do `_field` thường thuộc group key, các hàng nhiệt độ và độ ẩm ban đầu nằm ở các table khác nhau. Muốn ghép chúng thành một hàng theo timestamp, cần bỏ `_field` khỏi group key trước pivot.

### 10.2. Query pivot đúng cách

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    (r._field == "temperature_c" or r._field == "humidity_pct")
  )
  |> group(columns: ["_measurement", "site", "device_id"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
```

Kết quả:

| _time | _measurement | site | device_id | temperature_c | humidity_pct |
|---|---|---|---|---:|---:|
| 10:00 | sensor_environment | hcm | s01 | 28.4 | 66.0 |
| 10:10 | sensor_environment | hcm | s01 | 28.7 | 65.5 |

Ở đây:

- `rowKey: ["_time"]` xác định các hàng đầu ra theo timestamp.
- `columnKey: ["_field"]` lấy tên field làm tên cột.
- `valueColumn: "_value"` cung cấp giá trị điền vào ô.
- `group()` loại `_field` khỏi group key, cho phép các field khác nhau nằm trong cùng table trước khi pivot.

Nếu giữ `_field` trong group key, mỗi field vẫn ở table riêng và pivot không thể ghép chúng thành một bảng rộng như mong đợi. Nếu loại `device_id` khỏi group key khi nhiều thiết bị cùng timestamp, các bản ghi có thể bị trộn vào cùng nhóm; giữ đủ tag định danh để không ghép nhầm dữ liệu của các thiết bị.

### 10.3. Sau pivot, schema và group key thay đổi

Sau pivot, các field name như `temperature_c` và `humidity_pct` trở thành cột. `_field` và `_value` không còn là cặp cột long-form như trước. Group key đầu ra giữ các cột nhóm của input sau khi loại các cột được dùng trong `rowKey` và `columnKey`; trong ví dụ này, `_measurement`, `site` và `device_id` tiếp tục phân biệt từng table.

Điều này có nghĩa các bước sau pivot phải dùng tên cột mới:

```flux
|> filter(fn: (r) => r.temperature_c > 30.0)
```

Không tiếp tục lọc `r._field` hoặc `r._value` như trước pivot nếu chúng không còn tồn tại.

## 11. union(): hợp nhất stream nhưng không tự sắp xếp

`union()` kết hợp hai hoặc nhiều stream thành một stream:

```flux
cpu = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")

memory = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "mem")

union(tables: [cpu, memory])
  |> sort(columns: ["_time"])
```

Union không bảo đảm thứ tự hàng. Gọi `sort()` sau `union()` để sắp xếp hàng trong từng table. Nếu thật sự cần một thứ tự toàn cục, phải regroup thành một table trước rồi mới sort; chỉ làm vậy khi các dòng có schema và ý nghĩa đủ tương thích để đặt chung. Các stream có thể vẫn chứa nhiều table vì group key của từng nguồn vẫn khác nhau; union không đồng nghĩa với một table duy nhất.

Nếu cần gộp các host trong từng measurement/field trước khi aggregate, regroup theo hai cột đó:

```flux
union(tables: [cpu, memory])
  |> group(columns: ["_measurement", "_field"])
  |> sort(columns: ["_time"])
```

Kết quả vẫn có table riêng cho từng measurement/field. Chỉ dùng `group(columns: [])` để gộp CPU và memory vào cùng một table khi các giá trị thực sự cùng đơn vị và có thể so sánh/tổng hợp có ý nghĩa.

## 12. Đọc kết quả annotated CSV

Flux API của InfluxDB 2.x thường trả kết quả dạng annotated CSV. Ngoài header và dữ liệu, output có các dòng bắt đầu bằng `#` để mô tả schema.

Ví dụ rút gọn:

```csv
#group,false,false,true,true,false,true,true,true,false
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,string,string,string,double
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_measurement,host,_field,_value
,,0,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:00:00Z,cpu,web-01,usage_idle,82.1
,,0,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,cpu,web-01,usage_idle,80.4
,,1,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:00:00Z,cpu,web-02,usage_idle,76.2
,,1,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,cpu,web-02,usage_idle,78.0
```

### 12.1. Ý nghĩa từng dòng annotation

| Dòng | Mục đích |
|---|---|
| `#group` | Đánh dấu cột nào thuộc group key (`true`) và cột nào không (`false`). |
| `#datatype` | Kiểu dữ liệu của từng cột, ví dụ string, long, double, dateTime:RFC3339. |
| `#default` | Giá trị mặc định nếu ô dữ liệu rỗng. |
| Header | Tên các cột thực tế, thường gồm `result`, `table`, `_time`, tags và field columns. |
| Data rows | Các hàng thuộc table tương ứng. |

Trong ví dụ:

- `_start`, `_stop`, `_measurement`, `host` và `_field` được đánh dấu `true`, nghĩa là chúng thuộc group key sau `range()`.
- `_time` và `_value` không thuộc group key.
- `table=0` và `table=1` là ID của table trong response, không phải tag `table` đã lưu trong bucket.
- Hai hàng có `table=0` thuộc cùng table; `table=1` là nhóm khác.

### 12.2. Vì sao CSV có nhiều header block?

Một stream có thể chứa nhiều table có cùng schema nhưng group key khác nhau. Cột `table` xác định các hàng thuộc table nào; mọi hàng của một table nằm liền nhau. Khi schema thay đổi, response có thể bắt đầu block mới với annotation và header mới. Khi đọc bằng script, cần tôn trọng các dấu hiệu này; không parse mọi dòng như một CSV phẳng nếu logic cần biết group key.

Nếu client chỉ cần một tập dữ liệu phẳng, có thể regroup trước khi query trả kết quả hoặc dùng client Flux/CSV parser hiểu annotated CSV. Không bỏ `#group` một cách mù quáng khi ứng dụng cần biết các hàng thuộc host/site nào.

### 12.3. Nhiều yield tạo nhiều named result

Có thể đặt tên cho các kết quả khác nhau:

```flux
base = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")

base
  |> mean()
  |> yield(name: "per_host")

base
  |> group(columns: [])
  |> mean()
  |> yield(name: "all_hosts")
```

Kết quả trả về có thể chứa nhiều result name và nhiều table. `result` trong CSV là tên kết quả từ `yield()`, còn `table` là ID table trong result. Đừng nhầm chúng với measurement hoặc tag.

## 13. Quy trình đọc và debug group key

Khi kết quả không giống dự kiến, hãy kiểm tra lần lượt:

1. **Đầu vào:** measurement, field, tags nào đang tồn tại trong stream?
2. **Sau range:** `_start`/`_stop` có được thêm vào group key không?
3. **Sau filter:** table nào còn hàng, table nào bị loại?
4. **Trước aggregate/selector:** mỗi table đại diện host, device, field hay toàn bộ stream?
5. **Sau group:** danh sách group columns đã đúng câu hỏi nghiệp vụ chưa?
6. **Sau keep/drop:** có group key column nào bị bỏ ngoài ý muốn không?
7. **Sau pivot:** field đã trở thành cột chưa; tên cột có đúng không?
8. **Output:** CSV `#group` có đánh dấu đúng các cột group key không?

### 13.1. Debug bằng cách tách query thành các bước

Thay vì viết ngay pipeline dài:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_environment")
  |> group(columns: ["site", "device_id"])
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> filter(fn: (r) => r.temperature_c > 30.0)
```

hãy chạy từng prefix:

- Chỉ `from()` + `range()` để xem bảng đầu vào.
- Thêm `filter()` để xem số table còn lại.
- Thêm `group()` để kiểm tra cách hợp nhất theo tag.
- Thêm `pivot()` để xác nhận schema wide.
- Cuối cùng mới thêm filter trên cột `temperature_c`.

Mỗi lần chỉ thay đổi một bước giúp xác định chính xác phép biến đổi nào làm thay đổi group key hoặc số table.

## 14. Các lỗi đọc kết quả thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| `limit(n: 5)` trả hơn năm hàng | Có nhiều table; limit áp dụng cho từng table | Regroup trước limit nếu cần giới hạn toàn stream. |
| `last()` trả nhiều hàng | Mỗi table có một hàng cuối | `group(columns: [])` trước last nếu cần một hàng toàn cục. |
| Mean trả trung bình riêng từng host | `host` vẫn là group key | Group bỏ host trước mean nếu cần trung bình chung. |
| Pivot không ghép temperature và humidity | `_field` vẫn nằm trong group key | Group theo tags/measurement trước pivot để loại `_field`. |
| Sau drop host vẫn còn nhiều table | Drop column không tự merge stream | Dùng group với các cột mong muốn. |
| Sort rồi group cho kết quả không theo thứ tự | Group không bảo đảm thứ tự | Sort lại sau group. |
| Top 3 trả ba điểm cho mỗi thiết bị | Group key vẫn tách từng host/device | Group bỏ chiều cần gộp trước top. |
| CSV có nhiều block/header | Stream chứa nhiều table/group | Đọc `#group` và `table` ID. |
| Cột _time sau aggregateWindow khác thời điểm đo | Mặc định dùng window boundary | Chọn `timeSrc` phù hợp và hiểu đây là window label. |
| Filter sau pivot không tìm thấy _value | Pivot đã chuyển _value thành cột field | Dùng tên cột mới như `temperature_c`. |
| Union trả dữ liệu không theo thời gian | Union không bảo toàn thứ tự | Sort sau union. |

## 15. Bài thực hành: phân tích cảm biến theo thiết bị và toàn nhà máy

Giả sử bucket `sensors` lưu measurement `sensor_environment`, tags `site`, `device_id`, fields `temperature_c` và `humidity_pct`.

### Bài 1 — Đọc trung bình riêng từng thiết bị

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> mean()
```

**Đáp án:** mean chạy riêng trên mỗi table ban đầu. Nếu group key còn `site` và `device_id`, mỗi thiết bị có kết quả riêng.

### Bài 2 — Đọc trung bình toàn nhà máy

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> group(columns: [])
  |> mean()
```

**Đáp án:** `group(columns: [])` đưa tất cả hàng đã lọc vào một table; mean tính một giá trị trên toàn bộ thiết bị.

### Bài 3 — Tìm điểm mới nhất của từng thiết bị

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> sort(columns: ["_time"])
  |> last()
```

**Đáp án:** last trả một hàng cuối cho mỗi table, thường tương ứng mỗi device/series trong group key. Nếu cần một điểm mới nhất toàn nhà máy, group rỗng, sort giảm dần rồi first.

### Bài 4 — Pivot nhiệt độ và độ ẩm thành hai cột

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    (r._field == "temperature_c" or r._field == "humidity_pct")
  )
  |> group(columns: ["site", "device_id", "_measurement"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
```

**Đáp án:** group loại `_field` khỏi group key; pivot ghép giá trị hai field thành hai cột ở cùng timestamp. Giữ `site` và `device_id` để không trộn các thiết bị.

### Bài 5 — Top ba điểm nóng nhất toàn nhà máy

```flux
from(bucket: "sensors")
  |> range(start: -7d)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> group(columns: [])
  |> top(n: 3, columns: ["_value"])
```

**Đáp án:** top chạy trên một table duy nhất sau group rỗng, nên trả tối đa ba điểm toàn nhà máy. Nếu bỏ group rỗng, kết quả top ba được tính riêng cho mỗi table/device.

## 16. Nguyên tắc thiết kế query dễ đọc

- **Lọc sớm, regroup có chủ đích:** filter measurement/field/time trước khi gộp để không vô tình trộn dữ liệu không liên quan.
- **Viết rõ group key:** danh sách cột trong `group()` nên thể hiện trực tiếp đơn vị phân tích, như host, device hoặc site.
- **Đặt sort sau group:** mọi thao tác thay đổi grouping có thể làm mất thứ tự mong đợi.
- **Hiểu selector theo table:** first/last/top/limit không mặc định là global.
- **Pivot chỉ khi cần wide form:** long form phù hợp cho nhiều phép biến đổi Flux; pivot làm schema thay đổi và cần giữ đủ tag định danh.
- **Đọc annotated CSV:** group markers giải thích vì sao response có nhiều table.
- **Đặt yield name khi query có nhiều nhánh:** tên kết quả giúp client và người vận hành phân biệt các output.
- **Kiểm tra bằng dữ liệu nhỏ:** dùng vài thiết bị, vài timestamp và hai field để quan sát số table trước khi chạy trên bucket lớn.

## 17. Phạm vi phiên bản

Bài này mô tả **Flux trong InfluxDB 2.x OSS**. Flux là ngôn ngữ truy vấn dạng pipeline, trả stream of tables và dùng group key để điều khiển cách dữ liệu được phân vùng qua các phép biến đổi.

Không áp dụng nguyên xi bài này cho InfluxDB 1.x InfluxQL: InfluxQL có mô hình câu lệnh và cách trả kết quả khác. InfluxDB 3 Core dùng SQL/InfluxQL cho query engine của Core và **không hỗ trợ Flux**; khi chuyển workload sang 3 Core, cần chuyển logic grouping/pivot/aggregate sang SQL và kiểm thử lại semantics, không chỉ thay URL endpoint.

## 18. Checklist trước khi đưa query Flux vào dashboard

- [ ] Đã xác định query trả một hay nhiều table.
- [ ] Đã hiểu các cột thuộc group key sau `from()` và `range()`.
- [ ] Đã lọc đúng measurement, field và time range.
- [ ] Đã chọn group key theo đơn vị phân tích (host/device/site/toàn hệ thống).
- [ ] Đã phân biệt filter với regroup.
- [ ] Đã hiểu keep/drop có thể thay đổi group key nhưng không tự merge các table.
- [ ] Đã sort sau group/union khi cần thứ tự.
- [ ] Đã hiểu limit/first/last/top áp dụng theo table.
- [ ] Đã regroup trước aggregate nếu cần kết quả toàn cục.
- [ ] Đã hiểu _time window label sau aggregateWindow.
- [ ] Đã loại _field khỏi group key trước pivot khi muốn ghép nhiều field.
- [ ] Đã giữ tag định danh để không trộn dữ liệu các thiết bị.
- [ ] Đã đọc #group, #datatype, #default và table ID trong annotated CSV.
- [ ] Đã kiểm tra nhiều yield/result nếu query có nhiều nhánh.
- [ ] Đã xác nhận Flux query chỉ dùng cho môi trường InfluxDB 2.x hỗ trợ Flux.

## 19. Kết luận

Flux trả dữ liệu dưới dạng **stream of tables**. Mỗi table chứa các hàng có cùng group key; group key quyết định những dữ liệu nào được xử lý cùng nhau. Vì vậy, một hàm như `mean()`, `last()` hay `limit()` thường chạy trên từng table. Nếu muốn kết quả toàn cục, phải thay đổi group key trước khi gọi hàm.

Khi đọc kết quả, hãy quan sát group key và ranh giới table, không chỉ nhìn các hàng. `group()` xác định lại nhóm, `keep()/drop()` thay đổi cột và có thể thay group key, `aggregateWindow()` tạo cửa sổ theo từng nhóm, còn `pivot()` đổi dữ liệu long thành wide. Nắm được các quy tắc này giúp giải thích đúng số lượng hàng, timestamp, bảng kết quả và tránh gộp nhầm metrics giữa các thiết bị.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 2.x — *Group data with Flux*, stream of tables và group key: https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/
2. InfluxDB 2.x — *Process data*, group, aggregate, selector và pivot: https://docs.influxdata.com/influxdb/v2/get-started/process/
3. Flux — *group() function*, group columns và mode: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/group/
4. Flux — *range() function*, _start, _stop và group key: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/
5. Flux — *aggregateWindow() function*, timeSrc/timeDst và group behavior: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregatewindow/
6. Flux — *pivot() function*, rowKey, columnKey và valueColumn: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/
7. Flux — *keep() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/keep/
8. Flux — *drop() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/drop/
9. Flux — *sort() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/sort/
10. Flux — *limit() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/limit/
11. Flux — *first() function*: https://docs.influxdata.com/flux/v0/stdlib/universe/first/
12. Flux — *top() function*: https://docs.influxdata.com/flux/v0/stdlib/universe/top/
13. Flux — *union() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/union/
14. InfluxDB 2.x — *Annotated CSV response format*: https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/
15. InfluxDB 3 Core — *Query data with SQL*, migration context from Flux: https://docs.influxdata.com/influxdb3/core/query-data/sql/
