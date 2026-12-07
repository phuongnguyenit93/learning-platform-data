# Giới hạn thời gian, chọn cột và giảm dữ liệu quét

## Mục tiêu và phạm vi

Một truy vấn time-series nhanh thường bắt đầu bằng ba quyết định: **đọc đúng khoảng thời gian, lấy đúng cột và lọc đúng tập series**. Nếu dashboard chỉ cần nhiệt độ của dây chuyền A trong một giờ gần nhất, truy vấn không nên đọc mọi measurement, mọi field và mọi series trong nhiều tháng rồi mới loại dữ liệu ở bước cuối.

Bài này tập trung vào cách thu hẹp dữ liệu cần xử lý trong InfluxDB bằng time predicate, projection và filter. Ví dụ phân biệt theo thế hệ:

- **InfluxDB 1.x:** InfluxQL, measurement, retention policy và điều kiện thời gian trong WHERE.
- **InfluxDB 2.x:** Flux là ngôn ngữ truy vấn phổ biến; range() tạo time bounds và các thao tác pushdown cần được đặt sớm. InfluxQL vẫn có thể dùng qua compatibility API khi triển khai phù hợp.
- **InfluxDB 3.x:** SQL và InfluxQL; Flux không được hỗ trợ. Engine columnar có lợi khi chỉ chọn những cột cần thiết. InfluxDB 3 Core còn có giới hạn time range khoảng 72 giờ cho một query.

Sau bài học, bạn có thể:

- Giải thích vì sao time range, số series, số cột và độ phân giải ảnh hưởng đến lượng dữ liệu quét.
- Viết time predicate có start/stop rõ ràng trong InfluxQL, Flux và SQL.
- Chỉ lấy field/tag cần thiết thay cho wildcard.
- Đặt filter sớm để tận dụng index hoặc pushdown phù hợp với phiên bản.
- Phân biệt số điểm trả về với lượng dữ liệu mà engine phải đọc.
- Dùng aggregation/downsampling và profiler/query plan để kiểm chứng hiệu quả.
- Thiết kế query cho dashboard và alert có giới hạn dữ liệu ổn định.

## 1. Mô hình chi phí của một truy vấn time-series

### 1.1. Bốn yếu tố quyết định lượng công việc

Có thể hình dung công việc của một truy vấn qua bốn yếu tố:

1. **Time span:** khoảng thời gian truy vấn bao phủ. Khoảng càng dài thường chứa càng nhiều điểm.
2. **Series/partition được chọn:** số thiết bị, host, sensor hoặc tag combination phù hợp với điều kiện.
3. **Columns/fields được đọc:** số field và tag cần lấy hoặc dùng trong tính toán.
4. **Resolution:** độ phân giải dữ liệu đầu vào và độ phân giải kết quả. Một giây một điểm trong 30 ngày khác xa một phút một điểm trong 30 ngày.

Ví dụ, một sensor gửi một điểm mỗi giây:

| Khoảng thời gian | Số điểm xấp xỉ trên một series |
|---|---:|
| 15 phút | 900 |
| 1 giờ | 3.600 |
| 24 giờ | 86.400 |
| 30 ngày | 2.592.000 |
| 180 ngày | 15.552.000 |

Nếu truy vấn 500 sensor trong 180 ngày ở tần suất một giây, tập dữ liệu đầu vào có thể lên đến hàng tỷ điểm trước khi tính toán. Một dashboard thường chỉ hiển thị vài trăm hoặc vài nghìn điểm, nhưng điều đó không có nghĩa engine chỉ phải đọc số điểm tương ứng.

### 1.2. Phân biệt dữ liệu quét, dữ liệu xử lý và dữ liệu trả về

Ba đại lượng này không đồng nhất:

| Đại lượng | Ý nghĩa |
|---|---|
| Data scanned/read | Dữ liệu hoặc file/column mà engine cần đọc để thực hiện query |
| Rows processed | Số hàng đi qua các bước lọc, group, aggregate, join hoặc sort |
| Rows returned | Số hàng cuối cùng gửi về client |

LIMIT 100 có thể làm response chỉ có 100 hàng, nhưng không phải lúc nào cũng làm engine chỉ đọc 100 điểm. Nếu cần tìm 100 hàng mới nhất trong một tập rất rộng, engine vẫn có thể phải xác định ứng viên, áp dụng filter hoặc sắp xếp trước khi trả kết quả.

Tương tự, GROUP BY time(5m) làm kết quả gọn hơn, nhưng nếu tính trung bình từ dữ liệu thô trong một năm thì engine vẫn phải đọc dữ liệu đầu vào thuộc khoảng thời gian đó. Khi cần truy vấn lịch sử dài với chi phí thấp, hãy tạo dữ liệu downsample/rollup và query trực tiếp dữ liệu đã tổng hợp.

### 1.3. Quy tắc ưu tiên khi viết query

Một thứ tự tư duy hữu ích:

1. Xác định start và stop.
2. Chọn measurement/table.
3. Chọn các field/tag cần trả về.
4. Lọc theo tag/dimension có giá trị chọn lọc.
5. Tính toán hoặc aggregate ở mức cần thiết.
6. Chỉ sort, join, pivot hoặc transform khi thực sự cần.

Không phải mọi engine đều thực thi đúng thứ tự cú pháp theo nghĩa vật lý; query optimizer có thể tái sắp xếp. Tuy nhiên, viết query theo thứ tự này giúp bạn thể hiện rõ ý định và tận dụng các tối ưu mà ngôn ngữ/engine hỗ trợ.

## 2. Giới hạn time range đúng cách

### 2.1. Dùng cả start và stop

Time predicate thường là điều kiện có tác động lớn nhất đến tập dữ liệu. Nên xác định hai đầu khoảng:

```text
[start_time, stop_time)
```

Khoảng nửa mở bao gồm start và loại stop. Cách này giúp hai cửa sổ liên tiếp không lấy trùng điểm ở ranh giới:

```text
Window A: [10:00, 10:05)
Window B: [10:05, 10:10)
```

Điểm có timestamp đúng 10:05 chỉ thuộc Window B.

Trong truy vấn thực tế, ưu tiên time >= start AND time < stop. Dùng timestamp UTC có hậu tố Z cho thời điểm tuyệt đối để tránh nhầm múi giờ giữa dashboard, client và server.

### 2.2. InfluxDB 1.x — InfluxQL

InfluxQL cho phép lọc timestamp trong WHERE. Nhiều câu SELECT không có time predicate có thể bao phủ gần như toàn bộ miền timestamp hợp lệ. Vì vậy, đừng dựa vào time range mặc định; hãy luôn ghi rõ khoảng cần đọc.

Ví dụ chỉ lấy nhiệt độ của một sensor trong 30 phút:

```sql
SELECT "temperature"
FROM "machine"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:30:00Z'
  AND "site" = 'line-a'
  AND "sensor_id" = 'sensor-17'
```

Với khoảng tương đối, dùng now():

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 30m
  AND time < now()
  AND "site" = 'line-a'
```

Trong InfluxQL, cần có khoảng trắng giữa toán tử trừ/cộng và duration literal. Dùng dấu nháy đơn cho giá trị tag/string trong WHERE.

Một số lưu ý:

- GROUP BY time() cần time range rõ ràng; nếu không, kết quả có thể bị giới hạn theo mặc định đến now().
- InfluxQL không hỗ trợ OR để biểu diễn nhiều time range rời nhau trong WHERE. Nếu cần nhiều khoảng rời, thực hiện các query riêng hoặc thiết kế điều kiện khác phù hợp.
- Với subquery, đặt time bounds ở query ngoài thường hiệu quả hơn đặt chúng chỉ bên trong subquery.

### 2.3. InfluxDB 2.x — Flux

Trong Flux, range() là bước tạo giới hạn thời gian. Một Flux query cần có range hữu hạn:

```flux
from(bucket: "telemetry")
    |> range(start: -30m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a" and
        r.sensor_id == "sensor-17"
    )
```

range() lọc theo _time, đồng thời tạo các cột _start và _stop trong bảng Flux. stop là mốc loại trừ; dùng stop: now() để query đến thời điểm hiện tại.

Không đợi đến cuối pipeline mới gọi range(). Các bước non-pushdown ở trước có thể khiến dữ liệu lớn được đưa vào memory trước khi thu hẹp thời gian.

### 2.4. InfluxDB 3.x — SQL

Trong InfluxDB 3, SQL dùng cột time trong WHERE:

```sql
SELECT time, temperature, site, sensor_id
FROM machine
WHERE
  time >= now() - INTERVAL '30 minutes'
  AND time < now()
  AND site = 'line-a'
  AND sensor_id = 'sensor-17'
```

now() trả về thời điểm hiện tại theo UTC. Có thể dùng timestamp tuyệt đối:

```sql
SELECT time, temperature
FROM machine
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:30:00Z'
```

InfluxDB 3 cũng hỗ trợ InfluxQL. Ví dụ tương đương:

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 30m
  AND time < now()
  AND "site" = 'line-a'
```

Flux — ngôn ngữ của InfluxDB 2 — không được hỗ trợ trong InfluxDB 3. Khi chuyển workload từ v2 sang v3, cần chuyển logic query sang SQL hoặc InfluxQL, không chỉ thay endpoint.

### 2.5. Lưu ý giới hạn 72 giờ của InfluxDB 3 Core

InfluxDB 3 Core áp dụng giới hạn time range khoảng 72 giờ cho mỗi query, cho cả dữ liệu gần hiện tại và dữ liệu lịch sử. Đây là giới hạn của Core nhằm giữ hiệu năng query ổn định, không phải quy tắc chung của mọi sản phẩm InfluxDB 3.

Nếu dashboard cần xem 30 ngày trên Core:

- Query raw data theo các cửa sổ không vượt giới hạn.
- Hoặc lưu dữ liệu đã downsample theo phút/giờ để giảm số điểm cần đọc.
- Nếu workload cần query raw range dài hơn, kiểm tra edition/sản phẩm và giới hạn của deployment trước khi thiết kế.

Không chia một query dài thành nhiều query song song một cách máy móc. Nhiều query nhỏ có thể làm tăng số request, tải CPU và chi phí ghép kết quả. Chọn kích thước cửa sổ phù hợp với năng lực server và giới hạn API/client.

## 3. Chỉ chọn các cột cần thiết

### 3.1. InfluxQL: tránh SELECT *

Trong InfluxQL:

- SELECT * trả về mọi field và tag.
- SELECT "temperature" chỉ trả field đó.
- Muốn trả tag, phải chỉ rõ tag cùng ít nhất một field.
- Nếu chỉ chọn tag mà không có field, query trả kết quả rỗng.

Ví dụ:

```sql
-- Rộng: trả toàn bộ field và tag của measurement
SELECT *
FROM "machine"
WHERE time >= now() - 15m

-- Hẹp: chỉ trả field cần vẽ và tag cần phân nhóm
SELECT "temperature", "site"
FROM "machine"
WHERE time >= now() - 15m
  AND "site" = 'line-a'
```

Nếu field key và tag key có cùng tên, dùng cú pháp ::field và ::tag để phân biệt:

```sql
SELECT "status"::field, "status"::tag, "temperature"::field
FROM "machine"
WHERE time >= now() - 15m
```

### 3.2. Flux: thu hẹp bảng sau các bước pushdown

Flux thường trả về các cột hệ thống như _time, _measurement, _field, _value cùng tag columns. Nếu bước sau chỉ cần một vài cột, dùng keep() để làm bảng gọn hơn:

```flux
from(bucket: "telemetry")
    |> range(start: -30m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
```

Đặt range() và các filter có thể pushdown trước các bước biến đổi bảng. keep() giúp giảm số cột mà các bước tiếp theo và client phải xử lý; không nên giả định riêng keep() thay thế được time predicate hoặc luôn được đẩy xuống storage.

### 3.3. SQL trong InfluxDB 3: projection có ý nghĩa trực tiếp

InfluxDB 3 sử dụng storage/query engine theo hướng columnar. Engine chỉ cần xử lý những cột được query yêu cầu, nên projection rõ ràng có thể giảm dữ liệu đọc và xử lý, đặc biệt với table rộng:

```sql
-- Rộng
SELECT *
FROM machine
WHERE time >= now() - INTERVAL '1 hour'

-- Hẹp
SELECT time, temperature, site
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'line-a'
```

Nếu table có hàng trăm hoặc hàng nghìn cột, SELECT * có thể làm tăng đáng kể công việc so với chỉ lấy vài cột. Với table nhỏ, chênh lệch có thể không lớn; hãy đo trên schema và workload thực tế.

### 3.4. Chọn cột cho mục đích hiển thị

Một panel line chart thường cần timestamp, một field số và tag để phân biệt series nếu có nhiều đường. Không lấy thêm payload JSON, message, trạng thái dài hoặc metadata không hiển thị trên panel. Nếu panel cần tooltip, chỉ bổ sung cột mà tooltip thật sự sử dụng.

Một alert threshold thường chỉ cần timestamp, field được kiểm tra và tag dùng để định danh đối tượng. Không cần trả về mọi field của measurement.

## 4. Lọc sớm và giảm số series được chọn

### 4.1. Ưu tiên điều kiện tag chính xác

Tag thường dùng để định danh dimension như site, host, sensor_id, region hoặc device_type. Khi dashboard chỉ hiển thị một dây chuyền, filter theo tag ngay trong query:

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" = 'line-a'
  AND "device_type" = 'pump'
```

Trong Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r.site == "line-a" and
        r.device_type == "pump" and
        r._field == "temperature"
    )
```

Trong SQL:

```sql
SELECT time, temperature, site, device_type
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'line-a'
  AND device_type = 'pump'
```

Điều kiện tag equality thường giúp chọn ít series hơn so với query toàn bộ measurement. Trong TSM của InfluxDB 1.x/2.x, tag values được index, còn field values không được index theo cùng cách. Vì vậy, nếu một dimension thường xuyên dùng để thu hẹp series, hãy cân nhắc biểu diễn nó bằng tag phù hợp thay vì field; vẫn phải xem xét cardinality và schema design.

Trong InfluxDB 3, index mặc định bao gồm time và tag columns. Enterprise có thể cấu hình custom file index cho một số string columns được query thường xuyên. Điều này không có nghĩa mọi field đều nên chuyển thành tag; chọn loại cột theo ý nghĩa dữ liệu và query workload.

### 4.2. Dùng giá trị filter tĩnh trong Flux

Flux có thể pushdown một số phép filter() xuống data source. Tuy nhiên, filter chỉ pushdown được khi các giá trị so sánh là tĩnh theo cách optimizer hỗ trợ. Biểu thức tính toán trực tiếp bên trong filter có thể ngăn pushdown.

Ví dụ không tốt:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == v.provider + v.region)
```

Tính giá trị trước, rồi dùng biến trong filter:

```flux
region = v.provider + v.region

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == region)
```

Đặt filter() và các function combination có pushdown ở đầu pipeline. Khi một function không pushdown chạy, Flux có thể phải đưa dữ liệu đã lấy về memory để xử lý các bước sau.

### 4.3. Hạn chế regex khi equality là đủ

Trong InfluxQL, regex hữu ích khi cần khớp nhiều tag value, nhưng phép so sánh regex thường tốn tính toán hơn so sánh chuỗi chính xác.

Ví dụ:

```sql
-- Nếu biết chính xác tag value, dùng equality
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" = 'line-a'

-- Regex chỉ nên dùng khi thực sự cần khớp nhiều giá trị
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" =~ /^(line-a|line-b)$/
```

Không dùng regex để thay thế một danh sách tag value cố định nếu có thể biểu diễn bằng các query cụ thể hoặc filter phù hợp hơn.

### 4.4. Không chuyển filter thành phép tính trên timestamp

Hãy so sánh trực tiếp cột thời gian với hai mốc:

```sql
-- Nên: time predicate trực tiếp
SELECT temperature
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
```

Tránh thiết kế query phải biến đổi từng timestamp trước khi so sánh, chẳng hạn áp dụng hàm định dạng/ngày lên time trong WHERE. Tính mốc start/stop trước, sau đó so sánh trực tiếp với time.

## 5. Đặt filter trước phép biến đổi tốn tài nguyên

### 5.1. Flux: pushdown trước map, join, pivot

Các function như map(), reduce(), join(), union() và pivot() có thể dùng nhiều CPU hoặc memory. Đừng gọi chúng trước khi đã giới hạn time range, measurement, field và tag.

Ví dụ pipeline dễ tạo lượng xử lý lớn:

```flux
from(bucket: "telemetry")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
    |> range(start: -1h)
```

Pipeline được thu hẹp trước:

```flux
from(bucket: "telemetry")
    |> range(start: -1h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        (r._field == "temperature" or r._field == "pressure") and
        r.site == "line-a"
    )
    |> pivot(
        rowKey: ["_time", "site"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
```

Ví dụ thứ hai chỉ pivot các field và series trong phạm vi cần xử lý. Chỉ đưa pivot() vào khi cần ghép field thành cột; nếu một field query riêng là đủ, bỏ pivot.

### 5.2. Dùng set thay cho map khi gán giá trị tĩnh

Nếu cần thêm một cột có giá trị cố định, Flux set() thường hiệu quả hơn map():

```flux
data
    |> set(key: "environment", value: "production")
```

Chỉ dùng map() khi giá trị mới phụ thuộc vào dữ liệu của từng row:

```flux
data
    |> map(fn: (r) => ({r with normalized = r.raw_value / 100.0}))
```

### 5.3. SQL/InfluxQL: lọc trước khi sort hoặc aggregate rộng

Với SQL và InfluxQL, viết WHERE đủ chọn lọc trước GROUP BY hoặc ORDER BY. Engine có thể tối ưu plan, nhưng một query sort hàng triệu hàng hoặc aggregate hàng tỷ điểm vẫn có chi phí lớn.

Không dùng ORDER BY time DESC cho mọi query nếu client chỉ cần biểu đồ theo thời gian tăng dần hoặc kết quả không yêu cầu thứ tự cụ thể. Trong InfluxQL, thứ tự mặc định theo thời gian tăng dần; trong SQL, chỉ yêu cầu ORDER BY khi logic hoặc hiển thị cần nó.

## 6. Giảm độ phân giải kết quả bằng aggregation

### 6.1. Khi nào cần aggregate

Dashboard 24 giờ không nhất thiết phải vẽ từng điểm mỗi giây. Màn hình có chiều rộng 1.200 pixel không thể hiển thị hàng triệu điểm một cách hữu ích. Có thể tổng hợp dữ liệu thành trung bình, min/max hoặc percentile theo cửa sổ thời gian.

Chọn interval theo time range người dùng đang xem, độ rộng panel, chu kỳ biến động của metric và mục tiêu alert. Không tăng interval quá lớn cho alert cần phát hiện spike ngắn. Dashboard xu hướng có thể dùng interval dài hơn dashboard điều tra.

### 6.2. InfluxQL: GROUP BY time()

Ví dụ trung bình nhiệt độ theo phút:

```sql
SELECT MEAN("temperature")
FROM "machine"
WHERE time >= now() - 6h
  AND time < now()
  AND "site" = 'line-a'
GROUP BY time(1m), "site"
fill(none)
```

GROUP BY time(1m) tạo các cửa sổ một phút. fill(none) không tạo giá trị giả cho các cửa sổ không có dữ liệu. Chọn fill behavior theo ý nghĩa dữ liệu; không mặc định điền 0 nếu 0 có thể bị hiểu là một phép đo thật.

### 6.3. Flux: aggregateWindow()

Ví dụ tương đương:

```flux
from(bucket: "telemetry")
    |> range(start: -6h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
```

Tránh cửa sổ quá nhỏ khi time range lớn. Nhiều cửa sổ làm tăng công việc gán row vào window và tính aggregate. Nếu truy vấn sáu tháng, every: 1m có thể tạo số lượng window rất lớn; cân nhắc 15m hoặc 1h tùy mục đích.

### 6.4. InfluxDB 3 SQL: DATE_BIN()

Trong SQL, có thể nhóm theo time interval bằng date_bin():

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  site,
  avg(temperature) AS avg_temperature
FROM machine
WHERE time >= now() - INTERVAL '6 hours'
  AND time < now()
  AND site = 'line-a'
GROUP BY 1, site
ORDER BY 1, site
```

DATE_BIN() gom timestamp vào các cửa sổ cố định. Đặt time filter và tag filter trong WHERE để giới hạn tập dữ liệu trước khi nhóm. Chỉ trả window_start, tag dùng để phân nhóm và aggregate cần hiển thị.

### 6.5. Aggregation không thay thế downsampling

Aggregation trong query vẫn phải đọc các điểm raw cần thiết trong khoảng được yêu cầu. Nếu dashboard thường xuyên cần xu hướng 90 ngày, hãy cân nhắc lưu rollup theo phút/giờ:

```text
Raw bucket/table:
  temperature mỗi 1 giây, retention 7 ngày

Rollup bucket/table:
  avg/min/max temperature mỗi 1 phút, retention 180 ngày

Dashboard:
  0–6 giờ       -> raw hoặc rollup 1 phút
  6 giờ–7 ngày  -> rollup 1 phút
  7–180 ngày    -> rollup 1 giờ
```

Đây là ví dụ thiết kế, không phải retention mặc định. Chọn retention và interval theo yêu cầu điều tra, chi phí lưu trữ và độ chính xác mà người dùng cần.

## 7. Tối ưu query cho dashboard và alert

### 7.1. Dashboard phải tôn trọng time picker

Dashboard thường có time picker cho phép người xem đổi khoảng thời gian. Query nên dùng start/stop do dashboard truyền vào thay vì hard-code 30 ngày trong mọi panel.

Khi time range mở rộng, tăng aggregation interval tương ứng. Ví dụ:

| Time range | Interval gợi ý cho panel xu hướng |
|---|---|
| 15 phút | 5–15 giây |
| 1 giờ | 15–30 giây |
| 24 giờ | 1–5 phút |
| 7 ngày | 5–15 phút |
| 30 ngày | 15–60 phút |

Các con số chỉ là điểm bắt đầu. Dựa vào chu kỳ thu thập, độ rộng panel và mức độ chi tiết người dùng cần để chọn interval thực tế.

### 7.2. Không dùng cùng query cho panel tổng quan và panel điều tra

Panel tổng quan thường cần time range vừa đủ, ít field, aggregate theo khoảng thời gian và một vài dimension quan trọng. Panel điều tra có thể cần raw points, nhiều tag và khoảng thời gian ngắn hơn. Tách hai nhu cầu thành hai query giúp dashboard tổng quan không phải trả chi phí của truy vấn điều tra.

### 7.3. Alert cần cửa sổ đánh giá rõ ràng

Alert kiểm tra nhiệt độ trung bình 5 phút không giống alert phát hiện bất kỳ spike nào trong 5 phút. Xác định rõ:

- Cửa sổ dữ liệu cần đánh giá.
- Hàm aggregate (mean, max, last).
- Chu kỳ đánh giá.
- Cách xử lý khi thiếu dữ liệu.
- Tag nào định danh alert instance.

Ví dụ alert dùng maximum để không bỏ qua spike:

```flux
from(bucket: "telemetry")
    |> range(start: -5m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> max()
```

Nếu dùng mean() thay cho max(), một spike ngắn có thể bị trung bình hóa và không vượt ngưỡng. Đây là lựa chọn ngữ nghĩa của alert, không chỉ là tối ưu hiệu năng.

### 7.4. Không query toàn bộ dữ liệu chỉ để hiển thị trạng thái mới nhất

Nếu panel chỉ cần giá trị mới nhất, dùng selector phù hợp:

- InfluxQL: ORDER BY time DESC LIMIT 1 trong phạm vi measurement/tag cần thiết.
- Flux: last() sau range() và filter.
- SQL: time bound + tag filter + ORDER BY time DESC LIMIT 1 khi phù hợp.

Giới hạn time range và series trước khi chọn giá trị cuối cùng. Một LIMIT 1 không thay thế được điều kiện tag/time nếu nguồn có hàng triệu series.

## 8. Các lỗi tối ưu thường gặp

| Cách viết | Vấn đề | Cách cải thiện |
|---|---|---|
| SELECT * trên measurement/table rộng | Trả và xử lý field/tag không cần thiết | Chỉ chọn field/tag cần hiển thị |
| Không có time predicate | Có thể quét khoảng lịch sử rất rộng | Xác định start/stop |
| Flux gọi map() trước range() | Có thể kéo tập dữ liệu lớn vào memory trước khi giới hạn | Đặt range() và pushdown filters đầu pipeline |
| Flux filter có phép nối chuỗi inline | Có thể làm filter() mất pushdown | Tính giá trị filter trước |
| Regex khi đã biết tag value | Regex tốn tính toán hơn equality | Dùng dấu bằng |
| GROUP BY time(1s) cho 90 ngày | Tạo rất nhiều cửa sổ/kết quả | Chọn interval phù hợp hoặc query rollup |
| LIMIT 100 nhưng không có time/tag filter | Response nhỏ nhưng scan vẫn có thể rộng | Thêm time range và predicate chọn lọc |
| pivot()/join() trên tập lớn | Tốn CPU/memory | Lọc và chọn cột trước; bỏ phép biến đổi nếu không cần |
| ORDER BY trên tập rất lớn | Có thể yêu cầu sort/re-sort tốn kém | Chỉ sort khi cần, thu hẹp dữ liệu trước |
| Query nhiều tháng raw cho dashboard xu hướng | Đọc nhiều điểm hơn độ phân giải hiển thị cần thiết | Dùng downsample/rollup |

### 8.1. Hiểu đúng LIMIT

LIMIT hữu ích để giới hạn response hoặc lấy một số điểm đầu tiên. Nó không phải bộ lọc thời gian, cũng không thay thế WHERE. Nếu query phải tìm các điểm phù hợp trong một khoảng dữ liệu lớn, engine vẫn có thể phải đọc hoặc đánh giá một lượng dữ liệu lớn trước khi biết điểm nào được trả về.

### 8.2. Hiểu đúng keep() trong Flux

keep() giảm số cột còn lại trong stream Flux và có ích trước các phép biến đổi tốn tài nguyên hoặc trước khi trả kết quả. Tuy nhiên, tối ưu scan phải bắt đầu bằng range() và các filter có thể pushdown. Không mặc định keep() có cùng hiệu quả storage projection như SELECT column pruning của InfluxDB 3.

### 8.3. Hiểu đúng GROUP BY time() và aggregateWindow()

Aggregate giảm số hàng đầu ra. Nó không tự động biến raw data thành dữ liệu đã lưu trữ ở độ phân giải thấp. Nếu mỗi lần mở dashboard đều phải tính trung bình của hàng triệu điểm, hệ thống vẫn phải đọc/tính lại tập raw tương ứng. Dùng task/continuous query hoặc pipeline downsampling để lưu rollup nếu truy vấn dài lặp lại thường xuyên.

## 9. Đo lường và xác minh tối ưu

### 9.1. So sánh trước/sau trên cùng workload

Khi thay đổi query, giữ cố định:

- Cùng time range.
- Cùng database/bucket/table.
- Cùng tag values.
- Cùng dữ liệu.
- Cùng concurrency hoặc tải thử nghiệm.

Ghi nhận ít nhất:

| Chỉ số | Câu hỏi |
|---|---|
| Latency p50/p95 | Người dùng cảm nhận query nhanh hơn không? |
| CPU và memory | Query có giảm compute và memory không? |
| Rows/bytes returned | Response có gọn hơn không? |
| Rows/files read hoặc scanned | Engine có thực sự đọc ít dữ liệu hơn không? |
| Error/timeout rate | Tối ưu có làm query lỗi hoặc timeout nhiều hơn không? |

Không kết luận query tốt hơn chỉ vì response nhỏ hơn hoặc thời gian của một lần chạy thấp hơn. Cache, tải nền và độ nóng của file có thể làm kết quả biến động.

### 9.2. InfluxDB 2.x: Flux profilers

Flux cung cấp profiler cho toàn query và từng operator:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> mean()
```

Profiler giúp xác định operator nào tiêu tốn thời gian hoặc tài nguyên. Dùng nó để kiểm tra xem bước filter, map, pivot, join hay aggregate có trở thành bottleneck hay không.

### 9.3. InfluxDB 3: query plan và scan metrics

InfluxDB 3 Enterprise/Clustered cung cấp cách phân tích query plan và quan sát số file/partition liên quan đến query. Dùng query plan để tìm:

- Quá nhiều file Parquet phải mở.
- Quá nhiều table scan.
- Sort hoặc re-sort tập dữ liệu lớn.
- Predicate không thu hẹp file/partition như mong muốn.
- Query lấy quá nhiều cột từ schema rộng.

Trong deployment columnar, so sánh SELECT time, a, b với SELECT * trên cùng time/tag filter. Query plan và metric read/returned giúp phân biệt việc giảm output với việc thực sự giảm scan.

### 9.4. InfluxDB 3 Enterprise: file index tùy chỉnh

Enterprise mặc định index theo primary key gồm time và tag columns. Nếu schema có nhiều tag nhưng workload thường chỉ lọc một số tag, có thể cấu hình custom file index cho các cột string thường dùng.

Ví dụ table có country, state, county, city, postal_code, nhưng workload chủ yếu lọc country, state và city. Một custom index chỉ gồm time, country, state, city có thể hiệu quả hơn việc index tất cả tag không được dùng.

Lưu ý:

- Đây là khả năng của InfluxDB 3 Enterprise; không mặc định có trong Core.
- File index không thay thế time predicate hoặc column projection.
- Chọn index dựa trên query workload thực tế, không index mọi cột theo thói quen.
- Index được xây trong quá trình compaction; dữ liệu mới chưa compact có thể chưa có cùng trạng thái index như các generation đã compact.

### 9.5. Thử nghiệm có kiểm soát

Quy trình tối ưu:

1. Lưu query gốc và baseline latency/scan metrics.
2. Thêm time bounds rõ ràng.
3. Chọn field/tag cần thiết thay wildcard.
4. Thêm filter tag chính xác.
5. Đưa filter trước function tốn tài nguyên.
6. Chỉ sau đó mới thử aggregation, downsampling hoặc index.
7. Mỗi lần thay một nhóm yếu tố để biết thay đổi nào tạo ra tác động.
8. Kiểm tra kết quả số học và semantics không thay đổi ngoài ý muốn.

## 10. Ví dụ tối ưu từ query rộng sang query hẹp

### 10.1. Yêu cầu

Dashboard cần hiển thị nhiệt độ trung bình theo phút của dây chuyền A trong 6 giờ gần nhất. Dữ liệu raw được ghi mỗi giây, có nhiều dây chuyền và nhiều field trong measurement machine.

### 10.2. Query rộng

InfluxQL:

```sql
SELECT *
FROM "machine"
WHERE time >= now() - 90d
GROUP BY time(1s)
```

Flux:

```flux
from(bucket: "telemetry")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
    |> range(start: -90d)
```

SQL:

```sql
SELECT *
FROM machine
WHERE time >= now() - INTERVAL '48 hours'
ORDER BY time
```

Các query trên không thể hiện rõ time range, lấy dữ liệu rộng và có thể trả/biến đổi nhiều cột không liên quan.

### 10.3. Query đã thu hẹp

InfluxQL:

```sql
SELECT MEAN("temperature")
FROM "machine"
WHERE time >= now() - 6h
  AND time < now()
  AND "site" = 'line-a'
GROUP BY time(1m)
fill(none)
```

Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -6h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
    |> keep(columns: ["_time", "_value", "site"])
```

SQL:

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  avg(temperature) AS avg_temperature
FROM machine
WHERE time >= now() - INTERVAL '6 hours'
  AND time < now()
  AND site = 'line-a'
GROUP BY 1
ORDER BY 1
```

Query mới làm rõ time window, chỉ đọc field cần thiết, lọc một dây chuyền và trả độ phân giải một phút. Nếu dashboard mở rộng thành 90 ngày, nên query rollup đã lưu thay vì tính lại từ raw mỗi lần.

## 11. Ma trận chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Dashboard tải lâu khi đổi sang 30 ngày | Query raw data, time range quá dài | Kiểm tra time predicate và số điểm/series |
| Query trả ít hàng nhưng vẫn chậm | LIMIT chỉ giảm response; scan/sort vẫn lớn | Xem query plan hoặc profiler, thêm filter |
| Flux query tăng memory sau map/pivot | Non-pushdown function chạy trước khi thu hẹp dữ liệu | Đưa range/filter/group pushdown lên đầu |
| SQL SELECT * chậm trên table rộng | Đọc nhiều cột không cần thiết | Chọn cột rõ ràng và so query plan |
| InfluxQL regex chậm | Regex trên tag/field values | Thử equality với tag value xác định |
| Dashboard có nhiều điểm trùng ranh giới | Các cửa sổ đều dùng inclusive stop | Dùng quy ước [start, stop) |
| Alert bỏ lỡ spike ngắn | Dùng mean thay vì max hoặc cửa sổ quá dài | Kiểm tra semantics và chọn aggregate phù hợp |
| Aggregate vẫn tốn nhiều CPU | Đang tính từ raw data trên time range lớn | Dùng rollup/downsample đã lưu |
| InfluxDB 3 Core từ chối query lịch sử dài | Vượt giới hạn time range khoảng 72 giờ của Core | Chia cửa sổ có kiểm soát hoặc query dữ liệu đã downsample |
| Query 3 Enterprise mở nhiều file | Partition/file overlap hoặc predicate chưa chọn lọc | Xem query plan, file scan và indexing strategy |

## 12. Bài thực hành

### Bài A — Giới hạn time range

Một panel cần xem dữ liệu 15 phút gần nhất. Vì sao SELECT * FROM machine không phù hợp?

**Đáp án:** Query không giới hạn time range và chọn toàn bộ field/tag. Cần thêm WHERE time >= ... AND time < ..., chọn field/tag cần hiển thị và filter theo sensor/site nếu panel không cần mọi series.

### Bài B — Chọn cột

Một table InfluxDB 3 có 300 cột, dashboard chỉ vẽ temperature và phân biệt theo site. Query nào phù hợp hơn?

**Đáp án:** SELECT time, temperature, site FROM machine ... vì columnar engine chỉ cần xử lý cột được chọn. Tránh SELECT *.

### Bài C — Flux pushdown

Trong Flux, vì sao nên đặt range() và filter() trước pivot()?

**Đáp án:** Range và các filter có thể pushdown giới hạn dữ liệu ở data source. Pivot là phép biến đổi tốn tài nguyên; nếu chạy trước, Flux có thể phải đưa tập dữ liệu lớn vào memory rồi mới loại dữ liệu.

### Bài D — LIMIT không thay thế WHERE

Query có LIMIT 10 nhưng vẫn chậm. Nêu hai nguyên nhân có thể.

**Đáp án:** Query có thể vẫn quét time range rộng để tìm 10 điểm phù hợp; hoặc phải sort/đánh giá nhiều series trước khi trả 10 hàng. Thêm time predicate và tag filter, sau đó xem query plan.

### Bài E — Dashboard 90 ngày

Dashboard xu hướng cần 90 ngày, dữ liệu raw một điểm mỗi giây. Hướng thiết kế nào phù hợp?

**Đáp án:** Tạo rollup theo phút/giờ bằng downsampling và query rollup cho time range dài. Dùng raw data cho cửa sổ điều tra ngắn hoặc drill-down.

## 13. Checklist tối ưu trước khi phát hành query

- [ ] Có time start và stop rõ ràng.
- [ ] Dùng UTC hoặc chuyển đổi timezone có chủ đích.
- [ ] Dùng quy ước start-inclusive, stop-exclusive khi chia cửa sổ.
- [ ] Chọn đúng measurement/table.
- [ ] Không dùng SELECT * nếu chỉ cần một số field/tag.
- [ ] Flux có range() ở đầu pipeline.
- [ ] Flux static filters được đặt trước các function non-pushdown.
- [ ] Filter tag chính xác thay regex khi có thể.
- [ ] Không dùng LIMIT thay cho time/tag predicates.
- [ ] Không tạo cửa sổ aggregate quá nhỏ so với time range.
- [ ] Dashboard và alert dùng aggregation phù hợp mục đích.
- [ ] Time range dài dùng rollup/downsample khi cần.
- [ ] Đã đo latency và scan/read metrics trước/sau.
- [ ] InfluxDB 3 Core query không vượt giới hạn time range khoảng 72 giờ.
- [ ] Nếu dùng Enterprise file index, index dựa trên workload đo được.
- [ ] Đã kiểm tra kết quả query vẫn đúng sau tối ưu.

## 14. Tài liệu chính thức để đối chiếu

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — SELECT, WHERE, timestamp, GROUP BY time, LIMIT/SLIMIT và regex.
2. [InfluxDB OSS v2 — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/) — pushdown, filter, window duration, heavy functions, time range và Flux profiler.
3. [InfluxDB OSS v2 — Query data](https://docs.influxdata.com/influxdb/v2/get-started/query/) — from, range và filter.
4. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT projection, WHERE time bounds và query không có time bounds.
5. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL, giới hạn 72 giờ và việc Flux không được hỗ trợ.
6. [InfluxDB 3 Clustered — Optimize queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/) — time/tag predicates, chọn cột trong columnar engine và query plan.
7. [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-index/) — index mặc định theo time/tag và custom file index.
8. [InfluxDB 3 Enterprise — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/aggregate-select/) — aggregate/selector và nhóm theo time interval.
9. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baseline, theo dõi query latency, CPU, memory và IO.

**Ghi nhớ:** Thu hẹp dữ liệu ngay tại nguồn bằng time bounds và filter có chọn lọc; chỉ lấy các cột cần dùng; tránh đưa dữ liệu lớn vào những phép biến đổi tốn tài nguyên. LIMIT và aggregation làm gọn kết quả nhưng không tự thay thế việc giảm scan. Với truy vấn lịch sử dài, hãy cân nhắc rollup/downsampling. Luôn đo query plan, profiler hoặc read metrics để xác nhận engine thực sự làm ít việc hơn.
