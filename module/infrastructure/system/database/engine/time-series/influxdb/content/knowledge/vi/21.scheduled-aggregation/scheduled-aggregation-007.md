# Lưu sum, count, min, max để tổng hợp tiếp đúng phép toán

> **Chương: Tổng hợp định kỳ.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này giải thích cách thiết kế dữ liệu tổng hợp định kỳ sao cho có thể tiếp tục rollup từ cửa sổ nhỏ lên cửa sổ lớn mà không làm sai kết quả. Trọng tâm là lưu bốn trạng thái cơ bản sum, count, min, max; hiểu phép toán cần dùng khi gộp các cửa sổ; và triển khai bằng Continuous Queries (CQ) trong InfluxDB 1.x hoặc Tasks/Flux trong InfluxDB 2.x.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao chỉ lưu average của từng cửa sổ không đủ để tính average chính xác cho cửa sổ lớn hơn.
2. Lưu sum, count, min, max cho từng field và từng time window.
3. Gộp nhiều cửa sổ nhỏ bằng đúng phép toán: cộng sum, cộng count, lấy min của min, lấy max của max.
4. Tính average tổng hợp bằng tổng sum chia tổng count.
5. Phân biệt count của giá trị field hiện diện với số mẫu kỳ vọng theo lịch thu thập.
6. Thiết kế schema rollup giữ nguyên timestamp window và các tag cần phân tích.
7. Tạo Continuous Query trong InfluxDB OSS 1.x để ghi trạng thái tổng hợp vào retention policy khác.
8. Tạo Task trong InfluxDB OSS 2.x bằng Flux aggregateWindow() và to().
9. Xử lý dữ liệu đến trễ, backfill, cửa sổ rỗng và chạy lại tác vụ.
10. Nhận biết các phép tổng hợp không thể gộp chính xác chỉ từ sum/count/min/max.

## 2. Vì sao phải lưu trạng thái tổng hợp?

Downsampling thường biến dữ liệu thô có tần suất cao thành dữ liệu ít điểm hơn để tiết kiệm dung lượng và tăng tốc truy vấn. Nhưng dữ liệu tổng hợp vẫn có thể cần được tổng hợp tiếp.

Ví dụ:

- Raw: một điểm mỗi 10 giây.
- Rollup cấp 1: tổng hợp mỗi 5 phút.
- Rollup cấp 2: tổng hợp mỗi 1 giờ.
- Rollup cấp 3: tổng hợp mỗi ngày.

Nếu cấp 1 chỉ lưu mean, cấp 2 không thể luôn tính đúng mean từ các mean con. Một cửa sổ 5 phút có 30 mẫu, cửa sổ khác có thể chỉ có 12 mẫu do thiết bị mất kết nối. Trung bình của hai mean không phản ánh đúng trọng số của từng mẫu.

Thay vì chỉ lưu một kết quả đã mất thông tin, hãy lưu các trạng thái đủ để phép tổng hợp cấp sau có thể kết hợp lại.

Với một field số trong một nhóm tag và một cửa sổ thời gian, lưu:

| Field rollup | Ý nghĩa |
|---|---|
| temperature_sum | Tổng các giá trị temperature hợp lệ trong cửa sổ |
| temperature_count | Số giá trị temperature không NULL được dùng để tính tổng |
| temperature_min | Giá trị nhỏ nhất trong cửa sổ |
| temperature_max | Giá trị lớn nhất trong cửa sổ |

Từ bốn giá trị này, hệ thống có thể tính lại tổng, số mẫu, min, max và average cho một cửa sổ lớn hơn mà không cần đọc toàn bộ raw points.

## 3. Bốn phép toán có thể kết hợp chính xác

Giả sử một cửa sổ chứa các giá trị hợp lệ:

\[
X = \{x_1, x_2, \ldots, x_n\}
\]

Trạng thái tổng hợp của cửa sổ là:

\[
S = \sum_{i=1}^{n} x_i
\]

\[
N = n
\]

\[
m = \min(x_1, x_2, \ldots, x_n)
\]

\[
M = \max(x_1, x_2, \ldots, x_n)
\]

Khi gộp nhiều cửa sổ con không chồng lấn, trạng thái tổng hợp mới được tính như sau:

\[
S_{\text{all}} = \sum_j S_j
\]

\[
N_{\text{all}} = \sum_j N_j
\]

\[
m_{\text{all}} = \min_j(m_j)
\]

\[
M_{\text{all}} = \max_j(M_j)
\]

Average chính xác của toàn bộ các mẫu:

\[
\bar{x}_{\text{all}} =
\begin{cases}
S_{\text{all}} / N_{\text{all}}, & N_{\text{all}} > 0 \\
\text{không xác định}, & N_{\text{all}} = 0
\end{cases}
\]

Bốn trạng thái này có tính kết hợp theo phép toán tương ứng. Vì thế có thể rollup theo nhiều tầng mà vẫn giữ kết quả đúng, miễn là các cửa sổ không bị đếm lặp và mỗi trạng thái đại diện cho cùng một field, tag group và time range đã xác định.

## 4. Ví dụ: average của average có thể sai

Giả sử cảm biến ghi nhiệt độ trong hai cửa sổ 5 phút:

| Cửa sổ | Các mẫu | Sum | Count | Min | Max | Mean |
|---|---|---:|---:|---:|---:|---:|
| 08:00–08:05 | 10, 20, 30 | 60 | 3 | 10 | 30 | 20 |
| 08:05–08:10 | 40, 50 | 90 | 2 | 40 | 50 | 45 |

Nếu lấy trung bình hai mean:

\[
(20 + 45) / 2 = 32.5
\]

Kết quả này sai vì cửa sổ đầu có ba mẫu, cửa sổ sau có hai mẫu.

Cách đúng là kết hợp trạng thái:

\[
S_{\text{all}} = 60 + 90 = 150
\]

\[
N_{\text{all}} = 3 + 2 = 5
\]

\[
m_{\text{all}} = \min(10, 40) = 10
\]

\[
M_{\text{all}} = \max(30, 50) = 50
\]

\[
\bar{x}_{\text{all}} = 150 / 5 = 30
\]

Kết quả average chính xác là 30. Nếu chỉ lưu hai mean là 20 và 45, không thể biết cửa sổ nào có nhiều mẫu hơn. Lưu sum và count giữ lại đủ thông tin để tính average có trọng số.

## 5. Ý nghĩa của count phải được xác định rõ

count trong rollup là số giá trị field hợp lệ được đưa vào phép tổng hợp, không mặc nhiên là số mẫu mà thiết bị đáng lẽ phải gửi.

Ví dụ một cảm biến được cấu hình gửi mỗi 10 giây. Trong cửa sổ 5 phút có thể kỳ vọng 30 mẫu. Nếu temperature_count = 24, có thể thiếu 6 mẫu, nhưng chỉ khi:

- Lịch gửi 10 giây được xác nhận.
- Không có khoảng bảo trì hoặc chủ động tắt cảm biến.
- Time range và timestamp precision đúng.
- Query không lọc mất mẫu.
- Retention chưa xóa raw points.
- Không có duplicate hoặc retry làm thay đổi cách đếm.

Do đó, temperature_count trả lời “có bao nhiêu giá trị temperature đã được tính”, còn lịch thu thập trả lời “có bao nhiêu mẫu đáng lẽ phải có”. Hai đại lượng có liên quan nhưng không đồng nghĩa.

### 5.1. Count theo từng field

Một point có thể có temperature_c nhưng không có humidity_pct. Vì vậy, count cần gắn với field:

- temperature_count đếm giá trị temperature.
- humidity_count đếm giá trị humidity.

Không dùng một count chung cho mọi field nếu nguồn có thể gửi field không đồng bộ hoặc field bị thiếu.

Trong InfluxQL, COUNT(field) đếm số giá trị field không NULL. Trong Flux, count() đếm số hàng trong mỗi input table. Hãy lọc đúng _field trước khi gọi count() để kết quả mang ý nghĩa tương ứng.

## 6. Thiết kế schema rollup

Một measurement rollup nên lưu các field trạng thái có tên rõ ràng và giữ các tag cần dùng để lọc, nhóm hoặc so sánh.

Ví dụ measurement sensor_environment_5m:

| time | site | device_id | temperature_sum | temperature_count | temperature_min | temperature_max |
|---|---|---|---:|---:|---:|---:|
| 08:05 | hcm | s01 | 60 | 3 | 10 | 30 |
| 08:10 | hcm | s01 | 90 | 2 | 40 | 50 |
| 08:05 | hcm | s02 | 69 | 3 | 21 | 25 |
| 08:10 | hcm | s02 | 48 | 2 | 23 | 25 |

Trong schema này:

- time đại diện cho ranh giới của cửa sổ, cần thống nhất giữa mọi tầng rollup.
- site và device_id giữ danh tính nhóm.
- Các field sum/count/min/max có kiểu dữ liệu nhất quán.
- Mỗi measurement hoặc bucket/RP có thể giữ một độ phân giải và retention riêng.

### 6.1. Không bỏ tag khi ghi dữ liệu tổng hợp

Nếu rollup gộp tất cả thiết bị vào một điểm mà không giữ device_id, sau này không thể tính lại min/max/sum riêng cho từng thiết bị. Tương tự, nếu cần báo cáo theo site mà rollup đã loại site, dữ liệu đó không thể khôi phục chiều phân tích.

Chỉ bỏ tag khi chắc chắn mọi truy vấn ở tầng sau không cần chiều đó. Ngược lại, giữ mọi tag có thể làm cardinality tăng; hãy chọn các chiều thực sự cần cho báo cáo.

### 6.2. Đặt tên field phản ánh phép toán

Tên field cần cho biết đó là trạng thái nào:

- temperature_sum không phải temperature trung bình.
- temperature_count không phải số thiết bị.
- temperature_min là min của các raw values trong cửa sổ.
- temperature_max là max của các raw values trong cửa sổ.

Không đặt tên tất cả là temperature rồi phụ thuộc vào tài liệu ngoài để nhớ ý nghĩa. Rollup có thể được dùng bởi dashboard, task khác hoặc pipeline sau nhiều tháng.

## 7. Bảng quy tắc gộp từ cửa sổ nhỏ lên cửa sổ lớn

| Trạng thái ở cửa sổ nhỏ | Phép toán ở cửa sổ lớn | Lý do |
|---|---|---|
| sum | SUM(sum) | Tổng của các tổng bằng tổng toàn bộ mẫu |
| count | SUM(count) | Tổng số mẫu là tổng số mẫu của các cửa sổ con |
| min | MIN(min) | Min toàn tập là min trong các min con |
| max | MAX(max) | Max toàn tập là max trong các max con |
| mean | SUM(sum) / SUM(count) | Cần trọng số là số mẫu từng cửa sổ |

Ví dụ một rollup 1 giờ được tạo từ 12 cửa sổ 5 phút:

- hour_sum = SUM(temperature_sum)
- hour_count = SUM(temperature_count)
- hour_min = MIN(temperature_min)
- hour_max = MAX(temperature_max)
- hour_mean = hour_sum / hour_count

Không tính hour_min = MIN(temperature_sum) hoặc hour_max = MAX(temperature_sum). Đó là các field khác ý nghĩa và cho kết quả sai.

## 8. InfluxDB OSS 1.x: Continuous Query lưu trạng thái tổng hợp

Trong InfluxDB 1.x, Continuous Query (CQ) là InfluxQL query được chạy tự động theo lịch và ghi kết quả vào measurement đích. CQ yêu cầu:

- Có ít nhất một hàm tổng hợp trong SELECT.
- Có INTO để ghi kết quả.
- Có GROUP BY time() để chia cửa sổ.
- Thường nhóm thêm tag để giữ từng series hoặc chiều phân tích.

### 8.1. Chuẩn bị retention policy

Ví dụ database sensors có raw data giữ 7 ngày và rollup giữ 90 ngày:

```sql
CREATE DATABASE "sensors";

CREATE RETENTION POLICY "raw_7d"
ON "sensors"
DURATION 7d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "sensors"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "sensors"
DURATION 730d
REPLICATION 1;
```

Ví dụ trên minh họa InfluxDB OSS 1.x đơn nút; REPLICATION 1 không tạo replica trên một instance OSS. Hãy kiểm tra RP đã tồn tại và chọn đúng RP mặc định trước khi ghi dữ liệu.

### 8.2. Tạo CQ 5 phút lưu đủ bốn trạng thái

```sql
CREATE CONTINUOUS QUERY "cq_sensor_5m_state"
ON "sensors"
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max"
  INTO "rollup_90d"."sensor_5m"
  FROM "raw_7d"."sensor_environment"
  GROUP BY time(5m), *
END;
```

Giải thích:

- CQ chạy tự động trên database sensors.
- GROUP BY time(5m) tạo các cửa sổ 5 phút.
- GROUP BY * giữ các tag của nguồn trong kết quả rollup.
- SUM, COUNT, MIN, MAX tạo bốn trạng thái cho field temperature.
- INTO "rollup_90d"."sensor_5m" ghi kết quả vào measurement sensor_5m trong RP 90 ngày.
- Source và destination có RP tách biệt để raw và rollup có retention khác nhau.

Nếu bỏ GROUP BY *, các tag nguồn có thể bị chuyển thành field trong dữ liệu INTO. Khi cần giữ tag để tiếp tục group theo thiết bị/site, hãy chỉ rõ tag grouping.

### 8.3. CQ 1 giờ lấy đầu vào từ rollup 5 phút

CQ thứ hai dùng các trạng thái đã lưu ở cấp 5 phút:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1h_state"
ON "sensors"
RESAMPLE EVERY 1h FOR 2h
BEGIN
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_5m"
  GROUP BY time(1h), *
END;
```

CQ cấp giờ chạy mỗi giờ và xem lại hai giờ gần nhất. Việc resample giúp lần chạy sau có thể tính lại một bucket giờ nếu CQ 5 phút upstream ghi trễ hoặc có dữ liệu đến muộn. Chọn FOR theo độ trễ thực tế; vùng resample lớn hơn làm tăng lượng dữ liệu được đọc lại.

Đây là điểm quan trọng của hierarchical aggregation:

- Sum của giờ là sum của các sum 5 phút.
- Count của giờ là sum của các count 5 phút.
- Min của giờ là min của các min 5 phút.
- Max của giờ là max của các max 5 phút.

Không gọi MEAN("temperature_mean") trên các mean 5 phút nếu số mẫu trong từng cửa sổ khác nhau.

### 8.4. Tính mean từ trạng thái 1 giờ

Có thể tính mean khi đọc dữ liệu rollup:

```sql
SELECT
  SUM("temperature_sum") / SUM("temperature_count")
    AS "temperature_mean"
FROM "rollup_2y"."sensor_1h"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY time(1d), "site", "device_id";
```

Ở đây SUM(sum) / SUM(count) tạo weighted average từ các trạng thái con. Nếu temperature_count bằng 0 hoặc không có giá trị, mean không xác định; không thay bằng 0.

### 8.5. CQ chạy khi nào?

CQ cơ bản chạy theo ranh giới thời gian của GROUP BY time(). Với cửa sổ 5 phút, CQ thực thi mỗi 5 phút và xử lý khoảng thời gian gần nhất tương ứng. InfluxDB tự tạo time range khi CQ chạy; không cần tự thêm WHERE time vào CQ cơ bản. Time range do người dùng thêm trong WHERE của CQ cơ bản bị bỏ qua.

Nếu cần chạy thường xuyên hơn hoặc đọc lại các cửa sổ trước để bù dữ liệu đến trễ, dùng advanced syntax:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_5m_resample"
ON "sensors"
RESAMPLE EVERY 5m FOR 15m
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max"
  INTO "rollup_90d"."sensor_5m"
  FROM "raw_7d"."sensor_environment"
  GROUP BY time(5m), *
END;
```

EVERY 5m đặt lịch chạy mỗi 5 phút; FOR 15m cho CQ xem lại 15 phút gần nhất. Điều này cho phép các bucket trước được tính lại nếu dữ liệu đến trễ trong khoảng resample. FOR phải đủ dài, ít nhất bằng execution interval hoặc GROUP BY interval theo quy tắc của CQ.

Không tạo hai CQ có cùng output/field nhưng lịch và phạm vi chồng nhau nếu chưa có kế hoạch điều phối. Nếu nhiều tác vụ ghi vào cùng measurement, cùng tag set, timestamp và field, kết quả có thể ghi đè lẫn nhau theo duplicate point semantics của TSM.

### 8.6. Backfill dữ liệu lịch sử

CQ cơ bản xử lý dữ liệu realtime; không tự động quét toàn bộ lịch sử trước khi CQ được tạo. Để tạo rollup cho dữ liệu cũ, chạy một SELECT INTO một lần với time range cụ thể:

```sql
SELECT
  SUM("temperature_c") AS "temperature_sum",
  COUNT("temperature_c") AS "temperature_count",
  MIN("temperature_c") AS "temperature_min",
  MAX("temperature_c") AS "temperature_max"
INTO "rollup_90d"."sensor_5m"
FROM "raw_7d"."sensor_environment"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-07T00:00:00Z'
GROUP BY time(5m), *;
```

Chạy backfill theo từng đoạn thời gian nếu khối lượng lớn. Tránh chạy đồng thời backfill và CQ realtime trên cùng phạm vi nếu chưa kiểm soát được việc ghi trùng và cập nhật lại kết quả.

## 9. InfluxDB OSS 2.x: Task với Flux

InfluxDB OSS 2.x sử dụng Task để tự động chạy Flux script theo lịch. Một Task thường có ba phần:

1. Nguồn dữ liệu: from(), range() và filter().
2. Xử lý: aggregateWindow() hoặc các phép biến đổi Flux.
3. Đích: to() ghi kết quả vào bucket khác.

### 9.1. Cấu hình lịch Task

Task có thể chạy theo every hoặc biểu thức cron; hai tùy chọn này loại trừ nhau. offset trì hoãn thời điểm thực thi nhưng giữ nguyên time range của task, hữu ích khi dữ liệu có thể đến trễ.

Ví dụ:

```flux
option task = {
    name: "sensor-5m-statistics",
    every: 5m,
    offset: 2m,
}
```

Task được lên lịch mỗi 5 phút, thực thi trễ 2 phút để có thêm thời gian nhận dữ liệu. Task scheduler không cam kết tác vụ luôn bắt đầu chính xác tại thời điểm lịch; cần theo dõi task run logs và xử lý lần chạy thất bại.

### 9.2. Tạo bốn nhánh aggregateWindow

Giả sử raw data nằm trong bucket sensors_raw, measurement sensor_environment, field temperature_c, tags site và device_id. Task dưới đây tính đủ bốn trạng thái:

```flux
option task = {
    name: "sensor-5m-statistics",
    every: 5m,
    offset: 2m,
}

data =
    from(bucket: "sensors_raw")
        |> range(start: -task.every)
        |> filter(fn: (r) =>
            r._measurement == "sensor_environment" and
            r._field == "temperature_c"
        )

sumRows =
    data
        |> aggregateWindow(every: 5m, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_sum",
        }))

countRows =
    data
        |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_count",
        }))

minRows =
    data
        |> aggregateWindow(every: 5m, fn: min, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_min",
        }))

maxRows =
    data
        |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_max",
        }))

union(tables: [sumRows, countRows, minRows, maxRows])
    |> to(
        bucket: "sensors_rollup",
        org: "my-org",
        tagColumns: ["site", "device_id"],
    )
```

Giải thích:

- range(start: -task.every) đọc khoảng dữ liệu gần nhất theo lịch task.
- filter() chỉ chọn measurement và field cần tổng hợp.
- aggregateWindow() chia dữ liệu thành cửa sổ 5 phút và chạy hàm trên từng cửa sổ.
- sum, count, min, max tạo bốn nhánh riêng.
- map() đổi _measurement và _field để lưu rõ trạng thái.
- union() ghép bốn nhánh thành một stream.
- to() ghi kết quả vào bucket rollup.
- tagColumns cần liệt kê các tag muốn giữ. Nếu nguồn có thêm tag như region hoặc rack, thêm chúng vào danh sách.

Trong Flux, from() trả dữ liệu theo các table group thường được phân biệt bởi measurement, field và tag set. Không gom các thiết bị vào một group chung nếu muốn rollup riêng theo từng thiết bị.

### 9.3. Timestamp của aggregateWindow

aggregateWindow() mặc định dùng _stop của cửa sổ làm giá trị _time cho kết quả tổng hợp. Vì vậy, một cửa sổ 08:00–08:05 thường được gắn timestamp 08:05. Cần giữ quy ước này nhất quán giữa các tầng rollup.

Nếu đổi timeSrc hoặc dùng timestamp đầu cửa sổ ở một task nhưng timestamp cuối cửa sổ ở task khác, các điểm có thể lệch bucket khi truy vấn hoặc rollup tiếp. Hãy chọn một quy ước và áp dụng xuyên suốt.

### 9.4. Tạo Task

Lưu Flux script thành file, ví dụ sensor-5m-statistics.flux, sau đó tạo Task:

```bash
influx task create --file sensor-5m-statistics.flux
```

CLI sử dụng cấu hình host, organization và token hiện tại; nếu chưa có, truyền các tùy chọn kết nối phù hợp. Có thể quản lý task bằng UI hoặc API. Token cần quyền đọc bucket nguồn và ghi bucket đích.

### 9.5. Rollup 1 giờ từ bucket 5 phút

Task cấp hai đọc các field trạng thái từ bucket sensors_rollup:

```flux
option task = {
    name: "sensor-1h-statistics",
    every: 1h,
    offset: 5m,
}

data =
    from(bucket: "sensors_rollup")
        |> range(start: -task.every)
        |> filter(fn: (r) =>
            r._measurement == "sensor_environment_5m"
        )

sumRows =
    data
        |> filter(fn: (r) => r._field == "temperature_sum")
        |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_sum",
        }))

countRows =
    data
        |> filter(fn: (r) => r._field == "temperature_count")
        |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_count",
        }))

minRows =
    data
        |> filter(fn: (r) => r._field == "temperature_min")
        |> aggregateWindow(every: 1h, fn: min, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_min",
        }))

maxRows =
    data
        |> filter(fn: (r) => r._field == "temperature_max")
        |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_max",
        }))

union(tables: [sumRows, countRows, minRows, maxRows])
    |> to(
        bucket: "sensors_hourly",
        org: "my-org",
        tagColumns: ["site", "device_id"],
    )
```

Ở cấp giờ:

- Sum được tổng hợp bằng sum.
- Count cũng được tổng hợp bằng sum, vì mỗi điểm count là số mẫu trong một cửa sổ 5 phút.
- Min được tổng hợp bằng min.
- Max được tổng hợp bằng max.

Không dùng mean cho field temperature_sum hoặc temperature_count. Không dùng sum cho field temperature_min hay temperature_max.

## 10. Task schedule, time range và dữ liệu đến trễ

Ba khái niệm cần tách riêng:

| Thành phần | Vai trò |
|---|---|
| every hoặc cron | Quy định khi task được lên lịch chạy |
| range() | Quy định dữ liệu đầu vào mà task đọc |
| aggregateWindow(every:) | Quy định kích thước các cửa sổ tổng hợp |

Ví dụ Task chạy mỗi giờ nhưng aggregateWindow(every: 5m) có thể tính 12 cửa sổ 5 phút trong time range một giờ. Lịch chạy không tự quyết định kích thước bucket.

### 10.1. Offset để chờ dữ liệu đến trễ

Nếu thiết bị gửi dữ liệu qua mạng di động, dữ liệu có thể đến chậm vài phút. Task chạy ngay tại ranh giới thời gian có thể chưa thấy đủ điểm của cửa sổ vừa kết thúc.

Dùng offset để trì hoãn thực thi:

```flux
option task = {
    name: "sensor-hourly-late-data",
    every: 1h,
    offset: 10m,
}
```

Offset trì hoãn lúc chạy và giữ time range ban đầu của task. Nó không thay thế việc chọn range() đủ rộng. Nếu dữ liệu có thể đến muộn 30 phút nhưng task chỉ chạy lại cửa sổ 5 phút, các điểm đến muộn vẫn có thể bị bỏ sót.

### 10.2. Reprocess và idempotence

Nếu cần sửa các rollup đã tạo, có thể chạy lại một khoảng thời gian. Khi output dùng cùng measurement, tag set, timestamp và field key, ghi lại kết quả xác định có thể cập nhật field của point tương ứng trong TSM.

Để reprocess an toàn:

- Dùng cùng time window boundaries.
- Dùng cùng tag dimensions và field names.
- Đảm bảo một cửa sổ không bị tính hai lần trong cùng phép cộng.
- Không cộng chồng các rollup cũ vào chính chúng.
- Tránh hai task khác nhau ghi kết quả cạnh tranh vào cùng field và timestamp.
- Kiểm tra lại một số cửa sổ trước/sau khi chạy lại.

Idempotence có nghĩa chạy lại cùng phép tính trên cùng raw range tạo ra cùng trạng thái đích; nó không có nghĩa mọi thao tác cộng thêm vào dữ liệu cũ đều an toàn.

## 11. Cửa sổ rỗng và dữ liệu thiếu

Không có point trong một cửa sổ khác với một cửa sổ có sum bằng 0.

Ví dụ:

- Không có điểm temperature: không có mẫu để tính.
- Có hai điểm -2 và 2: sum bằng 0, count bằng 2.
- Có một điểm 0: sum bằng 0, count bằng 1.

Ba tình huống có cùng sum bằng 0 nhưng count và ý nghĩa dữ liệu khác nhau.

Trong InfluxQL CQ cơ bản, nếu không có dữ liệu trong time interval, CQ không ghi kết quả cho interval đó. Trong Flux, aggregateWindow(createEmpty: false) không tạo bảng kết quả cho các cửa sổ rỗng. Nếu cần biểu diễn missing interval, phải thiết kế riêng logic gap filling và quality state.

Không tự động dùng fill(0) cho mọi rollup. Nếu không có dữ liệu, ghi 0 có thể khiến dashboard hiểu nhầm rằng cảm biến đã đo được zero. Hãy giữ khoảng trống hoặc ghi một trạng thái quality riêng nếu cần phân biệt no_sample, sensor_error và measured_zero.

## 12. Những phép tổng hợp không thể gộp chỉ bằng sum/count/min/max

Bốn trạng thái trong bài đủ để tính chính xác sum, count, min, max và mean. Chúng không đủ để tính chính xác mọi thống kê khác.

| Đại lượng cần ở cấp cao | Có thể suy ra từ sum/count/min/max? | Ghi chú |
|---|---|---|
| Sum | Có | Cộng các sum con |
| Count | Có | Cộng các count con |
| Min | Có | Min của các min con |
| Max | Có | Max của các max con |
| Mean | Có | Sum tổng chia count tổng |
| Median | Không | Cần raw values hoặc cấu trúc phân phối phù hợp |
| Percentile | Không | Không thể lấy percentile của các percentile con để ra percentile tổng |
| Distinct count | Không | Tổng distinct count con có thể đếm trùng cùng một giá trị giữa các cửa sổ |
| Variance/stddev | Không chỉ từ bốn trạng thái | Cần thêm trạng thái đủ như count, sum, sum of squares hoặc thuật toán mergeable ổn định |
| Histogram | Có điều kiện | Cần giữ counts theo cùng bins và quy tắc biên nhất quán |

Nếu cần percentile ở nhiều cấp, cân nhắc giữ histogram hoặc sketch có khả năng merge theo thư viện/phương pháp được chọn. Không giả định P95_hour = MAX(P95_5m) hoặc mean của các P95 con.

Với variance/stddev, không nên chỉ giữ min/max và mean. Nếu cần tính chính xác và ổn định, hãy chọn thuật toán trạng thái có thể merge (ví dụ Welford/Chan) và lưu đủ count, mean và M2 theo định nghĩa của thuật toán.

## 13. Counter metrics cần semantics riêng

Không phải field số nào cũng nên tổng hợp bằng sum.

Ví dụ requests_total là counter tích lũy từ lúc process khởi động. Nếu đọc các giá trị 100, 110, 125 rồi cộng lại thành 335, kết quả không phải số request phát sinh trong khoảng; counter đã chứa tổng tích lũy.

Với counter, thường cần tính delta/increase giữa các lần quan sát, xử lý reset khi process restart, sau đó mới tổng hợp delta theo time window. Không dùng công thức sum raw counter values thay cho increase.

Đối với gauge như nhiệt độ, CPU utilization hoặc queue depth, sum có thể hữu ích cho một số phân tích nhưng mean/min/max thường có ý nghĩa trực quan hơn. Hãy xác định semantics metric trước khi chọn trạng thái rollup.

## 14. Retention và thứ tự chạy các tầng rollup

Một pipeline thường có các tầng:

| Tầng | Ví dụ độ phân giải | Retention minh họa | Vai trò |
|---|---:|---:|---|
| Raw | 10 giây | 7 ngày | Điều tra chi tiết |
| Rollup 1 | 5 phút | 90 ngày | Dashboard vận hành |
| Rollup 2 | 1 giờ | 2 năm | Phân tích xu hướng |
| Rollup 3 | 1 ngày | 5 năm | Báo cáo dài hạn |

Đảm bảo:

- Raw data còn tồn tại đủ lâu để CQ/Task đọc và hoàn tất.
- Tầng rollup trước phải ghi xong trước khi tầng sau đọc dữ liệu.
- Task downstream có thể có offset lớn hơn để đợi upstream hoàn tất.
- Có lịch backfill khi task lỗi hoặc bị dừng.
- Retention của bucket/RP đích đủ dài cho mục tiêu phân tích.

Nếu raw retention chỉ 24 giờ nhưng task downsampling ngừng 3 ngày, raw data có thể hết hạn trước khi được tổng hợp. Cần cảnh báo task failures và khoảng trễ giữa các tầng.

## 15. Kiểm chứng kết quả rollup

Không chỉ kiểm tra task báo success. Hãy đối chiếu kết quả với raw data trên một số time windows.

### 15.1. Kiểm tra count và sum

Với một thiết bị và một cửa sổ:

- Query raw points trong cửa sổ.
- Tính sum và count trực tiếp.
- Query rollup cùng timestamp/tag.
- So sánh sum/count.

### 15.2. Kiểm tra min và max

Chọn các cửa sổ có cả giá trị âm/dương, outlier và dữ liệu thưa. So sánh min/max raw với rollup để phát hiện sai group key hoặc field filter.

### 15.3. Kiểm tra average có trọng số

Tính:

\[
\text{mean}_{raw} = \frac{\sum x_i}{N}
\]

và:

\[
\text{mean}_{rollup} =
\frac{\sum_j S_j}{\sum_j N_j}
\]

Hai kết quả phải khớp trong sai số số thực phù hợp. Nếu dùng mean của các mean con, kiểm tra sẽ lộ sai số khi số mẫu giữa các cửa sổ khác nhau.

### 15.4. Kiểm tra ranh giới cửa sổ

Dùng các point đúng tại biên 08:05:00Z để xác nhận chúng chỉ thuộc một window. So sánh timestamp output giữa CQ và Task, vì InfluxQL time buckets và Flux aggregateWindow có cách biểu diễn timestamp đầu/cuối cửa sổ khác nhau nếu cấu hình khác.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Average cấp giờ sai | Lấy mean của các mean 5 phút không trọng số | Lưu sum/count và tính sum tổng chia count tổng |
| Count cấp giờ thấp hoặc cao bất thường | Count không lọc đúng field hoặc đếm nhầm nhiều field | Lọc field riêng và dùng count tương ứng |
| Min/max cấp cao sai | Dùng min/max của field sum hoặc mean | Lấy min của các min, max của các max |
| Mất tag trong CQ output | Không group theo tag | Dùng GROUP BY time(...), * hoặc liệt kê tag |
| Task ghi tất cả thiết bị thành một series | Group key bị xóa trước aggregate | Giữ tag columns cần thiết xuyên suốt pipeline |
| Rollup có timestamp lệch | Cửa sổ/timeSrc không nhất quán | Chuẩn hóa window alignment và timestamp output |
| Dữ liệu đến trễ không được tính | Task/CQ chỉ xử lý cửa sổ vừa đóng | Dùng offset/resample FOR và chạy lại khoảng cần thiết |
| Không có rollup cho cửa sổ rỗng | Không có dữ liệu đầu vào | Đây là hành vi bình thường; không mặc định điền 0 |
| Task chạy thất bại nhưng raw sắp hết retention | Lịch task hoặc downstream chậm | Cảnh báo lỗi, kéo dài raw retention hoặc backfill sớm |
| Backfill làm tổng bị nhân đôi | Gộp kết quả cũ với chính rollup cũ thay vì ghi lại đúng point identity | Dùng source raw, xác định lại window và output |
| Sum counter quá lớn | Cộng các giá trị counter tích lũy | Tính increase/delta có xử lý reset trước khi rollup |
| Percentile cấp ngày sai | Gộp percentile con bằng mean/max | Dùng raw hoặc mergeable histogram/sketch |

## 17. Bài tập thực hành có lời giải

### Bài tập 1 — Gộp hai cửa sổ

Cửa sổ A có sum=120, count=10, min=4, max=20. Cửa sổ B có sum=40, count=2, min=15, max=25. Hãy tính trạng thái gộp.

**Lời giải:**

- Sum = 120 + 40 = 160.
- Count = 10 + 2 = 12.
- Min = min(4, 15) = 4.
- Max = max(20, 25) = 25.
- Mean = 160 / 12 = 13.3333...

### Bài tập 2 — Vì sao mean của mean sai?

Cửa sổ A có mean=10 và count=100. Cửa sổ B có mean=20 và count=1. Tính mean tổng.

**Lời giải:**

- Sum A = 10 × 100 = 1000.
- Sum B = 20 × 1 = 20.
- Count tổng = 101.
- Mean tổng = 1020 / 101 ≈ 10.099.

Mean đơn giản (10 + 20) / 2 = 15 là sai.

### Bài tập 3 — Chọn phép toán cho từng trạng thái

Khi gộp 12 cửa sổ 5 phút thành một giờ, chọn phép toán đúng.

**Đáp án:**

- sum: SUM.
- count: SUM.
- min: MIN.
- max: MAX.
- mean: SUM(sum) / SUM(count).

### Bài tập 4 — Count không bằng số mẫu kỳ vọng

Thiết bị gửi mỗi 10 giây nhưng count của cửa sổ 5 phút là 24.

**Đáp án:** count nói có 24 giá trị field được tính. Chỉ có thể kết luận thiếu 6 mẫu nếu lịch gửi, time range, trạng thái thiết bị và điều kiện lọc đều đã được xác nhận.

### Bài tập 5 — Cửa sổ có sum bằng 0

Một cửa sổ có hai giá trị -5 và +5. Cửa sổ khác không có point. Cả hai có thể cùng hiển thị sum=0 không?

**Đáp án:** không nên biểu diễn giống nhau. Cửa sổ thứ nhất có sum=0 và count=2; cửa sổ thứ hai không có trạng thái tổng hợp vì không có mẫu. Không fill 0 nếu chưa xác định ý nghĩa.

### Bài tập 6 — CQ có cần WHERE time không?

**Đáp án:** CQ cơ bản tự tạo time range khi chạy. Time range tự chỉ định trong WHERE của CQ cơ bản bị bỏ qua. Dùng RESAMPLE EVERY/FOR nếu cần thay đổi lịch và vùng thời gian xử lý; dùng SELECT INTO riêng để backfill.

### Bài tập 7 — Flux Task chạy mỗi giờ, aggregateWindow 5 phút

Task sẽ tạo bao nhiêu cửa sổ nếu range bao phủ đủ một giờ?

**Đáp án:** 12 cửa sổ 5 phút. every của task là lịch chạy; aggregateWindow(every: 5m) là độ rộng cửa sổ.

### Bài tập 8 — Dữ liệu đến trễ

Một cảm biến có thể gửi muộn 8 phút. Task chạy ngay tại ranh giới 5 phút có thể bỏ sót dữ liệu không?

**Đáp án:** có. Dùng offset đủ để chờ dữ liệu đến, hoặc reprocess cửa sổ trước với phạm vi phù hợp. Kiểm tra task logs và chạy backfill nếu dữ liệu đến sau thời gian resample.

### Bài tập 9 — Percentile cấp giờ

Có thể lấy P95 giờ bằng cách lấy trung bình P95 của 12 cửa sổ 5 phút không?

**Đáp án:** không. Percentile không có tính kết hợp đơn giản như sum/count/min/max. Cần raw data hoặc histogram/sketch có thể merge.

### Bài tập 10 — Counter tăng từ 100 lên 125

Có nên lưu sum=225 cho hai lần quan sát counter?

**Đáp án:** không nếu mục tiêu là số sự kiện phát sinh. Cần tính delta/increase, xử lý counter reset, rồi tổng hợp các delta.

## 18. Checklist triển khai rollup nhiều tầng

- [ ] Đã xác định field là gauge, counter hay event count.
- [ ] Đã định nghĩa count là số giá trị field hợp lệ.
- [ ] Đã lưu sum và count riêng cho từng field cần tính average.
- [ ] Đã lưu min và max của raw values trong mỗi cửa sổ.
- [ ] Tầng tiếp theo dùng SUM(sum), SUM(count), MIN(min), MAX(max).
- [ ] Mean được tính từ tổng sum chia tổng count.
- [ ] Không dùng mean của mean khi count các cửa sổ khác nhau.
- [ ] Đã giữ tag dimensions cần cho báo cáo ở các tầng sau.
- [ ] Đã thống nhất timestamp đại diện cửa sổ.
- [ ] CQ có GROUP BY time() và tag grouping phù hợp.
- [ ] Flux Task lọc đúng measurement/field và giữ group key.
- [ ] Task offset/resample phù hợp với độ trễ dữ liệu.
- [ ] Có quy trình backfill khi tác vụ lỗi hoặc dữ liệu đến muộn.
- [ ] Raw retention đủ dài để các tầng downstream xử lý.
- [ ] Không fill 0 cho cửa sổ không có dữ liệu nếu zero là giá trị đo hợp lệ.
- [ ] Đã xác định cách xử lý median, percentile, distinct count và variance.
- [ ] Đã kiểm thử sum/count/min/max/mean trên raw sample.
- [ ] Có giám sát task/CQ, số cửa sổ được ghi và thời điểm chạy cuối.
- [ ] Tránh hai tác vụ cạnh tranh ghi cùng output field/time/tag.
- [ ] Có tài liệu về schema và semantics của từng field rollup.

## 19. Phạm vi phiên bản

Bài này tập trung vào scheduled aggregation của InfluxDB 1.x và 2.x:

- **InfluxDB OSS 1.x:** dùng InfluxQL Continuous Queries, GROUP BY time(), INTO, retention policy và advanced RESAMPLE EVERY/FOR.
- **InfluxDB OSS 2.x:** dùng Flux Tasks với option task, range(), aggregateWindow() và to() để ghi sang bucket rollup.
- **InfluxDB 3:** có query/storage engine và cơ chế xử lý khác; không áp dụng nguyên xi CQ/Flux Task của 1.x/2.x cho Core. Khi triển khai scheduled processing trên 3.x, kiểm tra sản phẩm, edition và tài liệu đúng phiên bản.

Tài liệu InfluxData OSS 1.x và 2.x có thể mô tả các phiên bản cũ hơn. Kiểm tra release, Flux version, CLI version và task service thực tế trước khi đưa script vào production.

## 20. Kết luận

Rollup nhiều tầng chỉ chính xác khi lưu trạng thái có thể kết hợp lại. Với mỗi field và mỗi cửa sổ, lưu sum, count, min, max. Khi gộp các cửa sổ nhỏ, cộng các sum, cộng các count, lấy min của các min và max của các max. Average phải được tính bằng tổng sum chia tổng count; trung bình đơn giản của các average con chỉ đúng khi các cửa sổ có cùng số mẫu.

Trong InfluxDB 1.x, Continuous Query tạo rollup bằng InfluxQL và ghi qua INTO. Trong InfluxDB 2.x, Task dùng Flux để đọc, aggregateWindow và ghi sang bucket đích. Cả hai cần giữ đúng tag dimensions, timestamp window, xử lý dữ liệu đến trễ và có kế hoạch backfill. Không có dữ liệu trong một cửa sổ không có nghĩa sum bằng zero; các thống kê như percentile, distinct count và variance cần trạng thái khác nếu muốn rollup chính xác.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1.x — Downsample and retain data, Continuous Query và downsampling qua retention policy: https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/
2. InfluxDB OSS 1.x — InfluxQL Continuous Queries, lịch chạy, GROUP BY time, RESAMPLE EVERY/FOR, tag preservation và backfill: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB OSS 1.x — InfluxQL functions, semantics của COUNT, SUM, MIN và MAX: https://docs.influxdata.com/influxdb/v1/query_language/functions/
4. InfluxDB OSS 2.x — Get started with InfluxDB tasks, task options, range, aggregateWindow và to: https://docs.influxdata.com/influxdb/v2/process-data/get-started/
5. InfluxDB OSS 2.x — Task configuration options, every, cron và offset: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
6. InfluxDB OSS 2.x — Downsample data in an InfluxDB task, task downsampling và late data: https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/
7. Flux — aggregateWindow() function, timeSrc, createEmpty và aggregate function: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/
8. Flux — to() function, cấu trúc output và tag columns: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/outputs/to/
9. InfluxDB OSS 2.x — Create a task, tạo Task bằng API: https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/
