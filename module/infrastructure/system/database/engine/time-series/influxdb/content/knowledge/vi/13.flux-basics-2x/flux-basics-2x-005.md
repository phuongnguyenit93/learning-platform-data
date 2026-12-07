# from(), range() và filter() để giới hạn dữ liệu

> **Chương:** Flux cơ bản (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Xây dựng truy vấn Flux cơ bản trên InfluxDB 2.x bằng ba bước: chọn bucket với `from()`, giới hạn thời gian bằng `range()` và lọc measurement, field, tag hoặc giá trị bằng `filter()`. Bài tập trung vào cấu trúc bảng Flux, group key, ranh giới thời gian và cách viết điều kiện rõ ràng, hiệu quả.

## 1. Vì sao một truy vấn Flux thường bắt đầu bằng ba hàm này?

Giả sử nhà máy có hàng trăm cảm biến gửi nhiệt độ và độ ẩm vào InfluxDB. Người vận hành muốn xem nhiệt độ của thiết bị `s07` tại nhà máy Hà Nội trong 15 phút gần nhất. Dữ liệu có thể gồm nhiều measurement, nhiều thiết bị, nhiều field và hàng triệu timestamp. Nếu truy vấn toàn bộ bucket rồi mới xử lý ở ứng dụng, lượng dữ liệu truyền và bộ nhớ cần dùng sẽ rất lớn.

Flux cung cấp một pipeline ngắn để xác định tập dữ liệu cần đọc:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant" and
        r.device_id == "s07"
    )
```

Ba hàm làm ba việc khác nhau:

1. `from()` chọn **nguồn dữ liệu**, thường là bucket trong InfluxDB.
2. `range()` giới hạn **khoảng thời gian** của cột `_time`.
3. `filter()` giữ lại các record thỏa **điều kiện theo cột**, chẳng hạn measurement, field, tag hoặc giá trị đo.

Pipeline dùng toán tử pipe-forward `|>` để chuyển kết quả của hàm trước thành input của hàm sau. Vì vậy, truy vấn được đọc từ trên xuống như một chuỗi bước biến đổi dữ liệu.

```mermaid
flowchart TD
    A["from(bucket)"] --> B["Stream of Flux tables"]
    B --> C["range(start, stop)"]
    C --> D["Chỉ giữ record trong time range"]
    D --> E["filter(fn: predicate)"]
    E --> F["Chỉ giữ measurement / field / tag / value phù hợp"]
    F --> G["Kết quả: stream of tables"]
```

InfluxDB yêu cầu truy vấn Flux trên dữ liệu time series phải có giới hạn thời gian. Vì vậy, với truy vấn InfluxDB thông thường, `from()` cần được theo sau bởi `range()`. Một bộ lọc tag hoặc field không thay thế được giới hạn thời gian này.

## 2. Hiểu dữ liệu Flux trước khi viết filter

### 2.1. Từ point InfluxDB thành record trong Flux

Một point trong InfluxDB có measurement, tag set, timestamp và một hoặc nhiều field. Ví dụ line protocol:

```text
environment,site=hn_plant,device_id=s07 temp_c=28.5,humidity_pct=61.0 1735689600000000000
```

Point có hai field: `temp_c` và `humidity_pct`. Khi truy vấn bằng Flux, dữ liệu InfluxDB thường được biểu diễn ở dạng bảng dài (*long format*), trong đó field key nằm ở cột `_field` và giá trị của field nằm ở `_value`:

| _time | _measurement | site | device_id | _field | _value |
|---|---|---|---|---|---:|
| 2025-01-01T00:00:00Z | environment | hn_plant | s07 | temp_c | 28.5 |
| 2025-01-01T00:00:00Z | environment | hn_plant | s07 | humidity_pct | 61.0 |

Một point có nhiều field có thể trở thành nhiều record Flux, mỗi record đại diện cho một field value tại timestamp đó. Đây là lý do cần lọc `_field` để xác định loại phép đo, sau đó mới lọc `_value` theo ngưỡng tương ứng.

### 2.2. Các cột quan trọng

| Cột | Ý nghĩa | Ví dụ |
|---|---|---|
| `_time` | Timestamp của record | `2025-01-01T00:00:00Z` |
| `_measurement` | Measurement chứa point | `environment` |
| `_field` | Tên field key | `temp_c` |
| `_value` | Giá trị field | `28.5` |
| Tag columns | Mỗi tag key trở thành một cột | `site`, `device_id` |
| `_start` | Biên bắt đầu do `range()` thêm vào | `2025-01-01T00:00:00Z` |
| `_stop` | Biên kết thúc do `range()` thêm vào | `2025-01-01T00:10:00Z` |

Các cột bắt đầu bằng dấu gạch dưới là cột hệ thống thường dùng trong Flux. Tag key không có tiền tố gạch dưới; ví dụ tag `device_id` trở thành cột `device_id`. Field value không tự trở thành cột mang tên field trong dạng dữ liệu mặc định; nó được biểu diễn qua cặp `_field`/`_value`.

### 2.3. Một stream có thể chứa nhiều table

`from()` không trả về một bảng phẳng duy nhất. Hàm trả về **stream of tables**. Mỗi table có group key, tức danh sách cột có cùng giá trị đối với mọi record trong table.

Trong InfluxDB 2.x, dữ liệu mặc định thường được nhóm theo series, gồm measurement, tag set và field key. Sau khi áp dụng `range()`, group key còn có `_start` và `_stop`. Một group key điển hình:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

Ví dụ với hai thiết bị và hai field, có thể có các table riêng cho từng tổ hợp measurement/tag/field trong cùng khoảng thời gian:

- `environment + site=hn_plant + device_id=s07 + _field=temp_c`
- `environment + site=hn_plant + device_id=s07 + _field=humidity_pct`
- `environment + site=hn_plant + device_id=s08 + _field=temp_c`
- `environment + site=hn_plant + device_id=s08 + _field=humidity_pct`

Đừng hiểu rằng mỗi point là một table. Một table thường chứa nhiều record theo thời gian có cùng group key; mỗi record là một giá trị field tại một timestamp. Điều này giải thích vì sao filter theo tag/field thường làm giảm số record/table được trả về mà vẫn giữ cấu trúc nhóm.

## 3. from(): chọn bucket làm nguồn dữ liệu

### 3.1. Cú pháp cơ bản

`from()` truy vấn dữ liệu từ một nguồn InfluxDB và trả stream of tables:

```flux
from(bucket: "telemetry")
```

Trong InfluxDB 2.x, tham số phổ biến nhất là `bucket`, tên bucket cần đọc. Có thể dùng `bucketID` nếu biết ID bucket:

```flux
from(bucketID: "0261d8287f4d6000")
```

`bucket` và `bucketID` là hai lựa chọn thay thế nhau, không truyền đồng thời. Trong truy vấn chạy ngay trên InfluxDB 2.x, host, org và token thường được xác định bởi ngữ cảnh thực thi/API client; khi dùng `from()` để truy vấn một nguồn InfluxDB từ xa, có thể cần khai báo thêm `host`, `org` hoặc `orgID` và `token` theo tài liệu hàm.

`from()` thuộc Flux prelude nên không cần viết `import` cho package InfluxDB. Tuy nhiên, truy vấn đọc dữ liệu vẫn cần token có quyền đọc bucket ở lớp API/ứng dụng. Đừng nhúng token thật vào script hoặc chia sẻ query có credential.

### 3.2. Chọn đúng bucket

Một hệ thống có thể lưu nhiều loại dữ liệu:

| Bucket | Dữ liệu ví dụ | Khi nào chọn |
|---|---|---|
| `telemetry_raw` | Metrics cảm biến gốc | Phân tích chi tiết, kiểm tra dữ liệu nguồn |
| `telemetry_5m` | Dữ liệu tổng hợp mỗi 5 phút | Dashboard dài hạn |
| `application_logs` | Dữ liệu sự kiện ứng dụng đã mô hình hóa | Điều tra sự kiện theo thời gian |
| `host_metrics` | CPU, memory, disk, network | Theo dõi máy chủ |

Tên bucket trong `from(bucket: "...")` phải khớp bucket có dữ liệu và token hiện tại phải được cấp quyền read. Nếu bucket sai, query có thể chạy nhưng trả rỗng hoặc báo lỗi tùy trường hợp; đừng vội kết luận `filter()` sai.

### 3.3. from() không giới hạn thời gian

`from(bucket: "telemetry")` mới chỉ chọn nguồn. Nó chưa nói cần lấy dữ liệu của một giờ, một ngày hay một năm. Vì thế, không dừng truy vấn tại `from()`:

```flux
// Chỉ chọn bucket, chưa phải truy vấn time-series hoàn chỉnh cho InfluxDB.
from(bucket: "telemetry")
```

Mẫu chuẩn là:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
```

Khoảng thời gian được thêm ngay sau khi chọn nguồn để giới hạn tập dữ liệu sớm nhất có thể.

## 4. range(): giới hạn theo timestamp

### 4.1. Cú pháp và ý nghĩa

`range()` giữ lại các record có `_time` nằm trong khoảng:

```flux
range(start: -1h)
```

- `start` là thời điểm sớm nhất được **bao gồm**.
- `stop` là thời điểm kết thúc **không bao gồm**; mặc định là `now()`.
- `start` là bắt buộc.
- Giá trị thời gian có thể là duration tương đối, timestamp tuyệt đối hoặc số nguyên Unix timestamp theo giây.
- `_time` phải có kiểu time; các record không có giá trị `_time` hợp lệ bị loại.

Ví dụ:

```flux
// 15 phút gần nhất; stop mặc định là now().
from(bucket: "telemetry")
    |> range(start: -15m)

// Từ một giờ trước đến mười phút trước.
from(bucket: "telemetry")
    |> range(start: -1h, stop: -10m)

// Khoảng thời gian tuyệt đối theo UTC.
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T01:00:00Z,
    )

// Timestamp Unix tính bằng giây.
from(bucket: "telemetry")
    |> range(start: 1735689600, stop: 1735693200)
```

Trong truy vấn tương đối, duration được tính so với thời điểm thực thi. `range(start: -1h, stop: -10m)` lấy khoảng từ một giờ trước đến mười phút trước, không lấy mười phút mới nhất.

### 4.2. Biên start bao gồm, stop loại trừ

Khoảng `range()` có quy tắc:

```text
start <= _time < stop
```

Một record có `_time` đúng bằng `start` được giữ lại. Record có `_time` đúng bằng `stop` bị loại.

Quy tắc stop-exclusive hữu ích khi chia dữ liệu thành các cửa sổ liền nhau:

```flux
// Cửa sổ thứ nhất: [00:00, 01:00)
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T01:00:00Z,
    )

// Cửa sổ thứ hai: [01:00, 02:00)
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T01:00:00Z,
        stop: 2025-01-01T02:00:00Z,
    )
```

Một điểm đúng 01:00:00Z không xuất hiện ở cửa sổ thứ nhất, nhưng được bao gồm ở cửa sổ thứ hai. Vì vậy hai khoảng không chồng lặp và không bỏ mất ranh giới.

### 4.3. range() thêm _start và _stop vào group key

Ngoài việc lọc record theo thời gian, `range()` thêm hai cột:

- `_start`: giá trị start của truy vấn.
- `_stop`: giá trị stop của truy vấn.

Hai cột này được thêm vào group key. Các table có record nằm ngoài khoảng thời gian bị loại hoàn toàn; group key của table còn lại được cập nhật theo khoảng mới. Khi nhìn output/debug, đừng nhầm `_start` và `_stop` với timestamp thực tế của từng point: timestamp point vẫn là `_time`.

Ví dụ một table sau range có thể mang group key:

```text
[_start=2025-01-01T00:00:00Z,
 _stop=2025-01-01T01:00:00Z,
 _measurement=environment,
 _field=temp_c,
 site=hn_plant,
 device_id=s07]
```

Mọi record trong table có cùng giá trị cho các cột group key này, nhưng `_time` và `_value` thay đổi theo từng record.

### 4.4. Không dùng range để lọc tag hoặc field

`range()` chỉ giới hạn cột thời gian `_time`. Nếu muốn chọn site hoặc measurement, cần `filter()`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == "hn_plant")
```

Đặt điều kiện time trong `range()` thay vì tự viết một filter trên `_time` giúp Flux và InfluxDB nhận biết rõ phạm vi thời gian, hỗ trợ tối ưu truy vấn và đáp ứng yêu cầu time-bound của InfluxDB.

## 5. filter(): lọc record theo cột

### 5.1. Predicate function và row record r

`filter()` nhận tham số `fn` là một hàm predicate. Predicate được gọi cho từng record; record được biểu diễn bằng biến thường đặt tên `r`. Mỗi cột có thể được truy cập như một thuộc tính của record:

```flux
filter(fn: (r) => r._measurement == "environment")
```

Ý nghĩa:

- `r` đại diện cho record hiện tại.
- `r._measurement` là giá trị cột measurement.
- Biểu thức sau `=>` phải trả về boolean.
- Record có predicate `true` được giữ lại.
- Record có predicate `false` hoặc `null` bị loại.

Tên `r` chỉ là tên biến theo quy ước, có thể dùng tên khác, nhưng `r` giúp ví dụ và tài liệu nhất quán.

### 5.2. Lọc measurement

Một bucket có thể chứa nhiều measurement như `cpu`, `mem`, `disk`, `environment`. Lọc measurement để chỉ giữ loại dữ liệu cần phân tích:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "cpu")
```

`_measurement` là cột hệ thống, không phải tag tự đặt. So sánh chuỗi measurement bằng dấu nháy kép trong Flux.

### 5.3. Lọc field

Trong dạng dữ liệu Flux mặc định, field key nằm trong `_field`, còn giá trị field nằm trong `_value`:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_idle")
```

Không viết `r.usage_idle` trong truy vấn dạng mặc định nếu chưa có bước `pivot()` chuyển field thành cột riêng. Cách đúng ở đây là `r._field == "usage_idle"`.

Một measurement có thể có nhiều field:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or r._field == "usage_user")
    )
```

Kết quả vẫn có các table riêng theo group key của từng field/series; lọc hai field không tự chuyển chúng thành hai cột trong cùng một record. Muốn pivot thành dạng rộng là bước biến đổi khác, nằm ngoài ba hàm trọng tâm của bài này.

### 5.4. Lọc tag

Tag key trở thành cột trong record. Ví dụ measurement `environment` có tag `site` và `device_id`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.site == "hn_plant" and
        r.device_id == "s07"
    )
```

Điều kiện tag giúp chọn thiết bị/địa điểm cụ thể. Tag value là chuỗi, nên so sánh với string literal; không so sánh tag `device_id` với số nguyên chỉ vì giá trị nhìn giống số.

Nếu tên cột có ký tự khiến dot notation khó dùng, có thể truy cập bằng bracket notation:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r["plant-zone"] == "north")
```

Đây vẫn là truy cập một cột trong record `r`.

### 5.5. Lọc theo field value

Sau khi xác định field, có thể lọc theo giá trị trong `_value`. Ví dụ chỉ lấy các lần đo nhiệt độ từ 30°C trở lên:

```flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c"
    )
    |> filter(fn: (r) => r._value >= 30.0)
```

Thực hiện filter field trước filter numeric value để predicate giá trị được áp dụng lên field có kiểu phù hợp. `_value` có kiểu dữ liệu theo field; không giả định tất cả field trong bucket đều là số float. Nếu field là string hoặc boolean, điều kiện so sánh phải phù hợp với kiểu thực tế.

### 5.6. Kết hợp nhiều điều kiện

Predicate hỗ trợ các toán tử logic phổ biến:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `and` | Cả hai điều kiện đúng | `r.site == "hn" and r.device_id == "s07"` |
| `or` | Ít nhất một điều kiện đúng | `r.device_id == "s07" or r.device_id == "s08"` |
| `not` | Phủ định | `not (r.site == "hn")` |
| `==` | Bằng | `r._field == "temp_c"` |
| `!=` | Khác | `r.status != "offline"` |
| `>`, `>=` | Lớn hơn, lớn hơn hoặc bằng | `r._value >= 30.0` |
| `<`, `<=` | Nhỏ hơn, nhỏ hơn hoặc bằng | `r._value < 50.0` |
| `=~` | Khớp biểu thức chính quy | `r.device_id =~ /^s0[78]$/` |

Dùng dấu ngoặc để thể hiện rõ thứ tự kết hợp `and`/`or`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.site == "hn_plant" and
        (r.device_id == "s07" or r.device_id == "s08")
    )
```

Nếu bỏ dấu ngoặc và biểu thức trở nên dài, người đọc dễ hiểu nhầm điều kiện nào phải đồng thời thỏa mãn. Với query thực tế, tách thành nhiều bước filter cũng giúp dễ kiểm tra từng điều kiện.

### 5.7. filter() và bảng rỗng

Mặc định `filter()` loại các table không còn record sau khi lọc (`onEmpty: "drop"`). Nếu muốn giữ table rỗng, có thể chỉ định `onEmpty: "keep"`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(
        fn: (r) => r.site == "site-khong-co",
        onEmpty: "keep",
    )
```

Tùy chọn này hữu ích trong một số pipeline cần giữ cấu trúc table/group key kể cả khi không có record. Nó không tạo ra dữ liệu giả hoặc biến kết quả rỗng thành số 0. Với truy vấn dashboard thông thường, mặc định `drop` thường dễ hiểu hơn.

## 6. Kết hợp from(), range() và filter() theo thứ tự hợp lý

### 6.1. Mẫu truy vấn chuẩn

Một mẫu phổ biến trong InfluxDB 2.x:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temp_c")
    |> filter(fn: (r) => r.site == "hn_plant")
```

Đọc theo từng bước:

1. Chọn bucket `telemetry`.
2. Giữ record trong 15 phút gần nhất.
3. Chỉ lấy measurement `environment`.
4. Chỉ lấy field `temp_c`.
5. Chỉ lấy site `hn_plant`.

Có thể gộp các filter thành một predicate:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

Hai cách biểu diễn cùng mục tiêu logic. Tách bước thường dễ debug; gộp predicate ngắn gọn hơn khi điều kiện đơn giản.

### 6.2. Tại sao range nên đứng sớm?

Time range là giới hạn quan trọng nhất của truy vấn time-series. Đặt `range()` ngay sau `from()` giúp query thể hiện rõ chỉ cần một khoảng dữ liệu, tránh yêu cầu không giới hạn. Các filter measurement/tag/field tiếp theo tiếp tục thu hẹp tập record.

Không nên bắt đầu bằng một phép biến đổi nặng rồi mới giới hạn thời gian. Các thao tác không được pushdown có thể khiến dữ liệu được kéo về xử lý trong bộ nhớ trước khi lọc. Mẫu dễ tối ưu thường là:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r.site == "hn_plant")
    |> filter(fn: (r) => r._field == "temp_c")
```

### 6.3. Filter pushdown: điều kiện đơn giản giúp engine tối ưu

Trong InfluxDB, một số thao tác `range()` và `filter()` có thể được đẩy xuống data source/storage thay vì thực thi hoàn toàn trên dữ liệu đã nạp vào bộ nhớ. Khả năng pushdown phụ thuộc phiên bản engine và dạng biểu thức. Với `filter()`, các giá trị điều kiện tĩnh thường dễ được pushdown hơn; xử lý toán học hoặc nối chuỗi ngay bên trong predicate có thể ngăn pushdown.

Ví dụ khó tối ưu hơn:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == v.provider + v.region)
```

Ví dụ đặt giá trị cần lọc ra ngoài predicate:

```flux
siteFilter = v.provider + v.region

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == siteFilter)
```

Đây là nguyên tắc tối ưu, không phải cam kết rằng mọi query đều pushdown giống nhau ở mọi bản 2.x. Khi cần xác nhận, kiểm tra tài liệu tối ưu truy vấn đúng phiên bản và dùng Flux profiler để đo thời gian/chi phí của query thực tế.

### 6.4. Giới hạn thời gian không thay thế filter tag

Một query có `range(start: -1h)` nhưng không lọc measurement/tag vẫn có thể trả nhiều loại dữ liệu trong bucket. Ngược lại, filter site mà không có range không đáp ứng yêu cầu time-bounded query của InfluxDB. Dùng cả hai:

- `range()` trả lời “khi nào?”
- `filter()` trả lời “loại dữ liệu nào, thiết bị nào, giá trị nào?”

## 7. Ví dụ thực hành: từ dữ liệu cảm biến tới truy vấn

### 7.1. Chuẩn bị dữ liệu mẫu

Giả sử bucket `lab_flux` có các point sau. Timestamp được ghi ở nanosecond và tương ứng ngày 01-01-2025 UTC:

```text
environment,site=hn_plant,device_id=s07 temp_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s07 temp_c=30.2,humidity_pct=60.5 1735689660000000000
environment,site=hn_plant,device_id=s08 temp_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temp_c=31.4,humidity_pct=65.3 1735689600000000000
```

Các dòng minh họa bốn point. Hai field trong mỗi point là `temp_c` và `humidity_pct`. Trước khi chạy query, bảo đảm bucket `lab_flux` có dữ liệu trên và retention còn giữ ngày 01-01-2025; nếu bucket không có dữ liệu hoặc đã hết retention, query đúng cú pháp vẫn có thể trả rỗng.

### 7.2. Lấy tất cả dữ liệu trong 10 phút

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
```

Kết quả có các table được nhóm theo measurement/tag/field. Do mỗi point có hai field, Flux thể hiện chúng thành các record field-value tương ứng trong những table khác nhau.

### 7.3. Chỉ lấy nhiệt độ của site Hà Nội

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

Kết quả chỉ giữ field nhiệt độ ở site Hà Nội, gồm hai thiết bị `s07` và `s08`. Field độ ẩm và record của site Đà Nẵng bị loại.

### 7.4. Chỉ lấy cảm biến s07 có nhiệt độ từ 30°C

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.device_id == "s07"
    )
    |> filter(fn: (r) => r._value >= 30.0)
```

Kết quả là lần đo `temp_c=30.2` của `s07`. Lần đo 28.5 bị loại do không đạt ngưỡng. Điều kiện `_field` được áp dụng trước điều kiện số để `_value` được hiểu là giá trị nhiệt độ dạng numeric.

### 7.5. Dùng time range tương đối cho dashboard

Sau khi lab đã có dữ liệu mới, dashboard thường dùng khoảng tương đối:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

Nếu dashboard cung cấp biến chọn thời gian, có thể dùng `v.timeRangeStart` và `v.timeRangeStop` làm tham số `start`/`stop`:

```flux
from(bucket: "telemetry")
    |> range(
        start: v.timeRangeStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) => r._measurement == "environment")
```

Đây là biến được môi trường dashboard như InfluxDB UI/Grafana cung cấp khi cấu hình phù hợp; script chạy độc lập bằng CLI không tự có `v.timeRangeStart` nếu không truyền biến tương ứng.

## 8. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| Query báo thiếu time range hoặc quá rộng | Chưa gọi `range()` sau `from()` | Thêm `range(start: ...)` |
| Query chạy nhưng không có record | Sai bucket, khoảng thời gian không chứa dữ liệu, filter quá chặt hoặc retention đã xóa dữ liệu | Bỏ filter từng bước, kiểm tra bucket/time range |
| Có dữ liệu nhưng sai measurement | Predicate dùng sai tên `_measurement` | Xác minh tên measurement chính xác |
| Không thấy field mong muốn | Lọc nhầm tên cột như `r.temp_c` | Dùng `r._field == "temp_c"` |
| Filter tag không có tác dụng | Sai tag key/value hoặc nhầm field với tag | Kiểm tra tên cột/tag và schema nguồn |
| So sánh `_value` báo lỗi kiểu | Chưa lọc đúng field; các field có kiểu khác nhau | Lọc `_field` trước rồi mới so sánh số |
| Mất record đúng timestamp biên | Hiểu nhầm stop là inclusive | Nhớ `start <= _time < stop` |
| Không thấy table rỗng ở output | `filter()` mặc định `onEmpty: "drop"` | Dùng `onEmpty: "keep"` nếu pipeline cần giữ |
| Query trả nhiều table | Dữ liệu được chia theo group key/series/field | Xem group key; không giả định một table |
| Query chậm dù có filter | Time range rộng, filter không pushdown hoặc bucket có quá nhiều dữ liệu | Giới hạn thời gian, dùng predicate tĩnh, đo bằng profiler |
| Dùng integer timestamp sai thời điểm | Nhầm đơn vị số nguyên | `range()` nhận integer Unix seconds; kiểm tra UTC và đơn vị |
| CLI chạy được nhưng API không được | Token/org/endpoint ở lớp HTTP khác với query script | Kiểm tra auth và org của request API |

### 8.1. Debug bằng cách thêm từng bước

Khi query phức tạp trả rỗng, đừng viết lại toàn bộ. Bắt đầu từ nguồn và thêm một điều kiện mỗi lần:

```flux
// Bước 1: chỉ nguồn và time range
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)

// Bước 2: thêm measurement
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) => r._measurement == "environment")

// Bước 3: thêm field
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c"
    )

// Bước 4: thêm tag
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

Nếu bước 1 đã rỗng, vấn đề nằm ở bucket/time range/retention hoặc quyền truy cập. Nếu bước 1 có dữ liệu nhưng bước 2 rỗng, kiểm tra measurement. Tiếp tục như vậy để xác định chính xác predicate làm mất dữ liệu.

## 9. Thực hành tự đánh giá

### Bài 1 — Chọn đúng bucket và time range

Bucket `host_metrics` chứa CPU của 30 phút gần nhất. Viết phần đầu query.

**Đáp án:**

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
```

### Bài 2 — Lọc measurement và field

Chỉ lấy `usage_idle` từ measurement `cpu` trong 15 phút gần nhất.

**Đáp án:**

```flux
from(bucket: "host_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
```

### Bài 3 — Lọc tag và ngưỡng số

Chỉ lấy nhiệt độ của thiết bị `s08` ở site `hn_plant` và nhiệt độ lớn hơn 29°C.

**Đáp án:**

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant" and
        r.device_id == "s08"
    )
    |> filter(fn: (r) => r._value > 29.0)
```

### Bài 4 — Chia khoảng thời gian không chồng lặp

Một lần export lấy dữ liệu từ 00:00 tới 01:00; lần kế tiếp lấy 01:00 tới 02:00. Viết hai lệnh range.

**Đáp án:**

```flux
range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T01:00:00Z,
)

range(
    start: 2025-01-01T01:00:00Z,
    stop: 2025-01-01T02:00:00Z,
)
```

Do stop-exclusive và start-inclusive, record tại đúng 01:00 thuộc khoảng thứ hai.

### Bài 5 — Vì sao query không có field value column temp_c?

Bạn chạy `from(bucket: "telemetry")` và thấy `_field` có giá trị `temp_c`, `_value` có giá trị 28.5, nhưng không thấy cột `temp_c`.

**Đáp án:** Flux mặc định trả dữ liệu dạng long; tên field nằm trong `_field` và giá trị nằm trong `_value`. Muốn chuyển field thành cột riêng phải dùng bước pivot/fieldsAsCols khác; không viết `r.temp_c` trong query cơ bản này.

### Câu hỏi tự kiểm tra

1. **`from()` chọn gì?** Bucket hoặc bucket ID làm nguồn dữ liệu.
2. **`from()` có tự giới hạn thời gian không?** Không; truy vấn InfluxDB cần thêm `range()`.
3. **`range(start: -1h)` nghĩa là gì?** Lấy từ một giờ trước tới stop mặc định là now.
4. **Start và stop có cùng quy tắc biên không?** Không; start inclusive, stop exclusive.
5. **`range()` lọc cột nào?** `_time`.
6. **`range()` thêm cột gì?** `_start` và `_stop`; hai cột tham gia group key.
7. **`filter()` nhận tham số chính nào?** Hàm predicate `fn` nhận record `r` và trả boolean.
8. **Measurement được lọc bằng cột nào?** `_measurement`.
9. **Field key và field value nằm ở đâu?** `_field` và `_value`.
10. **Tag key `site` được truy cập thế nào?** `r.site` hoặc `r["site"]`.
11. **Predicate false hoặc null xử lý ra sao?** Record bị loại.
12. **`filter()` mặc định xử lý table rỗng thế nào?** `onEmpty: "drop"`.
13. **Vì sao nên lọc field trước khi so sánh `_value`?** Để phép so sánh phù hợp kiểu dữ liệu của field đã chọn.
14. **Một query có thể trả nhiều table không?** Có; dữ liệu được nhóm theo group key như measurement, tag và field.
15. **Làm gì khi query trả rỗng?** Kiểm tra nguồn bucket/time range trước, sau đó thêm measurement, field và tag filter từng bước.

## 10. Tài liệu tham khảo chính thức

- [InfluxDB OSS 2.x — Query InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/).
- [Flux — from() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/from/).
- [Flux — range() function](https://docs.influxdata.com/flux/v0/stdlib/universe/range/).
- [Flux — filter() function](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
- [InfluxDB OSS 2.x — Query fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
- [InfluxDB OSS 2.x — Flux data model and group keys](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 2.x — Flux query basics](https://docs.influxdata.com/influxdb/v2/get-started/query/).

**Ghi nhớ:** `from()` chọn bucket; `range()` bắt buộc giới hạn `_time` với start-inclusive/stop-exclusive; `filter()` giữ record theo predicate trên cột measurement, field, tag hoặc value. Flux trả stream of tables theo group key, không phải lúc nào cũng một bảng phẳng. Viết ba bước theo thứ tự rõ ràng, chọn time range hẹp và dùng điều kiện tĩnh giúp query dễ hiểu, dễ kiểm tra và có cơ hội được engine tối ưu.
