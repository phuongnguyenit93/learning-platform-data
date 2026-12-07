# Phân biệt xóa điểm, xóa measurement và xóa toàn tài nguyên

> **Chương:** Lưu giữ và xóa  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Phân biệt phạm vi xóa trong InfluxDB: một tập point được chọn theo thời gian/tag, toàn bộ measurement/table và toàn bộ bucket/database. Bài trình bày cú pháp và API theo InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core và Enterprise; làm rõ khác biệt giữa xóa dữ liệu, xóa cấu trúc, soft delete, hard delete và retention.

## 1. Vì sao phải xác định đúng phạm vi xóa?

Một hệ thống giám sát nhà máy có thể lưu nhiệt độ, áp suất, điện năng và trạng thái máy trong cùng database. Khi phát hiện gateway gửi sai dữ liệu, đội vận hành có thể chỉ muốn xóa các điểm do gateway đó phát trong một khoảng thời gian. Khi ngừng sử dụng measurement cũ, họ muốn bỏ toàn bộ measurement. Khi đóng một môi trường thử nghiệm, họ có thể muốn xóa cả database hoặc bucket.

Ba thao tác này có hậu quả rất khác nhau:

| Phạm vi | Đối tượng bị xóa | Cấu trúc còn lại? | Ví dụ mục đích |
|---|---|---|---|
| **Xóa điểm (point/row)** | Các điểm thỏa time range và điều kiện lọc | Measurement/table, database/bucket còn lại | Loại bỏ batch lỗi hoặc dữ liệu của một thiết bị |
| **Xóa measurement/table** | Toàn bộ dữ liệu và series/rows của một measurement/table | Database/bucket còn lại | Ngừng dùng measurement cũ hoặc làm sạch một bảng |
| **Xóa toàn tài nguyên** | Toàn bộ bucket/database cùng dữ liệu và các đối tượng thuộc phạm vi đó | Không còn tài nguyên đã xóa | Hủy môi trường thử nghiệm hoặc đóng toàn bộ phạm vi dữ liệu |

Một lệnh có từ khóa DELETE không nhất thiết chỉ xóa một point. Ví dụ, DELETE FROM cpu trong InfluxDB 1.x xóa toàn bộ điểm thuộc measurement cpu; DROP MEASUREMENT xóa cả dữ liệu lẫn measurement khỏi index. Trong InfluxDB 3, xóa table mặc định là thao tác soft delete làm table không còn truy vấn được, còn data_only=true có nghĩa xóa dữ liệu nhưng giữ schema và tài nguyên liên quan.

Trước khi thực thi, luôn xác định rõ bốn thông tin: phiên bản/edition, database hoặc bucket, measurement/table và time range/predicate. Không sao chép một lệnh xóa từ InfluxDB 1.x sang 2.x hoặc 3.x mà không kiểm tra semantics.

## 2. Phân biệt point, series, measurement, table và database/bucket

### 2.1. Point và series

Một point là một quan sát tại một timestamp, gồm measurement, tag set và field set. Ví dụ:

```text
environment,site=plant-a,device=s07 temp_c=28.4,humidity=71.2 1735689600000000000
```

Point trên có:

- Measurement: environment.
- Tag set: site=plant-a, device=s07.
- Field set: temp_c=28.4, humidity=71.2.
- Timestamp: 1735689600000000000 nanosecond.

Series được xác định bởi measurement và tag set. Nhiều point ở các timestamp khác nhau có thể thuộc cùng một series. Một point có nhiều field; các API xóa theo series/tag thường tác động đến toàn bộ field của các point phù hợp, không phải chỉ một field riêng lẻ.

### 2.2. Measurement và table

Trong InfluxDB 1.x/2.x, measurement là tên nhóm dữ liệu bên trong database/retention policy hoặc bucket. InfluxDB 3 Core/Enterprise dùng table; trong mô hình InfluxDB 3, table và measurement là các đối tượng tương ứng.

Điều này quan trọng khi đọc lệnh:

- InfluxDB 1.x: DROP MEASUREMENT.
- InfluxDB 2.x: delete predicate có thể chọn _measurement; hoặc dùng InfluxQL tương thích để quản lý measurement.
- InfluxDB 3: quản lý table bằng influxdb3 delete table hoặc HTTP API /api/v3/configure/table.

### 2.3. Database và bucket

| Thế hệ | Container dữ liệu | Quan hệ với measurement/table |
|---|---|---|
| InfluxDB 1.x | Database, bên trong có retention policy | Measurement nằm trong database và retention policy |
| InfluxDB 2.x OSS/Cloud TSM | Bucket, thuộc một organization | Measurement nằm trong bucket |
| InfluxDB 3 Core/Enterprise | Database | Một database chứa nhiều table |

Vì thế, xóa toàn bộ tài nguyên dữ liệu thường là DROP DATABASE trong InfluxDB 1.x, xóa bucket trong InfluxDB 2.x, hoặc xóa database trong InfluxDB 3. Không nhầm database của InfluxDB 3 với database và retention policy tách biệt của InfluxDB 1.x.

## 3. Quy trình kiểm tra trước khi xóa

Xóa dữ liệu có thể làm mất bằng chứng vận hành, làm sai dashboard và ảnh hưởng quy trình downstream. Một quy trình an toàn nên đi theo thứ tự:

1. **Xác nhận đích:** host/cluster, organization, database/bucket, measurement/table và môi trường production hay test.
2. **Xác định predicate:** tag, measurement và khoảng thời gian chính xác. Tránh dùng điều kiện quá rộng hoặc bỏ time range khi API yêu cầu.
3. **Preview bằng query đọc:** chạy SELECT với cùng điều kiện để xem các series, timestamp, số lượng và thời gian đầu/cuối sẽ bị ảnh hưởng.
4. **Kiểm tra phụ thuộc:** dashboard, alert, task, downsampling job, continuous query, token, cache, trigger và ứng dụng có đang dùng tài nguyên không.
5. **Đảm bảo khôi phục:** xác nhận backup/snapshot có thể restore và bao phủ đúng dữ liệu cần xóa.
6. **Chọn đúng mức xóa:** xóa point nếu chỉ sửa một tập dữ liệu; xóa measurement/table khi ngừng hẳn cấu trúc đó; xóa database/bucket khi đóng toàn bộ phạm vi.
7. **Thực hiện và xác minh:** đọc response, chờ thao tác bất đồng bộ nếu có, rồi query lại để kiểm tra dữ liệu và cấu trúc còn lại.

Một preview query không phải dry-run được server bảo đảm. Nó chỉ giúp kiểm tra phạm vi trước khi gửi lệnh xóa; dữ liệu có thể thay đổi giữa lúc preview và lúc thực thi. Với hệ thống ingest liên tục, nên phối hợp maintenance window hoặc ngăn producer ghi vào phạm vi đang dọn.

### 3.1. Ví dụ preview có cùng điều kiện với lệnh xóa

Giả sử cần xóa dữ liệu của sensor s07 tại plant-a trong một ngày:

```sql
SELECT time, site, device, temp_c, humidity
FROM environment
WHERE site = 'plant-a'
  AND device = 's07'
  AND time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-02T00:00:00Z'
ORDER BY time
LIMIT 100;
```

Kiểm tra thêm số điểm và biên thời gian bằng aggregate phù hợp với phiên bản đang dùng. Nếu kết quả chứa nhiều site/device hơn dự kiến, dừng lại và sửa predicate trước khi xóa.

## 4. InfluxDB OSS 1.x: DELETE, DROP SERIES, DROP MEASUREMENT và DROP DATABASE

InfluxDB 1.x quản lý dữ liệu bằng InfluxQL. Các lệnh xóa có phạm vi khác nhau; không dùng thay thế cho nhau.

### 4.1. DELETE: xóa point theo measurement, tag và time

Cú pháp khái quát:

```sql
DELETE FROM <measurement>
WHERE <tag predicate> AND <time predicate>;
```

Ví dụ xóa điểm CPU của host edge-07 trong một khoảng thời gian:

```sql
DELETE FROM "cpu"
WHERE "host" = 'edge-07'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z';
```

DELETE xóa point thỏa điều kiện nhưng không xóa series khỏi index. Nếu chỉ chỉ định measurement mà không có điều kiện tag/time hẹp, lệnh có thể xóa toàn bộ dữ liệu của measurement đó.

Có thể xóa dữ liệu trước một ngày trong toàn database bằng điều kiện thời gian mà không cần FROM:

```sql
DELETE WHERE time < '2025-01-01T00:00:00Z';
```

Lưu ý với InfluxQL 1.x:

- DELETE có thể lọc theo measurement/tag và time.
- Không hỗ trợ dùng field trong WHERE để chọn point cần xóa.
- DELETE không xóa series khỏi index; đó là khác biệt quan trọng so với DROP SERIES.
- Tài liệu InfluxQL ghi chú DELETE mặc định chỉ áp dụng tới thời điểm hiện tại; nếu cần xóa dữ liệu tương lai, phải chỉ rõ khoảng thời gian tương ứng.

### 4.2. DROP SERIES: xóa point và series khỏi index

DROP SERIES xóa tất cả point của series phù hợp và loại series khỏi index:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'edge-07';
```

Có thể bỏ FROM để lọc series theo tag trên các measurement trong database:

```sql
DROP SERIES WHERE "region" = 'test-lab';
```

DROP SERIES không hỗ trợ lọc theo time interval trong WHERE. Nếu mục tiêu là chỉ xóa một khoảng thời gian, dùng DELETE. Nếu mục tiêu là loại bỏ toàn bộ series theo tag trong mọi thời gian, DROP SERIES phù hợp hơn.

### 4.3. DROP MEASUREMENT: xóa toàn bộ measurement

```sql
DROP MEASUREMENT "legacy_temperature";
```

Lệnh này xóa toàn bộ dữ liệu và series của measurement được chỉ định, đồng thời loại measurement khỏi index. Các measurement khác trong database vẫn còn.

Một điểm cần nhớ: DROP MEASUREMENT không tự xóa các continuous query liên quan. Nếu measurement là đầu vào hoặc đầu ra của continuous query, phải kiểm tra và quản lý continuous query riêng.

### 4.4. DROP DATABASE: xóa toàn bộ database

```sql
DROP DATABASE "telemetry_test";
```

DROP DATABASE xóa dữ liệu, measurements, series, continuous queries và retention policies của database được chỉ định. Đây là phạm vi lớn nhất trong nhóm lệnh InfluxQL đang xét. Không chạy trên database production chỉ vì muốn xóa một measurement hoặc một time range.

### 4.5. So sánh nhanh các lệnh InfluxDB 1.x

| Lệnh | Xóa point | Xóa series khỏi index | Xóa measurement | Xóa database |
|---|---:|---:|---:|---:|
| DELETE | Có | Không | Không | Không |
| DROP SERIES | Có | Có | Không | Không |
| DROP MEASUREMENT | Có, toàn measurement | Có | Có | Không |
| DROP DATABASE | Có, toàn database | Có | Có | Có |

Các lệnh quản trị thường yêu cầu quyền admin khi authentication được bật. Hãy xác minh quyền của tài khoản và database hiện hành trước khi thực hiện.

## 5. InfluxDB OSS 2.x: delete API và bucket

InfluxDB 2.x tổ chức dữ liệu trong bucket. Để xóa point, đường API chuẩn là POST /api/v2/delete; CLI có lệnh influx delete.

### 5.1. Xóa point bằng CLI

Ví dụ xóa dữ liệu của measurement environment với tag device=s07 trong một khoảng:

```bash
influx delete \
  --bucket telemetry \
  --start '2025-01-01T00:00:00Z' \
  --stop '2025-01-02T00:00:00Z' \
  --predicate '_measurement="environment" AND device="s07"'
```

- --bucket chọn bucket.
- --start và --stop xác định time range theo RFC3339.
- --predicate là tùy chọn để giới hạn measurement/tag. Nếu bỏ predicate, mọi dữ liệu trong bucket và time range sẽ bị xóa.

Predicate dùng cú pháp gần InfluxQL. InfluxDB 2.10 hỗ trợ chọn theo measurement (_measurement) và tag; không hỗ trợ xóa theo field (_field/_value) hoặc điều kiện field value. Predicate hỗ trợ phép so sánh bằng và kết hợp AND; không hỗ trợ regex, OR hoặc bất đẳng thức theo tài liệu delete predicate hiện hành.

### 5.2. Xóa point qua HTTP API

Endpoint:

`POST /api/v2/delete`

Ví dụ:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?org=plant-ops&bucket=telemetry" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2025-01-01T00:00:00Z",
    "stop": "2025-01-02T00:00:00Z",
    "predicate": "_measurement=\"environment\" AND device=\"s07\""
  }'
```

Request cần organization (đối với OSS), bucket và start/stop; predicate là tùy chọn. Nếu không có predicate, API xóa tất cả point trong bucket thuộc time range đã chỉ định.

Về thời điểm hoàn tất:

- **InfluxDB OSS:** API xác thực, xử lý delete đồng bộ rồi trả kết quả thành công/thất bại.
- **InfluxDB Cloud (TSM):** API xác thực và xếp hàng yêu cầu; thao tác được xử lý bất đồng bộ và có eventual consistency. HTTP 2xx cho biết yêu cầu đã được chấp nhận/xếp hàng, không bảo đảm dữ liệu đã biến mất khỏi query ngay lúc đó.

Sau khi delete thành công, dữ liệu không còn query được nhưng dung lượng vật lý trên đĩa có thể chỉ được thu hồi khi compaction chạy.

### 5.3. Xóa measurement trong InfluxDB 2.x

Trong API delete, measurement được chọn bằng predicate _measurement:

```text
_measurement="environment"
```

Kết hợp predicate này với time range để xóa các point thuộc measurement trong khoảng xác định. Nếu muốn bỏ toàn bộ dữ liệu measurement trong bucket, dùng một khoảng bao phủ toàn bộ thời gian dữ liệu cần xóa và predicate measurement. Không nhầm thao tác này với xóa bucket: bucket và các measurement khác vẫn còn.

InfluxQL compatibility trong InfluxDB 2.x cũng có các lệnh quản lý measurement, nhưng khi tích hợp ứng dụng nên dùng delete API được tài liệu hóa cho bucket thay vì giả định mọi truy vấn InfluxQL quản trị của 1.x đều được hỗ trợ giống hệt.

### 5.4. Xóa toàn bucket

influx bucket delete xóa bucket và toàn bộ dữ liệu trong bucket:

```bash
influx bucket delete \
  --name telemetry-test \
  --org plant-ops
```

Cần đúng bucket name hoặc ID và organization. Đây là xóa tài nguyên bucket, không chỉ là xóa các point trong một time range. Khi bucket bị xóa, các dashboard, task, token permission và ứng dụng tham chiếu bucket đó có thể không còn hoạt động như trước; kiểm tra phụ thuộc trước khi thực hiện.

## 6. InfluxDB 3 Core: xóa dữ liệu, table và database

InfluxDB 3 Core dùng database chứa nhiều table; table và measurement là các đối tượng tương ứng. Các thao tác xóa được tài liệu Core mô tả qua CLI và HTTP configuration API.

### 6.1. Xóa dữ liệu nhưng giữ table schema

Core hỗ trợ xóa dữ liệu của một table trong khi giữ schema và tài nguyên gắn với table bằng data_only=true.

HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry&table=environment&data_only=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Mục đích của thao tác này là làm rỗng dữ liệu table để có thể ghi lại dữ liệu mới vào cùng cấu trúc. Schema và các tài nguyên table-level như Last Value Cache (LVC), Distinct Value Cache (DVC) được giữ lại theo tài liệu sản phẩm.

Đây là thao tác xóa dữ liệu của cả table, không phải xóa một point hoặc một tag set. Nếu chỉ cần loại bỏ vài hàng, không dùng data_only=true như một cách thay thế cho row-level delete.

### 6.2. Xóa table/measurement

Mặc định, influxdb3 delete table thực hiện soft delete: table được lên lịch xóa và không còn truy vấn được. Có thể dùng CLI:

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  environment
```

Hoặc HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry&table=environment" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Để lên lịch hard delete tại một thời điểm ISO 8601, truyền hard_delete_at; để hard delete ngay, dùng giá trị now theo API hoặc --hard-delete now theo CLI:

```bash
influxdb3 delete table \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --hard-delete now \
  environment
```

Một soft-deleted table có thể xuất hiện dưới tên đã đổi kèm timestamp trong SHOW TABLES và information_schema.tables cho đến khi hard deletion được thực hiện. Vì vậy, khi kiểm tra danh sách table sau delete, cần nhận biết các entry đã soft-delete.

### 6.3. Xóa toàn bộ dữ liệu database nhưng giữ database và tài nguyên

Core có tùy chọn data_only=true ở database API để xóa dữ liệu nhưng giữ schema và tài nguyên database-level như token, trigger, LVC/DVC và cấu hình processing engine.

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry&data_only=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Nếu cần xóa cả dữ liệu lẫn table resources nhưng vẫn giữ tài nguyên cấp database, thêm remove_tables=true:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry&data_only=true&remove_tables=true" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Theo API hiện hành, remove_tables chỉ có ý nghĩa khi data_only=true; nó loại table resources/caches trong khi giữ các tài nguyên database-level như token, trigger và processing engine configuration.

### 6.4. Xóa toàn database

Nếu mục tiêu là xóa toàn bộ database, không truyền data_only=true:

```bash
influxdb3 delete database \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  telemetry-test
```

Hoặc gọi HTTP API:

```bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry-test" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
```

Mặc định, database được soft delete và không còn truy vấn được. Dùng hard_delete_at để lên lịch hard deletion; giá trị now có nghĩa hard delete ngay, never giữ soft delete, default dùng thời điểm hard delete mặc định của hệ thống. Hard deletion là thao tác phá hủy dữ liệu; không có khả năng khôi phục bằng query thông thường.

### 6.5. Core có xóa row theo time/tag như 2.x không?

Không nên giả định API xóa point của InfluxDB 2.x hoặc câu InfluxQL DELETE có thể dùng trên InfluxDB 3 Core. Tài liệu Core hiện hành mô tả xóa dữ liệu theo phạm vi table/database qua data_only, xóa table và xóa database. Row-level deletion theo time range và tag predicate là tính năng được tài liệu hóa riêng cho InfluxDB 3 Enterprise với storage engine nâng cấp.

Nếu đang chạy Core và cần chỉ xóa một nhóm point nhỏ, phải thiết kế quy trình thay thế phù hợp với phiên bản/kiến trúc, chẳng hạn tái tạo dữ liệu sạch trong table/database mới rồi chuyển consumer theo kế hoạch. Không gửi lệnh DELETE FROM theo SQL nếu server/edition không hỗ trợ thao tác đó.

## 7. InfluxDB 3 Enterprise: row-level delete có điều kiện

InfluxDB 3 Enterprise có tính năng xóa row theo time range và tag predicate. Đây không phải khả năng chung cho mọi phiên bản InfluxDB 3.

### 7.1. Điều kiện storage engine

Row-level deletion yêu cầu upgraded storage engine. Tài liệu hiện hành nêu đây là mặc định cho cluster Enterprise mới từ phiên bản 3.11+. Cluster bắt đầu từ 3.10 hoặc cũ hơn cần thực hiện storage engine upgrade bằng quy trình được hỗ trợ trước khi dùng tính năng này.

Luôn kiểm tra release/upgrade guide của cluster. Không suy ra chỉ từ số phiên bản server rằng cluster cũ đã có storage engine mới.

### 7.2. Xác định time range và tag predicate

Lệnh influxdb3 delete rows yêu cầu time scope tường minh:

- --min-time: đầu khoảng, inclusive.
- --max-time: cuối khoảng, exclusive.
- --all-time: xóa trên toàn bộ thời gian.

Có thể thu hẹp phạm vi bằng tag predicate. Predicate chỉ hỗ trợ so sánh tag với string literal và kết hợp bằng AND. Không hỗ trợ field columns, OR, NOT hoặc IN.

Ví dụ xóa row của region và host trong một khoảng:

```bash
influxdb3 delete rows \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --min-time '2025-01-01T00:00:00Z' \
  --max-time '2025-01-02T00:00:00Z' \
  --predicate 'region = "us-west" AND host = "edge-07"'
```

Phạm vi được xác định bởi giao của time range và tag predicate. Không có predicate tag thì tất cả row trong time range của database có thể thuộc phạm vi xóa; cần đọc kỹ lệnh và xác minh trước khi gửi.

### 7.3. Delete bất đồng bộ và độ trễ áp dụng

Row deletion trong Enterprise là bất đồng bộ:

1. Server ghi nhận delete request.
2. Yêu cầu được lưu vào object storage.
3. Compactor áp dụng yêu cầu khi rewrite các run set bị ảnh hưởng.
4. Sau khi compaction xử lý, row mới không còn xuất hiện trong query.

Mặc định, delete có thể chưa được áp dụng trong tối đa 24 giờ sau khi gửi; cấu hình --row-delete-min-age điều chỉnh khoảng trì hoãn tối thiểu này. Vì vậy, lệnh trả về thành công không có nghĩa dữ liệu biến mất ngay khỏi query.

Yêu cầu đang chờ có thể hủy trước khi compactor áp dụng bằng influxdb3 cancel row-delete. Có thể theo dõi trạng thái qua system.row_deletes; Enterprise cũng xuất các metric compactor liên quan đến row delete. Cluster có giới hạn số pending delete request, nên không tạo hàng loạt yêu cầu xóa mà không theo dõi tiến độ.

Tài liệu hiện hành cũng ghi nhận trường hợp ghost rows trong ingest tail chưa compaction có thể còn xuất hiện sau khi request báo completed. Nếu vẫn thấy row đáng lẽ đã xóa, kiểm tra compaction và trạng thái request, sau đó thực hiện lại theo hướng dẫn của phiên bản và xác minh row count.

### 7.4. Quyền xóa

Xóa row trong Enterprise yêu cầu token có quyền db:<DATABASE_NAME>:delete trên database mục tiêu. Database _internal yêu cầu admin token. Không cấp quyền delete cho token dashboard/reader chỉ cần query.

## 8. So sánh theo thế hệ InfluxDB

| Chủ đề | InfluxDB 1.x OSS | InfluxDB 2.x OSS/Cloud TSM | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|---|---|
| Xóa point theo time/tag | InfluxQL DELETE | influx delete hoặc POST /api/v2/delete | Không có row-delete workflow được tài liệu Core mô tả | influxdb3 delete rows trên storage engine nâng cấp |
| Predicate theo measurement | FROM measurement | _measurement trong predicate | Không áp dụng cho row delete Core | Theo tag predicate và table/database |
| Predicate theo field | Không hỗ trợ | Không hỗ trợ trong delete predicate | Không có row-level API Core | Không hỗ trợ; predicate tag-only |
| Xóa series khỏi index | DROP SERIES | Không dùng lệnh 1.x làm API chung; delete theo bucket | Không có lệnh series-delete tương ứng trong hướng dẫn Core | Row delete không phải thao tác series-index của 1.x |
| Xóa measurement/table | DROP MEASUREMENT | Xóa point theo _measurement; hoặc xóa bucket | influxdb3 delete table / API | influxdb3 delete table / API |
| Xóa toàn tài nguyên | DROP DATABASE | influx bucket delete | influxdb3 delete database / API | influxdb3 delete database / API |
| Soft/hard delete | Semantics InfluxQL, không có cặp soft/hard resource delete như v3 | Delete point API; bucket deletion xóa resource | Table/database API có soft delete và hard-delete schedule | Table/database API và row-delete bất đồng bộ |
| Khi nào dữ liệu biến mất khỏi query | Theo xử lý delete của engine | OSS đồng bộ; Cloud eventual consistency | Table/database soft delete làm tài nguyên không query được; data-only theo API | Row delete chỉ có hiệu lực sau compaction |

Điểm khác biệt lớn nhất: InfluxDB 1.x có nhiều lệnh InfluxQL tách rõ DELETE, DROP SERIES, DROP MEASUREMENT, DROP DATABASE; InfluxDB 2.x dùng delete API trong bucket; InfluxDB 3 Core tập trung vào xóa table/database và data-only; InfluxDB 3 Enterprise bổ sung row-level deletion theo tag/time trên storage engine được hỗ trợ.

## 9. Xóa dữ liệu khác với retention như thế nào?

Retention và explicit delete đều làm dữ liệu không còn truy vấn được, nhưng mục đích và cách vận hành khác nhau:

| Tiêu chí | Retention | Explicit delete |
|---|---|---|
| Kích hoạt | Tự động theo tuổi dữ liệu/chính sách | Người vận hành hoặc ứng dụng gửi yêu cầu |
| Phạm vi | Dữ liệu cũ hơn thời hạn retention | Point/series/measurement/table/database theo API/lệnh |
| Điều kiện | Chủ yếu dựa trên thời gian lưu giữ | Time range, tag predicate hoặc resource name |
| Dùng khi | Kiểm soát tăng trưởng dữ liệu định kỳ | Sửa dữ liệu sai, xóa dữ liệu không còn được phép giữ, dọn tài nguyên |

Không dùng delete thủ công thay cho retention định kỳ. Cũng không rút ngắn retention để xử lý một batch sai nếu việc đó có thể làm hết hạn dữ liệu hợp lệ khác.

Trong InfluxDB 3 Core, database retention xác định tuổi tối đa của point dựa trên timestamp. Khi point vượt retention, nó không còn query được và sẽ được xóa theo cơ chế lưu trữ của engine. Retention là chính sách vòng đời dữ liệu; xóa table/database là thao tác quản trị resource.

## 10. Chọn đúng thao tác theo tình huống

| Tình huống | Phạm vi phù hợp | Lý do |
|---|---|---|
| Một sensor gửi sai trong 30 phút | Point/row theo time + tag | Giữ dữ liệu của sensor khác và các khoảng thời gian khác |
| Toàn bộ host đã ngừng hoạt động nhưng measurement vẫn dùng cho host khác | Point/series theo tag | Chỉ loại series của host cũ |
| Measurement cũ không còn consumer | Measurement/table | Loại toàn bộ dữ liệu và cấu trúc measurement |
| Bucket thử nghiệm không còn dùng trong InfluxDB 2.x | Bucket | Dọn toàn bộ tài nguyên và dữ liệu trong bucket |
| Database staging đã đóng | Database | Xóa toàn bộ table và dữ liệu thuộc database |
| Cần làm rỗng table nhưng giữ schema để ingest lại | Table data-only trong InfluxDB 3 | Giữ schema và table resources |
| Cần giữ database-level tokens/triggers nhưng xóa data | Database data-only trong InfluxDB 3 | Giữ tài nguyên cấp database |
| Phải xóa một số row trong InfluxDB 3 Enterprise | Row delete theo time/tag | Có row-level delete trên storage engine hỗ trợ |

Một quy tắc hữu ích: chọn phạm vi nhỏ nhất đáp ứng mục tiêu. Nếu muốn xóa một thiết bị, đừng xóa measurement. Nếu muốn làm rỗng table, đừng xóa database. Nếu muốn đóng toàn bộ bucket/database, hãy kiểm tra các consumer và tài nguyên phụ thuộc trước.

## 11. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng DELETE FROM cpu vì chỉ muốn xóa một host | Mất toàn bộ điểm CPU của mọi host | Thêm tag predicate và time range |
| Dùng DROP SERIES để xóa một khoảng thời gian | Lệnh không lọc time range như mong đợi | Dùng DELETE có time predicate |
| Dùng field value trong delete predicate 1.x/2.x | Predicate không được hỗ trợ hoặc request lỗi | Lọc bằng tag/time; xử lý dữ liệu bằng quy trình khác |
| Bỏ predicate ở API v2 | Xóa mọi dữ liệu trong bucket thuộc time range | Preview và xác nhận bucket/time range |
| Nhầm xóa measurement với xóa bucket | Xóa cả các measurement không liên quan | Chỉ xóa _measurement hoặc table được chọn |
| Nhầm soft delete thành hard delete | Resource không query được nhưng entry vẫn còn đến lúc hard delete | Theo dõi trạng thái và lịch hard delete |
| Nghĩ HTTP 2xx của Cloud v2 có nghĩa dữ liệu đã biến mất | Query tức thời vẫn có thể thấy dữ liệu do eventual consistency | Chờ hoàn tất theo semantics Cloud và kiểm tra lại |
| Dùng lệnh 1.x trên InfluxDB 3 Core | Sai endpoint/cú pháp hoặc không được hỗ trợ | Đọc đúng tài liệu Core/Enterprise |
| Dùng data_only=true để xóa một vài row | Xóa dữ liệu toàn table/database | Chỉ dùng khi chủ đích làm rỗng toàn phạm vi |
| Gửi nhiều row-delete Enterprise nhưng không theo dõi compactor | Tồn đọng pending requests, khó biết lúc hoàn tất | Theo dõi system.row_deletes và metric compactor |
| Không backup trước hard delete | Không còn đường phục hồi dữ liệu | Xác nhận backup và thử restore định kỳ |

## 12. Checklist trước và sau khi xóa

### Trước khi xóa

- [ ] Đã xác nhận đúng InfluxDB version, edition và storage engine.
- [ ] Đã xác nhận host/cluster và môi trường.
- [ ] Đã xác nhận database/bucket và measurement/table.
- [ ] Đã xác định time range và timezone rõ ràng.
- [ ] Đã xác minh tag predicate và không dùng field predicate ngoài khả năng API.
- [ ] Đã chạy query preview với cùng điều kiện.
- [ ] Đã đánh giá dashboard, alert, task, continuous query và ứng dụng phụ thuộc.
- [ ] Đã có backup/snapshot và biết cách restore.
- [ ] Đã dùng token có quyền tối thiểu cần thiết.
- [ ] Đã phân biệt data-only, soft delete và hard delete.

### Sau khi xóa

- [ ] Đã đọc HTTP status/CLI result và response body.
- [ ] Nếu thao tác bất đồng bộ, đã kiểm tra trạng thái request/compaction.
- [ ] Đã query lại cùng time range/predicate.
- [ ] Đã kiểm tra measurement/table hoặc bucket/database còn tồn tại đúng như dự kiến.
- [ ] Đã kiểm tra dashboard, alert và pipeline downstream.
- [ ] Đã ghi audit: người thực hiện, thời gian, lý do, phạm vi và kết quả.
- [ ] Đã theo dõi dung lượng vật lý; không giả định disk được thu hồi ngay sau delete.

## 13. Bài thực hành: dọn một sensor lỗi mà không xóa measurement

### 13.1. Kịch bản

Database/bucket có measurement/table environment, gồm nhiều thiết bị tại nhiều site. Sensor s07 ở plant-a gửi sai dữ liệu từ 00:00 đến 00:15 UTC ngày 2025-01-01. Yêu cầu là loại bỏ dữ liệu lỗi của đúng sensor và giữ mọi dữ liệu khác.

### 13.2. Preview

Chạy query đọc với cùng time range và tag predicate. Kiểm tra site, device, timestamp đầu/cuối và một số field values. Nếu query trả cả sensor khác, không gửi lệnh xóa.

### 13.3. Thực hiện theo phiên bản

**InfluxDB 1.x:**

```sql
DELETE FROM "environment"
WHERE "site" = 'plant-a'
  AND "device" = 's07'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:15:00Z';
```

**InfluxDB 2.x OSS:**

```bash
influx delete \
  --bucket telemetry \
  --start '2025-01-01T00:00:00Z' \
  --stop '2025-01-01T00:15:00Z' \
  --predicate '_measurement="environment" AND site="plant-a" AND device="s07"'
```

**InfluxDB 3 Enterprise có upgraded storage engine:**

```bash
influxdb3 delete rows \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --min-time '2025-01-01T00:00:00Z' \
  --max-time '2025-01-01T00:15:00Z' \
  --predicate 'site = "plant-a" AND device = "s07"'
```

InfluxDB 3 Core không có row-level delete workflow như ví dụ Enterprise. Không thay bằng data_only=true, vì thao tác đó sẽ làm rỗng toàn bộ table/database chứ không chỉ sensor s07.

### 13.4. Xác minh

Sau khi thực hiện:

1. Query lại cùng điều kiện; không còn point trong khoảng cần xóa khi thao tác đã hoàn tất.
2. Query các thiết bị khác cùng site để xác nhận dữ liệu còn nguyên.
3. Query s07 ngoài time range để xác nhận lịch sử không thuộc phạm vi vẫn còn.
4. Nếu dùng Cloud v2 hoặc Enterprise row delete, chờ xử lý bất đồng bộ/compaction và kiểm tra trạng thái trước khi kết luận.
5. Ghi lại audit và lý do xóa.

## 14. Bài tập và lời giải

### Bài 1 — Xóa một host trong một ngày ở InfluxDB 1.x

Measurement cpu có nhiều host. Chỉ host edge-07 trong ngày 2025-01-01 bị lỗi. Lệnh nào phù hợp?

**Đáp án:** dùng DELETE FROM cpu WHERE host='edge-07' AND time >= ... AND time < .... Không dùng DROP MEASUREMENT, vì lệnh đó xóa dữ liệu của mọi host.

### Bài 2 — DROP SERIES khác DELETE thế nào?

Bạn muốn xóa toàn bộ lịch sử của series có host=edge-07, không giới hạn time.

**Đáp án:** DROP SERIES FROM cpu WHERE host='edge-07' xóa các point và series khỏi index. DELETE xóa point nhưng không loại series khỏi index. DROP SERIES không phải công cụ lọc một time range.

### Bài 3 — InfluxDB 2.x không xóa theo field được

Ứng dụng muốn xóa mọi point có field temperature > 90.

**Đáp án:** delete predicate của InfluxDB 2.10 không hỗ trợ field value. Cần thiết kế quy trình khác dựa trên tag/time hoặc tái tạo dữ liệu sạch; không giả định API có thể xóa theo _value.

### Bài 4 — Làm rỗng một table trong InfluxDB 3 Core nhưng giữ schema

Bạn muốn ingest lại dữ liệu mới vào cùng table và giữ schema/cache.

**Đáp án:** dùng DELETE table API với data_only=true. Không dùng lệnh xóa table mặc định nếu muốn giữ schema.

### Bài 5 — Xóa toàn bộ bucket trong InfluxDB 2.x

Bucket thử nghiệm telemetry-test không còn dùng. Lệnh phù hợp?

**Đáp án:** influx bucket delete --name telemetry-test --org ORG. Lệnh xóa bucket và toàn bộ dữ liệu bên trong, khác với influx delete chỉ xóa point theo time range/predicate.

### Bài 6 — InfluxDB 3 Enterprise row delete chưa thấy dữ liệu biến mất

CLI trả kết quả chấp nhận request nhưng query vẫn thấy row.

**Đáp án:** row delete bất đồng bộ và được compactor áp dụng khi rewrite run sets; mặc định có thể chờ tối đa 24 giờ trước khi áp dụng. Kiểm tra system.row_deletes, compactor metrics và ingest tail; không kết luận thao tác thất bại chỉ vì query ngay lập tức vẫn thấy row.

### Bài 7 — Xóa database nhưng giữ token và trigger trong InfluxDB 3

Bạn muốn xóa data nhưng giữ schema và resource database-level.

**Đáp án:** dùng database API với data_only=true. Nếu cần loại table resources/caches nhưng giữ database-level resources, thêm remove_tables=true. Không bỏ data_only=true, vì mặc định sẽ xóa toàn bộ database.

### Bài 8 — Chọn phạm vi nhỏ nhất

Bạn muốn xóa một measurement cũ trong database có 20 measurement khác vẫn đang dùng.

**Đáp án:** xóa measurement/table cụ thể. Không xóa database/bucket; thao tác đó làm mất tất cả measurement/table trong phạm vi.

### Câu hỏi tự kiểm tra

1. **Point gồm những gì?** Measurement/table, tag set, field set và timestamp.
2. **Series được nhận diện bằng gì?** Measurement và tag set.
3. **Trong InfluxDB 1.x, DELETE khác DROP SERIES ở đâu?** DELETE xóa point nhưng giữ series index; DROP SERIES xóa point và series khỏi index.
4. **DROP MEASUREMENT làm gì?** Xóa toàn bộ dữ liệu/series của measurement và loại measurement khỏi index.
5. **DROP DATABASE xóa những gì trong InfluxDB 1.x?** Data, measurements, series, continuous queries và retention policies.
6. **InfluxDB 2.x xóa point qua endpoint nào?** POST /api/v2/delete.
7. **Nếu bỏ predicate ở API v2 thì sao?** Xóa mọi dữ liệu trong bucket thuộc time range.
8. **InfluxDB 2.10 có xóa theo field được không?** Không.
9. **Xóa bucket khác xóa point thế nào?** Xóa bucket loại toàn bộ tài nguyên bucket và data; delete API chỉ xóa point theo time/predicate.
10. **Trong InfluxDB 3, table có tương đương measurement không?** Có.
11. **data_only=true trên table API làm gì?** Xóa dữ liệu table nhưng giữ schema và tài nguyên table-level theo API.
12. **Soft delete table/database có nghĩa gì?** Tài nguyên được lên lịch xóa và không còn truy vấn được; hard delete mới là xóa vĩnh viễn.
13. **Core có row-level delete theo tag/time như Enterprise không?** Không có workflow row-delete được tài liệu Core hiện hành mô tả.
14. **Row-level deletion Enterprise yêu cầu gì?** Upgraded storage engine và quyền delete trên database.
15. **Predicate row-delete Enterprise hỗ trợ gì?** Tag equality và AND; không hỗ trợ field, OR, NOT hoặc IN.
16. **Vì sao row-delete Enterprise có thể chưa thấy hiệu lực ngay?** Request được áp dụng bất đồng bộ khi compactor rewrite run sets.
17. **Retention khác explicit delete thế nào?** Retention tự động loại dữ liệu theo tuổi; explicit delete là thao tác theo phạm vi do người vận hành chỉ định.
18. **Điều quan trọng nhất trước khi xóa là gì?** Xác minh đúng version, resource, time range, predicate, backup và phụ thuộc.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/).
- [InfluxDB OSS 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB OSS 2.x — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/).
- [InfluxDB OSS 2.x — Delete API reference](https://docs.influxdata.com/influxdb/v2/api/delete/).
- [InfluxDB OSS 2.x — Delete predicate syntax](https://docs.influxdata.com/influxdb/v2/reference/syntax/delete-predicate/).
- [InfluxDB OSS 2.x — Delete a bucket](https://docs.influxdata.com/influxdb/v2/admin/buckets/delete-bucket/).
- [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/).
- [InfluxDB 3 Core — Table API reference](https://docs.influxdata.com/influxdb3/core/api/table/).
- [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/).
- [InfluxDB 3 Core — Database API reference](https://docs.influxdata.com/influxdb3/core/api/database/).
- [InfluxDB 3 Enterprise — Delete data and row-level deletion](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/).
- [InfluxDB 3 Enterprise — Delete a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/delete/).
- [InfluxDB 3 Enterprise — Delete a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/delete/).

**Ghi nhớ:** chọn đúng phạm vi trước khi xóa. InfluxDB 1.x phân biệt DELETE, DROP SERIES, DROP MEASUREMENT và DROP DATABASE; InfluxDB 2.x xóa point qua bucket-scoped delete API và xóa toàn bucket bằng bucket delete; InfluxDB 3 Core hỗ trợ xóa dữ liệu table/database hoặc xóa resource, còn row-level deletion theo time/tag là tính năng Enterprise cần storage engine nâng cấp. Luôn preview cùng predicate, kiểm tra backup và xác minh trạng thái sau khi thao tác.
