# Kiểm thử ranh giới thời gian, dữ liệu thiếu và chuỗi không đều

> **Chương:** Kiểm thử hệ thống  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xây dựng bộ kiểm thử xác định cho dữ liệu chuỗi thời gian: điểm ở đầu/cuối khoảng truy vấn, độ chính xác timestamp, múi giờ, cửa sổ tổng hợp, điểm đo bị thiếu, cửa sổ rỗng, dữ liệu đến muộn và chuỗi có nhịp lấy mẫu không đều. Ví dụ phân biệt InfluxQL, Flux trên InfluxDB 2.x và SQL/InfluxQL trên InfluxDB 3.

## 1. Mục tiêu của kiểm thử chuỗi thời gian

Một truy vấn trả về dữ liệu không đồng nghĩa dữ liệu đã đầy đủ hoặc được đặt đúng thời điểm. Với hệ thống metrics, cảm biến và sự kiện, lỗi thời gian thường khó phát hiện vì biểu đồ vẫn hiển thị đường liên tục sau khi truy vấn tổng hợp hoặc lấp khoảng trống.

Một bộ kiểm thử tốt cần trả lời được:

- Điểm đúng tại thời điểm bắt đầu có được lấy không?
- Điểm đúng tại thời điểm kết thúc có bị loại theo quy ước của khoảng không?
- Hai khoảng liền kề có đếm trùng hoặc bỏ sót điểm ở ranh giới không?
- Timestamp có được ghi và đọc với cùng precision không?
- Dữ liệu UTC có bị diễn giải nhầm thành giờ địa phương không?
- Cửa sổ không có điểm có được phân biệt với giá trị đo bằng 0 không?
- Một chuỗi có mất mẫu thật sự hay chỉ vốn phát sinh sự kiện không đều?
- Dữ liệu đến muộn có xuất hiện trong truy vấn lịch sử và phép tổng hợp không?
- Hàm fill/interpolation có tạo ra giá trị giả làm sai cảnh báo không?

Kiểm thử phải dựa trên hợp đồng dữ liệu của nguồn. Cảm biến nhiệt độ được cấu hình gửi mỗi 10 giây có thể được kiểm tra độ phủ theo chu kỳ đó. Nhật ký đăng nhập hoặc sự kiện thanh toán không có chu kỳ cố định; khoảng im lặng không tự động là dữ liệu thiếu.

## 2. Phân biệt các dạng “thiếu dữ liệu”

Không gộp mọi trường hợp không có giá trị thành một lỗi:

| Trường hợp | Dấu hiệu | Câu hỏi kiểm thử |
| --- | --- | --- |
| Thiếu point | Không có bản ghi tại thời điểm kỳ vọng | Nguồn có nghĩa vụ phát mẫu tại thời điểm đó không? |
| Thiếu field | Có point nhưng thiếu field cần kiểm tra | Producer có bỏ field, đổi schema hoặc gửi sai kiểu không? |
| Cửa sổ rỗng | Khoảng tổng hợp không có point | Query có tạo cửa sổ rỗng và biểu diễn đúng không? |
| Thiếu cả series | Không có point nào cho một device/tag trong khoảng | Device có nằm trong inventory và đang được kỳ vọng hoạt động không? |
| Giá trị bằng 0 | Có point và field mang giá trị 0 | Zero có phải số đo thật hay bị dùng thay cho missing? |
| Dữ liệu đến muộn | Point có event time cũ nhưng được ghi sau | Hệ thống có chấp nhận late arrival và cập nhật kết quả lịch sử không? |
| Nhịp không đều có chủ ý | Khoảng cách giữa các event thay đổi tự nhiên | Có áp sai quy tắc cadence của metrics lên event stream không? |

**Không có point** khác **point có field bằng 0**. Cảm biến không gửi mẫu trong 30 giây là tình trạng mất quan sát; nhiệt độ 0°C là một quan sát hợp lệ. Nếu thay missing bằng 0, dashboard có thể vẽ một cú tụt nhiệt độ giả và hệ thống cảnh báo sai.

Tương tự, không có dòng cho một device khác với một cửa sổ rỗng trong series đã biết. Hàm gap-fill thường tạo các hàng thiếu trong những nhóm đã được nhận diện; nó không nhất thiết biết danh sách thiết bị nào lẽ ra phải có mặt. Muốn phát hiện một thiết bị im lặng hoàn toàn, cần inventory, heartbeat hoặc danh sách series mong đợi làm nguồn đối chiếu.

## 3. Định nghĩa hợp đồng thời gian trước khi viết test

Mỗi loại dữ liệu cần có một hợp đồng thời gian được ghi rõ:

| Thuộc tính | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Event time | Thời điểm cảm biến thực hiện phép đo | Thời gian nghiệp vụ của quan sát |
| Ingest/received time | Thời điểm collector nhận dữ liệu | Đo độ trễ và phát hiện gửi muộn |
| Cadence dự kiến | 10 giây/mẫu | Xác định thời điểm nào đáng lẽ phải có dữ liệu |
| Jitter cho phép | ±2 giây | Không báo thiếu vì sai lệch lịch nhỏ |
| Timestamp precision | Millisecond | Xác định độ phân giải thời gian có thể kiểm thử |
| Timezone | UTC khi lưu | Tránh diễn giải lại timestamp theo timezone máy |
| Late-arrival window | 5 phút | Xác định khi nào dữ liệu cũ vẫn được chấp nhận |
| Retention | 30 ngày | Xác định phạm vi lịch sử còn được kỳ vọng |
| Aggregation window | 10 giây, căn theo epoch | Xác định cách gom mẫu và timestamp đại diện |

Trong InfluxDB, timestamp của point là thời điểm quan sát mà producer gửi. Nếu cần đo thời điểm collector nhận dữ liệu, hãy ghi thêm một field như `received_at_ns` hoặc `ingest_delay_ms` theo schema đã thống nhất. Không suy ra ingest time từ timestamp của point.

Đối với sensor có chu kỳ, hợp đồng cần xác định cadence theo từng loại thiết bị. Một cảm biến gửi mỗi 10 giây và một cảm biến gửi mỗi 60 giây không thể dùng chung ngưỡng missing-point. Đối với event stream, nên kiểm thử độ trễ, thứ tự, trùng lặp và tính đầy đủ theo event ID hoặc sequence thay vì ép mọi event vào lưới thời gian đều.

## 4. Tạo fixture thời gian cố định

Kiểm thử ranh giới cần dùng timestamp tuyệt đối và dữ liệu tổng hợp có thể tái tạo. Không dựa vào `now()` hoặc thời điểm chạy test vì kết quả sẽ thay đổi theo đồng hồ server.

Ví dụ chọn:

- `t0 = 2025-01-01T00:00:00Z`
- `t1 = 2025-01-01T00:01:00Z`
- Cadence dự kiến: 10 giây.
- Khoảng kiểm thử: `[t0, t1)`.
- Thiết bị: `sensor-A`.
- Cố ý bỏ mẫu tại `t0 + 20s`.

Fixture Line Protocol dùng nanosecond:

~~~text
temperature,device=sensor-A value=19.9 1735689599999999999
temperature,device=sensor-A value=20.0 1735689600000000000
temperature,device=sensor-A value=20.1 1735689610000000000
temperature,device=sensor-A value=20.3 1735689630000000000
temperature,device=sensor-A value=20.4 1735689640000000000
temperature,device=sensor-A value=20.5 1735689650000000000
temperature,device=sensor-A value=20.6 1735689660000000000
~~~

Ý nghĩa của từng dòng:

| Timestamp | Thời điểm UTC | Vai trò |
| ---: | --- | --- |
| 1735689599999999999 | 2024-12-31T23:59:59.999999999Z | Ngay trước start 1 ns, phải bị loại |
| 1735689600000000000 | 2025-01-01T00:00:00Z | Đúng start, phải được lấy |
| 1735689610000000000 | 00:00:10Z | Mẫu kỳ vọng |
| — | 00:00:20Z | Mẫu bị thiếu có chủ ý |
| 1735689630000000000 | 00:00:30Z | Mẫu sau khoảng trống |
| 1735689640000000000 | 00:00:40Z | Mẫu kỳ vọng |
| 1735689650000000000 | 00:00:50Z | Mẫu cuối trong khoảng |
| 1735689660000000000 | 00:01:00Z | Đúng stop, phải bị loại khỏi `[t0,t1)` |

Với query raw trên khoảng `[t0,t1)`, kết quả mong đợi có 5 point: 00:00, 00:00:10, 00:00:30, 00:00:40 và 00:00:50. Point trước start và point đúng stop không được xuất hiện. Mẫu 00:00:20 là missing có chủ ý.

Fixture có thể thêm thiết bị `sensor-B` với đủ sáu mẫu để kiểm tra việc group theo tag. Nếu query vô tình gộp hai thiết bị, số point và kết quả trung bình sẽ khác expected result.

**Nguyên tắc:** fixture phải có ít nhất một point ở mỗi loại ranh giới mà test muốn xác minh; nếu không có point đúng stop thì test không chứng minh được stop là exclusive.

## 5. Khoảng nửa mở [start, stop) và kiểm thử không trùng biên

Quy ước khoảng nửa mở gồm start nhưng không gồm stop:

\[
[start, stop)
\]

Điều kiện tương ứng:

~~~sql
time >= start AND time < stop
~~~

Lợi ích là hai khoảng liền nhau có thể ghép mà không trùng điểm ở ranh giới:

- Khoảng A: `[00:00:00, 00:01:00)`.
- Khoảng B: `[00:01:00, 00:02:00)`.
- Point đúng 00:01:00 thuộc B, không thuộc A.
- Hợp của A và B không bỏ sót và không đếm point ranh giới hai lần.

Dùng test sau cho từng query API:

1. Ghi một point ngay trước start.
2. Ghi một point đúng start.
3. Ghi một point ngay trước stop theo precision đang dùng.
4. Ghi một point đúng stop.
5. Query A và B độc lập.
6. Xác nhận point ở ranh giới chỉ xuất hiện trong B.
7. So sánh hợp kết quả A+B với truy vấn toàn khoảng.

Với precision nanosecond, “ngay trước stop” có thể là stop trừ 1 ns. Với millisecond, đơn vị sát biên là 1 ms. Không dùng độ phân giải nhỏ hơn precision thực tế của producer.

## 6. Timestamp precision và lỗi lệch thời gian

InfluxDB lưu timestamp nội bộ với nanosecond precision, nhưng write API có thể nhận đơn vị khác. Nếu producer và API không thống nhất precision, point có thể rơi vào thời điểm rất xa so với dự kiến.

| API ghi | Precision mặc định | Precision có thể chỉ định |
| --- | --- | --- |
| InfluxDB 1.x `/write` | Nanosecond | `ns`, `u/µ`, `ms`, `s`, `m`, `h` |
| InfluxDB 2.x `/api/v2/write` | Nanosecond | `ns`, `us`, `ms`, `s` |
| InfluxDB 3 Core `/api/v3/write_lp` | `auto`, suy đoán theo magnitude | `nanosecond`, `microsecond`, `millisecond`, `second` |
| InfluxDB 3 Core compatibility `/write` hoặc `/api/v2/write` | Nanosecond | Theo hợp đồng v1/v2; không dùng auto của v3 native endpoint |

InfluxDB 3 Core native write API tự suy đoán đơn vị nếu precision không được chỉ định: timestamp nhỏ hơn 5×10⁹ được hiểu là giây; nhỏ hơn 5×10¹² là millisecond; nhỏ hơn 5×10¹⁵ là microsecond; lớn hơn là nanosecond. Đây là cơ chế tiện lợi nhưng test cần chỉ định precision rõ để tránh phụ thuộc magnitude.

Ví dụ sai phổ biến:
- Producer gửi Unix seconds nhưng v1/v2 endpoint hiểu là nanoseconds: point xuất hiện gần năm 1970.
- Producer gửi nanoseconds nhưng khai báo precision seconds: timestamp bị diễn giải sai và có thể nằm ngoài retention hoặc range query.
- Producer gửi milliseconds nhưng cấu hình microseconds: timestamp lệch 1.000 lần.
- Hai phép đo khác nhau bị làm tròn về cùng timestamp khi dùng precision quá thô.

### 6.1. Kiểm thử chuyển đổi precision

Chọn một instant cố định, ghi cùng thời điểm bằng seconds, milliseconds, microseconds và nanoseconds trên các endpoint hỗ trợ. Sau khi query, tất cả phải biểu diễn cùng một instant UTC trong sai số không vượt precision đã chọn.

Với API v1/v2, luôn khai báo tham số precision đúng với số nguyên trong Line Protocol. Với InfluxDB 3 native write, nên truyền `precision=second`, `precision=millisecond`, `precision=microsecond` hoặc `precision=nanosecond` thay vì để auto trong test hồi quy.

### 6.2. Kiểm thử va chạm timestamp

Point identity trong InfluxDB dựa trên measurement/table, tag set và timestamp. Nếu precision bị làm thô đến mức hai phép đo rơi vào cùng timestamp với cùng tag set, chúng không còn là hai point độc lập. Các field trùng tên có thể được cập nhật/ghi đè theo semantics ghi; field khác có thể được ghép vào cùng point.

Do đó:
- Không kiểm thử hai mẫu 100 ms bằng precision seconds.
- Tạo fixture có timestamp cách nhau lớn hơn độ phân giải write.
- Thử ghi lại cùng point identity để xác minh merge/overwrite behavior đúng phiên bản.
- Không dùng số dòng query làm bộ đếm số lần HTTP write request.

## 7. Múi giờ, UTC và daylight saving time

InfluxDB lưu timestamp theo instant UTC. Chuỗi RFC3339 có offset như `2025-01-01T07:00:00+07:00` và `2025-01-01T00:00:00Z` biểu diễn cùng instant.

Test nên bao gồm:
- Hai biểu diễn timezone khác nhau nhưng cùng instant phải query ra cùng point.
- Timestamp có offset bị thiếu hoặc bị loại khi parser không chấp nhận format phải được phát hiện ở lớp producer/validation.
- Chuyển đổi giờ địa phương không được làm thay đổi instant lưu trữ.
- Các ngày chuyển daylight saving time (DST) phải kiểm tra cả giờ bị bỏ qua và giờ lặp lại nếu hệ thống chạy ở vùng có DST.

Trong InfluxQL, `tz('Area/Location')` thay đổi offset được hiển thị trong timestamp kết quả; dữ liệu vẫn được lưu UTC. Không dùng timezone hiển thị để thay thế điều kiện time range tuyệt đối.

Trong InfluxDB 3 Core SQL:
- `date_bin()` gom theo khoảng dựa trên origin timestamp, mặc định là Unix epoch.
- `date_bin_wallclock()` gom theo giờ đồng hồ trong timezone của biểu thức.
- Các bước chuyển DST có thể tạo khoảng thời gian thiếu hoặc lặp. Cần test timezone, interval và origin cụ thể; tránh đặt origin khiến cửa sổ rơi vào điểm gián đoạn DST.

Với metrics hạ tầng, UTC bins thường dễ so sánh và tái lập hơn. Chỉ dùng wall-clock bins khi nghiệp vụ thật sự cần tổng hợp theo giờ địa phương, ví dụ ca sản xuất hoặc báo cáo ngày làm việc.

## 8. Kiểm thử cửa sổ tổng hợp và căn chỉnh ranh giới

Một cửa sổ 10 giây không nhất thiết bắt đầu tại thời điểm query start. Nhiều engine căn cửa sổ theo epoch hoặc origin định trước. Vì vậy, query từ 00:00:05 đến 00:00:35 có thể trả các bucket có nhãn 00:00:00, 00:00:10, 00:00:20 và 00:00:30.

Cần kiểm tra riêng:
- Khoảng lọc raw points trong WHERE hoặc range().
- Cách engine căn cửa sổ aggregate.
- Timestamp đại diện cho cửa sổ (start, stop hay thời điểm khác).
- Offset/origin có làm thay đổi các cửa sổ không.
- Cửa sổ đầu và cuối chỉ chứa một phần dữ liệu có được tính theo yêu cầu không.

Trong InfluxQL, `GROUP BY time(interval)` dùng các preset time boundaries, độc lập với time conditions trong `WHERE`. Timestamp kết quả thường là đầu cửa sổ; nó có thể sớm hơn thời điểm bắt đầu query dù các raw points ngoài range đã bị loại. Dùng offset khi cần căn bucket theo mốc nghiệp vụ.

Trong Flux, `aggregateWindow()` dùng `every`, `period`, `offset`, `timeSrc` và `timeDst` để định nghĩa cửa sổ và timestamp đầu ra. Mặc định `timeSrc` là `_stop` và `timeDst` là `_time`. Test phải kiểm tra cả thời điểm gán cho aggregate, không chỉ giá trị trung bình.

Trong InfluxDB 3 SQL, `date_bin(interval, time, origin)` tạo bucket theo origin. Nếu không chỉ định origin, Unix epoch được dùng. Test với timestamp sát hai phía của ranh giới để phát hiện sai lệch bucket.

## 9. Kiểm thử missing window trong InfluxQL

InfluxQL hỗ trợ `GROUP BY time()` và `fill()` để biểu diễn các khoảng không có dữ liệu.

Ví dụ query trung bình mỗi 10 giây:

~~~sql
SELECT MEAN("value")
FROM "temperature"
WHERE "device" = 'sensor-A'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
GROUP BY time(10s) fill(null)
~~~

Với fixture ở trên, cửa sổ 00:00:20 không có point. `fill(null)` giữ giá trị null ở bucket trống; đây là lựa chọn tốt để kiểm tra missing mà không biến nó thành số đo.

Các chế độ fill thường gặp:

| Cú pháp | Kết quả | Dùng khi |
| --- | --- | --- |
| Không khai báo / `fill(null)` | Bucket trống trả timestamp với giá trị null | Kiểm tra độ đầy đủ |
| `fill(none)` | Không trả timestamp/value cho bucket rỗng | Chỉ cần các bucket có dữ liệu |
| `fill(0)` | Thay bucket rỗng bằng 0 | Đếm sự kiện khi không có event thực sự có nghĩa là 0 |
| `fill(previous)` | Dùng giá trị bucket trước | Gauge biểu diễn trạng thái có thể giữ nguyên giữa hai lần đo |
| `fill(linear)` | Nội suy tuyến tính giữa các bucket có dữ liệu | Đại lượng liên tục khi nghiệp vụ chấp nhận nội suy |

Không dùng `fill(0)` cho nhiệt độ, áp suất, độ ẩm hoặc CPU usage chỉ để biểu đồ không có khoảng trống. Không dùng `fill(previous)` cho counter tăng đơn điệu hoặc event count nếu việc giữ giá trị cũ làm sai ngữ nghĩa. Với cảnh báo mất kết nối, giữ giá trị cũ có thể che mất việc sensor ngừng gửi.

### 9.1. Kiểm thử căn chỉnh bucket của InfluxQL

Chạy hai query có cùng khoảng thời gian nhưng start lệch nhau vài giây. So sánh:
- Raw points nào được đưa vào mỗi bucket.
- Timestamp bucket trả về.
- Bucket đầu/cuối có bị cắt theo WHERE không.
- Offset có tạo mốc cửa sổ mong đợi không.

Đừng viết test chỉ khẳng định “có sáu dòng”. Hãy kiểm tra timestamp từng bucket và số point/aggregate trong từng bucket. Tài liệu InfluxQL minh họa preset boundaries có thể khiến timestamp bucket đầu tiên sớm hơn start của WHERE.

## 10. Kiểm thử empty windows trong Flux trên InfluxDB 2.x

Flux range() có quy tắc ranh giới rõ:
- start là inclusive: point đúng start được giữ.
- stop là exclusive: point đúng stop bị loại.

Ví dụ:

~~~flux
from(bucket: "qa")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:01:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r.device == "sensor-A" and
        r._field == "value",
    )
    |> sort(columns: ["_time"])
~~~

Để tổng hợp:

~~~flux
from(bucket: "qa")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:01:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and
        r.device == "sensor-A" and
        r._field == "value",
    )
    |> aggregateWindow(
        every: 10s,
        fn: mean,
        createEmpty: true,
    )
~~~

`aggregateWindow(createEmpty: true)` tạo empty tables cho cửa sổ rỗng khi dùng aggregate function. Selector functions được thiết kế để bỏ empty tables. Vì vậy, test `mean` và test `last`/`max` không nên mặc định có cùng hình dạng kết quả cho bucket rỗng.

Một điểm dễ nhầm: Flux `fill()` chỉ thay thế giá trị null trong các hàng đã tồn tại; nó không tự tạo các hàng cho time windows hoàn toàn rỗng. `fill(usePrevious: true)` cũng không thể tạo hàng nếu window không được biểu diễn thành row trong input. Nếu cần một timeline dày, hãy xây dựng expected time grid và đối chiếu bên ngoài, hoặc dùng cơ chế gap-fill SQL được hỗ trợ trong InfluxDB 3 Core.

Ví dụ thay null đã có:

~~~flux
data
    |> fill(usePrevious: true)
~~~

Giá trị đầu tiên vẫn null nếu trước nó chưa có non-null value trong table. Kiểm thử phải có trường hợp null ở đầu chuỗi, giữa chuỗi và cuối chuỗi.

## 11. Kiểm thử gap-fill trong InfluxDB 3 Core SQL

InfluxDB 3 Core SQL cung cấp `date_bin_gapfill()` để tạo row cho cửa sổ không có dữ liệu. Hàm cần time bounds trong WHERE. Các cột aggregate ở bucket được thêm vào có giá trị null; có thể kết hợp `interpolate()` hoặc `locf()` để lấp giá trị.

Ví dụ tạo bucket 10 giây:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    AVG(value) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

Với fixture sensor-A, kết quả có các bucket từ 00:00:00 đến 00:00:50. Bucket 00:00:20 xuất hiện nhưng avg_value là null. Đây là biểu diễn rõ ràng của missing window.

Dùng LOCF (last observation carried forward):

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    locf(AVG(value)) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

Dùng nội suy:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '10 seconds', time) AS _time,
    device,
    interpolate(AVG(value)) AS avg_value
FROM temperature
WHERE
    time >= TIMESTAMP '2025-01-01T00:00:00Z'
    AND time < TIMESTAMP '2025-01-01T00:01:00Z'
GROUP BY _time, device
ORDER BY device, _time
~~~

Với dữ liệu ví dụ, LOCF có thể mang giá trị quan sát trước vào bucket trống; interpolate tính giá trị giữa hai quan sát kề. Hai phép biến đổi tạo dữ liệu suy diễn, không khôi phục được phép đo đã mất. Giữ kết quả raw/null riêng khi cần audit, tính coverage hoặc phát hiện outage.

`date_bin_gapfill()` chỉ tạo bucket cho các nhóm được query nhận diện từ dữ liệu đầu vào. Nếu một thiết bị hoàn toàn không có point trong khoảng, không mặc định rằng hàm sẽ tự tạo toàn bộ series của thiết bị đó. Dùng inventory/heartbeat để kiểm thử thiết bị im lặng hoàn toàn.

## 12. Kiểm thử chuỗi không đều và phát hiện khoảng trống

Đối với chuỗi có cadence cố định, sắp xếp timestamp theo từng series rồi tính khoảng cách giữa hai mẫu liên tiếp:

\[
\Delta t_i = t_i - t_{i-1}
\]

Nếu cadence kỳ vọng là `10s` và jitter cho phép `±2s`:
- `8s ≤ Δt ≤ 12s`: có thể chấp nhận.
- `Δt > 12s`: điều tra khoảng trống.
- `Δt < 8s`: có thể là burst, duplicate gần nhau hoặc producer gửi sai cadence.

Ngưỡng phải dựa trên SLA của producer, không suy ra tùy tiện từ median của chính chuỗi lỗi. Nếu toàn bộ sensor ngừng gửi, median quan sát có thể không phản ánh cadence dự kiến.

Một query SQL trên InfluxDB 3 Core có thể dùng LAG() để so sánh với timestamp trước:

~~~sql
WITH ordered AS (
    SELECT
        device,
        time,
        LAG(time) OVER (
            PARTITION BY device
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= TIMESTAMP '2025-01-01T00:00:00Z'
        AND time < TIMESTAMP '2025-01-01T00:01:00Z'
)
SELECT
    device,
    previous_time,
    time,
    time - previous_time AS observed_gap
FROM ordered
WHERE
    previous_time IS NOT NULL
    AND time - previous_time > INTERVAL '12 seconds'
ORDER BY device, time
~~~

Query phải partition theo tag định danh series như device. Nếu bỏ PARTITION BY device, điểm của sensor-A có thể bị so với điểm sensor-B và tạo gap giả hoặc che gap thật.

Với Flux, có thể dùng elapsed() sau khi filter và sort theo từng series để tính khoảng thời gian giữa các record liên tiếp. Kiểm tra group key để bảo đảm phép tính không đi qua ranh giới giữa các device. Nếu dùng InfluxQL, có thể tổng hợp theo bucket rồi kiểm tra count/fill; không suy ra toàn bộ cadence chỉ từ một phép mean.

### 12.1. Phân loại khoảng trống

| Mẫu quan sát | Diễn giải có thể | Kiểm tra bổ sung |
| --- | --- | --- |
| Gap đúng 2× cadence | Có thể mất một mẫu | Kiểm tra collector retry và heartbeat |
| Gap lớn nhưng sau đó có burst | Buffer/retry gửi dồn | So sánh event time và receive time |
| Timestamp giảm | Dữ liệu out-of-order hoặc clock lệch | Kiểm tra clock source, producer ID, event sequence |
| Nhiều point cùng timestamp | Precision quá thô hoặc duplicate write | Kiểm tra timestamp unit và point identity |
| Một device mất toàn bộ chuỗi | Device offline, filter sai hoặc inventory lệch | Kiểm tra heartbeat, tag và device registry |
| Event có khoảng cách biến động | Có thể là hành vi tự nhiên | Dùng event count/sequence hoặc SLA thay vì fixed cadence |

Đối với event stream, khoảng cách 3 giây rồi 20 phút có thể hoàn toàn bình thường. Kiểm thử cần xác minh event ID/sequence, thứ tự nghiệp vụ và độ trễ giao nhận. Không tự động chèn event giả để làm chuỗi đều.

## 13. Dữ liệu đến muộn, out-of-order và thời gian nhận

Dữ liệu có thể được ghi vào InfluxDB sau thời điểm event xảy ra. Ví dụ sensor mất mạng 2 phút, lưu buffer cục bộ rồi gửi bù. Query theo event time sẽ thấy point xuất hiện trong lịch sử sau khi batch được ghi.

Thiết kế test nên có ít nhất ba mốc:
- event_time: thời điểm sự kiện thực tế.
- received_at: thời điểm collector nhận.
- queried_at: thời điểm hệ thống đọc dữ liệu.

Từ đó tính:

\[
ingest\_delay = received\_at - event\_time
\]

Kiểm thử:
1. Ghi một batch có event time cũ nhưng received time mới.
2. Query khoảng lịch sử chứa event time trước và sau khi batch được ghi.
3. Xác minh kết quả lịch sử được cập nhật.
4. Xác minh phép tổng hợp phản ánh late point theo hành vi engine/query.
5. Kiểm tra retention policy có cho phép ghi timestamp cũ đó không.
6. Đo ingest delay và kiểm tra late-arrival threshold.

Không dùng thời gian ghi request làm timestamp event nếu producer đã có event time đáng tin cậy. Nếu ghi bằng ingest time, biểu đồ có thể cho thấy dữ liệu đến đúng lúc dù sự kiện thực tế xảy ra muộn từ lâu.

Với dữ liệu out-of-order, không giả định thứ tự gửi qua mạng là thứ tự timestamp. Query raw cần sort theo time khi test; logic tính gap phải sort theo event time trong từng series.

## 14. Kiểm thử duplicate và point identity

Một lần retry có thể gửi lại cùng point. InfluxDB không nhất thiết lưu hai dòng độc lập cho cùng measurement/table, tag set và timestamp. Các field trùng tên có thể bị cập nhật/ghép theo quy tắc ghi.

Test cần tách:
- Retry cùng payload, cùng timestamp và cùng tag set.
- Retry tạo timestamp mới.
- Hai producer ghi cùng point identity nhưng giá trị field khác nhau.
- Hai device có cùng timestamp nhưng tag khác nhau.
- Precision bị làm thô khiến hai mẫu khác nhau va chạm.

Assertion không nên chỉ kiểm tra số HTTP request. Hãy query raw points và xác minh point identity, field values và timestamp. Nếu nghiệp vụ cần dedup event theo event ID, phải có cơ chế ID riêng; timestamp đơn thuần không thay thế event ID.

## 15. Bộ test tối thiểu và expected assertions

Một test suite cơ bản có thể dùng bảng sau:

| Test case | Dữ liệu chuẩn bị | Assertion mong đợi |
| --- | --- | --- |
| T01 — Start inclusive | Point ngay trước start và đúng start | Chỉ point đúng start được lấy |
| T02 — Stop exclusive | Point ngay trước stop và đúng stop | Point đúng stop bị loại |
| T03 — Adjacent ranges | Point đúng ranh giới giữa A và B | Chỉ xuất hiện trong B |
| T04 — Precision seconds | Ghi epoch seconds với precision s | Instant query được khớp |
| T05 — Precision mismatch | Gửi seconds nhưng khai báo ns | Test phát hiện timestamp lệch |
| T06 — Empty window | Bỏ một mẫu giữa cadence cố định | Bucket trống/null được biểu diễn đúng |
| T07 — Zero vs missing | Một point có value=0 và một bucket không point | Hai trường hợp không bị đồng nhất |
| T08 — Irregular cadence | Khoảng cách 10s, 10s, 20s, 10s | Gap 20s vượt ngưỡng được phát hiện |
| T09 — Entire series absent | Device trong inventory không có point | Monitoring phát hiện series im lặng |
| T10 — Late arrival | Ghi point event-time cũ sau query đầu | Query lịch sử sau đó thấy point |
| T11 — Out-of-order | Ghi timestamp theo thứ tự đảo | Query sort và gap detection vẫn đúng |
| T12 — Duplicate identity | Ghi lại cùng point identity | Kết quả tuân theo merge semantics, không đếm hai point độc lập |
| T13 — Timezone offset | Cùng instant dưới Z và +07:00 | Hai timestamp được chuẩn hóa cùng instant |
| T14 — DST transition | Điểm trước/sau giờ chuyển DST | Không nhân đôi hoặc mất instant UTC |
| T15 — Window origin | Point hai phía của mốc bucket | Bucket timestamp và membership đúng origin/offset |
| T16 — Fill policy | Null, previous, linear và zero | Kết quả đúng policy; không che missing raw |

Các assertion nên kiểm tra đồng thời:
- Số point raw.
- Timestamp đầu và cuối.
- Tập timestamp mong đợi, không chỉ count.
- Series/tag group.
- Số cửa sổ và timestamp cửa sổ.
- Số bucket rỗng.
- Giá trị null/zero/filled.
- Maximum gap và cadence violations.
- Event-time-to-ingest-time delay.
- Duplicate point identity.
- Kết quả khi chạy lại cùng fixture.

## 16. Quy trình integration test với InfluxDB

Dùng database/bucket test riêng. Không ghi fixture vào production và không xóa dữ liệu production để dựng test.

Quy trình:
1. Chọn đúng InfluxDB version/edition và query language sẽ được triển khai.
2. Tạo database hoặc bucket có retention phù hợp cho test.
3. Ghi fixture với timestamp tuyệt đối, precision rõ ràng và tag cố định.
4. Chờ write hoàn tất theo durability mode của môi trường.
5. Query raw points và xác nhận timestamp/field trước khi test aggregate.
6. Chạy boundary tests.
7. Chạy missing-window/fill tests.
8. Chạy irregular cadence, late-arrival và duplicate tests.
9. Lưu kết quả expected/actual cùng version server và client.
10. Dọn tài nguyên test theo quy trình riêng sau khi assertions đã lưu.

### 16.1. Ghi fixture vào InfluxDB 1.x

Ví dụ sử dụng endpoint v1 và nanosecond precision:

~~~bash
curl -i --request POST \
  "http://localhost:8086/write?db=qa&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

### 16.2. Ghi fixture vào InfluxDB OSS 2.x

Ví dụ sử dụng endpoint v2:

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=qa-org&bucket=qa-bucket&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

### 16.3. Ghi fixture vào InfluxDB 3 Core

Chỉ rõ precision và tắt partial acceptance trong test để batch lỗi không bị ghi một phần mà test vẫn tiếp tục:

~~~bash
curl -i --request POST \
  "http://localhost:8181/api/v3/write_lp?db=qa&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUXDB3_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @fixture.lp
~~~

Trong InfluxDB 3 Core, native /api/v3/write_lp hỗ trợ auto precision theo magnitude; test dùng precision tường minh để deterministic. Compatibility /write và /api/v2/write có semantics precision tương thích cũ, không được mặc định hưởng auto detection của native v3 endpoint.

## 17. Kiểm thử Telegraf và pipeline thu thập

Khi kiểm thử end-to-end qua Telegraf, nguồn phát dữ liệu và agent có thể tạo jitter trước khi point đến InfluxDB. Cần tách lỗi do scheduler/collector khỏi lỗi query/storage.

Thiết kế bài test:
- Dùng input plugin có dữ liệu xác định hoặc generator riêng.
- Đặt interval và collection jitter rõ ràng trong cấu hình test.
- Kiểm tra timestamp được gán ở nguồn hay ở thời điểm collect.
- Ghi lại batch/flush interval và thời điểm gửi.
- Dùng output test database/bucket.
- Đối chiếu timestamp raw trong InfluxDB với lịch dự kiến.
- Thử dừng collector ngắn hạn, khởi động lại và quan sát buffer/retry.
- Thử gửi batch trễ, kiểm tra event time có được giữ nguyên hay không.

Nếu collector gửi batch 10 giây một lần nhưng mỗi point có timestamp lúc thu thập, khoảng cách giữa thời điểm HTTP write không phải cadence của dữ liệu. Đừng dùng access log của InfluxDB thay cho timestamp point để đánh giá sensor missing.

## 18. Kiểm thử chất lượng chuỗi theo từng loại dữ liệu

| Loại chuỗi | Kỳ vọng | Kiểm thử phù hợp | Cách xử lý missing |
| --- | --- | --- | --- |
| Gauge: nhiệt độ, áp suất, CPU | Có cadence tương đối ổn định | Missing slots, jitter, max gap, range | Giữ null để phát hiện; LOCF/interpolate chỉ khi nghiệp vụ cho phép |
| Counter: bytes, requests tổng | Tăng theo thời gian, có thể reset | Reset, wrap, duplicate, delta | Không fill zero/previous tùy tiện; xác định reset và rate |
| Event: login, order, alert | Phát sinh theo sự kiện | Event ID, sequence, ordering, delay | Không tạo event giả; dùng heartbeat hoặc SLA hoạt động |
| Heartbeat | Có chu kỳ rõ | Missing heartbeat và outage duration | Tạo trạng thái offline theo ngưỡng |
| State transition | Chỉ ghi khi trạng thái đổi | Thời gian giữ trạng thái, transition order | LOCF có thể hợp lý để dựng state interval, nhưng giữ raw transitions |
| Batch telemetry | Gửi theo lô, event time có thể cũ | Batch boundary, partial write, late data | Đo coverage theo event time, không theo request time |

Không thể dùng một chính sách fill cho mọi loại dữ liệu. Với gauge liên tục, nội suy ngắn có thể hữu ích cho visualization nhưng vẫn phải giữ cờ missing. Với counter, việc fill có thể làm sai delta/rate. Với event, missing thường chỉ xác định được qua sequence, heartbeat hoặc hợp đồng nghiệp vụ.

## 19. Kiểm thử tính lặp lại và property-based tests

Ngoài fixture cố định, có thể sinh ngẫu nhiên chuỗi timestamp theo các quy tắc:
- Cadence cơ sở cố định.
- Jitter ngẫu nhiên trong ngưỡng cho phép.
- Xác suất mất mẫu.
- Một số điểm đến muộn hoặc out-of-order.
- Một số điểm duplicate.
- Nhiều series với tag khác nhau.
- Thay đổi precision và timezone biểu diễn.

Một số invariant nên giữ:
1. Query [A,B) không bao giờ trả point có time < A hoặc time >= B.
2. Query hai khoảng liền kề không có giao điểm ở timestamp boundary.
3. Thay đổi timezone hiển thị không đổi instant UTC.
4. Sort theo time trong từng series cho kết quả gap detection ổn định.
5. Mọi missing slot được xác định từ cadence contract và jitter tolerance.
6. Fill/interpolation không thay đổi raw point count.
7. Re-run cùng fixture và cùng version tạo cùng tập timestamp/expected result.
8. Một series không bị trộn với series khác khi group/partition theo tags.
9. Khi late point được thêm, raw query lịch sử phản ánh point đó trong phạm vi retention.
10. Timestamp precision thấp hơn cadence có thể làm mất khả năng phân biệt mẫu; test phải phát hiện collision.

Lưu seed random, version InfluxDB, query text, fixture và expected output để tái tạo lỗi. Khi property test phát hiện lỗi, rút gọn fixture thành trường hợp nhỏ nhất rồi thêm vào regression suite.

## 20. Lỗi thường gặp khi kiểm thử thời gian

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Mất point đúng start | Dùng toán tử lớn hơn thay vì lớn hơn hoặc bằng | Chuẩn hóa boundary contract và test point start |
| Point stop xuất hiện hai lần ở hai batch | Dùng inclusive stop ở cả hai khoảng | Dùng nửa mở [start, stop) |
| Point nằm ở năm 1970 | Seconds bị hiểu là nanoseconds | Khai báo precision đúng |
| Hai mẫu thành một point | Precision quá thô tạo timestamp trùng | Dùng precision phù hợp và test point identity |
| Bucket đầu có timestamp trước WHERE start | Window được căn theo preset boundary/origin | Kiểm tra raw membership và bucket label riêng |
| Dashboard không có row cho gap | Query không tạo empty windows hoặc selector bỏ empty table | Dùng đúng gap-fill semantics; kiểm tra expected grid |
| Flux fill không tạo row thiếu | Flux fill chỉ thay null của row hiện hữu | Dùng gap-fill phù hợp hoặc dựng time grid riêng |
| Zero bị hiểu là missing | Producer dùng 0 làm sentinel | Phân biệt null, không có point và số 0 |
| Sensor im lặng không bị cảnh báo | Chỉ query series đã có point | Đối chiếu inventory/heartbeat |
| Gap giả khi nhiều sensor | Tính elapsed/LAG qua các series | Group/partition theo tag định danh |
| Ngày có 23/25 giờ | DST làm thay đổi giờ địa phương | Dùng UTC hoặc test wall-clock timezone rõ ràng |
| Late point không xuất hiện | Query sai event-time range, retention hoặc write bị từ chối | Kiểm tra response write, retention và event/received time |
| Kết quả test thay đổi mỗi lần chạy | Dùng now() hoặc dữ liệu production động | Fixture tuyệt đối, database riêng, clock contract |
| Fill làm cảnh báo không kích hoạt | LOCF/interpolation che outage | Giữ raw null và đo staleness riêng |

## 21. Checklist nghiệm thu

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Contract | Đã xác định event time, cadence và jitter? | Có hợp đồng cho từng loại series |
| Fixture | Có dữ liệu ngay trước/đúng start và trước/đúng stop? | Boundary được chứng minh |
| Range | Query dùng inclusive/exclusive đúng ý đồ? | Không overlap giữa hai khoảng |
| Precision | Write precision có được khai báo và xác minh? | Timestamp khớp instant mong đợi |
| Collision | Có test hai point bị làm tròn cùng timestamp? | Phát hiện precision quá thô |
| UTC | Timestamp được chuẩn hóa UTC? | Không lệch timezone |
| DST | Có test vùng timezone có DST nếu liên quan? | Giờ lặp/giờ thiếu được xử lý rõ |
| Window | Origin, offset và nhãn bucket đã xác minh? | Expected window timestamps khớp |
| Missing point | Có test mẫu bị mất? | Coverage/gap đúng |
| Empty window | Có phân biệt null, zero và no row? | Không biến missing thành measurement |
| Entire series | Có đối chiếu inventory/heartbeat? | Phát hiện thiết bị im lặng |
| Fill | LOCF/interpolation có phù hợp ngữ nghĩa? | Raw data vẫn được giữ |
| Irregular | Gap được tính riêng từng series? | Không trộn tag groups |
| Late data | Có test event time cũ đến sau? | Query lịch sử cập nhật đúng |
| Duplicate | Có test retry cùng point identity? | Merge semantics được hiểu |
| Query engine | InfluxQL/Flux/SQL đúng phiên bản? | Không dùng nhầm tính năng |
| Telegraf | Có phân biệt collection time và flush time? | Cadence đo từ event time |
| Repeatability | Fixture, version và seed được lưu? | Regression tái lập được |
| Isolation | Test dùng bucket/database riêng? | Không ảnh hưởng production |

## 22. Bài thực hành có đáp án

**Bài 1 — Boundary.** Query khoảng từ 00:00 đến 00:01. Point đúng 00:01 có nên xuất hiện nếu hợp đồng là [start, stop)?

**Đáp án:** Không. Start inclusive, stop exclusive. Point 00:01 thuộc khoảng tiếp theo.

**Bài 2 — Precision.** Producer gửi 1735689600 nhưng InfluxDB v2 hiểu timestamp là nanoseconds. Kết quả có thể ra sao?

**Đáp án:** Timestamp được hiểu là một instant gần epoch 1970 thay vì 2025. Cần gửi precision seconds hoặc chuyển timestamp sang nanoseconds và khai báo precision nanoseconds.

**Bài 3 — Missing hay zero.** Sensor không gửi mẫu lúc 00:00:20. Có nên ghi value=0 để đủ sáu bucket?

**Đáp án:** Không. 0 có thể là phép đo thật. Giữ bucket null/missing và phát hiện outage theo cadence.

**Bài 4 — Flux fill.** Sau aggregateWindow(createEmpty: true), fill(usePrevious: true) không tạo row cho window trống. Vì sao?

**Đáp án:** Flux fill chỉ thay null trong row đã tồn tại; nó không tạo row cho empty windows. Cần gap-fill/time grid khác.

**Bài 5 — InfluxQL fill.** Khi GROUP BY time(10s) có một bucket trống, fill(null) và fill(previous) khác nhau thế nào?

**Đáp án:** fill(null) giữ bucket trống với giá trị null; fill(previous) dùng giá trị bucket trước. Phải chọn theo semantics của field.

**Bài 6 — Event stream.** Một thiết bị phát event cách nhau 2 giây, 5 phút rồi 30 giây. Có thể báo missing theo cadence 10 giây không?

**Đáp án:** Không nếu event stream không có cadence 10 giây. Dùng event ID, sequence, heartbeat hoặc SLA nghiệp vụ.

**Bài 7 — Gap detection.** Hai timestamp liên tiếp của sensor-A cách nhau 30 giây, cadence 10 giây, jitter ±2 giây. Có bao nhiêu slot kỳ vọng bị thiếu ở giữa?

**Đáp án:** Hai slot, nếu lịch mẫu được căn theo cadence 10 giây và không có late-arrival. Cần xác minh dữ liệu đến muộn trước khi kết luận outage.

**Bài 8 — DST.** Một báo cáo theo giờ địa phương có một giờ lặp lại khi DST kết thúc. Vì sao không nên chỉ dùng nhãn giờ 01:00?

**Đáp án:** Hai instant UTC khác nhau có thể cùng nhãn giờ địa phương. Cần giữ offset/timezone hoặc UTC instant để phân biệt.

**Bài 9 — Late arrival.** Point có event time 00:00:20 nhưng được ghi lúc 00:02. Query lịch sử 00:00–00:01 sau khi ghi có thể thấy point không?

**Đáp án:** Có, nếu write được chấp nhận và retention còn hiệu lực. Query lọc theo event timestamp của point, không phải thời điểm HTTP request đến.

**Bài 10 — Series im lặng.** date_bin_gapfill tạo bucket trống cho sensor-A nhưng không có dòng cho sensor-C vốn không gửi point nào trong khoảng. Vì sao?

**Đáp án:** Gap-fill không thay thế inventory. Cần danh sách device kỳ vọng hoặc heartbeat để phát hiện series hoàn toàn vắng mặt.

## 23. Tài liệu chính thức để tra cứu

1. [InfluxDB 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — time syntax, preset boundaries, GROUP BY time() và fill().
2. [InfluxDB 1.x — Time zone clause](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-time-zone-clause) — UTC storage và timezone offset trong kết quả.
3. [InfluxDB OSS 2.x — Flux range()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/) — start inclusive, stop exclusive.
4. [InfluxDB OSS 2.x — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/) — createEmpty, window offset, timeSrc/timeDst và khác biệt aggregate/selector.
5. [InfluxDB OSS 2.x — Fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/) — fill() thay null nhưng không tạo empty windows.
6. [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/) — timestamp precision và lựa chọn precision phù hợp.
7. [InfluxDB 3 Core — Write data](https://docs.influxdata.com/influxdb3/core/api/write-data/) — precision v1/v2/v3, auto detection và partial write.
8. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — date_bin, date_bin_gapfill, interpolate, locf và date_bin_wallclock.
9. [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — tạo bucket trống và lấp gap trong SQL.
10. [InfluxDB 3 Core — SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — time aggregation, LAG() và gap-fill.

> **Nguyên tắc kiểm thử:** tạo fixture có timestamp tuyệt đối, xác định precision và cadence theo hợp đồng, dùng khoảng [start, stop) cho các đoạn liền nhau, kiểm tra raw points trước khi kiểm tra aggregate, và giữ riêng trạng thái missing với giá trị được fill. Một chuỗi chỉ được coi là đầy đủ khi đã kiểm tra cả từng point, từng cửa sổ và cả những series đáng lẽ phải tồn tại.
