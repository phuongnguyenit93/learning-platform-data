# window() và aggregateWindow(): ranh giới, timestamp và cửa sổ rỗng

> **Chương:** Flux nâng cao (2.x)  
> **Phạm vi:** Hiểu cách Flux chia dữ liệu theo thời gian bằng `window()`, cách `aggregateWindow()` kết hợp windowing với aggregate/selector, và cách kiểm soát ranh giới, nhãn timestamp, cửa sổ chồng lấn/bỏ trống và khoảng thời gian không có dữ liệu trong InfluxDB 2.x.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt việc **chia bản ghi thành các time windows** với việc **tính một kết quả cho mỗi window**.
2. Giải thích chính xác các tham số `every`, `period`, `offset` và `location`.
3. Đọc các cột `_start`, `_stop`, `_time` và hiểu ranh giới window.
4. Dự đoán khi nào một point thuộc một window, nhiều window hoặc không thuộc window nào.
5. Dùng `window()` để giữ các điểm trong từng cửa sổ và dùng `aggregateWindow()` để downsample.
6. Kiểm soát timestamp đầu ra bằng `timeSrc` và `timeDst`.
7. Phân biệt empty table, null value, selector không trả hàng và khoảng thời gian thực sự không có dữ liệu.
8. Chọn cách xử lý cửa sổ rỗng phù hợp với ý nghĩa nghiệp vụ, tránh biến dữ liệu thiếu thành số 0 giả.

## 2. Hai thao tác khác nhau: windowing và aggregation

Trong phân tích chuỗi thời gian, thường có hai bước:

- **Windowing:** xác định những bản ghi nào thuộc cùng một khoảng thời gian.
- **Aggregation/selection:** tính toán hoặc chọn bản ghi đại diện cho từng khoảng đó.

`window()` thực hiện bước đầu: chia stream thành các bảng theo thời gian. Các bản ghi gốc vẫn được giữ lại; một bảng tương ứng với một cửa sổ. Sau đó có thể chạy `mean()`, `sum()`, `count()`, `max()` hoặc một phép biến đổi khác trên từng bảng.

`aggregateWindow()` kết hợp cả hai bước: chia dữ liệu thành các cửa sổ cố định rồi áp dụng một aggregate hoặc selector lên mỗi cửa sổ. Hàm này thường ngắn gọn hơn khi mục tiêu là downsample, ví dụ lấy trung bình nhiệt độ mỗi năm phút.

| Hàm | Công việc chính | Hình dạng kết quả |
|---|---|---|
| `window()` | Chia stream thành các time windows | Nhiều bảng, mỗi bảng giữ các hàng gốc trong window |
| `aggregateWindow()` | Window + aggregate/selector | Một kết quả aggregate/selector cho mỗi window và mỗi group phù hợp |

Sơ đồ:

~~~mermaid
flowchart TD
    A["Dữ liệu gốc theo _time"] --> B["range(): đặt _start / _stop"]
    B --> C{"Chọn cách xử lý"}
    C --> D["window()"]
    D --> E["Một bảng cho mỗi window"]
    E --> F["mean / sum / count / map / selector"]
    C --> G["aggregateWindow()"]
    G --> H["every + period + offset"]
    H --> I["Aggregate hoặc selector"]
    I --> J["Một kết quả đại diện cho window"]
~~~

## 3. Chuẩn bị dữ liệu và giới hạn truy vấn

Ví dụ line protocol của ba cảm biến:

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000
factory_sensor,site=hcm,device=s17 temperature_c=29.0 1735689660000000000
factory_sensor,site=hcm,device=s17 temperature_c=29.4 1735689720000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.1 1735689600000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.5 1735689660000000000
~~~

Trong Flux, bắt đầu bằng `from()` và `range()`:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
~~~

`range()` thêm hai cột `_start` và `_stop` vào dữ liệu, đồng thời đưa chúng vào group key. `_start` là biên đầu được yêu cầu; `_stop` là biên cuối. `range()` bao gồm point có `_time` bằng start và loại point có `_time` bằng stop. Có thể hiểu khoảng thời gian theo dạng nửa mở:

\[
[start,\ stop)
\]

Ví dụ `range(start: 2026-12-01T10:00:00Z, stop: 2026-12-01T11:00:00Z)` gồm point lúc 10:00:00 nhưng không gồm point đúng 11:00:00. Quy tắc này giúp hai truy vấn liền kề không lấy trùng point ở ranh giới.

**Thói quen quan trọng:** luôn giới hạn time range trước khi window. InfluxDB 2.x yêu cầu truy vấn time-series có phạm vi thời gian; truy vấn không giới hạn vừa tốn tài nguyên vừa làm khó kiểm soát số cửa sổ cần tạo.

## 4. Cách tính ranh giới: every, period và offset

Ba tham số này quyết định hình học của các cửa sổ.

### 4.1. every — khoảng cách giữa các lần bắt đầu window

`every` là thời gian giữa hai lần bắt đầu cửa sổ liên tiếp. Nó xác định nhịp của window.

Ví dụ `every: 5m` tạo các mốc bắt đầu cách nhau năm phút:

| Window | Start | Stop khi period mặc định |
|---|---|---|
| 1 | 10:00 | 10:05 |
| 2 | 10:05 | 10:10 |
| 3 | 10:10 | 10:15 |
| 4 | 10:15 | 10:20 |

Khi `period` không được chỉ định, độ dài window mặc định bằng `every`. Do đó các cửa sổ liền kề, không chồng lấn và không có khoảng trống.

### 4.2. period — độ dài thực tế của mỗi window

`period` xác định cửa sổ dài bao lâu. Giá trị mặc định bằng `every`, nhưng có thể khác:

| Cấu hình | Hình dạng | Hệ quả |
|---|---|---|
| `every: 5m, period: 5m` | Cửa sổ nối tiếp | Không overlap, không gap |
| `every: 1m, period: 5m` | Cửa sổ dài hơn nhịp mở | Overlap; một point có thể xuất hiện trong nhiều windows |
| `every: 5m, period: 1m` | Cửa sổ ngắn hơn nhịp mở | Gap; có point không thuộc window nào |

Ví dụ `every: 20s, period: 40s`:

~~~flux
data
    |> window(every: 20s, period: 40s)
~~~

Các cửa sổ lần lượt có dạng:

| Window | Khoảng thời gian |
|---|---|
| A | [00:00:00, 00:00:40) |
| B | [00:00:20, 00:01:00) |
| C | [00:00:40, 00:01:20) |

Point lúc 00:00:30 thuộc cả A và B. Đây là hành vi đúng của cửa sổ trượt, không phải duplicate do InfluxDB ghi dữ liệu hai lần. Nhưng nếu cộng kết quả của các windows như thể chúng độc lập, point có thể bị tính lặp.

Ngược lại, `every: 40s, period: 20s` tạo các cửa sổ ngắn cách nhau:

| Window | Khoảng thời gian |
|---|---|
| A | [00:00:00, 00:00:20) |
| B | [00:00:40, 00:01:00) |
| C | [00:01:20, 00:01:40) |

Point từ 00:00:20 đến trước 00:00:40 không thuộc cửa sổ nào. Dùng cấu hình này chỉ khi khoảng trống là chủ đích.

`period` cũng có thể là duration âm để đảo hướng biên start/stop. Đây là cách windowing chuyên biệt; phần lớn downsampling và dashboard nên dùng period dương để tránh nhầm thứ tự thời gian.

### 4.3. offset — dịch mốc căn chỉnh

`offset` dịch toàn bộ ranh giới window về trước hoặc sau. Nó không thay đổi khoảng cách giữa các cửa sổ.

Ví dụ:

~~~flux
data
    |> window(every: 1h, offset: 15m)
~~~

Các cửa sổ được căn theo mốc có thêm 15 phút offset. Điều này hữu ích khi hệ thống nghiệp vụ chốt giờ theo mốc riêng, chẳng hạn ca sản xuất bắt đầu lúc 06:00 thay vì 00:00 UTC.

Offset âm cũng hợp lệ; nó dịch mốc ngược thời gian. Đừng dùng offset như cách thay thế timezone cho lịch tháng/ngày địa phương. Với lịch calendar, hãy chọn `location` để xác định timezone.

## 5. Mốc căn chỉnh mặc định và tuần bắt đầu vào thứ Năm

Với các duration cố định, window mặc định được căn theo Unix epoch UTC (1970-01-01T00:00:00Z), sau đó áp dụng offset nếu có. Vì Unix epoch rơi vào thứ Năm, `every: 1w` mặc định tạo tuần bắt đầu vào thứ Năm.

Nếu báo cáo tuần cần bắt đầu vào thứ Hai:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: mean,
        createEmpty: false,
    )
~~~

| Ngày bắt đầu tuần | Offset |
|---|---|
| Thứ Hai | `-3d` |
| Thứ Ba | `-2d` |
| Thứ Tư | `-1d` |
| Thứ Năm | `0d` |
| Thứ Sáu | `1d` |
| Thứ Bảy | `2d` |
| Chủ Nhật | `3d` |

Nếu kết quả tuần lệch một ngày so với lịch doanh nghiệp, hãy kiểm tra offset trước khi thay đổi timestamp dữ liệu.

## 6. location — cửa sổ theo lịch địa phương

Các khoảng cố định như 5 phút hoặc 1 giờ có thể được căn theo UTC. Nhưng tháng, năm và ngày địa phương phụ thuộc lịch và timezone. Flux dùng `location` để xác định timezone khi tính ranh giới cửa sổ calendar.

Ví dụ đặt timezone Việt Nam:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "sensor_lab")
    |> range(start: -90d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1d,
        fn: mean,
        createEmpty: false,
    )
~~~

Với timezone có daylight saving time (DST), một ngày lịch có thể dài 23 hoặc 25 giờ. Vì vậy:

- `every: 24h` là khoảng thời gian cố định 24 giờ.
- `every: 1d` với location có timezone là một ngày lịch theo timezone đó.
- `every: 1mo` là tháng lịch, không phải 30 ngày cố định.
- `every: 1y` là năm lịch, không phải 365 ngày cố định.

`location` chỉ ảnh hưởng các ranh giới window theo timezone; timestamp trong cột `_time` vẫn là UTC. Nếu báo cáo theo ngày địa phương, hãy xác định timezone ngay từ đầu để tránh một ngày bị cắt tại nửa đêm UTC.

## 7. window(): chia bảng theo thời gian nhưng giữ các điểm gốc

Ví dụ:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 5m)
~~~

Sau `window()`, mỗi window được xuất thành một table riêng. Các cột `_start` và `_stop` ghi ranh giới window; `_time` của mỗi hàng vẫn là timestamp gốc của point. Dữ liệu chưa được tính trung bình hoặc tổng.

Ví dụ input:

| _time | _value |
|---|---:|
| 10:00:00 | 28.0 |
| 10:01:00 | 29.0 |
| 10:02:00 | 30.0 |
| 10:05:00 | 31.0 |

Với `window(every: 5m)`:

| _start | _stop | _time | _value |
|---|---|---|---:|
| 10:00 | 10:05 | 10:00 | 28.0 |
| 10:00 | 10:05 | 10:01 | 29.0 |
| 10:00 | 10:05 | 10:02 | 30.0 |
| 10:05 | 10:10 | 10:05 | 31.0 |

Điểm đúng 10:05 thuộc cửa sổ bắt đầu 10:05, không thuộc cửa sổ kết thúc 10:05. Cách hiểu này khớp khoảng nửa mở `[start, stop)`.

### 7.1. Kết hợp window() với aggregate

Nếu muốn tự kiểm soát từng bước:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 5m)
    |> mean()
    |> map(fn: (r) => ({r with _time: r._stop}))
~~~

`mean()` tính trung bình cho từng bảng window. Các phép aggregate thường loại các cột không thuộc group key và không phải cột được aggregate; do đó `_time` gốc không còn là timestamp đại diện. Bước `map()` ở đây chủ động gán `_time` bằng `_stop` để mỗi kết quả mang nhãn thời điểm kết thúc window.

Nếu muốn dùng thời điểm bắt đầu window, map `_time` bằng `_start`. Đây là một quyết định biểu diễn dữ liệu, không làm thay đổi tập điểm được tính trong window.

### 7.2. Khi nào nên dùng window()?

- Cần giữ tất cả bản ghi trong từng khoảng để xử lý thêm.
- Cần tính nhiều phép thống kê hoặc chạy nhiều transformation trên cùng một window.
- Cần cửa sổ chồng lấn hoặc cửa sổ có độ dài khác nhịp.
- Cần kiểm soát thủ công timestamp, group key và hình dạng bảng đầu ra.

Nếu chỉ cần một kết quả aggregate/selector cho mỗi window, `aggregateWindow()` thường ngắn và dễ đọc hơn.

## 8. aggregateWindow(): window và aggregate trong một bước

Ví dụ lấy trung bình nhiệt độ mỗi năm phút:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

`aggregateWindow()` cần các cột `_start` và `_stop`; `range()` thường là bước tạo các cột này. Hàm nhận một aggregate hoặc selector function và áp dụng lên từng window.

| Tham số | Ý nghĩa | Mặc định |
|---|---|---|
| `every` | Khoảng cách giữa các window | Bắt buộc |
| `period` | Độ dài mỗi window | Bằng `every` |
| `offset` | Dịch ranh giới window | `0s` |
| `location` | Timezone cho ranh giới calendar | `option location` |
| `fn` | Aggregate/selector áp dụng lên mỗi window | Bắt buộc |
| `column` | Cột cần tính | `_value` |
| `timeSrc` | Cột nguồn để tạo timestamp kết quả | `_stop` |
| `timeDst` | Cột đích lưu timestamp kết quả | `_time` |
| `createEmpty` | Có tạo empty tables cho cửa sổ không có dữ liệu | `true` |

### 8.1. Những cột nào còn lại sau aggregateWindow?

`aggregateWindow()` loại các cột không nằm trong group key, ngoại trừ cột được aggregate. Điều này bao gồm `_time` gốc. Hàm dùng `timeSrc` và `timeDst` để tạo lại cột thời gian cho giá trị aggregate.

Ví dụ group key có `site` và `device`, hàm tính `mean(_value)`:

| Cột trước | Vai trò | Sau aggregateWindow |
|---|---|---|
| `site` | Group key | Giữ lại |
| `device` | Group key | Giữ lại |
| `_start`, `_stop` | Biên query/window | Dùng để tính và xác định thời gian |
| `_time` | Timestamp từng point | Bỏ; tạo timestamp aggregate theo timeSrc/timeDst |
| `_value` | Giá trị cần tính | Giữ kết quả aggregate trong cột này |
| Cột phụ không thuộc group key | Metadata khác | Thường bị loại |

Nếu cần giữ một chiều dữ liệu như `site` hoặc `device`, hãy bảo đảm nó nằm trong group key trước khi aggregate. Không đưa `_time` vào group key khi mục tiêu là gom nhiều timestamp thành một window; làm như vậy khiến mỗi timestamp thành một nhóm riêng và kết quả thường không có ý nghĩa.

### 8.2. timeSrc và timeDst — timestamp của kết quả

Mặc định:

- `timeSrc: "_stop"`: dùng ranh giới kết thúc window làm thời gian đại diện.
- `timeDst: "_time"`: lưu thời gian đó trong cột `_time`.

Ví dụ mặc định:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "factory_sensor")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Window `[10:00, 10:05)` tạo một giá trị mean có `_time = 10:05`. Timestamp này là **nhãn của cửa sổ**, không có nghĩa cảm biến đo đúng lúc 10:05 và cũng không phải trung điểm của cửa sổ.

Nếu dashboard muốn đặt kết quả ở đầu cửa sổ:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        timeDst: "_time",
        createEmpty: false,
    )
~~~

Có thể lưu timestamp vào cột khác bằng `timeDst`, ví dụ `timeDst: "window_end"`. Cách này hữu ích khi cần giữ cả timestamp kết quả và các cột thời gian khác cho downstream transformation. Chọn một quy ước nhất quán cho dashboard, task và dữ liệu downsample.

## 9. Group key: yếu tố quyết định window được tính theo từng series hay gộp chung

Mặc định dữ liệu InfluxDB thường được chia bảng theo measurement, field và tag set. Nếu giữ nguyên group key, `aggregateWindow()` thường tính riêng theo từng series.

Ví dụ muốn tính trung bình theo từng device:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

Nếu muốn tính trung bình chung của tất cả thiết bị theo site, bỏ `device` khỏi group key:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

Hai truy vấn trả lời hai câu hỏi khác nhau:

- Theo device: mỗi cảm biến có một giá trị trung bình trong mỗi window.
- Theo site: các điểm của mọi device cùng site được gom vào một nhóm trước khi tính trung bình.

Không loại bỏ tag khỏi group key chỉ để giảm số bảng nếu tag đó là chiều phân tích cần giữ. Ngược lại, giữ quá nhiều tag có thể tạo nhiều bảng nhỏ và kết quả bị chia nhỏ ngoài ý muốn.

## 10. Cửa sổ rỗng: createEmpty và sự khác nhau giữa aggregate với selector

Một cửa sổ rỗng xuất hiện khi trong một khoảng thời gian không có point phù hợp với điều kiện truy vấn. Ví dụ cảm biến gửi mỗi phút nhưng mất kết nối từ 10:10 đến 10:25.

### 10.1. Mặc định của hai hàm không giống nhau

| Hàm | Mặc định createEmpty | Hành vi |
|---|---:|---|
| `window()` | `false` | Không tạo empty tables nếu không có dữ liệu trong window |
| `aggregateWindow()` | `true` | Tạo empty tables cho các windows không có dữ liệu |

Với `aggregateWindow(createEmpty: true)`:

- Aggregate functions có thể trả empty tables cho các cửa sổ rỗng.
- Selector functions như `last()` hoặc `max()` bỏ các empty tables theo thiết kế.

Đây là khác biệt quan trọng. Ví dụ:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true,
    )
~~~

Với aggregate, các windows không có điểm vẫn có thể hiện diện như bảng rỗng/kết quả không có giá trị số; không nên hiểu đó là mean bằng 0.

Ngược lại:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: last,
        createEmpty: true,
    )
~~~

`last()` là selector. Những windows không có point không được selector tạo ra thành hàng rỗng; do đó kết quả có thể không có timestamp cho khoảng mất dữ liệu.

### 10.2. Không có hàng, null và zero là ba trạng thái khác nhau

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Không có table/row | Không có dữ liệu phù hợp hoặc selector loại window rỗng | Không có point trong khoảng 10:10–10:15 |
| Có row với `null` | Có record/table nhưng aggregate không có giá trị hợp lệ | Input table rỗng hoặc cột chỉ có null |
| Có row với `0` | Giá trị thực sự bằng 0 hoặc được chủ động thay thế bằng 0 | Công suất đo được là 0 kW |

Không tự động thay khoảng thiếu bằng zero. Nhiệt độ không được đo không có nghĩa nhiệt độ bằng 0°C; lưu lượng không có sample không chứng minh lưu lượng bằng 0.

### 10.3. fill() không tạo ra cửa sổ bị thiếu

`fill()` thay các giá trị null trong những hàng đã tồn tại:

~~~flux
data
    |> fill(value: 0.0)
~~~

Hoặc giữ giá trị không null trước đó:

~~~flux
data
    |> fill(usePrevious: true)
~~~

`fill()` **không tạo các windows không tồn tại**. Nếu cần chuỗi thời gian đều đặn cho biểu đồ, phải thiết kế bước tạo time grid/interpolation riêng và xác định quy tắc điền dữ liệu. Không dùng `fill(value: 0.0)` như cách sửa mọi khoảng trống.

## 11. Chọn aggregate hay selector cho mỗi window

`aggregateWindow()` chấp nhận cả aggregate và selector function.

| Hàm | Loại | Ý nghĩa trong mỗi window |
|---|---|---|
| `mean` | Aggregate | Trung bình các giá trị |
| `sum` | Aggregate | Tổng các giá trị |
| `count` | Aggregate | Đếm số giá trị |
| `min` / `max` | Selector | Bản ghi có giá trị nhỏ nhất/lớn nhất |
| `median` / `quantile` | Aggregate | Trung vị hoặc percentile |
| `first` / `last` | Selector | Bản ghi đầu/cuối theo thứ tự thời gian |
| `top` / `bottom` | Selector | Các bản ghi có giá trị cao/thấp nhất |

Ví dụ:

~~~flux
base =
    from(bucket: "sensor_lab")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "factory_sensor" and
            r._field == "temperature_c"
        )

average =
    base
        |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)

peak =
    base
        |> aggregateWindow(every: 5m, fn: max, createEmpty: false)

latest =
    base
        |> aggregateWindow(every: 5m, fn: last, createEmpty: false)
~~~

Lưu ý: `last()` trả về bản ghi cuối theo thời gian trong window, không phải giá trị lớn nhất. `max()` chọn giá trị lớn nhất. Khi giám sát nhiệt độ, hai phép đo trả lời hai câu hỏi khác nhau: “cuối cửa sổ đang bao nhiêu?” và “trong cửa sổ đã từng đạt đỉnh bao nhiêu?”.

## 12. Tối ưu truy vấn và tránh sai lệch

### 12.1. Lọc trước khi window

Một pipeline nên giới hạn bucket, time range, measurement, field và tag trước khi tạo windows:

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
    )
~~~

Điều này giảm số series và số điểm đi vào bước windowing.

### 12.2. Chỉ giữ group dimensions cần thiết

Nếu kết quả chỉ cần theo site, không giữ device trong group key. Nếu dashboard cần từng device, giữ device. Group key vừa quyết định kết quả nghiệp vụ vừa ảnh hưởng số bảng phải xử lý.

### 12.3. Cân nhắc createEmpty

- Dùng `createEmpty: false` cho phần lớn dashboard và downsampling khi chỉ cần windows có dữ liệu; thường giảm công việc tạo empty tables.
- Dùng `createEmpty: true` khi cần biểu diễn rõ khoảng không có dữ liệu và aggregate function có thể giữ empty table.
- Với selector, đừng trông chờ `createEmpty: true` tạo một row rỗng; selectors loại empty tables.

### 12.4. Chọn độ phân giải window phù hợp

Window quá nhỏ tạo nhiều kết quả và ít giảm dữ liệu. Window quá lớn làm mất biến động ngắn hạn và có thể che khuất spike. Chọn theo:

- Tần suất sample gốc.
- Độ trễ ingest và dữ liệu đến muộn.
- Mục tiêu dashboard/alert.
- SLO về độ phân giải và độ trễ.
- Retention của dữ liệu gốc và dữ liệu đã downsample.

Không dùng một window size cho mọi dashboard. Dashboard vận hành thời gian thực có thể cần 10–30 giây; báo cáo theo giờ/ngày thường cần window lớn hơn.

### 12.5. Cẩn thận khi dùng cửa sổ overlap

Nếu `period > every`, một point có thể xuất hiện ở nhiều cửa sổ. Điều này hữu ích cho rolling average nhưng không phù hợp nếu downstream cộng các kết quả window để tính tổng toàn kỳ. Khi cần các bucket độc lập, giữ `period = every`.

## 13. Bài thực hành: so sánh window và aggregateWindow

### Bài 1 — Giữ điểm gốc theo từng cửa sổ

Mục tiêu: xem các point nhiệt độ trong từng khoảng năm phút.

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> window(every: 5m)
~~~

Kết quả mong đợi: nhiều table, mỗi table có các point gốc, cột `_start`/`_stop` cho biết cửa sổ chứa point.

### Bài 2 — Downsample thành trung bình 5 phút

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
    )
~~~

Kết quả mong đợi: mỗi window có một giá trị trung bình; `_time` mặc định là thời điểm kết thúc window.

### Bài 3 — Đặt timestamp tại đầu window

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.device == "s17"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

So sánh `_time` với bài 2. Giá trị mean không đổi; chỉ nhãn thời gian của kết quả đổi từ stop sang start.

### Bài 4 — Cửa sổ chồng lấn

~~~flux
from(bucket: "sensor_lab")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> window(every: 1m, period: 5m)
~~~

Một point có thể xuất hiện trong năm windows liên tiếp. Hãy đếm số lần xuất hiện của một timestamp để quan sát overlap trước khi dùng dữ liệu này cho báo cáo tổng.

### Bài 5 — Lịch ngày Việt Nam

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "sensor_lab")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1d,
        fn: mean,
        createEmpty: false,
    )
~~~

Xác minh ngày báo cáo bắt đầu/kết thúc theo giờ Việt Nam. Timestamp đầu ra vẫn biểu diễn UTC; giao diện có thể hiển thị theo timezone của client.

## 14. Câu hỏi tự đánh giá

1. `window(every: 1m)` có tính trung bình hay chỉ chia dữ liệu?  
   **Đáp án:** Chỉ chia stream thành các bảng theo phút; cần thêm aggregate như `mean()` nếu muốn tính trung bình.

2. `every: 1m, period: 5m` có đặc điểm gì?  
   **Đáp án:** Cửa sổ mở mỗi phút nhưng dài năm phút; chúng chồng lấn và một point có thể xuất hiện trong nhiều windows.

3. `every: 5m, period: 1m` có đặc điểm gì?  
   **Đáp án:** Cửa sổ dài một phút, mở mỗi năm phút; tồn tại khoảng trống giữa các windows.

4. Vì sao `aggregateWindow()` mặc định tạo empty tables nhưng `window()` mặc định không?  
   **Đáp án:** Hai hàm có default `createEmpty` khác nhau; `aggregateWindow()` hướng tới chuỗi kết quả aggregate theo từng window, còn `window()` mặc định chỉ xuất các windows có dữ liệu.

5. `aggregateWindow(fn: last, createEmpty: true)` có tạo row cho khoảng không có point không?  
   **Đáp án:** Không. `last()` là selector; selector loại empty tables theo thiết kế.

6. `fill(value: 0.0)` có tạo mọi timestamp bị thiếu không?  
   **Đáp án:** Không. `fill()` chỉ thay null trong hàng hiện có, không sinh empty windows hoặc bản ghi mới.

7. Vì sao kết quả `aggregateWindow()` có `_time` bằng cuối window?  
   **Đáp án:** Mặc định `timeSrc` là `_stop` và `timeDst` là `_time`.

8. Vì sao `every: 1w` bắt đầu vào thứ Năm?  
   **Đáp án:** Tuần được căn theo Unix epoch UTC, rơi vào thứ Năm; dùng `offset: -3d` nếu cần bắt đầu thứ Hai.

## 15. Checklist khi đưa window query vào production

- [ ] Đã có `range(start:, stop:)` rõ ràng và time range đủ hẹp.
- [ ] Đã lọc measurement, field và tags trước khi window.
- [ ] Đã quyết định aggregate theo từng series hay gộp nhiều series bằng group key.
- [ ] `every` và `period` đúng yêu cầu; overlap/gap là chủ đích nếu chúng khác nhau.
- [ ] `offset` căn đúng lịch báo cáo; weekly start day đã được xác nhận.
- [ ] Calendar day/month/year dùng `location` phù hợp với nghiệp vụ.
- [ ] Đã chọn `timeSrc`/`timeDst` và thống nhất nhãn timestamp giữa dashboard và task.
- [ ] Đã hiểu `createEmpty` và khác biệt aggregate/selector.
- [ ] Không nhầm missing data với zero; không trông chờ `fill()` tạo windows.
- [ ] Đã kiểm tra ranh giới start/stop và các point đúng thời điểm biên.
- [ ] Đã đo số windows, số bảng và thời gian thực thi trên dữ liệu gần production.

## 16. Tài liệu tham khảo chính thức

1. [Flux window() function](https://docs.influxdata.com/flux/v0/stdlib/universe/window/).
2. [Flux aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
3. [Window and aggregate data with Flux — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/).
4. [Flux range() function and time boundaries](https://docs.influxdata.com/flux/v0/stdlib/universe/range/).
5. [Flux timezone.location() function](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/).
6. [Flux timezone package and location option](https://docs.influxdata.com/flux/v0/stdlib/timezone/).
7. [Flux fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).
8. [Fill null values and empty windows in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).
9. [Flux function types: aggregates and selectors](https://docs.influxdata.com/flux/v0/function-types/).
10. [Get started with Flux query time ranges](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/).

**Điểm chốt:** `window()` trả các bảng chứa point gốc theo khoảng thời gian; `aggregateWindow()` trả kết quả aggregate/selector cho mỗi window. `every`, `period`, `offset` quyết định hình học và mốc căn chỉnh; `timeSrc`/`timeDst` quyết định timestamp của kết quả; `createEmpty` và loại function quyết định cách biểu diễn khoảng không có dữ liệu. Kiểm soát rõ các yếu tố này giúp tránh đếm lặp, bỏ sót point ở ranh giới và biến dữ liệu thiếu thành giá trị sai.
