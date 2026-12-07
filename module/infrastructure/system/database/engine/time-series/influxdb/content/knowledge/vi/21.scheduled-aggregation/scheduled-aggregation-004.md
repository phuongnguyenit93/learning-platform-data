# Đọc dữ liệu nguồn, aggregateWindow() và ghi bằng to()

> **Chương:** Tổng hợp định kỳ  
> **Phạm vi:** Xây dựng một InfluxDB task trên InfluxDB OSS 2.x hoặc InfluxDB Cloud (TSM): đọc dữ liệu nguồn bằng Flux, giới hạn time range, lọc series, tổng hợp theo cửa sổ bằng aggregateWindow(), rồi ghi kết quả vào bucket đích bằng to(). Bài cũng giải thích lịch chạy, dữ liệu đến trễ, schema đầu ra và cách kiểm tra từng lần chạy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt lịch chạy task với độ dài cửa sổ tổng hợp.
2. Tạo task Flux có tên, lịch every hoặc cron và offset phù hợp.
3. Dùng from(), range() và filter() để đọc đúng nguồn và đúng khoảng thời gian.
4. Dùng aggregateWindow() để downsample dữ liệu theo phút, giờ hoặc ngày.
5. Kiểm soát group key, tags, field và timestamp đầu ra sau khi aggregate.
6. Dùng to() ghi kết quả theo schema InfluxDB 2.x vào bucket đích.
7. Xử lý dữ liệu đến trễ, task chạy muộn, task lỗi và chạy bù.
8. Thiết kế output có tính lặp an toàn khi task retry hoặc xử lý lại một khoảng thời gian.
9. Theo dõi lịch sử, log và trạng thái từng task run.
10. Phân biệt Flux tasks của InfluxDB 2.x với Continuous Queries của InfluxDB 1.x và Processing Engine của InfluxDB 3.

## 2. Tổng quan luồng tổng hợp định kỳ

Một InfluxDB task là một Flux script được InfluxDB task engine lập lịch chạy. Script đọc một stream dữ liệu, biến đổi stream rồi ghi kết quả về InfluxDB hoặc thực hiện hành động khác.

Một downsampling task thường có bốn phần:

1. **Task options:** tên task, lịch chạy và độ trễ thực thi.
2. **Data source:** bucket nguồn và time range cần đọc.
3. **Transformation:** lọc measurement/field/tag và tổng hợp theo time windows.
4. **Destination:** bucket/measurement nhận dữ liệu đã tổng hợp.

~~~mermaid
flowchart LR
    A["Task scheduler"] --> B["from(source bucket)"]
    B --> C["range + filter"]
    C --> D["aggregateWindow"]
    D --> E["to(destination bucket)"]
    E --> F["Task run logs"]
~~~

Ví dụ: cảm biến ghi nhiệt độ mỗi giây vào bucket raw. Task chạy mỗi giờ, đọc đúng một giờ dữ liệu và ghi trung bình theo từng cửa sổ 5 phút vào bucket rollup. Một giờ nguồn tạo tối đa 12 điểm tổng hợp cho mỗi series có dữ liệu.

## 3. Phạm vi sản phẩm và phiên bản

Ví dụ Flux task, aggregateWindow() và to() trong bài này dành cho **InfluxDB OSS 2.x và InfluxDB Cloud (TSM)**, nơi task engine lập lịch Flux scripts và to() ghi vào bucket theo mô hình tổ chức/bucket của InfluxDB 2.x.

| Thế hệ | Cơ chế xử lý định kỳ | Ghi kết quả |
|---|---|---|
| InfluxDB 1.x | Continuous Queries (CQ) cho tổng hợp định kỳ; Flux query ở một số phiên bản không đồng nghĩa có task scheduler của v2 | InfluxQL INTO hoặc công cụ/ứng dụng phù hợp với phiên bản |
| InfluxDB OSS 2.x | InfluxDB Tasks chạy Flux scripts theo every/cron | Flux to() ghi bucket InfluxDB 2.x |
| InfluxDB Cloud (TSM) | Tasks chạy Flux scripts theo every/cron | Flux to() ghi bucket Cloud |
| InfluxDB 3 Core/Enterprise | Processing Engine chạy Python plugins qua write, scheduled, HTTP hoặc các trigger được hỗ trợ | Plugin dùng API/client phù hợp để ghi dữ liệu; không dùng Flux task script như ví dụ v2 |

Tài liệu Flux mô tả to() ghi vào bucket InfluxDB Cloud hoặc 2.x. InfluxDB 3 có Processing Engine nhúng Python và trigger theo lịch riêng. Không sao chép nguyên cú pháp option task + aggregateWindow() + to() sang InfluxDB 3 và giả định đó là cơ chế scheduler của v3.

Các ví dụ dưới đây dùng Flux của InfluxDB 2.x. Kiểm tra phiên bản server và Flux đi kèm trước khi dùng function mới hoặc cú pháp chưa có trong bản đang chạy.

## 4. Task schedule: every, cron và offset

### 4.1. Khai báo task options

Một task cần tên và ít nhất một trong hai cách đặt lịch:

- every: khoảng thời gian giữa các lần chạy.
- cron: biểu thức cron xác định thời điểm chạy theo system time.

every và cron loại trừ lẫn nhau; chỉ dùng một trong hai. offset là tùy chọn, dùng để trì hoãn lần chạy.

~~~flux
option task = {
    name: "factory-temperature-5m",
    every: 1h,
    offset: 5m,
}
~~~

Task có tên factory-temperature-5m, được lên lịch mỗi giờ và bắt đầu chạy trễ 5 phút để chờ dữ liệu đến muộn. Tên task nên mô tả nguồn hoặc mục tiêu và tần suất để người vận hành dễ tìm.

### 4.2. every là lịch chạy, không phải độ phân giải aggregate

Hai tham số sau có ý nghĩa khác nhau:

| Tham số | Ví dụ | Ý nghĩa |
|---|---|---|
| task.every | 1h | Task được lên lịch chạy mỗi giờ |
| aggregateWindow(every:) | 5m | Mỗi lần chạy, dữ liệu được chia thành cửa sổ 5 phút |

Với task chạy mỗi giờ và aggregateWindow 5 phút, một giờ dữ liệu tạo tối đa 12 cửa sổ cho mỗi series. Nếu đổi task.every thành 10 phút nhưng giữ aggregateWindow 5 phút, task chạy thường xuyên hơn và mỗi lần chỉ đọc khoảng 10 phút nếu script dùng range(start: -task.every).

Không đặt task.every bằng aggregateWindow.every theo thói quen; hãy chọn riêng dựa trên độ trễ chấp nhận được, chi phí chạy và độ phân giải mà consumer cần.

### 4.3. Căn chỉnh lịch every

every là duration. Thời điểm chạy đầu tiên phụ thuộc thời điểm task được lưu và cách InfluxDB căn lịch. Ví dụ task được lưu lúc 14:30 với every 1h có thể chạy lần đầu lúc 15:00 rồi tiếp tục mỗi giờ.

Nếu cần lịch theo giờ cố định, cron có thể dễ diễn đạt hơn:

~~~flux
option task = {
    name: "factory-daily-rollup",
    cron: "5 0 * * *",
}
~~~

Ví dụ cron năm trường này chạy lúc 00:05 theo system time. Cron của Flux task InfluxDB 2.x không phải cú pháp cron sáu trường của Processing Engine InfluxDB 3.

### 4.4. offset trì hoãn task để chờ dữ liệu đến trễ

offset trì hoãn thực thi nhưng giữ nguyên time range của task. Ví dụ:

~~~flux
option task = {
    name: "hourly-late-data-safe",
    every: 1h,
    offset: 5m,
}
~~~

Task được lên lịch theo giờ nhưng bắt đầu sau giờ 5 phút. Nếu script dùng range(start: -task.every), khoảng truy vấn vẫn là giờ lịch ban đầu. offset không biến nó thành một cửa sổ mới lệch 5 phút.

Chọn offset theo độ trễ ingest thực tế:

- Nếu thiết bị thường gửi muộn dưới 2 phút, offset 5 phút có thể đủ.
- Nếu gateway có thể mất kết nối 20 phút rồi gửi bù, offset 5 phút không đủ để bắt mọi điểm đến muộn.
- Nếu dữ liệu có thể đến muộn nhiều giờ hoặc nhiều ngày, cần chiến lược replay/lookback hoặc catch-up riêng.

offset không bảo đảm dữ liệu sẽ đến đủ; nó chỉ trì hoãn lần chạy theo khoảng đã chọn.

### 4.5. Task scheduler không bảo đảm chạy đúng giây đã đặt

InfluxDB có thể đưa các lần chạy vào queue khi hệ thống bận. Thời điểm scheduledFor và startedAt có thể khác nhau. Task run history/logs giúp phân biệt:

- Thời điểm dự kiến chạy.
- Thời điểm thực tế bắt đầu.
- Thời điểm kết thúc.
- Exit status và log lỗi.

Không dùng task schedule như cơ chế real-time hard deadline. Nếu downstream cần SLA chặt, phải giám sát độ trễ và có cơ chế cảnh báo/replay phù hợp.

## 5. Đọc dữ liệu nguồn bằng from()

from() chọn bucket nguồn:

~~~flux
from(bucket: "factory-raw")
~~~

Bucket nguồn thường chứa dữ liệu chi tiết do Telegraf, ứng dụng hoặc gateway ghi vào. Trước khi viết task, xác nhận:

- Bucket đúng organization.
- Measurement cần đọc.
- Field cần aggregate.
- Tags dùng để phân nhóm kết quả.
- Retention của bucket nguồn đủ dài để task đọc và xử lý trước khi dữ liệu bị xóa.

Không dùng bucket rollup làm nguồn cho task raw-to-rollup nếu mục tiêu là tổng hợp từ dữ liệu gốc; điều đó có thể gây tổng hợp lặp hoặc mất độ phân giải.

## 6. Giới hạn khoảng dữ liệu bằng range()

### 6.1. Dùng task.every để đọc đúng một khoảng lịch

Mẫu cơ bản trong tài liệu InfluxDB:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
~~~

task.every là duration đã khai báo trong task options. Với every 1h, range(start: -task.every) tương đương khoảng một giờ gần nhất tính theo thời điểm lịch của task. Cách viết này giúp tái sử dụng script khi thay đổi chu kỳ chạy.

range() bổ sung _start và _stop cho dữ liệu; aggregateWindow() cần hai cột này để xác định biên time windows. Vì vậy không bỏ range() trước aggregateWindow().

### 6.2. start inclusive, stop exclusive

range(start:, stop:) lấy dữ liệu từ start (bao gồm) đến stop (không bao gồm). Hai task liền kề đọc các khoảng thời gian liên tiếp có thể tránh đếm lại điểm ở biên nếu dùng cùng quy ước và cửa sổ được căn chỉnh đúng.

Khi cần khoảng tuyệt đối:

~~~flux
from(bucket: "factory-raw")
    |> range(
        start: 2026-12-01T10:00:00Z,
        stop: 2026-12-01T11:00:00Z,
    )
~~~

Khoảng tuyệt đối hữu ích cho backfill, kiểm tra một run cụ thể hoặc tái lập kết quả.

### 6.3. Task dùng cron không có task.every

task.every chỉ có khi task khai báo every. Nếu task khai báo cron, đừng viết range(start: -task.every) vì không có chu kỳ every để tham chiếu. Dùng time range cố định phù hợp, hoặc dùng tasks.lastSuccess() để lấy mốc xử lý theo lần chạy thành công trước đó.

## 7. Lọc dữ liệu trước khi aggregate

Đặt filter() ngay sau range() để chỉ đưa dữ liệu cần thiết vào các bước tiếp theo:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
~~~

Ví dụ trên chỉ lấy field temperature_c của measurement factory_sensor tại site hcm. Nếu không filter field, mỗi field có thể trở thành một bảng/series riêng và aggregate mean có thể chạy trên những loại dữ liệu không cùng ý nghĩa.

Lọc theo tag như site, device, host giúp giới hạn series. Chọn đúng các tag cần thiết cho output; tránh đưa tag có cardinality rất cao vào kết quả nếu consumer không cần phân biệt theo chiều đó.

Nếu cần tổng hợp tất cả thiết bị theo site, giữ site trong group key nhưng loại device khỏi group key trước aggregate một cách có chủ đích. Không bỏ tag khỏi group key nếu cần kết quả riêng cho từng thiết bị.

## 8. aggregateWindow(): tổng hợp theo time windows

aggregateWindow() downsample dữ liệu bằng cách chia time range thành các cửa sổ và áp dụng aggregate hoặc selector cho mỗi cửa sổ.

Ví dụ:

~~~flux
from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(every: 5m, fn: mean)
~~~

Với every 5m, mỗi series có một kết quả trung bình cho mỗi cửa sổ 5 phút có dữ liệu, theo cấu hình createEmpty và function được chọn.

### 8.1. every và period

- every: khoảng cách giữa điểm bắt đầu của các windows.
- period: độ dài của từng window; mặc định bằng every.

Khi period bằng every, windows liền nhau. Nếu period lớn hơn every, windows chồng lấn. Nếu period nhỏ hơn every, có khoảng thời gian không thuộc window nào.

Ví dụ:

| every | period | Kết quả |
|---|---|---|
| 5m | mặc định 5m | Các window liên tiếp, không chồng lấn |
| 5m | 10m | Mỗi window dài 10 phút, bắt đầu cách nhau 5 phút; overlap 5 phút |
| 10m | 5m | Window dài 5 phút, cách nhau 10 phút; có khoảng trống 5 phút |

Downsampling định kỳ thông thường dùng period mặc định bằng every để mỗi điểm nguồn thuộc một window, tránh tính lặp.

### 8.2. offset của aggregateWindow khác offset của task

Hai offset có tên giống nhau nhưng tác động khác nhau:

| Offset | Tác động |
|---|---|
| option task.offset | Trì hoãn thời điểm task bắt đầu chạy để chờ dữ liệu đến |
| aggregateWindow(offset:) | Dịch ranh giới của các time windows để căn theo mốc nghiệp vụ |

Ví dụ task offset 5m để chờ thiết bị gửi muộn; aggregateWindow offset -1m để căn ranh giới cửa sổ theo lịch nghiệp vụ. Không thay offset cửa sổ chỉ để trì hoãn task.

### 8.3. Chọn fn: aggregate hay selector

Các aggregate phổ biến:

| Function | Ý nghĩa |
|---|---|
| mean | Trung bình |
| sum | Tổng |
| min / max | Giá trị nhỏ nhất/lớn nhất |
| count | Số điểm |
| median | Trung vị |

Các selector phổ biến:

| Function | Ý nghĩa |
|---|---|
| first | Điểm đầu tiên theo thứ tự thời gian trong window |
| last | Điểm cuối cùng theo thứ tự thời gian trong window |
| max / min | Chọn record chứa giá trị cực đại/cực tiểu |

Chọn function theo câu hỏi nghiệp vụ. Trung bình nhiệt độ phù hợp với mean; trạng thái cuối cùng của thiết bị thường phù hợp last; số lượng sự kiện phù hợp count. Không dùng mean cho field trạng thái dạng chuỗi hoặc boolean.

### 8.4. createEmpty và dữ liệu thiếu

createEmpty mặc định là true. Khi bật:

- Aggregate functions có thể trả các bảng rỗng cho windows không có dữ liệu.
- Selector functions được thiết kế để loại các bảng rỗng.

Trong tác vụ downsample thường chỉ cần ghi những windows thực sự có dữ liệu, có thể chọn createEmpty: false:

~~~flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
)
~~~

Empty window không đồng nghĩa giá trị bằng 0. Nếu cảm biến không gửi dữ liệu trong 5 phút, không tự ghi mean=0 trừ khi nghiệp vụ định nghĩa rõ missing data là zero. Ghi số 0 có thể biến mất kết nối cảm biến thành một phép đo hợp lệ.

### 8.5. timeSrc và timeDst: timestamp của kết quả

aggregateWindow() bỏ _time cũ khỏi output và tạo timestamp cho giá trị aggregate:

- timeSrc: cột dùng làm nguồn timestamp; mặc định _stop.
- timeDst: cột nhận timestamp; mặc định _time.

Với window 10:00–10:05, mặc định _time của aggregate là 10:05. Nếu dashboard cần gắn giá trị vào thời điểm bắt đầu window, có thể dùng timeSrc: "_start".

~~~flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    createEmpty: false,
    timeSrc: "_start",
    timeDst: "_time",
)
~~~

Chọn một quy ước timestamp và giữ nhất quán trong bucket rollup. Nếu đổi từ _stop sang _start giữa các phiên bản task, các điểm tổng hợp có thể xuất hiện ở timestamp khác nhau.

### 8.6. Group key và các cột còn lại

aggregateWindow() giữ các cột thuộc group key và cột được aggregate; các cột khác bị loại khỏi output. _time thường không nằm trong group key vì nó phải được thay bằng timestamp của window.

Các tag như site và device thường là dimensions cần giữ để có kết quả riêng theo thiết bị. Nếu đã dùng group() trước đó, kiểm tra group key còn chứa những cột nào. Bỏ device khỏi group key sẽ gộp các thiết bị; giữ device sẽ tạo kết quả riêng cho từng thiết bị.

Không đưa _time vào group key trước aggregateWindow(). Tài liệu Flux nêu rõ aggregateWindow() được thiết kế để dùng khi timeColumn (mặc định _time) không nằm trong group key; nếu nằm trong group key, kết quả thường không hữu ích.

### 8.7. Cửa sổ theo tuần và lịch

Flux hỗ trợ duration lịch như 1mo và 1y. Khi dùng every: 1w, mặc định tuần bắt đầu từ thứ Năm vì Unix epoch 1970-01-01 là thứ Năm. Nếu cần tuần bắt đầu thứ Hai theo UTC, dùng offset: -3d:

~~~flux
|> aggregateWindow(
    every: 1w,
    offset: -3d,
    fn: mean,
    createEmpty: false,
)
~~~

Với cửa sổ theo ngày/tháng địa phương, khai báo location/timezone phù hợp. Ngày chuyển DST có thể dài 23 hoặc 25 giờ; không giả định mọi ngày lịch luôn bằng đúng 24 giờ.

## 9. Ghi kết quả bằng to()

to() ghi stream Flux vào bucket InfluxDB Cloud hoặc InfluxDB 2.x. Nó không cần import package riêng.

### 9.1. Cấu trúc tối thiểu

Mỗi record đưa vào to() phải có ít nhất:

| Cột | Ý nghĩa |
|---|---|
| _time | Timestamp của aggregate |
| _measurement | Measurement đích |
| _field | Tên field |
| _value | Giá trị field |

Các cột khác được ghi thành tags theo quy tắc của to(). Mặc định, các cột kiểu string được dùng làm tag columns (trừ các cột value và cột được fieldFn xử lý). Có thể chỉ định tagColumns để xác định rõ tag set.

Ví dụ:

~~~flux
|> to(
    bucket: "factory-rollup",
    org: "plant",
    tagColumns: ["site", "device"],
)
~~~

Trong ví dụ, site và device được ghi thành tags. _measurement, _field, _time và _value giữ vai trò cấu trúc chuẩn của point.

### 9.2. Vì sao cần kiểm soát tagColumns?

Nếu để mặc định, mọi cột string phù hợp có thể trở thành tag. Một cột mô tả như firmware_version, status_text hoặc message có thể vô tình tạo nhiều series nếu có quá nhiều giá trị khác nhau.

Hãy quyết định rõ:

- Tag: dimensions dùng để lọc/nhóm như site, device, host, region.
- Field: giá trị đo hoặc trạng thái cần phân tích như mean_temperature, count, status code.
- Measurement: nhóm dữ liệu như factory_sensor.
- Timestamp: thời điểm đại diện cho cửa sổ tổng hợp.

Không đưa timestamp, run ID hoặc giá trị biến thiên theo từng lần chạy thành tag chỉ để phân biệt lần chạy. Điều đó làm cardinality tăng và khiến cùng một cửa sổ không còn ghi vào cùng series.

### 9.3. bucket, bucketID, org, orgID và host

to() hỗ trợ:

- bucket hoặc bucketID: chọn một trong hai, không dùng đồng thời.
- org hoặc orgID: chọn một trong hai.
- host: URL của InfluxDB đích.
- token: API token khi ghi sang remote host hoặc organization khác.
- timeColumn và measurementColumn: đổi tên cột thời gian/measurement nếu schema đầu vào khác chuẩn.
- fieldFn: ánh xạ record thành field key/value khi cấu trúc đầu vào không ở dạng _field/_value.
- tagColumns: chỉ định rõ các cột cần ghi thành tags.

Khi task ghi vào bucket cùng instance và cùng tổ chức, thường chỉ cần bucket; org có thể được chỉ định rõ để dễ đọc. Khi ghi sang instance từ xa, cần host và token phù hợp. Không hard-code token bí mật trong script được chia sẻ hoặc export.

### 9.4. Dòng có _time null bị loại

to() bỏ qua rows có _time là null và không ghi chúng. Nếu số điểm ghi thấp hơn số cửa sổ dự kiến:

- Kiểm tra output _time sau aggregateWindow().
- Kiểm tra timeSrc/timeDst.
- Kiểm tra function tùy biến có tạo null timestamp hay không.
- Kiểm tra createEmpty và selector semantics.

Không giả định to() sẽ tự tạo timestamp nếu đầu vào thiếu _time.

## 10. Task hoàn chỉnh: trung bình nhiệt độ mỗi 5 phút

Giả sử:

- Bucket nguồn: factory-raw.
- Measurement: factory_sensor.
- Field: temperature_c.
- Tags: site và device.
- Bucket đích: factory-rollup.
- Task chạy mỗi giờ, chờ 5 phút cho dữ liệu đến trễ.
- Mỗi task run đọc một giờ và tạo kết quả trung bình cho từng cửa sổ 5 phút.

~~~flux
option task = {
    name: "factory-temperature-5m",
    every: 1h,
    offset: 5m,
}

from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_stop",
        timeDst: "_time",
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

### 10.1. Task làm gì trong mỗi lần chạy?

1. Task scheduler chọn một giờ chạy và trì hoãn thực thi 5 phút.
2. range(start: -task.every) đọc khoảng một giờ của lịch task.
3. filter() chỉ giữ measurement factory_sensor và field temperature_c.
4. aggregateWindow() chia dữ liệu thành các windows 5 phút và tính mean.
5. timeSrc _stop gắn timestamp kết quả vào thời điểm kết thúc mỗi window.
6. to() ghi measurement/field/time/value cùng tags site/device vào factory-rollup.

Nếu một series có dữ liệu trong toàn bộ giờ, output dự kiến tối đa 12 windows. Số thực tế có thể ít hơn khi có khoảng trống hoặc không có point; createEmpty:false không tạo bản ghi giả cho các windows trống.

### 10.2. Xác minh dữ liệu đầu ra

Sau khi task chạy thành công, query bucket đích:

~~~flux
from(bucket: "factory-rollup")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> filter(fn: (r) => r.site == "hcm")
    |> sort(columns: ["_time"])
~~~

Kiểm tra:

- _time có nằm ở cuối mỗi window như mong muốn không?
- site/device có còn là tags không?
- _field vẫn là temperature_c?
- Giá trị _value có đúng đơn vị và kiểu dữ liệu không?
- Bucket đích có nhận đúng số cửa sổ không?

### 10.3. Nếu muốn lưu sang measurement riêng

Bucket đích đã tách dữ liệu rollup khỏi raw. Nếu muốn measurement cũng khác, có thể đổi _measurement trước to() bằng một phép biến đổi Flux phù hợp, ví dụ set() với key _measurement. Hãy giữ nguyên field key và tags cần thiết, sau đó kiểm tra output schema thực tế.

## 11. Lặp an toàn, retry và dữ liệu đến trễ

### 11.1. Vì sao task có thể phải xử lý lại cùng một cửa sổ?

Task có thể chạy lại do:

- Lần chạy trước thất bại và được retry.
- Người vận hành yêu cầu chạy lại một khoảng.
- Task được thiết kế có overlap để nhận dữ liệu đến trễ.
- Task bị gián đoạn rồi cần xử lý bù.

Một task downsample nên tạo output có danh tính ổn định. Với InfluxDB 2.x, point được xác định bởi measurement, tag set và timestamp. Nếu task ghi lại cùng measurement/tag set/timestamp, field key trùng sẽ nhận giá trị mới; field set cũ và mới được hợp nhất.

Điều này giúp chạy lại aggregate cho cùng cửa sổ mà không nhất thiết tạo một point mới, miễn là output identity ổn định:

- Cùng measurement.
- Cùng tags.
- Cùng timestamp của window.
- Cùng field keys.

Không đưa thời điểm chạy task hoặc run ID vào tag set của aggregate point nếu muốn retry cập nhật đúng point cũ. Nếu thêm run ID làm tag, mỗi lần chạy tạo một series/point khác.

### 11.2. Reprocessing có thể cập nhật aggregate khi dữ liệu đến muộn

Ví dụ cửa sổ 10:00–10:05 ban đầu có 4 readings, mean là 28.5. Sau đó một gateway gửi bù reading thứ năm, mean đúng trở thành 28.8.

Nếu task chạy lại cùng window và ghi cùng measurement, tags, timestamp và field key, InfluxDB 2.x cập nhật giá trị field trùng. Đây là một cách triển khai correction cho rollup.

Tuy nhiên, ghi lại point không tự xóa các field cũ không xuất hiện trong lần ghi mới vì duplicate point merge field sets. Giữ schema output ổn định và tránh thay đổi field set tùy lần chạy.

### 11.3. offset chỉ xử lý độ trễ trong giới hạn

Nếu độ trễ dữ liệu tối đa thường là 3 phút, offset 5 phút có thể giúp task đợi ingest hoàn tất trước khi tổng hợp. Nếu một số gateway có thể offline 2 giờ rồi gửi bù, offset 5 phút không thể bảo đảm các windows cũ được tính lại.

Các chiến lược:

- Tăng offset khi latency ingest ổn định và có thể đo được.
- Dùng overlap/lookback để xử lý lại một khoảng gần đây.
- Dùng tasks.lastSuccess() để lấy mốc lần chạy thành công gần nhất và catch up sau khi task lỗi/gián đoạn.
- Có quy trình backfill riêng cho dữ liệu đến muộn ngoài lookback window.

### 11.4. Catch up bằng tasks.lastSuccess()

Flux cung cấp package tasks để lấy thời điểm task chạy thành công gần nhất. Ví dụ:

~~~flux
import "influxdata/influxdb/tasks"

option task = {
    name: "factory-temperature-catch-up",
    every: 10m,
    offset: 2m,
}

from(bucket: "factory-raw")
    |> range(start: tasks.lastSuccess(orTime: -task.every))
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

tasks.lastSuccess(orTime:) trả thời điểm lần chạy thành công gần nhất; nếu task chưa từng chạy thành công, dùng orTime làm mốc thay thế. Ví dụ trên fallback về -task.every cho lần đầu.

Function này được tài liệu Flux đánh dấu từ Flux 0.84.0+. Nó giúp tránh bỏ qua khoảng dữ liệu sau một lần task thất bại, nhưng cần kiểm tra Flux version đi kèm server và quan sát range thực tế sau khi triển khai. Nếu task ngừng lâu, khoảng từ last success có thể rất rộng; nên chia backfill thành các khoảng có giới hạn để không tạo query quá lớn.

### 11.5. Tránh bỏ sót khi task dùng cron

Task dùng cron không có task.every. Có thể dùng một khoảng cố định hoặc tasks.lastSuccess() với orTime là duration đã chọn, ví dụ:

~~~flux
import "influxdata/influxdb/tasks"

from(bucket: "factory-raw")
    |> range(start: tasks.lastSuccess(orTime: -1d))
~~~

Hãy xác định rõ cron chạy mỗi ngày, mỗi giờ hay theo lịch nghiệp vụ nào. Không dùng -task.every khi task chỉ khai báo cron.

## 12. Retention của bucket nguồn và bucket đích

Downsampling thường có mục tiêu giữ raw data ngắn hơn và rollup data lâu hơn:

| Bucket | Nội dung | Retention ví dụ |
|---|---|---:|
| factory-raw | Readings gốc mỗi giây | 7 ngày |
| factory-rollup | Mean mỗi 5 phút | 1 năm |

Bucket nguồn phải giữ dữ liệu đủ lâu để task chạy, retry và xử lý trễ trước khi retention xóa dữ liệu cũ. Nếu raw retention là 7 ngày, đừng thiết kế task chạy mỗi tuần rồi mới tổng hợp dữ liệu nguồn; task có thể bỏ lỡ dữ liệu đã hết hạn.

Bucket đích cần retention dài hơn theo mục đích báo cáo. Downsampling chỉ giảm độ phân giải, không tự đặt retention. Hãy cấu hình retention của bucket riêng theo yêu cầu lưu trữ.

## 13. Tạo và quản lý task

### 13.1. Lưu script vào file

Ví dụ lưu script hoàn chỉnh thành `factory-temperature-5m.flux`. Task script phải chứa task options, nguồn, biến đổi và đích.

### 13.2. Tạo task bằng CLI

~~~bash
influx task create --org plant -f ./factory-temperature-5m.flux
~~~

Lệnh yêu cầu CLI đã cấu hình host, organization và token phù hợp hoặc truyền thông tin xác thực theo hướng dẫn CLI. Tài khoản cần quyền tạo task và quyền đọc/ghi các bucket liên quan.

### 13.3. Xem danh sách task

~~~bash
influx task list
~~~

Lưu task ID để xem run history, log hoặc cập nhật trạng thái.

### 13.4. Tạm dừng task

~~~bash
influx task update -i <task-id> --status inactive
~~~

inactive hủy các scheduled runs và ngăn task được chạy thủ công theo API semantics được tài liệu hóa. Khi cần bật lại, dùng status active.

### 13.5. Xem lịch sử run

~~~bash
influx task run list --task-id=<task-id>
~~~

Có thể xem run history và log trong UI hoặc qua API /api/v2. Khi dùng API, task run history và logs giúp kiểm tra exit status, thời gian scheduledFor/startedAt và lý do thất bại.

### 13.6. Chạy thủ công và retry

Task có thể được chạy thủ công hoặc retry một run thất bại qua CLI/API phù hợp. Lưu ý manual run có thể chạy đồng thời với lịch đã lên; nếu cùng xử lý một khoảng thời gian, output phải có identity ổn định để tránh tạo nhiều series/points ngoài ý muốn.

Không xóa task chỉ để xử lý một lần chạy lỗi. Trước tiên xem logs, sửa nguyên nhân, rồi retry run hoặc cập nhật script theo quy trình quản trị.

## 14. Theo dõi run logs và độ trễ task

Mỗi lần task chạy tạo một run record. Logs liên quan có message, timestamp và exit status. Dùng:

- InfluxDB UI: Tasks → chọn task → View Task Runs → View Logs.
- CLI: influx task run list --task-id.
- API: GET /api/v2/tasks/{taskID}/runs và GET /api/v2/tasks/{taskID}/runs/{runID}/logs.

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| scheduledFor | Thời điểm task được lên lịch |
| startedAt | Thời điểm task thực sự bắt đầu |
| finishedAt | Thời điểm task kết thúc |
| status | Thành công hoặc thất bại |
| logs | Thông điệp của lần chạy |

Độ lệch startedAt - scheduledFor cho thấy task bị trễ trong queue. Nếu độ trễ tăng liên tục, kiểm tra số task, thời gian thực thi, query range, concurrency và tải server.

InfluxDB không bảo đảm task chạy chính xác vào thời điểm đã đặt. Trong thời gian bận, task được đưa vào queue và xử lý theo thứ tự submission. Khi task chạy muộn, time range được tính theo lịch của run chứ không tự trượt theo thời điểm thực tế bắt đầu.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Task chạy nhưng không có output | range sai, bucket nguồn rỗng, filter quá chặt | Query nguồn độc lập với cùng range và filter |
| Output thiếu một số tags | Tag không còn trong group key hoặc không được chọn trong tagColumns | Kiểm tra output table trước to(), khai báo tagColumns |
| Output có quá nhiều series | String columns không cần thiết bị ghi thành tags | Chỉ định tagColumns tường minh, loại run-specific tags |
| _time không như mong muốn | timeSrc/timeDst mặc định hoặc bị đổi | Kiểm tra _start/_stop và cấu hình timestamp |
| Một số windows không có điểm | createEmpty:false hoặc không có dữ liệu nguồn | Phân biệt missing data với giá trị zero |
| Task bỏ lỡ dữ liệu đến muộn | offset quá ngắn hoặc không replay windows cũ | Tăng lookback, dùng tasks.lastSuccess hoặc backfill |
| Task bị queue trễ | Query nặng hoặc nhiều task cùng lịch | Xem scheduledFor/startedAt, giảm scan hoặc giãn lịch |
| to() không ghi | Bucket/org/host/token sai hoặc quyền write thiếu | Kiểm tra destination và authorization |
| Một lần retry tạo thêm series | Output có tag thay đổi theo run | Bỏ run ID/current time khỏi tag set |
| Retry không cập nhật giá trị như dự kiến | Timestamp/tag/measurement khác hoặc field set thay đổi | Giữ output identity và schema ổn định |
| Task cron báo lỗi range | Script tham chiếu task.every dù chỉ khai báo cron | Dùng time range cố định hoặc tasks.lastSuccess() |

## 16. Bài thực hành: raw 7 ngày, rollup 1 năm

### Bước 1 — Chuẩn bị bucket

Tạo hai bucket:

- factory-raw: dữ liệu Telegraf/ứng dụng ghi vào, retention 7 ngày.
- factory-rollup: dữ liệu tổng hợp, retention 365 ngày.

### Bước 2 — Kiểm tra nguồn

~~~flux
from(bucket: "factory-raw")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> limit(n: 20)
~~~

Xác nhận có các cột _time, _measurement, _field, _value, site và device. Nếu tag names khác, sửa filter và tagColumns theo schema thực tế.

### Bước 3 — Tạo task

Lưu script sau thành file và tạo task bằng CLI:

~~~flux
option task = {
    name: "lab-temperature-5m",
    every: 1h,
    offset: 5m,
}

from(bucket: "factory-raw")
    |> range(start: -task.every)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_stop",
    )
    |> to(
        bucket: "factory-rollup",
        org: "plant",
        tagColumns: ["site", "device"],
    )
~~~

### Bước 4 — Theo dõi lần chạy

- Kiểm tra task xuất hiện trong danh sách.
- Đợi run đầu tiên hoặc chạy thủ công theo quy trình.
- Mở run logs, xác nhận exit status success.
- So sánh scheduledFor và startedAt để nhận biết độ trễ.

### Bước 5 — Đọc bucket đích

~~~flux
from(bucket: "factory-rollup")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "factory_sensor" and
        r._field == "temperature_c" and
        r.site == "hcm"
    )
    |> sort(columns: ["_time"])
~~~

Xác nhận timestamp kết thúc mỗi window 5 phút, tag set đúng và _value là mean.

### Bước 6 — Kiểm tra khả năng chạy lại

Chạy lại cùng time range bằng query có giới hạn hoặc retry một run trong môi trường lab. Xác nhận measurement, tags, timestamp và field key không thay đổi. Nếu output identity giữ nguyên, InfluxDB 2.x cập nhật field values trùng thay vì tạo series mới.

### Bước 7 — Thử tình huống dữ liệu đến trễ

Ghi một point có timestamp thuộc window vừa được tổng hợp sau khi task đã chạy. Chạy lại khoảng window đó hoặc dùng lookback/catch-up task. So sánh aggregate cũ và mới; xác nhận output được cập nhật ở cùng timestamp và tag set.

Không thử thao tác backfill trên bucket production nếu chưa có giới hạn time range và kế hoạch kiểm tra output.

## 17. Câu hỏi tự đánh giá

1. Task every 1h và aggregateWindow every 5m có nghĩa gì?  
   **Đáp án:** Task chạy mỗi giờ; mỗi lần chạy, dữ liệu được tổng hợp thành các cửa sổ 5 phút.

2. offset: 5m trong task options có dịch time windows thêm 5 phút không?  
   **Đáp án:** Không. Nó trì hoãn thực thi nhưng giữ nguyên time range của task.

3. Vì sao range() cần đứng trước aggregateWindow()?  
   **Đáp án:** range() giới hạn dữ liệu và cung cấp _start/_stop mà aggregateWindow() yêu cầu.

4. aggregateWindow() mặc định gắn _time vào đâu?  
   **Đáp án:** timeSrc mặc định là _stop và timeDst mặc định là _time.

5. Vì sao tag device có thể biến mất sau aggregateWindow()?  
   **Đáp án:** Cột ngoài group key và cột aggregate bị loại; cần giữ device trong group key nếu muốn kết quả theo từng thiết bị.

6. createEmpty:false có ghi zero cho windows trống không?  
   **Đáp án:** Không. Nó bỏ các empty windows; không tự tạo giá trị 0.

7. to() cần tối thiểu những cột nào?  
   **Đáp án:** _time, _measurement, _field và _value.

8. Vì sao nên chỉ định tagColumns?  
   **Đáp án:** Để kiểm soát cột nào trở thành tags và tránh đưa string fields hoặc cột biến thiên theo lần chạy thành tag ngoài ý muốn.

9. tasks.lastSuccess() giúp gì?  
   **Đáp án:** Lấy mốc lần chạy thành công gần nhất để task có thể tiếp tục xử lý phần dữ liệu sau lần thành công đó.

10. InfluxDB 3 có chạy nguyên Flux task script này không?  
    **Đáp án:** Không. InfluxDB 3 dùng Processing Engine nhúng Python với trigger riêng; không nhầm nó với Flux task engine của v2.

## 18. Checklist trước khi phát hành task

- [ ] Đã xác nhận đang dùng InfluxDB OSS 2.x hoặc Cloud TSM.
- [ ] Task có name và chỉ khai báo một trong every hoặc cron.
- [ ] offset được chọn theo độ trễ ingest thực tế.
- [ ] range() đọc đúng khoảng lịch, không quét toàn bộ lịch sử.
- [ ] filter() chọn đúng measurement, field và tag.
- [ ] aggregateWindow() có every/fn đúng nghiệp vụ.
- [ ] period/offset của window được kiểm tra riêng với task offset.
- [ ] _time không nằm trong group key trước aggregateWindow().
- [ ] Các tag cần giữ còn trong group key.
- [ ] createEmpty được chọn theo semantics dữ liệu thiếu.
- [ ] timeSrc/timeDst tạo timestamp đầu ra nhất quán.
- [ ] to() nhận đủ _time, _measurement, _field, _value.
- [ ] tagColumns được xác định tường minh nếu schema có string columns.
- [ ] Bucket đích có retention đủ dài và quyền write phù hợp.
- [ ] Bucket nguồn giữ dữ liệu đủ lâu cho task, retry và backfill.
- [ ] Output identity ổn định qua retry/reprocessing.
- [ ] Task run history/logs được theo dõi; có cảnh báo khi run thất bại hoặc trễ.
- [ ] Đã thử một run và xác minh output bucket.

## 19. Tài liệu tham khảo chính thức

1. [Get started with InfluxDB tasks — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/process-data/get-started/).
2. [Task configuration options — every, cron and offset](https://docs.influxdata.com/influxdb/v2/process-data/task-options/).
3. [aggregateWindow() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
4. [to() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/).
5. [Downsample data with an InfluxDB task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
6. [Manage data processing tasks in InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/).
7. [View task run history and logs](https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/task-run-history/).
8. [tasks.lastSuccess() — Flux standard library](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/tasks/lastsuccess/).
9. [Handle duplicate data points — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
10. [InfluxDB 3 Core Processing Engine](https://docs.influxdata.com/influxdb3/core/api/processing-engine/).
11. [InfluxDB 3 Core Processing Engine reference](https://docs.influxdata.com/influxdb3/core/reference/processing-engine/).

**Điểm chốt:** Task every/cron quyết định khi nào script chạy; range() quyết định dữ liệu nguồn được đọc; aggregateWindow() quyết định độ phân giải của kết quả; to() quyết định nơi và schema lưu kết quả. Giữ riêng bốn trách nhiệm này, ổn định output identity và theo dõi run logs để task downsampling có thể chạy lại an toàn khi dữ liệu đến trễ hoặc một lần chạy thất bại.
