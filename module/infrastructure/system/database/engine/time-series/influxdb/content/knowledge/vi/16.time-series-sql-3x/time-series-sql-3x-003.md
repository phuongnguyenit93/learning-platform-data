# Tổng hợp theo cửa sổ thời gian và nhiều chiều tag

> **Chương:** SQL thời gian (3.x). **Phạm vi:** dùng SQL trong InfluxDB 3 để gom các điểm time-series vào những cửa sổ thời gian, tính chỉ số tổng hợp cho mỗi cửa sổ và chia kết quả theo một hoặc nhiều chiều tag. Ví dụ dùng database **telemetry**, table **env_sensor**, tag **site**/**device_id** và field **temperature_c**/**humidity_pct**.

Dữ liệu time-series thường đến với tần suất cao và không đều: cảm biến có thể gửi mỗi vài giây, máy chủ gửi metrics mỗi phút, còn sự kiện chỉ xuất hiện khi có thay đổi. Dashboard và báo cáo thường không cần hiển thị mọi điểm thô. Ta cần gom dữ liệu thành các khoảng 5 phút, 1 giờ hoặc 1 ngày, rồi tính trung bình, min, max, tổng hay số mẫu cho từng site, thiết bị hoặc nhóm tài nguyên.

Trong InfluxDB 3 SQL, **DATE_BIN()** xác định mốc bắt đầu của mỗi cửa sổ; **GROUP BY** kết hợp mốc đó với các tag cần phân tích; các hàm tổng hợp trong **SELECT** tính giá trị cho từng nhóm. Cách tổ chức này tạo ra một hàng cho mỗi tổ hợp **cửa sổ thời gian + chiều phân nhóm**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa điểm dữ liệu thô, cửa sổ thời gian và nhóm theo tag.
2. Dùng **DATE_BIN()** để đưa timestamp vào các khoảng cố định.
3. Viết truy vấn kết hợp **DATE_BIN()**, **GROUP BY** và các hàm **AVG()**, **MIN()**, **MAX()**, **SUM()**, **COUNT()**.
4. Chia kết quả theo một tag hoặc nhiều tag như **site**, **device_id**, **host**.
5. Chọn mức chi tiết của nhóm phù hợp với câu hỏi nghiệp vụ và hiểu tác động của cardinality.
6. Phân biệt điều kiện lọc trước tổng hợp trong **WHERE** với điều kiện lọc kết quả sau tổng hợp trong **HAVING**.
7. Hiểu cách căn chỉnh cửa sổ, origin timestamp và ranh giới time range.
8. Xử lý khoảng thời gian không có mẫu bằng **DATE_BIN_GAPFILL()**, **INTERPOLATE()** hoặc **LOCF()** khi phù hợp.
9. Chọn cửa sổ theo giờ UTC hoặc theo giờ lịch địa phương bằng **DATE_BIN_WALLCLOCK()** khi cần.
10. Phân biệt tổng hợp nhóm với window function có **OVER()**, và tối ưu truy vấn cho workload time-series.

## 2. Từ điểm thô đến số liệu theo cửa sổ

Giả sử table **env_sensor** lưu dữ liệu cảm biến:

| time (UTC) | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 10:00:00 | hcm | s-01 | 28.4 | 65.2 |
| 10:02:00 | hcm | s-01 | 28.6 | 65.0 |
| 10:04:50 | hcm | s-01 | 28.8 | 64.8 |
| 10:01:00 | hcm | s-02 | 29.0 | 61.0 |
| 10:06:00 | hcm | s-01 | 29.1 | 64.5 |
| 10:06:30 | hn | s-03 | 27.8 | 58.4 |

Mỗi hàng là một mẫu tại một timestamp. Nếu dashboard cần nhiệt độ trung bình mỗi 5 phút theo thiết bị, ta không muốn nhận lại sáu hàng trên. Ta muốn kết quả dạng:

| window_start (UTC) | site | device_id | avg_temperature_c | sample_count |
|---|---|---|---:|---:|
| 10:00:00 | hcm | s-01 | 28.6 | 3 |
| 10:00:00 | hcm | s-02 | 29.0 | 1 |
| 10:05:00 | hcm | s-01 | 29.1 | 1 |
| 10:05:00 | hn | s-03 | 27.8 | 1 |

Các hàng được gom theo hai tiêu chí:

- Cửa sổ 5 phút bắt đầu lúc 10:00, 10:05, 10:10, ...
- Tag **site** và **device_id** xác định nhóm thiết bị trong từng cửa sổ.

Mỗi hàng kết quả đại diện cho một tổ hợp **window + site + device_id**. Khi thay đổi các tag trong **GROUP BY**, độ chi tiết và số hàng kết quả cũng thay đổi.

## 3. Các hàm tổng hợp cơ bản

SQL InfluxDB 3 hỗ trợ các hàm tổng hợp quen thuộc:

| Hàm | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| **AVG(column)** | Trung bình các giá trị không NULL | Nhiệt độ trung bình |
| **MIN(column)** | Giá trị nhỏ nhất | Nhiệt độ thấp nhất |
| **MAX(column)** | Giá trị lớn nhất | Nhiệt độ cao nhất |
| **SUM(column)** | Tổng các giá trị | Tổng số byte hoặc counter đã chuẩn hóa |
| **COUNT(*)** | Đếm số hàng | Số bản ghi trong nhóm |
| **COUNT(column)** | Đếm số giá trị không NULL của column | Số mẫu có nhiệt độ hợp lệ |

Ví dụ tổng hợp toàn bộ dữ liệu trong khoảng đã chọn:

```sql
SELECT
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS valid_samples
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z';
```

Truy vấn này trả một hàng cho toàn bộ tập dữ liệu được lọc. Khi thêm **GROUP BY**, các hàm tổng hợp được tính riêng cho từng nhóm. **COUNT(*)** đếm hàng; **COUNT(temperature_c)** bỏ qua hàng mà giá trị nhiệt độ là NULL. Không diễn giải số mẫu hợp lệ thành số lần thiết bị gửi nếu một hàng có thể chứa nhiều field hoặc dữ liệu đã được chuẩn hóa theo cách khác.

Với counter tích lũy như tổng byte đã truyền kể từ khi tiến trình khởi động, **SUM()** các lần đọc counter thường không phải tổng lưu lượng trong kỳ. Cần tính delta giữa các lần đọc hoặc ingest một field delta phù hợp rồi mới cộng. Chọn hàm tổng hợp theo ngữ nghĩa của metric, không chỉ theo kiểu số của column.

## 4. DATE_BIN(): chia timestamp thành cửa sổ cố định

### 4.1 Cú pháp và ý nghĩa

Trong InfluxDB 3 SQL, **DATE_BIN()** tính mốc bắt đầu của cửa sổ chứa timestamp đầu vào:

```sql
DATE_BIN(interval, time_expression[, origin_timestamp])
```

- **interval**: độ dài cửa sổ, ví dụ **INTERVAL '5 minutes'** hoặc **INTERVAL '1 hour'**.
- **time_expression**: thường là column **time** của table.
- **origin_timestamp**: mốc gốc để căn chỉnh ranh giới cửa sổ; nếu bỏ qua, mặc định là Unix epoch.

Ví dụ:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:10:00Z';
```

Timestamp 10:02:00 được đưa về mốc 10:00:00; timestamp 10:06:00 được đưa về mốc 10:05:00. **DATE_BIN()** chỉ tạo nhãn cửa sổ cho mỗi hàng. Để tính một giá trị cho cả cửa sổ, cần kết hợp với hàm tổng hợp và **GROUP BY**.

### 4.2 Các interval thường dùng

| Interval | Mục đích thường gặp |
|---|---|
| **INTERVAL '10 seconds'** | Metrics có tần suất cao |
| **INTERVAL '1 minute'** | Dashboard vận hành gần thời gian thực |
| **INTERVAL '5 minutes'** | Theo dõi cảm biến và hạ tầng |
| **INTERVAL '1 hour'** | Báo cáo theo giờ |
| **INTERVAL '1 day'** | Báo cáo ngày |
| **INTERVAL '1 week'** | Phân tích xu hướng tuần |
| **INTERVAL '1 month'** | Báo cáo tháng theo ranh giới lịch |

**DATE_BIN()** hỗ trợ các đơn vị từ nanosecond, microsecond, millisecond, second, minute, hour, day, week đến month, year và century theo tài liệu InfluxDB 3. Hãy chọn độ dài phù hợp với nhịp dữ liệu và mục đích phân tích. Cửa sổ quá nhỏ tạo nhiều hàng; cửa sổ quá lớn che khuất biến động ngắn hạn.

### 4.3 Origin timestamp và căn chỉnh ranh giới

Mặc định, **DATE_BIN()** căn cửa sổ theo Unix epoch. Có thể truyền origin để dịch ranh giới:

```sql
SELECT
  DATE_BIN(
    INTERVAL '15 minutes',
    time,
    TIMESTAMP '1970-01-01T00:05:00Z'
  ) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
GROUP BY 1;
```

Origin ở ví dụ làm ranh giới 15 phút lệch 5 phút so với mốc mặc định. Cần thống nhất origin giữa các dashboard, báo cáo và job tổng hợp; nếu mỗi nơi dùng origin khác nhau, cùng một timestamp có thể rơi vào các cửa sổ khác nhau.

Không dùng origin tùy ý chỉ để làm nhãn hiển thị đẹp. Hãy xác định ranh giới từ yêu cầu nghiệp vụ, chẳng hạn cửa sổ bắt đầu vào phút thứ 0 hay phút thứ 5 của giờ.

## 5. Tổng hợp theo cửa sổ thời gian bằng GROUP BY

### 5.1 Truy vấn đầu tiên: trung bình theo 5 phút

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1
ORDER BY 1;
```

**GROUP BY 1** chỉ biểu thức đầu tiên trong danh sách **SELECT**, ở đây là giá trị cửa sổ do **DATE_BIN()** tạo ra. Mỗi cửa sổ có một hàng với nhiệt độ trung bình. Dùng ordinal giúp tránh nhầm alias với column gốc và được minh họa trong tài liệu SQL InfluxDB 3.

### 5.2 Thêm nhiều chỉ số trong cùng cửa sổ

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  AVG(humidity_pct) AS avg_humidity_pct,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1
ORDER BY 1;
```

Một lần đọc có thể trả nhiều chỉ số cho cùng cửa sổ. Các hàm tổng hợp được tính trên các hàng thuộc cửa sổ đó. Chọn các metric có ý nghĩa cùng nhau; nếu field có kiểu khác nhau hoặc tỷ lệ lấy mẫu khác nhau, hãy xem xét cách diễn giải và độ đầy đủ riêng của từng field.

### 5.3 Hiểu GROUP BY theo ordinal

Trong ví dụ:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
GROUP BY 1, site;
```

- **1** là biểu thức cửa sổ ở cột đầu tiên của SELECT.
- **site** là chiều tag bổ sung.
- **AVG(temperature_c)** là phép tổng hợp, nên không cần đưa field này vào GROUP BY.

Trong SQL, các column không nằm trong hàm tổng hợp phải xuất hiện trong **GROUP BY**. Không đưa một field đo thô vào SELECT nếu không tổng hợp hoặc không nhóm theo nó.

## 6. Tổng hợp theo nhiều chiều tag

### 6.1 Một chiều tag: theo site

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(*) AS row_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

Kết quả có một hàng cho mỗi tổ hợp **cửa sổ 5 phút + site**. Tất cả thiết bị thuộc cùng site được tổng hợp chung trong cửa sổ đó. Đây là lựa chọn phù hợp khi dashboard cần so sánh các địa điểm nhưng không cần drill down đến từng thiết bị.

### 6.2 Hai chiều tag: theo site và device

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

Mỗi tổ hợp cửa sổ, site và thiết bị có một hàng riêng. Kết quả chi tiết hơn ví dụ chỉ nhóm theo site. Dùng dạng này để phát hiện một cảm biến cụ thể có nhiệt độ khác biệt so với thiết bị cùng địa điểm.

### 6.3 Ba chiều tag trở lên

Có thể thêm các tag khác nếu câu hỏi cần phân tích sâu hơn, ví dụ **region**, **rack**, **host**, **service** hoặc **firmware_version**:

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  device_id,
  firmware_version,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '48 hours'
GROUP BY 1, site, device_id, firmware_version
ORDER BY window_start, site, device_id, firmware_version;
```

Mỗi chiều bổ sung có thể làm số nhóm tăng nhanh. Nếu có 10 site, mỗi site 100 thiết bị và mỗi thiết bị có 4 phiên bản firmware trong khoảng truy vấn, số tổ hợp tiềm năng có thể lên đến hàng nghìn. Chỉ thêm chiều tag khi nó trả lời một câu hỏi phân tích cụ thể.

### 6.4 Chọn mức chi tiết theo câu hỏi

| Câu hỏi | GROUP BY |
|---|---|
| Nhiệt độ trung bình toàn hệ thống mỗi 5 phút | **1** |
| So sánh giữa các địa điểm | **1, site** |
| Theo dõi từng cảm biến trong site | **1, site, device_id** |
| Kiểm tra theo khu vực và host | **1, region, host** |
| Phân tích theo dịch vụ và phiên bản | **1, service, version** |

## 7. WHERE và HAVING: lọc trước hay sau tổng hợp?

### 7.1 WHERE lọc điểm dữ liệu trước khi gom nhóm

Dùng **WHERE** để giới hạn time range, site, device hoặc các điều kiện trên giá trị thô:

```sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
  AND site = 'hcm'
  AND temperature_c IS NOT NULL
GROUP BY 1, site;
```

Các điều kiện WHERE quyết định point nào được đưa vào phép tổng hợp. Nếu loại bỏ một số thiết bị hoặc thời điểm ở đây, chúng sẽ không tham gia AVG/MIN/MAX/COUNT.

### 7.2 HAVING lọc nhóm sau khi tổng hợp

Dùng **HAVING** khi điều kiện phụ thuộc kết quả tổng hợp:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site
HAVING AVG(temperature_c) >= 30
   AND COUNT(temperature_c) >= 3
ORDER BY window_start, site;
```

Ví dụ chỉ giữ nhóm có nhiệt độ trung bình ít nhất 30°C và có tối thiểu ba mẫu hợp lệ. Nhóm không đạt điều kiện bị loại khỏi kết quả sau khi đã tính tổng hợp.

### 7.3 Không thay HAVING bằng WHERE

Không thể dùng điều kiện trên AVG trước khi nhóm được tạo. Quy tắc thực hành:

- **WHERE**: lọc từng hàng đầu vào, ví dụ time, site, temperature_c.
- **GROUP BY**: xác định nhóm theo cửa sổ và tag.
- **HAVING**: lọc các nhóm dựa trên AVG, COUNT, MAX hoặc các biểu thức tổng hợp.

Nếu cần phát hiện mẫu thô vượt ngưỡng, dùng WHERE. Nếu cần tìm cửa sổ có trung bình vượt ngưỡng, dùng HAVING.

## 8. Ranh giới thời gian và timestamp của cửa sổ

### 8.1 Cửa sổ được căn độc lập với WHERE

**DATE_BIN()** căn ranh giới cửa sổ theo interval và origin, độc lập với thời điểm bắt đầu của điều kiện WHERE. Ví dụ:

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:30:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:30:00Z'
GROUP BY 1
ORDER BY 1;
```

Kết quả có thể mang nhãn cửa sổ 10:00 và 11:00, dù WHERE bắt đầu ở 10:30. Giá trị tổng hợp chỉ dùng các hàng nằm trong time range đã lọc; nhãn 10:00 chỉ biểu thị cửa sổ 10:00–11:00. Không hiểu nhãn cửa sổ là bằng chứng rằng query đã đọc dữ liệu trước thời điểm 10:30.

### 8.2 Dùng khoảng nửa mở khi chia batch

Khi chạy các batch liền nhau, dùng cận dưới bao gồm và cận trên loại trừ:

```sql
-- Batch 1
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'

-- Batch 2
WHERE time >= TIMESTAMP '2026-12-07T11:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T12:00:00Z'
```

Một point đúng tại 11:00 chỉ thuộc batch thứ hai. Cách này tránh đếm lặp dữ liệu ở ranh giới khi chạy báo cáo theo giờ/ngày.

### 8.3 Đồng bộ time range với cửa sổ báo cáo

Nếu muốn mọi cửa sổ báo cáo là cửa sổ đầy đủ, hãy căn start/end của WHERE theo đúng ranh giới interval và origin. Nếu không thể căn, hãy chấp nhận cửa sổ đầu hoặc cuối là cửa sổ một phần và ghi rõ điều đó trong dashboard/báo cáo. Tránh so sánh một cửa sổ đầy đủ với một cửa sổ chỉ chứa vài phút dữ liệu mà không có chú thích.

## 9. Cửa sổ UTC và giờ lịch địa phương

### 9.1 DATE_BIN mặc định theo mốc epoch

Mặc định **DATE_BIN()** dùng Unix epoch làm origin. Với interval một giờ, ranh giới là các mốc giờ UTC. Với interval một ngày, ranh giới là nửa đêm UTC. Nếu báo cáo nghiệp vụ cần ngày địa phương, ranh giới UTC có thể không trùng nửa đêm tại nơi vận hành.

Ví dụ, một ngày UTC bắt đầu lúc 07:00 tại múi giờ Việt Nam UTC+7. Vì vậy báo cáo “ngày làm việc tại Việt Nam” có thể cần căn theo giờ địa phương.

### 9.2 DATE_BIN_WALLCLOCK cho giờ lịch địa phương

**DATE_BIN_WALLCLOCK()** chia cửa sổ theo giờ lịch của timezone trong biểu thức thời gian:

```sql
SELECT
  DATE_BIN_WALLCLOCK(
    INTERVAL '1 day',
    TZ(time, 'Asia/Ho_Chi_Minh')
  ) AS local_day,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-01T00:00:00Z'
  AND time <  TIMESTAMP '2026-12-03T00:00:00Z'
GROUP BY 1, site
ORDER BY local_day, site;
```

Ví dụ dùng timezone **Asia/Ho_Chi_Minh** để đặt ranh giới theo ngày địa phương. Chọn **DATE_BIN_WALLCLOCK()** khi yêu cầu là “mỗi ngày theo đồng hồ tại địa điểm”; nếu yêu cầu là các khoảng thời gian tuyệt đối đều nhau theo UTC, dùng **DATE_BIN()**.

Với timezone có daylight saving time (DST), ranh giới giờ lịch có thể bị nhảy hoặc lặp. Hãy kiểm tra quy tắc DST và origin; không giả định mọi ngày địa phương luôn dài đúng 24 giờ.

**DATE_BIN_WALLCLOCK()** hỗ trợ interval từ nanosecond đến week; không hỗ trợ month, year hoặc century. Nếu cần tổng hợp theo tháng lịch, xác định cách xử lý timezone và ranh giới tháng riêng, rồi xác minh bằng tài liệu của phiên bản đang chạy.

## 10. Xử lý khoảng thời gian không có dữ liệu

### 10.1 Vì sao cửa sổ có thể bị thiếu?

Nếu không có point trong một cửa sổ, truy vấn **DATE_BIN()** thông thường không tạo hàng cho cửa sổ đó. Ví dụ cảm biến ngừng gửi 15 phút, kết quả có thể nhảy từ 10:00 sang 10:20 mà không có các hàng 10:05, 10:10 và 10:15.

Điều này khác với giá trị đo bằng 0. Không có hàng có nghĩa không có point phù hợp trong cửa sổ; không thể tự suy ra cảm biến đo được 0°C.

### 10.2 DATE_BIN_GAPFILL tạo hàng cho cửa sổ trống

Dùng **DATE_BIN_GAPFILL()** khi cần hàng cho các cửa sổ không có mẫu:

```sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1, site
ORDER BY window_start, site;
```

Hàm gapfill yêu cầu có time bounds trong WHERE. Với cửa sổ không có mẫu, query tạo hàng với timestamp bắt đầu cửa sổ và giá trị aggregate là NULL. Các cột group trong GROUP BY được điền tương ứng với nhóm.

Theo tài liệu InfluxDB 3 Core, DATE_BIN_GAPFILL hỗ trợ các interval từ nanosecond đến week; các interval month, year và century hiện không được hỗ trợ. Kiểm tra giới hạn phiên bản trước khi đưa vào ứng dụng.

### 10.3 INTERPOLATE và LOCF

Có thể kết hợp với **INTERPOLATE()** hoặc **LOCF()** để điền các giá trị NULL do gapfill tạo ra:

```sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
  site,
  INTERPOLATE(AVG(temperature_c)) AS interpolated_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
GROUP BY 1, site
ORDER BY window_start, site;
```

- **INTERPOLATE()** ước lượng giá trị giữa các điểm có giá trị trước và sau.
- **LOCF()** (last observation carried forward) mang giá trị hợp lệ gần nhất phía trước sang cửa sổ trống.

Không coi giá trị nội suy hoặc LOCF là số đo thực. Dùng chúng để làm mượt biểu đồ hoặc giữ trạng thái hiển thị khi nghiệp vụ cho phép. Với alert, kiểm toán, counter và dữ liệu an toàn, cần giữ phân biệt giữa số đo thật, giá trị được điền và khoảng không có dữ liệu.

## 11. Tổng hợp theo nhiều cấp độ

Một dashboard có thể cần cả góc nhìn theo site và theo thiết bị. Có thể chạy hai truy vấn hoặc phát hai result riêng qua client; điều quan trọng là mỗi kết quả phải giữ đúng mức phân nhóm.

### 11.1 Theo site

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

### 11.2 Theo từng thiết bị

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

Hai truy vấn trả mức chi tiết khác nhau. Không cộng trực tiếp các giá trị trung bình của thiết bị để suy ra trung bình site nếu số mẫu của các thiết bị khác nhau. Muốn tính trung bình site chính xác, tổng hợp trực tiếp từ các point thuộc site hoặc dùng tổng và số mẫu để tính trung bình có trọng số.

### 11.3 Trung bình của trung bình có thể sai

Ví dụ:

- Thiết bị A có 100 mẫu, nhiệt độ trung bình 20°C.
- Thiết bị B có 10 mẫu, nhiệt độ trung bình 30°C.

Trung bình đơn giản của hai số trung bình là 25°C, nhưng trung bình của toàn bộ 110 mẫu là:

```text
(100 × 20 + 10 × 30) / 110 = 20.91°C
```

Khi rollup nhiều cấp, cần giữ đủ **SUM** và **COUNT** (hoặc các thống kê cần thiết) để tái tính trung bình có trọng số. Không lấy AVG của các AVG khi số lượng mẫu mỗi nhóm không bằng nhau.

## 12. GROUP BY aggregation và window function OVER()

Hai cách này cùng nhắc đến “window” nhưng tạo kết quả khác nhau.

### 12.1 GROUP BY làm giảm số hàng

```sql
SELECT
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY site;
```

Mỗi site chỉ còn một hàng tổng hợp. Các timestamp của từng point không còn xuất hiện như hàng riêng.

### 12.2 Window function giữ từng hàng

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c,
  AVG(temperature_c) OVER (PARTITION BY site) AS site_avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY site, time;
```

**OVER (PARTITION BY site)** tính trung bình theo nhóm site nhưng vẫn giữ từng hàng gốc trong kết quả. Đây là window function SQL, khác với việc gom nhiều point vào cửa sổ thời gian bằng **DATE_BIN()** và **GROUP BY**.

Dùng **GROUP BY** khi muốn downsample và trả một hàng cho mỗi nhóm. Dùng **OVER()** khi cần giữ từng point nhưng bổ sung một thống kê tham chiếu cho nhóm.

## 13. Thực hành: tổng hợp nhiệt độ theo 5 phút và thiết bị

**Bối cảnh:** database **telemetry**, table **env_sensor**. Mỗi point có timestamp, tag **site**/**device_id** và field **temperature_c**/**humidity_pct**. Yêu cầu: xem trung bình, min, max nhiệt độ và số mẫu hợp lệ theo từng thiết bị trong 6 giờ gần nhất.

### Bước 1 — Kiểm tra dữ liệu đầu vào

```sql
SELECT time, site, device_id, temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
ORDER BY time DESC
LIMIT 20;
```

Xác nhận table có dữ liệu, timestamp nằm trong khoảng mong đợi và tag thiết bị có giá trị đúng.

### Bước 2 — Tổng hợp theo 5 phút và hai chiều tag

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

Đọc kết quả:

- **window_start** là mốc đầu cửa sổ 5 phút.
- **site**, **device_id** xác định series được tổng hợp.
- **avg_temperature_c**, **min_temperature_c**, **max_temperature_c** mô tả phân bố nhiệt độ trong cửa sổ.
- **sample_count** cho biết số giá trị nhiệt độ không NULL được tính vào thống kê.

### Bước 3 — Chỉ giữ các nhóm có nhiệt độ trung bình cao

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, site, device_id
HAVING AVG(temperature_c) >= 30
ORDER BY window_start, site, device_id;
```

HAVING lọc các nhóm sau khi tính trung bình. Query không trả mọi point vượt 30°C; nó trả các cửa sổ mà nhiệt độ trung bình của nhóm đạt ngưỡng.

### Bước 4 — Tổng hợp theo site để so sánh

```sql
SELECT
  DATE_BIN(INTERVAL '1 hour', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c,
  COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1, site
ORDER BY window_start, site;
```

Đây là mức tổng hợp cao hơn, gộp mọi thiết bị của cùng site. Không so sánh trực tiếp sample_count ở truy vấn 5 phút với truy vấn 1 giờ mà quên rằng độ dài cửa sổ khác nhau.

### Bước 5 — Đối chiếu khoảng trống dữ liệu

Nếu dashboard cần hiển thị cả cửa sổ không có mẫu, thử **DATE_BIN_GAPFILL()** với time bounds cụ thể. Giữ NULL để nhận biết khoảng trống trước khi quyết định có dùng nội suy hoặc LOCF hay không.

## 14. Hiệu năng và thiết kế truy vấn

### 14.1 Giới hạn time range trước khi tổng hợp

Đặt điều kiện **time** trong WHERE để xác định dữ liệu đầu vào cần đọc. Một truy vấn 5 phút trên một ngày dữ liệu khác hoàn toàn truy vấn 5 phút trên nhiều năm lịch sử. Time range rõ ràng giúp giới hạn công việc và làm cho báo cáo có phạm vi tái lập.

InfluxDB 3 Core hiện áp dụng giới hạn time range truy vấn khoảng 72 giờ. Khi cần báo cáo dài hơn, kiểm tra giới hạn của phiên bản/cấu hình đang chạy và cân nhắc chia lịch sử thành các batch nhỏ có ranh giới không chồng lấn. Không mặc định một truy vấn nhiều ngày sẽ chạy giống nhau trên mọi sản phẩm InfluxDB 3.

### 14.2 Lọc tag sớm

Nếu chỉ cần site HCM, thêm điều kiện **site = 'hcm'** trong WHERE. Không đọc rồi mới loại các site khác ở tầng ứng dụng nếu điều kiện có thể được xử lý trong SQL.

### 14.3 Không thêm tag không cần thiết vào GROUP BY

Mỗi tag bổ sung có thể làm số nhóm tăng. Nhóm theo **site** phù hợp với dashboard tổng quan; nhóm theo **site, device_id, firmware_version, rack** chỉ phù hợp khi thực sự cần drill down đến mức đó.

### 14.4 Chọn interval cân bằng giữa độ phân giải và chi phí

- Interval quá nhỏ: nhiều hàng, nhiều nhóm, response lớn.
- Interval quá lớn: che khuất spike và biến động ngắn.
- Interval phù hợp: tương ứng với chu kỳ thu thập, tốc độ refresh dashboard và câu hỏi vận hành.

Một dashboard toàn hệ thống có thể dùng cửa sổ 5 hoặc 15 phút; báo cáo ngày có thể dùng 1 giờ hoặc 1 ngày. Đây là điểm khởi đầu để đo thử, không phải quy tắc cứng.

### 14.5 Chỉ lấy aggregate cần thiết

Nếu chỉ cần trung bình, không tính thêm nhiều hàm selector hoặc thống kê không dùng. Ngược lại, nếu cần đánh giá biến động, chỉ nhìn AVG có thể che giấu spike; hãy thêm MIN/MAX hoặc percentile phù hợp với yêu cầu.

### 14.6 Dùng HAVING cho ngưỡng trên kết quả tổng hợp

Đừng kéo các điều kiện aggregate xuống WHERE. WHERE giảm tập point trước khi tính; HAVING lọc nhóm sau khi tính. Dùng sai vị trí có thể làm thay đổi ý nghĩa thống kê.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Query trả nhiều hàng hơn dự kiến | GROUP BY có thêm tag hoặc thiếu DATE_BIN | Kiểm tra từng biểu thức GROUP BY |
| Mỗi thiết bị có kết quả riêng dù muốn tổng site | Có device_id trong GROUP BY | Bỏ device_id khỏi GROUP BY và SELECT |
| Trung bình site không khớp trung bình các thiết bị | Lấy AVG của AVG không có trọng số | Tính trực tiếp từ point hoặc dùng SUM/COUNT |
| Nhãn cửa sổ sớm hơn WHERE start | DATE_BIN căn theo origin, không căn theo WHERE | Kiểm tra timestamp đầu cửa sổ và dữ liệu đầu vào |
| Không có hàng ở khoảng trống | Dùng DATE_BIN thay vì DATE_BIN_GAPFILL | Xác định có cần tạo hàng cho cửa sổ trống không |
| Giá trị trống bị hiểu thành 0 | Client thay NULL bằng 0 | Giữ NULL hoặc điền có chủ đích bằng interpolate/locf |
| Query lỗi GROUP BY | Column không aggregate không có trong GROUP BY | Đưa tag/biểu thức vào GROUP BY hoặc tổng hợp nó |
| Báo cáo ngày lệch giờ địa phương | DATE_BIN căn theo UTC/epoch | Xem xét DATE_BIN_WALLCLOCK và timezone |
| Số nhóm tăng đột biến | Group theo tag cardinality cao | Bỏ chiều không cần, giới hạn time range |
| HAVING không lọc được nhóm như mong đợi | Dùng điều kiện trên dữ liệu thô hoặc alias không phù hợp | Viết lại điều kiện aggregate rõ trong HAVING |

## 16. Bài tập tự kiểm tra

### Bài A — Tổng hợp theo 5 phút

Yêu cầu: tính nhiệt độ trung bình mỗi 5 phút trong 1 giờ gần nhất.

**Đáp án:**

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1
ORDER BY 1;
```

### Bài B — Nhóm theo nhiều tag

Yêu cầu: tính nhiệt độ trung bình mỗi 10 phút theo site và device_id.

**Đáp án:**

```sql
SELECT
  DATE_BIN(INTERVAL '10 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '12 hours'
GROUP BY 1, site, device_id
ORDER BY window_start, site, device_id;
```

### Bài C — Lọc sau tổng hợp

Yêu cầu: chỉ trả các cửa sổ 15 phút có nhiệt độ trung bình trên 32°C.

**Đáp án:**

```sql
SELECT
  DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
  site,
  AVG(temperature_c) AS avg_temperature_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 day'
GROUP BY 1, site
HAVING AVG(temperature_c) > 32;
```

### Bài D — Cửa sổ trống

Yêu cầu: vì sao một khoảng 5 phút không có point không xuất hiện trong kết quả DATE_BIN thông thường?

**Đáp án:** DATE_BIN chỉ gán nhãn cho hàng có sẵn; không tự sinh hàng cho cửa sổ trống. Dùng DATE_BIN_GAPFILL với time bounds khi cần tạo các hàng có aggregate NULL.

### Bài E — Chọn số chiều tag

Yêu cầu: dashboard chỉ so sánh nhiệt độ trung bình giữa các site. Có nên GROUP BY device_id không?

**Đáp án:** Không cần. GROUP BY 1, site tạo một hàng cho mỗi cửa sổ/site; thêm device_id sẽ chia nhỏ kết quả theo từng thiết bị và làm thay đổi câu hỏi phân tích.

### Bài F — Trung bình có trọng số

Thiết bị A có 100 mẫu trung bình 20°C; thiết bị B có 10 mẫu trung bình 30°C. Vì sao AVG của hai giá trị trung bình không phải trung bình toàn bộ mẫu?

**Đáp án:** Hai nhóm có số mẫu khác nhau. Trung bình có trọng số theo số mẫu là (100 × 20 + 10 × 30) / 110 ≈ 20.91°C, không phải 25°C.

## 17. Checklist trước khi đưa truy vấn vào dashboard

- [ ] Đã xác định câu hỏi cần tổng hợp theo thời gian và tag nào.
- [ ] Đã chọn interval phù hợp với tần suất ingest và độ phân giải dashboard.
- [ ] Đã dùng DATE_BIN với origin nhất quán.
- [ ] Đã giới hạn time range trong WHERE.
- [ ] Đã đưa các tag cần phân nhóm vào GROUP BY.
- [ ] Đã không đưa tag cardinality cao vào nhóm nếu không cần thiết.
- [ ] Đã chọn đúng aggregate và hiểu cách xử lý NULL.
- [ ] Đã phân biệt WHERE với HAVING.
- [ ] Đã kiểm tra nhãn cửa sổ đầu/cuối có thể nằm ngoài time bounds hay không.
- [ ] Đã quyết định cách xử lý cửa sổ không có dữ liệu: giữ thiếu, gapfill, interpolate hay LOCF.
- [ ] Đã chọn UTC hay wall-clock timezone phù hợp với báo cáo.
- [ ] Không lấy AVG của AVG khi cần trung bình có trọng số.

## 18. Kết luận

Tổng hợp time-series trong InfluxDB 3 SQL kết hợp ba thành phần: **DATE_BIN()** đưa timestamp vào cửa sổ, **GROUP BY** xác định chiều thời gian và tag, còn các hàm như **AVG()**, **MIN()**, **MAX()**, **SUM()**, **COUNT()** tính chỉ số cho từng nhóm. WHERE giới hạn point trước khi tổng hợp; HAVING lọc kết quả nhóm sau khi tính. Khi cần cửa sổ trống, dùng DATE_BIN_GAPFILL và chỉ điền giá trị bằng INTERPOLATE/LOCF khi nghiệp vụ chấp nhận. Chọn đúng interval, origin, timezone và số chiều tag giúp dashboard phản ánh dữ liệu đúng mức chi tiết mà vẫn kiểm soát số nhóm và chi phí truy vấn.

### Tài liệu chính thức

- [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/).
- [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
