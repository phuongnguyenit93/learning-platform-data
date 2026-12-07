# SELECT, WHERE, ORDER BY và LIMIT

> **Chương:** SQL cơ bản (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Viết truy vấn SQL cơ bản trên InfluxDB 3.x: chọn cột và bảng bằng `SELECT`/`FROM`, lọc hàng bằng `WHERE`, sắp xếp bằng `ORDER BY` và giới hạn số hàng bằng `LIMIT`. Bài sử dụng mô hình bảng của InfluxDB 3 và làm rõ khác biệt quan trọng so với InfluxQL/Flux ở các thế hệ trước.

## 1. SQL trong InfluxDB 3 dùng để làm gì?

Một hệ thống cảm biến ghi nhiệt độ, độ ẩm và trạng thái phòng liên tục. Người vận hành cần biết nhiệt độ phòng Kitchen trong một giờ gần nhất, những lần đo vượt ngưỡng, năm bản ghi nóng nhất hoặc mười điểm mới nhất. SQL cho phép diễn đạt các yêu cầu này bằng một câu truy vấn ngắn.

SQL engine của InfluxDB 3 Core dựa trên **Apache Arrow DataFusion**, cung cấp cú pháp gần với SQL quan hệ quen thuộc. Một truy vấn cơ bản thường có dạng:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 10;
```

Đọc câu truy vấn theo thứ tự:

1. `SELECT` chọn các cột cần xuất.
2. `FROM` chọn table cần đọc.
3. `WHERE` giữ các hàng đáp ứng điều kiện.
4. `ORDER BY` sắp xếp các hàng phù hợp.
5. `LIMIT` giới hạn số hàng được trả về.

Trong bài này, các ví dụ dùng SQL của InfluxDB 3 Core. InfluxDB 3 Enterprise và các dịch vụ Cloud có endpoint, cấu hình kết nối hoặc quyền truy cập riêng; hãy đối chiếu đúng sản phẩm đang triển khai.

## 2. Mô hình dữ liệu: database, table và column

### 2.1. Measurement trở thành table

Trong InfluxDB 3, có thể hình dung:

- Database chứa các table.
- Table tương ứng với measurement trong cách gọi của InfluxDB 1.x/2.x.
- Các cột của table biểu diễn timestamp, tags và fields.

Ví dụ, measurement `home` có thể được truy vấn như một SQL table:

```sql
SELECT *
FROM home;
```

Một số cột thường gặp:

| Nhóm dữ liệu | Ví dụ cột | Kiểu thường gặp | Vai trò |
|---|---|---|---|
| Timestamp | `time` | time | Thời điểm ghi point, độ chính xác nanosecond |
| Tag | `room`, `site`, `device_id` | string | Nhãn nhận diện, phân nhóm hoặc lọc |
| Field | `temp`, `hum`, `pressure` | float/int/bool/string | Giá trị đo hoặc thuộc tính sự kiện |

Trong SQL, tag và field đều xuất hiện như column. Có thể lọc chúng trong cùng `WHERE`, nhưng vẫn cần hiểu vai trò dữ liệu để thiết kế ingest và chọn điều kiện phù hợp.

### 2.2. Ví dụ một table cảm biến

Giả sử table `home` có dữ liệu minh họa:

| time | room | temp | hum |
|---|---|---:|---:|
| 2026-12-07T06:00:00Z | Kitchen | 21.0 | 35.9 |
| 2026-12-07T06:05:00Z | Kitchen | 22.0 | 36.2 |
| 2026-12-07T06:10:00Z | Living Room | 21.5 | 34.8 |
| 2026-12-07T06:15:00Z | Kitchen | 23.1 | 37.0 |

Mỗi hàng đại diện cho một point; `room` là tag, còn `temp` và `hum` là field. Tên table, các cột và kiểu dữ liệu thực tế phụ thuộc schema đã được ghi vào database.

### 2.3. Database được chọn ở lớp kết nối

Trong InfluxDB 3, ứng dụng, CLI hoặc API thường chọn database trong cấu hình kết nối hoặc tham số request. Mệnh đề `FROM` trong ví dụ chọn **table** như `home`; không mặc định tên database cũng là tên table.

Trước khi chạy query, xác nhận:

- Database được chọn đúng môi trường, ví dụ `factory` hoặc `telemetry_prod`.
- Table/measurement tồn tại trong database đó.
- Token có quyền đọc database.
- Tên column đúng schema và đúng kiểu dữ liệu.

Nếu query báo không tìm thấy table, hãy kiểm tra database được chọn và table name trước khi sửa điều kiện `WHERE`.

## 3. SELECT: chọn những cột cần trả về

### 3.1. Chọn một hoặc nhiều cột

`SELECT` chỉ định dữ liệu cần xuất trong result set:

```sql
SELECT temp
FROM home;
```

Nếu cần cả thời gian và tên phòng:

```sql
SELECT time, room, temp
FROM home;
```

Liệt kê cột giúp kết quả dễ đọc, giảm lượng dữ liệu chuyển về client và làm rõ dữ liệu ứng dụng thực sự cần.

### 3.2. Chọn tất cả cột với dấu *

```sql
SELECT *
FROM home;
```

`*` chọn tất cả cột của table, gồm time, tags và fields. Cách này tiện khi khám phá schema hoặc kiểm tra dữ liệu ban đầu. Trong ứng dụng production, nên chọn cột tường minh vì table có thể được bổ sung field/tag về sau; khi đó `SELECT *` sẽ trả thêm dữ liệu ngoài dự kiến và tăng chi phí truyền.

### 3.3. Đặt alias cho cột

Dùng `AS` để đặt tên dễ hiểu cho cột kết quả:

```sql
SELECT
  time,
  room,
  temp AS temperature_c,
  hum AS humidity_percent
FROM home;
```

Alias chỉ đổi tên cột trong kết quả query; nó không đổi schema hoặc tên field lưu trong InfluxDB. Có thể dùng alias để thống nhất tên output giữa các nguồn dữ liệu.

### 3.4. Tính biểu thức trong SELECT

SQL cho phép tạo giá trị tính toán từ cột:

```sql
SELECT
  time,
  room,
  temp,
  temp * 1.8 + 32 AS temperature_f
FROM home
WHERE time >= now() - INTERVAL '1 hour';
```

`temperature_f` là cột tính toán trong result set, không phải field mới được ghi ngược vào InfluxDB. Nếu muốn lưu giá trị đã chuyển đổi, cần một bước xử lý và ghi riêng.

### 3.5. Phân biệt tên cột và chuỗi ký tự

SQL sử dụng dấu nháy khác nhau:

- `'Kitchen'` là string literal, dùng để so sánh giá trị chuỗi.
- `"room"` là identifier được quote, dùng để tham chiếu tên cột.
- `time`, `temp` là tên cột đơn giản có thể viết không quote.
- Tên cột có dấu cách, ký tự đặc biệt hoặc trùng từ khóa nên được quote bằng dấu nháy kép.

Ví dụ:

```sql
SELECT
  "time",
  "room",
  "level description"
FROM "h2o_feet"
WHERE "location" = 'santa_monica';
```

Không viết `room = "Kitchen"` nếu muốn so sánh với string literal; dấu nháy kép được dùng cho identifier. Dùng một kiểu quote nhất quán giúp tránh lỗi khi table có column name đặc biệt.

## 4. WHERE: lọc hàng theo thời gian, tag và field

### 4.1. Lọc theo thời gian

Trong InfluxDB 3, timestamp của point được biểu diễn bằng cột `time`. Dùng toán tử so sánh để chọn khoảng dữ liệu.

Lấy một giờ gần nhất:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour';
```

`now()` trả về thời điểm hiện tại theo UTC. `INTERVAL '1 hour'` biểu diễn khoảng thời gian một giờ. Có thể dùng các khoảng như `INTERVAL '15 minutes'`, `INTERVAL '1 day'` hoặc `INTERVAL '7 days'` theo cú pháp interval của SQL.

Lấy một khoảng tuyệt đối:

```sql
SELECT time, room, temp
FROM home
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T07:00:00Z';
```

Ở đây `time >= start` bao gồm thời điểm bắt đầu, còn `time < stop` loại trừ thời điểm kết thúc. Khoảng nửa mở `[start, stop)` giúp chia dữ liệu thành các cửa sổ liền nhau mà không lặp điểm ở ranh giới. Ví dụ cửa sổ 06:00–07:00 và 07:00–08:00 không cùng lấy điểm đúng 07:00.

### 4.2. Dùng thời gian tương đối

Một số mẫu hữu ích:

```sql
-- 15 phút gần nhất
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '15 minutes';

-- Một ngày gần nhất
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '1 day';

-- Khoảng từ 7 ngày trước tới 6 ngày trước
SELECT time, temp
FROM home
WHERE time >= now() - INTERVAL '7 days'
  AND time < now() - INTERVAL '6 days';
```

Thời gian tương đối phù hợp cho dashboard cập nhật liên tục. Khoảng tuyệt đối phù hợp cho báo cáo có mốc cố định, tái chạy hoặc đối chiếu dữ liệu lịch sử.

### 4.3. Lọc theo tag

Tag xuất hiện như cột chuỗi. Ví dụ lấy dữ liệu phòng Kitchen:

```sql
SELECT time, room, temp
FROM home
WHERE room = 'Kitchen';
```

Lọc nhiều tag:

```sql
SELECT time, site, device_id, temp
FROM environment
WHERE site = 'hn_plant'
  AND device_id = 's07';
```

Tag thường dùng để định danh thiết bị, vị trí hoặc nhóm tài nguyên. So sánh chuỗi bằng dấu nháy đơn. Nếu tag value có dấu cách hoặc ký tự đặc biệt, đặt toàn bộ giá trị trong string literal.

### 4.4. Lọc theo field value

Field cũng là cột SQL. Ví dụ lấy lần đo có nhiệt độ từ 28°C trở lên:

```sql
SELECT time, room, temp
FROM home
WHERE temp >= 28.0;
```

Có thể kết hợp field và tag:

```sql
SELECT time, room, temp, hum
FROM home
WHERE room = 'Kitchen'
  AND temp >= 28.0;
```

Cột số nên được so sánh với literal số, không đặt trong dấu nháy như chuỗi. Nếu field có kiểu integer, float, boolean hoặc string, biểu thức cần tương thích với kiểu đã ghi. Một schema/type conflict có thể làm query báo lỗi hoặc yêu cầu cast phù hợp.

### 4.5. Kết hợp AND, OR và NOT

`WHERE` hỗ trợ biểu thức logic. Dùng `AND` khi tất cả điều kiện phải đúng:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
  AND temp >= 22.0;
```

Dùng `OR` khi chỉ cần một trong các điều kiện đúng:

```sql
SELECT time, room, temp
FROM home
WHERE room = 'Kitchen'
   OR room = 'Living Room';
```

Khi trộn `AND` và `OR`, dùng ngoặc để thể hiện logic:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND (room = 'Kitchen' OR room = 'Living Room');
```

Nếu thiếu ngoặc, thứ tự ưu tiên toán tử có thể khiến điều kiện thời gian chỉ áp dụng cho một nhánh của biểu thức, dẫn đến kết quả ngoài mong muốn. Viết rõ ngoặc giúp cả người đọc và người bảo trì hiểu chính xác phạm vi lọc.

SQL trong InfluxDB 3 hỗ trợ `OR` trong `WHERE`. Không sao chép máy móc mọi giới hạn cú pháp của InfluxQL hoặc Flux sang SQL.

### 4.6. Lọc nhiều điều kiện theo kiểu dữ liệu

Ví dụ truy vấn cảnh báo cảm biến:

```sql
SELECT time, site, device_id, temp_c, status
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hn_plant'
  AND temp_c >= 30.0
  AND status = 'warning';
```

Ở đây `time` giới hạn thời gian, `site` lọc tag vị trí, `temp_c` lọc field số và `status` có thể là tag hoặc field chuỗi tùy schema thực tế. Tên cột giống nhau không cho biết chắc nó là tag hay field; cần xem schema.

### 4.7. NULL và điều kiện không xác định

Trong SQL, điều kiện có giá trị `NULL` không được coi là `TRUE`. `WHERE` chỉ giữ hàng mà biểu thức điều kiện đánh giá thành `TRUE`; hàng cho kết quả `FALSE` hoặc `NULL` đều không xuất hiện.

Ví dụ:

```sql
SELECT time, room, temp
FROM home
WHERE temp IS NOT NULL;
```

Dùng `IS NULL` hoặc `IS NOT NULL` để kiểm tra giá trị null; không viết `temp = NULL`. Nếu cần so sánh với một giá trị mặc định, hãy xác định rõ nghiệp vụ thay vì tự thay null bằng 0.

## 5. ORDER BY: sắp xếp các hàng kết quả

### 5.1. Mặc định ASC và dùng DESC

`ORDER BY` sắp xếp result set theo một hoặc nhiều biểu thức. Nếu không chỉ định chiều, thứ tự mặc định là `ASC` (tăng dần).

```sql
-- Thời gian cũ trước, mới sau
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time ASC;

-- Thời gian mới trước
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC;
```

`ASC` phù hợp khi đọc chuỗi theo chiều thời gian để vẽ đường liên tục hoặc xử lý sự kiện từ cũ tới mới. `DESC` phù hợp khi hiển thị bản ghi mới nhất trước.

Không dựa vào thứ tự vật lý của dữ liệu lưu trữ. Nếu ứng dụng yêu cầu thứ tự xác định, hãy viết `ORDER BY` tường minh.

### 5.2. Có thể sắp xếp theo field hoặc tag

Đây là điểm khác biệt quan trọng so với InfluxQL cổ điển: SQL trong InfluxDB 3 cho phép sắp xếp theo các cột được hỗ trợ, gồm field, tag và timestamp.

Lấy năm lần đo có nhiệt độ cao nhất:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC
LIMIT 5;
```

Kết quả là năm **hàng đo** có giá trị `temp` lớn nhất trong tập dữ liệu phù hợp. Nó không có nghĩa năm phòng nóng nhất theo nhiệt độ trung bình; để tính trung bình theo phòng cần một truy vấn aggregate/grouping riêng.

Có thể sắp xếp theo tag:

```sql
SELECT time, room, temp
FROM home
ORDER BY room ASC;
```

Nếu cần thứ tự đầy đủ, thêm tiêu chí phụ như `time`.

### 5.3. Sắp xếp theo nhiều cột

Có thể chỉ định nhiều biểu thức, mỗi biểu thức có chiều riêng:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY room ASC, time DESC;
```

Cách đọc: sắp xếp tên phòng tăng dần; trong mỗi nhóm phòng, sắp xếp timestamp giảm dần. Nếu hai hàng có cùng giá trị trên tất cả cột ORDER BY, thứ tự tương đối giữa chúng không được bảo đảm. Với ứng dụng cần kết quả lặp lại ổn định, thêm cột phụ phù hợp để phân định thứ tự nếu schema có cột đó.

### 5.4. ORDER BY phải đứng đúng vị trí

Cấu trúc thường gặp:

```sql
SELECT ...
FROM ...
WHERE ...
GROUP BY ...
HAVING ...
ORDER BY ...
LIMIT ...;
```

Bài này tập trung vào `SELECT`, `WHERE`, `ORDER BY` và `LIMIT`; `GROUP BY`/`HAVING` thuộc phần truy vấn tổng hợp. Nếu query có `GROUP BY`, `ORDER BY` phải đứng sau `GROUP BY` và sau `HAVING` nếu có.

## 6. LIMIT: giới hạn số hàng trả về

### 6.1. Cú pháp và ý nghĩa

`LIMIT N` giới hạn số hàng tối đa trong **toàn bộ result set**:

```sql
SELECT time, room, temp
FROM home
LIMIT 10;
```

`N` phải là số nguyên không âm. Nếu query phù hợp 10.000 hàng, `LIMIT 10` chỉ trả tối đa 10 hàng. Nếu chỉ có 4 hàng thỏa điều kiện, kết quả chỉ có 4 hàng.

Khác biệt cần nhớ: `LIMIT` trong SQL InfluxDB 3 là giới hạn tổng số hàng của result set, không phải giới hạn riêng cho từng series như cách hiểu `LIMIT` trong InfluxQL truyền thống.

### 6.2. LIMIT không tự chọn dữ liệu mới nhất

Câu query:

```sql
SELECT time, room, temp
FROM home
LIMIT 10;
```

chỉ giới hạn số hàng; nó không nói rằng mười hàng đó là mười timestamp mới nhất. Muốn dữ liệu mới nhất trước, phải kết hợp:

```sql
SELECT time, room, temp
FROM home
ORDER BY time DESC
LIMIT 10;
```

Quy tắc dễ nhớ: `ORDER BY time DESC` xác định hàng nào đứng trước theo timestamp; `LIMIT 10` giữ tối đa mười hàng đầu sau khi sắp xếp.

### 6.3. LIMIT áp dụng sau khi lọc và sắp xếp

Ví dụ lấy năm lần đo nhiệt độ cao nhất trong một ngày:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND temp IS NOT NULL
ORDER BY temp DESC
LIMIT 5;
```

Truy vấn xác định hàng thỏa WHERE, sắp xếp các hàng đó theo temp giảm dần, rồi giới hạn còn tối đa năm hàng. Nếu bỏ `ORDER BY temp DESC`, kết quả không còn mang ý nghĩa top-5 nhiệt độ.

### 6.4. LIMIT là giới hạn output, không thay thế time range

Có thể chạy `SELECT * FROM home LIMIT 10` để kiểm tra nhanh dữ liệu. Tuy nhiên, với bảng lớn, hãy thêm time predicate và filter cần thiết. Không có time bound có thể khiến query chạy lâu, đọc lượng dữ liệu lớn hoặc kết quả bị giới hạn/truncated theo giới hạn của hệ thống.

Ví dụ có time range:

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
```

`LIMIT` kiểm soát số hàng trả về; `WHERE time` xác định khoảng dữ liệu nghiệp vụ cần xem. Hai điều kiện có mục đích khác nhau và thường nên dùng cùng nhau.

## 7. Kết hợp SELECT, WHERE, ORDER BY và LIMIT

### 7.1. Mười điểm mới nhất của một thiết bị

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn_plant'
  AND device_id = 's07'
ORDER BY time DESC
LIMIT 10;
```

Query chọn cột cần thiết, giới hạn một giờ, lọc đúng site và thiết bị, đưa điểm mới nhất lên trước rồi trả tối đa mười hàng.

### 7.2. Năm lần đo vượt ngưỡng gần nhất

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '24 hours'
  AND temp >= 28.0
ORDER BY time DESC
LIMIT 5;
```

Đây là năm lần đo mới nhất trong 24 giờ có nhiệt độ ít nhất 28°C. Nó không phải năm giá trị cao nhất; nếu muốn giá trị cao nhất, đổi `ORDER BY time DESC` thành `ORDER BY temp DESC`.

### 7.3. Năm bản ghi có giá trị cao nhất

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

Sắp nhiệt độ giảm dần; nếu hai hàng có cùng nhiệt độ, thời gian mới hơn được xếp trước trong nhóm giá trị bằng nhau. Đây là mẫu top-N row query đơn giản.

### 7.4. Chọn một số phòng

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '6 hours'
  AND (room = 'Kitchen' OR room = 'Living Room')
ORDER BY time DESC
LIMIT 50;
```

Dùng ngoặc để gom hai lựa chọn room và đảm bảo time predicate áp dụng cho cả hai. `LIMIT 50` giới hạn tổng số hàng giữa hai phòng, không phải 50 hàng mỗi phòng.

### 7.5. Chọn các cột có tên đặc biệt

```sql
SELECT
  time,
  "level description",
  location,
  water_level
FROM h2o_feet
WHERE "level description" = 'below 3 feet'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 20;
```

Dùng double quotes cho identifier có dấu cách; dùng single quotes cho string value. Đây là lỗi dễ gặp khi chuyển từ query builder hoặc ngôn ngữ khác sang SQL.

## 8. Quy trình viết và kiểm tra một truy vấn

Khi tạo query mới, làm theo thứ tự sau:

1. **Chọn database** trong client/API/CLI và xác nhận quyền đọc.
2. **Xác định table** tương ứng measurement cần truy vấn.
3. **Chọn cột** cần trả về bằng SELECT; chỉ dùng `*` trong bước khám phá.
4. **Đặt time range** trong WHERE để tránh đọc dữ liệu ngoài nhu cầu.
5. **Thêm tag predicate** để giới hạn site/device/room.
6. **Thêm field predicate** theo ngưỡng hoặc trạng thái.
7. **Dùng ngoặc** khi kết hợp AND/OR.
8. **ORDER BY** theo timestamp hoặc field/tag theo mục tiêu.
9. **LIMIT** để khống chế kích thước result set.
10. Chạy query và kiểm tra cột, kiểu dữ liệu, timestamp, số hàng và thời gian thực thi.

### 8.1. Bắt đầu với query nhỏ

Nếu query không trả kết quả, kiểm tra tuần tự:

```sql
-- 1. Table có dữ liệu hay không?
SELECT *
FROM home
LIMIT 5;

-- 2. Có dữ liệu trong time range không?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
LIMIT 5;

-- 3. Tag filter có khớp không?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
LIMIT 5;

-- 4. Field filter có khớp không?
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
  AND temp >= 20.0
LIMIT 5;
```

Nếu bước đầu tiên đã không có dữ liệu, kiểm tra database/table và quyền truy cập. Nếu query chỉ rỗng sau khi thêm một điều kiện, xác minh giá trị tag/field, kiểu dữ liệu và khoảng thời gian.

### 8.2. Đọc result set

Kết quả SQL là tập hàng với các cột được liệt kê trong `SELECT`. Ví dụ:

```sql
SELECT time, room, temp AS temperature_c
FROM home
WHERE room = 'Kitchen'
ORDER BY time DESC
LIMIT 3;
```

Client có thể hiển thị dạng bảng:

| time | room | temperature_c |
|---|---|---:|
| 2026-12-07T06:15:00Z | Kitchen | 23.1 |
| 2026-12-07T06:05:00Z | Kitchen | 22.0 |
| 2026-12-07T06:00:00Z | Kitchen | 21.0 |

Đây là output minh họa để giải thích thứ tự; kết quả thật phụ thuộc dữ liệu hiện có. Nếu không có hàng nào thỏa WHERE, result set rỗng không nhất thiết là lỗi cú pháp.

## 9. Thời gian, UTC và độ chính xác

### 9.1. Timestamp trong InfluxDB 3

Cột `time` biểu diễn thời gian UTC với độ chính xác nanosecond. Khi lọc theo thời gian, nên dùng ISO 8601 có ký hiệu múi giờ rõ ràng, thường là hậu tố `Z`:

```sql
SELECT time, temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time < '2026-12-08T00:00:00Z';
```

Dùng timestamp có `Z` tránh hiểu nhầm giờ địa phương. Nếu nghiệp vụ dùng giờ Việt Nam (UTC+7), hãy chuyển mốc local sang UTC một cách tường minh ở ứng dụng hoặc dùng biểu thức timezone mà engine hỗ trợ; không bỏ timezone rồi giả định server tự hiểu múi giờ người dùng.

### 9.2. Unix timestamp integer

SQL của InfluxDB 3 có thể so sánh cột time với integer Unix timestamp tính bằng **nanosecond**:

```sql
SELECT time, temp
FROM home
WHERE time >= 1796601600000000000
  AND time < 1796688000000000000;
```

Khi dùng integer, phải xác nhận đơn vị là nanosecond. Không nhầm với timestamp giây/millisecond từ JavaScript, Telegraf hoặc hệ thống khác. Chuỗi ISO 8601 thường dễ đọc và ít gây lỗi đơn vị hơn.

### 9.3. Thời gian tương đối và ranh giới

`now()` trả thời điểm hiện tại theo UTC. Kết hợp với `INTERVAL` để tạo cửa sổ tương đối:

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND time < now()
ORDER BY time DESC
LIMIT 100;
```

Với query chạy lại ở thời điểm khác, cửa sổ sẽ dịch chuyển. Nếu cần tái lập báo cáo, lưu mốc start/stop cụ thể rồi chạy lại với cùng khoảng tuyệt đối.

## 10. SQL 3.x khác InfluxQL và Flux như thế nào?

Các thế hệ InfluxDB có ngôn ngữ và semantics truy vấn khác nhau. Không nên chuyển câu query giữa các thế hệ chỉ bằng cách thay tên endpoint.

| Chủ đề | InfluxQL truyền thống (1.x / tương thích v1) | Flux (InfluxDB 2.x) | SQL trong InfluxDB 3 |
|---|---|---|---|
| Chọn dữ liệu | `SELECT ... FROM measurement` | `from(bucket: ...)` | `SELECT ... FROM table` |
| Lọc thời gian | `WHERE time ...` | `range(start:, stop:)` | `WHERE time ...` |
| Lọc tag/field | `WHERE` | `filter(fn: ...)` | `WHERE` |
| Sắp xếp | Chủ yếu `ORDER BY time` | Các hàm sắp xếp trong pipeline | `ORDER BY` theo cột được hỗ trợ, gồm time/tag/field |
| Giới hạn | `LIMIT` có semantics theo series; `SLIMIT` giới hạn series | Các hàm lấy mẫu/giới hạn theo pipeline | `LIMIT` giới hạn tổng số hàng của result set |
| Dạng xử lý | Query time-series | Stream of tables | SQL result set dạng hàng/cột |

Ví dụ khác biệt về LIMIT:

- Trong InfluxQL truyền thống, `LIMIT 5` có thể trả tối đa năm point cho **mỗi series**.
- Trong SQL InfluxDB 3, `LIMIT 5` giới hạn tối đa **năm hàng toàn query**.

Ví dụ khác biệt về ORDER BY:

- InfluxQL truyền thống chỉ hỗ trợ sắp xếp theo `time`.
- SQL InfluxDB 3 có thể sắp xếp theo field hoặc tag, ví dụ `ORDER BY temp DESC` hoặc `ORDER BY room ASC`.

Vì vậy, không dùng tài liệu InfluxQL để suy ra semantics của SQL 3.x. Nếu hệ thống đang dùng InfluxDB 2.x, endpoint query Flux/InfluxQL tương thích v1 có quy tắc riêng; bài này dành cho SQL trên InfluxDB 3.x.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Table không tồn tại | Chọn sai database hoặc nhầm measurement/table | Kiểm tra database đang kết nối và tên table |
| Column không tồn tại | Sai tên field/tag hoặc schema khác môi trường | Kiểm tra schema bằng SHOW COLUMNS hoặc information_schema |
| String filter không khớp | Dùng sai chữ hoa/thường hoặc quote sai | Kiểm tra giá trị tag, dùng single quotes |
| Lỗi identifier có dấu cách | Không quote tên cột | Dùng double quotes, ví dụ `"level description"` |
| WHERE trả rỗng | Time range ngoài dữ liệu hoặc tag/field predicate quá chặt | Bỏ từng điều kiện để khoanh vùng |
| Dùng OR trả nhiều dữ liệu hơn dự kiến | Thiếu ngoặc khi trộn AND và OR | Nhóm điều kiện bằng ngoặc |
| So sánh số lỗi kiểu | Field có kiểu string hoặc boolean thay vì numeric | Xem schema và cast có chủ đích |
| Query mới nhất nhưng dữ liệu cũ đứng trước | Thiếu `ORDER BY time DESC` | Thêm ORDER BY tường minh |
| LIMIT trả ít hàng hơn dự kiến | Không đủ hàng thỏa WHERE | Nới time range hoặc điều kiện nếu phù hợp |
| LIMIT trả hàng khác dự kiến | Không có ORDER BY xác định thứ tự | Thêm ORDER BY theo mục tiêu |
| LIMIT 5 trả 5 hàng tổng thay vì 5 mỗi host | Đang dùng SQL 3.x, không phải InfluxQL per-series | Hiểu LIMIT global hoặc dùng logic nhóm phù hợp |
| Query chậm hoặc output bị cắt | Không giới hạn time range, chọn `*`, result set lớn | Chọn cột cần thiết, time bound và LIMIT phù hợp |
| Timestamp lệch giờ | Dùng local time không kèm timezone hoặc sai đơn vị Unix | Dùng ISO 8601 UTC/`Z`, xác nhận nanosecond nếu dùng integer |

## 12. Bài thực hành: truy vấn dữ liệu cảm biến

### 12.1. Mục tiêu

Trên InfluxDB 3 Core, sử dụng database đã có table `home` với cột `time`, `room`, `temp` và `hum`. Thực hiện bốn yêu cầu:

1. Xem một số hàng để khám phá dữ liệu.
2. Lấy các lần đo Kitchen trong một ngày.
3. Lọc các lần đo vượt 22°C.
4. Trả năm hàng có nhiệt độ cao nhất trong một ngày.

### 12.2. Bước 1 — Khám phá table

```sql
SELECT *
FROM home
LIMIT 5;
```

Xác nhận table có dữ liệu và các cột cần thiết. Nếu lỗi table, kiểm tra database đang chọn và schema.

### 12.3. Bước 2 — Lọc theo phòng và thời gian

```sql
SELECT time, room, temp, hum
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 20;
```

Kỳ vọng: tối đa 20 hàng Kitchen trong 24 giờ gần nhất, mới nhất trước.

### 12.4. Bước 3 — Lọc theo ngưỡng

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
  AND temp >= 22.0
ORDER BY time DESC
LIMIT 20;
```

Kỳ vọng: chỉ các hàng có nhiệt độ ít nhất 22°C trong khoảng một ngày.

### 12.5. Bước 4 — Tìm năm lần đo nóng nhất

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

Kỳ vọng: tối đa năm hàng có nhiệt độ cao nhất. Nếu nhiều hàng trùng nhiệt độ, `time DESC` đưa hàng mới hơn lên trước trong nhóm giá trị bằng nhau.

### 12.6. Bước 5 — Tự kiểm chứng

Ghi lại database được chọn, table và các column thực tế, time range, số hàng trả về, hàng đầu tiên/cuối cùng theo ORDER BY, giá trị temp cao nhất và timestamp tương ứng. Không điền kết quả giả định; dữ liệu mẫu có thể khác về thời gian, số hàng và nhiệt độ trên từng môi trường.

## 13. Bài tập và lời giải

### Bài 1 — Chọn đúng cột

Cần đọc thời gian, site, device và áp suất từ table `environment`.

**Đáp án:**

```sql
SELECT time, site, device_id, pressure
FROM environment;
```

### Bài 2 — Lọc cảm biến trong 30 phút

Chỉ lấy thiết bị `s07` ở `hn_plant` trong 30 phút gần nhất.

**Đáp án:**

```sql
SELECT time, site, device_id, temp_c
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hn_plant'
  AND device_id = 's07';
```

### Bài 3 — Kết hợp OR và AND

Lấy dữ liệu từ Kitchen hoặc Living Room, nhưng chỉ trong 6 giờ gần nhất.

**Đáp án:**

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '6 hours'
  AND (room = 'Kitchen' OR room = 'Living Room');
```

### Bài 4 — Năm giá trị nhiệt độ cao nhất

Lấy năm hàng có temp lớn nhất trong một ngày, ưu tiên timestamp mới hơn khi bằng nhiệt độ.

**Đáp án:**

```sql
SELECT time, room, temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
ORDER BY temp DESC, time DESC
LIMIT 5;
```

### Bài 5 — Vì sao LIMIT không trả năm hàng mỗi phòng?

Query có `LIMIT 5` và dữ liệu gồm Kitchen, Living Room, Bedroom, nhưng kết quả chỉ có năm hàng tổng.

**Đáp án:** SQL InfluxDB 3 áp dụng LIMIT cho toàn bộ result set. Đây không phải semantics per-series của InfluxQL truyền thống. Muốn giới hạn mỗi nhóm cần một query có logic nhóm/window phù hợp, không thể hiểu LIMIT toàn cục thành LIMIT mỗi tag set.

### Bài 6 — Timestamp sai đơn vị

Ứng dụng gửi integer Unix timestamp tính bằng millisecond vào điều kiện so sánh với `time`, nhưng SQL của InfluxDB 3 diễn giải integer timestamp theo nanosecond.

**Đáp án:** chuyển timestamp sang nanosecond hoặc dùng ISO 8601 timestamp có timezone. Không bỏ các chữ số hoặc nhân/chia theo phỏng đoán; xác nhận đơn vị ở producer.

### Câu hỏi tự kiểm tra

1. **Trong InfluxDB 3, measurement được truy vấn như gì?** Một SQL table.
2. **Cột time biểu diễn gì?** Timestamp UTC với độ chính xác nanosecond.
3. **SELECT * làm gì?** Chọn tất cả cột của table.
4. **AS có đổi schema lưu trữ không?** Không, chỉ đổi tên cột trong result set.
5. **WHERE dùng để làm gì?** Lọc hàng theo timestamp, tag và field.
6. **String literal dùng quote nào?** Dấu nháy đơn.
7. **Identifier có dấu cách dùng quote nào?** Dấu nháy kép.
8. **AND và OR kết hợp thế nào cho rõ?** Dùng ngoặc để nhóm điều kiện.
9. **ORDER BY mặc định là chiều nào?** ASC.
10. **Muốn bản ghi mới nhất trước?** `ORDER BY time DESC`.
11. **SQL InfluxDB 3 có sort theo field/tag không?** Có, theo cột được hỗ trợ.
12. **LIMIT 10 có nghĩa gì?** Tối đa 10 hàng cho toàn bộ result set.
13. **LIMIT có tự chọn dữ liệu mới nhất không?** Không; cần ORDER BY time DESC.
14. **WHERE time có thể dùng khoảng tương đối không?** Có, ví dụ `now() - INTERVAL '1 day'`.
15. **Vì sao nên giới hạn time range?** Tránh truy vấn lượng dữ liệu lớn ngoài nhu cầu và giảm nguy cơ query chậm/kết quả bị cắt.
16. **SQL 3.x và InfluxQL khác nhau ở LIMIT thế nào?** SQL 3.x giới hạn toàn result set; InfluxQL truyền thống có semantics giới hạn theo series.

## 14. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/).
- [InfluxDB 3 Core — ORDER BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/order-by/).
- [InfluxDB 3 Core — LIMIT clause](https://docs.influxdata.com/influxdb3/core/reference/sql/limit/).
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/).
- [InfluxDB 3 Core — Information schema and table columns](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Get started and understand the data model](https://docs.influxdata.com/influxdb3/core/get-started/).

**Ghi nhớ:** trong InfluxDB 3, `SELECT` chọn cột, `FROM` chọn table, `WHERE` lọc hàng theo time/tag/field, `ORDER BY` sắp xếp theo cột và `LIMIT` giới hạn tổng số hàng của result set. Dùng time range rõ ràng, string literal với dấu nháy đơn, identifier đặc biệt với dấu nháy kép, ngoặc khi trộn AND/OR và ORDER BY tường minh trước LIMIT. Đặc biệt, không mang semantics per-series của InfluxQL sang SQL 3.x.
