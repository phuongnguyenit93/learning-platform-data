# Hàm selector lấy giá trị đầu, cuối cùng timestamp liên quan

> **Chương: SQL thời gian (3.x).** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, tập trung vào cách truy vấn dữ liệu chuỗi thời gian trong InfluxDB 3 Core bằng SQL. Nội dung giải thích hai selector `selector_first()` và `selector_last()`, cách chúng chọn hàng theo timestamp, cách lấy cả giá trị lẫn thời điểm của hàng được chọn, và cách kết hợp chúng với `WHERE`, `GROUP BY` và `DATE_BIN()`.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt selector với aggregate thông thường như `MIN()`, `MAX()` và `AVG()`.
2. Dùng `selector_first(expression, timestamp)` để lấy giá trị ở hàng có timestamp sớm nhất.
3. Dùng `selector_last(expression, timestamp)` để lấy giá trị ở hàng có timestamp muộn nhất.
4. Trích xuất hai thuộc tính `time` và `value` từ struct mà selector trả về.
5. Hiểu selector hoạt động trên tập hàng đã lọc và trên từng nhóm `GROUP BY`.
6. Lấy điểm đầu/cuối theo từng thiết bị, site hoặc loại cảm biến.
7. Phân biệt timestamp của điểm được chọn với nhãn thời gian của cửa sổ `DATE_BIN()`.
8. Tránh nhầm SQL selector với `FIRST()`/`LAST()` của InfluxQL và `first_value()`/`last_value()` của SQL.
9. Thiết kế truy vấn có time range rõ ràng, group key phù hợp và kết quả dễ dùng trong dashboard/API.

## 2. Selector trong SQL InfluxDB 3 Core là gì?

Selector là hàm chọn một hàng đại diện trong một tập dữ liệu theo một tiêu chí. Với dữ liệu chuỗi thời gian, điểm quan trọng là selector trả về **cả thời gian và giá trị của hàng được chọn**.

InfluxDB 3 Core cung cấp:

| Hàm | Tiêu chí chọn | Giá trị trả về |
|---|---|---|
| `selector_first(expression, timestamp)` | Hàng đầu tiên khi sắp theo timestamp tăng dần | Struct gồm timestamp và giá trị của expression |
| `selector_last(expression, timestamp)` | Hàng cuối cùng khi sắp theo timestamp tăng dần | Struct gồm timestamp và giá trị của expression |

Hai hàm có hai đối số:

- `expression`: cột hoặc biểu thức cần lấy giá trị.
- `timestamp`: cột hoặc biểu thức thời gian dùng để xác định thứ tự.

Ví dụ, nếu một thiết bị ghi nhiệt độ tại 08:00, 08:05 và 08:10 thì:

- `selector_first(temperature_c, time)` chọn giá trị ở 08:00.
- `selector_last(temperature_c, time)` chọn giá trị ở 08:10.

Selector không chọn nhiệt độ nhỏ nhất/lớn nhất. Nó chọn theo **thời gian**. Nếu cần giá trị cực trị và timestamp tương ứng, đó là bài toán của `selector_min()` hoặc `selector_max()`.

## 3. Struct kết quả có hai thuộc tính time và value

Mỗi selector trả về một Arrow struct, có thể hình dung tương tự object:

```text
{
  time: 2026-12-07T08:00:00Z,
  value: 27.2
}
```

Vì kết quả là struct, không nên chỉ viết selector như một cột số thông thường nếu ứng dụng cần timestamp. Dùng bracket notation để lấy từng thuộc tính:

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
```

Trong ví dụ:

- `['time']` lấy timestamp của hàng được chọn.
- `['value']` lấy giá trị của cột `temperature_c` tại chính hàng đó.
- `AS first_time` và các alias khác đặt tên dễ đọc cho result set.
- Không có `GROUP BY`, vì vậy toàn bộ hàng thỏa `WHERE` được xem là một nhóm và mỗi selector trả một kết quả cho tập đó.

Nếu chỉ chọn `['value']`, timestamp liên quan sẽ không xuất hiện trong kết quả. Nếu chỉ chọn `['time']`, bạn có thời điểm nhưng không có số đo. Khi cần kiểm tra dữ liệu cảm biến, thường nên lấy cả hai.

## 4. Dữ liệu mẫu cho cảm biến

Giả sử table `sensor_environment` có các cột:

| time (UTC) | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 2026-12-07 08:00 | hcm | s01 | 27.2 | 68.0 |
| 2026-12-07 08:05 | hcm | s01 | 27.8 | 67.5 |
| 2026-12-07 08:10 | hcm | s01 | 28.1 | 66.9 |
| 2026-12-07 08:00 | hcm | s02 | 23.4 | 71.2 |
| 2026-12-07 08:05 | hcm | s02 | 23.7 | 70.8 |
| 2026-12-07 08:10 | hcm | s02 | 23.5 | 70.6 |
| 2026-12-07 08:00 | hn | s03 | 19.8 | 74.0 |
| 2026-12-07 08:05 | hn | s03 | 20.1 | 73.4 |
| 2026-12-07 08:10 | hn | s03 | 20.4 | 72.9 |

Các truy vấn tiếp theo dùng table và field này để minh họa:

- `time` là timestamp của điểm.
- `site` và `device_id` là các chiều phân nhóm.
- `temperature_c` và `humidity_pct` là các giá trị cần chọn.

## 5. Lấy điểm đầu tiên và cuối cùng của một tập đã lọc

Nếu muốn lấy điểm nhiệt độ đầu tiên và cuối cùng trong một khoảng thời gian cho toàn bộ table, không thêm `GROUP BY`:

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_sample_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "site" = 'hcm'
  AND "device_id" = 's01'
```

Với dữ liệu mẫu, kết quả logic là:

| first_sample_time | first_temperature_c | last_sample_time | last_temperature_c |
|---|---:|---|---:|
| 2026-12-07T08:00:00Z | 27.2 | 2026-12-07T08:10:00Z | 28.1 |

Lưu ý: ví dụ này minh họa tập dữ liệu có nhiều thiết bị cùng timestamp. Khi bỏ `GROUP BY`, selector chọn trên toàn bộ các hàng phù hợp. Nếu nhiều thiết bị có điểm ở cùng timestamp đầu tiên, không nên giả định selector sẽ chọn thiết bị cụ thể nào khi không có tiêu chí phân nhóm hoặc tie-break được xác định. Để có kết quả riêng và rõ ràng theo thiết bị, hãy nhóm theo tag định danh.

## 6. Lấy FIRST và LAST riêng cho từng thiết bị

Đây là trường hợp phổ biến trong dashboard IoT: mỗi cảm biến cần có giá trị đầu/cuối trong time range của chính nó.

```sql
SELECT
    "site",
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY "site", "device_id"
ORDER BY "site", "device_id"
```

Kết quả mong đợi theo dữ liệu mẫu:

| site | device_id | first_time | first_temperature_c | last_time | last_temperature_c |
|---|---|---|---:|---|---:|
| hcm | s01 | 08:00 | 27.2 | 08:10 | 28.1 |
| hcm | s02 | 08:00 | 23.4 | 08:10 | 23.5 |
| hn | s03 | 08:00 | 19.8 | 08:10 | 20.4 |

Mỗi tổ hợp `site` và `device_id` tạo một group. Selector chạy riêng trên từng group và trả một hàng kết quả cho group có dữ liệu.

Nếu chỉ `GROUP BY "site"`, các thiết bị trong cùng site sẽ được gộp. Khi đó kết quả là điểm đầu/cuối của toàn site, không phải của từng thiết bị. Chọn đúng chiều group là điều kiện để diễn giải đúng kết quả.

## 7. WHERE giới hạn tập hàng trước khi selector chọn

Selector chỉ nhìn thấy những hàng còn lại sau khi các điều kiện `WHERE` được áp dụng. Vì vậy, FIRST/LAST luôn có nghĩa là đầu/cuối **trong tập đã lọc**, không nhất thiết là đầu/cuối toàn bộ lịch sử đã ghi.

### 7.1. Giới hạn theo thời gian

```sql
SELECT
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '1 hour'
```

Truy vấn này chỉ lấy điểm cuối trong một giờ gần nhất. Nếu thiết bị có điểm mới nhất cách đây ba giờ, điểm đó không nằm trong tập đầu vào và selector không trả nó.

Nên dùng cả cận dưới và cận trên khi cần một khoảng cố định:

```sql
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
```

Khoảng nửa mở `[start, stop)` giúp các truy vấn liên tiếp không cùng tính một điểm đúng tại ranh giới.

### 7.2. Lọc theo tag

```sql
SELECT
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE "site" = 'hcm'
  AND time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

Kết quả chỉ chứa thiết bị ở site `hcm`. Việc lọc tag không thay đổi tiêu chí chọn; nó thu hẹp tập dữ liệu mà selector xử lý.

### 7.3. Lọc theo field value trước khi chọn

Muốn tìm lần đầu cảm biến ghi nhận nhiệt độ từ 30°C trở lên:

```sql
SELECT
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_hot_time,
    selector_first("temperature_c", time)['value'] AS first_hot_temperature
FROM "sensor_environment"
WHERE "temperature_c" >= 30.0
  AND time >= now() - INTERVAL '7 days'
GROUP BY "device_id"
```

Đây là lần đầu trong số các điểm đã đạt ngưỡng. Nó khác với việc lấy điểm đầu tiên rồi kiểm tra xem điểm đó có vượt 30°C hay không. Vị trí của điều kiện trong `WHERE` quyết định tập hàng selector nhìn thấy.

Nếu chỉ muốn bỏ các giá trị null, có thể thêm điều kiện `"temperature_c" IS NOT NULL`. Không nên tự thay dữ liệu thiếu bằng 0 trước khi selector nếu 0 có ý nghĩa đo lường thực tế.

## 8. Một field có một timestamp selector riêng

Selector được gọi trên một expression và một cột thời gian. Nếu truy vấn nhiều field, mỗi lần gọi chọn hàng dựa trên dữ liệu của field expression tương ứng.

Ví dụ:

```sql
SELECT
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_temperature_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_first("humidity_pct", time)['time'] AS first_humidity_time,
    selector_first("humidity_pct", time)['value'] AS first_humidity_pct,
    selector_last("temperature_c", time)['time'] AS last_temperature_time,
    selector_last("humidity_pct", time)['time'] AS last_humidity_time
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

Nếu temperature và humidity được ghi ở các thời điểm khác nhau, timestamp đầu tiên/cuối cùng của chúng có thể khác nhau. Không lấy `first_temperature_time` làm thời điểm cập nhật của humidity nếu chưa xác minh nguồn ingest luôn ghi cả hai field cùng timestamp.

Khi nghiệp vụ yêu cầu một “bản ghi mới nhất” gồm nhiều field đồng bộ, cần xác định rõ tính đồng bộ của dữ liệu nguồn. Hai selector riêng cho hai field không tự bảo đảm chúng đến từ cùng một row.

## 9. Selector theo từng cửa sổ thời gian với DATE_BIN

SQL InfluxDB 3 Core dùng `DATE_BIN()` để chia timestamp thành các khoảng đều nhau. Có thể kết hợp với selector để lấy điểm đầu/cuối trong từng cửa sổ.

```sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS window_start,
    "site",
    "device_id",
    selector_first("temperature_c", time)['time'] AS first_sample_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c,
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY 1, "site", "device_id"
ORDER BY "site", "device_id", 1
```

Trong ví dụ:

- `DATE_BIN(...)` tạo `window_start`, là nhãn bắt đầu của cửa sổ 15 phút.
- `GROUP BY 1` nhóm theo cột đầu tiên trong SELECT, tức cửa sổ.
- `"site"` và `"device_id"` giữ kết quả riêng theo thiết bị.
- `selector_first(...)` và `selector_last(...)` vẫn trả timestamp thực của điểm được chọn bên trong cửa sổ.

Do đó, một hàng kết quả có thể chứa hai mốc thời gian khác nhau:

| window_start | first_sample_time | last_sample_time |
|---|---|---|
| 08:00 | 08:02:14 | 08:13:58 |
| 08:15 | 08:17:02 | 08:29:41 |

Không nhầm `window_start` với `first_sample_time`. Một cái là nhãn bucket được tính bằng `DATE_BIN()`, cái còn lại là timestamp gốc của hàng selector đã chọn.

### 9.1. Alias time và GROUP BY

Nếu đặt alias cho `DATE_BIN()` là `time`, `GROUP BY time` có thể được hiểu là cột `time` gốc của bảng nguồn, không phải giá trị đã bin. Để tránh nhầm:

- Đặt alias khác như `window_start` hoặc `_window` rồi group theo alias.
- Hoặc dùng ordinal `GROUP BY 1` như ví dụ.

Đây là chi tiết quan trọng khi tạo biểu đồ theo bucket thời gian.

## 10. Phân biệt selector với MIN/MAX và AVG

Các hàm tổng hợp thông thường trả giá trị tổng hợp; selector trả giá trị cùng timestamp liên quan.

| Hàm | Kết quả | Có timestamp của hàng được chọn? |
|---|---|---|
| `MIN(temperature_c)` | Giá trị nhỏ nhất | Không |
| `MAX(temperature_c)` | Giá trị lớn nhất | Không |
| `AVG(temperature_c)` | Giá trị trung bình | Không có một hàng gốc duy nhất |
| `selector_first(temperature_c, time)` | Struct của điểm đầu | Có, trong thuộc tính `time` |
| `selector_last(temperature_c, time)` | Struct của điểm cuối | Có, trong thuộc tính `time` |

Nếu chỉ cần con số min hoặc max, `MIN()`/`MAX()` là đủ. Nếu cần biết thời điểm điểm đo đó xảy ra, dùng `selector_min()`/`selector_max()` hoặc selector phù hợp.

Không tự ghép `MIN(value)` với `MIN(time)` để tìm thời điểm xảy ra min. Hai phép MIN có thể lấy từ hai hàng khác nhau. Selector giữ mối liên hệ giữa giá trị và timestamp của cùng một hàng.

## 11. Không nhầm selector_first/last với first_value/last_value

InfluxDB 3 Core hỗ trợ các hàm SQL `first_value()` và `last_value()`. Chúng có cú pháp và mục đích khác selector.

| Hàm | Cách xác định hàng | Trả timestamp cùng value? |
|---|---|---|
| `selector_first(value, time)` | Theo timestamp tăng dần được truyền làm đối số | Có, trả struct |
| `selector_last(value, time)` | Theo timestamp tăng dần được truyền làm đối số | Có, trả struct |
| `first_value(value ORDER BY time)` | Theo thứ tự khai báo trong ORDER BY | Trả giá trị expression |
| `last_value(value ORDER BY time)` | Theo thứ tự khai báo trong ORDER BY | Trả giá trị expression |

Ví dụ aggregate `first_value()`:

```sql
SELECT
    "device_id",
    first_value("temperature_c" ORDER BY time) AS first_temperature_c
FROM "sensor_environment"
GROUP BY "device_id"
```

Nếu không chỉ định `ORDER BY` trong `first_value()`/`last_value()`, tài liệu SQL mô tả phần tử được trả về là tùy ý trong group. Khi yêu cầu gắn giá trị với timestamp gốc, `selector_first()`/`selector_last()` là lựa chọn trực tiếp hơn vì struct chứa cả `time` và `value`.

## 12. Phân biệt SQL selector với FIRST/LAST của InfluxQL

InfluxDB 3 Core hỗ trợ cả SQL và InfluxQL, nhưng cú pháp và kết quả khác nhau.

| Nội dung | SQL InfluxDB 3 Core | InfluxQL |
|---|---|---|
| Hàm đầu | `selector_first(expression, time)` | `FIRST(field)` |
| Hàm cuối | `selector_last(expression, time)` | `LAST(field)` |
| Lấy timestamp | Truy cập `['time']` trong struct | Dùng cột `time` của kết quả |
| Lấy giá trị | Truy cập `['value']` | Cột selector trong kết quả |
| Chia nhóm | `GROUP BY` theo cột SQL hoặc `DATE_BIN()` | `GROUP BY time(duration)` và tag keys |

Đặc biệt, InfluxQL `FIRST()`/`LAST()` có quy tắc timestamp riêng khi `GROUP BY time()`. Không áp dụng quy tắc timestamp window của InfluxQL cho SQL selector. Với SQL, `selector_first()`/`selector_last()` trả struct có timestamp của hàng được chọn; nếu query có `DATE_BIN()`, cột window label là một cột riêng.

## 13. Dùng selector để phát hiện thiết bị ngừng gửi dữ liệu

Một use case vận hành là tìm lần gửi dữ liệu gần nhất của mỗi thiết bị:

```sql
SELECT
    "site",
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_sample_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '7 days'
GROUP BY "site", "device_id"
ORDER BY "site", "device_id"
```

Ứng dụng có thể so `last_sample_time` với thời gian hiện tại để tính độ trễ cập nhật. Ví dụ:

- Điểm cuối cách hiện tại 2 phút: thiết bị có thể đang gửi bình thường.
- Điểm cuối cách hiện tại 45 phút: cần kiểm tra theo SLA của cảm biến.
- Điểm cuối vượt ngưỡng stale: đánh dấu thiết bị cần kiểm tra.

Có một giới hạn quan trọng: `WHERE time >= now() - INTERVAL '7 days'` loại bỏ thiết bị không có bất kỳ điểm nào trong bảy ngày. Thiết bị đó không xuất hiện trong kết quả để ứng dụng so sánh. Muốn báo cáo cả thiết bị chưa từng gửi hoặc đã ngừng quá lâu, cần kết hợp với danh sách thiết bị/nguồn inventory và xử lý thiết bị không có hàng tương ứng.

Selector chỉ mô tả dữ liệu đang tồn tại trong tập truy vấn; nó không tự chứng minh thiết bị đang online.

## 14. Dữ liệu thiếu, timestamp trùng và tính ổn định

### 14.1. Không có hàng phù hợp

Nếu một group không có hàng nào thỏa `WHERE`, selector không có hàng để chọn và group đó không tạo ra một kết quả selector thông thường. Không diễn giải “không có kết quả” là giá trị 0, cũng không tự coi đó là thiết bị có nhiệt độ bằng 0.

Khi ứng dụng cần phân biệt:
- Thiết bị không có dữ liệu trong khoảng.
- Thiết bị có dữ liệu nhưng field cụ thể bị thiếu.
- Thiết bị có dữ liệu hợp lệ.

hãy kiểm tra schema, field null và inventory độc lập. Có thể thêm `field IS NOT NULL` nếu nghiệp vụ chỉ muốn chọn điểm có giá trị thực.

### 14.2. Nhiều hàng có cùng timestamp

Selector nhận một biểu thức timestamp để sắp thứ tự. Nếu trong cùng group có nhiều hàng cùng timestamp nhưng giá trị khác nhau, tài liệu không cam kết quy tắc tie-break bổ sung. Đừng dựa vào thứ tự vật lý, thứ tự ingest hoặc thứ tự trả về để chọn một hàng cụ thể.

Cách giảm mơ hồ:

1. Giữ tag định danh trong `GROUP BY`, ví dụ `device_id`, để không gộp nhiều thiết bị cùng timestamp.
2. Xem lại thiết kế dữ liệu nếu nhiều sự kiện khác nhau cần cùng timestamp trong một nhóm.
3. Nếu nghiệp vụ yêu cầu tie-break theo sequence/event ID, dùng một truy vấn có thứ tự và khóa phụ phù hợp, rồi kiểm thử trên phiên bản Core đang chạy.
4. Không tuyên bố `selector_first()` hỗ trợ nhiều khóa sắp xếp nếu API chỉ truyền một biểu thức timestamp.

### 14.3. Field cập nhật không đồng bộ

Nếu một thiết bị gửi `temperature_c` mỗi phút nhưng chỉ gửi `battery_pct` mỗi giờ, timestamp của `selector_last(temperature_c, time)` và `selector_last(battery_pct, time)` sẽ khác nhau. Hãy giữ timestamp riêng cho từng field để đánh giá freshness đúng.

## 15. Hiệu năng và phạm vi truy vấn

1. **Đặt time range rõ ràng:** dùng `WHERE time >= ...` và cận trên nếu cần khoảng cố định.
2. **Lọc tag trước khi nhóm:** giảm số thiết bị/site cần xem khi dashboard chỉ quan tâm một khu vực.
3. **Chọn group đúng:** group theo `device_id` nếu cần một kết quả mỗi thiết bị; bỏ chiều này nếu cần kết quả cấp site.
4. **Chọn expression cụ thể:** chỉ gọi selector cho field cần dùng, tránh truy vấn nhiều field không liên quan.
5. **Lấy cả time và value khi cần freshness:** timestamp giúp biết số đo cũ đến mức nào.
6. **Tránh group quá rộng:** gộp nhiều thiết bị có thể khiến selector chọn một điểm của một thiết bị bất kỳ trong nhóm.
7. **Tránh query không giới hạn:** truy vấn lịch sử quá lớn làm tăng chi phí và độ trễ; chọn time range theo nhu cầu.
8. **Kiểm tra cửa sổ:** nếu dùng `DATE_BIN()`, giữ riêng cột bucket và timestamp selector để không làm mất thời điểm đo thật.
9. **Đo trên dữ liệu thực:** kiểm tra số group, số hàng, độ trễ và response size trên đúng database.
10. **Không thay selector bằng MIN/MAX tách rời:** làm vậy có thể ghép sai timestamp với giá trị.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không truy vấn được `selector_first` | Dùng nhầm cú pháp InfluxQL hoặc SQL version không hỗ trợ | Xác nhận đang dùng SQL endpoint của InfluxDB 3 Core và đúng tên hàm. |
| Kết quả là struct thay vì số | Chọn selector mà không trích thuộc tính | Dùng `['value']` cho giá trị và `['time']` cho timestamp. |
| Không thấy timestamp | Chỉ chọn `['value']` | Thêm selector cùng đối số với `['time']`. |
| Chỉ có một kết quả cho nhiều thiết bị | Không có `GROUP BY` phù hợp | Group theo site/device cần phân biệt. |
| Có nhiều kết quả hơn mong đợi | Group theo nhiều chiều hơn mức cần thiết | Kiểm tra các cột trong GROUP BY. |
| LAST trả điểm cũ | WHERE đã loại các điểm mới hơn hoặc dữ liệu ingest thực sự cũ | Kiểm tra time range và timestamp gốc. |
| Thiết bị biến mất khỏi output | Không có hàng nào trong khoảng WHERE | Kết hợp inventory để hiển thị thiết bị không có dữ liệu. |
| Timestamp đầu và cuối khác kỳ vọng | Đang xem window label thay vì timestamp selector hoặc ngược lại | Tách `window_start` khỏi `first_sample_time`/`last_sample_time`. |
| FIRST và LAST của hai field không cùng thời điểm | Field được ghi không đồng bộ | Giữ timestamp riêng cho mỗi field. |
| Kết quả không ổn định khi cùng timestamp | Nhiều hàng trong một group có cùng timestamp | Giữ tag định danh hoặc xác định tie-break ở tầng query/application. |
| Nhầm `first_value()` với selector | Hai hàm trả kiểu dữ liệu và semantics khác nhau | Dùng selector nếu cần struct có timestamp. |
| MIN(time) và MIN(value) không khớp một điểm | Hai aggregate được tính độc lập | Dùng selector để giữ cặp time/value của cùng hàng. |

## 17. Bài tập thực hành có lời giải

### Bài tập 1 — Lấy lần đo đầu tiên

Table `sensor_environment` có field `temperature_c`. Viết query lấy giá trị và timestamp đầu tiên trong một ngày.

**Lời giải:**

```sql
SELECT
    selector_first("temperature_c", time)['time'] AS first_time,
    selector_first("temperature_c", time)['value'] AS first_temperature_c
FROM "sensor_environment"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
```

### Bài tập 2 — Lấy lần đo cuối cùng theo thiết bị

**Lời giải:**

```sql
SELECT
    "device_id",
    selector_last("temperature_c", time)['time'] AS last_time,
    selector_last("temperature_c", time)['value'] AS last_temperature_c
FROM "sensor_environment"
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY "device_id"
```

### Bài tập 3 — Vì sao selector cần hai đối số?

**Câu hỏi:** Vì sao không thể chỉ gọi `selector_first("temperature_c")`?

**Đáp án:** SQL selector cần biết cột/biểu thức giá trị và cột thời gian dùng để xác định thứ tự. Vì vậy cú pháp có hai đối số: expression và timestamp. Hàm trả struct có time/value.

### Bài tập 4 — Phân biệt timestamp gốc và bucket

Một truy vấn dùng `DATE_BIN(INTERVAL '10 minutes', time)` tạo `window_start`, sau đó gọi selector_first.

**Đáp án:** `window_start` là đầu cửa sổ 10 phút. `selector_first(...)`['time'] là timestamp thật của hàng đầu tiên trong cửa sổ. Hai mốc này thường khác nhau.

### Bài tập 5 — Một kết quả toàn site hay mỗi thiết bị?

Query có `GROUP BY "site"` nhưng dashboard muốn một kết quả cho mỗi `device_id`.

**Đáp án:** thêm `"device_id"` vào `SELECT` và `GROUP BY`. Nếu không, các thiết bị trong cùng site được gộp vào một group.

### Bài tập 6 — MIN và selector_first khác nhau thế nào?

**Đáp án:** `MIN(temperature_c)` trả giá trị nhỏ nhất theo độ lớn, còn `selector_first(temperature_c, time)` trả giá trị ở timestamp sớm nhất. Selector còn giữ timestamp của hàng đã chọn.

### Bài tập 7 — Thiết bị không xuất hiện

Một thiết bị không gửi dữ liệu trong 7 ngày, query có `WHERE time >= now() - INTERVAL '7 days'`.

**Đáp án:** thiết bị không có hàng trong tập query nên không có group selector để trả. Dùng inventory/danh sách thiết bị độc lập để hiển thị trạng thái “không có dữ liệu”.

## 18. Checklist trước khi triển khai

- [ ] Đã xác nhận query chạy bằng SQL trên InfluxDB 3 Core.
- [ ] Dùng đúng tên `selector_first(expression, timestamp)` hoặc `selector_last(expression, timestamp)`.
- [ ] Đã truyền đúng cột thời gian làm đối số thứ hai.
- [ ] Đã trích `['time']` và `['value']` theo nhu cầu.
- [ ] Đã đặt time range rõ ràng trong WHERE.
- [ ] Đã xác định cần một kết quả toàn tập hay một kết quả mỗi group.
- [ ] GROUP BY giữ đủ tag định danh như site/device.
- [ ] Đã kiểm tra field có dữ liệu và null theo yêu cầu.
- [ ] Đã phân biệt timestamp selector với nhãn cửa sổ DATE_BIN.
- [ ] Đã kiểm tra timestamp riêng cho từng field nếu ingest không đồng bộ.
- [ ] Không giả định tie-break khi nhiều hàng có cùng timestamp.
- [ ] Không nhầm selector với MIN/MAX, first_value/last_value hoặc InfluxQL FIRST/LAST.
- [ ] Đã có cách hiển thị thiết bị không có dữ liệu trong time range.
- [ ] Đã kiểm tra kết quả CSV/JSON và timestamp UTC trên client.
- [ ] Query đã được thử trên đúng phiên bản InfluxDB 3 Core.

## 19. Phạm vi phiên bản

Bài này sử dụng SQL selector functions của **InfluxDB 3 Core**. Tên hàm, đối số timestamp và struct kết quả là đặc trưng của SQL selector trong InfluxDB 3.

Không áp dụng nguyên xi cú pháp này cho InfluxDB 1.x/2.x InfluxQL hoặc Flux:

- InfluxQL dùng `FIRST(field)` và `LAST(field)` với quy tắc kết quả riêng.
- Flux dùng `first()` và `last()` trên các table của stream.
- SQL InfluxDB 3 Core dùng `selector_first(expression, timestamp)` và `selector_last(expression, timestamp)`, trả struct có `time` và `value`.

Khi nâng cấp hoặc chuyển query giữa các thế hệ, hãy viết lại theo ngôn ngữ đích và đối chiếu timestamp/giá trị trên cùng một tập dữ liệu kiểm thử.

## 20. Kết luận

`selector_first()` và `selector_last()` giúp lấy giá trị đầu/cuối theo thời gian mà vẫn giữ timestamp của hàng được chọn. Mỗi hàm nhận một expression và một cột thời gian, sau đó trả struct có hai thuộc tính `time` và `value`. Truy cập cả hai thuộc tính giúp dashboard biết không chỉ số đo mà còn thời điểm số đo xuất hiện.

Kết quả luôn phụ thuộc vào tập hàng đã lọc và cách chia nhóm. `WHERE` quyết định điểm nào được xét; `GROUP BY` quyết định mỗi selector chạy trên tập nào; `DATE_BIN()` tạo nhãn cửa sổ riêng với timestamp gốc selector. Khi cần giá trị đầu/cuối theo từng cảm biến, hãy group theo định danh thiết bị, lấy cả time/value, và xử lý riêng trường hợp thiết bị không có dữ liệu hoặc có timestamp trùng.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — *SQL selector functions*, selector_first/selector_last, đối số và struct time/value: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/
2. InfluxDB 3 Core — *Aggregate data with SQL*, selector trong group và cách truy cập struct: https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/
3. InfluxDB 3 Core — *SQL aggregate functions*, phân biệt first_value/last_value với selector: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/
4. InfluxDB 3 Core — *Perform a basic SQL query*, time range và WHERE: https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/
5. InfluxDB 3 Core — *SQL time and date functions*, DATE_BIN và timestamp: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
6. InfluxDB 3 Core — *Query data with SQL*, tổng quan SQL, selector và time-based grouping: https://docs.influxdata.com/influxdb3/core/query-data/sql/
