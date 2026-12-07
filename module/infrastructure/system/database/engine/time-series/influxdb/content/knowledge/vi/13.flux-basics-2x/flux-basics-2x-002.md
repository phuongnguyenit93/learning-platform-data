# Cú pháp pipeline, biến, hàm và toán tử |>

> **Chương:** Flux cơ bản (2.x). **Phạm vi:** nền tảng cú pháp Flux trong InfluxDB 2.x: biểu thức pipeline, biến, hàm, closure, record, array và các toán tử thường dùng. Bài tập trung vào cách đọc, tổ chức và tái sử dụng một truy vấn Flux có nhiều bước xử lý. Ví dụ dùng bucket cảm biến **telemetry**, measurement **env_sensor**, tag **site**/**device_id** và field **temperature_c**/**humidity_pct**.

Flux là ngôn ngữ truy vấn dạng biểu thức và xử lý dữ liệu theo pipeline. Một truy vấn thường bắt đầu bằng việc đọc dữ liệu từ bucket, giới hạn thời gian, lọc các hàng cần thiết rồi biến đổi hoặc tổng hợp kết quả. Toán tử **|>** nối các bước đó thành một luồng dễ đọc. Biến giúp đặt tên cho giá trị hoặc kết quả trung gian; hàm và closure giúp đóng gói điều kiện hoặc phép biến đổi có thể dùng lại.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết cấu trúc một script Flux và luồng dữ liệu từ nguồn tới kết quả.
2. Giải thích stream of tables, record và group key ở mức cần thiết để hiểu pipeline.
3. Dùng **|>** để chuyển kết quả của bước trước thành đầu vào của hàm tiếp theo.
4. Khai báo biến, dùng biến trong tham số hàm và tái sử dụng kết quả trung gian.
5. Đọc lời gọi hàm có named arguments và phân biệt tham số bắt buộc/tùy chọn.
6. Viết hàm bằng cú pháp **(tham_so) => biểu_thức** và dùng closure trong **filter()**/**map()**.
7. Hiểu record, array, cập nhật record bằng **{r with ...}** và truy cập cột qua **r.column**.
8. Phân biệt toán tử gán, so sánh, logic, số học và pipe-forward.
9. Tổ chức pipeline dễ kiểm tra, đặt tên kết quả bằng **yield()** và sửa lỗi cú pháp phổ biến.

## 2. Một truy vấn Flux gồm những gì?

Ví dụ tối thiểu cho InfluxDB OSS 2.x:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

Đọc theo thứ tự:

1. **from()** chọn bucket làm nguồn dữ liệu.
2. **range()** giới hạn khoảng thời gian.
3. **filter()** chỉ giữ hàng thuộc measurement và field mong muốn.
4. Kết quả cuối cùng là một stream các bảng Flux, không phải một scalar duy nhất hay JSON array.

Một script Flux có thể gồm nhiều khai báo biến, import package, lời gọi hàm và biểu thức trả kết quả. Các dòng nối bằng **|>** là một pipeline; mỗi hàm nhận kết quả của bước trước rồi trả kết quả cho bước kế tiếp.

### 2.1 Stream of tables

Flux xử lý dữ liệu dưới dạng **stream of tables**. Một stream có thể chứa nhiều bảng; mỗi bảng có các cột như **_time**, **_value**, **_field**, **_measurement** và các tag. Các hàng thường được chia thành những bảng theo group key.

Ví dụ dữ liệu sensor có thể được chia theo measurement, field và tag set. Một bảng chứa chuỗi thời gian của một tổ hợp series; khi filter, group, aggregate hoặc pivot, số bảng và group key có thể thay đổi.

| Khái niệm | Ý nghĩa |
|---|---|
| Stream | Tập hợp các bảng được truyền giữa các bước pipeline |
| Table | Các hàng có cùng schema và group key |
| Record | Một hàng hiện tại, thường được đặt tên biến **r** trong closure |
| Column | Cột dữ liệu như **_time**, **_value**, **site**, **device_id** |
| Group key | Tập cột xác định các hàng thuộc cùng một bảng |

Không nên giả định một truy vấn Flux luôn trả về một bảng. Một phép tổng hợp có thể tạo nhiều bảng nếu group key còn phân biệt theo tag hoặc field. Khi cần kết quả toàn site, hãy hiểu rõ grouping trước khi kết luận tổng số.

### 2.2 Record trong hàm xử lý hàng

Trong các hàm như **filter()** và **map()**, tham số closure thường là một record **r**:

```flux
filter(fn: (r) => r.site == "hcm")
```

**r.site** truy cập giá trị cột **site** của hàng đang xét. **r._value** truy cập giá trị field trong hàng đó. Nếu cột có tên đặc biệt hoặc chứa ký tự không hợp lệ trong identifier, Flux hỗ trợ cách truy cập thuộc tính bằng dấu ngoặc vuông, ví dụ **r["column-name"]**.

Trong Flux, một hàng trong bảng là record; closure được gọi cho từng hàng theo ngữ nghĩa của hàm. Vì vậy **filter()** trả lại các hàng thỏa điều kiện, còn **map()** tạo record mới từ record đầu vào.

## 3. Toán tử pipe-forward |>

### 3.1 Ý nghĩa của pipe-forward

Toán tử **|>** truyền giá trị ở bên trái làm **đối số đầu tiên** cho lời gọi hàm ở bên phải. Ví dụ:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
```

Có thể hiểu tương đương về ý tưởng với lời gọi lồng nhau:

```flux
range(
  tables: from(bucket: "telemetry"),
  start: -1h
)
```

Dạng pipeline thường dễ đọc hơn khi có nhiều bước vì dữ liệu đi từ trên xuống dưới. Pipe-forward không phải phép OR logic, không phải phép nối chuỗi và cũng không phải toán tử shell.

### 3.2 Ghép nhiều bước

```flux
from(bucket: "telemetry")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm")
  |> sort(columns: ["_time"])
```

Mỗi dòng **|>** nhận stream từ bước ngay trước:

- **from()** tạo stream nguồn.
- **range()** giữ các hàng trong khoảng thời gian.
- Các **filter()** lần lượt thu hẹp dữ liệu.
- **sort()** sắp xếp hàng theo timestamp trong từng bảng.

Có thể gộp các điều kiện cùng một **filter()**, nhưng tách thành nhiều bước đôi khi giúp debug dễ hơn. Hãy chọn cách viết mà người bảo trì có thể đọc và kiểm tra từng điều kiện.

### 3.3 Pipe-forward và named arguments

Flux thường gọi hàm bằng named arguments:

```flux
range(start: -1h)
filter(fn: (r) => r._value > 30.0)
aggregateWindow(every: 5m, fn: mean)
```

Khi dùng **|>**, stream được chèn vào tham số đầu tiên của hàm; các tham số khác vẫn truyền theo tên:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._value > 30.0)
  |> aggregateWindow(every: 5m, fn: mean)
```

Không viết **|>** trước một biểu thức không phải lời gọi hàm. Cũng không truyền lại stream bằng một đối số **tables:** nếu pipe-forward đã cung cấp đối số đó; tránh truyền trùng tham số đầu vào.

### 3.4 Khi nào không cần |>

Không phải biểu thức Flux nào cũng cần pipe. Biến, hằng, phép tính scalar và lời gọi hàm độc lập có thể viết trực tiếp:

```flux
threshold = 30.0
window = 5m
fahrenheit = (celsius) => celsius * 1.8 + 32.0
```

Ở đây chưa có stream để truyền qua pipeline. Khi gọi hàm xử lý bảng hoặc stream, **|>** thường là cách biểu đạt tự nhiên nhất.

## 4. Biến và phạm vi trong Flux

### 4.1 Khai báo biến bằng dấu =

Flux dùng **=** để gán một biểu thức cho tên biến:

```flux
bucketName = "telemetry"
lookback = -2h
threshold = 30.0

from(bucket: bucketName)
  |> range(start: lookback)
  |> filter(fn: (r) => r._value >= threshold)
```

Tên biến có thể biểu diễn chuỗi, duration, số, boolean, record, array, function hoặc stream. Tên biến phân biệt chữ hoa/thường; nên dùng tên mô tả mục đích thay vì tên quá ngắn.

**=** trong khai báo biến khác với **==** trong điều kiện so sánh. Flux không dùng phép gán để thay đổi giá trị biến đã khai báo; hãy tạo một tên khác nếu cần biểu thức khác.

### 4.2 Đặt tên cho pipeline trung gian

```flux
bucketName = "telemetry"
startTime = -6h

sensorData =
  from(bucket: bucketName)
    |> range(start: startTime)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")

sensorData
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "hcm_temperature")
```

Biến **sensorData** đặt tên cho stream sau khi đã chọn measurement và field. Bước sau dùng lại stream đó và thêm điều kiện site. Cách này làm rõ ranh giới giữa phần chuẩn bị dữ liệu và phần phân tích cụ thể.

### 4.3 Tái sử dụng cùng một stream cho nhiều kết quả

Có thể dùng một stream trung gian cho nhiều nhánh truy vấn:

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> aggregateWindow(every: 1h, fn: mean, createEmpty: false)
  |> yield(name: "hourly_mean")

base
  |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
  |> yield(name: "hourly_max")
```

Mỗi nhánh áp dụng một phép biến đổi khác lên cùng biểu thức nguồn. **yield()** đặt tên kết quả để client có thể phân biệt các bảng đầu ra. Khi dùng nhiều nhánh, hãy đảm bảo mỗi **yield** có tên khác nhau và query client xử lý nhiều result table.

### 4.4 Phạm vi biến và thứ tự khai báo

Khai báo biến trước khi sử dụng để script dễ đọc và tránh tham chiếu khó hiểu. Các tên trong cùng phạm vi không nên khai báo lặp lại với ý định ghi đè. Flux đánh giá các biểu thức theo mô hình khai báo; không dùng **=** như một lệnh cập nhật trạng thái tuần tự kiểu imperative.

Có thể đặt hằng cấu hình ở đầu script:

```flux
bucketName = "telemetry"
siteName = "hcm"
windowSize = 10m
minimumTemperature = 18.0
maximumTemperature = 35.0

from(bucket: bucketName)
  |> range(start: -12h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == siteName
  )
  |> filter(fn: (r) =>
    r._value >= minimumTemperature and
    r._value <= maximumTemperature
  )
  |> aggregateWindow(every: windowSize, fn: mean)
```

Khi thay đổi cấu hình truy vấn, chỉ cần sửa giá trị biến đầu script. Tránh sao chép cùng một literal vào nhiều vị trí vì dễ làm các nhánh truy vấn không nhất quán.

## 5. Hàm, lời gọi hàm và named arguments

### 5.1 Hàm là giá trị có thể gọi

Flux có nhiều hàm dựng sẵn cho việc đọc và biến đổi dữ liệu: **from()**, **range()**, **filter()**, **map()**, **group()**, **sort()**, **aggregateWindow()**, **mean()**, **count()** và **yield()**.

Một lời gọi hàm có dạng tổng quát:

```flux
functionName(requiredArgument: value, optionalArgument: value)
```

Tên tham số giúp câu truy vấn rõ nghĩa. Ví dụ:

```flux
aggregateWindow(
  every: 5m,
  fn: mean,
  createEmpty: false
)
```

- **every** chỉ độ dài cửa sổ.
- **fn** nhận hàm tổng hợp, ở đây là **mean**.
- **createEmpty** điều khiển việc tạo cửa sổ rỗng theo hành vi của hàm.

Không nhầm **fn: mean** với **fn: mean()**: ở đây tham số **fn** nhận **giá trị hàm**, chưa gọi hàm tổng hợp ngay tại chỗ.

### 5.2 Hàm có tham số và biểu thức =>

Flux dùng **=>** để định nghĩa function literal:

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0

toFahrenheit(celsius: 25.0)
```

Hàm **toFahrenheit** nhận một tham số **celsius**, trả về biểu thức số Fahrenheit. Dùng hàm scalar trong **map()**:

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> map(fn: (r) => ({
    r with
    temperature_f: toFahrenheit(celsius: r._value)
  }))
```

**map()** nhận closure xử lý từng record. **r with** giữ lại các cột cũ và thêm/cập nhật cột **temperature_f**. Giá trị **_value** gốc vẫn còn trong record, nhờ đó có thể so sánh Celsius với Fahrenheit trong cùng kết quả.

### 5.3 Closure là hàm có thể dùng biến bên ngoài

Một closure có thể tham chiếu biến đã khai báo bên ngoài:

```flux
minimumTemperature = 30.0

from(bucket: "telemetry")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r._value >= minimumTemperature
  )
```

**filter()** gọi closure cho từng record. Closure dùng **minimumTemperature** để so sánh; khi ngưỡng thay đổi, sửa biến ở một chỗ. Đây là cách tham số hóa điều kiện mà không cần lặp lại logic.

### 5.4 Named arguments làm rõ ý định

Ví dụ có named arguments cho biết rõ tham số nào đang được cấu hình:

```flux
aggregateWindow(every: 5m, fn: mean)
```

Với hàm nhận nhiều tham số, hãy giữ tên đối số; điều đó giúp giảm nhầm lẫn giữa duration, function value, boolean option và column name.

Không phải tham số nào cũng có giá trị mặc định giống nhau giữa mọi hàm. Khi dùng một hàm mới hoặc option ít gặp, kiểm tra signature/tài liệu đúng phiên bản Flux được InfluxDB 2.x hỗ trợ.

## 6. Record, array và truy cập dữ liệu

### 6.1 Truy cập record field

Trong closure, **r** là record hiện tại:

```flux
filter(fn: (r) => r.site == "hcm")
```

Có thể truy cập các cột như **r._time**, **r._value**, **r._field**, **r._measurement**, **r.host**. Tên cột phải tồn tại trong record tại bước hiện tại. Nếu pipeline trước đã dùng **keep()** hoặc **drop()** để bỏ cột, bước sau không thể truy cập cột đó như trước.

### 6.2 Cập nhật record bằng with

```flux
from(bucket: "telemetry")
  |> range(start: -30m)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    temperature_f: (r._value * 1.8) + 32.0,
    is_hot: r._value >= 30.0
  }))
```

Cú pháp **{r with ...}** tạo record dựa trên record cũ, sau đó thêm hoặc thay giá trị các thuộc tính được liệt kê. Các field mới ở ví dụ là **temperature_f** và **is_hot**. Dùng **map()** để đổi từng record; nếu chỉ muốn bỏ cột, hãy dùng hàm chuyên biệt như **drop()**/**keep()** thay vì viết lại toàn bộ record.

### 6.3 Array và danh sách giá trị

Flux dùng array literal với dấu ngoặc vuông:

```flux
sites = ["hcm", "hn", "dn"]
thresholds = [25.0, 30.0, 35.0]
```

Array là danh sách có thứ tự và các phần tử cần có kiểu tương thích. Có thể dùng array làm tham số cho một số hàm, nhưng không nhầm array trong script với stream of tables được trả từ **from()**.

Ví dụ array giúp lưu một tập giá trị cấu hình; nếu cần lọc theo danh sách tag, có thể dùng hàm hỗ trợ phù hợp từ package chuẩn, nhưng cần hiểu rõ kiểu của cột và tham số đầu vào. Không viết **r.site in sites** theo cú pháp SQL nếu Flux function tương ứng chưa được sử dụng.

### 6.4 Record literal và cấu hình có cấu trúc

Record literal dùng dấu ngoặc nhọn:

```flux
sensorInfo = {
  site: "hcm",
  device: "s-01",
  critical: true
}
```

Truy cập thuộc tính bằng dấu chấm, ví dụ **sensorInfo.site**. Record hữu ích khi nhóm một số cấu hình có liên quan; nó khác với một bảng InfluxDB vì không đại diện cho stream nhiều hàng.

## 7. Các nhóm toán tử Flux

### 7.1 Gán và so sánh

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| **=** | Khai báo/gán biến | **threshold = 30.0** |
| **==** | Bằng | **r.site == "hcm"** |
| **!=** | Khác | **r.site != "test"** |
| **>** / **>=** | Lớn hơn / lớn hơn hoặc bằng | **r._value >= 30.0** |
| **<** / **<=** | Nhỏ hơn / nhỏ hơn hoặc bằng | **r._value < 40.0** |
| **=~** | Khớp regex | **r.device_id =~ /^s-/** |
| **!~** | Không khớp regex | **r.device_id !~ /^test/** |

Một lỗi thường gặp là dùng **=** trong biểu thức điều kiện thay cho **==**. **=** dùng khi khai báo biến; phép so sánh bằng dùng **==**.

### 7.2 Toán tử logic

Flux dùng **and**, **or**, **not**:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    (r.site == "hcm" or r.site == "hn")
  )
```

- **and**: tất cả điều kiện phải đúng.
- **or**: ít nhất một nhánh đúng.
- **not**: phủ định biểu thức boolean.

Dùng ngoặc khi kết hợp nhiều nhánh để ý định rõ ràng và dễ review.

### 7.3 Toán tử số học

Các toán tử số học thường dùng gồm cộng (**+**), trừ (**-**), nhân (*) và chia (**/**):

```flux
temperatureOffset = 1.5

from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    adjusted_temperature: r._value + temperatureOffset
  }))
```

Phép toán phải tương thích kiểu dữ liệu. Ví dụ **_value** có thể là integer hoặc float; nếu cần tính toán với hằng float, hãy chuẩn hóa kiểu một cách có chủ đích, ví dụ **float(v: r._value)**. Không giả định mọi field trong bucket đều có cùng kiểu chỉ vì chúng được trả qua cột **_value**.

### 7.4 Pipe-forward không phải toán tử logic

**|>** có vai trò truyền stream sang hàm kế tiếp:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._value > 30.0)
```

Trong khi đó **and**/**or** kết hợp các biểu thức boolean bên trong closure. Không thay **and** bằng **|>**; chúng hoạt động ở hai cấp khác nhau: pipe nối **các bước xử lý stream**, logic nối **các điều kiện**.

## 8. Các hàm pipeline thường gặp và cách kết hợp

Bài này không đi sâu mọi hàm Flux; bảng sau nhắc lại các hàm thường dùng để minh họa cú pháp:

| Hàm | Vai trò | Ví dụ tham số |
|---|---|---|
| **from()** | Đọc bucket | **bucket: "telemetry"** |
| **range()** | Lọc theo thời gian | **start: -1h** |
| **filter()** | Lọc hàng bằng closure | **fn: (r) => r.site == "hcm"** |
| **map()** | Biến đổi từng record | **fn: (r) => ({r with ...})** |
| **group()** | Thay đổi group key | **columns: ["site"]** |
| **sort()** | Sắp xếp hàng trong bảng | **columns: ["_time"]** |
| **aggregateWindow()** | Chia cửa sổ và áp dụng hàm tổng hợp | **every: 5m, fn: mean** |
| **yield()** | Đặt tên kết quả | **name: "result_name"** |

Ví dụ pipeline kết hợp:

```flux
from(bucket: "telemetry")
  |> range(start: -12h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> map(fn: (r) => ({
    r with
    _value: (float(v: r._value) * 1.8) + 32.0
  }))
  |> group(columns: ["site"])
  |> aggregateWindow(every: 15m, fn: mean, createEmpty: false)
  |> sort(columns: ["_time"])
  |> yield(name: "hcm_temperature_f")
```

Pipeline có thứ tự có chủ đích: chọn nguồn, cắt thời gian, lọc measurement/field/site, chuyển giá trị Celsius sang Fahrenheit trong **_value**, gom theo site, tổng hợp 15 phút, sắp xếp và đặt tên kết quả. Vì **aggregateWindow()** tổng hợp cột **_value**, phép chuyển đổi được thực hiện trên cột đó trước khi tổng hợp.

## 9. Biến và nhiều nhánh kết quả

Có thể tạo các biến cấu hình rồi sử dụng cho nhiều phép đo:

```flux
bucketName = "telemetry"
window = 10m
siteName = "hcm"

base =
  from(bucket: bucketName)
    |> range(start: -24h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c" and
      r.site == siteName
    )

base
  |> aggregateWindow(every: window, fn: mean, createEmpty: false)
  |> yield(name: "mean_temperature")

base
  |> aggregateWindow(every: window, fn: max, createEmpty: false)
  |> yield(name: "max_temperature")
```

Hai nhánh tạo hai kết quả có tên riêng. **mean** trả trung bình trong mỗi cửa sổ, **max** trả giá trị cao nhất. Client phải xử lý cả hai result, không chỉ lấy kết quả đầu tiên.

Nếu chỉ cần một kết quả, có thể bỏ **yield()** cuối cùng vì Flux sẽ tự trả kết quả của biểu thức cuối; tuy nhiên đặt tên rõ ràng giúp dashboard và việc debug dễ hơn.

## 10. filter() và map() — hai closure dễ nhầm

**filter()** quyết định **giữ hay loại** record:

```flux
|> filter(fn: (r) => r._value >= 30.0)
```

**map()** tạo record mới hoặc cập nhật một số cột:

```flux
|> map(fn: (r) => ({
  r with
  above_limit: r._value >= 30.0
}))
```

Không dùng **map()** chỉ để lọc vì điều đó buộc query tạo dữ liệu mới mà không loại hàng. Không dùng **filter()** để tạo cột mới. Phân biệt hai chức năng giúp pipeline rõ ràng và tránh các biểu thức có tác dụng phụ ngoài ý muốn.

### 10.1 Bảo vệ cột có thể thiếu

Một số pipeline có thể bỏ cột trước khi closure chạy, hoặc các bảng có schema khác nhau. Kiểm tra cột tồn tại bằng **exists** khi cần:

```flux
|> filter(fn: (r) => exists r._value)
```

**exists** là cú pháp đặc biệt để kiểm tra một property có mặt trong record. Dùng nó khi dữ liệu có thể thiếu cột; không thay thế bằng phép so sánh với chuỗi **"null"**.

## 11. Tổ chức và debug pipeline

### 11.1 Viết mỗi bước trên một dòng

Cách viết này dễ tìm lỗi hơn một biểu thức dài:

```flux
data =
  from(bucket: "telemetry")
    |> range(start: -2h)
    |> filter(fn: (r) => r._measurement == "env_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")

data
  |> filter(fn: (r) => r.site == "hcm")
  |> yield(name: "temperature_hcm")
```

Khi query sai, kiểm tra từ nguồn đi xuống:

1. **from()** có bucket đúng không?
2. **range()** có chứa timestamp dữ liệu không?
3. **filter()** có đúng measurement/field/tag và kiểu dữ liệu không?
4. Hàm biến đổi có giữ các cột cần cho bước tiếp theo không?
5. **group()** có thay đổi bảng theo cách mong đợi không?
6. **yield()** có đặt tên và phát đúng nhánh không?

### 11.2 Debug bằng cách tạm dừng ở từng bước

Có thể chạy pipeline từng phần bằng cách tạm dừng sau một hàm và xem bảng kết quả. Ví dụ, bắt đầu chỉ với **from()** và **range()**, sau đó thêm một **filter()** mỗi lần. Nếu query bắt đầu trả rỗng sau một bước, kiểm tra điều kiện của bước đó thay vì thay đổi toàn bộ script.

### 11.3 Đặt tên kết quả bằng yield

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> yield(name: "raw_temperature")
```

Tên yield mô tả kết quả được phát ra. Khi có nhiều nhánh, dùng tên riêng để không nhầm bảng raw với kết quả tổng hợp. **yield()** không ghi dữ liệu vào bucket; nó phát kết quả truy vấn cho client.

## 12. Lỗi cú pháp và lỗi logic phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Parse error gần **|>** | Thiếu lời gọi hàm ở bên phải hoặc thiếu ngoặc | Kiểm tra từng bước pipeline và dấu ngoặc |
| **undefined identifier** | Dùng biến chưa khai báo hoặc sai chữ hoa/thường | Kiểm tra tên và thứ tự khai báo |
| So sánh không đúng | Dùng **=** thay cho **==** | Dùng **==** trong predicate |
| Closure báo lỗi kiểu | Dùng cột không tồn tại hoặc so sánh khác kiểu | Kiểm tra schema và kiểu **_value** |
| **map()** làm mất cột | Trả record mới không có **r with** | Dùng **{r with ...}** khi cần giữ cột cũ |
| Kết quả có nhiều bảng | Group key còn chia theo tag/field | Xem group key; dùng **group()** có chủ đích |
| Kết quả rỗng | Range hoặc filter quá hẹp/sai giá trị | Kiểm tra nguồn và thêm từng filter một |
| Hai nhánh chỉ thấy một kết quả | Thiếu **yield()** cho nhánh hoặc client chỉ đọc result đầu | Đặt yield name riêng và kiểm tra mọi result |
| Không dùng được hàm | Thiếu import package hoặc hàm không thuộc phiên bản | Kiểm tra package và Flux version hỗ trợ |
| Toán học lỗi | Field có kiểu integer/string hoặc có null | Chuyển kiểu rõ ràng, xử lý cột thiếu |

## 13. Thực hành: xây dựng pipeline từ yêu cầu

**Bối cảnh:** bucket **telemetry** lưu cảm biến môi trường. Mỗi point có tag **site**, **device_id**; field **temperature_c** và **humidity_pct**. Cần lấy nhiệt độ tại HCM trong 6 giờ, chuyển Celsius sang Fahrenheit và tổng hợp theo cửa sổ 10 phút.

### Bước 1 — Khai báo biến

```flux
bucketName = "telemetry"
siteName = "hcm"
lookback = -6h
windowSize = 10m
```

### Bước 2 — Đọc và lọc dữ liệu

```flux
sensorData =
  from(bucket: bucketName)
    |> range(start: lookback)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c" and
      r.site == siteName
    )
```

### Bước 3 — Chuyển đổi giá trị Fahrenheit

```flux
fahrenheitData =
  sensorData
    |> map(fn: (r) => ({
      r with
      _value: (float(v: r._value) * 1.8) + 32.0
    }))
```

### Bước 4 — Tổng hợp và phát kết quả

```flux
fahrenheitData
  |> aggregateWindow(
    every: windowSize,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "mean_temperature_f")
```

Kết quả có một giá trị trung bình Fahrenheit cho mỗi cửa sổ 10 phút và mỗi nhóm series còn lại sau grouping. Vì bước trước đã thay **_value** bằng giá trị Fahrenheit, **mean** tổng hợp đúng đơn vị cần hiển thị.

### Bước 5 — So sánh với ngưỡng

Có thể dùng biến ngưỡng và một nhánh riêng:

```flux
hotThreshold = 86.0

fahrenheitData
  |> filter(fn: (r) => r._value >= hotThreshold)
  |> yield(name: "hot_samples_f")
```

Nhánh này trả các mẫu vượt ngưỡng 86°F (tương đương 30°C). Nó dùng lại stream đã chuẩn hóa và không cần lặp lại phần đọc bucket, range và filter.

## 14. Bài tập tự kiểm tra

### Bài A — Đọc pipeline

Với truy vấn:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
```

Hãy nêu chức năng của từng bước.

**Đáp án:** **from()** đọc bucket; **range()** giới hạn một giờ; **filter()** chỉ giữ các hàng field **temperature_c**.

### Bài B — Phân biệt = và ==

Trong Flux, **threshold = 30.0** và **r._value == threshold** khác nhau thế nào?

**Đáp án:** **=** khai báo biến; **==** so sánh giá trị để tạo boolean.

### Bài C — Viết closure

Viết hàm nhận một giá trị Celsius và trả Fahrenheit.

**Đáp án:**

```flux
toFahrenheit = (celsius) => celsius * 1.8 + 32.0
```

### Bài D — Dùng pipe-forward

Tại sao **from(bucket: "telemetry") |> range(start: -1h)** dễ đọc hơn lời gọi lồng nhau?

**Đáp án:** kết quả nguồn được truyền tự động vào tham số đầu của bước sau; thứ tự xử lý được đọc từ trên xuống dưới.

### Bài E — Cập nhật record

Thêm cột **is_hot** có giá trị true khi **_value** lớn hơn hoặc bằng 30.0, giữ các cột hiện có.

**Đáp án:**

```flux
|> map(fn: (r) => ({
  r with
  is_hot: r._value >= 30.0
}))
```

### Bài F — Vì sao có nhiều bảng?

Một query lọc **env_sensor** và **temperature_c** nhưng kết quả vẫn có nhiều bảng. Nêu một lý do.

**Đáp án:** các tag hoặc cột thuộc group key vẫn phân biệt series; một bảng có thể tương ứng một tổ hợp tag. Xem group key và dùng **group()** có chủ đích nếu cần thay đổi cách nhóm.

### Bài G — Nhận biết lỗi

Predicate viết **r.site = "hcm"** gây lỗi. Sửa thế nào?

**Đáp án:** dùng **r.site == "hcm"** vì điều kiện so sánh cần toán tử **==**.

## 15. Checklist viết Flux dễ bảo trì

- [ ] Chọn đúng bucket và khoảng thời gian trong **from()**/**range()**.
- [ ] Dùng **|>** để thể hiện luồng xử lý từ nguồn tới kết quả.
- [ ] Đặt tên biến cho bucket, time range, threshold và pipeline trung gian.
- [ ] Dùng named arguments để biểu đạt rõ tham số hàm.
- [ ] Dùng closure **(r) => ...** cho điều kiện và phép biến đổi từng hàng.
- [ ] Dùng **filter()** để lọc hàng; dùng **map()** để tạo/cập nhật record.
- [ ] Dùng **{r with ...}** khi cần giữ các cột cũ.
- [ ] Phân biệt **=** với **==**, **and**/**or** với **|>**.
- [ ] Kiểm tra kiểu dữ liệu của **_value** trước khi tính toán.
- [ ] Hiểu group key khi kết quả có nhiều bảng.
- [ ] Đặt tên **yield()** cho từng nhánh kết quả.
- [ ] Thử từng bước pipeline khi kết quả rỗng hoặc lỗi parse.

## 16. Kết luận

Flux kết hợp các biểu thức và hàm thành pipeline xử lý stream of tables. **|>** truyền kết quả của bước trước vào hàm tiếp theo, giúp truy vấn được đọc theo thứ tự xử lý. Biến đặt tên cho cấu hình và kết quả trung gian; hàm cùng closure đóng gói điều kiện hoặc phép biến đổi; record và array biểu diễn dữ liệu có cấu trúc; toán tử số học, so sánh và logic xác định cách lọc/tính toán. Khi hiểu group key và giữ rõ ranh giới giữa **filter()** với **map()**, bạn có thể xây dựng query Flux 2.x có cấu trúc, tái sử dụng và dễ debug.

### Tài liệu chính thức

- [InfluxDB OSS 2.x — Get started with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/).
- [Flux — Pipe-forward operator](https://docs.influxdata.com/flux/v0/spec/operators/#pipe-forward-operator).
- [Flux — Variables](https://docs.influxdata.com/flux/v0/spec/variables/).
- [Flux — Functions](https://docs.influxdata.com/flux/v0/spec/functions/).
- [Flux — Basic types, arrays and records](https://docs.influxdata.com/flux/v0/spec/data-model/).
- [Flux — filter()](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
- [Flux — map()](https://docs.influxdata.com/flux/v0/stdlib/universe/map/).
- [Flux — yield()](https://docs.influxdata.com/flux/v0/stdlib/universe/yield/).
