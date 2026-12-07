# aggregateWindow() và lựa chọn khoảng tổng hợp

> **Chương:** Flux cơ bản (2.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Sử dụng aggregateWindow() trong Flux của InfluxDB OSS 2.x để gom dữ liệu theo cửa sổ thời gian, chọn hàm tổng hợp phù hợp, căn chỉnh ranh giới và kiểm soát timestamp đầu ra. Trọng tâm là lựa chọn khoảng tổng hợp cho metrics, cảm biến và sự kiện.

## 1. Vì sao cần aggregateWindow()?

Một cảm biến nhiệt độ gửi một mẫu mỗi 10 giây. Trong một ngày, một thiết bị tạo ra 8.640 mẫu. Dashboard tổng quan cả tháng không nhất thiết cần vẽ mọi mẫu thô; nó có thể chỉ cần trung bình mỗi 5 phút hoặc nhiệt độ cực đại theo từng giờ. Một API khác ghi độ trễ từng request, nhưng đội vận hành quan tâm p95 mỗi 5 phút. Đồng hồ năng lượng ghi lượng tiêu thụ tăng thêm mỗi phút, còn báo cáo cần tổng theo giờ.

**aggregateWindow()** giải quyết bài toán đó bằng cách:

1. Chia dữ liệu thành các cửa sổ thời gian.
2. Áp dụng một hàm aggregate hoặc selector lên từng cửa sổ.
3. Trả một kết quả đại diện cho mỗi cửa sổ và mỗi nhóm dữ liệu.
4. Gán timestamp cho kết quả để dashboard hoặc pipeline tiếp tục xử lý.

Chọn khoảng tổng hợp không chỉ là chọn “1 phút hay 5 phút”. Cần xác định dữ liệu có tần suất nào, câu hỏi nghiệp vụ cần trả lời, có cần giữ spike hay không, cửa sổ phải căn theo giờ địa phương nào, và dữ liệu thiếu sẽ được biểu diễn ra sao.

Sau bài học, người học có thể:

- Giải thích every, period, offset, location, fn, column, createEmpty, timeSrc và timeDst.
- Viết pipeline có range(), filter() và aggregateWindow() đúng thứ tự.
- Chọn mean, sum, min, max, count, last hoặc percentile theo ý nghĩa field.
- Giữ dữ liệu tách riêng theo device/site/service thông qua group key.
- Hiểu vì sao aggregateWindow() yêu cầu _start và _stop, đồng thời không nên đưa _time vào group key.
- Căn cửa sổ theo phút, giờ, ngày, tuần, tháng và timezone nghiệp vụ.
- Xử lý cửa sổ rỗng và phân biệt createEmpty với fill().
- Kiểm chứng timestamp đầu ra, độ phân giải và tác động của khoảng tổng hợp tới dashboard.

## 2. Mô hình dữ liệu trước khi tổng hợp

InfluxDB OSS 2.x lưu point theo bucket. Khi truy vấn bằng Flux, from() tạo stream các tables; mỗi table có group key xác định những dòng thuộc cùng một nhóm. Dữ liệu thường có các cột:

| Cột | Vai trò |
| --- | --- |
| _time | Thời điểm của point |
| _measurement | Measurement nguồn |
| _field | Tên field |
| _value | Giá trị field |
| _start, _stop | Biên thời gian do range() gán |
| Các tag columns | Nhãn như device, site, service, host |

Ví dụ line protocol minh họa dữ liệu cảm biến:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=20.0 1796630400000000000
sensor_readings,device=s-17,site=plant-a temperature_c=22.0 1796630460000000000
sensor_readings,device=s-17,site=plant-a temperature_c=24.0 1796630520000000000
sensor_readings,device=s-17,site=plant-a temperature_c=27.0 1796630580000000000
sensor_readings,device=s-17,site=plant-a temperature_c=25.0 1796630640000000000
sensor_readings,device=s-17,site=plant-a temperature_c=23.0 1796630700000000000
~~~

Các timestamp trên là nanosecond UTC, từ 2026-12-07T08:00:00Z đến 08:05:00Z, cách nhau một phút. Khi ghi payload này, endpoint phải được cấu hình precision nanosecond.

| Thời điểm UTC | device | site | temperature_c |
| --- | --- | --- | ---: |
| 08:00 | s-17 | plant-a | 20.0 |
| 08:01 | s-17 | plant-a | 22.0 |
| 08:02 | s-17 | plant-a | 24.0 |
| 08:03 | s-17 | plant-a | 27.0 |
| 08:04 | s-17 | plant-a | 25.0 |
| 08:05 | s-17 | plant-a | 23.0 |

Flux thường biểu diễn mỗi tổ hợp group key thành một table. Với dữ liệu Telegraf, group key thường giữ measurement, field và các tag. Vì thế, khi gọi aggregateWindow(), mỗi thiết bị hoặc service có thể được tổng hợp độc lập mà không cần viết truy vấn riêng cho từng tag value.

## 3. Cấu trúc cơ bản của aggregateWindow()

Cú pháp thường dùng:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Đọc pipeline từ trên xuống:

1. from() chọn bucket.
2. range() giới hạn khoảng thời gian và thêm hai cột _start, _stop.
3. filter() giữ measurement và field cần phân tích.
4. aggregateWindow() gom _value theo cửa sổ 5 phút và tính trung bình.
5. Kết quả có một giá trị trung bình cho mỗi cửa sổ và mỗi table đầu vào.

range() là điều kiện quan trọng: aggregateWindow() yêu cầu cột _start và _stop. Nếu pipeline đưa vào một stream không có hai cột này, hãy dùng range() hoặc bảo đảm dữ liệu đã có các biên thời gian theo đúng hợp đồng hàm.

### 3.1. every: khoảng cách giữa các cửa sổ

every là tham số bắt buộc. Nó chỉ định khoảng thời gian giữa thời điểm bắt đầu của các cửa sổ liên tiếp.

Ví dụ:

- every: 10s: một cửa sổ mới sau mỗi 10 giây.
- every: 1m: một cửa sổ mới mỗi phút.
- every: 5m: một cửa sổ mới mỗi 5 phút.
- every: 1h: một cửa sổ mới mỗi giờ.
- every: 1d: cửa sổ theo ngày.
- every: 1w: cửa sổ theo tuần.
- every: 1mo: cửa sổ theo tháng lịch.
- every: 1y: cửa sổ theo năm lịch.

Với cấu hình phổ biến không đặt period, độ dài cửa sổ mặc định bằng every. Do đó every: 5m thường tạo các cửa sổ 5 phút liên tiếp, không chồng lấn.

### 3.2. period: độ dài của cửa sổ

period mặc định bằng every, nhưng có thể khác để tạo cửa sổ chồng lấn hoặc có khoảng trống.

| every | period | Ý nghĩa |
| --- | --- | --- |
| 5m | Mặc định 5m | Cửa sổ liền nhau, không chồng lấn |
| 5m | 10m | Cửa sổ dài 10 phút, bắt đầu mỗi 5 phút; các cửa sổ chồng lấn 5 phút |
| 10m | 5m | Cửa sổ dài 5 phút, bắt đầu mỗi 10 phút; có khoảng trống 5 phút giữa cửa sổ |
| 1h | 1h | Tổng hợp theo từng giờ liên tiếp |

Ví dụ cửa sổ chồng lấn:

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        period: 10m,
        fn: mean
    )
~~~

Một point có thể thuộc nhiều cửa sổ nếu các khoảng thời gian chồng lấn. Kết quả vì vậy không phải một phép downsample giảm số điểm theo cách thông thường; nó phù hợp với các phép phân tích rolling theo cửa sổ có chủ đích.

Ví dụ có khoảng trống:

~~~flux
data
    |> aggregateWindow(
        every: 10m,
        period: 5m,
        fn: mean
    )
~~~

Chỉ 5 phút đầu của mỗi chu kỳ 10 phút được đưa vào cửa sổ. Các point nằm ngoài phần cửa sổ đó không được tính. Không dùng period ngắn hơn every chỉ để giảm dữ liệu nếu chưa chủ đích bỏ qua các khoảng thời gian.

### 3.3. offset: dịch ranh giới cửa sổ

offset dịch các biên cửa sổ theo một duration; mặc định là 0s. Có thể dùng offset âm hoặc dương.

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1h,
        offset: 15m,
        fn: sum
    )
~~~

Cửa sổ được dịch 15 phút so với lịch căn mặc định. Offset hữu ích khi ca sản xuất bắt đầu lúc 06:15 thay vì đầu giờ, hoặc khi báo cáo cần một mốc biên riêng.

Offset không đổi timestamp gốc của point. Nó chỉ thay đổi cách point được phân vào các cửa sổ. Khi kết hợp với period, cần kiểm tra cả thời điểm bắt đầu lẫn thời điểm kết thúc của mỗi cửa sổ.

### 3.4. fn: hàm được áp dụng trong từng cửa sổ

fn là hàm aggregate hoặc selector chạy trên từng window. Các lựa chọn thường gặp:

| fn | Kết quả | Dùng khi |
| --- | --- | --- |
| mean | Trung bình | Nhiệt độ, CPU, độ ẩm, mức sử dụng |
| sum | Tổng | Lượng tiêu thụ tăng thêm, số giao dịch tăng thêm |
| min | Giá trị nhỏ nhất | Áp suất thấp nhất, nhiệt độ tối thiểu |
| max | Giá trị lớn nhất | CPU peak, nhiệt độ cực đại |
| count | Số record | Số event hoặc số mẫu trong window |
| first | Record đầu tiên | Mẫu đầu window |
| last | Record cuối cùng | Trạng thái hoặc giá trị cuối window |

mean, sum, count là các phép aggregate thường dùng. first, last, min, max hoạt động như selector, trả lại record được chọn. Sự khác nhau này ảnh hưởng tới cách xử lý cửa sổ rỗng.

aggregateWindow() mặc định thao tác trên cột _value; có thể đổi bằng column: nếu pipeline đang dùng một cột số khác.

### 3.5. column: chọn cột để tổng hợp

Ví dụ mặc định:

~~~flux
data
    |> aggregateWindow(every: 1m, fn: mean)
~~~

Tương đương chỉ định rõ:

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        column: "_value",
        fn: mean
    )
~~~

Trong luồng from() |> filter(_field == "temperature_c"), giá trị nhiệt độ nằm ở _value, vì vậy không cần đổi column. Nếu trước đó dùng pivot() để chuyển field thành các cột như temperature_c, humidity_pct, hãy chọn cột cần tính và xác minh hàm nhận đúng kiểu dữ liệu.

## 4. Group key quyết định dữ liệu nào được tổng hợp cùng nhau

aggregateWindow() chạy riêng trên từng input table. Group key quyết định các dòng nào nằm trong cùng một table, do đó quyết định nhóm nào được tổng hợp cùng nhau.

### 4.1. Giữ riêng từng thiết bị

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Nếu group key đầu vào giữ tag device, mỗi thiết bị có table riêng và được tính trung bình độc lập. Không cần group thủ công nếu group key mặc định đã phản ánh đúng phân tách mong muốn.

### 4.2. Gộp thiết bị theo site

Nếu mục tiêu là trung bình chung của tất cả thiết bị tại một site, hãy chủ động group theo site trước khi tổng hợp:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
~~~

Bây giờ các thiết bị cùng site được gộp vào một table trước khi tính mean. Điều này trả lời câu hỏi khác với trung bình riêng từng device.

Không gộp tag tùy tiện. Nếu bỏ device khỏi group key, các thiết bị cùng site sẽ được tổng hợp chung. Nếu cần kết quả riêng theo site và device, giữ cả hai trong group key:

~~~flux
|> group(columns: ["site", "device"])
|> aggregateWindow(every: 5m, fn: mean)
~~~

### 4.3. Không đưa _time vào group key

aggregateWindow() được thiết kế để chạy khi _time không nằm trong group key. Nếu mỗi timestamp trở thành một group riêng, hàm không thể gom các mẫu khác thời điểm thành một cửa sổ hữu ích.

Trước khi gọi hàm, kiểm tra group() hoặc thao tác pivot/group trước đó có đưa _time vào group key hay không. Giữ tag dùng để phân biệt series; để _time là cột dữ liệu mà aggregateWindow() có thể phân cửa sổ.

### 4.4. Các cột nào còn lại sau tổng hợp?

aggregateWindow() loại khỏi output các cột không thuộc group key, ngoại trừ cột đang được tổng hợp. _time cũng bị thay bằng timestamp của kết quả window thông qua timeSrc và timeDst.

Vì vậy, nếu cần giữ site, device, service trong kết quả:
- Giữ chúng trong group key.
- Hoặc chủ động group theo các tag cần thiết trước aggregateWindow().
- Đừng kỳ vọng mọi cột tùy ý trước đó đều được giữ lại.

## 5. Timestamp đầu ra: timeSrc và timeDst

### 5.1. Mặc định dùng _stop làm timestamp kết quả

timeSrc xác định cột thời gian nguồn cho giá trị tổng hợp; mặc định là _stop. timeDst xác định tên cột nhận timestamp mới; mặc định là _time.

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_stop",
        timeDst: "_time"
    )
~~~

Với cửa sổ [08:00, 08:05), kết quả thường mang _time = 08:05:00Z. Đây là nhãn ở ranh giới kết thúc cửa sổ, không có nghĩa cảm biến thực sự gửi mẫu đúng 08:05.

### 5.2. Dùng thời điểm bắt đầu cửa sổ

Nếu dashboard hoặc hệ thống báo cáo muốn gắn kết quả với đầu window:

~~~flux
data
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        timeDst: "_time"
    )
~~~

Cửa sổ [08:00, 08:05) sẽ mang _time = 08:00:00Z. Chọn một quy ước thống nhất giữa dashboard, downsampling task và hệ thống đối chiếu; nếu không, các đường biểu diễn có thể lệch một bucket dù giá trị aggregate đúng.

### 5.3. Đặt tên cột thời gian khác

Có thể đổi timeDst nếu downstream cần một cột thời gian khác:

~~~flux
data
    |> aggregateWindow(
        every: 1h,
        fn: max,
        timeSrc: "_stop",
        timeDst: "window_end"
    )
~~~

Khi đó kết quả có cột window_end thay vì _time được tạo từ aggregate. Các công cụ chart thường kỳ vọng _time; chỉ đổi tên khi pipeline tiếp theo được thiết kế để đọc cột mới.

## 6. Căn cửa sổ theo ngày, tuần, tháng và múi giờ

### 6.1. Cửa sổ ngày và timezone

Báo cáo vận hành thường cần tổng hợp theo ngày lịch tại nhà máy, không phải theo ngày UTC. Flux cho phép truyền location để xác định timezone dùng khi tính cửa sổ.

~~~flux
import "timezone"

from(bucket: "plant_metrics")
    |> range(start: -30d)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1d,
        fn: sum,
        location: timezone.location(name: "Asia/Ho_Chi_Minh")
    )
~~~

Asia/Ho_Chi_Minh là tên timezone IANA. Dùng timezone nghiệp vụ khi báo cáo ngày/ca phải khớp lịch địa phương. Nếu bỏ location, hàm dùng location option hiện hành; không nên giả định mọi query đều đã được căn theo múi giờ người xem dashboard.

### 6.2. Cửa sổ tuần mặc định bắt đầu vào thứ Năm

Flux tính tuần từ Unix epoch 1970-01-01T00:00:00Z, rơi vào thứ Năm. Vì vậy every: 1w mặc định tạo tuần bắt đầu vào thứ Năm UTC.

Nếu báo cáo cần tuần bắt đầu vào thứ Hai, dịch cửa sổ lùi ba ngày:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -90d)
    |> filter(fn: (r) => r._measurement == "energy_meter")
    |> aggregateWindow(
        every: 1w,
        offset: -3d,
        fn: sum
    )
~~~

| Ngày bắt đầu mong muốn | offset |
| --- | --- |
| Monday | -3d |
| Tuesday | -2d |
| Wednesday | -1d |
| Thursday | 0d |
| Friday | 1d |
| Saturday | 2d |
| Sunday | 3d |

Kết hợp location nếu tuần phải tuân theo timezone nghiệp vụ; hãy kiểm thử quanh ranh giới ngày/tuần, nhất là nơi có daylight saving time.

### 6.3. Tháng và năm là đơn vị lịch

Có thể dùng every: 1mo hoặc every: 1y để tạo cửa sổ tháng/năm lịch:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -2y)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1mo,
        fn: sum,
        createEmpty: false
    )
~~~

Không quy đổi một tháng lịch thành 30 ngày cố định. Tháng có số ngày khác nhau; năm có thể có năm nhuận. Dùng duration lịch khi báo cáo theo kỳ kế toán, tháng sản xuất hoặc năm vận hành.

## 7. Chọn khoảng tổng hợp theo mục tiêu và tốc độ dữ liệu

### 7.1. Bắt đầu từ câu hỏi nghiệp vụ

| Mục tiêu | Dữ liệu đầu vào | Khoảng tổng hợp khởi đầu để thử | Hàm phù hợp |
| --- | --- | --- | --- |
| Dashboard live của sensor | Mẫu mỗi 1–10 giây | 10–30 giây | mean, min, max |
| Xu hướng nhiệt độ theo ca | Mẫu mỗi 10 giây–1 phút | 5 phút | mean; max nếu cần peak |
| CPU host fleet | Mẫu mỗi 10 giây | 1–5 phút | mean và max |
| Tail latency API | Mỗi request một point | 1–5 phút tùy lưu lượng | quantile p95/p99 |
| Đếm event | Mỗi event một point | 1–15 phút | count |
| Năng lượng tăng thêm | Mức tiêu thụ tăng thêm mỗi phút | 1 giờ hoặc 1 ngày | sum |
| Báo cáo sản lượng theo tháng | Mức sản lượng tăng thêm | 1 ngày hoặc 1 tháng | sum |

Đây là các điểm bắt đầu để thử nghiệm, không phải giá trị mặc định đúng cho mọi hệ thống. Chọn khoảng dựa trên tốc độ mẫu, yêu cầu cảnh báo, độ phân giải chart và số điểm người dùng cần so sánh.

### 7.2. Quan hệ giữa input interval và every

Giả sử Telegraf thu thập mỗi 10 giây:

- every: 10s: gần như mỗi mẫu có một kết quả; giảm dữ liệu ít.
- every: 1m: khoảng sáu mẫu được gom trong mỗi bucket nếu input đều.
- every: 5m: khoảng ba mươi mẫu trong mỗi bucket.
- every: 1h: khoảng 360 mẫu trong mỗi bucket.

Nếu nguồn có jitter, mất kết nối hoặc sampling không đều, số mẫu mỗi bucket thay đổi. Không giả định every: 1m đồng nghĩa luôn có đúng sáu records.

### 7.3. Độ phân giải đầu ra và chi phí truy vấn

Giảm độ dài chuỗi đầu ra giúp dashboard tải nhanh và giảm lượng dữ liệu trả về, nhưng làm mất chi tiết ngắn hạn. Ví dụ:
- 1 phút cho 24 giờ tạo tối đa khoảng 1.440 bucket mỗi series.
- 5 phút cho 24 giờ tạo khoảng 288 bucket mỗi series.
- 1 giờ cho 30 ngày tạo khoảng 720 bucket mỗi series.

Số thực tế còn phụ thuộc time range, group count, dữ liệu thiếu và cách window căn ranh giới. Nếu có hàng nghìn thiết bị, tổng số output rows vẫn có thể lớn dù mỗi series chỉ có vài trăm bucket.

Không chọn bucket quá lớn cho cảnh báo nhanh: spike 20 giây có thể biến mất trong mean của bucket 5 phút. Có thể dùng max song song với mean để giữ thông tin peak.

### 7.4. Tránh tổng hợp sai kiểu dữ liệu

- **Gauge** như nhiệt độ, CPU utilization, độ ẩm: mean/min/max thường có ý nghĩa.
- **Delta/counter increment** như số request mới, kWh tiêu thụ trong khoảng: sum có ý nghĩa.
- **Counter tuyệt đối** như tổng số byte từ khi khởi động: không cộng các số đọc counter; cần chuyển thành delta/rate trước hoặc dùng logic counter phù hợp.
- **Trạng thái** như running/offline: last hoặc selector có thể phù hợp hơn mean.
- **Event**: count thường trả lời số event trong bucket; nếu cần p95 duration, dùng quantile thay vì mean.

Chọn hàm theo semantics field, không theo tên hàm quen thuộc.

## 8. Dùng các aggregate và selector phổ biến

### 8.1. Mean cho gauge

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Mỗi bucket trả nhiệt độ trung bình. Dùng cho xu hướng tổng quan; không dùng để xác định nhiệt độ cực đại trong cửa sổ.

### 8.2. Max để giữ peak

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "host_metrics" and
        r._field == "cpu_usage"
    )
    |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
~~~

Mỗi bucket trả CPU cao nhất. Có thể chạy truy vấn mean và max riêng rồi đặt hai đường trên dashboard để vừa nhìn mức điển hình vừa nhìn spike.

### 8.3. Sum cho increments

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
~~~

Field phải là lượng tiêu thụ tăng thêm trong mỗi point. Nếu nguồn ghi cumulative register, tổng các lần đọc sẽ đếm lặp.

### 8.4. Count cho event rate theo bucket

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "api_events" and
        r._field == "event_marker"
    )
    |> aggregateWindow(every: 5m, fn: count, createEmpty: true)
~~~

Mỗi bucket trả số records phù hợp. Nếu một event được biểu diễn bằng nhiều fields, hãy lọc một field marker hoặc measurement chuyên biệt để không đếm cùng event nhiều lần.

### 8.5. Last cho trạng thái cuối cửa sổ

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_state" and
        r._field == "state_code"
    )
    |> aggregateWindow(every: 5m, fn: last, createEmpty: true)
~~~

last trả record cuối cùng có dữ liệu trong từng cửa sổ. Với selector, cửa sổ rỗng bị loại theo thiết kế dù createEmpty: true; không hiểu tùy chọn này là bắt buộc sinh một hàng null cho mỗi cửa sổ.

### 8.6. Percentile với hàm tùy chỉnh

Một số hàm như quantile() cần tham số riêng. Khi đó truyền một anonymous function nhận column và tables:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "api_requests" and
        r._field == "latency_ms"
    )
    |> aggregateWindow(
        every: 5m,
        column: "_value",
        fn: (column, tables=<-) =>
            tables |> quantile(q: 0.95, column: column),
        createEmpty: false
    )
~~~

Truy vấn tính p95 latency riêng cho từng cửa sổ 5 phút. Không phải mọi function có tham số bắt buộc đều có thể truyền trực tiếp bằng tên hàm; dùng anonymous function để cung cấp các tham số còn thiếu theo chữ ký hàm.

## 9. Cửa sổ rỗng: createEmpty và fill() không giống nhau

### 9.1. createEmpty mặc định là true

createEmpty quyết định aggregateWindow() có tạo các empty tables cho cửa sổ không có dữ liệu hay không. Mặc định là true.

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: true
    )
~~~

Với aggregate functions, các cửa sổ trống có thể được giữ dưới dạng empty tables. Với selector functions như last, các empty tables bị loại theo thiết kế; không có record để selector trả về.

Nếu không cần giữ empty tables, đặt:

~~~flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

Điều này thường phù hợp cho chart chỉ cần các bucket có dữ liệu và giúp tránh mang theo các table rỗng trong pipeline.

### 9.2. fill() chỉ thay null trong các hàng đã tồn tại

~~~flux
data
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: true)
    |> fill(value: 0.0)
~~~

fill() thay giá trị null trong cột được chọn (mặc định _value) bằng giá trị chỉ định. fill(usePrevious: true) thay null bằng giá trị non-null trước đó trong cùng table.

Nhưng fill() **không tạo ra các cửa sổ thời gian còn thiếu**. Nếu một phút không có row/window trong stream, fill không tự phát minh ra row cho phút đó. Việc tạo dữ liệu cho các khoảng trống thực sự cần một bước window/interpolation riêng và phải có chính sách nghiệp vụ rõ ràng.

### 9.3. Không mặc định bucket trống bằng 0

Một bucket trống có thể có nghĩa:
- Thiết bị mất kết nối.
- Không có event nào xảy ra.
- Collector bị lỗi.
- Dữ liệu chưa đến.
- Bộ lọc đã loại hết records.

Các ý nghĩa này khác nhau. Với event count, 0 có thể hợp lý nếu đã chứng minh nguồn hoạt động và không phát event. Với nhiệt độ, 0 có thể là một giá trị đo sai nghĩa. Với năng lượng, không có record không tự động chứng minh tiêu thụ bằng 0.

Dùng fill(value: 0.0) hoặc fill(usePrevious: true) chỉ khi quy tắc dữ liệu xác nhận cách diễn giải đó.

## 10. Lựa chọn khoảng tổng hợp cho từng tình huống

### 10.1. Sensor gửi mỗi 10 giây

Giả định cảm biến nhiệt độ có sáu mẫu mỗi phút. Dashboard vận hành cần xu hướng 24 giờ:

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
~~~

Nếu cảnh báo cần phát hiện nhiệt độ vượt ngưỡng trong vài chục giây, dùng max với bucket nhỏ hơn hoặc truy vấn raw; mean một phút có thể làm dịu spike.

### 10.2. CPU host fleet

Dashboard 7 ngày cần vừa thấy mức CPU trung bình vừa thấy peak:

~~~flux
base =
    from(bucket: "system_metrics")
        |> range(start: -7d)
        |> filter(fn: (r) =>
            r._measurement == "cpu" and
            r._field == "usage_system"
        )

base
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
    |> yield(name: "mean_5m")

base
    |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
    |> yield(name: "max_5m")
~~~

Hai output có cùng khoảng 5 phút nhưng trả lời hai câu hỏi khác nhau. Giữ tag host trong group key để mỗi host có chuỗi riêng.

### 10.3. API latency và p95

~~~flux
from(bucket: "api_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "http_request" and
        r._field == "duration_ms"
    )
    |> aggregateWindow(
        every: 5m,
        fn: (column, tables=<-) =>
            tables |> quantile(q: 0.95, column: column),
        createEmpty: false
    )
~~~

Nếu lưu lượng thấp, p95 trong bucket 5 phút có thể chỉ dựa trên ít request và dao động mạnh. Có thể tăng bucket lên 15 phút, hoặc hiển thị count song song để người đọc biết cỡ mẫu.

### 10.4. Năng lượng theo giờ địa phương

~~~flux
import "timezone"

from(bucket: "plant_metrics")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "energy_meter" and
        r._field == "energy_delta_kwh"
    )
    |> aggregateWindow(
        every: 1h,
        fn: sum,
        location: timezone.location(name: "Asia/Ho_Chi_Minh"),
        createEmpty: false
    )
~~~

Mỗi điểm đầu ra là tổng các mức tiêu thụ tăng thêm trong một giờ theo timezone đã chọn. Kiểm tra timezone của báo cáo và cách hệ thống nguồn ghi timestamp; không cộng một lần nữa các register đã là tổng lũy kế.

## 11. Lựa chọn khoảng tổng hợp cho dashboard và tác vụ downsampling

### 11.1. Dùng nhiều độ phân giải cho nhiều mục tiêu

| Lớp dữ liệu | Khoảng giữ độ phân giải | Ví dụ sử dụng |
| --- | --- | --- |
| Raw | 1–10 giây | Điều tra sự cố ngắn, xem spike |
| Operational | 1 phút | Dashboard vài giờ đến một ngày |
| Trend | 5–15 phút | Dashboard tuần/tháng |
| Report | 1 giờ hoặc 1 ngày | Báo cáo ca, ngày, tháng |

Các khoảng trên là ví dụ thiết kế. Việc tạo bucket hoặc task downsampling lưu dữ liệu tổng hợp là một chủ đề quản trị riêng; ở đây aggregateWindow() chỉ mô tả phép biến đổi trong query pipeline.

### 11.2. Không dùng một every cho mọi màn hình

- Màn hình troubleshooting cần chi tiết raw hoặc 10–30 giây.
- Dashboard theo ca có thể dùng 1–5 phút.
- Báo cáo tháng có thể dùng 1 giờ hoặc 1 ngày.
- Cảnh báo ngưỡng nhanh không nên chỉ dựa trên bucket lớn.

Nếu query raw 30 ngày cho hàng nghìn series, kết quả có thể lớn. Nhưng tăng every quá mức cũng có thể làm mất sự kiện ngắn. Chọn khoảng phù hợp với cả thời gian hiển thị lẫn mục tiêu phát hiện.

### 11.3. Khoảng tổng hợp và độ trễ

Với every: 5m, cửa sổ chỉ có thể hoàn tất sau khi hết khoảng 5 phút nếu người dùng chờ giá trị cuối cùng. Query realtime có thể trả bucket hiện tại chưa đủ dữ liệu; giá trị mean/sum sẽ thay đổi khi point mới tới.

Nếu dashboard yêu cầu cập nhật mỗi 10 giây, bucket 5 phút không phải lúc nào cũng phù hợp. Có thể dùng một truy vấn live bucket ngắn và truy vấn trend bucket dài cho hai panel riêng.

## 12. Kiểm tra kết quả và tối ưu pipeline

### 12.1. Luôn lọc sớm

~~~flux
from(bucket: "plant_metrics")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Lọc time range, measurement, field và tag cần thiết trước khi tổng hợp để giảm lượng dữ liệu pipeline phải xử lý. Tránh tính mọi field rồi mới loại phần lớn kết quả ở cuối.

### 12.2. Giữ group key vừa đủ

Mỗi tag trong group key có thể tạo thêm một chuỗi output. Giữ device nếu dashboard cần mỗi thiết bị một đường; bỏ device nếu mục tiêu là tổng hợp theo site. Không group theo tag ID duy nhất cho mỗi event nếu không cần kết quả event-level.

### 12.3. Kiểm tra đầu ra

Dùng yield() để đặt tên rõ các phép tổng hợp:

~~~flux
data
    |> aggregateWindow(every: 5m, fn: mean)
    |> yield(name: "mean_5m")
~~~

Nếu cùng một query có nhiều nhánh tổng hợp, yield(name:) giúp phân biệt bảng kết quả. Kiểm tra:
- _time đang đại diện start hay stop của window.
- Tag nào còn trong group key.
- Mỗi window có đủ số mẫu không.
- Có bucket trống hoặc null không.
- Hàm có đang tính đúng field và đúng kiểu số không.

### 12.4. Khi kết quả khác kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không có kết quả | range thiếu _start/_stop, filter quá chặt, bucket rỗng | Kiểm tra range() và query raw |
| Mỗi thiết bị không còn chuỗi riêng | group() đã gộp tag device | Kiểm tra group key |
| _time lệch 5 phút | Mặc định timeSrc là _stop | Chọn _start nếu cần nhãn đầu cửa sổ |
| Mất các cửa sổ rỗng | createEmpty:false hoặc selector bỏ empty tables | Kiểm tra function và createEmpty |
| fill() không tạo phút bị thiếu | fill chỉ thay null trong hàng tồn tại | Dùng bước tạo/interpolate windows nếu thật sự cần |
| Trung bình che spike | Bucket quá dài hoặc dùng mean | So sánh mean với max/raw |
| Tổng tăng quá lớn | Sum field counter tuyệt đối | Chuyển counter thành delta/rate trước |
| p95 dao động mạnh | Quá ít mẫu trong mỗi bucket | Xem count hoặc tăng every |
| Tuần bắt đầu sai ngày | Mặc định tuần neo vào thứ Năm epoch | Dùng offset và timezone phù hợp |
| Tháng có ranh giới sai | Coi tháng là 30 ngày cố định | Dùng 1mo và location theo lịch |

## 13. Bài thực hành có đáp án

**Bài 1 — Chọn every.** Sensor gửi một mẫu mỗi 10 giây. Muốn trung bình mỗi phút thì chọn every bao nhiêu?

**Đáp án:** every: 1m. Khi dữ liệu đều, một bucket có khoảng sáu mẫu. Nếu collector mất mẫu, số record thực tế có thể ít hơn.

**Bài 2 — Phân biệt every và period.** every: 5m, period: 15m tạo kiểu cửa sổ nào?

**Đáp án:** Cửa sổ dài 15 phút, bắt đầu mỗi 5 phút; các cửa sổ chồng lấn 10 phút. Một point có thể tham gia nhiều cửa sổ.

**Bài 3 — Giờ sản xuất bắt đầu lúc 06:15.** Cần dịch cửa sổ một giờ theo mốc này, tham số nào cần xem xét?

**Đáp án:** offset: 15m trong aggregateWindow() để dịch ranh giới window. Kiểm tra cả timezone và mốc start/stop trong kết quả.

**Bài 4 — Báo cáo tuần bắt đầu thứ Hai.** Vì sao every: 1w mặc định có thể không đúng lịch?

**Đáp án:** Flux neo tuần vào Unix epoch là thứ Năm. Dùng offset: -3d để bắt đầu tuần vào thứ Hai UTC; nếu theo giờ địa phương, chọn location phù hợp.

**Bài 5 — Cửa sổ không có event.** createEmpty: true có luôn tạo hàng _value = 0 không?

**Đáp án:** Không. Với aggregate functions, hàm giữ empty tables; selector functions bỏ empty tables. fill() chỉ thay null trong hàng tồn tại và không tự tạo các cửa sổ thời gian bị thiếu.

**Bài 6 — Chọn hàm cho CPU.** Dashboard cần cả CPU điển hình và CPU peak trong mỗi 5 phút. Nên dùng gì?

**Đáp án:** Chạy hai nhánh aggregateWindow() cùng every: 5m, một nhánh fn: mean, một nhánh fn: max. Mean mô tả mức điển hình, max giữ spike.

**Bài 7 — Đếm request.** Mỗi request được ghi thành một record. Muốn đếm số request mỗi 1 phút, dùng hàm nào?

**Đáp án:** fn: count với every: 1m, sau khi filter đúng measurement/field để mỗi request chỉ được đếm một lần.

**Bài 8 — Counter điện năng.** Field là số đọc đồng hồ tích lũy, ví dụ 100.2, 100.7, 101.0 kWh. Có nên dùng fn: sum trực tiếp không?

**Đáp án:** Không. Đây là register tuyệt đối; sum sẽ cộng lặp các lần đọc. Cần chuyển thành delta giữa các lần đọc rồi mới sum theo window.

**Bài 9 — Kết quả mang timestamp cuối cửa sổ.** Muốn gắn aggregate với đầu cửa sổ, thay đổi gì?

**Đáp án:** Đặt timeSrc: "_start" và giữ timeDst: "_time". Mặc định timeSrc là _stop.

## 14. Checklist chọn khoảng tổng hợp trước khi đưa vào dashboard

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Sampling | Nguồn gửi mỗi bao lâu và có đều không? | Biết số mẫu dự kiến trong mỗi bucket |
| Business question | Cần average, peak, total, count hay last? | Hàm đúng semantics field |
| every | Khoảng cách giữa các cửa sổ phù hợp độ phân giải? | Không quá thô hoặc quá chi tiết |
| period | Cửa sổ có cần chồng lấn hoặc có khoảng trống? | Mọi overlap/gap đều có chủ đích |
| offset | Cần căn theo ca, giờ hoặc ngày nào? | Ranh giới window đúng nghiệp vụ |
| location | Báo cáo theo timezone nào? | Ngày/tuần/tháng đúng lịch |
| group key | Kết quả tách theo tag nào? | Không gộp nhầm device/service |
| createEmpty | Có cần giữ empty tables không? | Đã hiểu khác biệt aggregate/selector |
| fill | Null hay thiếu hẳn window? | Không dùng fill để giả lập dữ liệu chưa tồn tại |
| timestamp | _time gắn start hay stop? | Dashboard hiển thị đúng ranh giới |
| version | Đang dùng Flux trên OSS 2.x? | Không gọi Flux native trên InfluxDB 3 Core |
| validation | Đã so raw với aggregate? | Giá trị và số mẫu hợp lý |

## 15. Tài liệu chính thức để tra cứu

1. [InfluxDB OSS 2.x — aggregateWindow() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — tham số every, period, offset, fn, location, timeSrc, timeDst và createEmpty.
2. [Flux — aggregateWindow() function](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — chữ ký hàm, ví dụ aggregate/selector và custom function.
3. [InfluxDB OSS 2.x — Window and aggregate data](https://docs.influxdata.com/influxdb/v2/query-data/flux/window-aggregate/) — windowing, group key và downsampling.
4. [Flux — window() function](https://docs.influxdata.com/flux/v0/stdlib/universe/window/) — every, period, offset, location và tuần neo theo Unix epoch.
5. [Flux — fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/) — thay null trong các hàng hiện có.
6. [InfluxDB OSS 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — phân biệt null với cửa sổ thời gian rỗng.
7. [InfluxDB OSS 2.x — Process data](https://docs.influxdata.com/influxdb/v2/get-started/process/) — downsampling và chọn độ phân giải dữ liệu.
8. [Flux — count() function](https://docs.influxdata.com/flux/v0/stdlib/universe/count/) — đếm records và giữ empty tables.

> **Nguyên tắc chọn khoảng:** every quyết định nhịp cửa sổ; period quyết định độ dài cửa sổ; offset và location căn ranh giới; fn quyết định ý nghĩa thống kê; group key quyết định chuỗi nào được tính cùng nhau. Luôn đối chiếu aggregate với dữ liệu raw và kiểm tra timestamp đầu ra trước khi dùng trong dashboard hoặc báo cáo.
