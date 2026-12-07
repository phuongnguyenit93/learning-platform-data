# Kiểm tra dữ liệu trước, sau xóa và tác động tới dữ liệu tổng hợp

> **Chương:** Lưu giữ và xóa. **Phạm vi:** kiểm kê đúng phạm vi dữ liệu trước khi xóa, chọn thao tác phù hợp theo InfluxDB 1.x, 2.x hoặc 3 Core/Enterprise, xác minh dữ liệu sau xóa và xử lý các bản tổng hợp bị ảnh hưởng. Ví dụ dùng measurement/table **env_sensor**, tag **site**/**device_id**, field **temperature_c** và rollup **env_sensor_5m**.

Một lệnh xóa thành công chỉ cho biết server đã nhận hoặc thực hiện yêu cầu theo cơ chế của phiên bản. Nó chưa chứng minh dữ liệu mục tiêu đã biến mất hoàn toàn, và càng không chứng minh các số liệu tổng hợp đã được sửa. Muốn xóa có kiểm soát, cần lưu lại phạm vi và số liệu trước xóa, thực hiện đúng cú pháp của phiên bản, sau đó chạy lại truy vấn kiểm tra với cùng điều kiện thời gian và tag.

Điểm dễ bỏ sót nhất là dữ liệu tổng hợp thường được ghi vào measurement, bucket, table hoặc database khác. Xóa point trong nguồn không tự động xóa hay tính lại rollup đã được ghi trước đó. Nếu raw data bị xóa do sai số, yêu cầu tuân thủ hoặc thay đổi chính sách lưu giữ, phải xác định rõ các bản sao dẫn xuất nào cũng cần được cập nhật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định đúng database/bucket, measurement/table, tag, field và time range trước khi xóa.
2. Lưu lại số lượng mẫu, min/max timestamp và các giá trị kiểm tra trước xóa.
3. Dùng truy vấn đọc để mô phỏng phạm vi xóa trước khi chạy lệnh destructive.
4. Phân biệt **DELETE**, **DROP SERIES**, **DROP MEASUREMENT** và retention policy trong InfluxDB 1.x.
5. Dùng CLI hoặc **/api/v2/delete** trong InfluxDB 2.x, hiểu predicate và giới hạn field.
6. Phân biệt xóa table/database trong InfluxDB 3 Core với row-level deletion của Enterprise.
7. Hiểu xóa mềm, xóa cứng, xóa dữ liệu nhưng giữ schema và xóa từng row.
8. Hiểu vì sao lệnh xóa có thể bất đồng bộ hoặc dữ liệu vẫn chiếm dung lượng đĩa sau khi không còn query được.
9. Xác minh sau xóa bằng cùng time range, tag predicate và field đã dùng trước đó.
10. Đánh giá tác động lên continuous query, Flux Task, downsampling, rollup, cache và dashboard.
11. Tính lại aggregate từ dữ liệu nguồn còn lại, tránh để số liệu cũ tồn tại.
12. Thiết kế checklist có thể kiểm tra và truy vết cho thao tác xóa production.

## 2. Xóa dữ liệu và hết hạn retention là hai việc khác nhau

**Xóa chủ động** bắt đầu từ một yêu cầu cụ thể: loại bỏ point của một measurement, một nhóm tag hoặc một khoảng thời gian. **Retention** là chính sách tự động hết hạn dữ liệu theo tuổi của timestamp.

| Tiêu chí | Xóa chủ động | Retention |
|---|---|---|
| Ai khởi tạo | Người vận hành hoặc ứng dụng quản trị | Cấu hình database/bucket/retention policy |
| Phạm vi | Measurement, tag, time range, row hoặc table tùy phiên bản | Mọi dữ liệu vượt tuổi lưu giữ |
| Thời điểm | Khi gửi lệnh hoặc khi hệ thống xử lý yêu cầu | Theo chu kỳ enforcement của engine |
| Kiểm tra | So sánh trước/sau theo predicate đã chọn | Kiểm tra dữ liệu hết hạn và chu kỳ retention |
| Mục tiêu thường gặp | Sửa dữ liệu sai, xóa thiết bị, loại bỏ một khoảng dữ liệu | Kiểm soát tăng trưởng dữ liệu theo chính sách |

Không dùng lệnh xóa thủ công để thay thế retention nếu mục tiêu là quản lý vòng đời dài hạn. Ngược lại, rút ngắn retention không phải cách phù hợp để loại một tag hoặc một vài điểm sai mà vẫn giữ dữ liệu hợp lệ khác.

## 3. Quy trình kiểm tra trước và sau xóa

Dùng cùng một quy trình cho mọi thế hệ:

```text
1. Xác định đúng instance và phiên bản
2. Xác định database/bucket và measurement/table
3. Chốt time range, timezone và tag predicate
4. Chạy truy vấn preview, lưu count/min/max và mẫu đại diện
5. Kiểm tra backup/snapshot và các rollup phụ thuộc
6. Thực hiện thao tác xóa đúng phiên bản
7. Chờ thao tác hoàn tất theo cơ chế engine
8. Chạy lại truy vấn kiểm tra với cùng điều kiện
9. Kiểm tra rollup, cache và dashboard
10. Ghi nhận kết quả, người thực hiện và thời điểm
```

### 3.1 Xác định phạm vi chính xác

Trước khi chạy lệnh, ghi lại tối thiểu:

| Thuộc tính | Ví dụ |
|---|---|
| Instance/edition | InfluxDB OSS 2.10 |
| Database/bucket | telemetry |
| Measurement/table | env_sensor |
| Tag predicate | site = hcm, device_id = s-01 |
| Field cần kiểm tra | temperature_c |
| Start | 2026-12-07T10:00:00Z |
| Stop | 2026-12-07T11:00:00Z |
| Time convention | UTC, start inclusive, stop exclusive |
| Rollup phụ thuộc | env_sensor_5m |
| Lý do xóa | Loại dữ liệu thử nghiệm sai |

Không dùng thời gian địa phương không kèm timezone. Chuyển mốc sang UTC và ghi rõ cận trên có được bao gồm hay không. Với API InfluxDB 2.x và row delete của InfluxDB 3 Enterprise, phạm vi được định nghĩa theo start/min-time bao gồm và stop/max-time loại trừ.

### 3.2 Lưu baseline trước xóa

Baseline là số liệu để so sánh sau thao tác. Tùy câu hỏi, lưu:

- Số giá trị của field đại diện.
- Timestamp nhỏ nhất/lớn nhất trong phạm vi.
- Tag group bị tác động.
- Một số hàng mẫu để xác nhận đúng thiết bị/khoảng thời gian.
- Số liệu rollup tương ứng.
- Thời điểm truy vấn và phiên bản hệ thống.

Nếu một point chứa nhiều field, **COUNT(temperature_c)** đếm các giá trị nhiệt độ không NULL, không nhất thiết là số point tổng thể. Hãy dùng cùng một field ổn định ở cả hai lần kiểm tra; nếu cần xác minh từng field, ghi baseline riêng cho từng field.

### 3.3 Preview bằng truy vấn đọc

Truy vấn preview phải dùng đúng database, measurement/table, tag predicate và time range dự định xóa. Không lấy một truy vấn tổng quan rộng rồi suy ra phạm vi xóa từ đó.

Với dữ liệu quan trọng, xuất hoặc snapshot bản sao theo quy trình backup đang dùng và xác minh khả năng restore. Một bản backup chưa từng thử khôi phục không đủ để chứng minh có thể phục hồi sau khi xóa nhầm.

## 4. Kiểm tra trước xóa trong InfluxDB 1.x

InfluxDB 1.x sử dụng InfluxQL. Ví dụ kiểm tra nhiệt độ của một thiết bị tại site HCM trong một giờ:

```sql
SELECT
  COUNT("temperature_c") AS sample_count,
  MIN("temperature_c") AS min_temperature_c,
  MAX("temperature_c") AS max_temperature_c
FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z';
```

Đọc một số point để xác nhận tag và timestamp:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z'
ORDER BY time
LIMIT 20;
```

Lưu kết quả trước khi xóa. InfluxQL DELETE trả kết quả rỗng khi thành công, không cung cấp bảng đối chiếu từng point bị xóa; vì vậy truy vấn baseline và kiểm tra sau xóa rất quan trọng.

## 5. Kiểm tra trước xóa trong InfluxDB 2.x

InfluxDB OSS 2.x dùng bucket, organization và Flux. Ví dụ đếm mẫu nhiệt độ:

```flux
from(bucket: "telemetry")
  |> range(
    start: 2026-12-07T10:00:00Z,
    stop: 2026-12-07T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm" and
    r.device_id == "s-01"
  )
  |> count()
```

Trong Flux, **range()** dùng cận start bao gồm và stop loại trừ. Bộ lọc **_field** giúp baseline đếm đúng field được dùng để kiểm tra.

Đọc một số hàng đại diện:

```flux
from(bucket: "telemetry")
  |> range(
    start: 2026-12-07T10:00:00Z,
    stop: 2026-12-07T11:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm" and
    r.device_id == "s-01"
  )
  |> sort(columns: ["_time"])
  |> limit(n: 20)
```

Nếu query đang dùng một field khác, thay **_field** cho đúng và lưu baseline riêng. Không cộng số đếm của nhiều field rồi gọi đó là số point nếu một point có thể chứa nhiều field.

## 6. Kiểm tra trước xóa trong InfluxDB 3 SQL

InfluxDB 3 dùng database và table; truy vấn SQL có thể gom theo tag:

```sql
SELECT
  site,
  device_id,
  COUNT(temperature_c) AS sample_count,
  MIN(time) AS first_sample,
  MAX(time) AS last_sample,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
  AND site = 'hcm'
  AND device_id = 's-01'
GROUP BY site, device_id;
```

Để xem mẫu:

```sql
SELECT time, site, device_id, temperature_c, humidity_pct
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T11:00:00Z'
  AND site = 'hcm'
  AND device_id = 's-01'
ORDER BY time
LIMIT 20;
```

Chọn đúng database bằng **--database** trong CLI hoặc **db** trong HTTP Query API. Trong InfluxDB 3, tên table giống measurement; đừng nhầm database với table. Nếu dùng SQL trên Enterprise, quyền đọc dữ liệu và quyền xóa là hai quyền khác nhau.

## 7. InfluxDB 1.x: DELETE, DROP SERIES và DROP MEASUREMENT

Ba lệnh có phạm vi khác nhau:

| Lệnh | Tác dụng | Điểm cần nhớ |
|---|---|---|
| **DELETE** | Xóa point theo measurement và/hoặc điều kiện tag/time | Không xóa series khỏi index |
| **DROP SERIES** | Xóa point thuộc series và loại series khỏi index | Phạm vi theo measurement/tag series |
| **DROP MEASUREMENT** | Xóa toàn bộ dữ liệu và series của measurement | Phạm vi rộng, không chỉ một time range |

### 7.1 DELETE theo tag và time

Ví dụ xóa dữ liệu một thiết bị trong khoảng một giờ:

```sql
DELETE FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= '2026-12-07T10:00:00Z'
  AND time <  '2026-12-07T11:00:00Z';
```

**DELETE** của InfluxQL không hỗ trợ field trong **WHERE**. Không thể dùng **temperature_c > 30** làm điều kiện xóa trực tiếp. Nếu cần loại một số point dựa trên field, phải xác định timestamp/tag tương ứng bằng truy vấn đọc rồi thiết kế thao tác xóa theo điều kiện được hỗ trợ; không thay điều kiện field bằng một predicate rộng hơn mà chưa preview.

### 7.2 DELETE khác DROP SERIES

```sql
DELETE FROM "env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01';
```

Lệnh trên xóa point của series khớp điều kiện nhưng không xóa series khỏi index. **DROP SERIES** xóa point và loại series khỏi index. Nếu mục tiêu chỉ là loại các điểm trong một khoảng thời gian, ưu tiên DELETE với time predicate rõ ràng.

### 7.3 DROP MEASUREMENT và DROP DATABASE

```sql
DROP MEASUREMENT "env_sensor";
```

Lệnh này xóa toàn bộ dữ liệu và series của measurement. **DROP DATABASE** xóa dữ liệu, measurement, series, continuous query và retention policy của database. Đây không phải cách xóa một khoảng dữ liệu nhỏ.

Một thao tác DROP có thể trả kết quả rỗng ngay cả khi tên object không tồn tại theo một số trường hợp. Vì vậy, xác minh object và baseline trước, rồi kiểm tra catalog/measurement sau thao tác.

## 8. InfluxDB 2.x: delete bằng CLI và HTTP API

### 8.1 Dùng influx delete

InfluxDB 2.x hỗ trợ xóa trong một bucket theo time range và predicate trên measurement/tag:

```bash
influx delete \
  --bucket telemetry \
  --start '2026-12-07T10:00:00Z' \
  --stop '2026-12-07T11:00:00Z' \
  --predicate '_measurement="env_sensor" AND site="hcm" AND device_id="s-01"'
```

Nếu bỏ **--predicate**, lệnh xóa toàn bộ dữ liệu trong bucket thuộc time range. Không chạy khi mục tiêu chỉ là một measurement hoặc thiết bị.

### 8.2 Dùng /api/v2/delete

Ví dụ HTTP API:

```bash
curl --request POST 'http://localhost:8086/api/v2/delete?org=example-org&bucket=telemetry' \
  --header 'Authorization: Token YOUR_API_TOKEN' \
  --header 'Content-Type: application/json' \
  --data '{
    "start": "2026-12-07T10:00:00Z",
    "stop": "2026-12-07T11:00:00Z",
    "predicate": "_measurement=\"env_sensor\" AND site=\"hcm\" AND device_id=\"s-01\""
  }'
```

**start** bao gồm, **stop** loại trừ. API cho phép giới hạn theo measurement và tag; InfluxDB 2.10 không hỗ trợ xóa theo field. Token cần quyền ghi/xóa phù hợp trên bucket.

### 8.3 Khi nào lệnh trả thành công nhưng đĩa chưa giảm?

Trong InfluxDB OSS 2.x, sau khi yêu cầu xóa hoàn tất, dữ liệu không còn query được nhưng file trên đĩa có thể vẫn tồn tại cho tới khi compaction xử lý. Trong InfluxDB Cloud (TSM), yêu cầu được xếp hàng và xử lý bất đồng bộ; phản hồi 2xx xác nhận đã nhận/xếp hàng, không đảm bảo dữ liệu đã biến mất ngay khỏi mọi query.

Vì vậy, tách hai câu hỏi:

- **Logical verification:** dữ liệu có còn xuất hiện trong query không?
- **Physical reclamation:** dung lượng đĩa đã được compaction thu hồi chưa?

Không dùng dung lượng đĩa làm phép xác minh duy nhất cho kết quả xóa.

## 9. InfluxDB 3 Core: xóa table hoặc database

InfluxDB 3 Core hiện hỗ trợ xóa ở cấp table/database; không có row-level delete chọn lọc như Enterprise. Nếu chỉ cần xóa một nhóm point theo tag và time, không được giả định có thể dùng InfluxQL DELETE hoặc **/api/v2/delete** như trong TSM để có cùng hành vi trên mọi bản Core. Chọn đúng API và edition đang chạy.

### 9.1 Xóa table mềm

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  env_sensor
```

Mặc định, Core soft-delete table: table được lên lịch xóa và không còn truy vấn được. Hard delete có thể được lên lịch bằng timestamp hoặc thực hiện ngay bằng **--hard-delete now**.

Không dùng một kết quả **SHOW TABLES** đơn lẻ để kết luận hard delete đã hoàn tất. Với database, API liệt kê hỗ trợ tham số **show_deleted** để bao gồm database soft-deleted; kiểm tra lifecycle và thời điểm hard delete theo API/CLI của đúng bản cài.

### 9.2 Xóa cứng table

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$ADMIN_TOKEN" \
  --hard-delete now \
  env_sensor
```

**--hard-delete now** yêu cầu xóa vĩnh viễn ngay. Có thể lên lịch hard delete bằng timestamp ISO 8601. Xóa table không thể hoàn tác; chỉ dùng sau khi đã kiểm tra phạm vi và backup.

### 9.3 Xóa database

Database API hỗ trợ soft delete và lịch hard delete. API cũng có tham số **data_only** để xóa dữ liệu trong database nhưng giữ schema và resource; **remove_tables** kết hợp với **data_only=true** có thể xóa table resource trong khi giữ resource cấp database. Kiểm tra tài liệu API và phiên bản đang chạy trước khi dùng các tùy chọn này.

Soft delete làm database không còn truy vấn được. Hard delete vĩnh viễn xóa dữ liệu và không thể khôi phục bằng một truy vấn thông thường.

## 10. InfluxDB 3 Enterprise: row-level deletion

Row-level deletion là tính năng Enterprise, yêu cầu upgraded storage engine. Với cluster mới từ Enterprise 3.11+, engine nâng cấp là mặc định; cluster bắt đầu ở 3.10 hoặc cũ hơn cần chạy quy trình upgrade storage engine trước khi dùng.

### 10.1 Phạm vi time và tag predicate

Một row-delete request bắt buộc có time scope:

- **--min-time**: cận đầu bao gồm.
- **--max-time**: cận cuối loại trừ.
- **--all-time**: toàn bộ thời gian.

Tag predicate chỉ hỗ trợ so sánh tag bằng equality và kết hợp điều kiện bằng **AND**. **OR**, **NOT**, **IN** và điều kiện trên field không được hỗ trợ.

Ví dụ logic phạm vi cần xóa:

```text
database = telemetry
table = env_sensor
time in [2026-12-07T10:00:00Z, 2026-12-07T11:00:00Z)
site = "hcm"
device_id = "s-01"
```

Permission cần có là **db:<DATABASE_NAME>:delete**; xóa trong database **_internal** cần admin token.

### 10.2 Xóa bất đồng bộ

Khi chạy **influxdb3 delete rows**, server ghi nhận delete request và lưu request vào object storage. Compactor áp dụng yêu cầu khi rewrite các run set bị ảnh hưởng. Mặc định, delete có thể chưa được áp dụng trong tối đa 24 giờ; **--row-delete-min-age** điều chỉnh khoảng trì hoãn này.

Do đó, việc command trả thành công không có nghĩa query ngay sau đó phải trả zero row. Theo dõi trạng thái bằng:

```sql
SELECT *
FROM system.row_deletes;
```

Có thể dùng API **GET /api/v3/row_delete_requests** để xem request. Enterprise giới hạn tối đa 1.000 request đang chờ trên cluster. Có thể hủy request còn pending bằng **influxdb3 cancel row-delete** trước khi compactor áp dụng.

### 10.3 Giới hạn cần biết

Tài liệu hiện hành nêu một số vấn đề cần kiểm tra sau delete:

- Row trong ingest tail chưa compaction có thể vẫn xuất hiện dù request báo **completed**.
- Nếu thấy row đáng lẽ đã xóa, chờ dữ liệu bị ảnh hưởng được compact rồi gửi lại delete request và xác minh count.
- Query **system.row_deletes** sau lệnh **--all-time** không có tag predicate có thể trả HTTP 500; dùng **GET /api/v3/row_delete_requests** để theo dõi trong trường hợp đó.

Đừng đánh dấu xóa hoàn tất chỉ dựa trên trạng thái request; phải chạy truy vấn xác minh dữ liệu.

## 11. Retention trong InfluxDB 1.x và 2.x

### 11.1 Retention policy của InfluxDB 1.x

InfluxDB 1.x thực thi retention policy theo shard group. Mặc định, retention enforcement kiểm tra khoảng 30 phút một lần và xóa cả shard group khi vùng thời gian của shard group đã hết hạn. Nó không cắt một shard group thành các point riêng lẻ.

Ví dụ một retention policy có **DURATION 3d** và shard group duration **1d** có thể giữ một phần dữ liệu lâu hơn đúng ba ngày, vì shard group chỉ bị xóa khi toàn bộ khoảng thời gian của nó vượt retention. Thay đổi **DURATION** ngắn hơn shard group duration hiện tại cũng không làm shard đang mở bị chia nhỏ.

### 11.2 Bucket retention của InfluxDB 2.x

InfluxDB 2.x dùng retention period của bucket. OSS mặc định chạy retention enforcement mỗi 30 phút và xóa shard group, không xóa từng point. Chỉ shard đã cold mới bị xóa; dữ liệu backfill vào shard quá hạn có thể còn trên đĩa cho tới khi shard trở lại cold và retention service xử lý.

Thời gian dữ liệu thực sự biến mất có thể nằm trong khoảng retention period cộng thêm shard group duration và chu kỳ enforcement. Trong OSS 2.x, point vẫn query được cho tới khi retention service xóa shard group; trong Cloud TSM, point quá hạn có thể bị tombstone và lọc khỏi query trước khi compaction thu hồi dung lượng.

### 11.3 Không nhầm retention bằng 0 giữa các thế hệ

Trong InfluxDB 1.x/2.x, retention vô hạn được biểu diễn bằng **INF** hoặc bucket retention **0** tùy API. Trong InfluxDB 3, dùng **none** cho retention vô hạn. Riêng InfluxDB 3, **0d**/**0h** có nghĩa dữ liệu hết hạn ngay ở query time, không mang ý nghĩa vô hạn như các thế hệ TSM cũ.

## 12. Retention trong InfluxDB 3 Core và Enterprise

### 12.1 InfluxDB 3 Core

Core chỉ hỗ trợ database-level retention. Retention được đặt khi tạo database và không thể thay đổi sau khi tạo; muốn đổi cần tạo database mới và migrate dữ liệu. Core không hỗ trợ table-level retention.

Điểm quan trọng là Core áp dụng retention ở query time: point quá hạn bị lọc khỏi kết quả query ngay cả khi dữ liệu vật lý vẫn còn trong storage cho tới khi retention enforcement service xóa hoàn toàn. Vì thế, query không thấy dữ liệu chưa chắc dung lượng đã được thu hồi.

### 12.2 InfluxDB 3 Enterprise

Enterprise hỗ trợ database-level và table-level retention:

- Database retention là mặc định cho các table.
- Table retention ghi đè database retention đối với table đó.
- Database retention có thể cập nhật sau khi tạo.
- Table retention chỉ đặt khi tạo table; hiện không hỗ trợ cập nhật sau tạo.

Retention enforcement lọc point quá hạn ở query time, sau đó xóa file chỉ chứa dữ liệu hết hạn hoặc compact/rewrite file hỗn hợp để loại phần đã hết hạn. Thời điểm thu hồi vật lý phụ thuộc lịch retention service và compaction.

### 12.3 Kiểm tra trước khi thay đổi retention

Trước khi giảm retention:

1. Liệt kê database/bucket và retention hiện tại.
2. Kiểm tra shard group duration ở InfluxDB 1.x/2.x.
3. Xác định raw data nào còn cần để tính lại rollup.
4. Kiểm tra rollup có retention riêng và có cần giữ lâu hơn raw hay không.
5. Xác định khoảng thời gian dữ liệu sẽ hết hạn sau khi áp dụng cấu hình mới.
6. Chạy truy vấn baseline cho vùng dữ liệu sắp hết hạn.
7. Ghi lại thời điểm thay đổi và kết quả kiểm tra sau enforcement.

Không giảm retention của raw data trước khi chắc chắn không còn job downsample/backfill cần đọc khoảng dữ liệu đó.

## 13. Vì sao xóa raw data không tự sửa aggregate?

Downsample/rollup là dữ liệu được ghi riêng. Continuous Query trong InfluxDB 1.x, Flux Task trong InfluxDB 2.x hoặc job downsample trong InfluxDB 3 có thể ghi kết quả sang measurement, bucket hoặc table khác. Việc xóa raw point không tự phát ra một thao tác cascade delete trên những đích đó.

Giả sử cửa sổ 5 phút của **hcm/s-01** có sáu mẫu:

| Giá trị nhiệt độ | Vai trò |
|---|---|
| 28.0 | Mẫu hợp lệ |
| 28.2 | Mẫu hợp lệ |
| 28.4 | Mẫu hợp lệ |
| 28.6 | Mẫu hợp lệ |
| 29.3 | Mẫu hợp lệ |
| 31.0 | Mẫu bị xác định là dữ liệu thử nghiệm sai |

Trước khi xóa, tổng là 173.5, số mẫu là 6 và trung bình là 28.9167°C. Nếu xóa mẫu 31.0, dữ liệu nguồn còn:

```text
new_sum   = 173.5 - 31.0 = 142.5
new_count = 6 - 1 = 5
new_mean  = 142.5 / 5 = 28.5 °C
```

Nếu rollup **env_sensor_5m** vẫn giữ trung bình 28.9167°C, dashboard đọc rollup tiếp tục hiển thị số liệu cũ dù raw data đã đúng. Cần xử lý cả bản aggregate.

## 14. Quy trình sửa rollup sau khi xóa raw data

### 14.1 Xác định tất cả đích dẫn xuất

Lập danh sách các thành phần đọc hoặc lưu dữ liệu từ raw source:

- Measurement/table rollup 1 phút, 5 phút, 1 giờ.
- Bucket/database tổng hợp riêng.
- Continuous Query hoặc Flux Task.
- Downsampler/Processing Engine trigger.
- Last Value Cache, Distinct Value Cache hoặc cache ở ứng dụng.
- Dashboard, alert, API và file export có lưu kết quả.

Không mặc định chỉ có một bảng tổng hợp. Một nguồn raw có thể cấp dữ liệu cho nhiều mức rollup và nhiều hệ thống downstream.

### 14.2 Xóa hoặc đánh dấu aggregate cũ trong đúng phạm vi

Phạm vi rollup thường dùng timestamp đầu cửa sổ, không phải timestamp của point raw. Ví dụ raw point nằm trong **[10:00, 10:05)**, nhưng row rollup được ghi tại **10:00**. Khi xóa/cập nhật rollup, dùng time range tương ứng với timestamp bucket của rollup và giữ đúng tag dimensions.

Nếu tính lại không tạo ra hàng mới vì cửa sổ không còn mẫu, phải xóa row rollup cũ một cách tường minh; chỉ chạy lại aggregate có thể không ghi gì và để row cũ tồn tại.

### 14.3 Tính lại từ raw data còn lại

Đọc lại toàn bộ raw points còn hợp lệ trong bucket bị ảnh hưởng, dùng cùng:

- Window interval và origin.
- Tag dimensions.
- Field và aggregate function.
- Null policy và điều kiện lọc.
- Timestamp đại diện cho bucket.

Nếu rollup nhiều cấp, giữ **sum** và **count** để tính trung bình có trọng số. Không lấy AVG của AVG khi số mẫu mỗi nhóm khác nhau.

### 14.4 Ghi lại và kiểm tra downstream

Sau khi ghi aggregate mới:

1. Truy vấn trực tiếp rollup table/bucket.
2. So sánh count, sum, min, max và avg với raw data.
3. Kiểm tra dashboard và alert đọc đúng destination.
4. Làm mới hoặc vô hiệu hóa cache nếu ứng dụng sử dụng cache riêng.
5. Ghi nhận phiên bản công thức và thời điểm tính lại.

Không coi một truy vấn raw đúng là bằng chứng dashboard đã đúng; dashboard có thể đang đọc rollup hoặc cache khác.

## 15. Tác động tới aggregate theo từng thế hệ

| Thế hệ | Xóa raw | Cách xử lý rollup |
|---|---|---|
| InfluxDB 1.x | InfluxQL DELETE hoặc retention policy | Xóa bucket rollup tương ứng bằng DELETE, sau đó tính lại và ghi lại từ raw còn lại |
| InfluxDB 2.x OSS | **/api/v2/delete** hoặc bucket retention | Xóa output trong bucket rollup bằng delete API, chạy lại Flux Task với range bị ảnh hưởng |
| InfluxDB 3 Core | Xóa table/database; không có row-level delete chọn lọc | Nếu cần sửa một phần, tạo/rebuild table rollup rồi chuyển consumer; nếu xóa toàn table thì xóa table đích |
| InfluxDB 3 Enterprise | Row-level delete hoặc retention | Gửi delete cho raw và derived table theo phạm vi riêng, chờ compactor áp dụng, rồi tính lại aggregate |

Trong InfluxDB 1.x/2.x, ghi lại cùng point key có thể cập nhật field tương ứng, nhưng nếu lần tính lại không sinh ra row thì row cũ vẫn có thể còn. Vì vậy, xóa rõ row rollup cũ trong khoảng bị ảnh hưởng trước khi ghi lại là cách dễ kiểm soát hơn.

Trong InfluxDB 3 Core, không thể dùng row-delete command của Enterprise. Nếu chỉ một số bucket rollup cần sửa, cân nhắc dựng table đích mới, tính lại đầy đủ các bucket cần giữ, xác minh rồi chuyển dashboard/API sang table mới. Cách này tránh phải xóa cả table rollup đang phục vụ production giữa chừng.

Trong Enterprise, delete trên raw và delete trên rollup là hai request riêng. Chờ từng request hoàn tất và xác minh riêng; compactor không tự suy luận rằng aggregate của table khác cũng phải thay đổi.

## 16. Ví dụ thực hành xuyên suốt

**Bối cảnh:** database/bucket **telemetry**, raw **env_sensor**, rollup **env_sensor_5m**. Cần loại một mẫu nhiệt độ thử nghiệm sai của thiết bị **s-01** tại site **hcm** trong cửa sổ 10:00–10:05 UTC.

### Bước 1 — Preview raw source

InfluxDB 3 SQL:

```sql
SELECT
  COUNT(temperature_c) AS sample_count,
  SUM(temperature_c) AS sum_temperature_c,
  AVG(temperature_c) AS avg_temperature_c,
  MIN(temperature_c) AS min_temperature_c,
  MAX(temperature_c) AS max_temperature_c
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

Lưu kết quả và xem các hàng đại diện để xác nhận điểm 31.0°C nằm đúng phạm vi dự định.

### Bước 2 — Preview rollup

```sql
SELECT
  time,
  site,
  device_id,
  avg_temperature_c,
  sample_count
FROM env_sensor_5m
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

Xác nhận rollup có bucket tương ứng và lưu giá trị hiện tại. Không giả định timestamp của rollup luôn bằng event time của point; kiểm tra cách job downsample ghi timestamp bucket.

### Bước 3 — Xóa raw bằng công cụ đúng edition

- InfluxDB 1.x: dùng InfluxQL **DELETE FROM** với tag và time predicate.
- InfluxDB 2.x: dùng **influx delete** hoặc **POST /api/v2/delete** với **_measurement** và tag predicate.
- InfluxDB 3 Enterprise: dùng **influxdb3 delete rows** với database, table, min/max time và tag predicate; chờ compactor.
- InfluxDB 3 Core: không thể xóa một row riêng lẻ; cần đánh giá lại phạm vi và phương án table/database phù hợp.

Không dùng ví dụ lệnh của một phiên bản trên phiên bản khác chỉ vì cùng có API tương thích v1/v2.

### Bước 4 — Xác minh raw sau xóa

Chạy lại đúng truy vấn baseline ở bước 1. Với InfluxDB 3 Enterprise, kiểm tra trạng thái row-delete request và chờ compactor; nếu request **completed** nhưng row còn trong ingest tail, chờ dữ liệu compact rồi xác minh lại và xử lý theo known issue của phiên bản.

### Bước 5 — Sửa rollup

Xóa row rollup cũ cho bucket 10:00–10:05 và **hcm/s-01** bằng cơ chế phù hợp phiên bản. Tính lại từ raw còn lại. Với ví dụ trên, kết quả mới phải có 5 mẫu và trung bình 28.5°C.

### Bước 6 — Kiểm tra dashboard

Truy vấn trực tiếp **env_sensor_5m**, rồi mở dashboard hoặc chạy query tương đương mà dashboard sử dụng. Nếu raw và rollup đúng nhưng dashboard sai, kiểm tra cache, query time range, timezone và nguồn dữ liệu mà panel đang đọc.

## 17. Những lỗi thường gặp khi xác minh xóa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| DELETE trả thành công nhưng query vẫn có point | Sai time bounds/tag, hoặc cơ chế xóa bất đồng bộ | Chạy lại preview, kiểm tra trạng thái delete/retention |
| Count sau xóa không bằng 0 | Chỉ xóa một field/tag group, hoặc dùng sai measurement | Đối chiếu đúng predicate và field baseline |
| Dung lượng đĩa không giảm | Tombstone, retention enforcement hoặc compaction chưa hoàn tất | Phân biệt query visibility với physical reclamation |
| InfluxDB 1.x vẫn thấy series sau DELETE | DELETE không xóa series khỏi index | Dùng DROP SERIES nếu thực sự cần xóa series index |
| InfluxDB 2.x predicate không xóa theo nhiệt độ | Delete API không hỗ trợ field predicate | Chọn theo time/measurement/tag; xác định phạm vi từ truy vấn đọc |
| InfluxDB 3 Core không có lệnh delete row | Row-level delete là tính năng Enterprise | Dùng table/database lifecycle hoặc chọn Enterprise |
| Enterprise báo completed nhưng vẫn thấy row | Ingest tail chưa compaction hoặc ghost-row issue | Chờ compaction, chạy lại delete nếu cần, kiểm tra count |
| Raw đã xóa nhưng dashboard còn số cũ | Rollup/cache là dữ liệu riêng | Xóa hoặc tính lại từng đích dẫn xuất |
| Rollup vẫn có row dù raw không còn mẫu | Job recompute không phát row cho bucket rỗng | Xóa row rollup cũ tường minh |
| Retention giảm nhưng dữ liệu chưa biến mất khỏi đĩa | Shard group/compaction hoặc retention service chưa chạy | Kiểm tra shard duration và lịch enforcement |
| Retention Core không cập nhật được | Retention immutable sau khi tạo database | Tạo database mới và migrate theo tài liệu Core |
| **SHOW TABLES** còn tên table lạ sau soft delete Core | Entry đã đổi tên và chờ hard delete | Kiểm tra hậu tố deleted timestamp và lịch hard delete |

## 18. Bài tập tự kiểm tra

### Bài A — Preview trước xóa

Yêu cầu: đếm số giá trị **temperature_c** của **hcm/s-01** trong khoảng **[10:00, 10:05)** của InfluxDB 3.

**Đáp án:**

```sql
SELECT COUNT(temperature_c) AS sample_count
FROM env_sensor
WHERE time >= TIMESTAMP '2026-12-07T10:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:05:00Z'
  AND site = 'hcm'
  AND device_id = 's-01';
```

### Bài B — InfluxQL DELETE

Một người vận hành muốn xóa các điểm **env_sensor** của site HCM trong một giờ. Có thể dùng **temperature_c > 30** trực tiếp trong điều kiện DELETE không?

**Đáp án:** Không. InfluxQL DELETE không hỗ trợ field trong WHERE. Cần xác định phạm vi bằng truy vấn đọc và dùng điều kiện tag/time được hỗ trợ.

### Bài C — InfluxDB 2.x delete API

Nếu bỏ **predicate** trong **/api/v2/delete**, phạm vi xóa là gì?

**Đáp án:** Tất cả dữ liệu trong bucket thuộc time range start/stop. Luôn thêm predicate khi chỉ muốn xóa một measurement hoặc tag group.

### Bài D — InfluxDB 3 Core

Core có thể xóa một row theo tag và time như Enterprise không?

**Đáp án:** Không. Core hỗ trợ xóa table/database; row-level delete là tính năng Enterprise với upgraded storage engine.

### Bài E — Row-delete Enterprise

Một request Enterprise đã trả thành công nhưng query vẫn thấy row. Có thể kết luận lệnh thất bại không?

**Đáp án:** Chưa. Row delete bất đồng bộ và chỉ được compactor áp dụng khi rewrite run set. Kiểm tra trạng thái request, chờ compaction rồi chạy lại query; xử lý ghost rows theo hướng dẫn của phiên bản.

### Bài F — Rollup còn số cũ

Raw count giảm từ 6 xuống 5 nhưng rollup vẫn giữ trung bình cũ. Vì sao?

**Đáp án:** Rollup là dữ liệu được ghi riêng; xóa raw không cascade sang rollup. Cần xóa hoặc tính lại bucket rollup từ raw còn lại.

### Bài G — Retention 3 Core

Trong InfluxDB 3 Core, muốn thay retention database đã tạo từ 30 ngày thành 7 ngày thì làm thế nào?

**Đáp án:** Core không cho thay retention sau khi tạo database. Cần tạo database mới với retention mong muốn rồi migrate dữ liệu.

## 19. Checklist trước khi đóng một yêu cầu xóa

- [ ] Đã xác nhận đúng edition và version của InfluxDB.
- [ ] Đã ghi rõ database/bucket, measurement/table và tag predicate.
- [ ] Đã chuẩn hóa start/stop theo UTC và xác định cận bao gồm/loại trừ.
- [ ] Đã preview bằng truy vấn đọc cùng phạm vi dự định xóa.
- [ ] Đã lưu count, min/max timestamp, tag group và mẫu đại diện.
- [ ] Đã kiểm tra backup/snapshot và khả năng phục hồi.
- [ ] Đã kiểm tra retention policy, shard group duration và lịch enforcement.
- [ ] Đã xác định rollup, task, continuous query, cache và downstream phụ thuộc.
- [ ] Đã dùng đúng cơ chế DELETE/DROP/API theo thế hệ.
- [ ] Không dùng field predicate ở InfluxQL DELETE hoặc InfluxDB 2.x delete API.
- [ ] Không dùng row-delete Enterprise trên Core.
- [ ] Với Enterprise, đã kiểm tra upgraded storage engine và permission delete.
- [ ] Đã chờ xử lý bất đồng bộ/compaction nếu phiên bản yêu cầu.
- [ ] Đã chạy lại đúng truy vấn baseline sau xóa.
- [ ] Đã kiểm tra rollup và tính lại hoặc xóa row aggregate cũ.
- [ ] Đã kiểm tra dashboard/API/cache và ghi lại kết quả cuối.

## 20. Kết luận

Kiểm tra dữ liệu trước và sau xóa là một phần của chính thao tác xóa, không phải bước phụ. Trước khi xóa, phải chốt đúng database, measurement/table, tag và time range; lưu count, timestamp và mẫu đại diện. Sau khi xóa, chạy lại cùng truy vấn và chờ cơ chế retention, compaction hoặc row-delete hoàn tất theo phiên bản.

InfluxDB 1.x dùng InfluxQL DELETE/DROP và retention theo shard group; InfluxDB 2.x dùng **/api/v2/delete** với time range cùng measurement/tag predicate; InfluxDB 3 Core xóa table/database và áp dụng database retention ở query time; InfluxDB 3 Enterprise bổ sung row-level delete bất đồng bộ và table-level retention. Mỗi thế hệ có giới hạn riêng về field predicate, phạm vi xóa và thời điểm thu hồi vật lý.

Cuối cùng, raw data và aggregate là hai lớp dữ liệu độc lập. Xóa raw không tự sửa rollup, continuous query output, Flux Task output hoặc cache. Muốn dashboard phản ánh đúng trạng thái sau xóa, phải xác định mọi đích dẫn xuất, xóa hoặc tính lại đúng bucket tổng hợp, rồi đối chiếu kết quả với dữ liệu nguồn còn lại.

### Tài liệu chính thức

- [InfluxDB 1.x — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB 1.x — Frequently asked questions: retention and shard groups](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently_encountered_issues/).
- [InfluxDB 2.x — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/).
- [InfluxDB 2.x — Delete API](https://docs.influxdata.com/influxdb/v2/api/delete/).
- [InfluxDB 2.x — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/).
- [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/).
- [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/).
- [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/).
- [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/).
