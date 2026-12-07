# Hàm chọn FIRST, LAST, TOP, BOTTOM và ý nghĩa timestamp

> **Chương: InfluxQL.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Nội dung này tập trung vào bốn **selector functions** của InfluxQL: `FIRST()`, `LAST()`, `TOP()` và `BOTTOM()`. Mục tiêu là chọn đúng điểm theo thời gian hoặc theo giá trị, hiểu cách các hàm nhóm dữ liệu và trả timestamp, rồi tránh nhầm timestamp của cửa sổ tổng hợp với thời điểm đo gốc.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt selector functions với aggregate functions như `MEAN()`, `MIN()` và `MAX()`.
2. Dùng `FIRST()` để tìm giá trị sớm nhất theo timestamp và `LAST()` để tìm giá trị mới nhất.
3. Dùng `TOP()` và `BOTTOM()` để chọn N giá trị lớn nhất/nhỏ nhất, hiểu giới hạn kiểu dữ liệu và cách chia nhóm.
4. Phân biệt các dạng cú pháp `TOP(field, N)`, `TOP(field, tag, N)` và `TOP(field, N), tag`.
5. Giải thích sự khác nhau giữa timestamp điểm gốc và timestamp đầu cửa sổ khi có `GROUP BY time()`.
6. Dùng `WHERE time`, `GROUP BY` và `ORDER BY time` đúng mục đích.
7. Tránh hiểu nhầm kết quả khi thiếu điểm, có giá trị đồng hạng, dùng wildcard hoặc ghi kết quả qua `INTO`.
8. Kiểm tra khả năng hỗ trợ selector theo phiên bản InfluxDB, đặc biệt khi dùng InfluxQL trên InfluxDB 3 Core.

## 2. Selector function là gì?

Selector function chọn một hoặc nhiều **giá trị field đã tồn tại** dựa trên tiêu chí chọn. Khác với aggregate function tạo ra một giá trị tổng hợp từ nhiều điểm, selector trả về giá trị của điểm được chọn và thường cung cấp timestamp liên quan đến điểm đó.

| Nhóm | Hàm | Câu hỏi cần trả lời |
|---|---|---|
| Selector theo thời gian | `FIRST(field)` | Giá trị đầu tiên theo timestamp là gì? |
| Selector theo thời gian | `LAST(field)` | Giá trị mới nhất theo timestamp là gì? |
| Selector theo thứ hạng | `TOP(field, N)` | N giá trị lớn nhất là gì? |
| Selector theo thứ hạng | `BOTTOM(field, N)` | N giá trị nhỏ nhất là gì? |
| Aggregate | `MEAN(field)` | Trung bình của các giá trị là bao nhiêu? |
| Aggregate | `MIN(field)` / `MAX(field)` | Giá trị cực tiểu/cực đại là bao nhiêu? |

Ví dụ, dữ liệu nhiệt độ của cảm biến có thể là:

| Timestamp UTC | device_id | temperature_c |
|---|---|---:|
| 2026-12-07T09:00:00Z | s01 | 27.2 |
| 2026-12-07T09:05:00Z | s01 | 28.4 |
| 2026-12-07T09:10:00Z | s01 | 27.9 |
| 2026-12-07T09:15:00Z | s01 | 30.1 |
| 2026-12-07T09:20:00Z | s01 | 29.0 |
| 2026-12-07T09:25:00Z | s01 | 26.8 |

- `FIRST("temperature_c")` chọn 27.2 ở 09:00.
- `LAST("temperature_c")` chọn 26.8 ở 09:25.
- `TOP("temperature_c", 2)` chọn 30.1 và 29.0.
- `BOTTOM("temperature_c", 2)` chọn 26.8 và 27.2.

Điểm quan trọng: **FIRST/LAST chọn theo thời gian; TOP/BOTTOM chọn theo giá trị field**. Giá trị lớn nhất không nhất thiết là giá trị mới nhất.

## 3. Dữ liệu mẫu và cách InfluxQL chia nhóm

Các ví dụ trong bài dùng measurement `sensor_temperature`, có các tag `site`, `device_id` và field `temperature_c`.

```text
sensor_temperature,site=hcm,device_id=s01 temperature_c=27.2 1796634000000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=28.4 1796634300000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=27.9 1796634600000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=30.1 1796634900000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=29.0 1796635200000000000
sensor_temperature,site=hcm,device_id=s01 temperature_c=26.8 1796635500000000000

sensor_temperature,site=hcm,device_id=s02 temperature_c=22.4 1796634000000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.9 1796634300000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=23.1 1796634600000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.6 1796634900000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=23.5 1796635200000000000
sensor_temperature,site=hcm,device_id=s02 temperature_c=22.7 1796635500000000000
```

Mỗi tổ hợp measurement và tag set xác định một series. Khi truy vấn không có `GROUP BY` theo tag, InfluxQL có thể chọn trên tập điểm phù hợp trong phạm vi truy vấn. Khi cần kết quả riêng cho từng thiết bị, hãy nhóm theo tag định danh:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "site", "device_id"
```

Ở đây mỗi nhóm `site, device_id` có một kết quả LAST riêng. Nếu nhóm theo một tập tag không đầy đủ, các series có cùng giá trị ở các tag được chọn có thể được gộp; hãy chọn tag group theo đúng ý nghĩa cần phân tích. `GROUP BY *` nhóm theo toàn bộ tag keys của measurement.

## 4. FIRST(): lấy giá trị có timestamp sớm nhất

### 4.1. Cú pháp và kiểu dữ liệu

Cú pháp cơ bản:

```sql
SELECT FIRST("field_key")
FROM "measurement"
WHERE ...
```

Các dạng hợp lệ thường dùng:

| Dạng | Ý nghĩa |
|---|---|
| `FIRST("temperature_c")` | Giá trị sớm nhất của một field. |
| `FIRST(/temp/)` | Giá trị sớm nhất cho mỗi field key khớp regex. |
| `FIRST(*)` | Giá trị đầu tiên cho mỗi field trong measurement. |
| `FIRST("temperature_c"), "device_id"` | Chọn field đầu tiên và trả thêm tag liên quan. |

`FIRST()` hỗ trợ **mọi kiểu field value** mà InfluxDB hỗ trợ, bao gồm số, boolean và string. Điều này hữu ích khi cần tìm trạng thái đầu tiên hoặc mã trạng thái dạng chuỗi, không chỉ số đo.

### 4.2. Ví dụ tìm mẫu đầu tiên của một cảm biến

```sql
SELECT FIRST("temperature_c"), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
```

Kết quả mong đợi:

| time | first | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:00:00Z | 27.2 | hcm | s01 |

Hàm chọn giá trị có timestamp sớm nhất **trong tập điểm thỏa WHERE**. Nếu bỏ điều kiện thời gian, nó tìm điểm sớm nhất còn tồn tại và có thể truy vấn được trong phạm vi dữ liệu hiện có, không phải “điểm đầu tiên từ trước đến nay” nếu lịch sử đã bị retention xóa.

### 4.3. FIRST theo từng thiết bị

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "device_id"
```

Kết quả minh họa:

| time | first | device_id |
|---|---:|---|
| 2026-12-07T09:00:00Z | 27.2 | s01 |
| 2026-12-07T09:00:00Z | 22.4 | s02 |

Nếu cần so sánh theo site và thiết bị, nhóm cả hai tag:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= now() - 24h
GROUP BY "site", "device_id"
```

### 4.4. FIRST với wildcard và regex

```sql
-- Chọn giá trị đầu tiên cho từng field trong measurement.
SELECT FIRST(*) FROM "sensor_temperature"

-- Chỉ chọn field có tên chứa "temp".
SELECT FIRST(/temp/) FROM "sensor_temperature"
```

Khi chọn nhiều field bằng wildcard hoặc regex, không nên mặc định cột `time` là thời điểm gốc chung của mọi giá trị. Các field có thể có điểm đầu tiên ở những thời điểm khác nhau. Tài liệu InfluxDB minh họa kết quả `FIRST(*)` bằng timestamp epoch `1970-01-01T00:00:00Z`; đây là mốc kết quả đặc biệt, không phải thời điểm cảm biến thật sự đo tất cả field. Nếu cần timestamp của một field cụ thể, truy vấn `FIRST(field)` riêng.

## 5. LAST(): lấy giá trị có timestamp mới nhất

### 5.1. Cú pháp và kiểu dữ liệu

```sql
SELECT LAST("field_key")
FROM "measurement"
WHERE ...
```

Các dạng tương tự `FIRST()`:

- `LAST("temperature_c")`: giá trị mới nhất của field.
- `LAST(/status/)`: giá trị mới nhất cho mỗi field key khớp regex.
- `LAST(*)`: giá trị mới nhất của mỗi field.
- `LAST("status"), "device_id"`: trả thêm tag liên quan đến điểm được chọn.

`LAST()` hỗ trợ **mọi kiểu field value**, gồm số, boolean và string.

### 5.2. Ví dụ đọc giá trị mới nhất

```sql
SELECT LAST("temperature_c"), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY "device_id"
```

Truy vấn này tìm giá trị mới nhất **trong một giờ gần đây** cho mỗi thiết bị. Nếu một cảm biến ngừng gửi dữ liệu 2 giờ trước, nó sẽ không có kết quả trong cửa sổ một giờ; điều đó có thể hữu ích khi muốn chỉ hiển thị thiết bị đang cập nhật gần đây.

Nếu muốn lấy điểm mới nhất còn tồn tại mà không giới hạn một giờ, bỏ điều kiện thời gian tương ứng và cân nhắc chi phí truy vấn cũng như retention. `LAST()` không tự kiểm tra thiết bị còn online hay không; để xác định stale device, cần so timestamp trả về với thời điểm hiện tại và ngưỡng freshness của hệ thống.

### 5.3. LAST không đồng nghĩa ORDER BY time DESC

Hai truy vấn có mục đích khác nhau:

```sql
-- Chọn giá trị field mới nhất.
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE "device_id" = 's01'
```

```sql
-- Lấy các điểm theo thứ tự timestamp giảm dần.
SELECT "temperature_c"
FROM "sensor_temperature"
WHERE "device_id" = 's01'
ORDER BY time DESC
LIMIT 5
```

- `LAST()` chọn một giá trị theo timestamp trong mỗi group.
- `ORDER BY time DESC LIMIT 5` trả tối đa năm điểm và sắp xếp theo thời gian.
- `ORDER BY time DESC` không chọn giá trị field lớn nhất.
- `LAST()` không phải cú pháp thay thế cho một danh sách lịch sử mới nhất gồm N điểm.

### 5.4. LAST với wildcard và nhiều field

```sql
SELECT LAST(*) FROM "sensor_environment"
```

Tương tự `FIRST(*)`, mỗi field có thể có timestamp mới nhất riêng. Kết quả gộp nhiều field có thể hiển thị timestamp epoch `1970-01-01T00:00:00Z` trong ví dụ tài liệu. Không dùng cột `time` của kết quả wildcard như timestamp của từng field. Nếu cần thời điểm cập nhật riêng của `temperature_c` và `humidity_pct`, truy vấn `LAST()` riêng cho từng field.

## 6. TOP(): chọn N giá trị lớn nhất

### 6.1. Cú pháp và kiểu dữ liệu

```sql
SELECT TOP("field_key", N)
FROM "measurement"
WHERE ...
```

`TOP()` chỉ hỗ trợ field có kiểu **int64** hoặc **float64**. Field string và boolean không phù hợp để xếp hạng bằng hàm này.

Có ba dạng cú pháp cần phân biệt:

| Cú pháp | Ý nghĩa |
|---|---|
| `TOP("temperature_c", 3)` | Chọn ba giá trị lớn nhất trong mỗi InfluxQL group. |
| `TOP("temperature_c", "device_id", 3)` | Chọn giá trị lớn nhất cho tối đa ba giá trị khác nhau của tag `device_id` (một kết quả cho mỗi tag value được chọn). |
| `TOP("temperature_c", 3), "device_id"` | Chọn ba điểm lớn nhất và trả thêm tag `device_id` của các điểm đó. |

Dạng thứ hai và thứ ba **không giống nhau**. Nếu cần top 3 điểm tổng thể cùng tag của từng điểm, dùng dạng thứ ba. Nếu cần top một giá trị theo từng device trong tối đa ba device value, dùng dạng thứ hai.

### 6.2. Top 3 nhiệt độ cao nhất

```sql
SELECT TOP("temperature_c", 3), "site", "device_id"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
```

Kết quả minh họa:

| time | top | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:15:00Z | 30.1 | hcm | s01 |
| 2026-12-07T09:20:00Z | 29.0 | hcm | s01 |
| 2026-12-07T09:05:00Z | 28.4 | hcm | s01 |

Kết quả cụ thể phụ thuộc nhóm InfluxQL mà query xử lý. Nếu muốn xếp hạng riêng cho từng thiết bị, hãy chỉ định `GROUP BY "device_id"`:

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY "device_id"
```

Khi đó mỗi nhóm thiết bị có tối đa hai kết quả lớn nhất.

### 6.3. TOP theo tag key: một giá trị cho mỗi tag value

```sql
SELECT TOP("temperature_c", "device_id", 3)
FROM "sensor_temperature"
WHERE time >= now() - 24h
```

Đọc đúng ý nghĩa:

- `device_id` là tag key được dùng để phân đoạn kết quả.
- `3` là số lượng tag values tối đa cần trả.
- Mỗi tag value được chọn có một giá trị `temperature_c` lớn nhất.
- Nếu measurement chỉ có hai giá trị `device_id` khác nhau, query trả tối đa hai kết quả, không tạo thêm kết quả giả để đủ ba.

Dạng này hữu ích khi muốn tìm thiết bị có nhiệt độ cao nhất trong từng thiết bị, sau đó lấy tối đa một số thiết bị theo tag key. Nếu cần top N điểm cho từng thiết bị, hãy dùng `GROUP BY "device_id"` cùng `TOP(field, N)`.

### 6.4. TOP và tie (giá trị đồng hạng)

Nếu hai hoặc nhiều điểm có cùng giá trị lớn nhất ở vị trí cần chọn, `TOP()` ưu tiên giá trị có **timestamp sớm hơn**. Ví dụ:

| Timestamp | temperature_c |
|---|---:|
| 09:10 | 31.0 |
| 09:15 | 31.0 |
| 09:20 | 30.8 |

Nếu yêu cầu chỉ chọn một điểm lớn nhất trong nhóm, điểm 09:10 được ưu tiên khi hai điểm 31.0 đồng hạng. Không nên tự suy ra rằng hàm sẽ chọn điểm mới nhất trong trường hợp tie.

## 7. BOTTOM(): chọn N giá trị nhỏ nhất

### 7.1. Cú pháp và kiểu dữ liệu

```sql
SELECT BOTTOM("field_key", N)
FROM "measurement"
WHERE ...
```

`BOTTOM()` có cùng nhóm kiểu dữ liệu với `TOP()`: chỉ hỗ trợ **int64** và **float64**.

Ba dạng cú pháp tương ứng:

| Cú pháp | Ý nghĩa |
|---|---|
| `BOTTOM("pressure_kpa", 3)` | Ba giá trị nhỏ nhất trong mỗi group. |
| `BOTTOM("pressure_kpa", "device_id", 3)` | Một giá trị nhỏ nhất cho tối đa ba tag values của `device_id`. |
| `BOTTOM("pressure_kpa", 3), "device_id"` | Ba điểm nhỏ nhất và tag `device_id` tương ứng. |

### 7.2. Tìm ba giá trị áp suất thấp nhất

```sql
SELECT BOTTOM("pressure_kpa", 3), "site", "device_id"
FROM "sensor_pressure"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
```

Ví dụ kết quả:

| time | bottom | site | device_id |
|---|---:|---|---|
| 2026-12-07T09:25:00Z | 98.1 | hcm | p02 |
| 2026-12-07T09:10:00Z | 98.4 | hcm | p01 |
| 2026-12-07T09:20:00Z | 98.6 | hcm | p02 |

Để lấy ba giá trị thấp nhất cho từng thiết bị:

```sql
SELECT BOTTOM("pressure_kpa", 3)
FROM "sensor_pressure"
WHERE time >= now() - 24h
GROUP BY "device_id"
```

### 7.3. Tie và ít điểm hơn N

Nếu nhiều điểm đồng hạng ở giá trị nhỏ nhất, `BOTTOM()` ưu tiên điểm có timestamp **sớm hơn**. Hàm cũng có thể trả ít kết quả hơn `N`:

- Một group chỉ có hai điểm hợp lệ và `BOTTOM(field, 5)` được yêu cầu: trả hai điểm.
- Một tag key chỉ có hai tag values và query `BOTTOM(field, tag_key, 5)`: trả tối đa hai kết quả.
- Không có điểm nào thỏa `WHERE`: không có kết quả thực để xếp hạng.

Không diễn giải “trả ít hơn N” là lỗi truy vấn nếu số điểm/tag values đầu vào thực sự ít hơn N.

## 8. Ý nghĩa timestamp: khác biệt quan trọng nhất

Cột `time` trong kết quả selector không phải lúc nào cũng là timestamp gốc của điểm đã chọn. Hành vi thay đổi khi có `GROUP BY time()`.

### 8.1. FIRST và LAST khi GROUP BY time()

Với các truy vấn dùng `FIRST()` hoặc `LAST()` cùng `GROUP BY time()`, timestamp kết quả được đặt thành **thời điểm bắt đầu của cửa sổ thời gian**. Giá trị field vẫn là giá trị được chọn trong cửa sổ đó, nhưng `time` là nhãn cửa sổ.

Ví dụ:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Kết quả minh họa:

| time (đầu cửa sổ) | first |
|---|---:|
| 2026-12-07T09:00:00Z | 27.2 |
| 2026-12-07T09:15:00Z | 30.1 |

Giá trị `30.1` trong cửa sổ bắt đầu lúc 09:15 có thể được đo ở một thời điểm sau 09:15. Cột `time` trả về là đầu cửa sổ, không phải timestamp gốc của phép đo.

`LAST()` cũng có hành vi tương tự:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Mỗi hàng cho biết giá trị cuối cùng trong cửa sổ 15 phút, nhưng timestamp hiển thị là đầu cửa sổ.

### 8.2. TOP và BOTTOM khi GROUP BY time()

Ngược lại, `TOP()` và `BOTTOM()` với `GROUP BY time()` **giữ timestamp gốc của từng điểm được chọn**.

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
  AND "device_id" = 's01'
GROUP BY time(15m)
```

Kết quả minh họa:

| time (timestamp điểm gốc) | top |
|---|---:|
| 2026-12-07T09:05:00Z | 28.4 |
| 2026-12-07T09:15:00Z | 30.1 |
| 2026-12-07T09:20:00Z | 29.0 |

Các timestamp trên là thời điểm đo thật của từng điểm được chọn. Chúng không bị thay bằng đầu cửa sổ 09:00 hoặc 09:15.

`BOTTOM()` giữ timestamp gốc theo cùng nguyên tắc.

### 8.3. Bảng ghi nhớ timestamp

| Selector | Không GROUP BY time | Có GROUP BY time |
|---|---|---|
| `FIRST()` | Timestamp của điểm có field value sớm nhất | Timestamp đầu cửa sổ |
| `LAST()` | Timestamp của điểm có field value mới nhất | Timestamp đầu cửa sổ |
| `TOP()` | Timestamp gốc của các điểm có giá trị lớn nhất | Giữ timestamp gốc của từng điểm |
| `BOTTOM()` | Timestamp gốc của các điểm có giá trị nhỏ nhất | Giữ timestamp gốc của từng điểm |

Đây là khác biệt có ảnh hưởng trực tiếp tới biểu đồ và dữ liệu ghi ra bằng `INTO`. Nếu dashboard cần biểu diễn **thời điểm sự kiện thực sự xảy ra**, hãy chọn selector và cách nhóm phù hợp; đừng coi nhãn cửa sổ là event timestamp.

### 8.4. Cửa sổ trống và fill()

Khi dùng `GROUP BY time()`, một số khoảng không có điểm. `fill()` có thể yêu cầu InfluxQL thay giá trị null bằng giá trị quy định:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY time(5m) fill(0)
```

Cửa sổ được điền `0` không có nghĩa cảm biến đo được 0°C. Đó là giá trị fill do query tạo ra. Khi xử lý kết quả, phải phân biệt:

- Giá trị được selector lấy từ điểm thực.
- Giá trị được `fill()` tạo cho khoảng không có dữ liệu.
- Khoảng hoàn toàn không có kết quả vì không có series/điểm phù hợp.

Nếu 0 là một phép đo hợp lệ, dùng `fill(0)` có thể làm dashboard hiểu nhầm mất dữ liệu thành giá trị 0. Chọn `fill(none)` hoặc quy tắc hiển thị khác theo nhu cầu và kiểm tra phiên bản.

## 9. WHERE, GROUP BY và ORDER BY phối hợp với selector

### 9.1. WHERE giới hạn tập điểm trước khi chọn

Ví dụ:

```sql
SELECT LAST("temperature_c")
FROM "sensor_temperature"
WHERE time >= now() - 1h
  AND "site" = 'hcm'
GROUP BY "device_id"
```

`LAST()` chỉ tìm điểm mới nhất trong tập dữ liệu sau khi `WHERE` lọc. Nếu điểm cuối cùng của thiết bị xảy ra cách đây hai giờ, query một giờ gần đây không trả nó. Nếu mục tiêu là phát hiện thiết bị stale, có thể truy vấn phạm vi rộng hơn rồi so timestamp trả về với `now()`.

### 9.2. GROUP BY tag phân tách kết quả

- `GROUP BY "device_id"`: tính selector riêng cho từng thiết bị.
- `GROUP BY "site", "device_id"`: tính riêng cho từng cặp site/thiết bị.
- `GROUP BY *`: nhóm theo toàn bộ tag keys.
- `GROUP BY time(15m)`: chia thành cửa sổ 15 phút.
- `GROUP BY time(15m), "device_id"`: chia cửa sổ thời gian cho từng thiết bị.

Chỉ nhóm theo những chiều cần thiết. Nếu bỏ một tag phân biệt series, các điểm có thể được gộp vào cùng group và selector sẽ chọn trên tập rộng hơn mong muốn.

### 9.3. ORDER BY time không thay đổi tiêu chí selector

```sql
SELECT TOP("temperature_c", 3)
FROM "sensor_temperature"
WHERE time >= now() - 24h
ORDER BY time DESC
```

Ở đây `TOP()` chọn ba giá trị lớn nhất. `ORDER BY time DESC` sắp xếp các kết quả được chọn theo timestamp giảm dần; nó không biến TOP thành “ba điểm mới nhất”.

Tương tự, `BOTTOM()` vẫn chọn giá trị nhỏ nhất dù có `ORDER BY time ASC`. Chọn theo giá trị và sắp xếp theo thời gian là hai thao tác độc lập.

### 9.4. LIMIT và SLIMIT khác N trong TOP/BOTTOM

- `N` trong `TOP(field, N)`/`BOTTOM(field, N)` quy định số điểm selector muốn chọn trong mỗi group.
- `LIMIT` giới hạn số điểm trả về cho mỗi series.
- `SLIMIT` giới hạn số series trả về.
- `OFFSET` và `SOFFSET` bỏ qua kết quả/series ở đầu tập kết quả.

Đừng dùng `LIMIT 3` thay cho `TOP(field, 3)`: LIMIT không xếp hạng theo giá trị field. Khả năng hỗ trợ `SLIMIT`/`SOFFSET` cũng khác theo phiên bản, đặc biệt với InfluxDB 3 Core.

## 10. Chọn hàm nào cho bài toán thực tế?

| Nhu cầu | Hàm phù hợp | Lý do |
|---|---|---|
| Lấy lần đo đầu tiên sau khi thiết bị khởi động | `FIRST()` | Chọn theo timestamp sớm nhất trong time range. |
| Lấy số đo mới nhất của từng thiết bị | `LAST()` + `GROUP BY tag` | Một kết quả mới nhất cho mỗi group. |
| Lấy 10 lần CPU cao nhất trong một giờ | `TOP(field, 10)` | Chọn theo giá trị, không theo thời gian. |
| Tìm thiết bị có áp suất thấp nhất | `BOTTOM(field, tag, N)` hoặc group theo tag | Phân đoạn theo tag để tìm giá trị thấp nhất. |
| Lấy top 3 điểm trong từng cửa sổ 5 phút | `TOP(field, 3)` + `GROUP BY time(5m)` | Xếp hạng độc lập trong từng time window. |
| Tìm thời điểm xảy ra cực đại | `TOP(field, 1)` | Trả giá trị cùng timestamp gốc của điểm được chọn. |
| Tính trung bình trong từng cửa sổ | `MEAN()` + `GROUP BY time()` | Đây là aggregate, không phải selector. |
| Chọn trạng thái string đầu/cuối | `FIRST()` hoặc `LAST()` | Hỗ trợ field string; TOP/BOTTOM không hỗ trợ. |

### 10.1. Ví dụ: theo dõi tình trạng thiết bị

**Giá trị mới nhất và timestamp gần nhất:**

```sql
SELECT LAST("temperature_c"), LAST("battery_pct")
FROM "sensor_status"
WHERE time >= now() - 24h
GROUP BY "site", "device_id"
```

Nếu hai field được cập nhật ở các thời điểm khác nhau, không mặc định chúng có cùng timestamp đo. Khi cần biết freshness của từng field, truy vấn LAST riêng cho từng field hoặc lưu trạng thái cập nhật theo một quy tắc nhất quán.

**Các giá trị pin thấp nhất:**

```sql
SELECT BOTTOM("battery_pct", 5), "device_id"
FROM "sensor_status"
WHERE time >= now() - 7d
```

Query này chọn năm điểm có battery thấp nhất trong tập được lọc và trả tag thiết bị tương ứng. Nếu muốn năm thiết bị có giá trị pin thấp nhất (mỗi thiết bị một điểm), dùng dạng có tag key:

```sql
SELECT BOTTOM("battery_pct", "device_id", 5)
FROM "sensor_status"
WHERE time >= now() - 7d
```

## 11. Ghi kết quả selector bằng INTO

InfluxQL có thể ghi kết quả query vào measurement khác bằng `INTO`. Điều này hữu ích khi muốn lưu lại top/bottom hoặc giá trị đầu/cuối cho một quy trình phân tích.

Ví dụ:

```sql
SELECT TOP("temperature_c", 3), "device_id"
INTO "temperature_peaks"
FROM "sensor_temperature"
WHERE time >= '2026-12-07T09:00:00Z'
  AND time <  '2026-12-07T10:00:00Z'
GROUP BY time(15m)
```

Có hai điểm cần kiểm tra:

1. **Timestamp được ghi ra:** `FIRST()`/`LAST()` với `GROUP BY time()` ghi timestamp đầu cửa sổ; `TOP()`/`BOTTOM()` giữ timestamp gốc của điểm được chọn.
2. **Tag và field trong measurement đích:** khi dùng `INTO` mà không nhóm theo tag, InfluxQL có thể chuyển tag nguồn thành field ở đích. Với `TOP(field, tag_key, N)` hoặc `BOTTOM(field, tag_key, N)`, tag key được truyền trong hàm được giữ như tag trong dữ liệu đích theo hành vi được tài liệu hóa.

Trước khi chạy `INTO` trên production, thử với một time range nhỏ, kiểm tra schema đích bằng `SHOW TAG KEYS`/`SHOW FIELD KEYS` và query lại timestamp. Không giả định measurement đích giữ nguyên mọi tag chỉ vì query SELECT có trả tag.

## 12. Hiệu năng và độ chính xác khi dùng selector

1. **Giới hạn time range:** thêm `WHERE time >= ...` và `time < ...` phù hợp để giảm lượng dữ liệu cần xét.
2. **Lọc theo tag có chọn lọc:** dùng tag như `site` hoặc `device_id` để thu hẹp series khi phù hợp.
3. **Chọn field cụ thể:** tránh `FIRST(*)`/`LAST(*)` nếu chỉ cần một field; wildcard có thể làm kết quả time khó diễn giải.
4. **Giữ N hợp lý:** `TOP()`/`BOTTOM()` nên chọn số lượng cần thiết, không yêu cầu hàng nghìn điểm khi dashboard chỉ hiển thị vài điểm.
5. **Nhóm đúng chiều:** nhóm theo tag đủ để tách thiết bị; nhóm quá nhiều chiều có thể làm tăng số group và kết quả.
6. **Đừng nhầm timestamp:** nếu cần timestamp điểm gốc, không lấy nhãn cửa sổ từ `FIRST()`/`LAST()` có time grouping làm thời điểm sự kiện.
7. **Đối chiếu dữ liệu nguồn:** nếu một field có điểm thiếu, `FIRST()`/`LAST()` chỉ chọn trong số điểm tồn tại; hàm không tự nội suy.
8. **Kiểm tra đồng hạng:** TOP/BOTTOM chọn điểm timestamp sớm hơn khi giá trị bằng nhau; nếu nghiệp vụ cần tie-break khác, xử lý ở tầng ứng dụng.
9. **Xem xét kiểu field:** TOP/BOTTOM chỉ dùng được với field numeric int64/float64; FIRST/LAST dùng được với string và boolean.
10. **Đo query trên dữ liệu thật:** kiểm tra p95 latency, số series, khoảng thời gian và lượng điểm trả về; không suy hiệu năng chỉ từ query mẫu nhỏ.

## 13. Khác biệt phiên bản InfluxDB

### 13.1. InfluxDB 1.x OSS

Đây là môi trường tài liệu InfluxQL truyền thống. Các cú pháp `FIRST()`, `LAST()`, `TOP()`, `BOTTOM()`, `GROUP BY time()`, `WHERE` và `INTO` được mô tả trong tài liệu InfluxQL 1.x.

Các giới hạn quan trọng:

- FIRST/LAST hỗ trợ tất cả kiểu field value.
- TOP/BOTTOM hỗ trợ int64 và float64.
- FIRST/LAST thay timestamp gốc bằng đầu cửa sổ khi có `GROUP BY time()`.
- TOP/BOTTOM giữ timestamp gốc khi có `GROUP BY time()`.
- TOP/BOTTOM ưu tiên timestamp sớm hơn khi có giá trị đồng hạng.

### 13.2. InfluxDB 2.x OSS

InfluxDB 2.x OSS vẫn cung cấp truy vấn InfluxQL tương thích để hỗ trợ workload cũ. Các selector functions có tài liệu riêng cho InfluxQL trên 2.x. Nếu dashboard hoặc client đang dùng InfluxQL, kiểm tra endpoint tương thích, bucket/DBRP mapping, quyền đọc và hành vi selector trên đúng phiên bản triển khai.

Không nhầm InfluxQL compatibility với Flux:

- InfluxQL dùng `FIRST()`, `LAST()`, `TOP()`, `BOTTOM()`.
- Flux có các hàm và pipeline khác; không copy nguyên cú pháp InfluxQL vào Flux.
- DBRP mapping định tuyến tên database/RP legacy đến bucket, không thay đổi ngữ nghĩa selector.

### 13.3. InfluxDB 3 Core

InfluxDB 3 Core có tài liệu InfluxQL selector functions, bao gồm FIRST, LAST, TOP và BOTTOM. Tuy nhiên, InfluxQL trên storage engine 3 đang được tái cấu trúc; một số tính năng vẫn đang triển khai và mức hỗ trợ có thể thay đổi theo phiên bản.

Trước khi chuyển query selector sang Core:

1. Kiểm tra trang **InfluxQL feature support** của đúng bản Core.
2. Chạy thử query với dữ liệu mẫu có cả timestamp và tag grouping.
3. Xác minh timestamp trả về khi có `GROUP BY time()`.
4. Kiểm tra cú pháp TOP/BOTTOM và kiểu field.
5. Nếu yêu cầu cần SQL hoặc selector semantics khác, đánh giá SQL query engine và hàm selector tương ứng thay vì giả định InfluxQL parity.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách kiểm tra |
|---|---|---|
| `LAST()` trả dữ liệu cũ | WHERE giới hạn vào khoảng thời gian không có điểm mới | Nới time range và kiểm tra freshness của nguồn. |
| `FIRST()` trả giá trị không phải đầu tiên trong lịch sử | Query có WHERE time hoặc tag filter | Kiểm tra tập điểm sau WHERE; FIRST chỉ chọn trong tập đó. |
| TOP trả lỗi kiểu dữ liệu | Field là string/boolean | Dùng numeric field hoặc chuyển đổi kiểu ở pipeline. |
| TOP/BOTTOM trả ít hơn N | Group có ít điểm hoặc tag key có ít giá trị khác nhau | Đếm số điểm/tag values trong phạm vi. |
| TOP không trả điểm mới nhất | TOP xếp theo field value | Dùng LAST nếu mục tiêu là timestamp mới nhất. |
| FIRST/LAST với GROUP BY time hiển thị time sớm hơn điểm đo | Timestamp kết quả là đầu cửa sổ | Diễn giải như window label, không phải event time. |
| TOP/BOTTOM có GROUP BY time nhưng timestamp không bằng đầu cửa sổ | Hai hàm giữ timestamp điểm gốc | Đây là hành vi dự kiến. |
| FIRST(*)/LAST(*) hiển thị 1970 | Một hàng kết quả gom nhiều field có timestamp riêng | Query từng field riêng nếu cần timestamp cụ thể. |
| TOP/BOTTOM tie chọn điểm khác mong muốn | Khi đồng hạng, hàm ưu tiên timestamp sớm hơn | Xử lý tie-break ở tầng ứng dụng nếu cần quy tắc khác. |
| INTO làm tag thành field | Quy tắc ghi kết quả selector vào measurement đích | Kiểm tra tag keys/field keys; truyền tag key vào TOP/BOTTOM khi cần giữ tag. |
| Query theo từng thiết bị nhưng chỉ có một kết quả | Thiếu GROUP BY tag cần thiết | Thêm `GROUP BY "device_id"` hoặc các tag keys phù hợp. |
| Query có GROUP BY time nhưng thiếu cửa sổ | Không có điểm hoặc fill không phù hợp | Kiểm tra time range, dữ liệu nguồn và fill option. |

## 15. Bài tập thực hành có lời giải

### Bài tập 1 — Chọn FIRST và LAST

Dữ liệu cảm biến s01:

| Time UTC | value |
|---|---:|
| 08:00 | 20.1 |
| 08:05 | 21.4 |
| 08:10 | 20.8 |
| 08:15 | 22.0 |

**Câu hỏi:** FIRST và LAST trả gì?

**Đáp án:**
- `FIRST("value")` trả 20.1 tại 08:00.
- `LAST("value")` trả 22.0 tại 08:15.

### Bài tập 2 — TOP hay LAST?

Bạn cần tìm điểm nhiệt độ cao nhất trong 24 giờ qua và biết thời điểm xảy ra.

**Đáp án:** dùng `TOP("temperature_c", 1)`. Hàm chọn theo giá trị và giữ timestamp gốc của điểm được chọn. Nếu cần giá trị mới nhất bất kể cao/thấp, dùng `LAST("temperature_c")`.

### Bài tập 3 — Phân biệt TOP hai dạng

Cho query:

```sql
SELECT TOP("temperature_c", "device_id", 5)
FROM "sensor_temperature"
```

**Câu hỏi:** query trả tối đa 5 điểm lớn nhất tổng thể hay một điểm cho mỗi tag value?

**Đáp án:** một giá trị lớn nhất cho mỗi tag value của `device_id` trong tối đa 5 tag values. Muốn năm điểm lớn nhất tổng thể, dùng `TOP("temperature_c", 5)` và thêm tag keys trong SELECT nếu cần xem thiết bị tương ứng.

### Bài tập 4 — Vì sao TOP trả 2 hàng thay vì 5?

Tag `device_id` trong phạm vi chỉ có hai giá trị `s01` và `s02`. Query `TOP("temperature_c", "device_id", 5)`.

**Đáp án:** chỉ có hai tag values nên hàm có thể trả tối đa hai hàng cho dạng theo tag. N là giới hạn số tag values, không tạo thêm thiết bị giả.

### Bài tập 5 — Timestamp nào là thời điểm đo?

Query:

```sql
SELECT FIRST("temperature_c")
FROM "sensor_temperature"
GROUP BY time(10m)
```

**Đáp án:** cột `time` biểu diễn đầu cửa sổ 10 phút. Giá trị field là điểm đầu tiên trong cửa sổ, nhưng timestamp trả về không nhất thiết là thời điểm đo chính xác. Nếu cần timestamp gốc, truy vấn FIRST không nhóm theo time hoặc lấy dữ liệu raw phù hợp.

### Bài tập 6 — TOP với GROUP BY time

Query:

```sql
SELECT TOP("temperature_c", 2)
FROM "sensor_temperature"
GROUP BY time(10m)
```

**Câu hỏi:** timestamp trả về là đầu cửa sổ hay thời điểm đo gốc?

**Đáp án:** TOP giữ timestamp gốc của từng điểm được chọn. Mỗi cửa sổ trả tối đa hai điểm có giá trị cao nhất trong cửa sổ.

### Bài tập 7 — Field string

Measurement `service_health` có field `status="green"` và `status="red"`.

**Câu hỏi:** dùng TOP để chọn trạng thái có thứ hạng cao nhất được không?

**Đáp án:** không. TOP/BOTTOM chỉ hỗ trợ int64/float64. Dùng FIRST/LAST để chọn trạng thái theo thời gian; nếu cần xếp hạng trạng thái, ánh xạ sang số theo quy tắc nghiệp vụ trước khi query.

## 16. Checklist trước khi đưa selector vào dashboard

- [ ] Đã xác định cần chọn theo thời gian hay theo giá trị.
- [ ] Đã chọn đúng FIRST, LAST, TOP hoặc BOTTOM.
- [ ] Field của TOP/BOTTOM có kiểu int64 hoặc float64.
- [ ] Đã xác định group: toàn bộ tập điểm, từng tag value hay từng time window.
- [ ] Có WHERE time phù hợp và không vô tình loại điểm cần chọn.
- [ ] Đã phân biệt TOP(field, N) với TOP(field, tag, N).
- [ ] Đã hiểu tie của TOP/BOTTOM chọn timestamp sớm hơn.
- [ ] Đã hiểu TOP/BOTTOM có thể trả ít hơn N.
- [ ] Đã kiểm tra timestamp đầu cửa sổ của FIRST/LAST khi GROUP BY time.
- [ ] Đã kiểm tra timestamp gốc của TOP/BOTTOM khi GROUP BY time.
- [ ] Không diễn giải timestamp 1970 của FIRST(*)/LAST(*) như event time.
- [ ] Đã kiểm tra fill và các giá trị tổng hợp được tạo cho cửa sổ trống.
- [ ] Nếu dùng INTO, đã kiểm tra schema/tag/field ở measurement đích.
- [ ] Đã xác minh chức năng selector trên đúng phiên bản InfluxDB.
- [ ] Query đã được thử với dữ liệu thật và kết quả đối chiếu được.

## 17. Kết luận

`FIRST()`` và `LAST()` trả giá trị theo thứ tự timestamp; `TOP()` và `BOTTOM()` xếp hạng theo giá trị field. FIRST/LAST hỗ trợ mọi kiểu field, còn TOP/BOTTOM chỉ hỗ trợ số nguyên 64-bit và số thực 64-bit. Cú pháp theo tag và cách chia group quyết định phạm vi mỗi hàm chọn.

Điều cần ghi nhớ khi đọc kết quả là **timestamp có thể là timestamp của điểm gốc hoặc nhãn cửa sổ**. FIRST/LAST khi `GROUP BY time()` trả timestamp đầu cửa sổ; TOP/BOTTOM giữ timestamp gốc của các điểm được chọn. Hãy chọn hàm theo câu hỏi nghiệp vụ, xác định group và time range, rồi kiểm tra timestamp thực tế trước khi dùng kết quả cho dashboard, cảnh báo hoặc `INTO`.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 1.x OSS — *InfluxQL functions*, tổng quan selector và aggregate functions: https://docs.influxdata.com/influxdb/v1/query_language/functions/
2. InfluxDB 1.x OSS — *BOTTOM()*, cú pháp, kiểu dữ liệu, tie, GROUP BY time và INTO: https://docs.influxdata.com/influxdb/v1/query_language/functions/#bottom
3. InfluxDB 1.x OSS — *FIRST()*, cú pháp và timestamp trong time grouping: https://docs.influxdata.com/influxdb/v1/query_language/functions/#first
4. InfluxDB 1.x OSS — *LAST()*, cú pháp và timestamp trong time grouping: https://docs.influxdata.com/influxdb/v1/query_language/functions/#last
5. InfluxDB 1.x OSS — *TOP()*, cú pháp, kiểu dữ liệu, tie và GROUP BY time: https://docs.influxdata.com/influxdb/v1/query_language/functions/#top
6. InfluxDB 2.x OSS — *InfluxQL selector functions*: https://docs.influxdata.com/influxdb/v2/query-data/influxql/functions/selectors/
7. InfluxDB 3 Core — *InfluxQL selector functions*: https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/selectors/
8. InfluxDB 3 Core — *InfluxQL feature support*, kiểm tra tính năng theo phiên bản: https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/
