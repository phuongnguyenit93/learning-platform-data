# Phân biệt không có điểm, field vắng mặt, NULL và giá trị bằng không

> **Chương: Tính đúng đắn dữ liệu.** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Nội dung tập trung vào một vấn đề rất dễ gây sai lệch khi phân tích: một khoảng thời gian không có bản ghi, một bản ghi không có field cần xem, một ô SQL `NULL` và một phép đo có giá trị số `0` là bốn tình huống khác nhau. Bài học giải thích cách chúng hình thành trong Line Protocol, cách xuất hiện trong InfluxDB 1.x/2.x và InfluxDB 3 Core, cách truy vấn để phân biệt, và khi nào có thể điền dữ liệu mà không làm sai ý nghĩa phép đo.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **không có point**, **point có nhưng field không được ghi**, **SQL NULL** và **giá trị 0**.
2. Giải thích vì sao Line Protocol yêu cầu ít nhất một field nhưng không có kiểu field value `NULL`.
3. Mô tả point identity theo table/measurement, tag set và timestamp.
4. Hiểu cách ghi nhiều field cùng timestamp và hệ quả khi field được ghi ở timestamp khác nhau.
5. Phân biệt cách biểu diễn dữ liệu thiếu trong InfluxDB 1.x/2.x TSM, Flux và InfluxDB 3 Core SQL.
6. Dùng `IS NULL`, `IS NOT NULL`, `COUNT(*)` và `COUNT(field)` để kiểm tra tính đầy đủ.
7. Hiểu `exists` và giới hạn của `fill()` trong Flux.
8. Dùng `date_bin_gapfill()`, `locf()` hoặc `interpolate()` trong SQL 3 Core khi nghiệp vụ thực sự cho phép điền khoảng trống.
9. Không thay dữ liệu thiếu bằng 0 nếu 0 là một giá trị đo hợp lệ.
10. Thiết kế quy trình ingest và kiểm tra dữ liệu để phát hiện mất mẫu, field không đồng nhất, timestamp sai và ghi trùng.

## 2. Bốn trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Ví dụ cảm biến nhiệt độ | Có thể kết luận gì? |
|---|---|---|---|
| **Không có point** | Không tồn tại bản ghi cho tag set và timestamp cần kiểm tra | Thiết bị không gửi bất kỳ point nào ở 08:20 | Chưa biết lý do: chưa đến lịch đo, mất kết nối, ingest lỗi, bị lọc hoặc dữ liệu đã hết retention |
| **Point có, field vắng mặt** | Point được ghi vì có field khác, nhưng field đang quan tâm không nằm trong field set của point đó | Point 08:10 có humidity nhưng không có temperature | Có một bản ghi tại thời điểm đó, nhưng không có phép đo temperature trong bản ghi |
| **SQL NULL** | Giá trị của một cột trong hàng truy vấn không xác định/không có | Hàng 08:10 có `humidity_pct=67.5`, còn `temperature_c IS NULL` | Cột không có giá trị trên hàng; cần xem nguồn gốc hàng và schema để hiểu nguyên nhân |
| **Giá trị 0** | Có phép đo số thực sự bằng không | Cảm biến ghi `temperature_c=0.0` | Đây là giá trị đã đo/ghi, không phải dữ liệu thiếu |

Các trạng thái này không thể thay thế lẫn nhau. Một dashboard tô ô trống thành 0 có thể biến lỗi ingest thành một phép đo giả. Ngược lại, bỏ qua giá trị 0 có thể làm mất một phép đo hoàn toàn hợp lệ.

Hai khái niệm **field vắng mặt** và **SQL NULL** liên quan nhưng thuộc hai lớp khác nhau: field vắng mặt mô tả payload ingest không gửi key đó; SQL NULL là cách query engine biểu diễn cột không có giá trị trên một hàng. Trong InfluxDB 3 Core, field vắng mặt ở một point thường được đọc thành NULL trên hàng tương ứng. SQL NULL cũng có thể được tạo bởi thao tác truy vấn như gap filling hoặc outer join, nên chỉ nhìn NULL chưa đủ kết luận nguyên nhân là writer bỏ field.

### 2.1. Sơ đồ quyết định khi đọc một ô dữ liệu

```mermaid
flowchart TD
    A["Có hàng/point trong khoảng cần kiểm tra?"] -->|Không| B["Không có point"]
    A -->|Có| C["Cột/field cần xem có giá trị?"]
    C -->|Không| D["Field vắng mặt hoặc SQL NULL"]
    C -->|Có| E["Giá trị có bằng 0?"]
    E -->|Có| F["Đã ghi giá trị zero"]
    E -->|Không| G["Đã ghi giá trị khác zero"]
```

Ở SQL 3 Core, có thể quan sát hàng và cột trực tiếp. Với InfluxDB 1.x/2.x, kết quả truy vấn field thường chỉ có các điểm thực sự chứa field đó; Flux có thể biểu diễn dữ liệu theo từng field table. Vì vậy, cách kiểm tra phụ thuộc query language và thế hệ InfluxDB.

## 3. Point, tag set, field set và timestamp

Line Protocol biểu diễn một point bằng table/measurement, tag set tùy chọn, field set bắt buộc và timestamp tùy chọn:

```text
<table>,<tag_key>=<tag_value> <field_key>=<field_value>[,<field_key>=<field_value>] <timestamp>
```

Ví dụ:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8,humidity_pct=67.5 1796630700000000000
```

- `sensor_environment` là table trong InfluxDB 3 Core, tương ứng measurement ở InfluxDB 1.x/2.x.
- `site=hcm` và `device_id=s01` là tag set, giúp xác định ngữ cảnh/series.
- `temperature_c=27.8` và `humidity_pct=67.5` là field set.
- Timestamp xác định thời điểm quan sát của point.

Một point phải có ít nhất một field. Tag set có thể rỗng, nhưng field set không thể rỗng. Line Protocol không định nghĩa `null` như một field value có kiểu riêng; muốn biểu thị một field không có giá trị tại point, bỏ field đó khỏi field set.

Tag key-value cũng có quy tắc riêng: tag value rỗng không được chấp nhận trong Line Protocol; nếu một point không có tag đó, hãy bỏ tag khỏi tag set. Trong schema SQL của InfluxDB 3 Core, cột tag có thể hiển thị NULL trên những hàng không mang tag key đó. Không đồng nhất tag vắng mặt với tag value là chuỗi rỗng.

### 3.1. Point identity

Trong các thế hệ InfluxDB, point được nhận diện bằng table/measurement, tag set và timestamp. Field set chứa các giá trị của point, không phải thành phần phân biệt point identity.

Ví dụ hai dòng có cùng table, tag set và timestamp:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796630700000000000
```

Hai lần ghi cùng point identity có thể hợp nhất field set để point có cả hai field. Nếu timestamp thứ hai khác:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796631000000000000
```

thì đây là hai point ở hai thời điểm. Trong mô hình bảng của InfluxDB 3 Core, hàng đầu có `humidity_pct` là NULL và hàng sau có `temperature_c` là NULL.

### 3.2. Ghi thiếu field không có nghĩa ghi đè thành NULL

Giả sử một point đã có `temperature_c=27.8`, sau đó writer gửi lại cùng point identity nhưng chỉ có `humidity_pct=67.5`. Field set được hợp nhất theo quy tắc duplicate point của phiên bản; field bị bỏ khỏi lần ghi sau không tự động bị xóa hoặc đặt thành NULL.

Vì vậy:

- Bỏ field khỏi lần ghi không phải lệnh xóa field.
- Gửi một giá trị 0 là ghi một giá trị số bằng không.
- Line Protocol không có câu lệnh `field=NULL` để xóa field của point.
- Nếu cần biểu diễn xóa, vô hiệu hóa hoặc cảm biến lỗi, hãy thiết kế event/trạng thái nghiệp vụ riêng và dùng thao tác quản trị dữ liệu phù hợp.

## 4. Ví dụ dữ liệu: zero, field thiếu và không có point

Giả sử cảm biến `s01` được kỳ vọng gửi dữ liệu mỗi năm phút. Các dòng sau được ghi vào table `sensor_environment`:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=0.0,humidity_pct=68.0 1796630400000000000
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796631000000000000
sensor_environment,site=hcm,device_id=s01 temperature_c=28.1,humidity_pct=66.9 1796631300000000000
```

Bốn dòng tạo bốn point tại các thời điểm 08:00, 08:05, 08:10 và 08:15 UTC trong ví dụ. Kết quả dạng bảng của InfluxDB 3 Core có thể đọc như sau:

| time (UTC) | device_id | temperature_c | humidity_pct | Diễn giải |
|---|---|---:|---:|---|
| 08:00 | s01 | 0.0 | 68.0 | Có point; temperature thực sự bằng 0 |
| 08:05 | s01 | 27.8 | NULL | Có point; humidity không có trong field set |
| 08:10 | s01 | NULL | 67.5 | Có point; temperature không có trong field set |
| 08:15 | s01 | 28.1 | 66.9 | Có point; cả hai field đều có giá trị |
| 08:20 | s01 | — | — | Không có point được ghi ở thời điểm này |

Ở 08:20, không có hàng để SQL trả về nếu truy vấn dữ liệu thô. Đây không giống hàng 08:10 có tồn tại nhưng cột `temperature_c` là NULL.

**Chú ý:** bảng trên minh họa mô hình hàng/cột của InfluxDB 3 Core. Trong InfluxDB 1.x/2.x TSM, query một field thường trả các điểm có field đó; field không được ghi không nhất thiết xuất hiện dưới dạng một ô NULL trong kết quả InfluxQL/Flux. Phần sau sẽ phân biệt cụ thể theo phiên bản.

## 5. InfluxDB 3 Core: field vắng mặt trở thành SQL NULL trong hàng

InfluxDB 3 Core tổ chức dữ liệu thành database và table. Mỗi table có schema cột dùng chung cho các hàng; các tag và field xuất hiện như cột trong SQL. Nếu một point không có giá trị cho một cột đã tồn tại trong schema, giá trị của cột đó trên hàng là NULL. Timestamp không NULL; mỗi point phải có ít nhất một field khác NULL.

Ví dụ query:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    humidity_pct
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:20:00Z'
  AND device_id = 's01'
ORDER BY time
```

Kết quả có hàng 08:05 và 08:10. Các cột field không có trong point hiển thị NULL. Không có hàng 08:20 vì không có point tại thời điểm đó.

### 5.1. Kiểm tra schema và khả năng NULL

Dùng `SHOW COLUMNS` để xem các cột của table:

```sql
SHOW COLUMNS IN sensor_environment
```

Kết quả metadata có các cột như `column_name`, `data_type` và `is_nullable`. Ví dụ `temperature_c` và `humidity_pct` có thể được đánh dấu `YES` ở `is_nullable`, trong khi `time` là `NO`.

Metadata `is_nullable = YES` cho biết cột có thể chứa NULL trong schema; nó không khẳng định mọi hàng hiện có đều thiếu dữ liệu.

### 5.2. Dùng IS NULL và IS NOT NULL

Tìm các hàng có point nhưng thiếu giá trị nhiệt độ:

```sql
SELECT
    time,
    device_id,
    humidity_pct
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NULL
ORDER BY time
```

Tìm các hàng có nhiệt độ thực:

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_environment
WHERE temperature_c IS NOT NULL
ORDER BY time DESC
LIMIT 100
```

Không dùng `temperature_c = NULL` hoặc `temperature_c != NULL`. SQL dùng `IS NULL` và `IS NOT NULL` để kiểm tra NULL.

### 5.3. Đếm hàng có field và hàng thiếu field

```sql
SELECT
    device_id,
    COUNT(*) AS 'point_rows',
    COUNT(temperature_c) AS 'temperature_rows',
    COUNT(*) - COUNT(temperature_c) AS 'rows_without_temperature'
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 day'
GROUP BY device_id
ORDER BY device_id
```

- `COUNT(*)` đếm tất cả hàng trong group.
- `COUNT(temperature_c)` đếm các giá trị nhiệt độ không NULL.
- Hiệu hai số cho biết số hàng mà cột nhiệt độ NULL trong tập kết quả.

Phép đếm này đo số hàng có cột thiếu, không đo số lần thiết bị đáng lẽ phải gửi nhưng không gửi. Muốn tính tỷ lệ mất point, cần biết lịch gửi dự kiến hoặc có bảng lịch/inventory để xác định số mẫu kỳ vọng.

### 5.4. Phân biệt NULL với 0 bằng CASE

```sql
SELECT
    time,
    device_id,
    temperature_c,
    CASE
        WHEN temperature_c IS NULL THEN 'missing_field'
        WHEN temperature_c = 0.0 THEN 'measured_zero'
        ELSE 'measured_nonzero'
    END AS 'temperature_state'
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 day'
ORDER BY time DESC
```

Nhánh NULL phải được kiểm tra trước phép so sánh số. Giá trị 0 đi vào nhánh `measured_zero`, không đi vào nhánh thiếu field.

### 5.5. NULL có thể đến từ nhiều nguồn

Trong SQL 3 Core, field không được ghi trên một point là một nguyên nhân phổ biến tạo NULL, nhưng không phải nguyên nhân duy nhất. Một hàng có thể có NULL do:

- Point không cung cấp field hoặc tag key đó trong tag/field set.
- `date_bin_gapfill()` tạo một hàng cho time bucket không có dữ liệu và đặt aggregate column thành NULL.
- Một phép `LEFT JOIN` không tìm thấy hàng khớp ở bảng phía phải.
- Một biểu thức SQL chủ động trả về NULL.

Vì vậy, khi điều tra NULL, hãy kiểm tra query plan/nguồn bảng và ngữ cảnh tạo hàng. NULL chỉ nói rằng cột không có giá trị trong kết quả hiện tại; nó không tự cho biết thiết bị đã lỗi hay dữ liệu chưa từng được ingest.

## 6. Không có point: truy vấn không trả hàng

Không có point nghĩa là trong dữ liệu được truy vấn không tồn tại hàng cho tag set và timestamp tương ứng. Có nhiều nguyên nhân:

- Thiết bị chưa đến lịch gửi mẫu.
- Thiết bị mất nguồn, mất mạng hoặc ngừng hoạt động.
- Telegraf/plugin không thu thập được metric.
- Write API từ chối dữ liệu hoặc ứng dụng không gửi request.
- Timestamp sai đơn vị/precision khiến point nằm ngoài time range.
- Query filter sai tag, measurement/table hoặc khoảng thời gian.
- Retention đã xóa dữ liệu cũ.

Không thể kết luận “thiết bị offline” chỉ từ một khoảng không có point. Cần so sánh với lịch lấy mẫu, heartbeat, inventory thiết bị và trạng thái ingest.

### 6.1. Khoảng trống giữa hai lần gửi

Nếu thiết bị được kỳ vọng gửi mỗi năm phút, có dữ liệu lúc 08:00 và 08:10 nhưng không có lúc 08:05, có thể nói “thiếu mẫu kỳ vọng 08:05” khi lịch gửi đã được xác nhận. Nếu không biết cadence, khoảng cách mười phút có thể là bình thường.

Dùng time range nửa mở để kiểm tra các khoảng liền kề:

```sql
SELECT time, device_id, temperature_c
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:15:00Z'
ORDER BY time
```

Query chỉ trả các point tồn tại. Nó không tự tạo hàng 08:05 nếu không có point tại thời điểm đó.

### 6.2. Thiết bị không xuất hiện trong kết quả

Nếu query nhóm theo `device_id` trên measurement có dữ liệu, thiết bị không có point trong time range có thể hoàn toàn vắng mặt khỏi kết quả. Để hiển thị tất cả thiết bị, kể cả thiết bị không có dữ liệu, cần một nguồn danh sách thiết bị độc lập và kết hợp với dữ liệu time-series.

Ví dụ về mặt thiết kế:

- `device_inventory`: danh sách device_id đang được quản lý.
- `sensor_environment`: các point nhiệt độ/độ ẩm thực tế.
- Ứng dụng hoặc SQL query kết hợp inventory với kết quả tổng hợp để tìm thiết bị không có point.

Không thể yêu cầu một phép `GROUP BY` trên bảng telemetry tự sinh ra các nhóm chưa từng xuất hiện trong dữ liệu đầu vào.

## 7. SQL gap filling: tạo hàng cho cửa sổ không có dữ liệu

Trong InfluxDB 3 Core, `date_bin_gapfill()` có thể tạo hàng cho các time window không có dữ liệu. Hàng được tạo có timestamp đầu cửa sổ, các cột trong `GROUP BY` được điền và các field aggregate còn thiếu là NULL.

Ví dụ trung bình nhiệt độ mỗi năm phút:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temperature_c) AS 'avg_temperature_c'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

Khác biệt quan trọng:

- Query dữ liệu thô không có point ở một timestamp thì không trả hàng tại timestamp đó.
- `date_bin_gapfill()` có thể thêm hàng cho bucket trống trong phạm vi và group được xử lý.
- Giá trị aggregate của bucket mới được tạo là NULL trước khi dùng hàm điền.
- Hàng được tạo là kết quả query; nó không ghi một point mới vào database.

Gapfill hữu ích để vẽ biểu đồ có trục thời gian đều, tính SLA theo cửa sổ và nhận diện khoảng mất dữ liệu. Nó không thể tự tạo một device group hoàn toàn không có dữ liệu; muốn hiển thị cả thiết bị chưa từng gửi, phải kết hợp inventory.

### 7.1. LOCF: mang giá trị quan sát gần nhất về phía trước

`locf()` (last observation carried forward) điền giá trị NULL bằng giá trị aggregate gần nhất trước đó:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    locf(AVG(temperature_c)) AS 'temperature_c_locf'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

LOCF có thể phù hợp với trạng thái thay đổi chậm hoặc giá trị được xem là giữ nguyên cho đến lần cập nhật tiếp theo. Nhưng với cảm biến nhiệt độ, pin hoặc áp suất biến động nhanh, giữ giá trị cũ có thể che giấu việc thiết bị đã ngừng gửi.

### 7.2. Interpolate: nội suy giữa các giá trị

`interpolate()` điền khoảng trống bằng cách nội suy giữa các giá trị không NULL:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    interpolate(AVG(temperature_c)) AS 'temperature_c_interpolated'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

Nội suy có thể phù hợp để hiển thị đường xu hướng của một đại lượng liên tục, nếu giả định biến thiên giữa hai điểm là hợp lý. Không dùng nội suy để tạo sự kiện rời rạc, trạng thái boolean, mã lỗi hoặc dữ liệu kiểm toán.

### 7.3. Gapfill không phải sửa dữ liệu gốc

`date_bin_gapfill()`, `locf()` và `interpolate()` tác động đến result set. Chúng không:

- Ghi point vào Line Protocol.
- Thay đổi field đã lưu.
- Chứng minh cảm biến đã đo tại timestamp được điền.
- Phân biệt được thiết bị mất kết nối với thiết bị không có lịch đo nếu không có metadata ngoài.

Nếu kết quả được export rồi ingest lại, cần đánh dấu rõ giá trị là `observed`, `carried_forward` hay `interpolated`. Không trộn dữ liệu tổng hợp với dữ liệu đo gốc mà không có provenance.

## 8. InfluxDB 1.x và 2.x: cách nhìn qua TSM, InfluxQL và Flux

InfluxDB 1.x/2.x dùng mô hình measurement, tag set, field set và timestamp. Line Protocol cho phép point có field set không đồng nhất; query theo một field sẽ làm việc với các điểm có field đó.

### 8.1. InfluxQL: field không có thường không tạo hàng field

Ví dụ:

```sql
SELECT "temperature_c"
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "device_id" = 's01'
```

Kết quả InfluxQL cho field thường gồm các điểm thực sự có `temperature_c`. Nếu một point chỉ có humidity, nó không tự trở thành một hàng nhiệt độ với giá trị SQL NULL như trong bảng SQL 3 Core.

Khi truy vấn nhiều field, không nên giả định mọi timestamp của các field sẽ khớp nhau. Hãy xem timestamp từng field và dùng cách tổng hợp/join phù hợp với mục tiêu phân tích.

### 8.2. Flux: field được biểu diễn trong các table riêng

Flux 2.x thường trả dữ liệu ở dạng stream of tables. Sau `from()` và `range()`, dữ liệu được biểu diễn theo các cột `_measurement`, `_field`, `_value` và [_time]. Các field key khác nhau thường nằm trong các table/nhóm khác nhau.

Query chỉ chọn field nhiệt độ:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
```

Nếu không có mẫu nhiệt độ ở một thời điểm, table nhiệt độ không có row cho thời điểm đó. Đây là thiếu row trong stream field đang xem, không phải mặc nhiên có một row với [_value] bằng 0.

### 8.3. exists: kiểm tra cột có tồn tại và không NULL

Flux dùng `exists` để kiểm tra record có cột hay giá trị không NULL:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) => exists r._value)
```

Có thể dùng trong `map()` để phân loại dữ liệu:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> map(fn: (r) => ({r with
        quality: if exists r._value then "present" else "null_value",
    }))
```

Trong Flux, field vắng mặt ở timestamp thường biểu hiện bằng việc không có row trong table của field đó. `exists` hữu ích khi record đã có cột nhưng giá trị là null, chẳng hạn sau một phép biến đổi kết hợp nhiều field.

### 8.4. Pivot có thể làm field thiếu thành ô NULL

Nếu muốn ghép nhiều field thành cột trên cùng hàng theo timestamp, `pivot()` tạo dạng bảng rộng. Nếu một field không có điểm tại timestamp tương ứng, ô đó có thể là NULL:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        (r._field == "temperature_c" or r._field == "humidity_pct")
    )
    |> group(columns: ["site", "device_id", "_measurement"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

Sau pivot, `temperature_c` và `humidity_pct` là hai cột. Một row có thể có temperature nhưng humidity là null, hoặc ngược lại. Không thay ô null bằng 0 trừ khi nghiệp vụ định nghĩa rõ điều đó.

### 8.5. fill() trong Flux chỉ thay NULL của hàng đã tồn tại

Ví dụ điền null bằng giá trị trước đó:

```flux
data
    |> fill(usePrevious: true)
```

Hoặc điền bằng 0:

```flux
data
    |> fill(value: 0.0)
```

`fill()` chỉ thay giá trị null trong các hàng hiện có. Nó **không tạo các hàng cho time window hoàn toàn rỗng**. Nếu một khoảng thời gian không có row, `fill()` không thể tự sinh row tại khoảng đó. Giá trị `0.0` được điền là dữ liệu tổng hợp trong kết quả query, không phải một phép đo đã được ingest.

## 9. InfluxDB 3 Core: duplicate point và tính xác định của giá trị

InfluxDB 3 Core vẫn nhận diện point bằng table, tag set và timestamp. Khi ghi lại cùng point identity:

- Các field set được hợp nhất.
- Nếu lần ghi bổ sung field mới, point có thể chứa cả field cũ và field mới.
- Nếu nhiều lần ghi đặt giá trị khác nhau cho cùng một field tại cùng identity, InfluxDB 3 Core không bảo đảm giá trị nào được giữ lại.
- Không dùng ghi trùng timestamp như cơ chế “ghi đè last value” đáng tin cậy.

Ví dụ không nên dựa vào:

```text
device_status,device_id=sensor01 status="active" 1796630400000000000
device_status,device_id=sensor01 status="inactive" 1796630400000000000
```

Hai dòng cùng table, tag set và timestamp; giá trị cuối cùng không được bảo đảm theo thứ tự gửi. Khoảng delay ngắn giữa hai lần ghi cũng không bảo đảm thứ tự flush/compaction.

Nếu cần lưu lịch sử trạng thái, dùng append-only: mỗi thay đổi có timestamp sự kiện riêng. Nếu cần đọc trạng thái gần nhất, truy vấn point mới nhất theo timestamp. Trường `version` dạng field không làm thay đổi point identity vì field set không phải thành phần khóa.

## 10. Giá trị 0 có ý nghĩa nghiệp vụ riêng

Giá trị 0 là một giá trị dữ liệu hợp lệ khi domain cho phép. Ví dụ:

| Đại lượng | Giá trị 0 có thể có nghĩa |
|---|---|
| Nhiệt độ Celsius | Nhiệt độ tại điểm đo là 0°C |
| Tốc độ | Đối tượng đang đứng yên |
| CPU usage | CPU không sử dụng trong khoảng đo |
| Số request | Không có request trong khoảng thống kê |
| Dung lượng sử dụng | Không có byte đang sử dụng |
| Counter | Bộ đếm đang ở 0 hoặc vừa reset, cần hiểu semantics counter |

Đừng suy luận rằng mọi giá trị 0 đều là dữ liệu hợp lệ; hãy kiểm tra miền giá trị và semantics của metric. Nhưng cũng không được tự coi 0 là missing.

### 10.1. Boolean false cũng không phải NULL

Line Protocol hỗ trợ boolean `true` và `false`. `false` là giá trị đã ghi, khác với không có field boolean hoặc SQL NULL.

Ví dụ:

```text
machine_state,device_id=m01 running=false 1796630400000000000
```

Đây là một point có trạng thái `running=false`. Nếu field `running` vắng mặt, không thể kết luận máy đang dừng.

### 10.2. Không dùng sentinel thay thế dữ liệu thiếu

Các giá trị như `-9999`, `999999`, `"N/A"` hoặc `0` đôi khi được dùng làm sentinel. Cách này gây rủi ro:

- Sentinel có thể nằm trong miền dữ liệu thật.
- Aggregate như AVG/MIN/MAX có thể bị sai.
- Dashboard có thể vẽ sentinel như một phép đo.
- Client phải nhớ quy ước riêng ở mọi nơi.
- Giá trị string có thể gây type inconsistency cho field.

Nếu dữ liệu thiếu, giữ trạng thái thiếu ở đúng tầng query/schema hoặc ghi một trường chất lượng riêng. Không giả mạo một phép đo để biểu diễn lỗi thu thập.

## 11. Biểu diễn trạng thái đo và chất lượng dữ liệu

Một cảm biến có thể không gửi giá trị vì nhiều lý do: timeout, hiệu chuẩn, ngoài phạm vi, bảo trì hoặc lỗi thiết bị. Chỉ nhìn field vắng mặt không đủ biết nguyên nhân.

Có thể tách dữ liệu đo và trạng thái thu thập thành hai luồng rõ ràng:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=0.0,humidity_pct=68.0 1796630400000000000
sensor_health,site=hcm,device_id=s01 status="ok",reading_valid=true 1796630400000000000

sensor_health,site=hcm,device_id=s01 status="timeout",reading_valid=false 1796630700000000000
```

Trong ví dụ:

- `temperature_c=0.0` là một phép đo bằng không.
- `reading_valid=true` xác nhận phép đo hợp lệ theo logic nguồn.
- `status="timeout"` và `reading_valid=false` ghi nhận lỗi thu thập ở thời điểm sau.
- Không tạo `temperature_c=0` để biểu diễn timeout.

Tên measurement, tag và field cần tuân theo schema của hệ thống. Nếu một trạng thái là sự kiện thay đổi, hãy lưu timestamp sự kiện và mã trạng thái; nếu là heartbeat định kỳ, hãy định nghĩa cadence để có thể phát hiện heartbeat bị mất.

### 11.1. Chọn một quy ước quality có thể kiểm tra

Có thể định nghĩa các trạng thái như:

| quality/status | Ý nghĩa |
|---|---|
| `valid` | Có phép đo và vượt qua kiểm tra chất lượng |
| `sensor_error` | Cảm biến báo lỗi |
| `out_of_range` | Giá trị nhận được nằm ngoài miền hợp lệ |
| `calibrating` | Thiết bị đang hiệu chuẩn |
| `not_reported` | Nguồn không cung cấp field ở chu kỳ này |
| `stale` | Dữ liệu mới nhất đã cũ hơn ngưỡng freshness |

Đây là quy ước ứng dụng, không phải enum tự động của InfluxDB. Ghi tài liệu cho từng trạng thái, xác định ai tạo trạng thái, thời điểm nào, và dashboard/alert xử lý ra sao.

## 12. Tránh sparse schema khi ingest

InfluxDB 3 Core khuyến nghị table có schema đồng nhất. Khi các nguồn ghi những tập tag/field khác nhau hoặc ghi các field ở timestamp khác nhau, nhiều hàng có thể có nhiều cột NULL. Đây là sparse schema.

Ví dụ một nguồn ghi:

```text
market_data,source=exchange_a,symbol=BTCUSD price=65000.0 1796630400000000000
```

Nguồn khác ghi:

```text
market_data,src=exchange_b,currency=USD,symbol=BTCUSD cost=64980.0,volume=1200.0 1796630400000000000
```

Kết quả có thể chứa các cột `source`, `src`, `currency`, `price`, `cost` và `volume`, trong đó mỗi nguồn chỉ điền một phần. Nếu hai nguồn có cấu trúc khác nhau về bản chất, cân nhắc tách table hoặc chuẩn hóa tên tag/field trước khi ghi.

### 12.1. Đồng bộ timestamp cho các field cùng một lần đo

Nếu temperature và humidity là một lần lấy mẫu, nên ghi cùng point với cùng timestamp:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8,humidity_pct=67.5 1796630700000000000
```

Nếu ghi hai field ở hai timestamp khác nhau, database phải biểu diễn hai point khác nhau. Trong SQL 3 Core, mỗi row có thể thiếu một trong hai cột và tạo NULL. Chỉ dùng timestamp riêng khi hai field thực sự được quan sát ở thời điểm khác nhau; không ép đồng bộ giả tạo.

### 12.2. Chuẩn hóa tên field và tag

Một nguồn ghi `temperature`, nguồn khác ghi `temp_c`, nguồn thứ ba ghi `temperature_c` sẽ tạo nhiều cột mang ý nghĩa gần nhau. Chuẩn hóa tên theo một schema chung giúp giảm NULL không cần thiết và đơn giản hóa query.

Không đưa giá trị đo vào tên field hoặc tag key. Dùng một field key ổn định và lưu giá trị đo ở field value.

## 13. Quy trình chẩn đoán khi dashboard có ô trống

Khi một biểu đồ có khoảng trống, không vội dùng fill. Hãy kiểm tra theo trình tự:

1. **Xác nhận lịch gửi:** thiết bị có phải gửi ở thời điểm đó không? Chu kỳ là 1 giây, 1 phút hay theo sự kiện?
2. **Kiểm tra point thô:** query tất cả field của device trong time range, không lọc field quá sớm.
3. **Kiểm tra field set:** point có tồn tại nhờ field khác nhưng thiếu field cần vẽ không?
4. **Kiểm tra SQL NULL:** nếu dùng SQL 3 Core, dùng `IS NULL` và `IS NOT NULL`.
5. **Kiểm tra schema:** `SHOW COLUMNS` xác nhận tên field, kiểu dữ liệu và `is_nullable`.
6. **Kiểm tra timestamp:** đơn vị precision, timezone, clock drift và thời điểm quan sát/nhận dữ liệu.
7. **Kiểm tra ingest:** Telegraf input có thu thập metric không, output có gửi thành công không, log có lỗi parse/write không?
8. **Kiểm tra filter:** tag value, measurement/table, field và time range có loại nhầm dữ liệu không?
9. **Kiểm tra retention:** dữ liệu có bị xóa khỏi bucket/database do retention policy không?
10. **Kiểm tra duplicate point:** nhiều write có cùng timestamp và tag set không; với Core, có dựa vào overwrite cùng field không?
11. **Chỉ sau khi xác định nguyên nhân mới chọn fill:** LOCF, interpolation, zero hoặc để trống phải có ý nghĩa nghiệp vụ rõ ràng.

### 13.1. Query chẩn đoán SQL 3 Core

Xem dữ liệu thô của một thiết bị:

```sql
SELECT
    time,
    temperature_c,
    humidity_pct
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time
```

Đếm số hàng và số field có giá trị:

```sql
SELECT
    COUNT(*) AS 'rows_seen',
    COUNT(temperature_c) AS 'temperature_present',
    COUNT(humidity_pct) AS 'humidity_present'
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= now() - INTERVAL '1 hour'
```

Tìm hàng có field nhiệt độ vắng mặt:

```sql
SELECT time, device_id, humidity_pct
FROM sensor_environment
WHERE device_id = 's01'
  AND temperature_c IS NULL
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time
```

Các query này trả lời ba câu hỏi khác nhau: có bao nhiêu hàng, có bao nhiêu giá trị field thực sự hiện diện, và những hàng nào có field thiếu.

## 14. Khác biệt quan trọng giữa các thế hệ InfluxDB

| Chủ đề | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Tên cấu trúc | Measurement | Measurement trong bucket | Table trong database |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Field vắng mặt | Không có field value ở point; query field không tự tạo row SQL NULL | Tương tự 1.x; Flux thường biểu diễn từng field trong table riêng | Cột trong hàng có thể là SQL NULL nếu point không cung cấp field đó |
| SQL NULL | Không có mô hình SQL table-native như Core | Flux/InfluxQL có semantics riêng, không tương đương SQL Core | Có NULL theo mô hình bảng và SQL |
| Duplicate point cùng identity | Field set hợp nhất; xung đột theo lần ghi mới | Field set hợp nhất; xung đột theo lần ghi mới | Field set hợp nhất; overwrite cùng field không xác định |
| Điền khoảng trống | InfluxQL `fill()` theo time grouping | Flux `fill()` thay null trong hàng hiện có; InfluxQL fill theo time grouping | SQL `date_bin_gapfill()` cùng `locf()`/`interpolate()` |

### 14.1. InfluxDB 1.x và 2.x: duplicate field behavior

Trong TSM versions, point có cùng measurement, tag set và timestamp được xem là duplicate. Khi field set khác nhau, field set hợp nhất; nếu cùng field bị ghi lại với giá trị khác, lần ghi mới thắng theo tài liệu TSM.

Điều này không có nghĩa bỏ field trong lần ghi sau sẽ xóa field cũ. Nó cũng không có nghĩa mọi field được ghi ở timestamp khác nhau sẽ tự ghép thành một row chung; timestamp khác nhau tạo point khác nhau.

### 14.2. InfluxDB 3 Core: không dựa vào overwrite cùng timestamp

Trong Core, field set của duplicate point được hợp nhất nhưng giá trị cuối cùng của cùng field có thể không xác định. Tránh dùng cùng timestamp/tag set để cập nhật trạng thái theo kiểu ghi đè. Dùng timestamp duy nhất cho mỗi thay đổi hoặc mô hình append-only được tài liệu hóa.

### 14.3. Không chuyển nguyên cách hiểu NULL giữa các query language

- InfluxQL truy vấn field theo các điểm có field; không phải bảng SQL với một hàng đầy đủ cột cho mọi point.
- Flux dùng stream of tables và field key; sau pivot có thể thấy ô NULL khi ghép các field có timestamp không đồng bộ.
- SQL 3 Core hiển thị tag/field thành cột; một point thiếu cột có thể tạo SQL NULL trên hàng.

Khi migrate dashboard hoặc query, phải kiểm tra output thực tế thay vì chỉ đổi endpoint hoặc đổi tên hàm.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Thay mọi NULL bằng 0 | Biến dữ liệu thiếu thành phép đo giả | Chỉ điền 0 nếu metric có quy ước nghiệp vụ rõ |
| Coi không có hàng là NULL | Không có row và row có cột NULL là hai tình huống khác nhau | Dùng lịch gửi/inventory và gapfill nếu cần tạo bucket |
| Coi field không gửi là đã gửi NULL | Line Protocol không có field value null; bỏ field khỏi field set | Phân tích field set và schema query |
| Dùng `field = NULL` | So sánh SQL với NULL không đúng | Dùng `IS NULL` |
| Dùng `fill()` để tạo time window trống trong Flux | Flux fill không tạo hàng cho window không có dữ liệu | Tạo window/gapfill riêng hoặc xử lý lịch kỳ vọng |
| Dùng LOCF cho mọi loại metric | Giá trị cũ có thể che giấu thiết bị ngừng gửi | Chỉ dùng khi trạng thái được xem là giữ nguyên hợp lệ |
| Nội suy event hoặc boolean | Tạo trạng thái/sự kiện không từng xảy ra | Giữ missing hoặc dùng quy tắc event riêng |
| Ghi hai field của một lần đo ở hai timestamp khác nhau | Tạo các point riêng và sparse rows | Đồng bộ timestamp nếu chúng cùng một lần lấy mẫu |
| Dựa vào overwrite cùng timestamp trong Core | Giá trị cùng field có thể không xác định | Append-only với timestamp duy nhất |
| Dùng field `version` để làm point unique | Field không thuộc point identity | Chọn timestamp/tag identity đúng thiết kế |
| Kết luận thiết bị offline từ một khoảng trống | Có thể do cadence, filter, retention hoặc ingest delay | Đối chiếu heartbeat, inventory và log ingest |
| Dùng sentinel -9999 cho lỗi cảm biến | Sentinel có thể bị aggregate như dữ liệu thật | Ghi quality/status riêng và giữ measurement thiếu |

## 16. Bài tập thực hành có lời giải

### Bài tập 1 — Phân biệt zero và missing field

Dữ liệu:

```text
sensor_environment,device_id=s01 temperature_c=0.0,humidity_pct=60.0 1796630400000000000
sensor_environment,device_id=s01 humidity_pct=61.0 1796630700000000000
```

**Câu hỏi:** Nhiệt độ ở point thứ nhất và thứ hai có ý nghĩa gì?

**Đáp án:**

- Point thứ nhất có `temperature_c=0.0`: đây là phép đo bằng không.
- Point thứ hai có point nhờ field humidity, nhưng không có `temperature_c`: field nhiệt độ vắng mặt. Trong SQL 3 Core, cột đó là NULL trên hàng tương ứng.

### Bài tập 2 — Phân biệt point trống và field NULL

Không có dòng Line Protocol nào cho `device_id=s01` tại 08:10. SQL query trả gì?

**Đáp án:** query dữ liệu thô không có hàng 08:10. Nếu có một point 08:10 chứa humidity nhưng không chứa temperature, query SQL 3 Core có hàng 08:10 và `temperature_c IS NULL`.

### Bài tập 3 — Viết query tìm field thiếu

**Yêu cầu:** tìm các hàng có humidity nhưng thiếu temperature.

**Lời giải:**

```sql
SELECT time, device_id, humidity_pct
FROM sensor_environment
WHERE humidity_pct IS NOT NULL
  AND temperature_c IS NULL
ORDER BY time
```

### Bài tập 4 — Đếm số hàng và số nhiệt độ thực

**Yêu cầu:** đếm số hàng và số giá trị temperature có mặt theo device.

**Lời giải:**

```sql
SELECT
    device_id,
    COUNT(*) AS 'all_rows',
    COUNT(temperature_c) AS 'temperature_values'
FROM sensor_environment
GROUP BY device_id
```

Giá trị 0 được tính trong `COUNT(temperature_c)` vì 0 không phải NULL.

### Bài tập 5 — Flux fill có tạo hàng khi không có point không?

**Đáp án:** không. `fill()` thay NULL trong các hàng hiện có. Nếu không có hàng trong một time window, Flux fill không tự tạo row cho window đó.

### Bài tập 6 — Chọn LOCF hay interpolate

Một dashboard nhiệt độ có khoảng trống 10 phút. Có nên tự động dùng LOCF?

**Đáp án:** chỉ khi nghiệp vụ chấp nhận giả định nhiệt độ giữ nguyên đến lần đo tiếp theo. Nếu cần biểu diễn xu hướng liên tục, interpolation có thể phù hợp nhưng phải đánh dấu là dữ liệu nội suy. Nếu mục tiêu là giám sát độ sẵn sàng của cảm biến, giữ khoảng trống để thể hiện mất dữ liệu có thể đúng hơn.

### Bài tập 7 — Duplicate point trong InfluxDB 3 Core

Hai lần ghi cùng table, tag set và timestamp, cùng field `status` nhưng lần lượt là `"active"` và `"inactive"`. Có thể chắc chắn giá trị sau cùng là `"inactive"` không?

**Đáp án:** không. Core không bảo đảm giá trị nào được giữ khi ghi trùng cùng field ở cùng point identity. Hãy dùng timestamp sự kiện duy nhất và mô hình append-only.

### Bài tập 8 — Phân biệt số mẫu thiếu và số point thiếu

Một thiết bị được kỳ vọng gửi 12 mẫu trong một giờ, query trả 10 hàng. Có thể kết luận thiếu 2 mẫu không?

**Đáp án:** chỉ khi cadence và time range được xác định chính xác, không có khoảng bảo trì/ngoại lệ, retention không xóa dữ liệu, timestamp đúng precision/timezone và filter không loại nhầm. Nếu chưa xác nhận các điều kiện này, chỉ kết luận query tìm thấy 10 hàng.

## 17. Checklist trước khi công bố dữ liệu

- [ ] Đã xác định metric có thể nhận giá trị 0 hợp lệ hay không.
- [ ] Đã phân biệt point không tồn tại với point thiếu một field.
- [ ] Đã kiểm tra field set và timestamp của các point liên quan.
- [ ] Không gửi chuỗi `"null"` hoặc sentinel thay cho giá trị thiếu.
- [ ] Đã dùng `IS NULL`/`IS NOT NULL` trong SQL 3 Core.
- [ ] Đã kiểm tra `SHOW COLUMNS` và `is_nullable`.
- [ ] Đã hiểu Flux field tables và tác động của pivot.
- [ ] Không dùng Flux `fill()` với kỳ vọng tạo time window rỗng.
- [ ] Chỉ dùng LOCF/interpolation khi giả định nghiệp vụ phù hợp.
- [ ] Đã phân biệt dữ liệu observed với dữ liệu query-generated/fill.
- [ ] Đã xác định cadence/lịch gửi trước khi tính missing point.
- [ ] Có heartbeat hoặc inventory nếu cần báo thiết bị không gửi dữ liệu.
- [ ] Field của cùng lần lấy mẫu dùng timestamp nhất quán khi phù hợp.
- [ ] Đã kiểm tra duplicate point và quy tắc overwrite của đúng phiên bản.
- [ ] Không dựa vào overwrite cùng field/time/tag trong InfluxDB 3 Core.
- [ ] Đã kiểm tra retention, timestamp precision, timezone và log ingest.
- [ ] Dashboard/API hiển thị riêng missing, invalid, stale và measured zero.

## 18. Kết luận

Không có point, field vắng mặt, SQL NULL và giá trị bằng không mô tả bốn trạng thái khác nhau. Không có point là không có hàng trong tập truy vấn; field vắng mặt nghĩa là point có thể tồn tại nhờ field khác nhưng không mang giá trị field đang quan tâm; SQL NULL là cách mô hình bảng biểu diễn cột không có giá trị trên một hàng; còn 0 là một giá trị số đã được ghi.

Cách biểu diễn phụ thuộc thế hệ InfluxDB và query language. InfluxDB 1.x/2.x TSM hợp nhất field set của duplicate point và query field không tự tạo hàng NULL; Flux dùng field tables, `exists` và `fill()`. InfluxDB 3 Core hiển thị tag/field thành cột SQL, trong đó field vắng mặt trên hàng có thể là NULL; `date_bin_gapfill()` cùng `locf()`/`interpolate()` có thể tạo kết quả cho bucket trống. Hãy giữ dữ liệu gốc trung thực, ghi rõ quality/status và chỉ điền khoảng trống khi giả định nghiệp vụ được xác nhận.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — *Line protocol reference*, cấu trúc point, field set, timestamp và duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
2. InfluxDB 3 Core — *Schema design recommendations*, sparse schema, NULL khi field/tag vắng mặt và schema đồng nhất: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
3. InfluxDB 3 Core — *Explore your schema with SQL*, `SHOW COLUMNS` và `is_nullable`: https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/
4. InfluxDB 3 Core — *Fill gaps in data*, `date_bin_gapfill()`, `interpolate()` và `locf()`: https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/
5. InfluxDB 3 Core — *SQL data types*, SQL/Arrow types và cột dữ liệu: https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/
6. InfluxDB OSS 2.x — *Line protocol*, point identity và duplicate field set: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
7. InfluxDB OSS 2.x — *Check if a value exists in Flux*, `exists` và null: https://docs.influxdata.com/influxdb/v2/query-data/flux/exists/
8. InfluxDB OSS 2.x — *Fill null values in data*, giới hạn `fill()` và usePrevious/value: https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/
9. InfluxDB OSS 1.x — *Frequently asked questions*, duplicate points và field-set merge: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
