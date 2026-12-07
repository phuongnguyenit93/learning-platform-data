# Đối chiếu truy vấn InfluxQL, Flux và SQL trên cùng tập dữ liệu

> **Chương:** Tính đúng đắn dữ liệu  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Thiết kế phép đối chiếu công bằng giữa InfluxQL, Flux và SQL trên cùng một tập điểm đo; xác định khác biệt về mô hình kết quả, time range, grouping, aggregate, khoảng trống dữ liệu và cách lấy giá trị mới nhất.

## 1. Vì sao phải đối chiếu trên cùng tập dữ liệu?

Một dashboard hiển thị nhiệt độ trung bình mỗi 10 phút của từng máy bơm. Đội vận hành chuyển hệ thống từ InfluxDB 1.x sang InfluxDB 2.x, sau đó thử nghiệm InfluxDB 3.x. Cùng một truy vấn nghiệp vụ được viết lại bằng InfluxQL, Flux và SQL. Ba kết quả lại lệch nhau vài hàng hoặc vài phần trăm.

Không thể kết luận một ngôn ngữ sai chỉ bằng cách nhìn hai bảng kết quả. Trước hết phải xác nhận cả ba truy vấn đang đọc cùng tập điểm, cùng time range, cùng tag/field, cùng quy tắc chia cửa sổ và cùng chính sách xử lý khoảng trống.

Ba ngôn ngữ có cách biểu diễn khác nhau:

- **InfluxQL:** ngôn ngữ dạng SQL-like cho measurement, tag và field; kết quả thường được chia theo series và tag set.
- **Flux:** ngôn ngữ pipeline; truy vấn tạo stream of tables, trong đó group key quyết định cách chia table và `_field`/`_value` biểu diễn field theo dạng dài.
- **SQL của InfluxDB 3:** mô hình bảng; measurement được truy vấn như table, tag/field/timestamp xuất hiện thành các cột.

Do khác biệt mô hình, “cùng tập dữ liệu” có nghĩa là cùng các điểm logic với measurement/table, tag set, field value và timestamp tương ứng. Không có nghĩa mọi phiên bản InfluxDB đều chạy cả ba ngôn ngữ trên cùng một backend:

| Hệ InfluxDB | Ngôn ngữ thường dùng | Ghi chú |
| --- | --- | --- |
| InfluxDB OSS 1.x | InfluxQL | Mô hình measurement, series, tag, field |
| InfluxDB OSS 2.x | Flux; InfluxQL qua compatibility API | Flux dùng bucket; InfluxQL dùng database/retention policy compatibility |
| InfluxDB 3 Core | SQL và InfluxQL | SQL truy vấn table; InfluxQL có API tương thích v1; Flux không phải query language của InfluxDB 3 |

Vì vậy, bài này so sánh ngữ nghĩa của cùng một tập dữ liệu logic qua ba cách truy vấn. Khi thử trên các server riêng, cần nạp/migrate cùng dữ liệu và xác minh retention, schema, timestamp trước khi so kết quả.

## 2. Chuẩn hóa tập dữ liệu thử nghiệm

### 2.1. Schema nghiệp vụ dùng xuyên suốt

Sử dụng một measurement/table cảm biến máy bơm:

| Thành phần | Tên | Vai trò | Ví dụ |
| --- | --- | --- | --- |
| Measurement / table | `sensor_readings` | Nhóm dữ liệu cảm biến | `sensor_readings` |
| Tag | `site` | Nhà máy | `plant-a` |
| Tag | `device_id` | Thiết bị | `pump-07` |
| Field | `temperature_c` | Nhiệt độ °C | 38.4 |
| Field | `pressure_bar` | Áp suất bar | 2.1 |
| Timestamp | `time` | Thời điểm đo | `2026-12-07T08:00:00Z` |

Tag là chiều định danh dạng chuỗi; field là giá trị đo có kiểu. Trong SQL của InfluxDB 3, tag và field đều có thể được truy cập như cột, nhưng kiểu dữ liệu và ý nghĩa schema vẫn khác nhau.

### 2.2. Một tập điểm mẫu

Các dòng dưới đây là các điểm logic đã được ghi vào cùng measurement và có cùng schema tag:

| time (UTC) | site | device_id | temperature_c | pressure_bar |
| --- | --- | --- | ---: | ---: |
| 08:00:00Z | plant-a | pump-07 | 38.4 | 2.1 |
| 08:10:00Z | plant-a | pump-07 | 39.2 | 2.0 |
| 08:20:00Z | plant-a | pump-07 | 41.0 | 1.9 |
| 08:00:00Z | plant-a | pump-08 | 36.5 | 2.4 |
| 08:10:00Z | plant-a | pump-08 | 37.1 | 2.3 |
| 08:20:00Z | plant-a | pump-08 | 37.8 | 2.2 |
| 08:00:00Z | plant-b | pump-11 | 35.0 | 2.8 |
| 08:10:00Z | plant-b | pump-11 | 35.5 | 2.7 |

Để phép đối chiếu có thể lặp lại, hãy dùng cùng một tập timestamp cố định trong môi trường thử nghiệm, không dùng `now()` nếu ba hệ thống được chạy ở các thời điểm khác nhau. Trong các ví dụ tiếp theo, cửa sổ chung là:

```text
start = 2026-12-07T08:00:00Z  (bao gồm)
stop  = 2026-12-07T08:30:00Z  (loại trừ)
site  = plant-a
```

Tập truy vấn gồm 6 điểm, 2 thiết bị và 3 mốc thời gian. Điểm đúng tại `start` được lấy; điểm đúng tại `stop` không được lấy. Dùng khoảng nửa mở `[start, stop)` giúp các cửa sổ liền kề không đếm lặp điểm biên.

### 2.3. Điều kiện để hai bản sao dữ liệu được coi là tương đương

Trước khi chạy query, xác nhận:

1. Cùng measurement/table và cùng tập tag set (`site`, `device_id`).
2. Cùng field key và kiểu dữ liệu; không đổi integer thành float hoặc string trong quá trình import.
3. Cùng timestamp tuyệt đối theo UTC, không lệch múi giờ hoặc làm tròn độ chính xác.
4. Cùng điểm bị thiếu field; không tự điền 0 vào một bản sao.
5. Cùng quy tắc xử lý duplicate point và retention.
6. Cùng time range và cùng quy tắc biên start/stop.

Nếu một bản sao có thêm điểm, thiếu field hoặc retention khác, so sánh kết quả query sẽ không còn là phép kiểm tra ngữ nghĩa ngôn ngữ.

## 3. Cách biểu diễn cùng một điểm trong ba mô hình

### 3.1. InfluxQL: measurement, tag set và field set

Một điểm InfluxDB theo dạng logic gồm measurement, tag set, field set và timestamp. InfluxQL truy vấn measurement và dùng tag trong điều kiện hoặc `GROUP BY`; field được chọn trong `SELECT` và đưa vào hàm aggregate.

```sql
SELECT "temperature_c", "pressure_bar"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
```

Kết quả InfluxQL thường được phân tách theo series/tag set. Tag có thể xuất hiện dưới dạng metadata của series thay vì cột lặp lại trên từng hàng trong phần hiển thị. Khi xuất JSON/CSV để đối chiếu, phải giữ series tags để có thể dựng lại khóa `site + device_id`.

### 3.2. Flux: một field value trên mỗi hàng trong stream

Khi đọc bucket, Flux biểu diễn field thành hai cột hệ thống:

- `_field`: tên field, ví dụ `temperature_c`.
- `_value`: giá trị của field tại `_time`.

Tag như `site`, `device_id` trở thành các cột tag trong record. Query thường bắt đầu bằng `from()` và `range()`:

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r.device_id == "pump-07"
    )
```

Nếu query nhiều field, mỗi field thường tạo các hàng/table riêng theo group key. Để dựng bảng rộng tương tự ví dụ SQL, có thể dùng `pivot()` với `_field` làm tên cột và `_value` làm giá trị.

### 3.3. SQL InfluxDB 3: measurement được truy vấn như table

Trong SQL của InfluxDB 3, table `sensor_readings` có các cột `time`, `site`, `device_id`, `temperature_c`, `pressure_bar`. Truy vấn cùng điều kiện:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    pressure_bar
FROM sensor_readings
WHERE site = 'plant-a'
  AND device_id = 'pump-07'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
ORDER BY time;
```

SQL trả row set có các cột được nêu trong `SELECT`. Không cần `pivot()` vì các field đã là cột trong mô hình bảng.

### 3.4. Bảng ánh xạ khi đọc kết quả

| Ý nghĩa | InfluxQL | Flux | SQL InfluxDB 3 |
| --- | --- | --- | --- |
| Measurement | `FROM "sensor_readings"` | `r._measurement` | `FROM sensor_readings` |
| Timestamp | `time` | `_time` | `time` |
| Tag `site` | Tag trong series/điều kiện | `r.site` | `site` |
| Tag `device_id` | Tag trong series/điều kiện | `r.device_id` | `device_id` |
| Field name | Field key trong `SELECT` | `_field` | Tên cột field |
| Field value | Tên field trong output | `_value` | Giá trị cột field |
| Nguồn | Database/retention policy + measurement | Bucket + measurement | Database + table |

Không so sánh trực tiếp tên cột kết quả mà bỏ qua phép ánh xạ. Ví dụ `temperature_c` trong SQL tương ứng với cặp `_field = "temperature_c"` và `_value` trong Flux.

## 4. Đối chiếu truy vấn thô trên cùng khoảng thời gian

### 4.1. InfluxQL

```sql
SELECT "temperature_c", "pressure_bar"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY "device_id"
```

`GROUP BY "device_id"` làm kết quả được tách theo tag set của thiết bị. Không cần group theo field; InfluxQL không hỗ trợ `GROUP BY` field.

### 4.2. Flux

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a"
    )
    |> filter(fn: (r) =>
        r._field == "temperature_c" or
        r._field == "pressure_bar"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> keep(columns: [
        "_time", "site", "device_id",
        "temperature_c", "pressure_bar",
    ])
    |> sort(columns: ["_time", "device_id"])
```

`range()` lấy `start` và loại `stop`. `pivot()` biến dạng dài thành dạng rộng để hai field có thể so sánh trực tiếp với cột SQL. Tag set vẫn là một phần quan trọng trong việc định danh hàng; không được bỏ `site` hoặc `device_id` nếu timestamp có thể trùng giữa thiết bị.

### 4.3. SQL InfluxDB 3

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    pressure_bar
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
ORDER BY time, device_id;
```

### 4.4. Kết quả logic mong đợi

Sau khi chuẩn hóa series/table thành cùng schema, cả ba cách phải đại diện cho sáu hàng sau:

| time | device_id | temperature_c | pressure_bar |
| --- | --- | ---: | ---: |
| 08:00:00Z | pump-07 | 38.4 | 2.1 |
| 08:10:00Z | pump-07 | 39.2 | 2.0 |
| 08:20:00Z | pump-07 | 41.0 | 1.9 |
| 08:00:00Z | pump-08 | 36.5 | 2.4 |
| 08:10:00Z | pump-08 | 37.1 | 2.3 |
| 08:20:00Z | pump-08 | 37.8 | 2.2 |

Thứ tự hiển thị có thể khác nếu query không có `ORDER BY`/`sort()`. Để đối chiếu chính xác, sắp xếp theo khóa ổn định `site`, `device_id`, `time`, rồi so từng giá trị sau khi chuẩn hóa kiểu dữ liệu và timestamp.

## 5. Đối chiếu aggregate theo tag và cửa sổ thời gian

Một yêu cầu phổ biến là tính nhiệt độ trung bình mỗi 10 phút của từng thiết bị tại site `plant-a`. Cả ba truy vấn phải sử dụng cùng:

- Field số `temperature_c`.
- Tag `site = plant-a`.
- Group key thiết bị `device_id`.
- Cửa sổ 10 phút được căn theo mốc UTC/Unix epoch.
- Khoảng đầu vào `[08:00, 08:30)`.
- Chính sách không tạo hàng cho cửa sổ rỗng.

### 5.1. InfluxQL: GROUP BY time() và tag

```sql
SELECT MEAN("temperature_c") AS "mean_temp"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY time(10m), "device_id"
fill(none)
```

`GROUP BY time(10m)` chia điểm vào các bucket 10 phút; `device_id` chia kết quả theo tag. InfluxQL không hỗ trợ `GROUP BY` field. Các mốc thời gian trả về là thời điểm bắt đầu bucket, không phải timestamp của từng điểm thô.

### 5.2. Flux: aggregateWindow với timeSrc rõ ràng

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 10m,
        offset: 0s,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
        timeDst: "_time",
    )
    |> keep(columns: ["_time", "site", "device_id", "_value"])
    |> sort(columns: ["_time", "device_id"])
```

`aggregateWindow()` yêu cầu `_start` và `_stop` do `range()` tạo ra. Mặc định `timeSrc` là `_stop`; bài đối chiếu đặt `timeSrc: "_start"` để timestamp kết quả khớp mốc đầu bucket của InfluxQL và `DATE_BIN`. `createEmpty: false` bỏ cửa sổ không có điểm, tương ứng mục tiêu `fill(none)` của ví dụ InfluxQL.

### 5.3. SQL InfluxDB 3: DATE_BIN và GROUP BY

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01 00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temp
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
```

`DATE_BIN()` ánh xạ từng timestamp vào đầu bucket gần nhất theo origin đã chỉ định. Ở đây origin là Unix epoch UTC, cùng cách căn bucket mà hai ví dụ trước dùng. `GROUP BY` tạo một hàng cho mỗi cặp `window_start`, `device_id`.

### 5.4. Kết quả logic mong đợi

Với tập điểm mẫu, kết quả aggregate là:

| window_start | device_id | mean_temp |
| --- | --- | ---: |
| 08:00:00Z | pump-07 | 38.4 |
| 08:10:00Z | pump-07 | 39.2 |
| 08:20:00Z | pump-07 | 41.0 |
| 08:00:00Z | pump-08 | 36.5 |
| 08:10:00Z | pump-08 | 37.1 |
| 08:20:00Z | pump-08 | 37.8 |

Trong fixture này mỗi thiết bị có một điểm ở mỗi bucket, nên trung bình bằng giá trị điểm. Khi có nhiều điểm trong cùng bucket, MEAN, mean() và AVG phải được áp dụng trên cùng tập giá trị không null. Nếu muốn đối chiếu số mẫu, chạy thêm COUNT(field), count() sau khi lọc đúng field, và COUNT(field) tương ứng; không so COUNT(*) với count field nếu dữ liệu có null/field bị thiếu.

### 5.5. Bucket alignment là một phần của ngữ nghĩa

Không chỉ khoảng `WHERE` quyết định kết quả. Ranh giới bucket cũng quan trọng:

- InfluxQL `time(10m)` căn theo ranh giới thời gian preset, có thể thêm offset nếu nghiệp vụ yêu cầu ca làm việc bắt đầu lệch epoch.
- Flux `aggregateWindow()` có `every`, `period`, `offset`, `timeSrc`, `timeDst`; mặc định `timeSrc` là `_stop`.
- SQL `DATE_BIN()` dùng origin để xác định mốc bucket; nếu không chỉ định, origin mặc định có thể không phải mốc nghiệp vụ mà người viết mong muốn.

Nếu một query dùng bucket 08:00–08:10 còn query khác dùng 08:05–08:15, số trung bình khác nhau dù cùng đọc dữ liệu và cùng `WHERE`. Khi đối chiếu, ghi rõ `every`, offset/origin, timezone và timestamp đại diện bucket.

## 6. Lọc sau aggregate: HAVING, filter và subquery

Yêu cầu nghiệp vụ tiếp theo: chỉ hiển thị bucket có nhiệt độ trung bình trên 38 °C.

### 6.1. InfluxQL: dùng subquery thay HAVING

InfluxQL không có mệnh đề `HAVING`. Có thể aggregate trong subquery, rồi lọc field aggregate ở query ngoài:

```sql
SELECT "mean_temp"
FROM (
    SELECT MEAN("temperature_c") AS "mean_temp"
    FROM "sensor_readings"
    WHERE "site" = 'plant-a'
      AND time >= '2026-12-07T08:00:00Z'
      AND time <  '2026-12-07T08:30:00Z'
    GROUP BY time(10m), "device_id"
    fill(none)
)
WHERE "mean_temp" > 38.0
```

Subquery được thực hiện trước; query ngoài lọc kết quả aggregate. Tag `device_id` vẫn là series dimension của kết quả. Khi cần xuất ID thiết bị, giữ/đọc series tag trong response thay vì giả định nó luôn là field thông thường.

### 6.2. Flux: filter sau aggregateWindow

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 10m,
        offset: 0s,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> filter(fn: (r) => r._value > 38.0)
```

Điều kiện được áp dụng sau `aggregateWindow()`, nên `r._value` lúc này là trung bình của bucket chứ không còn là nhiệt độ từng điểm. Nếu đặt filter trước aggregate, truy vấn sẽ loại các điểm thấp hơn 38 °C rồi mới tính trung bình, tạo ra một câu hỏi nghiệp vụ khác.

### 6.3. SQL: HAVING trên aggregate

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01 00:00:00Z'
    ) AS window_start,
    device_id,
    AVG(temperature_c) AS mean_temp
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
GROUP BY window_start, device_id
HAVING AVG(temperature_c) > 38.0
ORDER BY window_start, device_id;
```

`WHERE` lọc điểm đo đầu vào; `HAVING` lọc nhóm sau khi `AVG()` đã tính xong. Để giữ cùng ngữ nghĩa với Flux, filter `_value` phải nằm sau aggregate; để giữ cùng ngữ nghĩa với InfluxQL, outer query phải lọc alias aggregate, không lọc field thô.

### 6.4. Bẫy lọc trước hay sau aggregate

Giả sử trong một bucket có ba điểm nhiệt độ `36`, `40`, `42`. Trung bình đúng là `39.33`. Nếu lọc từng điểm `temperature_c > 38` trước khi aggregate, trung bình mới thành `41`. Hai kết quả trả lời hai câu hỏi khác nhau:

- **Trung bình của tất cả điểm trong bucket có vượt 38 không?** Aggregate trước, lọc sau.
- **Trung bình của các điểm vốn đã vượt 38 là bao nhiêu?** Lọc trước, aggregate sau.

Khi đối chiếu ba ngôn ngữ, vị trí filter phải tương ứng cùng giai đoạn logic.

## 7. Khoảng trống dữ liệu, NULL và fill

Không có điểm trong một cửa sổ không đồng nghĩa giá trị đo bằng 0. Ba engine có cơ chế biểu diễn và lấp khoảng trống khác nhau; nếu không thống nhất, dashboard có thể tạo ra chênh lệch dù các điểm có dữ liệu giống nhau.

### 7.1. InfluxQL fill()

Trong `GROUP BY time()`, InfluxQL mặc định trả timestamp của bucket rỗng với giá trị null. Có thể chọn:

| Cách viết | Hành vi |
| --- | --- |
| Không ghi `fill()` hoặc `fill(null)` | Trả timestamp bucket và giá trị null |
| `fill(none)` | Bỏ bucket rỗng khỏi kết quả |
| `fill(0)` | Gán 0 cho bucket rỗng |
| `fill(previous)` | Lấy giá trị bucket trước |
| `fill(linear)` | Nội suy tuyến tính theo các điểm lân cận |

Không chọn `fill(0)` chỉ để bảng không còn null. Với nhiệt độ hoặc áp suất, 0 là một phép đo có ý nghĩa riêng, không phải ký hiệu “không có dữ liệu”.

### 7.2. Flux fill() và cửa sổ rỗng

Flux có hai khái niệm khác nhau:

- `aggregateWindow(createEmpty: ...)` quyết định có giữ empty tables cho cửa sổ không có dữ liệu hay không.
- `fill()` thay thế giá trị null trong các hàng đã tồn tại; nó không tự tạo các hàng cho những cửa sổ hoàn toàn không có record.

Ví dụ thay null hiện có bằng giá trị trước:

```flux
data
    |> fill(usePrevious: true)
```

Ví dụ thay null bằng số 0:

```flux
data
    |> fill(value: 0.0)
```

Giá trị thay thế phải tương thích kiểu cột. Để so sánh công bằng với InfluxQL `fill(none)` và SQL chỉ nhóm những bucket có điểm, đặt `createEmpty: false` trong `aggregateWindow()` và không thêm bước fill.

### 7.3. SQL: bucket rỗng không tự sinh hàng

SQL với `GROUP BY DATE_BIN(...)` chỉ tạo nhóm từ những hàng tồn tại trong input. Một bucket không có bất kỳ điểm nào thường không có hàng kết quả. SQL không tự tạo chuỗi bucket chỉ vì query có time range.

Nếu cần một hàng cho mỗi bucket kể cả bucket rỗng, phải tạo time spine/calendar rồi `LEFT JOIN` với dữ liệu aggregate, hoặc xử lý gap filling ở lớp ứng dụng. Khi đó phải định nghĩa rõ cách tạo mốc UTC, khoảng nửa mở và giá trị null/zero/previous.

### 7.4. Quy tắc đối chiếu mặc định

Để tránh trộn logic gap filling vào phép so sánh cơ bản:

1. InfluxQL dùng `fill(none)`.
2. Flux dùng `aggregateWindow(createEmpty: false)`.
3. SQL dùng `DATE_BIN` + `GROUP BY` trên các điểm hiện có, không tạo time spine.

Sau khi kết quả cơ bản khớp, mới thử một chính sách fill riêng và so sánh kết quả của chính sách đó. Không so `fill(0)` với Flux/SQL không fill rồi kết luận engine cho số liệu khác.

## 8. Đối chiếu giá trị mới nhất của một field

Đây là phép so sánh dễ bị hiểu sai. Trong ví dụ này, chỉ xét `temperature_c` và chỉ lấy điểm có giá trị trong cùng time range. Câu hỏi là “nhiệt độ gần nhất được ghi cho mỗi thiết bị là bao nhiêu và tại thời điểm nào?”.

### 8.1. InfluxQL: LAST(field) theo tag

```sql
SELECT LAST("temperature_c")
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:30:00Z'
GROUP BY "device_id"
```

`LAST("temperature_c")` trả giá trị field có timestamp mới nhất trong mỗi series. Kết quả có timestamp được chọn; `device_id` tiếp tục là tag phân tách series.

### 8.2. Flux: lọc một field rồi last() từng table

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T08:30:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r.site == "plant-a" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site", "device_id"])
    |> sort(columns: ["_time"])
    |> last()
    |> keep(columns: ["_time", "site", "device_id", "_value"])
```

`last()` trả hàng cuối có giá trị khác null của mỗi input table. Ở đây query lọc một field trước và nhóm theo site/thiết bị, nên mỗi table đại diện cho chuỗi nhiệt độ của một thiết bị. `sort()` làm rõ thứ tự trước khi chọn cuối.

### 8.3. SQL InfluxDB 3: selector_last()

```sql
SELECT
    site,
    device_id,
    selector_last(temperature_c, time)['time'] AS latest_time,
    selector_last(temperature_c, time)['value'] AS latest_temperature
FROM sensor_readings
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-07 08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07 08:30:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site, device_id
ORDER BY site, device_id;
```

Selector trả struct chứa timestamp và value của hàng được chọn. Dùng bracket notation để lấy hai thuộc tính. Điều kiện `temperature_c IS NOT NULL` làm rõ rằng phép so sánh chỉ xét các hàng có giá trị field.

### 8.4. Kết quả logic mong đợi

| site | device_id | latest_time | latest_temperature |
| --- | --- | --- | ---: |
| plant-a | pump-07 | 08:20:00Z | 41.0 |
| plant-a | pump-08 | 08:20:00Z | 37.8 |

Nếu một thiết bị không có điểm nhiệt độ trong khoảng, thiết bị đó không xuất hiện trong ba kết quả trên. Đừng tự tạo một giá trị 0 cho thiết bị vắng mặt.

### 8.5. Latest field không đồng nghĩa latest point đầy đủ

Giả sử nhiệt độ được ghi lúc 08:20 nhưng áp suất chỉ được cập nhật lúc 08:10. `LAST(temperature_c)` và `LAST(pressure_bar)` có thể trả timestamp khác nhau; `last()` của Flux sau khi lọc từng field cũng chọn riêng từng chuỗi; `selector_last()` cũng chọn timestamp theo field được truyền vào.

Nếu câu hỏi là “giá trị cuối cùng của từng field”, các kết quả timestamp riêng là đúng. Nếu câu hỏi là “toàn bộ field của cùng một point mới nhất”, cần xác định cách dữ liệu được ghi:

- Nếu mọi field luôn được ghi cùng timestamp, có thể so sánh row/point mới nhất.
- Nếu field cập nhật độc lập, không ghép các latest field thành một point giả với một timestamp duy nhất.
- Nếu cần snapshot trạng thái nhất quán, thiết kế ingestion để ghi snapshot đầy đủ hoặc thêm một khóa/version snapshot chung.

## 9. Timestamp, precision và timezone

### 9.1. So sánh instant, không so chuỗi hiển thị

InfluxDB lưu timestamp với độ chính xác nanosecond. SQL InfluxDB 3 biểu diễn `TIMESTAMP` theo nanosecond; InfluxQL có thể nhận RFC3339 hoặc Unix timestamp và API cho phép chọn độ chính xác epoch ở output; Flux dùng kiểu `time` và thường hiển thị RFC3339 UTC.

Hai giá trị sau có thể chỉ cùng một instant nhưng định dạng khác:

```text
2026-12-07T08:00:00Z
2026-12-07T15:00:00+07:00
```

Khi đối chiếu, chuyển tất cả về UTC hoặc Unix nanoseconds trước khi so sánh. Không coi khác chuỗi là khác thời điểm nếu chỉ khác offset timezone.

### 9.2. Độ chính xác ghi và độ chính xác hiển thị

InfluxDB có thể nhận timestamp integer với precision `s`, `ms`, `us` hoặc `ns` tùy write API. Dữ liệu được chuẩn hóa khi lưu; InfluxDB 1.x lưu timestamp theo nanosecond và output có thể bỏ các số 0 tận cùng, nên không thể suy ngược write precision ban đầu chỉ từ chuỗi timestamp trả về.

Để so sánh:

1. Dùng cùng instant tuyệt đối khi ghi dữ liệu.
2. Nếu dùng integer timestamp, ghi rõ đơn vị ở API và trong fixture.
3. Không làm tròn timestamp của một engine về mili giây rồi so với engine khác ở nanosecond.
4. Chuẩn hóa kết quả về cùng độ chính xác trước khi diff.

### 9.3. UTC và giờ địa phương

InfluxDB lưu thời điểm theo UTC. Offset địa phương là cách hiển thị/diễn giải, không nên làm thay đổi instant được truy vấn. Dùng `Z` hoặc offset rõ ràng trong timestamp literal. Nếu dashboard hiển thị giờ Việt Nam (UTC+7), chuyển đổi ở lớp trình bày hoặc dùng hàm timezone phù hợp, nhưng giữ nguyên cùng instant ở điều kiện lọc.

### 9.4. Khoảng nửa mở và biên bucket

Nên chuẩn hóa time range theo `[start, stop)`:

```text
time >= start AND time < stop
```

Flux `range()` bao gồm start và loại stop. SQL dùng cùng toán tử. InfluxQL cũng có thể dùng `< stop`; tránh dùng `<= stop` trong một query và `< stop` trong query khác vì điểm đúng ở biên sẽ chỉ xuất hiện ở một kết quả.

Đối với aggregate, timestamp kết quả thường là mốc bucket chứ không phải timestamp gốc. So sánh cả giá trị aggregate và nhãn bucket, không nhầm `window_start` với timestamp của điểm cuối cùng trong cửa sổ.

## 10. Các khác biệt dữ liệu có thể làm phép đối chiếu sai

### 10.1. Tag và field không phải cùng một loại chiều dữ liệu

| Chủ đề | InfluxQL | Flux | SQL InfluxDB 3 |
| --- | --- | --- | --- |
| Tag | Chuỗi, thường là chiều series; lọc bằng `WHERE`, nhóm bằng `GROUP BY` | Cột tag, thường nằm trong group key; lọc bằng `filter()`, đổi nhóm bằng `group()` | Cột tag có kiểu chuỗi; lọc và `GROUP BY` như cột |
| Field | Giá trị đo có kiểu; dùng trong `SELECT` và aggregate | Được trải thành `_field` + `_value`; mỗi field thường là table/nhóm riêng | Cột field có kiểu; dùng trực tiếp trong `SELECT`, `WHERE`, aggregate |
| Nhóm theo tag | `GROUP BY tag` | Group key/`group()` | `GROUP BY tag` |
| Nhóm theo field | `GROUP BY` không hỗ trợ field | Có thể đưa `_field` vào group key | Có thể `GROUP BY` field column nếu kiểu và mục đích phù hợp |

Nếu query Flux lọc `temperature_c` nhưng query SQL không lọc cột field tương ứng, hai query đang xử lý các tập dữ liệu khác nhau. Nếu InfluxQL `GROUP BY device_id` mà Flux group theo cả `device_id` và `_field`, số table khác nhau là bình thường; cần chuẩn hóa group grain trước khi so kết quả.

### 10.2. Tag trong kết quả InfluxQL có thể là series metadata

InfluxQL trả kết quả theo series. Khi xem CLI, tag thường xuất hiện trong phần metadata của series. Flux và SQL thường trình bày tag như cột trong record/row. Một bộ so sánh chỉ đọc các hàng mà bỏ metadata tag có thể gộp nhầm dữ liệu của nhiều thiết bị có timestamp giống nhau.

Trước khi diff, tạo khóa chuẩn:

```text
(measurement, site, device_id, time, field)
```

Với kết quả dạng rộng, khóa hàng thường là:

```text
(measurement, site, device_id, time)
```

### 10.3. Field thiếu không giống field bằng 0

Một point có thể không chứa `pressure_bar`. Khi đó:

- InfluxQL không có field value để trả ở điểm đó; truy vấn theo field có thể không có hàng tương ứng.
- Flux không có record `_field = "pressure_bar"` tại timestamp đó; `fill()` không tự tạo record cho field chưa tồn tại.
- SQL có thể biểu diễn cột field đó là `NULL` trong row có các field khác, tùy cách bảng được tạo và kết quả query.

Không tự thay giá trị thiếu bằng 0 khi import sang engine khác. Nếu nghiệp vụ cần “không đo được” thành một trạng thái rõ ràng, giữ null/missing hoặc thêm cột chất lượng dữ liệu; chỉ dùng 0 khi nó thực sự là số đo.

### 10.4. Kiểu field phải giữ nguyên

Một field số có thể được gửi dưới dạng integer hoặc float. Line protocol phân biệt integer bằng hậu tố `i`; nếu bỏ hậu tố, giá trị số thường được hiểu là float. Khi import/migrate:

- Không cast mọi số về string để tiện export.
- Không cast integer sang float nếu so sánh chính xác hoặc logic downstream phụ thuộc kiểu.
- Không để cùng một field có kiểu khác nhau giữa các shard/bản sao.
- Với SQL, kiểm tra kiểu cột qua schema thay vì chỉ nhìn vài giá trị được format.

Nếu một engine trả `38` và engine khác trả `38.0`, giá trị số có thể bằng nhau nhưng schema/type khác. Phép kiểm tra phải tách so sánh giá trị và so sánh kiểu dữ liệu.

### 10.5. Duplicate point và ghi lại cùng timestamp

Một điểm được định danh bởi measurement/table, tag set và timestamp. Nếu nạp cùng một khóa nhiều lần, hành vi merge/overwrite có thể phụ thuộc thế hệ:

- InfluxDB 1.x mô tả field set của điểm trùng được hợp nhất; khi cùng field bị ghi lại, giá trị mới ghi đè giá trị cũ.
- InfluxDB 3 Core cảnh báo overwrite điểm trùng không có tính xác định; khi nhiều lần ghi cùng measurement, tag set và timestamp được flush/compact, query có thể thấy một trong các phiên bản.

Vì vậy không tạo fixture bằng cách ghi lại cùng một point với giá trị khác nhau rồi kỳ vọng ba phiên bản sẽ chọn cùng giá trị. Dùng timestamp duy nhất cho mỗi lần đo hoặc mô hình append-only có version/change timestamp. Loại duplicate không xác định trước khi kiểm tra parity.

### 10.6. Retention và thời gian lưu giữ

InfluxQL 1.x có database/retention policy; InfluxDB 2.x dùng bucket với retention; InfluxDB 3 dùng database/table và cấu hình retention riêng. Cùng query nhưng một môi trường đã xóa dữ liệu cũ sẽ trả ít hàng hơn. Ghi rõ:

- retention của nguồn;
- time range được yêu cầu;
- time range thực tế còn tồn tại;
- có downsampling/continuous query/task nào đã thay thế dữ liệu thô hay chưa.

Không so query “24 giờ” nếu một nguồn không còn đủ 24 giờ dữ liệu.

## 11. Bảng khác biệt ngữ nghĩa cần kiểm soát

| Hạng mục | InfluxQL | Flux | SQL InfluxDB 3 | Quy tắc để so sánh |
| --- | --- | --- | --- | --- |
| Giới hạn thời gian | `WHERE time ...` | `range(start, stop)` | `WHERE time ...` | Dùng cùng UTC instant và `[start, stop)` |
| Measurement/table | `FROM measurement` | `r._measurement` | `FROM table` | Ánh xạ đúng cùng measurement |
| Tag filter | `WHERE tag='x'` | `filter(r.tag == "x")` | `WHERE tag='x'` | Cùng tag key/value |
| Field filter | Field key trong SELECT/WHERE | `_field` và `_value` | Field column | Lọc cùng field và cùng kiểu |
| Nhóm theo tag | `GROUP BY tag` | Group key/`group()` | `GROUP BY tag` | Cùng group grain |
| Nhóm theo field | Không hỗ trợ | Có thể group theo `_field` | Có thể group theo field column | Không thêm field vào group ở một engine mà bỏ ở engine khác |
| Time bucket | `GROUP BY time(10m)` | `aggregateWindow(every: 10m)` | `DATE_BIN(INTERVAL '10 minutes', time, origin)` | Cùng độ dài, offset/origin và nhãn bucket |
| Nhãn aggregate time | Đầu bucket trong kết quả GROUP BY time() | Mặc định `_stop`; đặt `timeSrc: "_start"` để khớp | `DATE_BIN` trả đầu bucket | So cùng timestamp đại diện |
| Lọc sau aggregate | Subquery trong FROM (không có HAVING) | `filter()` sau aggregate | `HAVING` | Đặt điều kiện cùng giai đoạn |
| Empty window | `fill()` | `createEmpty` và/hoặc xử lý null | Cần time spine nếu muốn sinh hàng rỗng | Chọn cùng chính sách gap |
| Latest field | `LAST(field)` | `last()` sau khi lọc field | `selector_last(field, time)` | Cùng field, time range, null policy |
| Thứ tự kết quả | Không giả định nếu thiếu ORDER BY | `sort()` khi cần | `ORDER BY` | Sắp theo khóa ổn định trước khi diff |
| Timestamp output | RFC3339 hoặc epoch precision theo API | Time value, thường UTC | TIMESTAMP nanosecond | Chuẩn hóa UTC/ns |

## 12. Quy trình đối chiếu có thể lặp lại

### 12.1. Trước khi chạy

1. Ghi lại phiên bản InfluxDB và query language của từng môi trường.
2. Ghi rõ nguồn: database/retention policy, bucket hoặc database/table.
3. Chốt schema: measurement, tag keys, field keys và kiểu field.
4. Chuẩn bị fixture bất biến hoặc snapshot cùng một thời điểm.
5. Chốt time range UTC, start inclusive và stop exclusive.
6. Chốt window interval, offset/origin, fill và cách chọn latest.

### 12.2. Khi chạy từng truy vấn

1. Chạy query thô trước, chưa aggregate.
2. Xuất cả tag/series metadata và field value.
3. Chuẩn hóa kết quả về cùng schema dạng rộng hoặc cùng tuple dạng dài.
4. Chạy aggregate với cùng field, group dimensions và time bucket.
5. Chạy query có filter sau aggregate.
6. Chạy selector/latest trên cùng field và time range.
7. Lưu câu truy vấn, thời gian chạy, số hàng và dữ liệu kết quả.

### 12.3. Khi diff kết quả

Chuẩn hóa trước khi so sánh:

- Timestamp về UTC nanosecond.
- Tag/field key về cùng tên logic.
- Chuỗi tag giữ nguyên phân biệt hoa thường.
- Số dùng cùng quy tắc tolerance; không làm tròn trước khi so sánh.
- Null/missing được phân biệt với zero và empty string.
- Hàng được sắp theo measurement, tag set, time và field.

Phân loại chênh lệch thành:

1. **Thiếu/thừa hàng:** khác tập điểm hoặc time range.
2. **Khác tag/series:** mất tag metadata hoặc sai group key.
3. **Khác timestamp:** timezone, precision, range boundary hoặc bucket alignment.
4. **Khác giá trị:** field type, fill, filter stage, aggregate hoặc duplicate point.
5. **Khác thứ tự:** thiếu sort/order, nhưng tập hàng và giá trị có thể vẫn giống nhau.

## 13. Bài lab: đối chiếu ba truy vấn trên fixture cảm biến

Lab sử dụng fixture ở mục 2. Thực hiện trên ba môi trường tương ứng hoặc các bản sao dữ liệu đã được xác minh. Các query chỉ đọc dữ liệu.

### Bước 1 — Đối chiếu truy vấn thô

Chạy ba query tại mục 4. Chuẩn hóa kết quả thành sáu hàng của `plant-a`. Xác nhận:

- Có đúng hai thiết bị.
- Mỗi thiết bị có ba timestamp.
- Timestamp đầu được lấy và stop bị loại.
- Nhiệt độ/áp suất không bị tráo field.

### Bước 2 — Đối chiếu aggregate 10 phút

Chạy ba query tại mục 5. Đặt InfluxQL `fill(none)`, Flux `createEmpty: false`, SQL không tạo time spine. Xác nhận nhãn bucket đều là đầu cửa sổ UTC và giá trị trung bình giống nhau.

### Bước 3 — Đối chiếu điều kiện sau aggregate

Chạy query tại mục 6 để giữ bucket có mean temperature trên 38 °C. Kiểm tra filter được áp dụng sau khi tính mean trong cả ba engine. Thử cố ý chuyển filter vào trước aggregate để quan sát kết quả thay đổi và giải thích nguyên nhân.

### Bước 4 — Đối chiếu latest field

Chạy query tại mục 8 cho `temperature_c`. So timestamp và value theo từng `device_id`. Sau đó thử với `pressure_bar`; nếu dữ liệu field được ghi lệch timestamp, giải thích vì sao latest timestamp có thể khác nhau.

### Bước 5 — Mô phỏng dữ liệu thiếu

Tạo một bản fixture riêng trong môi trường thử nghiệm, bỏ field `pressure_bar` ở một timestamp. Quan sát khác biệt giữa missing record ở Flux/InfluxQL và null trong SQL. Không điền 0 tự động. Chạy lại với từng chính sách fill và ghi rõ kết quả mong đợi.

### Bước 6 — Báo cáo parity

Lập bảng cho mỗi truy vấn:

| Query | Số hàng InfluxQL | Số hàng Flux | Số hàng SQL | Khớp giá trị? | Chênh lệch/giải thích |
| --- | ---: | ---: | ---: | --- | --- |
| Raw points |  |  |  |  |  |
| Mean per 10m |  |  |  |  |  |
| Mean > 38 |  |  |  |  |  |
| Latest temperature |  |  |  |  |  |
| Missing pressure |  |  |  |  |  |

Không ghi `PASS` chỉ vì số hàng bằng nhau. Cần so khóa, timestamp, giá trị, null và kiểu dữ liệu.

## 14. Khác biệt phiên bản và giới hạn tương thích

### 14.1. InfluxQL 1.x và compatibility API

InfluxQL được thiết kế quanh measurement, tag, field và series. InfluxDB 2.x hỗ trợ InfluxQL qua API tương thích v1 với cấu hình database/retention policy mapping. InfluxDB 3 cũng có InfluxQL API tương thích v1, nhưng không nên giả định mọi hành vi hoặc tính năng của OSS 1.x có mặt y nguyên trong mọi sản phẩm 3.x.

### 14.2. Flux trên InfluxDB 2.x

Flux dùng bucket và pipeline stream of tables. `group()` thay đổi group key, `aggregateWindow()` tạo cửa sổ và có các tham số kiểm soát timestamp đầu ra. Flux không phải query language được hỗ trợ chính thức cho InfluxDB 3; khi chuyển sang 3.x, cần chuyển logic sang SQL hoặc InfluxQL theo khả năng sản phẩm.

### 14.3. SQL trên InfluxDB 3

SQL của InfluxDB 3 dựa trên Apache Arrow DataFusion. Measurement được truy vấn như table; tags, fields và timestamp xuất hiện thành cột. SQL hỗ trợ `GROUP BY`, `HAVING`, `DATE_BIN`, selector và các phép quan hệ khác. Một truy vấn SQL trên InfluxDB 3 không phải cú pháp có thể chép nguyên sang InfluxDB 1.x.

### 14.4. Không đồng nhất sản phẩm và phiên bản

Trước khi kết luận parity, ghi rõ OSS/Enterprise/Cloud, phiên bản server và API đang dùng. Một số giới hạn về time range, retention, function và compatibility API phụ thuộc sản phẩm. Nếu query bị từ chối cú pháp, xác minh feature support của phiên bản trước khi xem đó là sai lệch dữ liệu.

## 15. Tài liệu chính thức để kiểm chứng

1. [InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): measurement, tag, field, WHERE, GROUP BY tag/time và fill.
2. [InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/): aggregate/selector, LAST(), timestamp trả về và fill behavior.
3. [Flux aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/): cửa sổ, createEmpty, timeSrc/timeDst và yêu cầu _start/_stop.
4. [Flux group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/): group key và việc group() không bảo đảm sort order.
5. [Flux last()](https://docs.influxdata.com/flux/v0/stdlib/universe/last/): hàng cuối không null trong từng input table.
6. [Flux fill()](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): fill null hiện có và giới hạn không tự tạo empty time windows.
7. [InfluxDB 3 SQL WHERE](https://docs.influxdata.com/influxdb3/core/reference/sql/where/): lọc tag, field và time range trong SQL.
8. [InfluxDB 3 SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): kiểu dữ liệu và timestamp nanosecond.
9. [InfluxDB 3 DATE_BIN/time functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): căn bucket và origin.
10. [InfluxDB 3 SQL selectors](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/selector/): selector trả cả timestamp và value.
11. [InfluxDB line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): point identity, tag set, field set và duplicate point behavior.
12. [InfluxDB 3 query languages](https://docs.influxdata.com/influxdb3/core/get-started/query/): SQL/InfluxQL và vị trí của Flux trong các thế hệ sản phẩm.

**Ghi nhớ:** Chỉ có thể kết luận InfluxQL, Flux và SQL cho kết quả tương đương sau khi chuẩn hóa cùng điểm dữ liệu, tag set, field type, timestamp, time range, bucket alignment, filter stage và gap policy. InfluxQL chia kết quả theo series; Flux chia stream theo group key; SQL trả bảng cột. Hãy so sánh ngữ nghĩa và khóa dữ liệu trước khi so số hàng hoặc định dạng hiển thị.
