# Hàm tự định nghĩa, reduce() và logic điều kiện

> **Chương: Flux nâng cao (2.x).** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào ba công cụ lập trình trong Flux 2.x: **hàm tự định nghĩa** để tái sử dụng logic, **`reduce()`** để tích lũy nhiều hàng trong mỗi table, và **biểu thức điều kiện `if / then / else`** để phân loại hoặc điều khiển phép biến đổi. Trọng tâm là biết khi nào xử lý từng hàng, khi nào cần bộ tích lũy theo table, và cách giữ đúng kiểu dữ liệu/group key.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa hàm Flux bằng function literal, truyền tham số có tên và đặt giá trị mặc định.
2. Viết hàm scalar trả về một giá trị và hàm transformation nhận stream bằng pipe-receive `tables=<-`.
3. Dùng block scope và `return` khi hàm cần nhiều biến trung gian.
4. Dùng `if / then / else` với nhánh trả về cùng kiểu dữ liệu, điều kiện nhiều mức và giá trị null.
5. Dùng `map()` để biến đổi từng row, giữ các cột hiện có bằng record update `{r with ...}`.
6. Dùng `reduce()` để tính tổng, số lượng, trung bình, min/max và số mẫu vượt ngưỡng.
7. Giải thích vai trò của `identity`, kiểu accumulator, thứ tự xử lý hàng và group key trong `reduce()`.
8. Chọn đúng group trước khi reduce để tính riêng từng host/device hoặc tính toàn hệ thống.
9. Kết hợp hàm tự định nghĩa, điều kiện, map và reduce thành pipeline có thể đọc, kiểm thử và bảo trì.

## 2. Chọn đúng công cụ: function, map, reduce hay if?

Các công cụ này liên quan nhưng giải quyết những việc khác nhau:

| Công cụ | Phạm vi xử lý | Dùng khi nào? | Kết quả |
|---|---|---|---|
| Hàm tự định nghĩa | Tùy thân hàm | Muốn đặt tên và tái sử dụng một quy tắc | Giá trị, record hoặc stream |
| `if / then / else` | Một biểu thức tại một thời điểm đánh giá | Chọn một trong nhiều giá trị/kết quả | Một giá trị có kiểu xác định |
| `map()` | Từng row trong từng table | Thêm/sửa cột theo dữ liệu của row | Các table có cấu trúc row mới |
| `reduce()` | Từng table, lần lượt từng row | Tính kết quả tích lũy như sum/count/min/max | Một row kết quả cho mỗi input table |

Ví dụ với metric nhiệt độ:

- Hàm `classify()` có thể nhận một số và trả về chuỗi `"normal"`, `"warning"` hoặc `"critical"`.
- `map()` gọi hàm đó trên từng điểm đo để thêm cột `level`.
- `reduce()` đi qua các điểm trong một table để đếm có bao nhiêu điểm `critical`.
- `if` quyết định tăng bộ đếm hay giữ nguyên.

**Không dùng reduce chỉ để phân loại từng row.** Nếu mỗi row có thể tự quyết định kết quả, `map()` thường dễ hiểu hơn. Dùng reduce khi kết quả của row hiện tại phụ thuộc vào trạng thái tích lũy từ những row trước.

## 3. Cú pháp hàm tự định nghĩa trong Flux

### 3.1. Function literal và gọi hàm bằng tham số có tên

Cú pháp cơ bản:

```flux
functionName = (parameterA, parameterB) => expression
```

Ví dụ:

```flux
square = (n) => n * n
multiply = (x, y) => x * y

square(n: 4)
multiply(x: 6, y: 7)
```

Kết quả:

| Biểu thức | Giá trị |
|---|---:|
| `square(n: 4)` | 16 |
| `multiply(x: 6, y: 7)` | 42 |

Flux yêu cầu đối số được truyền theo **tên tham số**; không gọi theo vị trí như `multiply(6, 7)`. Tên tham số cũng là một phần của kiểu function: khi truyền một function vào tham số function khác, tên tham số cần tương thích.

### 3.2. Tham số mặc định

Gán giá trị mặc định ngay trong phần khai báo:

```flux
power = (base, exponent=2) => base ^ exponent

power(base: 5)
power(base: 2, exponent: 3)
```

- `power(base: 5)` dùng exponent mặc định bằng 2 và trả 25.
- `power(base: 2, exponent: 3)` ghi đè mặc định và trả 8.
- Tham số không có giá trị mặc định là bắt buộc.

Tham số mặc định giúp chuẩn hóa cách gọi trong dashboard/query template. Không dùng giá trị mặc định để che giấu một tham số nghiệp vụ bắt buộc, chẳng hạn bucket hoặc ngưỡng an toàn mà hệ thống cần cấu hình rõ ràng.

### 3.3. Function body dạng expression và block

Nếu hàm chỉ có một biểu thức, có thể viết ngắn:

```flux
celsiusToFahrenheit = (c) => c * 9.0 / 5.0 + 32.0
celsiusToFahrenheit(c: 25.0)
```

Nếu cần nhiều bước trung gian, dùng block `{ ... }` và `return`:

```flux
alertLevel = (value, warning=80.0, critical=95.0) => {
    level = if value >= critical then
        "critical"
    else if value >= warning then
        "warning"
    else
        "normal"

    return level
}

alertLevel(value: 87.3)
```

Kết quả là `"warning"`. Biến `level` chỉ dùng trong phạm vi block của hàm; `return` chỉ định giá trị hàm trả về.

**Lưu ý:** Flux không dùng `return` cho function body chỉ là một expression. Khi đã mở block body, phải có `return` để trả kết quả.

### 3.4. Closure và biến ở phạm vi bên ngoài

Hàm có thể tham chiếu biến đã khai báo trong phạm vi bao quanh:

```flux
warningLimit = 80.0
criticalLimit = 95.0

classify = (value) =>
    if value >= criticalLimit then "critical"
    else if value >= warningLimit then "warning"
    else "normal"

classify(value: 91.0)
```

Cách này phù hợp khi một query dùng chung ngưỡng cho nhiều phép biến đổi. Nếu ngưỡng thay đổi theo dashboard hoặc môi trường, đưa nó thành tham số hàm để tránh phụ thuộc ngầm vào biến toàn cục.

## 4. Viết hàm nhận stream bằng pipe-receive

### 4.1. Ý nghĩa của `tables=<-`

Một hàm transformation cần nhận dữ liệu từ pipeline. Khai báo một tham số có giá trị mặc định là pipe-receive `<-`:

```flux
functionName = (tables=<-) => tables |> transformation()
```

Ví dụ nhân mọi giá trị metric với một hệ số:

```flux
scaleValues = (tables=<-, factor=1.0) =>
    tables
        |> map(fn: (r) => ({r with _value: r._value * factor}))

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
    |> scaleValues(factor: 0.01)
```

Ở đây:

- `tables` nhận stream được pipe từ bước trước.
- `factor` là tham số do người gọi cung cấp hoặc dùng mặc định.
- `map()` biến đổi từng row trong các table.
- `{r with _value: ...}` giữ các cột khác và chỉ cập nhật `_value`.

### 4.2. Hàm transformation có thể dùng lại ở nhiều pipeline

Một hàm có thể được gọi nhiều lần với tham số khác nhau:

```flux
scaleValues = (tables=<-, factor=1.0) =>
    tables
        |> map(fn: (r) => ({r with _value: r._value * factor}))

cpu = from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")

cpu
    |> scaleValues(factor: 0.01)
    |> yield(name: "ratio")

cpu
    |> scaleValues(factor: 1.0)
    |> yield(name: "percent")
```

Hai nhánh dùng chung định nghĩa `cpu`, nhưng mỗi nhánh có tham số riêng. Hãy chọn tên `yield()` rõ ràng để người đọc biết đơn vị của kết quả.

### 4.3. Hàm tự định nghĩa không tự tạo trạng thái lưu giữa các request

Biến và function definition trong script phục vụ lần thực thi query đó. Không coi một hàm tự định nghĩa là một hàm đã được cài đặt vĩnh viễn trong InfluxDB hoặc được chia sẻ tự động giữa các query khác. Nếu muốn tái sử dụng giữa nhiều dashboard/script, quản lý phần query dùng chung trong ứng dụng, template hoặc quy trình phát hành query của tổ chức.

## 5. if / then / else: logic điều kiện

### 5.1. Cú pháp cơ bản

```flux
if condition then valueIfTrue else valueIfFalse
```

Ví dụ:

```flux
temperature = 31.5
status = if temperature >= 30.0 then "hot" else "normal"
```

Flux đánh giá điều kiện; nếu đúng thì trả nhánh `then`, nếu sai thì trả nhánh `else`. Chỉ nhánh được chọn được đánh giá. Có thể lồng nhiều điều kiện:

```flux
level = if temperature >= 40.0 then
    "critical"
else if temperature >= 35.0 then
    "warning"
else if temperature >= 30.0 then
    "elevated"
else
    "normal"
```

Điều kiện được kiểm tra từ trên xuống. Khi một nhánh khớp, Flux trả kết quả của nhánh đó và không đánh giá các nhánh còn lại. Vì vậy, hãy đặt ngưỡng cao nhất trước để không làm nhánh `"critical"` bị một điều kiện rộng hơn bắt mất.

### 5.2. Các nhánh cần trả về kiểu dữ liệu tương thích

Một biểu thức `if` tạo ra một giá trị có kiểu xác định. Ví dụ phân loại chuỗi phải trả string ở tất cả nhánh:

```flux
level = if value >= 95.0 then "critical"
    else if value >= 80.0 then "warning"
    else "normal"
```

Không viết một nhánh trả string và nhánh khác trả boolean hoặc record không tương thích. Nếu cần nhiều thuộc tính kết quả, trả cùng cấu trúc record ở mọi nhánh hoặc tính từng cột riêng trong `map()`.

### 5.3. Điều kiện kết hợp AND, OR và dấu ngoặc

Ví dụ:

```flux
isHotAndHumid = temperature >= 35.0 and humidity >= 80.0
isUnsafe = temperature >= 40.0 or humidity >= 90.0
```

Khi trộn `and`, `or` và `if`, dùng dấu ngoặc để biểu đạt đúng ý định:

```flux
shouldAlert = (temperature >= 40.0 or humidity >= 90.0)
    and equipmentState == "running"
```

Điều kiện phức tạp nên được tách thành biến boolean có tên rõ ràng. Cách này giúp kiểm thử từng điều kiện và giảm nhầm lẫn về thứ tự ưu tiên toán tử.

### 5.4. Null và cột không tồn tại

Trong Flux, cột không có trong record hoặc giá trị bị thiếu có thể cho kết quả `null`. Không kiểm tra null bằng `r._value == null` hoặc `r._value != null`, vì phép so sánh với null cũng có thể trả null.

Dùng toán tử `exists`:

```flux
from(bucket: "sensors")
    |> range(start: -30m)
    |> filter(fn: (r) => exists r._value)
```

Trong biểu thức điều kiện, nếu điều kiện là null/unknown, Flux chọn nhánh `else`. Vì vậy, nếu cột có thể thiếu, hãy kiểm tra `exists` trước khi phân loại; nếu không, dữ liệu thiếu có thể bị gán nhầm thành `"normal"`.

Ví dụ an toàn:

```flux
classifyRow = (r) =>
    if not exists r._value then "unknown"
    else if r._value >= 95.0 then "critical"
    else if r._value >= 80.0 then "warning"
    else "normal"
```

## 6. map(): điều kiện và biến đổi theo từng row

### 6.1. Thêm cột phân loại

Giả sử measurement `mem` có field `used_percent`. Muốn thêm cột `level`:

```flux
from(bucket: "factory_metrics")
    |> range(start: -10m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent"
    )
    |> map(fn: (r) => ({r with
        level: if r._value >= 95.0 then "critical"
            else if r._value >= 85.0 then "warning"
            else "normal",
    }))
```

Kết quả minh họa:

| _time | host | _value | level |
|---|---|---:|---|
| 10:00 | app-01 | 72.0 | normal |
| 10:01 | app-01 | 88.0 | warning |
| 10:02 | app-01 | 97.0 | critical |

Mỗi hàng được đánh giá độc lập. `map()` không cần nhớ giá trị của hàng trước để phân loại.

### 6.2. Giữ cột cũ bằng `{r with ...}`

Record update `{r with ...}` có nghĩa tạo record mới từ `r` và thay đổi/thêm các thuộc tính được chỉ định. Đây là cách nên dùng khi chỉ muốn thêm một cột:

```flux
|> map(fn: (r) => ({r with
    temperature_f: r._value * 9.0 / 5.0 + 32.0,
}))
```

Nếu trả record chỉ có `{level: ...}`, những cột khác không được ánh xạ sẽ bị loại. Khi cần giữ `_time`, tags, measurement hoặc các cột khác, hãy dùng `{r with ...}` hoặc liệt kê rõ toàn bộ cột cần giữ.

### 6.3. map có thể ảnh hưởng group key

Kết quả của `map()` được phân table dựa trên group key của stream đầu vào:

- Nếu output giữ nguyên giá trị group key, row ở lại nhóm tương ứng.
- Nếu map thay đổi giá trị của một cột group key, row được chuyển vào table phù hợp với group key mới.
- Nếu map loại bỏ một cột group key, cột đó không còn là thành phần group key.

Ví dụ thay đổi tag `site` theo quy tắc chuẩn hóa:

```flux
|> map(fn: (r) => ({r with
    site: if r.site == "HCM" then "hcm" else r.site,
}))
```

Khi nhiều giá trị tag được chuẩn hóa về cùng một giá trị, các row có thể được xếp vào cùng group key đầu ra. Nếu hai table đầu vào sau phép biến đổi tạo ra group key đích trùng nhau, hãy kiểm tra lại cấu trúc và dùng `group()` tường minh khi cần hợp nhất/chuẩn hóa kết quả.

### 6.4. map không phải filter

`map()` thay đổi row và giữ các row đầu vào theo phép biến đổi; nó không tự loại row chỉ vì `level` là `"critical"`. Muốn chỉ giữ cảnh báo, thêm `filter()`:

```flux
data
    |> map(fn: (r) => ({r with
        level: if r._value >= 95.0 then "critical" else "normal",
    }))
    |> filter(fn: (r) => r.level == "critical")
```

Nếu chỉ cần chọn row theo điều kiện mà không cần tạo cột mới, dùng `filter()` trực tiếp. Nếu muốn giữ tất cả row kèm nhãn trạng thái, dùng `map()`.

## 7. Tạo hàm phân loại tái sử dụng cho metrics

### 7.1. Scalar function nhận giá trị và ngưỡng

```flux
classifyUsage = (value, warning=80.0, critical=95.0) => {
    level = if value >= critical then
        "critical"
    else if value >= warning then
        "warning"
    else
        "normal"

    return level
}

classifyUsage(value: 88.5)
classifyUsage(value: 96.2, warning: 75.0, critical: 90.0)
```

Kết quả lần lượt là `"warning"` và `"critical"`. Định nghĩa này gom quy tắc phân loại vào một nơi; nhiều query có thể dùng chung logic bằng cách sao chép/đưa định nghĩa vào query template được quản lý.

### 7.2. Dùng scalar function trong map

```flux
classifyUsage = (value, warning=80.0, critical=95.0) =>
    if value >= critical then "critical"
    else if value >= warning then "warning"
    else "normal"

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "mem" and
        r._field == "used_percent"
    )
    |> map(fn: (r) => ({r with
        level: classifyUsage(
            value: r._value,
            warning: 80.0,
            critical: 95.0,
        ),
    }))
```

Ưu điểm:

- Ngưỡng và thứ tự ưu tiên trạng thái được định nghĩa một lần.
- Có thể kiểm thử hàm với các giá trị biên trước khi dùng trong pipeline.
- Các dashboard có thể dùng cùng quy tắc phân loại, tránh mỗi query tự viết một cách khác nhau.

### 7.3. Viết hàm transformation để giảm lặp pipeline

```flux
addUsageLevel = (tables=<-, warning=80.0, critical=95.0) =>
    tables
        |> map(fn: (r) => ({r with
            level: if not exists r._value then "unknown"
                else if r._value >= critical then "critical"
                else if r._value >= warning then "warning"
                else "normal",
        }))

from(bucket: "factory_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "mem" and r._field == "used_percent")
    |> addUsageLevel(warning: 82.0, critical: 96.0)
```

Hàm nhận stream qua `tables=<-` và trả về stream sau map. Tham số `warning` và `critical` có mặc định, nhưng người gọi có thể ghi đè cho từng pipeline.

## 8. Điều kiện động trong filter

Một dashboard có thể cho người dùng chọn loại metric. Có thể dùng điều kiện để quyết định measurement/field:

```flux
metricChoice = "Memory"

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        if metricChoice == "Memory" then
            r._measurement == "mem" and r._field == "used_percent"
        else if metricChoice == "CPU" then
            r._measurement == "cpu" and r._field == "usage_user"
        else if metricChoice == "Disk" then
            r._measurement == "disk" and r._field == "used_percent"
        else
            false
    )
```

Nhánh cuối `false` bảo đảm lựa chọn không hợp lệ không vô tình mở rộng query sang mọi measurement. Có thể dùng biến dashboard `v.metric` thay `metricChoice` khi query chạy trong môi trường hỗ trợ dashboard variables.

## 9. reduce(): tích lũy các row trong từng table

### 9.1. Cấu trúc reducer

`reduce()` nhận hai thành phần bắt buộc:

- `identity`: record khởi tạo accumulator, đồng thời định nghĩa tên và kiểu các trường accumulator.
- `fn`: hàm được gọi cho từng row; nhận row hiện tại `r` và accumulator từ bước trước, rồi trả về accumulator mới.

Cú pháp:

```flux
data
    |> reduce(
        identity: {sum: 0.0, count: 0},
        fn: (r, accumulator) => ({
            sum: accumulator.sum + float(v: r._value),
            count: accumulator.count + 1,
        }),
    )
```

Có thể hình dung reducer như sau:

```mermaid
flowchart TD
    A["identity<br/>sum=0.0, count=0"] --> B["Row 1<br/>cập nhật accumulator"]
    B --> C["Row 2<br/>dùng accumulator mới"]
    C --> D["Row 3<br/>dùng accumulator mới"]
    D --> E["... các row tiếp theo"]
    E --> F["Output record<br/>sum, count"]
```

Reducer không thay đổi accumulator tại chỗ. Mỗi lần gọi trả về một record mới, record đó trở thành accumulator cho row kế tiếp.

### 9.2. reduce chạy theo từng table, không tự gộp toàn stream

Nếu stream đầu vào có năm table, `reduce()` chạy một lần riêng trên mỗi table và trả kết quả riêng tương ứng. Group key của từng table được giữ trong output.

Ví dụ muốn tổng số byte theo từng host:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_bytes"
    )
    |> reduce(
        identity: {total_bytes: 0.0, samples: 0},
        fn: (r, accumulator) => ({
            total_bytes: accumulator.total_bytes + float(v: r._value),
            samples: accumulator.samples + 1,
        }),
    )
```

Nếu group key giữ `host`, kết quả là một row cho mỗi host. Nếu muốn tổng toàn hệ thống, phải thay group key trước reduce:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "disk" and
        r._field == "used_bytes"
    )
    |> group(columns: [])
    |> reduce(
        identity: {total_bytes: 0.0, samples: 0},
        fn: (r, accumulator) => ({
            total_bytes: accumulator.total_bytes + float(v: r._value),
            samples: accumulator.samples + 1,
        }),
    )
```

Thay đổi group key trước reduce thay đổi ý nghĩa kết quả. Nếu bỏ `host`, tổng sẽ bao gồm mọi host còn lại trong tập dữ liệu đã lọc.

### 9.3. identity quyết định kiểu accumulator

Ví dụ:

```flux
identity: {sum: 0.0, count: 0}
```

- `sum` được khởi tạo bằng float `0.0`; phép cộng phải trả về float.
- `count` được khởi tạo bằng integer `0`; mỗi lần tăng dùng số nguyên.
- Các nhánh trong reducer phải trả record có cấu trúc và kiểu trường tương thích với identity.

Nếu `identity.sum` là integer nhưng phép cộng lại trả float, Flux có thể báo lỗi kiểu dữ liệu. Hãy chọn kiểu identity phù hợp với field đầu vào và phép tính. Khi dữ liệu có thể là int hoặc float từ nhiều nguồn, ép kiểu tường minh bằng `float(v: ...)` hoặc `int(v: ...)` sau khi xác nhận miền giá trị.

### 9.4. Cột nào còn lại sau reduce?

Kết quả của `reduce()` gồm group key của table đầu vào và các cột do accumulator record tạo ra. Những cột đầu vào khác không thuộc group key và không được ánh xạ vào `identity`/reducer sẽ bị loại.

Ví dụ nếu đầu vào có [_time], [_value], `host` và `region`, trong đó `host` và `region` thuộc group key, output giữ hai tag đó cùng `sum`/`count`. Các giá trị row-level [_time] và [_value] không tự động được giữ nguyên như danh sách lịch sử.

Nếu cần thông tin thời điểm đầu/cuối, hãy đưa một accumulator field riêng vào record và cập nhật nó theo quy tắc đã định. Không giả định reduce giữ timestamp của row cuối nếu query không tính timestamp đó.

### 9.5. Tránh đè lên group key

Không đặt tên accumulator trùng với tag/group key nếu không có ý định ghi đè. Nếu reducer record có field cùng tên group key, giá trị group key có thể bị thay đổi. Nếu hai table khác nhau sau reduce lại tạo cùng group key đích, `reduce()` có thể trả lỗi.

Ví dụ không nên dùng `host` làm accumulator:

```flux
// Không nên: accumulator có trường trùng tag host.
identity: {host: "", total: 0.0}
```

Dùng tên riêng như `total_bytes`, `sample_count`, `max_temperature` để tránh xung đột.

## 10. Tính sum, count và average bằng reduce

### 10.1. Một reducer tính tổng và số lượng

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {total: 0.0, sample_count: 0},
        fn: (r, accumulator) => ({
            total: accumulator.total + float(v: r._value),
            sample_count: accumulator.sample_count + 1,
        }),
    )
```

Giả sử một table có ba giá trị `28.0`, `30.0`, `32.0`:

| Row | total trước | sample_count trước | total sau | sample_count sau |
|---|---:|---:|---:|---:|
| identity | — | — | 0.0 | 0 |
| 28.0 | 0.0 | 0 | 28.0 | 1 |
| 30.0 | 28.0 | 1 | 58.0 | 2 |
| 32.0 | 58.0 | 2 | 90.0 | 3 |

Kết quả table là `total=90.0` và `sample_count=3`. Nếu stream có nhiều table, mỗi table có kết quả riêng.

### 10.2. Tính average sau khi reduce

Có thể dùng `map()` sau reduce để tính trung bình:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {total: 0.0, sample_count: 0},
        fn: (r, accumulator) => ({
            total: accumulator.total + float(v: r._value),
            sample_count: accumulator.sample_count + 1,
        }),
    )
    |> map(fn: (r) => ({r with
        average: if r.sample_count > 0 then
            r.total / float(v: r.sample_count)
        else
            0.0,
    }))
```

Trong thực tế, table có ít nhất một row mới sinh kết quả reduce. Nhánh kiểm tra `sample_count > 0` vẫn hữu ích để bảo vệ phép chia nếu query thay đổi hoặc record được tái sử dụng từ nguồn khác. Nếu không có mẫu, không nên trình bày `0.0` như một phép đo thật; có thể lọc kết quả hoặc biểu diễn trạng thái thiếu dữ liệu riêng.

### 10.3. Khi nào dùng mean() thay vì reduce()?

Nếu chỉ cần trung bình của một cột số, hàm có sẵn `mean()` ngắn và thường dễ tối ưu hơn:

```flux
data |> mean()
```

Dùng reduce khi cần nhiều kết quả cùng lúc hoặc logic tích lũy tùy biến, ví dụ:

- Tổng và số lượng trong cùng một lần duyệt.
- Min, max và số lượng cùng một reducer.
- Đếm số mẫu thỏa điều kiện phức tạp.
- Tính một accumulator nhiều thành phần mà aggregate function chuẩn không đáp ứng.

Không viết lại aggregate chuẩn bằng reduce nếu không có lý do nghiệp vụ; reducer tùy chỉnh khó đọc và dễ mắc lỗi kiểu dữ liệu hơn.

## 11. Dùng điều kiện trong reduce để đếm mẫu vượt ngưỡng

Ví dụ đếm số lần CPU usage vượt 85% theo từng host:

```flux
threshold = 85.0

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> reduce(
        identity: {above_threshold: 0, total_samples: 0},
        fn: (r, accumulator) => ({
            above_threshold: if r._value >= threshold then
                accumulator.above_threshold + 1
            else
                accumulator.above_threshold,
            total_samples: accumulator.total_samples + 1,
        }),
    )
```

Mỗi row làm hai việc:

1. Nếu [_value] lớn hơn hoặc bằng ngưỡng, tăng `above_threshold`.
2. Dù có vượt ngưỡng hay không, luôn tăng `total_samples`.

Sau reduce, có thể tính tỷ lệ:

```flux
|> map(fn: (r) => ({r with
    above_threshold_pct: if r.total_samples > 0 then
        100.0 * float(v: r.above_threshold) / float(v: r.total_samples)
    else
        0.0,
}))
```

Ví dụ có 12 mẫu và 3 mẫu vượt ngưỡng thì tỷ lệ là 25%. Nếu muốn đếm toàn bộ host, thêm `group(columns: [])` trước `reduce()`; nếu muốn đếm riêng từng host, giữ tag `host` trong group key.

## 12. Tính min, max, sum và count trong một reducer

Một reducer có thể lưu nhiều trường accumulator:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> reduce(
        identity: {
            sample_count: 0,
            total: 0.0,
            min_value: 0.0,
            max_value: 0.0,
        },
        fn: (r, accumulator) => ({
            sample_count: accumulator.sample_count + 1,
            total: accumulator.total + float(v: r._value),
            min_value: if accumulator.sample_count == 0 then
                float(v: r._value)
            else if float(v: r._value) < accumulator.min_value then
                float(v: r._value)
            else
                accumulator.min_value,
            max_value: if accumulator.sample_count == 0 then
                float(v: r._value)
            else if float(v: r._value) > accumulator.max_value then
                float(v: r._value)
            else
                accumulator.max_value,
        }),
    )
    |> map(fn: (r) => ({r with
        average: r.total / float(v: r.sample_count),
    }))
```

Tại row đầu tiên, `sample_count` của accumulator còn bằng 0 nên cả `min_value` và `max_value` được khởi tạo bằng giá trị hiện tại. Những row sau chỉ cập nhật khi có giá trị nhỏ hơn/lớn hơn.

Cách khởi tạo này tránh dùng một hằng số sentinel như `999999` hoặc `-999999` vốn có thể sai khi miền dữ liệu thay đổi. Query đã lọc field và time range trước reducer; nếu table không có row thì không có kết quả average để chia.

## 13. Kết hợp custom function và reduce

Có thể đóng gói reducer thành một transformation để tái sử dụng:

```flux
summarizeValues = (tables=<-) =>
    tables
        |> reduce(
            identity: {total: 0.0, sample_count: 0},
            fn: (r, accumulator) => ({
                total: accumulator.total + float(v: r._value),
                sample_count: accumulator.sample_count + 1,
            }),
        )
        |> map(fn: (r) => ({r with
            average: r.total / float(v: r.sample_count),
        }))

from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
    |> summarizeValues()
```

Hàm `summarizeValues()` có thể được gọi sau các query khác có cùng cấu trúc `_value` dạng số. Nếu dùng với field string hoặc boolean, phép ép kiểu `float(v: r._value)` sẽ không phù hợp; hãy lọc đúng field/type trước khi gọi.

Có thể thêm tham số cho reducer, ví dụ `threshold` để đếm mẫu vượt ngưỡng, hoặc `scale` để chuẩn hóa giá trị. Giữ tên tham số có nghĩa và nêu rõ đơn vị để người gọi không truyền nhầm.

## 14. Reduce theo cửa sổ thời gian

Khi cần đếm số mẫu vượt ngưỡng trong từng cửa sổ năm phút, có thể dùng hàm reducer tùy chỉnh bên trong `aggregateWindow()`:

```flux
threshold = 85.0

from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> aggregateWindow(
        every: 5m,
        createEmpty: false,
        fn: (column, tables=<-) =>
            tables
                |> reduce(
                    identity: {above_threshold: 0, sample_count: 0},
                    fn: (r, accumulator) => ({
                        above_threshold: if r._value >= threshold then
                            accumulator.above_threshold + 1
                        else
                            accumulator.above_threshold,
                        sample_count: accumulator.sample_count + 1,
                    }),
                ),
    )
```

Ở đây `aggregateWindow()` tạo các nhóm theo cửa sổ; reducer được gọi trên dữ liệu của từng table/cửa sổ tương ứng. Tham số `column` là tên cột được aggregateWindow cung cấp cho hàm, còn `tables=<-` nhận stream của cửa sổ để reducer xử lý.

Nếu muốn tỷ lệ phần trăm, thêm `map()` sau `aggregateWindow()`. Hãy xác minh timestamp đầu/cuối cửa sổ theo `timeSrc`/`timeDst` và group key đầu ra, vì nhãn thời gian của aggregate không nhất thiết là timestamp của một mẫu gốc.

## 15. Những lỗi thường gặp với hàm và reducer

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Flux báo thiếu argument | Tham số bắt buộc chưa được truyền | Gọi hàm bằng đủ tên tham số. |
| Hàm nhận stream nhưng không pipe được | Không khai báo tham số `tables=<-` | Dùng pipe-receive cho tham số nhận dữ liệu. |
| Hàm block không trả giá trị | Thiếu `return` | Thêm return cho block body. |
| `map()` làm mất tags/cột | Trả record mới mà không giữ các cột cũ | Dùng `{r with ...}`. |
| `if` báo type error | Các nhánh trả kiểu không tương thích | Chuẩn hóa kiểu đầu ra của mọi nhánh. |
| Giá trị thiếu bị gắn nhãn normal | Không kiểm tra `exists` | Kiểm tra cột tồn tại trước khi phân loại. |
| `reduce()` báo type error | Kiểu trong identity khác kiểu accumulator trả về | Đặt identity đúng kiểu, ép kiểu tường minh. |
| Tổng chỉ có một kết quả mỗi host | reduce chạy riêng theo group key từng table | Regroup trước reduce nếu cần toàn cục. |
| Kết quả reduce thiếu [_time] | Row-level column không được giữ tự động | Đưa thông tin thời gian vào accumulator nếu cần. |
| Kết quả bị thay tag/group key | Reducer field trùng tên group key | Dùng tên accumulator riêng. |
| Reduce báo group key collision | Nhiều table ghi vào cùng group key đích | Kiểm tra group key và tránh ghi đè cột phân nhóm. |
| Min/max sai ở giá trị âm hoặc miền lớn | Dùng sentinel cố định không phù hợp | Khởi tạo từ row đầu tiên bằng cờ count. |
| Average chia sai | count chưa được tăng hoặc ép kiểu không đúng | Tính sum/count và đổi count sang float khi chia. |
| Kết quả phụ thuộc thứ tự row ngoài ý muốn | Reducer dùng trạng thái row trước nhưng input chưa sort | Sort theo cột thời gian trước reduce. |
| reduce không tạo kết quả cho nhóm không có điểm | Không có row đầu vào để reducer chạy | Xử lý missing-data riêng; không tự hiểu là tổng bằng 0. |

## 16. Kiểm thử hàm và reducer

Trước khi dùng trên bucket lớn, kiểm thử hàm với tập dữ liệu nhỏ, có thể tạo bằng `array.from()`:

```flux
import "array"

testData = array.from(rows: [
    {_time: 2026-12-07T10:00:00Z, host: "app-01", _value: 70.0},
    {_time: 2026-12-07T10:01:00Z, host: "app-01", _value: 85.0},
    {_time: 2026-12-07T10:02:00Z, host: "app-01", _value: 97.0},
])
```

### 16.1. Kiểm tra ngưỡng biên

Với `warning=80.0` và `critical=95.0`, kiểm thử:

| Input | Kết quả mong đợi |
|---:|---|
| 79.9 | normal |
| 80.0 | warning |
| 94.9 | warning |
| 95.0 | critical |
| 100.0 | critical |

Các giá trị đúng bằng ngưỡng giúp phát hiện nhầm giữa `>` và `>=`.

### 16.2. Kiểm tra reducer bằng dữ liệu biết trước

Dữ liệu `70.0`, `85.0`, `97.0` có:

- `total = 252.0`.
- `sample_count = 3`.
- `min_value = 70.0`.
- `max_value = 97.0`.
- `average = 84.0`.
- Với threshold 90.0, `above_threshold = 1`.

So sánh kết quả Flux với phép tính độc lập trước khi áp dụng cho dữ liệu production.

### 16.3. Kiểm tra group key

Chạy reducer trên dữ liệu có hai host:

- Không regroup: phải có một kết quả cho mỗi table/host.
- `group(columns: [])` trước reducer: phải có một kết quả chung cho tập dữ liệu đã lọc.
- Group theo `site`: phải có một kết quả cho mỗi site.

Nếu số hàng output không như dự kiến, xem group key trước reducer và kiểm tra cột accumulator có vô tình trùng tên tag hay không.

## 17. Bài tập thực hành có lời giải

### Bài tập 1 — Viết scalar function phân loại CPU

Yêu cầu: viết hàm `cpuLevel(value, warning, critical)`, mặc định warning 75 và critical 90.

**Lời giải:**

```flux
cpuLevel = (value, warning=75.0, critical=90.0) =>
    if value >= critical then "critical"
    else if value >= warning then "warning"
    else "normal"

cpuLevel(value: 92.0)
```

Kết quả: `"critical"`.

### Bài tập 2 — Thêm nhãn trạng thái vào từng row

Yêu cầu: thêm cột `state` cho metric memory; từ 95% là critical, từ 80% là warning.

**Lời giải:**

```flux
from(bucket: "factory_metrics")
    |> range(start: -10m)
    |> filter(fn: (r) => r._measurement == "mem" and r._field == "used_percent")
    |> map(fn: (r) => ({r with
        state: if r._value >= 95.0 then "critical"
            else if r._value >= 80.0 then "warning"
            else "normal",
    }))
```

### Bài tập 3 — Đếm số mẫu vượt 30°C

Yêu cầu: trong từng table, đếm số mẫu nhiệt độ lớn hơn hoặc bằng 30°C và tổng số mẫu.

**Lời giải:**

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_environment" and r._field == "temperature_c")
    |> reduce(
        identity: {hot_count: 0, sample_count: 0},
        fn: (r, accumulator) => ({
            hot_count: if r._value >= 30.0 then accumulator.hot_count + 1
                else accumulator.hot_count,
            sample_count: accumulator.sample_count + 1,
        }),
    )
```

### Bài tập 4 — Tính trung bình toàn nhà máy

Reducer ở bài 3 trả kết quả riêng từng table. Cần một trung bình chung cho mọi thiết bị. Bổ sung bước nào?

**Đáp án:** đặt `group(columns: [])` sau filter và trước `reduce()`. Khi đó tất cả row còn lại thuộc một group; accumulator được tính cho toàn tập.

### Bài tập 5 — Tại sao map làm mất _time?

Hàm trả `map(fn: (r) => ({level: "warning"}))` và output chỉ còn `level`.

**Đáp án:** record mới chỉ ánh xạ một trường; các cột không được giữ sẽ bị loại. Dùng `{r with level: "warning"}` để giữ các cột đầu vào.

### Bài tập 6 — Xử lý null

Một row không có `_value`. Điều kiện `if r._value >= 95.0 then "critical" else "normal"` có thể gán nhãn sai như thế nào?

**Đáp án:** điều kiện có thể là null/unknown và Flux đi nhánh else. Nếu không muốn dữ liệu thiếu bị gắn nhãn normal, kiểm tra `exists r._value` trước và trả `"unknown"` hoặc lọc row thiếu.

### Bài tập 7 — Vì sao reducer không giữ timestamp?

Reducer chỉ trả `total` và `count`. Kết quả không có timestamp của từng row.

**Đáp án:** reduce chỉ trả group key và các trường accumulator; cột row-level không được giữ tự động. Nếu cần thời điểm đầu/cuối, thêm trường accumulator như `first_time`/`last_time` và cập nhật theo quy tắc thời gian đã xác định, sau khi sort nếu logic phụ thuộc thứ tự.

## 18. Nguyên tắc thiết kế query có logic tùy biến

1. **Ưu tiên hàm chuẩn:** dùng `mean()`, `count()`, `min()`, `max()` khi đã đáp ứng yêu cầu.
2. **Tách logic thành function:** đưa quy tắc phân loại hoặc transformation lặp lại vào một hàm có tên và tham số rõ.
3. **Chọn map hay reduce đúng việc:** map xử lý row; reduce tích lũy table.
4. **Giữ record bằng `with`:** tránh làm mất [_time], tag và metadata cần cho bước sau.
5. **Đặt identity đúng kiểu:** kiểu giá trị ban đầu quyết định kiểu accumulator/output.
6. **Không ghi đè group key vô ý:** dùng tên accumulator không trùng tên tag hoặc cột phân nhóm.
7. **Xác định group trước reduce:** quyết định rõ cần một kết quả cho mỗi thiết bị hay toàn hệ thống.
8. **Kiểm tra null:** dùng `exists`, không so sánh trực tiếp với null.
9. **Kiểm thử biên:** thử đúng bằng ngưỡng, giá trị âm, giá trị rất lớn, thiếu dữ liệu và kiểu field không mong muốn.
10. **Không phụ thuộc thứ tự ngầm:** sort trước reducer nếu logic dùng row trước/sau.
11. **Giữ reducer đơn giản:** nhiều trường accumulator có thể tính trong một lượt nhưng phải dễ đọc và cùng schema.
12. **Đo trên dữ liệu thực:** reducer tùy biến có thể tốn chi phí hơn aggregate có sẵn; kiểm tra thời gian query và số table.

## 19. Phạm vi phiên bản

Bài này dùng cú pháp Flux trong **InfluxDB 2.x OSS**: function literal, pipe-receive, `map()`, `reduce()` và biểu thức điều kiện. Hãy kiểm tra phiên bản Flux đi kèm bản InfluxDB 2.x đang vận hành nếu dùng hàm hoặc cú pháp mới.

InfluxDB 1.x InfluxQL có ngôn ngữ và cơ chế function khác; không áp dụng nguyên xi code Flux vào InfluxQL. InfluxDB 3 Core dùng SQL/InfluxQL cho query engine và không hỗ trợ Flux; khi chuyển workload, cần viết lại custom function/reduce logic bằng SQL hoặc xử lý ở tầng ứng dụng rồi đối chiếu kết quả.

## 20. Checklist trước khi triển khai

- [ ] Hàm có tên, tham số và giá trị mặc định rõ ràng.
- [ ] Đối số được gọi theo tên, không theo vị trí.
- [ ] Hàm transformation khai báo tham số nhận stream bằng `tables=<-`.
- [ ] Block body có `return`.
- [ ] Các nhánh `if` trả kiểu tương thích.
- [ ] Giá trị null/column missing được xử lý bằng `exists`.
- [ ] `map()` dùng `{r with ...}` nếu cần giữ cột cũ.
- [ ] Đã phân biệt map theo row và reduce theo table.
- [ ] `reduce()` có identity record đầy đủ và đúng kiểu.
- [ ] Reducer trả cùng cấu trúc accumulator ở mọi nhánh.
- [ ] Đã xác định group key trước khi reduce.
- [ ] Không có accumulator field trùng group key ngoài ý muốn.
- [ ] Đã tính đến việc reduce loại cột row-level không được giữ.
- [ ] Logic phụ thuộc thứ tự có sort rõ ràng.
- [ ] Đã kiểm thử giá trị biên, null, nhóm rỗng và kết quả mong đợi.
- [ ] Query đã được thử trên đúng phiên bản InfluxDB 2.x.

## 21. Kết luận

Hàm tự định nghĩa giúp đặt tên và tái sử dụng logic; `if / then / else` chọn kết quả theo điều kiện; `map()` biến đổi từng row; `reduce()` tích lũy các row trong từng table thành một record kết quả. Chọn đúng công cụ giúp query ngắn, dễ kiểm thử và tránh viết lại cùng một quy tắc ở nhiều nơi.

Với reducer, ba quyết định quan trọng là **identity**, **group key** và **kiểu accumulator**. Identity xác định trạng thái ban đầu và kiểu đầu ra; group key xác định phạm vi dữ liệu được cộng dồn; reducer function cập nhật accumulator theo từng row. Khi kết hợp với điều kiện, hãy xử lý null, giữ cột bằng `{r with ...}`, và kiểm tra kết quả bằng dữ liệu mẫu trước khi triển khai.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 2.x — *Create custom Flux functions*, function syntax, tham số mặc định, pipe-receive và scoped variables: https://docs.influxdata.com/influxdb/v2/query-data/flux/custom-functions/
2. Flux — *Define custom functions*: https://docs.influxdata.com/flux/v0/define-functions/
3. Flux — *reduce() function*, identity, accumulator, group key và output columns: https://docs.influxdata.com/flux/v0/stdlib/universe/reduce/
4. InfluxDB 2.x — *Query using conditional logic*, if/then/else, map và reduce: https://docs.influxdata.com/influxdb/v2/query-data/flux/conditional-logic/
5. Flux — *map() function*, row transformation và preserve columns: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/map/
6. Flux — *Expressions*, function literal và conditional expression: https://docs.influxdata.com/flux/v0/spec/expressions/
7. Flux — *Work with null types*, exists và missing values: https://docs.influxdata.com/flux/v0/data-types/basic/null/
8. Flux — *Data model*, stream of tables và group key: https://docs.influxdata.com/flux/v0/spec/data-model/
9. Flux — *aggregateWindow() function*, custom aggregate function và time windows: https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/
