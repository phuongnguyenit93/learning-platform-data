# DATE_BIN để chia khoảng thời gian và căn chỉnh mốc

> **Chương:** SQL thời gian (3.x). **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn dùng hàm SQL `DATE_BIN` trong InfluxDB 3 để gom timestamp vào các cửa sổ thời gian có độ dài xác định, downsample chuỗi thời gian và căn chỉnh ranh giới cửa sổ bằng `origin_timestamp`. Trọng tâm là cách hàm xác định thời điểm bắt đầu của bin, ảnh hưởng của origin mặc định Unix epoch, cách chọn origin cho lịch báo cáo/ca vận hành, cách kết hợp `DATE_BIN` với `GROUP BY` và aggregate, cùng các tình huống dễ sai khi lọc time range, dùng tuần/tháng hoặc xử lý timezone.

## 1. Mục tiêu và phạm vi

Metrics thường được thu thập ở độ phân giải cao: mỗi giây, mỗi 10 giây hoặc mỗi phút. Dashboard và báo cáo lại có thể cần một điểm đại diện cho mỗi 5 phút, 15 phút, giờ hoặc ngày. Nếu truy vấn từng mẫu thô, kết quả quá dày và tốn tài nguyên; nếu chỉ lấy trung bình toàn khoảng, ta mất diễn biến theo thời gian.

`DATE_BIN` giải quyết bước chia trục thời gian thành các cửa sổ đều nhau. Sau đó, SQL dùng `GROUP BY` cùng aggregate/selector để tính một kết quả cho mỗi cửa sổ và mỗi nhóm tag, chẳng hạn nhiệt độ trung bình 15 phút theo sensor hoặc tổng năng lượng mỗi giờ theo nhà máy.

Sau bài này, người học có thể:

1. Viết đúng cú pháp `DATE_BIN(interval, expression[, origin_timestamp])`.
2. Hiểu timestamp đầu vào được ánh xạ về thời điểm bắt đầu của bin chứa nó.
3. Giải thích origin mặc định Unix epoch và cách origin tùy chỉnh dịch ranh giới bin.
4. Chọn origin phù hợp cho cửa sổ 5 phút, 15 phút, giờ, ngày và tuần.
5. Kết hợp `DATE_BIN` với `GROUP BY`, aggregate, selector và tag.
6. Tránh nhầm cột `time` gốc với alias của biểu thức `DATE_BIN` trong `GROUP BY`.
7. Xử lý đúng time range, bin đầu/cuối không đầy đủ, timestamp UTC và khoảng thời gian theo lịch.
8. Phân biệt `DATE_BIN` với `DATE_TRUNC` và gap filling.

**Phạm vi phiên bản:** các ví dụ dựa trên SQL của **InfluxDB 3 Core** theo tài liệu hiện hành. Cú pháp, giới hạn và tính năng bổ sung có thể khác giữa Core, Enterprise, Cloud và các bản phát hành; xác minh trên đúng edition/version trước khi tự động hóa. Bài tập trung vào chia bin và căn chỉnh origin, không đi sâu vào toàn bộ aggregate function, window function hay thiết kế retention.

## 2. Binning là gì trong dữ liệu chuỗi thời gian?

### 2.1. Từ timestamp gốc đến timestamp đại diện

Giả sử sensor gửi một mẫu nhiệt độ mỗi phút:

| Timestamp gốc | Sensor | Nhiệt độ |
| --- | --- | ---: |
| 08:00:12 | th-07 | 26.1 |
| 08:01:09 | th-07 | 26.2 |
| 08:02:44 | th-07 | 26.4 |
| 08:03:20 | th-07 | 26.3 |
| 08:04:51 | th-07 | 26.5 |
| 08:05:08 | th-07 | 26.6 |

Nếu muốn xem trung bình mỗi 5 phút, ta cần nhóm các mẫu từ 08:00 đến trước 08:05 vào một cửa sổ, và các mẫu từ 08:05 đến trước 08:10 vào cửa sổ kế tiếp.

`DATE_BIN` tính nhãn thời gian cho từng mẫu:

| Timestamp gốc | Bin 5 phút (origin 08:00) |
| --- | --- |
| 08:00:12 | 08:00:00 |
| 08:01:09 | 08:00:00 |
| 08:02:44 | 08:00:00 |
| 08:03:20 | 08:00:00 |
| 08:04:51 | 08:00:00 |
| 08:05:08 | 08:05:00 |

Sau đó `GROUP BY` theo nhãn bin và sensor sẽ tạo một nhóm cho mỗi sensor trong mỗi cửa sổ. `AVG(temp)` tính trung bình của các mẫu trong nhóm đó.

### 2.2. Bin không phải một mẫu mới được ghi vào database

`DATE_BIN` trả về timestamp đại diện cho đầu cửa sổ trong kết quả query. Hàm không:

- Sửa timestamp gốc trong table.
- Ghi thêm point mới vào database.
- Tự tạo hàng cho cửa sổ không có dữ liệu.
- Tự tính trung bình, min, max hay sum nếu query không gọi aggregate/selector.
- Tự căn chỉnh các sensor khác nhau thành cùng một chu kỳ thu thập.

Đây là phép biến đổi trong query. Dữ liệu gốc vẫn giữ nguyên; muốn lưu kết quả downsample thành dữ liệu mới cần một quy trình ghi riêng.

### 2.3. Binning khác với lấy mẫu thưa

Lấy mỗi mẫu thứ 5 chỉ giữ một điểm theo thứ tự. Binning gom tất cả mẫu rơi vào cùng một cửa sổ rồi tính thống kê hoặc chọn một giá trị đại diện. Ví dụ, `AVG`, `MIN`, `MAX`, `SUM`, `COUNT` hoặc selector có thể được tính cho từng bin.

Với metrics, downsample bằng bin thường giữ thông tin tổng hợp tốt hơn việc bỏ mẫu tùy tiện, nhưng aggregate được chọn phải phù hợp ý nghĩa dữ liệu. Không dùng `AVG` cho counter tích lũy nếu cần tổng lượng phát sinh; cần xác định trước semantics của field.

## 3. Cú pháp DATE_BIN và ba tham số

### 3.1. Cú pháp

~~~sql
DATE_BIN(interval, expression[, origin_timestamp])
~~~

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `interval` | Độ rộng mỗi bin | `INTERVAL '15 minutes'` |
| `expression` | Timestamp cần chia bin; có thể là cột, hằng hoặc biểu thức thời gian | `time` |
| `origin_timestamp` | Mốc neo dùng xác định ranh giới bin | `TIMESTAMP '1970-01-01 00:00:00Z'` |

Tham số thứ ba là tùy chọn. Nếu bỏ qua, origin mặc định là **Unix epoch: 1970-01-01 00:00:00 UTC**.

### 3.2. Giá trị trả về

Hàm trả về thời điểm bắt đầu của bin chứa timestamp đầu vào. Ví dụ với bin 15 phút và origin mặc định:

| Timestamp đầu vào | Timestamp DATE_BIN |
| --- | --- |
| 2023-01-01 18:00:00Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:08:18Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:14:59Z | 2023-01-01 18:00:00Z |
| 2023-01-01 18:15:00Z | 2023-01-01 18:15:00Z |
| 2023-01-01 18:29:59Z | 2023-01-01 18:15:00Z |
| 2023-01-01 18:30:00Z | 2023-01-01 18:30:00Z |

Điểm nằm đúng ranh giới thuộc bin bắt đầu tại ranh giới đó. Có thể hình dung các bin là những khoảng nửa mở `[start, end)`: bao gồm thời điểm đầu, không bao gồm thời điểm cuối.

### 3.3. Đơn vị interval được hỗ trợ

Tài liệu InfluxDB 3 Core hiện liệt kê các đơn vị:

- Nanoseconds, microseconds, milliseconds.
- Seconds, minutes, hours.
- Days, weeks.
- Months, years, century.

Ví dụ literal:

~~~sql
INTERVAL '10 seconds'
INTERVAL '15 minutes'
INTERVAL '2 hours'
INTERVAL '1 day'
INTERVAL '1 week'
INTERVAL '1 month'
~~~

Đơn vị interval phải rõ ràng và phù hợp mục tiêu báo cáo. Không thay `INTERVAL '1 month'` bằng `INTERVAL '30 days'` nếu nghiệp vụ thực sự cần tháng lịch; độ dài các tháng không bằng nhau.

### 3.4. Kiểu timestamp và UTC

Trong InfluxDB SQL, `TIMESTAMP` có độ chính xác nanosecond và biểu diễn một thời điểm UTC. `time` là cột timestamp của table. Timestamp literal có thể dùng RFC3339:

~~~sql
TIMESTAMP '2026-12-07T08:00:00Z'
~~~

Khi cần viết origin rõ ràng, dùng timestamp literal có `Z` để thể hiện UTC. Đừng đưa số epoch giây hoặc millisecond vào vị trí timestamp mà không cast/chuẩn hóa đúng kiểu và đơn vị.

## 4. Origin: mốc neo quyết định ranh giới bin

### 4.1. Origin mặc định là Unix epoch

Khi chỉ truyền hai tham số:

~~~sql
DATE_BIN(INTERVAL '15 minutes', time)
~~~

InfluxDB dùng Unix epoch làm origin. Với interval 15 phút, ranh giới sẽ rơi vào các phút `:00`, `:15`, `:30`, `:45` của mỗi giờ UTC. Với interval 1 giờ, ranh giới là đầu mỗi giờ UTC.

Mặc định này hữu ích khi nhiều dashboard, query và service cần cùng một lịch bin chuẩn, độc lập với thời điểm bắt đầu truy vấn.

### 4.2. Origin tùy chỉnh dịch lịch bin

Tham số thứ ba cho phép chọn một mốc neo khác:

~~~sql
DATE_BIN(
  INTERVAL '15 minutes',
  time,
  TIMESTAMP '1970-01-01 00:07:00Z'
)
~~~

Với interval 15 phút và origin `00:07 UTC`, ranh giới trở thành `:07`, `:22`, `:37`, `:52` mỗi giờ. Timestamp 00:21:59 rơi vào bin bắt đầu 00:07; timestamp 00:22:00 rơi vào bin bắt đầu 00:22.

Origin không nhất thiết phải nằm trong time range đang query. Nó là mốc neo toán học để xác định toàn bộ lưới bin.

### 4.3. Cách hiểu bằng công thức

Với interval có độ dài cố định, có thể hình dung:

~~~text
bin_start = origin
          + floor((timestamp - origin) / interval) * interval
~~~

Trong đó:

- `origin` là mốc neo.
- `interval` là độ rộng bin.
- `floor` đưa vị trí tương đối về bin ở phía trước hoặc đúng timestamp.

Công thức giúp hiểu cách origin dịch toàn bộ ranh giới. Với interval theo lịch như tháng/năm, không nên quy đổi cứng thành một số giây cố định; hãy dùng semantics interval của SQL.

### 4.4. Origin không phải thời điểm bắt đầu truy vấn

Ba khái niệm phải tách biệt:

| Thành phần | Vai trò |
| --- | --- |
| `WHERE time >= ...` | Chọn những point nguồn được đưa vào query |
| `DATE_BIN(interval, time, origin)` | Gán mỗi point vào bin theo lưới ranh giới |
| `GROUP BY` | Gom các point có cùng nhãn bin và các tag group |

Thay origin không làm thay đổi dữ liệu nào được đọc trong `WHERE`; nó chỉ thay đổi nhãn và thành viên của các bin.

## 5. Căn chỉnh bin cho từng nhu cầu vận hành

### 5.1. Cửa sổ 5 phút theo đồng hồ UTC

Không cần truyền origin nếu muốn các bin chuẩn theo epoch:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS time,
  host,
  AVG(usage_active) AS avg_usage
FROM cpu
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY 1, host
ORDER BY host, 1;
~~~

Các bin bắt đầu tại `08:00`, `08:05`, `08:10` và tiếp tục mỗi 5 phút. Tất cả host được căn vào cùng một lưới UTC.

### 5.2. Cửa sổ 15 phút bắt đầu ở phút thứ 7

Một hệ thống có thể muốn báo cáo theo các ranh giới 00:07, 00:22, 00:37 và 00:52:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '15 minutes',
    time,
    TIMESTAMP '1970-01-01 00:07:00Z'
  ) AS _time,
  sensor,
  AVG(temperature_c) AS avg_temp_c,
  MIN(temperature_c) AS min_temp_c,
  MAX(temperature_c) AS max_temp_c
FROM environment
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY _time, sensor
ORDER BY sensor, _time;
~~~

Alias `_time` khác tên cột nguồn `time`, vì vậy có thể tham chiếu `_time` trong `GROUP BY`. Nếu dùng `AS time`, nên dùng `GROUP BY 1` để chỉ cột kết quả thứ nhất.

### 5.3. Cửa sổ ngày bắt đầu lúc 08:05 UTC

Một báo cáo vận hành có thể định nghĩa ngày làm việc từ 08:05 UTC đến 08:05 UTC ngày kế tiếp:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    TIMESTAMP '1970-01-01 08:05:00Z'
  ) AS day_start,
  site,
  SUM(energy_wh) AS energy_wh
FROM power
WHERE
  time >= '2026-12-01T08:05:00Z'
  AND time <  '2026-12-04T08:05:00Z'
GROUP BY day_start, site
ORDER BY site, day_start;
~~~

Các bin bắt đầu lúc 08:05 UTC. Đây là căn chỉnh theo một mốc UTC cố định; nó không tự đổi sang giờ địa phương hoặc xử lý quy tắc DST.

### 5.4. Căn tuần bắt đầu thứ Hai

Origin mặc định Unix epoch rơi vào thứ Năm. Nếu muốn tuần bắt đầu thứ Hai UTC, chọn một origin là thứ Hai:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 week',
    time,
    TIMESTAMP '1970-01-05 00:00:00Z'
  ) AS week_start,
  device,
  COUNT(*) AS sample_count
FROM device_metrics
WHERE
  time >= '2026-12-01T00:00:00Z'
  AND time <  '2027-01-01T00:00:00Z'
GROUP BY week_start, device
ORDER BY device, week_start;
~~~

Origin là thứ Hai 05/01/1970 UTC, nên các ranh giới tuần sau đó tiếp tục vào thứ Hai. Nếu tổ chức dùng tuần bắt đầu Chủ nhật, chọn một origin Chủ nhật tương ứng.

## 6. Kết hợp DATE_BIN với GROUP BY và aggregate

### 6.1. Mẫu truy vấn downsample tiêu chuẩn

Một truy vấn downsample thường có bốn phần:

1. `WHERE` giới hạn khoảng timestamp nguồn.
2. `DATE_BIN` tính nhãn bin cho từng point.
3. Aggregate/selector tính giá trị đại diện cho nhóm.
4. `GROUP BY` nhóm theo bin và các tag cần tách riêng.

Ví dụ:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp,
  MIN(temp) AS min_temp,
  MAX(temp) AS max_temp,
  COUNT(temp) AS sample_count
FROM home
WHERE
  time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY 1, room
ORDER BY room, 1;
~~~

Mỗi hàng kết quả đại diện cho một giờ của một room. `AVG`, `MIN`, `MAX`, `COUNT` được tính trên những mẫu thực sự có trong bin đó.

### 6.2. Vì sao cần group theo tag?

Nếu chỉ `GROUP BY` theo bin, dữ liệu của mọi sensor có thể bị gộp vào một nhóm cho mỗi cửa sổ. Khi cần một kết quả riêng cho từng sensor, thêm `sensor`:

~~~sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS _time,
  site,
  sensor,
  AVG(temperature_c) AS avg_temp
FROM environment
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, sensor
ORDER BY site, sensor, 1;
~~~

Chỉ đưa các tag có ý nghĩa phân nhóm vào `GROUP BY`. Nếu thêm tag có cardinality rất cao như request_id, mỗi bin có thể bị chia thành quá nhiều nhóm nhỏ và làm mất ý nghĩa downsample.

### 6.3. Chọn aggregate theo semantics của field

| Loại dữ liệu | Aggregate thường dùng | Cần lưu ý |
| --- | --- | --- |
| Gauge: nhiệt độ, CPU %, độ ẩm | AVG, MIN, MAX | Thường cần cả trung bình và biên |
| Counter tăng dần: bytes, requests | MAX hoặc phép tính delta theo mô hình counter | SUM các giá trị counter thô thường không có ý nghĩa |
| Event: cảnh báo, lỗi | COUNT, selector theo thời điểm | COUNT là số event, không phải trạng thái |
| Giá trị trạng thái | Selector first/last | Cần chọn thời điểm và thứ tự rõ ràng |
| Năng lượng theo khoảng | SUM nếu mỗi point là lượng phát sinh trong khoảng | Phân biệt với công suất tức thời |

`DATE_BIN` chỉ xác định cửa sổ; lựa chọn aggregate quyết định ý nghĩa dữ liệu sau khi gom.

### 6.4. Selector trong từng bin

Khi cần giá trị cực đại hoặc cực tiểu cùng với timestamp được chọn, có thể dùng selector function:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  SELECTOR_MAX(temp, time)['value'] AS max_temp,
  SELECTOR_MAX(temp, time)['time'] AS max_temp_time
FROM home
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, room
ORDER BY room, 1;
~~~

Selector trả struct có `time` và `value`; bracket notation chọn thuộc tính cần xuất. Như vậy có thể biết giá trị cực đại trong bin và thời điểm mẫu đó xuất hiện.

## 7. GROUP BY: alias time và ordinal reference

Đây là một bẫy quan trọng của InfluxDB SQL.

### 7.1. GROUP BY time có thể tham chiếu cột nguồn

Trong InfluxDB 3 Core, tên `time` trong `GROUP BY` luôn chỉ cột `time` của table nguồn. Vì vậy, nếu SELECT viết:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY time, room;
~~~

thì `GROUP BY time` có thể nhóm theo timestamp gốc thay vì timestamp đã chia bin. Kết quả không còn gom tất cả mẫu vào một giờ như mong muốn.

### 7.2. Cách 1: dùng ordinal 1

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY 1, room
ORDER BY room, 1;
~~~

`1` trỏ tới biểu thức đầu tiên trong SELECT, tức kết quả DATE_BIN. Đây là mẫu được tài liệu InfluxDB sử dụng.

### 7.3. Cách 2: đặt alias khác time

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS _time,
  room,
  AVG(temp) AS avg_temp
FROM home
GROUP BY _time, room
ORDER BY room, _time;
~~~

Alias `_time` không trùng tên cột nguồn, nên có thể tham chiếu trong `GROUP BY`.

### 7.4. Chọn cách nào?

- Dùng `GROUP BY 1` khi muốn giữ tên kết quả là `time` và câu SELECT ngắn, ổn định.
- Dùng alias như `_time` hoặc `hour_start` khi muốn query dễ đọc hoặc có nhiều biểu thức thời gian.
- Tránh `GROUP BY time` nếu SELECT có `DATE_BIN(...) AS time`, vì dễ nhóm nhầm theo cột nguồn.

## 8. WHERE và các bin ở rìa khoảng truy vấn

### 8.1. WHERE lọc timestamp gốc trước khi aggregate

Ví dụ:

~~~sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS _time,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2026-12-07T08:07:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY _time
ORDER BY _time;
~~~

Vì dữ liệu bắt đầu lúc 08:07 nhưng bin chuẩn theo epoch bắt đầu lúc 08:00, hàng đầu tiên có nhãn `_time = 08:00`. Bin này chỉ chứa mẫu từ 08:07 đến trước 08:15, không chứa các mẫu 08:00–08:06 đã bị WHERE loại.

Đó là một bin đầu **không đầy đủ**, không phải lỗi DATE_BIN.

### 8.2. Chọn time range theo ranh giới bin

Nếu báo cáo cần các cửa sổ đầy đủ 15 phút, hãy đặt start/end theo ranh giới bin mong muốn. Ví dụ với origin epoch:

~~~sql
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
~~~

Nếu cần ranh giới custom 08:07, hãy dùng cùng origin custom trong DATE_BIN và đặt WHERE theo 08:07, 08:22, 08:37... Điều kiện WHERE không tự điều chỉnh theo origin.

### 8.3. Dùng khoảng nửa mở

Với chuỗi query liên tiếp, nên dùng quy ước:

~~~text
[start, end)
~~~

nghĩa là `time >= start AND time < end`. Khi chạy hai query kế tiếp nhau, điểm đúng tại mốc end của query trước sẽ thuộc query sau, tránh đếm trùng ở ranh giới.

### 8.4. Nhãn bin có thể nằm trước thời điểm bắt đầu WHERE

Khi query bắt đầu giữa một bin, DATE_BIN vẫn trả đầu bin chứa timestamp đó. Vì vậy, nhãn bin đầu tiên có thể sớm hơn start của WHERE. Nếu hệ thống downstream hiểu nhãn đó là “đã có dữ liệu đầy đủ từ đầu bin”, cần truyền thêm thông tin khoảng truy vấn hoặc loại bỏ bin rìa theo quy tắc nghiệp vụ.

## 9. Origin cho khoảng ngày, tuần và lịch nghiệp vụ

### 9.1. Căn theo Unix epoch khi cần lịch chuẩn chung

Để dashboard từ nhiều service khớp nhau, giữ origin mặc định hoặc dùng một origin chuẩn chung. Nếu mỗi query chọn origin khác nhau, cùng timestamp có thể được gán vào các bin có nhãn khác nhau, khiến biểu đồ không thể so sánh trực tiếp.

### 9.2. Căn theo ca làm việc

Ví dụ nhà máy chia ca theo giờ UTC:

- Ca sáng bắt đầu 06:00.
- Ca chiều bắt đầu 14:00.
- Ca đêm bắt đầu 22:00.

Nếu muốn bin 8 giờ bắt đầu tại 06:00, có thể dùng origin 06:00 UTC:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '8 hours',
    time,
    TIMESTAMP '1970-01-01 06:00:00Z'
  ) AS shift_start,
  machine,
  SUM(good_parts) AS good_parts
FROM production
WHERE
  time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-08T06:00:00Z'
GROUP BY shift_start, machine
ORDER BY machine, shift_start;
~~~

Origin 06:00 tạo ranh giới 06:00, 14:00, 22:00 và tiếp tục theo chu kỳ. Hãy xác định rõ múi giờ nghiệp vụ; ví dụ này dùng UTC.

### 9.3. Tháng và năm là khoảng lịch

`DATE_BIN` hỗ trợ interval tháng/năm/thế kỷ. Dùng interval lịch khi câu hỏi là “theo tháng” hoặc “theo năm”:

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 month', time) AS month_start,
  site,
  SUM(energy_wh) AS energy_wh
FROM power
WHERE
  time >= '2026-01-01T00:00:00Z'
  AND time <  '2027-01-01T00:00:00Z'
GROUP BY month_start, site
ORDER BY site, month_start;
~~~

Không thay interval tháng bằng 30 ngày. Tháng có 28, 29, 30 hoặc 31 ngày; năm có thể 365 hoặc 366 ngày. Interval lịch giữ ý nghĩa lịch, còn số ngày cố định biểu diễn một khoảng thời gian có độ dài khác.

### 9.4. Chọn origin ổn định cho báo cáo định kỳ

Nếu báo cáo tuần/tháng được lập mỗi ngày, origin phải ổn định giữa các lần chạy. Không đặt origin bằng thời điểm query hiện tại hoặc start của mỗi request nếu muốn các nhãn bin khớp nhau qua ngày. Một origin động sẽ làm ranh giới thay đổi theo lần chạy và khiến số liệu cùng một khoảng bị phân bổ khác nhau.

## 10. UTC, múi giờ và ranh giới giờ địa phương

### 10.1. DATE_BIN dùng trục timestamp UTC

Timestamp trong InfluxDB được biểu diễn theo UTC. `DATE_BIN` căn các mốc theo timestamp và origin; nó không tự suy ra múi giờ địa phương từ máy client hay trình duyệt.

Ví dụ `INTERVAL '1 day'` với origin epoch tạo các bin theo ranh giới UTC. Nếu dashboard hiển thị giờ Việt Nam (UTC+7), mốc UTC và mốc 00:00 giờ Việt Nam khác nhau 7 giờ. Chọn origin phù hợp nếu nghiệp vụ yêu cầu ngày địa phương.

### 10.2. Căn ngày địa phương cố định UTC+7

Việt Nam dùng UTC+7. Nếu muốn cửa sổ ngày bắt đầu lúc 00:00 giờ Việt Nam, tương đương 17:00 UTC ngày hôm trước, có thể neo origin vào mốc UTC tương ứng:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 day',
    time,
    TIMESTAMP '1970-01-01 17:00:00Z'
  ) AS local_day_start_utc,
  sensor,
  AVG(temperature_c) AS avg_temp
FROM environment
WHERE
  time >= '2026-12-06T17:00:00Z'
  AND time <  '2026-12-07T17:00:00Z'
GROUP BY local_day_start_utc, sensor
ORDER BY sensor, local_day_start_utc;
~~~

Nhãn trả về vẫn là timestamp UTC. Khi hiển thị cho người dùng, chuyển sang UTC+7 ở client hoặc trình bày rõ nhãn là `local_day_start_utc`. Cách neo cố định này phù hợp timezone không đổi offset như ví dụ Việt Nam.

### 10.3. Daylight Saving Time (DST)

Ở vùng có DST, một ngày địa phương có thể dài 23 hoặc 25 giờ. `DATE_BIN(INTERVAL '1 day', time, origin)` trên trục UTC không tự tạo ngày địa phương có độ dài thay đổi.

InfluxDB 3 Core có hàm liên quan `DATE_BIN_WALLCLOCK` để chia bin theo giờ trên đồng hồ địa phương của timestamp có timezone. Hàm này có quy tắc riêng cho thời điểm bị bỏ qua hoặc lặp lại khi chuyển DST. Nếu báo cáo bắt buộc bám lịch địa phương ở vùng có DST, hãy xem tài liệu `DATE_BIN_WALLCLOCK` và tránh đặt bin rơi vào điểm gián đoạn timezone.

## 11. DATE_BIN không tự lấp khoảng trống dữ liệu

### 11.1. Không có point thì không có group

Nếu sensor không gửi dữ liệu trong một cửa sổ 15 phút, `DATE_BIN` thông thường không tự tạo hàng cho cửa sổ đó. Query chỉ trả các nhóm có point thực tế. Vì vậy, biểu đồ có thể thiếu mốc thời gian hoặc hiển thị khoảng trống.

Không được diễn giải “không có hàng” thành giá trị 0. Có thể đó là mất kết nối, sensor tắt, filter loại dữ liệu hoặc không có mẫu theo lịch.

### 11.2. DATE_BIN_GAPFILL là chức năng liên quan

InfluxDB 3 Core có hàm `DATE_BIN_GAPFILL` để tạo hàng cho những bin trống trong time range. Hàm này yêu cầu time bounds trong `WHERE`; các cột nhóm được điền và aggregate columns ở bin trống là NULL. Có thể kết hợp `INTERPOLATE` hoặc `LOCF` theo nhu cầu.

Đây là một chức năng riêng với semantics riêng. `DATE_BIN` chỉ gán point hiện có vào bin; nó không gap-fill và không tự nội suy. Đặc biệt, `DATE_BIN_GAPFILL` có giới hạn interval khác: tài liệu Core hiện liệt kê đến tuần và chưa hỗ trợ tháng/năm/thế kỷ.

## 12. Lab: downsample metrics và căn chỉnh origin

Lab sử dụng table `home` có các cột `time`, `room`, `temp`, `hum` trong database thử nghiệm InfluxDB 3 Core. Chỉ thực hiện query đọc; không thay đổi dữ liệu.

### Bước 1. Quan sát timestamp nguồn

~~~sql
SELECT time, room, temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
ORDER BY room, time
LIMIT 30;
~~~

Ghi nhận các mốc thời gian thực tế và khoảng cách giữa các mẫu.

### Bước 2. Gom trung bình mỗi giờ theo room

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS time,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
GROUP BY 1, room
ORDER BY room, 1;
~~~

Kết quả có một hàng cho mỗi room và mỗi bin có dữ liệu. So sánh số hàng với query nguồn.

### Bước 3. Thử origin tùy chỉnh

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    TIMESTAMP '1970-01-01 00:30:00Z'
  ) AS _time,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T08:00:00Z'
  AND time <  '2022-01-01T12:00:00Z'
GROUP BY _time, room
ORDER BY room, _time;
~~~

So sánh nhãn bin với bước 2. Origin 00:30 dịch ranh giới giờ sang phút 30. Dữ liệu nguồn không đổi, chỉ cách phân nhóm và nhãn bin thay đổi.

### Bước 4. Quan sát bin đầu không đầy đủ

~~~sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS _time,
  room,
  COUNT(*) AS samples
FROM home
WHERE
  time >= '2022-01-01T08:07:00Z'
  AND time <  '2022-01-01T09:00:00Z'
GROUP BY _time, room
ORDER BY room, _time;
~~~

Nếu có mẫu trong khoảng 08:07–08:15, nhãn bin đầu tiên có thể là 08:00. Ghi nhận rằng số mẫu của bin này chỉ phản ánh phần dữ liệu còn lại sau start filter.

### Bước 5. Thử căn theo tuần bắt đầu thứ Hai

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 week',
    time,
    TIMESTAMP '1970-01-05 00:00:00Z'
  ) AS week_start,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE
  time >= '2022-01-01T00:00:00Z'
  AND time <  '2022-02-01T00:00:00Z'
GROUP BY week_start, room
ORDER BY room, week_start;
~~~

Đối chiếu `week_start` với lịch tuần. Thay origin bằng một mốc Chủ nhật nếu tổ chức dùng tuần bắt đầu Chủ nhật.

### Bước 6. Tiêu chí hoàn thành

- Viết được DATE_BIN với hai và ba tham số.
- Giải thích được vì sao origin mặc định tạo bin theo Unix epoch.
- Chứng minh được origin tùy chỉnh dịch ranh giới mà không sửa dữ liệu nguồn.
- Dùng GROUP BY ordinal hoặc alias khác `time`.
- Nhận diện bin đầu/cuối có thể không đầy đủ do WHERE.
- Chọn được origin phù hợp với lịch báo cáo hoặc ca vận hành.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Ranh giới bin không bắt đầu lúc 00:00 địa phương | Origin mặc định là Unix epoch UTC | Chọn origin tương ứng lịch cần dùng hoặc dùng hàm wall-clock khi cần timezone |
| Mỗi query cho nhãn bin khác nhau | Origin thay đổi theo request/start time | Dùng origin cố định và chia sẻ giữa các query |
| GROUP BY tạo quá nhiều hàng | Dùng `GROUP BY time` trong khi SELECT alias `time` cho DATE_BIN | Dùng `GROUP BY 1` hoặc alias `_time` |
| Bin đầu có ít mẫu | WHERE bắt đầu giữa một bin | Căn WHERE theo ranh giới bin hoặc đánh dấu bin rìa |
| Bin cuối thiếu mẫu | End time không trùng ranh giới hoặc dữ liệu đến muộn | Dùng khoảng nửa mở và xác định chính sách chờ dữ liệu |
| Không thấy hàng cho cửa sổ không có mẫu | DATE_BIN không tạo bin rỗng | Dùng DATE_BIN_GAPFILL nếu cần gap-fill |
| Trung bình bị gộp nhiều sensor | Thiếu tag trong GROUP BY | Thêm sensor/site/device phù hợp vào GROUP BY |
| Kết quả tuần bắt đầu thứ Năm | Origin epoch mặc định rơi vào thứ Năm | Neo origin vào một ngày thứ Hai/Chủ nhật phù hợp |
| Báo cáo ngày lệch 7 giờ | UTC và UTC+7 khác ranh giới ngày | Neo origin UTC tương ứng và đổi nhãn khi hiển thị |
| Bin ngày lệch khi có DST | Dùng bin UTC cho báo cáo wall-clock địa phương | Xem DATE_BIN_WALLCLOCK và quy tắc DST |
| Dùng 30 days cho tháng | Nhầm độ dài cố định với tháng lịch | Dùng INTERVAL '1 month' |
| Kết quả có trung bình sai nghĩa | Aggregate không phù hợp loại field | Xác định gauge/counter/event trước khi chọn AVG/SUM/COUNT/selector |

## 14. Checklist thiết kế DATE_BIN

- [ ] Đã xác định đúng InfluxDB 3 edition/version và SQL support.
- [ ] Đã chọn interval đúng đơn vị và semantics (fixed interval hay calendar interval).
- [ ] Đã quyết định dùng origin mặc định hay origin tùy chỉnh.
- [ ] Origin ổn định giữa các dashboard, báo cáo và query cần so sánh.
- [ ] Timestamp literal và origin được viết rõ UTC nếu dùng UTC.
- [ ] WHERE lọc cột time nguồn bằng khoảng phù hợp.
- [ ] Đã quyết định cách xử lý bin đầu/cuối không đầy đủ.
- [ ] SELECT có DATE_BIN và aggregate/selector phù hợp.
- [ ] GROUP BY tham chiếu đúng biểu thức bin bằng ordinal hoặc alias khác time.
- [ ] Đã thêm tag cần phân tách vào GROUP BY.
- [ ] Không thêm tag cardinality cao nếu không cần.
- [ ] Đã xác định bin rỗng cần bỏ qua hay gap-fill.
- [ ] Đã cân nhắc timezone và DST nếu báo cáo theo giờ địa phương.
- [ ] Đã kiểm tra nhãn bin và kết quả trên một khoảng dữ liệu mẫu.

## 15. Câu hỏi tự kiểm tra

1. **DATE_BIN trả về gì?** Timestamp bắt đầu của bin chứa timestamp đầu vào.
2. **Cú pháp có mấy tham số?** Hai tham số bắt buộc interval và expression; origin_timestamp là tùy chọn.
3. **Origin mặc định là gì?** Unix epoch 1970-01-01 00:00:00 UTC.
4. **Thay origin có sửa dữ liệu nguồn không?** Không; nó chỉ dịch ranh giới và nhãn bin trong kết quả.
5. **Với interval 15 phút, timestamp 18:14:59 thuộc bin nào nếu origin là epoch?** Bin bắt đầu 18:00.
6. **Timestamp đúng 18:15:00 thuộc bin nào?** Bin mới bắt đầu 18:15.
7. **Vì sao dùng GROUP BY 1?** Để nhóm theo biểu thức DATE_BIN đầu tiên trong SELECT thay vì cột time nguồn.
8. **Tại sao cần thêm sensor vào GROUP BY?** Để không gộp dữ liệu của các sensor khác nhau vào cùng một bin.
9. **DATE_BIN có tạo hàng cho khoảng không có point không?** Không; cần chức năng gap-fill nếu muốn tạo hàng rỗng.
10. **Có nên dùng 30 days thay cho 1 month?** Không nếu mục tiêu là tháng lịch.
11. **Origin UTC 17:00 có thể căn ngày 00:00 Việt Nam không?** Có, vì Việt Nam là UTC+7; nhãn vẫn là timestamp UTC.
12. **Khi nào cần xem DATE_BIN_WALLCLOCK?** Khi bin phải bám giờ đồng hồ địa phương và quy tắc DST.

## 16. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): cú pháp DATE_BIN, đơn vị interval, origin mặc định, DATE_BIN_GAPFILL và wall-clock bins.
- [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/): cách downsample bằng DATE_BIN, aggregate/selector, GROUP BY ordinal và alias.
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): TIMESTAMP nanosecond, INTERVAL và timestamp literal.
- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): time bounds, NOW(), timestamp UTC và giới hạn query không có time range.
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): hướng dẫn SQL, aggregate, downsample và gap filling.

**Kết quả cần nhớ:** `DATE_BIN` gán mỗi timestamp vào một cửa sổ và trả về đầu cửa sổ đó. `interval` quyết định độ rộng; `origin_timestamp` quyết định lưới ranh giới; `GROUP BY` cùng aggregate/selector tạo kết quả downsample theo từng bin và tag. Dùng origin cố định, lọc theo timestamp nguồn, tham chiếu đúng biểu thức bin trong GROUP BY và phân biệt UTC với giờ địa phương để các báo cáo có thể căn chỉnh nhất quán.
