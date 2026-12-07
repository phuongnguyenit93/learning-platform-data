# movingAverage(), cumulativeSum() và phân tích xu hướng

## Mục tiêu: làm mượt tín hiệu và theo dõi tổng tích lũy bằng Flux

Metrics của máy chủ, cảm biến và dây chuyền sản xuất thường dao động theo từng lần đo. Một cảm biến nhiệt độ có thể nhảy nhẹ do nhiễu; số lượng sản phẩm hoàn thành tăng dần theo thời gian; đồng hồ điện có thể gửi bộ đếm năng lượng tổng đã chạy từ lúc khởi động. Những chuỗi này cần cách phân tích khác nhau:

- **Moving average** làm mượt dao động ngắn hạn để nhìn xu hướng nền.
- **Cumulative sum** cộng dồn các giá trị phát sinh theo từng bản ghi để quan sát tiến độ tích lũy.
- **Counter increase** xử lý bộ đếm tích lũy từ thiết bị, kể cả khi counter reset hoặc wrap.

Flux có `movingAverage()` và `cumulativeSum()` để thực hiện hai phép biến đổi đầu tiên. Điểm cần hiểu trước khi dùng là chúng hoạt động trên **từng table** trong stream, theo thứ tự hàng hiện tại và group key của table. Nếu nhóm dữ liệu sai hoặc thứ tự thời gian không đúng, kết quả vẫn có thể hợp lệ về cú pháp nhưng sai về nghiệp vụ.

Bài này thuộc chương **Flux nâng cao (2.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Trọng tâm là cách hai hàm vận hành, cách chuẩn bị dữ liệu, cách ghép chúng với `aggregateWindow()`, `timedMovingAverage()`, `derivative()` và `increase()` để phân tích xu hướng.

Sau bài học, bạn có thể:

1. Dùng `movingAverage(n:)` để làm mượt một chuỗi theo số mẫu.
2. Phân biệt cửa sổ theo số bản ghi với cửa sổ theo thời gian.
3. Dùng `cumulativeSum()` cho các giá trị delta như sản lượng mỗi phút hoặc năng lượng tiêu thụ mỗi chu kỳ.
4. Kiểm soát phạm vi tích lũy bằng group key, `group()` và `window()`.
5. Nhận diện trường hợp phải dùng `increase()` thay vì cộng dồn trực tiếp counter thô.
6. Xử lý thứ tự, null, khoảng dữ liệu khởi động và điểm reset trước khi đưa kết quả lên dashboard.

## 1. Nền tảng: Flux biến đổi từng table trong stream

`from()` trả về một stream gồm một hoặc nhiều table. Mỗi table có group key, schema và các hàng. Trong dữ liệu InfluxDB, group key thường bao gồm `_measurement`, `_field` và các tag như `site`, `device`, `line`.

Ví dụ measurement `environment` có hai cảm biến:

| _time | site | device | _field | _value |
|---|---|---|---|---:|
| 08:00 | plant-a | sensor-01 | temperature_c | 26.1 |
| 08:01 | plant-a | sensor-01 | temperature_c | 26.4 |
| 08:02 | plant-a | sensor-01 | temperature_c | 26.2 |
| 08:00 | plant-a | sensor-02 | temperature_c | 27.0 |
| 08:01 | plant-a | sensor-02 | temperature_c | 27.3 |
| 08:02 | plant-a | sensor-02 | temperature_c | 27.1 |

Flux thường biểu diễn chúng thành hai table:

```text
Table A: site=plant-a, device=sensor-01, _field=temperature_c
08:00  26.1
08:01  26.4
08:02  26.2

Table B: site=plant-a, device=sensor-02, _field=temperature_c
08:00  27.0
08:01  27.3
08:02  27.1
```

`movingAverage()` và `cumulativeSum()` chạy độc lập trên mỗi table. Vì vậy:

- Giữ group key mặc định thì mỗi cảm biến có một moving average và một tổng tích lũy riêng.
- `group(columns: ["site"])` gộp các table của các thiết bị trong cùng site thành table theo site.
- `group()` không tham số gộp mọi dữ liệu vào một table; khi đó các thiết bị có thể bị trộn với nhau.

`group()` không bảo đảm thứ tự hàng. Sau khi thay group key, nếu phép tính phụ thuộc thời gian, hãy `sort(columns: ["_time"])` trước khi gọi hàm.

## 2. movingAverage(): trung bình trượt theo số mẫu

### 2.1. Cách hoạt động

`movingAverage(n: N)` tính trung bình của giá trị hiện tại và `N - 1` giá trị trước đó trong cùng table. `n` là **số bản ghi**, không phải số phút hay số giây.

Với `n: 3`, các cửa sổ lần lượt là:

| Hàng kết quả | Các giá trị dùng để tính |
|---|---|
| Hàng 1 | Chưa đủ 3 hàng, chưa có kết quả |
| Hàng 2 | Chưa đủ 3 hàng, chưa có kết quả |
| Hàng 3 | `(v1 + v2 + v3) / 3` |
| Hàng 4 | `(v2 + v3 + v4) / 3` |
| Hàng 5 | `(v3 + v4 + v5) / 3` |

Ví dụ:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> sort(columns: ["_time"])
    |> movingAverage(n: 3)
```

Hàm dùng cột `_value` mặc định và trả `_value` kiểu float. Với dữ liệu InfluxDB thông thường, `_value` là cột cần xử lý.

### 2.2. Ví dụ tính tay

Giả sử cảm biến ghi:

| Thời điểm | Nhiệt độ thô |
|---|---:|
| 08:00 | 10 |
| 08:01 | 12 |
| 08:02 | 14 |
| 08:03 | 20 |
| 08:04 | 18 |
| 08:05 | 16 |

Dùng `movingAverage(n: 3)`:

| Thời điểm của hàng cuối cửa sổ | Phép tính | Trung bình trượt |
|---|---|---:|
| 08:02 | `(10 + 12 + 14) / 3` | 12.00 |
| 08:03 | `(12 + 14 + 20) / 3` | 15.33 |
| 08:04 | `(14 + 20 + 18) / 3` | 17.33 |
| 08:05 | `(20 + 18 + 16) / 3` | 18.00 |

Hai hàng đầu không xuất hiện trong kết quả vì chưa có đủ ba hàng cho một cửa sổ đầy đủ. Timestamp của kết quả là timestamp của hàng hiện tại, tức điểm cuối cửa sổ; hàm không đặt timestamp ở giữa cửa sổ.

### 2.3. Null được xử lý thế nào?

`movingAverage()` bỏ qua giá trị null trong cửa sổ tính toán:

- Nếu cửa sổ có cả giá trị số và null, chỉ các giá trị khác null tham gia phép tính.
- Nếu toàn bộ giá trị trong cửa sổ là null, kết quả là null.
- Hàm vẫn dùng phạm vi `n` hàng đầu vào; null không biến cửa sổ ba hàng thành cửa sổ ba giá trị không-null ở xa hơn.

Ví dụ `n: 3`:

| Hàng | _value | Các hàng trong cửa sổ | Kết quả |
|---|---:|---|---:|
| 1 | -2 | Chưa đủ 3 hàng | Chưa có |
| 2 | null | Chưa đủ 3 hàng | Chưa có |
| 3 | 7 | `-2, null, 7` | 2.5 |
| 4 | null | `null, 7, null` | 7 |
| 5 | null | `7, null, null` | 7 |
| 6 | 4 | `null, null, 4` | 4 |

Không tự động thay null bằng 0 trước khi làm mượt. Nhiệt độ không có mẫu không có nghĩa là 0°C; thay null bằng 0 sẽ kéo trung bình xuống sai lệch. Chỉ dùng `fill()` hoặc `map()` để thay missing value khi quy tắc nghiệp vụ xác nhận giá trị thay thế có ý nghĩa.

### 2.4. Chọn n theo số mẫu

`n` càng lớn, đường trung bình càng mượt nhưng phản ứng càng chậm với thay đổi thật:

| n | Tác động | Trường hợp phù hợp |
|---:|---|---|
| 3 | Làm mượt nhẹ, phản ứng nhanh | Tín hiệu cảm biến ít nhiễu |
| 5 | Cân bằng giữa nhiễu và độ trễ | Nhiệt độ, CPU, độ rung |
| 15 | Làm mượt mạnh, độ trễ lớn hơn | Xu hướng chậm, dashboard tổng quan |
| 60 | Đại diện xu hướng dài hơn nếu mỗi hàng là một phút | Quan sát theo giờ |

Không chọn `n` chỉ dựa trên con số. Hãy xem tần suất lấy mẫu và độ trễ chấp nhận được. Nếu cảm biến gửi mỗi 10 giây, `n: 6` bao phủ sáu bản ghi liên tiếp; nếu cảm biến gửi thất thường, sáu bản ghi có thể trải dài vài phút hoặc vài giờ.

### 2.5. movingAverage() không phải cửa sổ thời gian

Giả sử dữ liệu đến vào 08:00, 08:01, 08:02, 08:10 và 08:11. `movingAverage(n: 3)` ở hàng 08:11 dùng các bản ghi 08:02, 08:10 và 08:11. Nó không biết rằng khoảng cách giữa các mẫu không đều.

Nếu yêu cầu là “trung bình của 5 phút gần nhất”, nên cân nhắc `timedMovingAverage()` thay vì `movingAverage(n:)`. Hàm theo thời gian dùng:

- `period`: độ dài khoảng thời gian để tính trung bình.
- `every`: tần suất xuất một giá trị trung bình.

Ví dụ:

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> timedMovingAverage(every: 1m, period: 5m)
```

`timedMovingAverage()` có từ Flux 0.36.0. Kiểm tra Flux runtime của server trước khi dùng trên hệ thống cũ. `movingAverage()` có từ Flux 0.35.0.

## 3. Chuẩn hóa tần suất trước khi làm mượt

Nếu các thiết bị gửi mẫu với nhịp không đều, có thể chuẩn hóa thành các cửa sổ một phút trước khi tính trung bình trượt. `aggregateWindow()` gom dữ liệu theo khoảng thời gian rồi áp dụng aggregate cho từng cửa sổ.

Ví dụ lấy trung bình mỗi phút, sau đó tính trung bình trượt trên năm giá trị phút:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> filter(fn: (r) => r._time >= now() - 1h)
```

Giải thích:

1. `range(start: -65m)` lấy thêm khoảng đệm 5 phút để có đủ dữ liệu đầu vào cho cửa sổ trung bình trượt năm mẫu.
2. `aggregateWindow(every: 1m, fn: mean)` tạo một giá trị trung bình cho mỗi phút có dữ liệu.
3. `sort()` đảm bảo thứ tự thời gian sau các phép biến đổi.
4. `movingAverage(n: 5)` làm mượt năm giá trị trung bình phút.
5. Filter cuối giới hạn phần hiển thị còn một giờ gần nhất, nhưng không cắt mất dữ liệu khởi động trước khi tính moving average.

`aggregateWindow()` thường đặt `_time` theo mốc cửa sổ (`_stop` mặc định). Timestamp này biểu diễn cửa sổ tổng hợp, không phải timestamp của một phép đo thô duy nhất. `createEmpty: false` bỏ các cửa sổ không có dữ liệu; nếu chọn `true`, cần kiểm tra cách aggregate và null ảnh hưởng đến moving average.

**Quy tắc warm-up:** nếu cần hiển thị moving average bắt đầu tại thời điểm T, phải lấy đủ dữ liệu trước T cho các hàng trong cửa sổ. Với `n: 5` và dữ liệu một phút, lấy thêm ít nhất bốn mẫu trước T (thường lấy dư một khoảng để chịu được thiếu mẫu). Đừng đặt filter hiển thị trước `movingAverage()` nếu nó loại bỏ các mẫu cần cho cửa sổ đầu tiên.

## 4. cumulativeSum(): tổng chạy theo từng table

### 4.1. Cách hoạt động

`cumulativeSum()` tính tổng chạy của các giá trị không-null trong một table. Mặc định hàm áp dụng cho cột `_value`; có thể truyền danh sách `columns` để chọn cột khác. Schema đầu ra giữ cấu trúc của table đầu vào.

Ví dụ:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Nếu mỗi bản ghi là số sản phẩm tăng thêm trong khoảng vừa qua, `cumulativeSum()` biến các số delta thành tổng sản lượng chạy trong khoảng truy vấn.

### 4.2. Ví dụ tính tay

Một dây chuyền ghi số sản phẩm hoàn thành mỗi phút:

| Thời điểm | units_delta | cumulative sum |
|---|---:|---:|
| 08:00 | 3 | 3 |
| 08:01 | 4 | 7 |
| 08:02 | 2 | 9 |
| 08:03 | 5 | 14 |
| 08:04 | 1 | 15 |

Flux:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum(columns: ["_value"])
```

Kết quả `_value` là tổng từ bản ghi đầu tiên trong table của khoảng truy vấn đến bản ghi hiện tại. Hàm không tự biết ngày sản xuất, ca làm việc hoặc thời điểm bắt đầu bộ đếm; phạm vi đó do `range()`, group key và `window()` quyết định.

### 4.3. Tổng tích lũy riêng theo từng thiết bị

Nếu group key còn `device`, mỗi cảm biến có tổng riêng:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site", "line", "device"])
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Đây là mẫu phù hợp khi muốn xem tiến độ của từng thiết bị. Mỗi table bắt đầu cộng từ bản ghi đầu tiên của nó.

### 4.4. Tổng tích lũy chung theo site

Nếu cần tổng sản lượng của mọi thiết bị trong từng site, hãy gộp các thiết bị về cùng table theo `site`, tổng hợp các delta có cùng cửa sổ thời gian, rồi cộng dồn:

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 1m,
        fn: sum,
        createEmpty: false,
    )
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

`group(columns: ["site"])` loại `line` và `device` khỏi group key để các thiết bị trong cùng site được gộp. `aggregateWindow(fn: sum)` cộng các delta trong cùng phút. Sau đó `cumulativeSum()` tạo một tổng chạy cho mỗi site.

Nếu bỏ `aggregateWindow()` và có nhiều thiết bị gửi point ở cùng timestamp, kết quả có thể có nhiều hàng cùng thời điểm và tổng chạy tăng từng hàng theo thứ tự xử lý. Gom theo cửa sổ giúp tạo một giá trị site mỗi phút, dễ đọc hơn trên dashboard.

### 4.5. Chọn columns

Mặc định:

```flux
data
    |> cumulativeSum()
```

Tương đương:

```flux
data
    |> cumulativeSum(columns: ["_value"])
```

Nếu table có nhiều cột số độc lập, có thể chỉ định danh sách cột muốn cộng dồn:

```flux
data
    |> cumulativeSum(columns: ["_value", "energy_wh"])
```

Các cột được tích lũy độc lập. Chỉ chọn cột có kiểu số và ý nghĩa cộng được; không cộng dồn timestamp, tag string, trạng thái Boolean hoặc các field có đơn vị không tương thích.

## 5. Ranh giới tích lũy và group key

### 5.1. cumulativeSum() bắt đầu lại ở mỗi table

Hàm không tạo một bộ tổng duy nhất cho toàn bucket. Nó chạy trên từng table đầu vào. Ví dụ:

```text
Table device=A
delta: 2, 3, 1
sum:   2, 5, 6

Table device=B
delta: 4, 2, 5
sum:   4, 6, 11
```

Nếu bỏ tag `device` khỏi group key, các hàng của A và B có thể được đưa vào cùng table. Khi đó tổng sẽ là một chuỗi chung. Đây là quyết định nghiệp vụ, không phải tối ưu cú pháp:

| Group key | Phạm vi tổng |
|---|---|
| `["site", "line", "device"]` | Mỗi thiết bị trong từng line/site |
| `["site", "line"]` | Tổng chung mỗi line |
| `["site"]` | Tổng chung mỗi site |
| `[]` hoặc `group()` | Một tổng cho toàn bộ stream |

Không dùng `group()` một cách máy móc. Nếu dữ liệu có nhiều đơn vị, nhiều measurement hoặc nhiều field không cùng ý nghĩa, gộp hết có thể làm phép tính sai hoặc lỗi kiểu dữ liệu.

### 5.2. group() có thể làm mất thứ tự

Flux không bảo đảm thứ tự sau `group()`. Luôn sắp xếp lại trước khi tính rolling hoặc running total:

```flux
data
    |> group(columns: ["site"])
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Nếu dữ liệu có nhiều point cùng `_time`, thứ tự giữa các hàng có cùng timestamp không nhất thiết thể hiện thứ tự sự kiện. Nếu cần một tổng xác định tại mỗi thời điểm, hãy aggregate các delta theo time bucket trước khi `cumulativeSum()`.

### 5.3. Reset tổng theo ngày hoặc ca

Một query `range(start: -30d)` tạo tổng chạy từ đầu 30 ngày, không tự reset lúc nửa đêm. Để reset ở ranh giới ngày, chia dữ liệu thành time windows trước:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> window(every: 1d)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

`window(every: 1d)` tạo table riêng cho từng ngày trong từng group key. `cumulativeSum()` bắt đầu lại từ đầu mỗi table, vì vậy tổng chạy reset theo từng cửa sổ ngày. Các cột `_start` và `_stop` biểu diễn biên cửa sổ; `_time` vẫn giữ thời điểm của từng bản ghi.

Nếu ca/ngày nghiệp vụ không bắt đầu lúc 00:00 UTC, hãy chọn `offset` cho `window()` theo ranh giới mong muốn và kiểm tra kết quả quanh thời điểm chuyển ca. Ví dụ:

```flux
data
    |> window(every: 1d, offset: -7h)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Offset `-7h` là ví dụ căn cửa sổ ngày UTC+7; chỉ dùng khi lịch vận hành thực sự bắt đầu theo mốc đó. Với ca sản xuất nhiều giờ hoặc lịch thay đổi theo site, cần thiết kế window tương ứng.

## 6. Phân biệt giá trị delta với counter tích lũy từ thiết bị

Đây là lỗi phân tích rất thường gặp.

### 6.1. Dữ liệu delta: dùng cumulativeSum()

Nếu mỗi point là phần tăng thêm kể từ lần đo trước, ví dụ:

| Thời điểm | units_delta |
|---|---:|
| 08:00 | 3 |
| 08:01 | 4 |
| 08:02 | 2 |
| 08:03 | 5 |

Thì tổng sản lượng trong khoảng là `3 + 4 + 2 + 5 = 14`. `cumulativeSum()` là phù hợp.

### 6.2. Counter tổng từ thiết bị: không cộng trực tiếp các snapshot

Một đồng hồ điện có thể gửi số tổng `energy_total_kwh`:

| Thời điểm | energy_total_kwh |
|---|---:|
| 08:00 | 1200 |
| 08:01 | 1204 |
| 08:02 | 1209 |
| 08:03 | 1211 |

Đây là số đo tổng đã tích lũy từ trước. Nếu gọi `cumulativeSum()` trực tiếp, kết quả sẽ là `1200, 2404, 3613, 4824`, hoàn toàn không phải tổng năng lượng thực. Với counter tăng đơn điệu, muốn tính mức tăng theo thời gian, dùng `difference()`; nếu counter có thể reset/wrap, dùng `increase()` để tạo tổng các chênh lệch không âm:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "power_meter" and
        r._field == "energy_total_kwh" and
        r.device == "meter-01"
    )
    |> sort(columns: ["_time"])
    |> increase()
```

`increase()` xử lý chênh lệch âm như một lần reset/wrap và cộng dồn các mức tăng không âm. Khi counter reset giữa hai lần scrape, không thể biết chính xác lượng đã tiêu thụ trong khoảng reset nếu không có dữ liệu bổ sung; `increase()` phải giả định phần tăng bị mất là không xác định và có thể mất độ chính xác. Kiểm tra tài liệu hàm và đặc tính counter của thiết bị.

### 6.3. difference() và increase() khác nhau thế nào?

| Hàm | Kết quả | Dùng khi |
|---|---|---|
| `difference()` | Chênh lệch giữa hai hàng liên tiếp | Muốn xem mức tăng/giảm giữa các lần đo |
| `difference(nonNegative: true)` | Chênh lệch âm trở thành null | Chỉ muốn giữ mức tăng, không xử lý reset thành tổng tăng |
| `increase()` | Tổng chạy của các chênh lệch không âm | Counter có reset/wrap và cần tổng mức tăng ước tính |
| `cumulativeSum()` | Tổng chạy của chính các giá trị đầu vào | Đầu vào đã là delta/increment |

Không xếp chồng `increase()` rồi `cumulativeSum()` nếu chưa xác định rõ ý nghĩa: `increase()` vốn đã trả về tổng tăng lũy kế của counter. Thường chỉ cần dùng một phép biến đổi đúng với loại dữ liệu.

## 7. Kết hợp movingAverage() và cumulativeSum() trong phân tích xu hướng

### 7.1. Làm mượt sản lượng theo phút

Nếu mỗi phút có `units_delta`, trước hết có thể chuẩn hóa bằng tổng theo phút, sau đó tính trung bình trượt:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
```

Kết quả trả lời: “trong vài phút gần nhất, tốc độ sản xuất trung bình mỗi phút đang ở mức nào?” Nó giúp nhìn xu hướng thay vì phản ứng với từng phút bất thường.

### 7.2. Theo dõi tổng sản lượng trong ca

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta" and
        r.line == "assembly-1"
    )
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Kết quả là đường tổng sản lượng tăng dần trong khoảng 8 giờ truy vấn. Nếu cần reset theo ca thực tế, đặt `range()` bắt đầu tại đầu ca hoặc dùng `window()` theo ranh giới ca.

### 7.3. Dùng đạo hàm để xem tốc độ thay đổi

Moving average có thể giảm nhiễu trước khi tính tốc độ thay đổi:

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> derivative(unit: 1m, nonNegative: false)
```

`derivative(unit: 1m)` tính tốc độ thay đổi của `_value` theo phút. Nếu field là nhiệt độ, đơn vị kết quả là °C/phút. `nonNegative: false` giữ cả xu hướng tăng và giảm; nếu chỉ giữ mức tăng, cần hiểu rằng phần giảm sẽ bị loại hoặc chuyển thành null theo cấu hình hàm.

Một chuỗi xu hướng có thể được đọc theo ba lớp:

1. **Raw:** từng phép đo, thể hiện dao động thật và spike.
2. **Moving average:** đường nền đã giảm nhiễu, dễ nhìn hướng tăng/giảm.
3. **Derivative:** tốc độ thay đổi của đường đã làm mượt, giúp nhận diện xu hướng đang tăng nhanh hay chậm lại.

Không xóa hoặc thay thế dữ liệu raw bằng moving average. Đường làm mượt là một phép biến đổi phục vụ phân tích; spike ngắn có thể bị giảm biên độ và cảnh báo tức thời có thể không nên dùng nó.

### 7.4. Kết hợp tổng chạy và moving average

Một dashboard sản lượng có thể hiển thị hai panel:

- `cumulativeSum()` cho biết tổng sản lượng đã đạt đến thời điểm hiện tại.
- `movingAverage()` trên `units_delta` cho biết nhịp sản xuất gần đây.

Hai đường trả lời hai câu hỏi khác nhau. Tổng chạy thường tăng theo thời gian; trung bình trượt có thể tăng hoặc giảm. Đừng dùng đường tổng chạy để đánh giá tốc độ hiện tại.

## 8. Tác động của range, group key và dữ liệu thiếu

### 8.1. range() xác định điểm bắt đầu của tổng

`cumulativeSum()` chỉ biết các hàng được đưa vào table. Nếu query dùng `range(start: -1h)`, tổng chạy bắt đầu từ dữ liệu một giờ gần nhất, không phải từ đầu ngày hoặc từ lúc thiết bị khởi động.

Nếu dashboard cần tổng từ đầu ca, hãy đặt `range()` bắt đầu từ đầu ca. Nếu cần tổng theo từng ngày trong nhiều tuần, dùng `window(every: 1d)` trước `cumulativeSum()` để tạo ranh giới reset.

### 8.2. Group key thay đổi phạm vi moving average

`movingAverage()` cũng chạy theo từng table. Nếu giữ `device`, mỗi cảm biến được làm mượt riêng. Nếu gộp tất cả device trước khi tính, các mẫu của nhiều thiết bị có thể xen kẽ trong cùng cửa sổ `n` hàng; trung bình khi đó không còn là xu hướng của một cảm biến.

Hãy xác định rõ mục tiêu:

- Xu hướng từng thiết bị: giữ `site`, `line`, `device` trong group key.
- Xu hướng theo line: gộp các device thuộc line, aggregate theo time bucket trước.
- Xu hướng toàn site: gộp về `site`, tổng hợp từng cửa sổ thời gian, rồi mới moving average.

### 8.3. Dữ liệu không đều và khoảng trống

`movingAverage(n:)` dựa trên số hàng, nên khoảng thời gian bao phủ thay đổi theo tần suất dữ liệu. Nếu cần cửa sổ thời gian thực, dùng `timedMovingAverage()` hoặc `aggregateWindow()` trước.

Không có hàng trong một phút khác với hàng có `_value = 0`. `aggregateWindow(createEmpty: false)` bỏ các cửa sổ rỗng; `createEmpty: true` có thể tạo table/window rỗng nhưng cách aggregate và selector giữ chúng khác nhau. Kiểm tra output thực tế trước khi đưa vào moving average hoặc cumulative sum.

### 8.4. Không biến missing data thành số 0 tùy tiện

Nếu cảm biến ngừng gửi, tổng chạy của delta có thể đứng yên vì không có increment mới. Điều đó không chứng minh sản lượng thực tế bằng 0; nó có thể là collector bị lỗi. Hãy theo dõi trạng thái ingest/heartbeat song song với metric nghiệp vụ.

## 9. Bảng so sánh các phép biến đổi

| Hàm | Phạm vi | Ý nghĩa | Ví dụ |
|---|---|---|---|
| `movingAverage(n:)` | n hàng gần nhất trong mỗi table | Làm mượt theo số mẫu | Nhiệt độ trung bình của 5 mẫu gần nhất |
| `timedMovingAverage(every:, period:)` | Khoảng thời gian xác định | Làm mượt theo duration | Trung bình 5 phút, xuất mỗi phút |
| `cumulativeSum()` | Từ hàng đầu trong table hiện tại | Tổng chạy của các delta | Tổng số sản phẩm từ đầu ca |
| `sum()` | Toàn bộ hàng trong mỗi table | Một tổng duy nhất | Tổng sản lượng trong khoảng query |
| `difference()` | Hai hàng liên tiếp | Mức chênh lệch | Lượng tăng giữa hai snapshot counter |
| `increase()` | Chênh lệch không âm được cộng dồn | Tổng mức tăng của counter có reset/wrap | Request counter từ process |
| `derivative()` | Hai hàng liên tiếp theo thời gian | Tốc độ thay đổi | °C/phút, byte/giây |

## 10. Bài thực hành: theo dõi nhiệt độ và sản lượng của dây chuyền

### Tình huống

Bucket `factory_metrics` chứa:

- Measurement `environment`, field `temperature_c`, tags `site`, `line`, `device`.
- Measurement `production`, field `units_delta`, tags `site`, `line`, `device`.
- Measurement `power_meter`, field `energy_total_kwh`, tag `device`.

Dashboard cần:

1. Đường nhiệt độ raw và trung bình trượt 5 mẫu cho từng cảm biến.
2. Tổng sản lượng theo line từ đầu ca.
3. Tổng sản lượng theo site, cộng tất cả thiết bị cùng phút.
4. Mức tăng năng lượng từ counter có thể reset.
5. Tốc độ thay đổi nhiệt độ theo °C/phút.

### A. Trung bình trượt nhiệt độ theo từng cảm biến

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
```

Giữ group key theo thiết bị để không trộn mẫu giữa các cảm biến.

### B. Tổng sản lượng theo line

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "production" and
        r._field == "units_delta"
    )
    |> group(columns: ["site", "line"])
    |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
    |> sort(columns: ["_time"])
    |> cumulativeSum()
```

Các device trong cùng line được cộng lại mỗi phút, rồi tổng chạy theo line.

### C. Counter năng lượng có reset

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "power_meter" and
        r._field == "energy_total_kwh"
    )
    |> group(columns: ["device"])
    |> sort(columns: ["_time"])
    |> increase()
```

`increase()` phù hợp hơn `cumulativeSum()` khi đầu vào là snapshot counter. Xác minh thiết bị có wrap/reset và hiểu giới hạn độ chính xác ở khoảng giữa hai lần lấy mẫu.

### D. Tốc độ thay đổi nhiệt độ

```flux
from(bucket: "factory_metrics")
    |> range(start: -65m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> sort(columns: ["_time"])
    |> movingAverage(n: 5)
    |> derivative(unit: 1m, nonNegative: false)
```

### Câu hỏi tự đánh giá

1. `movingAverage(n: 5)` là trung bình của năm phút hay năm hàng?
2. Vì sao moving average không có kết quả ở những hàng đầu?
3. `cumulativeSum()` có tự reset lúc nửa đêm không?
4. Nếu group tất cả thiết bị trước `movingAverage()`, điều gì có thể xảy ra?
5. Khi input là counter tổng từ công tơ, nên dùng `cumulativeSum()` hay `increase()`?
6. Vì sao cần lấy thêm dữ liệu trước khoảng thời gian muốn hiển thị moving average?

**Đáp án:**

1. Năm hàng trong từng table; khoảng thời gian thực phụ thuộc nhịp lấy mẫu.
2. Chưa có đủ `n` hàng để tạo cửa sổ đầy đủ.
3. Không. Phải giới hạn `range()` hoặc chia table theo ngày/ca bằng `window()`.
4. Các mẫu của nhiều thiết bị có thể bị trộn vào cùng một cửa sổ.
5. `increase()` cho counter có thể reset/wrap; `cumulativeSum()` dùng cho các delta đã được tính.
6. Cần các mẫu trước đó để cửa sổ đầu tiên tại mốc hiển thị có đủ dữ liệu.

## 11. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Moving average trễ hoặc quá mượt | `n` quá lớn | Giảm `n`, so sánh raw và smoothed |
| Moving average bao phủ khoảng thời gian không cố định | Tần suất point không đều | Dùng `timedMovingAverage()` hoặc `aggregateWindow()` |
| Không có hàng ở đầu kết quả | Chưa đủ `n` hàng | Lấy thêm dữ liệu warm-up trước khoảng hiển thị |
| Kết quả moving average trộn thiết bị | Group key đã loại tag device | Giữ group key theo device hoặc aggregate theo time trước |
| Moving average bị kéo xuống do số 0 | Missing value bị thay bằng 0 | Giữ null hoặc áp dụng quy tắc thay thế có căn cứ |
| Tổng chạy bắt đầu từ số nhỏ sau khi dashboard đổi range | `range()` bắt đầu muộn hơn | Đặt start ở đầu ca/ngày hoặc window theo chu kỳ |
| Tổng chạy của các thiết bị cộng lẫn | Group key bị gộp quá rộng | Chọn group key theo device/line/site đúng mục tiêu |
| Tổng chạy tăng bất thường theo thời gian | Đưa counter snapshot vào `cumulativeSum()` | Dùng `difference()`/`increase()` theo semantics counter |
| Tổng chạy không reset theo ngày | Chưa tạo window boundary | Dùng `window(every: 1d)` trước cumulative sum |
| Kết quả không theo thời gian sau group | `group()` không bảo đảm sort | Thêm `sort(columns: ["_time"])` |
| Tổng site có nhiều hàng cùng timestamp | Cộng dồn từng thiết bị trước khi gộp theo phút | Aggregate delta theo time bucket sau khi group theo site |
| Counter reset làm mất mức tăng | Khoảng scrape quanh reset không có đủ dữ liệu | Tăng tần suất scrape, đối chiếu reset log và giới hạn của `increase()` |
| Derivative có spike lớn | Khoảng cách thời gian bất thường hoặc dữ liệu outlier | Chuẩn hóa tần suất, lọc dữ liệu lỗi, kiểm tra timestamp |

## 12. Checklist trước khi đưa phép biến đổi vào dashboard

- [ ] Đã xác nhận field là giá trị đo, delta hay counter tích lũy.
- [ ] Đã xác định group key và table scope của từng phép tính.
- [ ] Dữ liệu được sắp xếp theo `_time` sau khi thay đổi group key.
- [ ] `movingAverage(n:)` được chọn theo số mẫu và độ trễ chấp nhận được.
- [ ] Nếu cần cửa sổ theo duration, đã cân nhắc `timedMovingAverage()` hoặc `aggregateWindow()`.
- [ ] Đã lấy thêm dữ liệu warm-up trước khoảng thời gian hiển thị.
- [ ] Null và missing data không bị biến thành zero tùy tiện.
- [ ] `cumulativeSum()` chỉ áp dụng cho giá trị delta có thể cộng dồn.
- [ ] Counter có reset/wrap được xử lý bằng `increase()` và đã hiểu giả định của hàm.
- [ ] Đã quyết định tổng chạy reset theo query range, ngày hay ca.
- [ ] Đã kiểm tra kết quả cho từng thiết bị, từng site và trường hợp không có dữ liệu.
- [ ] Dashboard vẫn giữ được raw series để đối chiếu với đường đã làm mượt.

## Tài liệu chính thức để đối chiếu

1. [Flux — movingAverage()](https://docs.influxdata.com/flux/v0/stdlib/universe/movingaverage/) — cửa sổ theo số mẫu, giá trị null và kết quả theo từng table.
2. [Flux — cumulativeSum()](https://docs.influxdata.com/flux/v0/stdlib/universe/cumulativesum/) — tổng chạy, cột mặc định và xử lý theo table.
3. [InfluxDB OSS v2 — Calculate the moving average](https://docs.influxdata.com/influxdb/v2/query-data/flux/moving-average/) — so sánh moving average theo số mẫu với timed moving average theo thời gian.
4. [Flux — timedMovingAverage()](https://docs.influxdata.com/flux/v0/stdlib/universe/timedmovingaverage/) — `every`, `period` và cửa sổ duration.
5. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — chuẩn hóa dữ liệu theo time windows.
6. [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — thay đổi group key; thứ tự không được bảo đảm sau group.
7. [Flux — increase()](https://docs.influxdata.com/flux/v0/stdlib/universe/increase/) — tổng mức tăng không âm và xử lý counter reset/wrap.
8. [Flux — difference()](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/) — chênh lệch giữa các giá trị liên tiếp.
9. [Flux — derivative()](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/) — tốc độ thay đổi theo đơn vị thời gian.
10. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/) — stream-of-tables và group key.

**Ghi nhớ:** `movingAverage()` làm mượt theo số hàng; `timedMovingAverage()` làm mượt theo duration. `cumulativeSum()` cộng dồn các delta trong từng table và reset khi ranh giới table mới bắt đầu. Group key, thứ tự thời gian và `range()` quyết định phạm vi phép tính. Nếu nguồn gửi counter tổng từ thiết bị, hãy tính mức tăng bằng `increase()` thay vì cộng trực tiếp các snapshot counter.
