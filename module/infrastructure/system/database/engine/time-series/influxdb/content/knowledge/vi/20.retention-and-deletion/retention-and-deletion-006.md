# Xóa theo thời gian và predicate trong InfluxDB 1.x hoặc 2.x

> **Chương: Lưu giữ và xóa.** Bài học thuộc module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, giúp người học tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện. Bài này tập trung vào thao tác xóa dữ liệu có chọn lọc theo **khoảng thời gian** và **predicate** trong InfluxDB OSS 1.x và OSS 2.x. Nội dung làm rõ cú pháp InfluxQL DELETE, CLI/API delete của 2.x, phạm vi predicate được hỗ trợ, khác biệt với DROP SERIES/DROP MEASUREMENT và cách xác minh dữ liệu đã bị xóa khỏi kết quả truy vấn.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn đúng cơ chế xóa cho InfluxDB 1.x hoặc 2.x.
2. Viết InfluxQL DELETE theo measurement, retention policy, tag và timestamp.
3. Dùng influx delete hoặc POST /api/v2/delete để xóa dữ liệu trong bucket 2.x.
4. Xác định chính xác khoảng thời gian, timezone và biên start/stop.
5. Viết delete predicate đúng cú pháp và hiểu giới hạn của nó.
6. Phân biệt DELETE với DROP SERIES, DROP MEASUREMENT, DROP DATABASE và retention expiry.
7. Hiểu vì sao dữ liệu đã không còn queryable nhưng dung lượng đĩa có thể chưa giảm ngay.
8. Nhận biết khác biệt giữa InfluxDB OSS 2.x và InfluxDB Cloud (TSM).
9. Xây dựng quy trình preview, backup, xóa thử, xác minh và ghi nhận thao tác.
10. Xử lý trường hợp cần xóa theo giá trị field dù OSS không hỗ trợ field predicate.

## 2. Phạm vi phiên bản và nguyên tắc cốt lõi

Bài này áp dụng cho:

- **InfluxDB OSS 1.x:** dùng database, retention policy (RP), measurement và InfluxQL. Lệnh chính là DELETE.
- **InfluxDB OSS 2.x:** dùng organization, bucket, measurement và API/CLI delete. Lệnh CLI là influx delete; endpoint là POST /api/v2/delete.
- **InfluxDB 1.8+:** có thêm endpoint /api/v2/delete tương thích predicate của 2.x; bucket parameter được ánh xạ thành database/retention-policy.

Không áp dụng các ví dụ này cho InfluxDB 3 Core SQL. InfluxDB 3 có storage/query engine và API khác.

**Nguyên tắc quan trọng:** DELETE trong OSS 1.x/2.x chọn điểm theo timestamp và measurement/tag predicate. Không thể viết điều kiện xóa trực tiếp theo giá trị field trong InfluxDB OSS 1.x hoặc OSS 2.10. Nếu yêu cầu nghiệp vụ nói “xóa những điểm có temperature lớn hơn 80”, cần một quy trình lọc và tái tạo dữ liệu khác; không đổi điều kiện SELECT thành DELETE một cách máy móc.

## 3. Xóa dữ liệu có nghĩa gì?

Một point InfluxDB gồm measurement, tag set, field set và timestamp. Lệnh xóa xác định tập point cần loại bỏ khỏi dữ liệu có thể truy vấn.

Cần phân biệt ba mốc:

| Mốc | Ý nghĩa |
|---|---|
| Lệnh xóa được chấp nhận | Server nhận và xử lý yêu cầu theo semantics của phiên bản |
| Point không còn queryable | Query bình thường không còn trả point đã xóa |
| Dung lượng vật lý được thu hồi | Compaction loại bỏ block dữ liệu/tombstone cũ khỏi file lưu trữ |

Trong TSM engine, xóa không nhất thiết ghi lại toàn bộ TSM file ngay lập tức. InfluxDB ghi thông tin delete/tombstone, cập nhật cache/index cần thiết và để compaction dọn block dữ liệu đã đánh dấu. Do đó, dung lượng trên đĩa có thể giảm muộn hơn thời điểm dữ liệu biến mất khỏi query.

Đừng coi một HTTP 204 hoặc kết quả InfluxQL rỗng là bằng chứng file dữ liệu đã được compact và dung lượng đã được thu hồi tức thời.

## 4. InfluxDB 1.x: dùng InfluxQL DELETE

### 4.1. Cú pháp tổng quát

Trong database đã chọn, cú pháp cơ bản:

```sql
DELETE FROM <measurement>
WHERE <tag_predicate> AND <time_predicate>
```

Có thể bỏ FROM hoặc WHERE tùy phạm vi cần xóa. Ví dụ:

- DELETE FROM measurement: xóa tất cả point của measurement đó trong RP mặc định.
- DELETE FROM measurement WHERE host='web-01': xóa point thuộc series/tag host đã chọn.
- DELETE FROM measurement WHERE time < '2026-01-01T00:00:00Z': xóa point của measurement trước thời điểm đó.
- DELETE WHERE time < '2026-01-01T00:00:00Z': xóa dữ liệu trong database theo điều kiện thời gian, nên dùng rất cẩn trọng vì phạm vi rộng.

Lệnh DELETE thành công trả về kết quả rỗng. Cần chạy SELECT kiểm chứng sau thao tác.

### 4.2. Chọn đúng database và retention policy

InfluxDB 1.x có thể lưu cùng measurement trong nhiều RP. Trước khi xóa, xác nhận database và RP đang nhắm tới:

```sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "observability";
```

Chọn database:

```sql
USE "observability";
```

Nếu cần xóa trong RP cụ thể, chỉ rõ RP và measurement trong FROM:

```sql
DELETE FROM "realtime"."cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
  AND "host" = 'web-01';
```

Cách viết này tránh vô tình thao tác trên RP mặc định trong khi dữ liệu thực tế nằm ở RP khác. Khi xóa series trong RP, InfluxQL DELETE yêu cầu chỉ định một RP trong FROM; không dùng regex để chọn tên RP.

### 4.3. Xóa theo khoảng thời gian

Ví dụ xóa dữ liệu CPU cũ hơn ngày 1 tháng 12:

```sql
USE "observability";

DELETE FROM "cpu"
WHERE time < '2026-12-01T00:00:00Z';
```

Ví dụ xóa một ngày cụ thể bằng khoảng nửa mở:

```sql
DELETE FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

Dùng cận dưới có toán tử >= và cận trên < giúp các cửa sổ liền kề không trùng nhau. Nếu cần xóa đúng một timestamp, phải xác định precision và cách InfluxQL so sánh timestamp của phiên bản đang chạy.

### 4.4. Kết hợp thời gian với tag predicate

Ví dụ chỉ xóa dữ liệu của host cũ trong một khoảng:

```sql
DELETE FROM "cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z';
```

Predicate tag thu hẹp tập series; time predicate thu hẹp phần thời gian trong series đó. Đây là cách phù hợp khi cần dọn dữ liệu của một thiết bị đã ngừng hoạt động nhưng vẫn giữ dữ liệu của các host khác.

### 4.5. Xóa theo nhiều tag

```sql
DELETE FROM "sensor_environment"
WHERE "site" = 'hcm'
  AND "device_id" = 'sensor-017'
  AND time < '2026-12-01T00:00:00Z';
```

Các tag predicate được kết hợp bằng AND để chỉ chọn đúng tổ hợp tag. Kiểm tra tag key/value trước khi xóa; tag value phân biệt theo chuỗi và phải đúng chính tả, case và escape.

### 4.6. Xóa theo regex tag trong InfluxQL 1.x

InfluxQL DELETE hỗ trợ regular expression trong FROM khi chọn measurement và trong WHERE khi chọn tag value. Ví dụ:

```sql
DELETE FROM /cpu_.*/
WHERE "host" =~ /test-node-.*/
  AND time < '2026-12-01T00:00:00Z';
```

Regex có thể mở rộng phạm vi hơn dự kiến. Chỉ dùng sau khi preview bằng SELECT cùng điều kiện và xác nhận danh sách measurement/series. InfluxQL DELETE không hỗ trợ regex để chọn retention policy trong FROM.

### 4.7. DELETE không hỗ trợ field predicate

Ví dụ sau **không hợp lệ** cho mục đích xóa theo giá trị field:

```sql
-- Không được hỗ trợ: temperature_c là field.
DELETE FROM "sensor_environment"
WHERE "temperature_c" > 80;
```

DELETE không hỗ trợ field trong WHERE. Các điều kiện hợp lệ tập trung vào time và tag; measurement được chọn qua FROM.

Nếu muốn loại các point có field vượt ngưỡng, hãy dùng một pipeline riêng để:

1. SELECT dữ liệu và xác định point cần giữ.
2. Ghi tập dữ liệu hợp lệ sang measurement/database tạm hoặc database/bucket mới.
3. Kiểm tra số point, timestamp, tag và field type.
4. Chuyển ứng dụng sang nguồn dữ liệu đã làm sạch.
5. Chỉ xóa nguồn cũ sau khi đã xác nhận bản thay thế.

Quy trình này cần kiểm tra kỹ cardinality, retention, quyền và chi phí ghi lại dữ liệu. Không dùng DELETE theo tag/time rộng để mô phỏng một predicate field mà nó không hỗ trợ.

## 5. DELETE khác DROP SERIES và DROP MEASUREMENT trong 1.x

Các lệnh có tên gần nhau nhưng phạm vi khác nhau:

| Lệnh | Phạm vi | Có time predicate? | Ảnh hưởng series index |
|---|---|---|---|
| DELETE | Xóa point trong measurement/series phù hợp | Có | Không xóa series khỏi index |
| DROP SERIES | Xóa toàn bộ point của series khớp | Không | Có, loại series khỏi index |
| DROP MEASUREMENT | Xóa toàn bộ dữ liệu và series trong measurement | Không | Xóa measurement/series khỏi index |
| DROP DATABASE | Xóa toàn bộ database, RP và dữ liệu liên quan | Không | Xóa toàn bộ phạm vi database |

### 5.1. DROP SERIES không phải DELETE có time range

Ví dụ:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'retired-node-07';
```

Lệnh này xóa mọi point thuộc series host đó trong measurement, không chỉ một khoảng ngày. DROP SERIES không hỗ trợ lọc theo time trong WHERE. Chỉ dùng khi cần loại hẳn series và chấp nhận xóa toàn bộ lịch sử của series đó.

### 5.2. Khi nào dùng DROP MEASUREMENT?

```sql
DROP MEASUREMENT "temporary_debug";
```

Lệnh xóa toàn bộ point và series của measurement, đồng thời loại measurement khỏi index. Không dùng nó nếu mục tiêu chỉ là xóa một khoảng thời gian hoặc một tag cụ thể.

### 5.3. Vì sao DELETE không giảm cardinality như DROP SERIES?

DELETE loại point nhưng không loại series khỏi index. Nếu mục tiêu là giảm series cardinality sau khi một số series không còn được dùng, DROP SERIES hoặc DROP MEASUREMENT có thể phù hợp hơn, nhưng phạm vi xóa rộng hơn và có thể tốn CPU do compaction.

Không chạy DROP SERIES hàng loạt theo lịch nhỏ nếu DELETE theo time là đủ. Tài liệu InfluxData lưu ý các lệnh DROP có thể tốn CPU vì thường kích hoạt TSM compaction.

## 6. InfluxDB 2.x OSS: dùng influx delete

### 6.1. Cú pháp CLI

InfluxDB OSS 2.x cung cấp lệnh:

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "2026-12-01T00:00:00Z" \
  --stop "2026-12-02T00:00:00Z" \
  --predicate '_measurement="cpu" AND host="web-01"'
```

Ý nghĩa:

- --org: organization sở hữu bucket.
- --bucket: bucket cần xóa.
- --start: thời điểm bắt đầu, định dạng RFC3339.
- --stop: thời điểm kết thúc, định dạng RFC3339.
- --predicate: tùy chọn, giới hạn measurement/tag cần xóa.

Nếu không truyền --predicate, CLI xóa tất cả dữ liệu trong bucket có timestamp thuộc khoảng start/stop. Vì vậy, thiếu predicate không có nghĩa là không xóa gì; nó mở rộng phạm vi tới toàn bucket trong time range.

CLI có thể lấy host, organization và token từ active configuration. Nếu chưa cấu hình, cần truyền thông tin kết nối/token theo hướng dẫn CLI. Không đặt token thật vào file script được commit hoặc chia sẻ.

### 6.2. Xóa toàn bộ measurement trong một time range

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "2026-01-01T00:00:00Z" \
  --stop "2026-02-01T00:00:00Z"
```

Không có predicate nên tất cả measurement và series trong bucket ở khoảng thời gian đó đều thuộc phạm vi xóa.

### 6.3. Xóa một measurement và tag

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "1970-01-01T00:00:00Z" \
  --stop "2026-12-01T00:00:00Z" \
  --predicate '_measurement="cpu" AND host="retired-node-07"'
```

Ví dụ dùng start sớm để bao phủ toàn lịch sử trước stop. Trong production, hãy chọn start/stop chính xác theo yêu cầu thay vì mặc định một khoảng rất rộng.

### 6.4. Delete predicate của OSS 2.10

Trong InfluxDB OSS 2.10, predicate có thể chọn measurement và tag/column được hỗ trợ. Không thể dùng predicate để xóa theo field value. Những cột hệ thống bị loại trừ gồm:

- _time: thời gian được truyền qua start/stop.
- _field: không hỗ trợ xóa theo field.
- _value: không hỗ trợ xóa theo giá trị field.

Trong OSS 2.10, delete predicate không hỗ trợ OR, regex hoặc !=; chỉ dùng phép so sánh bằng (=) và phép kết hợp AND. Các giới hạn cụ thể:

| Tính năng | OSS 2.10 |
|---|---|
| So sánh bằng = | Có |
| Kết hợp AND | Có |
| OR | Không |
| != | Không |
| Regex | Không |
| Điều kiện theo _measurement | Có |
| Điều kiện theo tag | Có |
| Điều kiện theo field value | Không |
| Điều kiện thời gian trong predicate | Không; dùng start/stop |

Ví dụ predicate hợp lệ:

```text
_measurement="cpu" AND host="web-01" AND region="ap-southeast"
```

Ví dụ không được hỗ trợ:

```text
host="web-01" OR host="web-02"
temperature_c>80
_field="temperature_c"
_value>80
```

Nếu cần xóa nhiều tag value, gửi nhiều request với predicate riêng hoặc thiết kế lại thao tác để không phải dùng OR/regex. Nếu cần xóa theo field, xem quy trình tái tạo dữ liệu sạch ở phần 10.

## 7. InfluxDB 2.x OSS: Delete API

### 7.1. Endpoint và request body

InfluxDB OSS 2.x cung cấp endpoint:

```http
POST /api/v2/delete?org=<org>&bucket=<bucket>
```

Request body là JSON gồm start, stop và predicate tùy chọn:

```json
{
  "start": "2026-12-01T00:00:00Z",
  "stop": "2026-12-02T00:00:00Z",
  "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
}
```

Ví dụ curl:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?org=acme&bucket=metrics" \
  --header "Authorization: Token YOUR_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
  }'
```

Với OSS, truyền org hoặc orgID và bucket hoặc bucketID. Token cần quyền ghi vào bucket (write-bucket hoặc write-buckets theo quyền API). Endpoint trả HTTP 204 khi thao tác thành công.

### 7.2. Khoảng thời gian start/stop

API delete sử dụng:

- start: inclusive, bao gồm điểm đúng tại thời điểm bắt đầu.
- stop: exclusive, không bao gồm điểm đúng tại thời điểm kết thúc.

Ví dụ start 08:00 và stop 09:00 xóa các point có timestamp từ 08:00:00Z đến trước 09:00:00Z. Cách dùng khoảng nửa mở giúp hai lần xóa liền nhau không đụng cùng một point.

Dùng RFC3339 với timezone rõ ràng, thường là UTC ký hiệu Z. Không truyền chuỗi thời gian địa phương không có offset khi không chắc server diễn giải ra sao.

### 7.3. Không có predicate nghĩa là xóa cả bucket trong khoảng

Nếu body chỉ có:

```json
{
  "start": "2026-12-01T00:00:00Z",
  "stop": "2026-12-02T00:00:00Z"
}
```

thì mọi point trong bucket ở time range được chọn sẽ bị xóa. Đây là hành vi có chủ đích của API, không phải lỗi thiếu predicate.

### 7.4. Phản hồi và tính đồng bộ

Với InfluxDB OSS 2.x, API xác thực và xử lý delete đồng bộ trước khi trả response thành công. HTTP 204 là xác nhận thao tác xóa đã hoàn tất ở mức API; các point bị xóa không còn queryable. Dữ liệu vật lý vẫn có thể tồn tại trong TSM files cho tới khi compaction chạy.

InfluxDB Cloud (TSM) có semantics khác: delete được validate và đưa vào queue, xử lý bất đồng bộ và đạt eventual consistency. HTTP 2xx/204 trong Cloud có thể chỉ xác nhận request đã được xếp hàng, không khẳng định mọi query đã lập tức nhìn thấy kết quả xóa.

## 8. InfluxDB 1.8+ và endpoint v2-compatible

InfluxDB OSS 1.8+ có endpoint /api/v2/delete để hỗ trợ predicate tương thích với client 2.x. Trong API này:

- Query parameter bucket có định dạng database/retention-policy.
- start và stop nằm trong JSON body.
- start inclusive, stop exclusive.
- precision có thể là ns, us, ms hoặc s.
- predicate dùng _measurement và tag key.

Ví dụ:

```bash
curl --request POST \
  "http://localhost:8086/api/v2/delete?bucket=observability/realtime&precision=ns" \
  --header "Authorization: Bearer YOUR_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "start": "2026-12-01T00:00:00Z",
    "stop": "2026-12-02T00:00:00Z",
    "predicate": "_measurement=\"cpu\" AND host=\"web-01\""
  }'
```

Đây là API tương thích được bổ sung cho 1.8+, không đồng nghĩa InfluxDB 1.x có mô hình bucket native như 2.x. bucket chỉ là cách API biểu diễn cặp database/RP.

## 9. Delete predicate: hiểu đúng phạm vi

Predicate xác định measurement và tag/column mà request nhắm tới. Nó không thay thế time range; trong API 2.x, thời gian nằm ở start/stop.

### 9.1. Predicate theo measurement

```text
_measurement="sensor_environment"
```

Chọn các point thuộc measurement sensor_environment trong khoảng thời gian request.

### 9.2. Predicate theo tag

```text
site="hcm" AND device_id="sensor-017"
```

Chọn series theo cặp tag. Nếu hai tag phải cùng đúng, dùng AND.

### 9.3. Predicate kết hợp measurement và tag

```text
_measurement="sensor_environment" AND site="hcm" AND device_id="sensor-017"
```

Đây là mẫu thường dùng để chỉ xóa một cảm biến trong một measurement, trong một khoảng thời gian cụ thể.

### 9.4. Escape tên tag có ký tự đặc biệt

Predicate theo cú pháp gần InfluxQL. Nếu tên tag là keyword hoặc có ký tự đặc biệt, cần escape dấu nháy kép trong predicate string để parser nhận đúng identifier. Ví dụ tên tag có dấu gạch ngang cần được quote theo quy tắc predicate.

Hãy kiểm tra bằng một request nhỏ trong môi trường thử trước khi chạy predicate có nhiều ký tự escape. Tránh ghép raw input của người dùng vào predicate mà không validate.

## 10. Khi cần xóa theo giá trị field

InfluxDB OSS 1.x DELETE không hỗ trợ field trong WHERE. InfluxDB OSS 2.10 cũng không hỗ trợ delete theo field; _field và _value bị loại khỏi predicate. Ví dụ yêu cầu “xóa các điểm có temperature_c > 80” không thể biểu diễn trực tiếp bằng DELETE/predicate OSS.

Một phương án an toàn là tạo tập dữ liệu sạch:

1. Xác định time range, measurement, tag và field cần kiểm tra bằng SELECT/Flux.
2. Đọc hoặc export các point cần giữ, bảo toàn timestamp, tag set và kiểu field.
3. Ghi dữ liệu được giữ vào measurement/bucket đích mới.
4. Đối chiếu số point, số series, min/max timestamp, tag cardinality và một số mẫu ngẫu nhiên.
5. Chuyển dashboard, task và ứng dụng sang nguồn dữ liệu mới.
6. Chỉ sau khi xác nhận cutover và backup mới xóa nguồn cũ bằng DROP MEASUREMENT, bucket deletion hoặc quy trình phù hợp.

Cách này có thể tốn thời gian và dung lượng tạm, nhưng không phải giả vờ dùng field predicate mà engine không hỗ trợ.

**Ngoại lệ sản phẩm:** InfluxDB Cloud (TSM) có tài liệu riêng hỗ trợ delete theo _field. Không suy rộng tính năng Cloud đó sang InfluxDB OSS 2.10. Nếu môi trường là Cloud TSM, kiểm tra đúng tài liệu và giới hạn dịch vụ đang dùng.

## 11. DELETE và retention policy/bucket retention

DELETE là thao tác có điều kiện do người vận hành gọi. Retention policy trong 1.x hoặc retention period của bucket 2.x là chính sách tự động loại dữ liệu theo tuổi.

| Nhu cầu | Cơ chế phù hợp |
|---|---|
| Xóa dữ liệu trước một ngày trong một measurement | DELETE theo time |
| Xóa dữ liệu của một host/tag trong một time range | DELETE theo time + tag predicate |
| Xóa dữ liệu của toàn measurement | DROP MEASUREMENT hoặc predicate measurement trong 2.x |
| Xóa mọi dữ liệu cũ theo tuổi liên tục | Retention policy/bucket retention |
| Xóa toàn bộ dữ liệu của một database/bucket | DROP DATABASE hoặc delete bucket |
| Xóa series khỏi index trong 1.x | DROP SERIES |

Retention policy xóa theo thời gian lưu và shard group, không theo tag predicate. Thay retention duration không phải cách chọn riêng một host hoặc measurement. Ngược lại, DELETE không thay thế được chính sách retention tự động.

Nếu chỉ muốn giữ dữ liệu chi tiết trong 30 ngày, cấu hình retention thường tốt hơn việc chạy DELETE thủ công mỗi ngày. Nếu cần xóa riêng dữ liệu của một thiết bị lỗi, dùng predicate/time phù hợp.

## 12. Tombstone, compaction và dung lượng đĩa

### 12.1. InfluxDB 1.x TSM

Trong TSM engine, delete được ghi thành delete entry trong WAL và cập nhật Cache/FileStore. Với TSM files chứa dữ liệu liên quan, engine tạo tombstone để đánh dấu block cần bỏ qua. Query không trả dữ liệu đã bị đánh dấu; compaction sau đó loại block đã xóa khỏi TSM files.

Vì vậy, sau DELETE:

- Query có thể không còn trả point.
- TSM file cũ vẫn có thể còn trên đĩa.
- Tombstone file có thể tồn tại cho tới compaction.
- Dung lượng đĩa được thu hồi sau khi compaction ghi file mới và loại file cũ.

### 12.2. InfluxDB 2.x OSS

Tài liệu OSS 2.x cũng phân biệt query visibility với physical storage: sau khi delete hoàn tất, point không còn queryable, nhưng vẫn nằm trên đĩa cho tới khi compaction service chạy.

Không chạy compaction thủ công hoặc xóa file TSM để ép giải phóng dung lượng khi chưa hiểu trạng thái shard. Hãy dùng công cụ vận hành được hỗ trợ cho đúng phiên bản.

### 12.3. DELETE không tự giảm series cardinality

Trong 1.x, DELETE không loại series khỏi index. Nếu mục tiêu là giảm cardinality, phải cân nhắc DROP SERIES hoặc DROP MEASUREMENT. Những lệnh này có phạm vi rộng hơn và có thể gây CPU load do compaction.

Trong 2.x, xóa point khỏi bucket không đồng nghĩa với xóa bucket hoặc mọi metadata/schema liên quan. Hãy kiểm tra lại series, measurement và field theo khả năng truy vấn của phiên bản.

## 13. Quy trình an toàn trước khi xóa

Xóa dữ liệu thường không thể hoàn tác trực tiếp. Trước khi gửi DELETE, thực hiện các bước sau:

1. **Xác nhận đúng instance và phiên bản:** OSS 1.x, OSS 2.x hay Cloud TSM.
2. **Xác nhận đúng phạm vi:** database/RP hoặc organization/bucket.
3. **Xác nhận time zone:** chuyển mốc nghiệp vụ sang RFC3339 UTC.
4. **Preview bằng SELECT/Flux:** dùng cùng measurement, tag và time range để xem dữ liệu sẽ bị ảnh hưởng.
5. **Ước lượng số lượng:** đếm point/series hoặc query sample trước khi xóa.
6. **Backup/export:** bảo đảm có bản phục hồi nếu phạm vi chọn sai.
7. **Thử ở khoảng nhỏ:** xóa một time window ngắn hoặc một tag cụ thể trước.
8. **Thực hiện:** dùng DELETE, influx delete hoặc API đúng phiên bản.
9. **Xác minh:** chạy lại query và xác nhận dữ liệu mục tiêu không còn trả về.
10. **Theo dõi compaction:** kiểm tra disk usage sau khi compaction có thời gian hoàn tất.
11. **Ghi audit:** lưu người thực hiện, thời điểm, database/bucket, start/stop, predicate, response và kết quả kiểm chứng.

### 13.1. Preview trong InfluxQL 1.x

Trước khi chạy:

```sql
SELECT COUNT("usage_user")
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z';
```

Có thể xem một số point mẫu:

```sql
SELECT *
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z'
LIMIT 20;
```

SELECT preview không đảm bảo số point bị xóa chính xác nếu dữ liệu thay đổi đồng thời giữa lúc preview và lúc DELETE. Với workload ghi liên tục, cân nhắc tạm dừng writer hoặc chấp nhận rằng phạm vi có thể thay đổi trong lúc thao tác.

### 13.2. Preview trong Flux 2.x

Ví dụ đọc dữ liệu trước khi delete:

```flux
from(bucket: "metrics")
    |> range(
        start: 2026-11-01T00:00:00Z,
        stop: 2026-12-01T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.host == "retired-node-07"
    )
```

Flux preview giúp kiểm tra tag/time selection, nhưng delete predicate của OSS 2.x có giới hạn riêng. Không chuyển mọi biểu thức filter Flux thành predicate delete. Ví dụ điều kiện theo _value có thể query được bằng Flux nhưng không thể dùng trong OSS delete predicate.

## 14. Xác minh sau khi xóa

### 14.1. InfluxDB 1.x

Chạy lại query cùng time/tag:

```sql
SELECT *
FROM "realtime"."cpu"
WHERE "host" = 'retired-node-07'
  AND time >= '2026-11-01T00:00:00Z'
  AND time <  '2026-12-01T00:00:00Z'
LIMIT 10;
```

Nếu không còn point, query trả rỗng cho phạm vi đó. Nếu vẫn có kết quả, kiểm tra database/RP, measurement, tag value, timezone và điều kiện thời gian; không lặp DELETE với phạm vi rộng hơn khi chưa xác định nguyên nhân.

### 14.2. InfluxDB 2.x OSS

Sau CLI/API thành công, query cùng bucket và predicate bằng Flux hoặc API query. OSS xử lý delete đồng bộ; khi request hoàn tất, point đã xóa không còn queryable. Disk usage có thể vẫn chưa giảm cho tới compaction.

### 14.3. Cloud TSM

Cloud xử lý delete bất đồng bộ. HTTP 2xx cho biết request đã được chấp nhận/xếp hàng. Query có thể vẫn thấy dữ liệu trong một khoảng thời gian cho tới khi delete queue hoàn tất. Theo dõi trạng thái theo cơ chế dịch vụ và xác minh query sau khi quá trình hoàn tất.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| InfluxQL DELETE không chạy với field value | DELETE không hỗ trợ field trong WHERE | Dùng time/tag predicate hoặc tái tạo tập dữ liệu sạch |
| DROP SERIES xóa nhiều lịch sử hơn dự kiến | DROP SERIES không hỗ trợ time predicate | Dùng DELETE nếu chỉ muốn xóa một khoảng |
| Không còn dữ liệu trong query nhưng disk chưa giảm | Tombstone đã đánh dấu; compaction chưa loại file cũ | Theo dõi compaction, không xóa file thủ công |
| DELETE nhắm sai dữ liệu | Chọn sai database/RP hoặc bucket | Kiểm tra namespace trước khi chạy |
| API 2.x trả 401 | Token sai hoặc thiếu quyền bucket | Kiểm tra token và quyền write-bucket/write-buckets |
| API 2.x trả 400 | JSON, RFC3339 hoặc predicate sai | Đọc response body, sửa từng phần và thử phạm vi nhỏ |
| API 2.x trả 404 | Sai org/bucket | Kiểm tra tên hoặc ID resource |
| Predicate có OR không hoạt động | Delete predicate OSS 2.x không hỗ trợ OR | Gửi nhiều request AND riêng biệt |
| Predicate regex không hoạt động trong 2.x | Delete predicate không hỗ trợ regex | Liệt kê tag value và tạo request riêng |
| Predicate != không hoạt động | OSS 2.x chỉ hỗ trợ equality | Dùng tập equality được xác định trước |
| Dùng _field hoặc _value bị từ chối | OSS 2.10 không hỗ trợ field delete | Dùng phương án tái tạo dữ liệu |
| Một số điểm vẫn còn sau DELETE 1.x | Tag value, RP hoặc time range chưa khớp | Preview lại SELECT và xác nhận đúng RP |
| Query thấy dữ liệu sau 204 trên Cloud | Delete xử lý bất đồng bộ | Chờ queue hoàn tất và kiểm tra lại |
| DROP SERIES làm CPU tăng | Xóa index và có thể kích hoạt compaction | Chia nhỏ lịch thao tác, theo dõi tải |
| Dữ liệu cũ tự xuất hiện lại | Upstream tiếp tục ghi lại cùng dữ liệu | Dừng/sửa writer hoặc pipeline replay trước khi xóa |

## 16. Bài tập thực hành có lời giải

### Bài tập 1 — Xóa một ngày dữ liệu CPU trong InfluxDB 1.x

Yêu cầu: xóa measurement cpu từ 00:00 ngày 1/12 đến trước 00:00 ngày 2/12/2026.

**Lời giải:**

```sql
DELETE FROM "cpu"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

### Bài tập 2 — Chỉ xóa một host

Yêu cầu: xóa host web-01 trong measurement cpu trong cùng time range.

**Lời giải:**

```sql
DELETE FROM "cpu"
WHERE "host" = 'web-01'
  AND time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z';
```

### Bài tập 3 — Vì sao không dùng DROP SERIES?

Yêu cầu chỉ xóa dữ liệu host web-01 trong ngày 1/12.

**Đáp án:** DROP SERIES không hỗ trợ time predicate và xóa toàn bộ lịch sử của series phù hợp. Dùng DELETE với time + tag.

### Bài tập 4 — Xóa một measurement trong bucket 2.x

**Lời giải:**

```bash
influx delete \
  --org "acme" \
  --bucket "metrics" \
  --start "1970-01-01T00:00:00Z" \
  --stop "2026-12-02T00:00:00Z" \
  --predicate '_measurement="cpu"'
```

### Bài tập 5 — Không truyền predicate trong API 2.x có nghĩa gì?

**Đáp án:** xóa tất cả point trong bucket nằm trong khoảng start/stop. Không có predicate không phải là không xóa gì.

### Bài tập 6 — Xóa theo temperature_c > 80 trong OSS 2.10

**Đáp án:** không thể dùng delete predicate vì _value/field không được hỗ trợ. Cần query/export, tạo tập dữ liệu đã lọc và chuyển sang measurement/bucket mới, sau đó mới dọn nguồn cũ.

### Bài tập 7 — Vì sao query không còn dữ liệu nhưng disk vẫn lớn?

**Đáp án:** tombstone đã khiến query bỏ qua block dữ liệu; compaction chưa chạy hoặc chưa hoàn tất để viết lại TSM files và loại block cũ.

### Bài tập 8 — Phân biệt OSS và Cloud TSM

**Đáp án:** InfluxDB OSS 2.x xử lý delete đồng bộ; Cloud TSM queue delete bất đồng bộ và đạt eventual consistency. 2xx trên Cloud có thể chỉ xác nhận request đã được xếp hàng.

### Bài tập 9 — Predicate có OR

Yêu cầu xóa host web-01 hoặc web-02 trong OSS 2.x.

**Đáp án:** delete predicate không hỗ trợ OR. Gửi hai request riêng, mỗi request dùng một predicate equality, sau khi preview và xác nhận time range.

### Bài tập 10 — Chọn retention hay DELETE

Yêu cầu: mọi dữ liệu của bucket chỉ được giữ tối đa 30 ngày, liên tục tự dọn.

**Đáp án:** cấu hình bucket retention 30 ngày. Không cần chạy DELETE thủ công mỗi ngày. Nếu chỉ một thiết bị cần dọn riêng, dùng delete predicate theo tag/time.

## 17. Checklist trước khi thực hiện delete

- [ ] Đã xác nhận đúng sản phẩm và phiên bản: OSS 1.x, OSS 2.x hay Cloud TSM.
- [ ] Đã xác nhận đúng database/RP hoặc organization/bucket.
- [ ] Đã xác nhận measurement và tag value chính xác.
- [ ] Đã xác định start/stop bằng RFC3339 UTC.
- [ ] Đã hiểu start inclusive và stop exclusive của API v2.
- [ ] Đã preview dữ liệu bằng SELECT hoặc Flux.
- [ ] Đã xác nhận delete predicate không dùng field value trong OSS.
- [ ] Đã hiểu predicate 2.x chỉ hỗ trợ equality và AND; không OR/regex/!=.
- [ ] Đã backup/export nếu dữ liệu khó tái tạo.
- [ ] Đã thử thao tác trên phạm vi nhỏ.
- [ ] Đã xác nhận token/quyền hoặc quyền admin cần thiết.
- [ ] Đã đọc response và phân biệt lỗi với partial/queued request.
- [ ] Đã query lại để xác nhận dữ liệu không còn queryable.
- [ ] Đã theo dõi compaction trước khi đánh giá dung lượng đĩa.
- [ ] Đã dừng hoặc sửa writer nếu dữ liệu có thể bị ghi lại.
- [ ] Đã lưu audit log về phạm vi và kết quả xóa.

## 18. Phạm vi phiên bản và khác biệt cần nhớ

| Tính năng | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB Cloud (TSM) |
|---|---|---|---|
| Cơ chế chính | InfluxQL DELETE | influx delete / POST /api/v2/delete | influx delete / POST /api/v2/delete |
| Namespace | Database + RP | Organization + bucket | Organization + bucket |
| Time range | WHERE time | start/stop bắt buộc | start/stop bắt buộc |
| Predicate | Measurement/tag và time | Measurement/tag; equality + AND | Có thêm khả năng field theo docs Cloud |
| Delete theo field | Không | Không trong OSS 2.10 | Có hỗ trợ _field |
| Thực thi | Query xử lý trên TSM | OSS xử lý đồng bộ | Queue bất đồng bộ |
| Thu hồi disk | Compaction | Compaction | Theo tiến trình storage service |

InfluxDB OSS 1.8+ có thêm v2-compatible delete endpoint, nhưng bucket parameter là database/RP mapping. InfluxDB 3 Core không sử dụng các lệnh TSM DELETE/DROP này; không chuyển ví dụ InfluxQL/CLI 2.x sang SQL 3 Core mà chưa kiểm tra API tương ứng.

## 19. Kết luận

Trong InfluxDB OSS 1.x, dùng InfluxQL DELETE để xóa point theo measurement, tag và timestamp. DELETE giữ series trong index; DROP SERIES loại series khỏi index nhưng không hỗ trợ time predicate; DROP MEASUREMENT và DROP DATABASE có phạm vi xóa rộng hơn. Trong InfluxDB OSS 2.x, dùng influx delete hoặc POST /api/v2/delete, bắt buộc có start/stop và có thể thêm predicate để giới hạn measurement/tag.

Predicate của OSS 2.10 chỉ hỗ trợ equality và AND, không hỗ trợ OR, regex, != hoặc field value. Sau khi delete hoàn tất, point không còn queryable nhưng dữ liệu vật lý có thể còn trên đĩa cho đến compaction. Hãy xác nhận phiên bản, namespace, time range, predicate, quyền và backup; preview trước khi xóa và query lại sau khi thao tác. Khi yêu cầu xóa theo field value, tạo một quy trình lọc/tái tạo dữ liệu riêng thay vì dùng cú pháp không được hỗ trợ.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB OSS 1.x — Manage your database using InfluxQL, DELETE, DROP SERIES, DROP MEASUREMENT và retention policies: https://docs.influxdata.com/influxdb/v1/query_language/manage-database/
2. InfluxDB OSS 1.x — TSM storage engine, delete entries, tombstones và compaction: https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/
3. InfluxDB OSS 1.x — Delete v2-compatible API, hỗ trợ InfluxDB 1.8+: https://docs.influxdata.com/influxdb/v1/api/delete-v2-compatible/
4. InfluxDB OSS 2.x — Delete data, CLI và API: https://docs.influxdata.com/influxdb/v2/write-data/delete-data/
5. InfluxDB OSS 2.x — influx delete CLI reference: https://docs.influxdata.com/influxdb/v2/reference/cli/influx/delete/
6. InfluxDB OSS 2.x — Delete API reference, start/stop, permissions và responses: https://docs.influxdata.com/influxdb/v2/api/delete/
7. InfluxDB OSS 2.x — Delete predicate syntax, supported operators và field limitations: https://docs.influxdata.com/influxdb/v2/reference/syntax/delete-predicate/
8. InfluxDB OSS 2.x — FAQ, delete by field, measurement và verification: https://docs.influxdata.com/influxdb/v2/reference/faq/
9. InfluxDB Cloud (TSM) — Delete predicate syntax và khả năng delete theo field: https://docs.influxdata.com/influxdb/cloud/reference/syntax/delete-predicate/
10. InfluxDB Cloud (TSM) — FAQ, field deletion và asynchronous delete queue: https://docs.influxdata.com/influxdb/cloud/reference/faq/
