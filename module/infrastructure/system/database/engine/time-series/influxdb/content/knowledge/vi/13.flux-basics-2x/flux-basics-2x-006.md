# keep(), drop(), rename() và tổ chức cột

> **Chương:** Flux cơ bản (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, các thế hệ InfluxDB, thu thập bằng Telegraf, lưu giữ và vận hành.

## 1. Từ dữ liệu Flux đến bảng kết quả dễ dùng

Một truy vấn Flux thường trả về **stream gồm nhiều table**. Mỗi table có các cột như `_time`, `_value`, `_field`, `_measurement` và các tag keys. Bảng có thể còn chứa metadata như `_start`, `_stop`. Sau khi lọc và tính toán, ứng dụng có thể chỉ cần một vài cột để vẽ biểu đồ, xuất CSV hoặc chuyển kết quả sang bước xử lý tiếp theo.

Ba hàm tổ chức schema thường dùng:

- **`keep()`:** giữ lại các cột được chỉ định; loại các cột còn lại.
- **`drop()`:** loại các cột được chỉ định; giữ các cột khác.
- **`rename()`:** đổi tên cột trong bảng kết quả.

Đây là các phép biến đổi **cấu trúc bảng**. Chúng không lọc record theo giá trị như `filter()`, không thay đổi dữ liệu đã lưu trong bucket và không tự chuyển dữ liệu dạng dài thành dạng rộng như `pivot()`. Chúng giúp chuẩn hóa schema đầu ra của pipeline Flux.

```mermaid
flowchart TD
    A["from(bucket)"] --> B["range(start)"]
    B --> C["filter(fn: row predicate)"]
    C --> D["aggregate / transform"]
    D --> E{"Tổ chức cột"}
    E --> F["keep(): giữ cột cần"]
    E --> G["drop(): bỏ cột thừa"]
    F --> H["rename(): đổi tên cột"]
    G --> H
    H --> I["Bảng kết quả cho chart / API / export"]
```

Trong bài này, các ví dụ dùng **InfluxDB 2.x với Flux**. Flux vẫn được hỗ trợ cho InfluxDB 1.x (khi bật) và 2.x, nhưng đang ở chế độ bảo trì; InfluxDB 3 không hỗ trợ Flux chính thức. Nếu chuyển sang InfluxDB 3, cần viết lại pipeline bằng SQL hoặc InfluxQL thay vì giả định các hàm Flux sẽ chạy nguyên trạng. <sup>[1]</sup>

## 2. Hiểu bảng Flux và group key trước khi sửa cột

Flux xử lý dữ liệu dưới dạng stream các table. Mỗi table có:

- **Schema:** danh sách cột và kiểu dữ liệu.
- **Rows:** các record có cùng cấu trúc cột.
- **Group key:** tập cột mà mọi hàng trong table có cùng giá trị.

Với dữ liệu InfluxDB, group key ban đầu thường gồm các cột như `_start`, `_stop`, `_field`, `_measurement` và các tag keys. Ví dụ một table có group key:

```text
[_start, _stop, _field, _measurement, host]
```

Điều này có nghĩa mọi hàng trong table đều có cùng khoảng thời gian, field, measurement và host. Một host khác thường nằm trong table khác.

Ví dụ bảng đầu vào minh họa:

| _time | _start | _stop | _measurement | _field | host | _value |
| --- | --- | --- | --- | --- | --- | ---: |
| 10:00 | 09:00 | 10:00 | cpu | usage_system | app01 | 18.2 |
| 10:01 | 09:00 | 10:00 | cpu | usage_system | app01 | 19.1 |
| 10:02 | 09:00 | 10:00 | cpu | usage_system | app01 | 17.8 |

Mọi hàng trong table trên có cùng `_start`, `_stop`, `_measurement`, `_field` và `host`. Nếu pipeline loại `host` khỏi bảng, cột này cũng bị loại khỏi group key. Khi thay đổi group key, cấu trúc table và cách các phép tổng hợp tiếp theo phân chia dữ liệu có thể thay đổi.

### 2.1. Phân biệt cột thường và group key column

| Cột | Vai trò thường gặp | Có thể là group key? |
| --- | --- | :---: |
| `_time` | Thời điểm của record | Có thể, tùy pipeline |
| `_value` | Giá trị của field | Thường không |
| `_field` | Tên field | Thường có trong group key mặc định |
| `_measurement` | Tên measurement | Thường có trong group key mặc định |
| Tag key như `host`, `region` | Chiều phân loại series | Thường có trong group key |
| `_start`, `_stop` | Biên thời gian của range/window | Thường có trong group key |

Không phải mọi cột bắt đầu bằng dấu gạch dưới đều luôn là group key. Group key phụ thuộc các bước trong pipeline. Có thể kiểm tra bằng `keys()`; hàm `columns()` giúp xem danh sách cột hiện có trong table.

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keys()
```

Kết quả `keys()` liệt kê tên các cột đang nằm trong group key của mỗi table. Dùng phép kiểm tra này trước/sau `keep()`, `drop()` hoặc `rename()` khi kết quả bất ngờ thay đổi số table hoặc cách aggregate.

## 3. keep(): chỉ giữ các cột cần thiết

`keep()` trả về stream chỉ chứa những cột được nêu trong tham số `columns` hoặc được chọn bởi hàm predicate `fn`. Các cột group key không được giữ cũng bị loại khỏi group key.

### 3.1. Giữ theo danh sách columns

Ví dụ chỉ cần timestamp, giá trị CPU và tên host để vẽ biểu đồ:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> keep(columns: ["_time", "_value", "host"])
```

Trước phép keep, bảng có thể chứa `_start`, `_stop`, `_field`, `_measurement` và nhiều tag khác. Sau phép keep chỉ còn `_time`, `_value` và `host`. Nếu `host` nằm trong group key, nó vẫn được giữ trong key; các cột key khác bị bỏ khỏi key.

Kết quả dễ chuyển thành dạng:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | 19.1 | app01 |
| 10:02 | 17.8 | app01 |

### 3.2. Giữ cột bằng predicate

Khi schema có nhiều cột động, có thể chọn theo tên cột:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keep(
      fn: (column) =>
        column == "_time" or
        column == "_value" or
        column == "host" or
        column == "region",
  )
```

Khác với `filter(fn: (r) => ...)`, predicate của `keep(fn: ...)` nhận **tên cột** qua biến `column`, không nhận record `r`. Nó trả true nếu cột được giữ lại và false nếu cột bị loại.

Có thể dùng regex:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> keep(fn: (column) => column =~ /^_time$|^_value$|^host$/)
```

`columns` và `fn` là hai cách chọn thay thế nhau; không truyền cả hai trong cùng một lời gọi `keep()`.

### 3.3. Lưu ý khi keep loại bỏ group key

Giả sử group key ban đầu là:

```text
[_start, _stop, _measurement, _field, host, region]
```

Query:

```flux
data
  |> keep(columns: ["_time", "_value", "host"])
```

Sau phép keep, group key chỉ còn các cột được giữ trong danh sách và vốn thuộc key:

```text
[host]
```

Các cột `_start`, `_stop`, `_measurement`, `_field` và `region` không còn trong bảng và không còn trong group key. Việc này có thể làm mất chiều phân biệt giữa các bảng ở bước xử lý sau. Nếu vẫn cần phân biệt theo region hoặc field, phải giữ các cột đó.

### 3.4. Khi nào keep phù hợp?

- Chuẩn bị bảng đầu ra cho dashboard/API chỉ cần vài cột.
- Loại metadata kỹ thuật không dùng ở bước sau.
- Giảm số cột được truyền tới client hoặc ghi ra file.
- Chuẩn hóa schema trước khi join hoặc export.

Không dùng keep quá sớm nếu các bước sau còn cần `_field`, `_measurement`, tag hoặc biên thời gian. Giữ cột cần thiết tới khi hoàn tất aggregate/join/transform, sau đó mới thu gọn schema.

## 4. drop(): loại cột không cần thiết

`drop()` là phép ngược của `keep()`: nó loại các cột chỉ định và giữ lại các cột khác.

### 4.1. Loại theo danh sách

Ví dụ bỏ metadata khoảng thời gian và một tag không cần cho bảng hiển thị:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> drop(columns: ["_start", "_stop", "debug_source"])
```

Kết quả giữ các cột còn lại như `_time`, `_value`, `_field`, `_measurement`, `host` và những tag khác không bị loại.

### 4.2. Loại bằng predicate

Nếu muốn loại toàn bộ cột có tiền tố `debug_`:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> drop(fn: (column) => column =~ /^debug_/)
```

Predicate nhận tên cột. Ví dụ giữ lại các cột khác với `debug_payload`, `debug_trace_id` và `debug_source` mà không cần liệt kê từng tên.

`columns` và `fn` cũng là hai tham số loại trừ lẫn nhau của `drop()`.

### 4.3. Cột được drop có thể thuộc group key

Nếu `host` là group key column và query loại nó:

```flux
data
  |> drop(columns: ["host"])
```

`host` biến mất khỏi schema và group key. Các table lúc này không còn mang thông tin host trong cấu trúc cột. Nếu group key sau biến đổi trở nên giống nhau, Flux có thể gộp các table; aggregate tiếp theo vì thế có thể tính chung dữ liệu của nhiều host.

Nếu muốn tính trung bình chung giữa các host, hãy thể hiện ý định rõ ràng:

```flux
data
  |> drop(columns: ["host"])
  |> group(columns: [])
  |> mean()
  |> sort(columns: ["_time"])
```

`group(columns: [])` bỏ toàn bộ group key và gộp dữ liệu vào một table. `group()` không bảo đảm thứ tự hàng, vì vậy nếu cần chuỗi theo thời gian hãy gọi `sort(columns: ["_time"])` sau khi group.

Nếu vẫn cần thống kê riêng theo host, đừng drop host trước aggregate. Thay vào đó, giữ host trong group key hoặc nhóm rõ ràng theo `host`.

### 4.4. drop() có thể báo lỗi khi cột không tồn tại

Nếu gọi:

```flux
data
  |> drop(columns: ["debug_source"])
```

nhưng một table không có cột `debug_source`, Flux có thể trả lỗi. Điều này dễ gặp khi nhiều measurement có schema khác nhau. Khi schema không đồng nhất, cân nhắc dùng `drop(fn: (column) => ...)` để chỉ xử lý các cột thực sự xuất hiện theo tên, hoặc chuẩn hóa schema trước.

`keep()` có hành vi khác: các phiên bản Flux hiện đại cho phép giữ danh sách có tên cột không tồn tại; nếu tất cả tên đều không có, kết quả có thể là table rỗng. Vì vậy vẫn cần xác minh schema đầu ra, không coi việc query chạy không lỗi là bằng chứng các cột mong muốn đã có. <sup>[2], [3]</sup>

## 5. rename(): đổi tên cột trong kết quả

`rename()` đổi tên cột mà không thay đổi giá trị của cột. Nếu cột nằm trong group key, tên cột tương ứng trong group key cũng được cập nhật.

### 5.1. Đổi tên theo mapping

Tham số `columns` là record ánh xạ từ tên cột cũ sang tên cột mới:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> rename(columns: {
      _value: "usage_system_pct",
      host: "node",
  })
```

Sau phép rename:

| Tên cột trước | Tên cột sau | Giá trị |
| --- | --- | --- |
| `_time` | `_time` | Không đổi |
| `_value` | `usage_system_pct` | Không đổi |
| `host` | `node` | Không đổi |

Nếu `host` là group key column, group key cũng đổi từ `host` thành `node`. Giá trị tag trong cột vẫn là `app01`, `app02`...; rename chỉ đổi nhãn cột, không đổi giá trị.

### 5.2. Đổi tên bằng hàm fn

Khi cần quy tắc đặt tên theo điều kiện:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> rename(
      fn: (column) =>
        if column == "_value" then "metric_value" else column,
  )
```

Hàm `fn` nhận tên cột và trả về tên mới. Nếu không cần đổi tên, trả lại chính tên cột hiện tại. Cách này hữu ích khi schema thay đổi theo nguồn hoặc khi cần chuẩn hóa tên một nhóm cột.

Ví dụ thêm hậu tố cho mọi cột:

```flux
data
  |> rename(fn: (column) => column + "_export")
```

Không áp dụng quy tắc này một cách máy móc cho pipeline cần dùng các cột hệ thống như `_time` hoặc `_value`; những bước sau có thể không còn nhận ra các tên cột tiêu chuẩn.

### 5.3. Rename group key không phải regroup

Giả sử group key ban đầu:

```text
[_measurement, _field, host]
```

Sau:

```flux
data
  |> rename(columns: {host: "node"})
```

Group key trở thành:

```text
[_measurement, _field, node]
```

Các bảng vẫn được phân nhóm theo cùng giá trị host trước đó, chỉ có tên cột trong key thay đổi. `rename()` không tự gộp các bảng, không thay đổi giá trị tag và không làm thay đổi cách phân nhóm theo giá trị.

### 5.4. Đừng rename cột hệ thống quá sớm

Các hàm Flux thường mong đợi những tên chuẩn:

- `_time`: timestamp.
- `_value`: giá trị đang xử lý.
- `_field`: tên field.
- `_measurement`: measurement.
- `_start`/`_stop`: biên thời gian của range/window.

Ví dụ `mean()` và nhiều hàm aggregate mặc định làm việc trên `_value`. Nếu đổi `_value` thành `temperature` trước khi gọi aggregate, pipeline có thể lỗi vì không còn cột mong đợi.

Thứ tự tốt hơn:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean)
  |> rename(columns: {_value: "temperature_mean"})
  |> keep(columns: ["_time", "host", "temperature_mean"])
```

Giữ tên hệ thống tới khi hoàn tất các phép tính, sau đó mới đổi tên để trình bày.

## 6. Tổ chức cột và group key trong pipeline thực tế

`keep()`, `drop()` và `rename()` thường được dùng sau khi đã chọn đúng dữ liệu và thực hiện phép tính chính. Vị trí của chúng trong pipeline quyết định các cột nào còn sẵn sàng cho bước tiếp theo và các table còn được phân biệt theo chiều nào.

### 6.1. Chuẩn hóa output cho dashboard CPU

Mục tiêu: mỗi host có một chuỗi CPU usage theo thời gian, tên cột cuối cùng thân thiện với dashboard:

```flux
from(bucket: "infra")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value", "host"])
  |> rename(columns: {
      _time: "time",
      _value: "cpu_system_pct",
      host: "node",
  })
```

Ở đây:

1. `range()` giới hạn dữ liệu cần đọc.
2. `filter()` chọn measurement và field.
3. `aggregateWindow()` tính trung bình theo phút khi tên cột chuẩn `_value` còn nguyên.
4. `keep()` chỉ giữ timestamp, giá trị và host.
5. `rename()` chuẩn hóa tên cột cuối cùng cho consumer.

Giữ `host` trong `keep()` giúp mỗi host vẫn có chiều nhận diện. Nếu bỏ `host`, kết quả không còn cột cho biết điểm đo thuộc máy nào.

### 6.2. Chuẩn hóa output cho cảm biến môi trường

Một pipeline khác cần giữ site, room và device để hiển thị từng cảm biến:

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: [
      "_time",
      "_value",
      "site",
      "room",
      "device",
  ])
  |> rename(columns: {
      _time: "observed_at",
      _value: "temperature_c",
      device: "sensor_id",
  })
```

Kết quả có các cột `observed_at`, `temperature_c`, `site`, `room`, `sensor_id`. Đây là schema tiện cho API/JSON. Các tag site/room/device vẫn có giá trị phân biệt; các tag khác như firmware version hoặc debug metadata đã bị loại.

### 6.3. Khi cần gộp nhiều table thành một

Nếu bạn bỏ một tag khỏi group key, group key của các table nguồn có thể trở nên giống nhau và Flux có thể gộp chúng. Khi muốn tính một aggregate trên toàn bộ dữ liệu, hãy thể hiện grouping rõ ràng:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> group(columns: [])
  |> mean()
```

`group(columns: [])` đặt group key rỗng và gộp dữ liệu thành một table. Lúc đó `mean()` tính trên toàn bộ records trong table đã gộp. Nếu muốn trung bình riêng từng host:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> group(columns: ["host"])
  |> mean()
```

Chọn group key theo nghiệp vụ trước khi aggregate. `drop()`/`keep()` có thể làm các group key trùng nhau và khiến table được gộp; dùng `group()` để xác định rõ chiều nhóm mong muốn. `group()` cũng không bảo đảm thứ tự hàng, nên dùng `sort()` sau đó nếu cần thứ tự xác định.

### 6.4. keep/drop không đổi thứ tự cột theo danh sách

Tham số `columns` là danh sách **cột cần giữ hoặc bỏ**, không phải hợp đồng sắp xếp cột cho mọi client. Ứng dụng nên truy cập dữ liệu theo tên cột, không dựa vào vị trí cố định. Nếu cần định dạng schema cuối cùng cho CSV/JSON, hãy kiểm tra header thực tế hoặc chuyển sang bước serialize có thứ tự được kiểm soát.

### 6.5. keep/drop không thay thế pivot

Trong mô hình long-form, mỗi field thường là một record có `_field` và `_value`. `keep()` và `drop()` chỉ chọn cột; chúng không biến từng field thành một cột riêng. Nếu cần bảng wide có `temperature_c` và `humidity_pct` thành hai cột trên cùng một hàng, dùng `pivot()`:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) =>
      r._field == "temperature_c" or
      r._field == "humidity_pct"
  )
  |> pivot(
      rowKey: ["_time", "site", "room", "device"],
      columnKey: ["_field"],
      valueColumn: "_value",
  )
  |> keep(columns: [
      "_time",
      "site",
      "room",
      "device",
      "temperature_c",
      "humidity_pct",
  ])
```

Ở ví dụ này `pivot()` mới là phép đổi cấu trúc long thành wide; `keep()` chỉ dọn các cột sau pivot. Nếu một field không có ở timestamp nào đó, ô tương ứng có thể null — keep không tạo giá trị thay thế.

## 7. Hiệu năng và thứ tự đặt schema transformations

`keep()`, `drop()` và `rename()` là các schema mutations: chúng thay đổi danh sách cột hoặc tên cột. Khi có thể, hãy lọc dữ liệu và thực hiện aggregate/selector trước, sau đó mới thu gọn schema để tránh làm mất thông tin cần cho các bước xử lý.

Một trình tự thường dễ tối ưu:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> aggregateWindow(every: 1m, fn: mean)
  |> keep(columns: ["_time", "_value", "host"])
  |> rename(columns: {_value: "usage_pct"})
```

Lý do:

- `range()` và `filter()` giảm tập dữ liệu đầu vào.
- Các hàm aggregate/selector còn thấy các cột hệ thống mà chúng cần.
- `keep()` loại metadata không dùng trong kết quả cuối.
- `rename()` chỉ đổi tên ở cuối để phục vụ consumer.

Đây là hướng sắp xếp có lợi trong nhiều pipeline, không phải quy tắc rằng mọi `keep()`/`drop()` đặt trước aggregate đều sai. Một số phép biến đổi có thể được đẩy xuống storage; hiệu năng thực tế phụ thuộc phiên bản Flux, query shape và engine. Đo bằng query profiler hoặc benchmark trên workload đại diện trước khi tối ưu.

### 7.1. Tránh schema mutation không cần thiết sau join

Nếu đang join hai stream, hãy xác định các cột chung và group key phù hợp trước khi join. Đừng join trên nhiều cột rồi dùng hàng loạt `drop()` để che một group key không đúng. Thay đổi group key và điều kiện join đúng từ đầu thường rõ ràng hơn, ít xử lý bảng hơn. <sup>[5]</sup>

### 7.2. Giảm cột không đồng nghĩa giảm số series đã lưu

`keep()` có thể làm response nhỏ hơn vì ít cột được serialize; nó không xóa tag khỏi dữ liệu gốc, không thay đổi cardinality trong storage và không làm database nhẹ đi vĩnh viễn. Tương tự, `rename()` chỉ đổi tên trong kết quả query, không migration schema của bucket.

## 8. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Kết quả thiếu `host` | `keep()` không liệt kê host hoặc `drop()` đã loại nó | Giữ host trong danh sách cột và group key nếu cần phân biệt host |
| Aggregate gộp dữ liệu nhiều host | Tag host bị loại khỏi group key, sau đó regroup/aggregate | Giữ host hoặc gọi `group(columns: ["host"])` trước aggregate |
| `drop()` trả lỗi cột không tồn tại | Schema của một table không có cột được chỉ định | Kiểm tra schema, dùng predicate theo tên cột hoặc chuẩn hóa nguồn |
| `keep()` chạy nhưng bảng không có cột mong muốn | Tên cột gõ sai hoặc schema nguồn khác dự kiến | Kiểm tra `columns()` và `keys()`; xác minh tên cột thực tế |
| Hàm `mean()` không tìm thấy `_value` | `_value` đã bị rename/drop trước aggregate | Giữ `_value` cho tới khi tính xong rồi mới rename |
| Kết quả có group key khác dự kiến | `keep()`/`drop()` đã loại cột thuộc group key | Kiểm tra `keys()` trước và sau phép biến đổi |
| Rename tag làm dashboard không nhận dimension | Đã đổi `host` thành `node` nhưng consumer vẫn đọc `host` | Cập nhật schema contract hoặc giữ tên cũ ở bước serialize khác |
| Dữ liệu không được gộp như mong muốn sau khi drop tag | Group key còn các cột phân biệt khác | Kiểm tra `keys()` rồi dùng `group(columns: [])` hoặc group theo chiều mong muốn |
| Kết quả sau `group()` không theo thời gian | `group()` không bảo đảm thứ tự hàng | Gọi `sort(columns: ["_time"])` |
| Hai cột có tên đích bị trùng | Rename tạo schema không hợp lệ hoặc không rõ ràng | Chọn tên đích duy nhất; kiểm tra schema trước khi rename |

### Quy trình debug ngắn

1. Chạy query tới trước phép `keep/drop/rename` và xem schema.
2. Gọi `columns()` để xác nhận cột hiện có; gọi `keys()` để xem group key.
3. Áp dụng từng phép biến đổi riêng lẻ và xem schema/group key sau mỗi bước.
4. Kiểm tra các hàm downstream còn nhận đúng `_time`, `_value`, `_field` và tag cần thiết.
5. Nếu số table thay đổi, kiểm tra lại group key và dùng `group()` có chủ đích.
6. Nếu chỉ khác thứ tự record, thêm `sort()` thay vì cố thay đổi thứ tự cột.

## 9. Bài tập tự kiểm tra có đáp án

**Câu 1.** `keep(columns: ["_time", "_value", "host"])` làm gì?  
**Đáp án:** Chỉ giữ ba cột `_time`, `_value`, `host`; các cột khác bị loại. Nếu cột khác thuộc group key, chúng cũng bị loại khỏi group key.

**Câu 2.** `drop()` khác `filter()` như thế nào?  
**Đáp án:** `drop()` loại cột khỏi schema; `filter()` loại các hàng dựa trên predicate record.

**Câu 3.** `keep(fn:)` nhận đối số là record hay tên cột?  
**Đáp án:** Tên cột qua tham số `column`; `filter(fn:)` mới nhận record `r`.

**Câu 4.** Vì sao drop tag `host` có thể làm aggregate sau đó thay đổi kết quả?  
**Đáp án:** `host` thường là group key. Khi bị loại, host không còn phân biệt table; nếu regroup/aggregate, dữ liệu nhiều host có thể được gộp.

**Câu 5.** Muốn gộp tất cả table thành một trước `mean()`, dùng gì?  
**Đáp án:** `group(columns: [])`, sau đó `mean()`. Nếu cần thứ tự theo thời gian, `sort()` sau group/aggregate.

**Câu 6.** `rename(columns: {host: "node"})` có thay giá trị tag `app01` thành `node` không?  
**Đáp án:** Không. Nó đổi tên cột `host` thành `node`; giá trị trong cột vẫn là `app01`.

**Câu 7.** Nếu đổi `_value` thành `temperature` trước `mean()`, điều gì có thể xảy ra?  
**Đáp án:** Hàm aggregate mặc định không còn thấy cột `_value` cần thiết và pipeline có thể lỗi. Rename sau aggregate.

**Câu 8.** `rename()` trên một group key column có cập nhật group key không?  
**Đáp án:** Có. Tên cột trong group key được đổi theo tên mới; các giá trị nhóm không thay đổi.

**Câu 9.** `drop(columns: ["debug_source"])` chạy trên nhiều measurement có schema khác nhau và một measurement thiếu cột này. Rủi ro?  
**Đáp án:** `drop()` có thể trả lỗi vì cột được chỉ định không tồn tại trong table đó. Kiểm tra schema hoặc dùng predicate phù hợp.

**Câu 10.** `keep()` có chuyển dữ liệu long thành wide không?  
**Đáp án:** Không. `keep()` chỉ chọn cột; dùng `pivot()` để chuyển giá trị `_field` thành các cột riêng.

## 10. Checklist tổ chức schema Flux

- [ ] Xác định các cột cần cho bước downstream trước khi dùng `keep()` hoặc `drop()`.
- [ ] Kiểm tra group key bằng `keys()` khi có tag hoặc metadata bị loại.
- [ ] Dùng `keep(columns:)` khi biết rõ schema; dùng `keep(fn:)` khi cần chọn theo tên động.
- [ ] Dùng `drop(fn:)` nếu schema có thể thay đổi giữa các table; không giả định cột luôn tồn tại.
- [ ] Không truyền đồng thời `columns` và `fn` cho cùng một lời gọi.
- [ ] Giữ `_time`, `_value`, `_field`, `_measurement` tới khi hoàn tất các hàm cần chúng.
- [ ] Rename sau aggregate/selector khi muốn đổi tên cột đầu ra.
- [ ] Nếu muốn gộp table, gọi `group(columns: [])` hoặc group theo key rõ ràng.
- [ ] Gọi `sort()` sau `group()` nếu thứ tự hàng quan trọng.
- [ ] Dùng `pivot()` khi cần đổi long thành wide; không nhầm với keep/drop.
- [ ] Nhớ các phép biến đổi chỉ ảnh hưởng query result, không sửa dữ liệu đã lưu.
- [ ] Giới hạn phạm vi Flux ở InfluxDB 1.x/2.x; khi chuyển InfluxDB 3 cần chuyển đổi truy vấn sang SQL/InfluxQL.

### Tài liệu tham khảo chính thức

1. [InfluxData — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): trạng thái bảo trì của Flux và phạm vi hỗ trợ 1.x/2.x so với InfluxDB 3.
2. [InfluxDB 2 — keep() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/keep/): chọn cột theo danh sách/predicate và tác động tới group key.
3. [InfluxDB 2 — drop() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/drop/): loại cột theo danh sách/predicate, lỗi khi cột không tồn tại và tác động tới group key.
4. [Flux — rename() function](https://docs.influxdata.com/flux/v0/stdlib/universe/rename/): mapping tên cột, predicate và cập nhật tên trong group key.
5. [InfluxDB 2 — Group data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/): group key, group(), regroup và sort.
6. [InfluxData — Optimizing Flux performance](https://awesome.influxdata.com/docs/part-2/optimizing-flux-performance/): schema mutations, pushdown patterns và cách tránh drop không cần thiết sau join.

**Ghi nhớ:** `keep()` chọn cột cần giữ, `drop()` loại cột thừa, `rename()` đổi nhãn cột. Cả ba có thể ảnh hưởng group key, nên hãy kiểm tra group key trước khi aggregate/join. Giữ các cột hệ thống tới khi hoàn tất phép tính, chuẩn hóa schema ở cuối pipeline và nhớ rằng thay đổi này chỉ tác động kết quả Flux, không sửa dữ liệu gốc trong bucket.
