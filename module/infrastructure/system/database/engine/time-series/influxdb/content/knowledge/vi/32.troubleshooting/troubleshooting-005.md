# Đã ghi thành công nhưng chưa thấy dữ liệu: đích ghi, filter và khả năng hiển thị

> **Chương:** Xử lý sự cố  
> **Phạm vi:** Chẩn đoán trường hợp ứng dụng, client hoặc Telegraf báo ghi thành công nhưng query, Data Explorer hay dashboard không hiển thị point. Runbook áp dụng cho InfluxDB OSS/Enterprise 1.x, InfluxDB OSS 2.x và InfluxDB 3 Core/Enterprise; endpoint và quy tắc riêng từng thế hệ được tách rõ.
>
> **Kết quả cần đạt:** Xác minh đúng server và database/bucket; hiểu HTTP response; kiểm tra timestamp precision, Line Protocol, schema và duplicate points; query thô bằng đúng ngôn ngữ; loại trừ filter, retention và time range; kiểm tra Telegraf output routing; xác định lớp khiến dữ liệu không xuất hiện.

## 1. Hiểu đúng câu “ghi thành công”

Khi một hệ thống báo write thành công, điều đó có thể chỉ có nghĩa:
- Client đã gửi request mà không gặp lỗi kết nối.
- HTTP server trả mã thành công.
- Telegraf đã nhận metric từ input plugin.
- Metric đã được đưa vào buffer của output plugin.
- Một số dòng trong batch đã ghi, các dòng khác bị từ chối.
- Dữ liệu được ghi vào database/bucket khác với nơi query đang đọc.
- Dữ liệu đã ghi nhưng timestamp nằm ngoài time range của dashboard.

Các trạng thái này không tương đương. Cần xác định chính xác bước cuối cùng đã được xác nhận.

### 1.1. Chuỗi dữ liệu cần kiểm tra

~~~text
Application / Sensor / Telegraf input
                 |
                 v
       Metric + tags + fields
                 |
                 v
       Telegraf processors/filters
                 |
                 v
       Telegraf output buffer
                 |
                 v
        HTTP write endpoint
                 |
                 v
     Database / Bucket / RP
                 |
                 v
        Stored time-series data
                 |
                 v
       Query + time/filter logic
                 |
                 v
       Explorer / Dashboard / Panel
~~~

Nếu query trực tiếp database trả point, lỗi nằm ở query hoặc giao diện. Nếu query trực tiếp không trả point, tiếp tục kiểm tra đích ghi, response, timestamp, schema và retention.

### 1.2. Thứ tự khoanh vùng

1. Ghi lại host, port, version, endpoint và thời điểm request.
2. Xác định database/bucket/organization/retention policy đích.
3. Đọc HTTP status và response body.
4. Kiểm tra timestamp và precision.
5. Query dữ liệu thô với time range rộng, filter tối thiểu.
6. Thu hẹp từng filter một.
7. Kiểm tra retention, duplicate point và field type.
8. Kiểm tra Telegraf output routing/buffer.
9. Cuối cùng kiểm tra dashboard variables, time picker, refresh và quyền đọc.

Không thay đổi nhiều thành phần cùng lúc. Mỗi lần chỉ thay một giả thuyết để biết điều kiện nào làm point xuất hiện.

---

## 2. Xác nhận đúng server và đúng đích ghi

Một request có thể hợp lệ nhưng gửi đến:
- Host khác: dev, staging hoặc production.
- Port khác sau reverse proxy.
- Database hoặc bucket có tên gần giống.
- Organization khác.
- Retention policy khác.
- Endpoint tương thích v1/v2 trên InfluxDB 3 nhưng client hiểu sai ý nghĩa tham số.

### 2.1. Lập bảng nguồn và đích

| Thuộc tính | Ví dụ | Cần xác minh |
| --- | --- | --- |
| Server URL | https://influx.example.internal:8086 | DNS, TLS, proxy và port |
| Server version | InfluxDB OSS 2.x | Không nhầm v1/v2/v3 |
| Write endpoint | /api/v2/write | Đúng endpoint của version đích? |
| Organization | platform | Đúng org mà token được cấp quyền? |
| Bucket/database | telemetry | Đúng nơi dashboard đọc? |
| Retention policy | autogen | Có bị ghi vào RP khác? |
| Measurement/table | sensors | Đúng tên và chữ hoa/thường? |
| Timestamp precision | s, ms, us, ns | Có trùng với payload? |
| Query language | Flux, InfluxQL hoặc SQL | Đúng sản phẩm và database? |

Đừng dựa vào tên biến môi trường hoặc connection name. Ghi lại URL cuối cùng sau khi cấu hình được resolve, bao gồm proxy, region và path.

### 2.2. Khác biệt đích ghi giữa các thế hệ

| Phiên bản | Khái niệm đích ghi | Endpoint phổ biến | Query data source |
| --- | --- | --- | --- |
| InfluxDB 1.x | Database + retention policy (RP) | POST /write?db=...&rp=... | Database/RP + measurement |
| InfluxDB 2.x | Organization + bucket | POST /api/v2/write?org=...&bucket=... | Bucket trong Flux; InfluxQL dùng DBRP mapping |
| InfluxDB 3 Core/Enterprise | Database + table | POST /api/v3/write_lp?db=... | Database + table trong SQL/InfluxQL |
| InfluxDB 3 API tương thích v1 | db là database; rp chỉ để tương thích | POST /write?db=... | Database + table |
| InfluxDB 3 API tương thích v2 | bucket được ánh xạ thành database | POST /api/v2/write?bucket=... | Database + table |

Trên InfluxDB 3 Core, tham số org của API v2-compatible không phải nơi chọn database; tham số bucket được dùng làm tên database. Vì vậy, client cũ có thể gửi org=platform và bucket=telemetry, nhưng dữ liệu được định tuyến theo database telemetry.

### 2.3. Kiểm tra resource đích

**InfluxDB 1.x**

~~~sql
SHOW DATABASES;
SHOW RETENTION POLICIES ON "metrics";
SHOW MEASUREMENTS ON "metrics";
~~~

Xác nhận database và RP mà ứng dụng đang ghi. Nếu bỏ tham số rp ở API v1, InfluxDB dùng RP mặc định của database.

**InfluxDB 2.x**

~~~bash
influx bucket list --org "platform"
~~~

Đối chiếu tên bucket, ID và retention period. Nếu có hai organization cùng chứa bucket telemetry, query phải dùng đúng organization/token.

**InfluxDB 3 Core**

Database chứa các table; table tương đương measurement ở các thế hệ trước. Chọn đúng database khi chạy influxdb3 query hoặc API query. Kiểm tra table name bằng query catalog/Explorer phù hợp với version đang chạy.

### 2.4. Token ghi và token đọc là hai việc riêng

Token write không nhất thiết có quyền read. Trường hợp write thành công nhưng dashboard không thấy dữ liệu có thể do:
- Ứng dụng ghi dùng token A.
- Dashboard đọc dùng token B.
- Token B không có quyền read trên bucket/database.
- Data source trỏ sang instance khác.
- Query API trả lỗi auth nhưng dashboard chỉ hiển thị panel rỗng.

Với InfluxDB 2.x, kiểm tra quyền read/write theo organization và bucket. Với InfluxDB 3, kiểm tra quyền token trên database. Không dùng token quản trị rộng chỉ để che khuất lỗi cấu hình quyền.

---

## 3. Đọc HTTP response: 204 không giống 400, 422 hoặc timeout

Luôn ghi lại status code, response body, request ID nếu có và thời điểm gửi. Không chỉ ghi log kiểu write ok.

### 3.1. InfluxDB 1.x và InfluxDB 2.x

| HTTP status | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| 204 No Content | Batch đã ghi thành công | Query thô, kiểm tra đích và timestamp |
| 400 Bad Request | Line Protocol sai cú pháp; batch bị từ chối | Đọc dòng lỗi, kiểm tra escaping và field syntax |
| 401 Unauthorized | Thiếu/sai token hoặc token không đủ quyền | Kiểm tra Authorization header và scope |
| 404 Not Found | Organization/bucket/database hoặc resource không tồn tại | Xác minh endpoint và tên resource |
| 413 Request Entity Too Large | Payload vượt giới hạn | Giảm batch size |
| 422 Unprocessable Entity | Batch có point bị từ chối vì lỗi ngữ nghĩa, schema hoặc retention; có thể đã ghi một phần | Đọc response body, không kết luận toàn batch thất bại |
| 500 Internal Server Error | Lỗi phía server | Kiểm tra log server |
| 503 Service Unavailable | Server tạm thời không nhận write | Tuân theo Retry-After, retry có backoff |

Trong InfluxDB OSS 2.x, 204 nghĩa là toàn bộ request data đã được ingest và queryable. 422 có thể có nghĩa một số point đã được ghi còn các point khác bị từ chối. Response body chứa thông tin rejected points.

Khi gặp 422, lưu response body và tách batch để xác định dòng nào bị từ chối. Nếu ứng dụng chỉ log HTTP request failed, có thể bỏ sót phần dữ liệu đã ghi thành công.

### 3.2. InfluxDB 3 Core native write API

Với endpoint POST /api/v3/write_lp:

| HTTP status | Ý nghĩa |
| --- | --- |
| 204 No Content | Toàn bộ dữ liệu trong batch đã được ghi và queryable |
| 400 Bad Request | Một phần hoặc toàn bộ dòng bị từ chối; mặc định accept_partial=true, nên các dòng hợp lệ vẫn được ghi |
| 401 Unauthorized | Header/token thiếu, sai hoặc không đủ quyền |
| 403 Forbidden | Bị từ chối quyền truy cập |
| 413 Request Entity Too Large | Payload quá lớn |
| 422 Unprocessable Entity | Vượt giới hạn schema, ví dụ số database/table/column/tag column/field |

Điểm dễ nhầm: 400 từ native v3 /api/v3/write_lp mặc định có thể là partial write. Response body có thông tin rejected lines. Nếu đặt accept_partial=false, server từ chối cả batch khi có dòng không hợp lệ.

### 3.3. InfluxDB 3 với API tương thích v1/v2

Trên InfluxDB 3 Core:
- POST /api/v2/write dùng bucket làm tên database và không hỗ trợ partial writes. Nếu có dòng sai, toàn batch bị từ chối; tham số accept_partial bị bỏ qua.
- POST /write dùng db làm tên database và cũng không hỗ trợ partial writes.
- Nếu cần partial write, dùng native /api/v3/write_lp và đọc accept_partial cùng response body.

Không dùng chung quy tắc xử lý 400 cho mọi endpoint v3. Trước khi sửa retry logic, xác nhận request gọi /api/v3/write_lp, /api/v2/write hay /write.

### 3.4. Timeout không chứng minh request chưa được ghi

Nếu client timeout hoặc mất kết nối sau khi gửi request:
- Server có thể chưa nhận request.
- Server có thể đang xử lý.
- Server có thể đã ghi dữ liệu nhưng response không về được client.
- Proxy/load balancer có thể timeout trong khi backend vẫn tiếp tục.

Với InfluxDB 3 Clustered, gateway timeout có thể xảy ra sau khi một phần hoặc toàn bộ dữ liệu đã ingest. Trước khi replay batch, query theo timestamp và tag identity để xác định request trước có để lại dữ liệu hay không.

Retry phải có backoff và jitter. Nếu replay dùng cùng timestamp và cùng tag set, hãy hiểu duplicate-point semantics của version đích trước khi cho rằng ghi lại sẽ cập nhật giá trị cũ.

---

## 4. Kiểm tra timestamp và precision

InfluxDB lưu timestamp theo UTC. Timestamp trong Line Protocol là Unix epoch; API phải biết đơn vị của con số đó.

Ví dụ cùng một thời điểm có thể biểu diễn bằng:

| Precision | Ví dụ cho cùng thời điểm |
| --- | --- |
| Giây (s) | 1765101600 |
| Milli giây (ms) | 1765101600000 |
| Micro giây (us) | 1765101600000000 |
| Nano giây (ns) | 1765101600000000000 |

Các số trên chỉ đúng khi request khai báo precision tương ứng.

### 4.1. Precision không khớp payload

Giả sử client gửi:

~~~text
sensors,site=factory-a temperature=25.5 1765101600
~~~

Nếu request khai báo precision=ns, server hiểu 1765101600 là nanosecond kể từ Unix epoch, tức dữ liệu nằm gần năm 1970. Request vẫn có thể hợp lệ và được ghi, nhưng dashboard đang xem thời gian hiện tại sẽ không thấy point.

Ngược lại, nếu gửi số nanosecond nhưng khai báo precision=s, timestamp sẽ bị diễn giải như số giây và có thể vượt giới hạn timestamp hoặc nằm ở thời điểm không mong muốn.

### 4.2. Quy tắc mặc định theo API

| API | Precision mặc định | Precision được hỗ trợ |
| --- | --- | --- |
| InfluxDB 1.x /write | Nanosecond (ns) | n, u, µ, ms, s, m, h |
| InfluxDB 2.x /api/v2/write | Nanosecond (ns) | ns, us, ms, s |
| InfluxDB 3 /api/v3/write_lp | auto theo magnitude timestamp | nanosecond, microsecond, millisecond, second, auto |
| InfluxDB 3 API tương thích v1/v2 | Nanosecond nếu không chỉ định | Dùng precision tường minh phù hợp API |

Với endpoint native v3, auto detection dựa trên magnitude timestamp. Dù vậy, khi tích hợp production nên khai báo precision rõ ràng để tránh một nguồn gửi số giây còn nguồn khác gửi millisecond mà hệ thống không phát hiện được.

### 4.3. Ví dụ ghi v2 với precision giây

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=platform&bucket=telemetry&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61 1765101600'
~~~

Điểm dữ liệu được gắn timestamp 2025-12-07T10:00:00Z. Nếu bỏ precision=s, API v2 mặc định hiểu timestamp là nanosecond.

### 4.4. Ví dụ ghi v3 với precision giây

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=second" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61 1765101600'
~~~

Native v3 API cũng có thể dùng precision=auto, nhưng ví dụ cố ý khai báo second để request tự mô tả chính xác đơn vị timestamp.

### 4.5. Kiểm tra clock và timezone

Nếu Line Protocol không có timestamp, InfluxDB dùng thời gian của host server theo UTC. Với Telegraf, output v3 có tùy chọn omit_timestamp; khi bật, server gán thời gian ingest thay vì timestamp quan sát của metric.

Kiểm tra:
- NTP trên sensor, host Telegraf và server.
- Clock drift giữa các máy.
- Timestamp có bị convert local time thành UTC hai lần không.
- Timestamp có bị parse thành milliseconds nhưng gửi dưới dạng seconds không.
- Telegraf có đang giữ timestamp gốc hay bỏ timestamp để dùng thời điểm ingest không.

Dữ liệu thường được lưu theo UTC. Giao diện có thể hiển thị theo timezone của browser; lệch giờ trên biểu đồ không nhất thiết là sai dữ liệu.

---

## 5. Kiểm tra Line Protocol và schema

Một request có thể đến đúng server nhưng một số dòng không hợp lệ do sai cú pháp hoặc kiểu dữ liệu.

### 5.1. Cấu trúc một point

Line Protocol có dạng:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Trong InfluxDB 3, phần measurement được gọi là table; ý nghĩa tương đương về mặt định danh dữ liệu.

Ví dụ hợp lệ:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61i,online=true 1765101600
~~~

Kiểm tra:
- Measurement/table có đúng tên không?
- Tag set có đúng key/value không?
- Field set có ít nhất một field không?
- String field value có được đặt trong dấu ngoặc kép không?
- Integer có dùng hậu tố i khi cần giữ kiểu integer không?
- Boolean có bị đặt trong dấu ngoặc kép thành string không?
- Dấu phẩy, dấu cách và dấu = trong tên/tag đã được escape chưa?
- Timestamp có nằm đúng vị trí sau field set không?

### 5.2. Phân biệt tag và field khi query

Với line protocol:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5,humidity=61i 1765101600
~~~

- site và sensor_id là tags.
- temperature và humidity là fields.
- time là timestamp.
- sensors là measurement/table.

Nếu dashboard lọc sensor_id như field trong Flux hoặc InfluxQL, query có thể không trả kết quả. Ngược lại, lọc temperature như tag cũng sai.

### 5.3. Chữ hoa/thường và tên cột

Tên measurement/table, tag key/value và field key có thể phân biệt chữ hoa/thường, đặc biệt trong InfluxDB 3. Các tên sau không nhất thiết là một:
- sensor_id
- Sensor_ID
- sensorId

So sánh chính xác tên được ghi và tên query. Nếu có khoảng trắng hoặc ký tự đặc biệt, kiểm tra escaping trong Line Protocol và quoting trong ngôn ngữ query.

### 5.4. Field type conflict

Một field có thể bị ghi với kiểu khác nhau:
- Lúc đầu temperature=25.5 là float.
- Sau đó ứng dụng gửi temperature="25.5" là string.
- Hoặc Telegraf đổi serializer/type sau một lần nâng cấp.

InfluxDB 1.x/2.x có quy tắc field type theo shard; xung đột kiểu có thể khiến point bị từ chối trong shard đang chứa kiểu cũ. InfluxDB 3 cũng có kiểm tra kiểu dữ liệu/schema và có thể từ chối field không tương thích.

Để xác minh:
1. Đọc response body của batch lỗi.
2. Kiểm tra field key và kiểu dữ liệu thực tế.
3. So sánh với dữ liệu đã ghi trước đó.
4. Không đổi kiểu field trực tiếp trong production mà chưa đánh giá schema migration.
5. Nếu cần kiểu mới, cân nhắc field key mới hoặc measurement/table mới theo kế hoạch dữ liệu.

### 5.5. Duplicate point có thể làm bạn tưởng dữ liệu mới không xuất hiện

Point identity dựa trên measurement/table, tag set và timestamp. Field set không làm point trở thành một identity mới.

Ví dụ hai lần ghi:

~~~text
sensors,site=factory-a,sensor_id=s-01 temperature=25.5 1765101600
sensors,site=factory-a,sensor_id=s-01 temperature=26.0 1765101600
~~~

Trong InfluxDB 1.x/2.x, field set được hợp nhất; khi cùng field bị ghi lại, giá trị mới ghi sẽ thắng theo quy tắc duplicate point của TSM.

Trong InfluxDB 3 Core, duplicate point cũng có thể hợp nhất field set, nhưng giá trị của field bị ghi trùng không được bảo đảm theo thứ tự request. Không dùng cùng (table, tags, timestamp) để ghi đè trạng thái mới; hãy dùng timestamp duy nhất cho mỗi event/observation hoặc thiết kế append-only.

Nếu sensor luôn gửi timestamp cố định, query last() có thể không cho thấy trạng thái mới như mong đợi. Kiểm tra timestamp và tag set trước khi kết luận dữ liệu đã mất.

---

## 6. Query thô trước, rồi mới áp filter

Một dashboard có thể trả panel rỗng dù dữ liệu đã nằm trong database vì query đang lọc sai:
- Sai bucket/database.
- Sai measurement/table.
- Sai field.
- Sai tag key/value.
- Sai time range.
- Sai group/aggregation.
- Sai retention policy hoặc DBRP mapping.
- Sai timezone hoặc timestamp đang ở tương lai/quá khứ.

### 6.1. Quy tắc query rộng nhưng có giới hạn an toàn

Bắt đầu bằng query:
- Chọn đúng data source.
- Chọn đúng measurement/table.
- Time range đủ bao phủ timestamp dự kiến.
- Chưa lọc tag/field nếu không cần.
- Giới hạn số dòng để tránh scan quá lớn.

Sau khi thấy point, thêm từng điều kiện và kiểm tra ngay khi điều kiện nào làm kết quả biến mất.

### 6.2. InfluxDB 1.x: InfluxQL

Ví dụ kiểm tra dữ liệu thô:

~~~sql
SELECT *
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

Nếu có dữ liệu, thu hẹp theo tag:

~~~sql
SELECT "temperature", "humidity"
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
  AND "site" = 'factory-a'
  AND "sensor_id" = 's-01'
LIMIT 20;
~~~

Tag value trong InfluxQL phải được đặt trong dấu nháy đơn. Dùng double quotes cho identifier/field key. Một tag filter viết sai kiểu quote có thể không trả dữ liệu mà không tạo lỗi cú pháp rõ ràng.

Kiểm tra RP:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
SELECT * FROM "metrics"."autogen"."sensors"
WHERE time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

Nếu query không chỉ rõ RP, InfluxQL dùng RP mặc định theo database context. Dữ liệu có thể đã ghi vào RP khác.

### 6.3. InfluxDB 2.x: Flux

Bắt đầu từ bucket và time range:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "sensors")
    |> limit(n: 20)
~~~

Sau khi thấy dữ liệu, thêm field và tag filters:

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> limit(n: 20)
~~~

Trong Flux:
- from(bucket:) chọn bucket.
- range() bắt buộc xác định khoảng thời gian.
- _measurement là measurement.
- _field là field key.
- _value là giá trị của field đang được truy vấn.
- Tag columns như site, sensor_id được lọc bằng giá trị tag.

Nếu query đầu tiên có kết quả nhưng query thứ hai rỗng, bỏ lần lượt _field, site, sensor_id để tìm điều kiện sai.

### 6.4. InfluxDB 2.x: InfluxQL qua DBRP mapping

Nếu ứng dụng hoặc dashboard vẫn dùng InfluxQL, xác minh DBRP mapping trỏ đúng bucket. Tên database và retention policy trong InfluxQL không tự động đồng nghĩa với mọi bucket cùng tên.

~~~sql
SELECT *
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

Nếu query InfluxQL không thấy dữ liệu nhưng Flux từ bucket có dữ liệu, kiểm tra DBRP mapping và context database/RP trước khi sửa write path.

### 6.5. InfluxDB 3 Core/Enterprise: SQL

Query đúng database, table và time:

~~~sql
SELECT *
FROM sensors
WHERE
    time >= '2025-12-07T09:00:00Z'
    AND time < '2025-12-07T11:00:00Z'
LIMIT 20;
~~~

Sau đó thêm tag filter:

~~~sql
SELECT time, site, sensor_id, temperature, humidity
FROM sensors
WHERE
    time >= '2025-12-07T09:00:00Z'
    AND time < '2025-12-07T11:00:00Z'
    AND site = 'factory-a'
    AND sensor_id = 's-01'
ORDER BY time
LIMIT 20;
~~~

Trong InfluxDB 3:
- Database được chọn qua connection, CLI hoặc API.
- FROM sensors chọn table.
- Measurement cũ tương đương table.
- Tags và fields là các cột.
- Timestamp nằm trong cột time.

Nếu query không có time predicate, có thể quét lượng dữ liệu lớn hoặc bị giới hạn theo sản phẩm. Luôn dùng time bounds trong quá trình chẩn đoán.

### 6.6. InfluxDB 3 Core/Enterprise: InfluxQL

InfluxDB 3 hỗ trợ InfluxQL cho workload tương thích, nhưng cần xác minh đúng database và feature support.

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
  time >= '2025-12-07T09:00:00Z'
  AND time < '2025-12-07T11:00:00Z'
  AND "site" = 'factory-a'
LIMIT 20;
~~~

Nếu SQL trả dữ liệu nhưng InfluxQL không trả, kiểm tra database/RP naming convention và các giới hạn feature của InfluxQL trên edition/version đích.

---

## 7. Kiểm tra time range, timezone và dashboard

Một point có thể tồn tại nhưng nằm ngoài time picker của dashboard.

### 7.1. Time range tương đối có thể loại dữ liệu hợp lệ

Ví dụ dashboard đang chọn Last 15 minutes, nhưng point được ghi với timestamp:
- Của ngày hôm trước.
- Của một tuần trước.
- Ở tương lai do precision sai.
- Theo giờ local nhưng bị hiểu thành UTC.
- Theo timestamp event cũ hơn thời điểm ingest.

Query range(start: -15m) hoặc time >= now() - 15m sẽ không trả point đó.

Thử time range tuyệt đối bao quanh timestamp đã biết trước khi dùng time range tương đối.

### 7.2. InfluxQL có mặc định time range riêng

Với InfluxQL, nhiều SELECT không có time condition có time range rất rộng. Nhưng SELECT có GROUP BY time() mặc định có upper bound là now(). Nếu point nằm trong tương lai, query aggregate có thể không trả point đó cho tới khi thời gian server tiến tới timestamp.

Để kiểm tra future data, đặt cả lower bound và upper bound rõ ràng trong WHERE. Không dùng now() làm giới hạn trên nếu đang điều tra timestamp tương lai.

### 7.3. UTC và timezone hiển thị

InfluxDB lưu timestamp theo UTC. Dashboard có thể hiển thị local timezone:
- Dữ liệu 10:00 UTC có thể hiện 17:00 tại UTC+7.
- Nếu client đã cộng 7 giờ trước khi gửi rồi dashboard lại chuyển timezone, người dùng có thể thấy lệch 7 giờ.
- Nếu timestamp không có Z hoặc offset rõ ràng, parser của ứng dụng có thể hiểu theo timezone local.

Dùng RFC3339 có Z hoặc offset rõ ràng khi tạo timestamp tuyệt đối. So sánh epoch value trong query result thay vì chỉ nhìn nhãn giờ của browser.

### 7.4. Dashboard và panel filters

Nếu query thô trả dữ liệu nhưng panel trống, kiểm tra:
- Data source URL, organization, bucket/database.
- Dashboard time picker và timezone.
- Panel query có thêm site, host, environment hoặc template variable không.
- Variable có đang chọn giá trị cũ hoặc giá trị rỗng không.
- Panel có filter theo measurement/table hoặc field khác không.
- Transformation có loại bỏ row/null không.
- Query có giới hạn LIMIT/top-N hoặc pagination không.
- Refresh interval và cache của dashboard.

Mở query inspector hoặc xem request thực tế mà dashboard gửi. Không chỉ nhìn query editor vì template variable có thể được thay bằng giá trị khác khi chạy.

---

## 8. Kiểm tra retention và thời điểm dữ liệu hết hạn

Retention có thể khiến dữ liệu cũ không query được dù request ghi từng thành công.

### 8.1. InfluxDB 1.x

Mỗi database có retention policies. Khi ghi không chỉ rõ RP, server dùng RP mặc định. Nếu RP quá ngắn hoặc query nhầm RP, point có thể không còn xuất hiện.

~~~sql
SHOW RETENTION POLICIES ON "metrics";
~~~

Kiểm tra RP mặc định, duration, shard group duration và measurement có được ghi vào RP dự kiến không.

### 8.2. InfluxDB 2.x

Bucket có retention period. Retention enforcement service kiểm tra và xóa các shard groups đã hết hạn theo chu kỳ. Dữ liệu cũ hơn retention period có thể vẫn query được cho đến khi shard group bị xóa; không dựa vào việc chưa bị xóa vật lý để thiết kế query.

~~~bash
influx bucket list --org "platform"
~~~

Đối chiếu retention period của bucket thực tế với timestamp của point.

### 8.3. InfluxDB 3 Core

Retention của database được áp dụng tại thời điểm query: point có timestamp vượt retention period sẽ bị lọc khỏi kết quả, ngay cả khi dữ liệu có thể vẫn còn trong storage trước khi service xóa hoàn toàn.

Một khác biệt quan trọng:
- InfluxDB 1.x/2.x: retention 0d mang ý nghĩa retention vô hạn.
- InfluxDB 3 Core: retention 0d đánh dấu dữ liệu hết hạn ngay ở query time; dùng none để biểu thị retention vô hạn.

Nếu migration từ v2 sang v3, đừng sao chép cấu hình 0d mà không kiểm tra semantics. Retention của InfluxDB 3 Core được thiết lập khi tạo database và không thể thay đổi sau đó; cần xác minh database đích trước khi chuyển dữ liệu.

### 8.4. Point được ghi với timestamp cũ

Retention dựa trên timestamp của point, không dựa trên thời điểm client gửi request. Một request vừa gửi hôm nay nhưng mang timestamp của hai năm trước vẫn có thể bị coi là dữ liệu hết hạn nếu database/bucket retention không cho phép.

Đây là trường hợp thường gặp khi replay dữ liệu lịch sử hoặc import file cũ.

---

## 9. Kiểm tra Telegraf: input đã thu thập chưa, output có ghi đúng nơi không?

Telegraf có thể thu thập metric thành công nhưng output plugin:
- Ghi vào URL khác.
- Ghi vào bucket/database khác.
- Bị filter loại metric.
- Giữ metric trong buffer vì write lỗi.
- Đã đầy buffer và drop metric cũ.
- Gửi đến nhiều output khác nhau với filter riêng.

### 9.1. Xác định output plugin theo phiên bản

| Đích | Telegraf output plugin | Cấu hình đích chính |
| --- | --- | --- |
| InfluxDB 1.x | outputs.influxdb | urls, database, retention_policy, credentials |
| InfluxDB 2.x | outputs.influxdb_v2 | urls, token, organization, bucket |
| InfluxDB 3.x | outputs.influxdb_v3 | urls, token, database |

Plugin outputs.influxdb_v3 được giới thiệu từ Telegraf 1.38.0. Nếu chạy Telegraf cũ, không giả định plugin này có sẵn.

### 9.2. Kiểm tra cấu hình v2

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "LOAD_FROM_SECRET_STORE"
  organization = "platform"
  bucket = "telemetry"

  # Nếu dùng bucket_tag, giá trị tag có thể quyết định bucket.
  # bucket_tag = "destination_bucket"
~~~

Nếu có bucket_tag, metric chứa tag đó có thể được route sang bucket tương ứng thay vì bucket mặc định. Khi một số measurement xuất hiện còn measurement khác biến mất, kiểm tra bucket routing theo từng metric.

### 9.3. Kiểm tra cấu hình v3

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "LOAD_FROM_SECRET_STORE"
  database = "telemetry"

  # Nếu bật database_tag, tag này quyết định database.
  # database_tag = "destination_database"

  # Giữ timestamp quan sát của metric.
  omit_timestamp = false

  # Đồng bộ WAL trước khi xác nhận write.
  sync = true
~~~

Nếu database_tag được cấu hình, database của metric có thể được chọn từ tag đó. Nếu omit_timestamp=true, server gán timestamp ingest; semantics chuyển từ thời điểm đo sang thời điểm nhận.

sync=false giảm latency nhưng tăng rủi ro mất dữ liệu vì Telegraf không đợi WAL persistence đồng bộ hoàn tất. Không dùng để xử lý sự cố mất dữ liệu quan trọng chỉ nhằm làm log write phản hồi nhanh hơn.

### 9.4. Kiểm tra output filters và processors

Tìm các tùy chọn:
- namepass / namedrop.
- tagpass / tagdrop.
- fieldpass / fielddrop.
- tagexclude / taginclude.
- Processor rename, regex, enum, converter, override.
- name_override, name_prefix, name_suffix.
- Nhiều output plugin cùng lúc, mỗi output có filter riêng.

Một processor có thể đổi measurement, tag hoặc field name. Dashboard tiếp tục query tên cũ nên panel trống dù Telegraf đã ghi dữ liệu dưới tên mới.

### 9.5. Buffer và retry

Mỗi Telegraf output plugin có buffer riêng. Khi write thất bại, batch vẫn nằm trong buffer và được retry ở lần flush sau. Nếu buffer đầy, Telegraf có thể drop metric cũ để dành chỗ cho metric mới.

Kiểm tra:
- Log output plugin.
- metric_batch_size.
- flush_interval.
- metric_buffer_limit.
- buffer_strategy nếu cần persist buffer ra disk.
- Lỗi timeout, TLS, token và HTTP response.
- Telegraf có khởi động được output plugin hay không.

Input thành công không chứng minh output đã gửi metric tới InfluxDB.

### 9.6. Kiểm tra một lần chạy thực tế

Trong môi trường thử nghiệm, chạy Telegraf với config đúng và chế độ chạy một lần để quan sát quá trình flush output:

~~~bash
telegraf --config /etc/telegraf/telegraf.conf --once --debug
~~~

Kiểm tra log output plugin và query đúng database/bucket sau khi lệnh hoàn tất. Nếu dùng secret store, đảm bảo service account chạy Telegraf có quyền đọc secret.

---

## 10. Phân biệt “đã ingest” với “đã nhìn thấy trong query”

### 10.1. InfluxDB 2.x write là đồng bộ

Với InfluxDB OSS 2.x, response status thể hiện kết quả cuối của write request; dữ liệu được ingest thành công là queryable. Nếu nhận 204 mà query vẫn không thấy, ưu tiên kiểm tra:
- Sai org/bucket.
- Timestamp precision.
- Time range.
- Measurement/field/tag filter.
- Retention.
- Duplicate point identity.

Không chờ tùy ý nhiều phút với giả định dữ liệu chỉ chưa flush rồi mới kiểm tra nguyên nhân định tuyến/query.

### 10.2. InfluxDB 3 Core write và WAL sync

Với native v3 API, mặc định no_sync=false chờ WAL synchronization trước khi response thành công. Nếu đặt no_sync=true, server có thể trả response sớm hơn nhưng chưa có cùng mức đảm bảo durability; lỗi cú pháp hoặc type conflict có thể bị che khuất.

Nếu CLI dùng --no-sync hoặc Telegraf v3 output đặt sync=false, xác minh cấu hình này trước khi dùng response nhanh làm bằng chứng dữ liệu đã được bảo vệ bền vững.

### 10.3. Đừng dùng log client thay cho query xác nhận

Bằng chứng tốt nhất cho việc point đã hiển thị là:
1. HTTP response đúng theo endpoint.
2. Query trực tiếp bằng đúng database/bucket.
3. Time range chứa timestamp của point.
4. Filter tối thiểu trả về đúng measurement/tag/field.
5. Query bằng token đọc giống data source của dashboard cũng trả dữ liệu.

---

## 11. Duplicate point, retry và thứ tự ghi

Khi request timeout, ứng dụng có thể retry. Nếu retry cùng measurement/table, tag set và timestamp, server nhận một point có identity trùng.

### 11.1. InfluxDB 1.x/2.x

Trong TSM, duplicate point có cùng measurement, tag set và timestamp. Field set được hợp nhất; nếu cùng field được ghi lại, giá trị mới ghi sẽ thắng theo quy tắc duplicate point.

Nếu hai client ghi cùng identity:
- Field của client A có thể bị field client B ghi đè.
- Hai batch retry có thể tạo ra giá trị cuối khác với thứ tự event nghiệp vụ.
- Một field khác được thêm vào có thể xuất hiện cùng point, làm người đọc tưởng cả hai event đã được giữ riêng.

### 11.2. InfluxDB 3 Core

Trong InfluxDB 3 Core, cùng table, tag set và timestamp vẫn là duplicate point. Field sets được hợp nhất, nhưng nếu cùng field bị ghi nhiều lần, giá trị được giữ lại không được bảo đảm theo thứ tự request. Không dựa vào việc đợi vài giây rồi ghi lại cùng timestamp để ép giá trị mới thắng.

Nếu cần lịch sử thay đổi trạng thái:
- Ghi mỗi event bằng timestamp duy nhất.
- Dùng event ID/sequence làm tag nếu đó là dimension truy vấn phù hợp.
- Query bản ghi mới nhất theo thời gian.
- Không thêm field version rồi kỳ vọng nó làm point identity khác; field không tham gia identity.

### 11.3. Retry an toàn

- Dùng timestamp ổn định cho cùng một event khi retry.
- Ghi event ID/sequence ở tầng ứng dụng để đối soát.
- Tránh tạo hai event khác nhau có cùng timestamp và cùng tags.
- Với InfluxDB 3, dùng append-only pattern khi cần bảo toàn từng thay đổi.
- Kiểm tra dữ liệu trước khi replay batch sau timeout.
- Thiết kế idempotency ở tầng producer thay vì dựa vào overwrite semantics.

---

## 12. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| HTTP 204 nhưng query rỗng | Sai database/bucket hoặc time range | Query đúng đích, time bounds tuyệt đối |
| HTTP 422 ở v2 | Partial write hoặc field/schema/retention violation | Đọc response body, tách rejected lines |
| HTTP 400 ở v3 /api/v3/write_lp | Partial write hoặc toàn batch bị từ chối | Đọc accept_partial và rejected lines |
| HTTP 400 ở v3 /api/v2/write | Toàn batch bị từ chối | Kiểm tra từng line; endpoint không partial write |
| Point xuất hiện ở năm 1970 | Gửi epoch seconds nhưng precision là ns | Kiểm tra timestamp magnitude và precision |
| Point nằm trong tương lai | Gửi ns nhưng khai báo seconds hoặc timezone sai | Đọc raw timestamp và chuyển đổi UTC |
| Query thô có dữ liệu, panel không có | Dashboard filter/variable/time picker | Xem query thực tế và panel inspector |
| Một số sensor có, số khác mất | Tag filter hoặc bucket/database tag routing | Query không filter; kiểm tra từng tag |
| Dữ liệu mất sau vài ngày | Retention/RP/bucket policy | Kiểm tra retention và timestamp point |
| Dữ liệu mới ghi nhưng giá trị cũ vẫn hiện | Duplicate identity hoặc same timestamp | So sánh measurement/table + tags + time |
| Field không xuất hiện | Field key sai, type conflict hoặc filter | Query SELECT * hoặc Flux bỏ _field filter |
| Telegraf input có metric nhưng DB không có | Output filter, buffer hoặc output sai URL | Debug output, kiểm tra buffer và endpoint |
| Chỉ một measurement bị thiếu | namepass, namedrop, rename/processor | Kiểm tra output filters và measurement name |
| Data source API trả rỗng nhưng query CLI có | Token, org, bucket hoặc database khác | Dùng cùng endpoint/token và query |
| Query aggregate rỗng nhưng raw query có | GROUP BY time(), fill hoặc upper bound | Query raw, kiểm tra time buckets |
| Ghi lại sau timeout làm dữ liệu thay đổi khó đoán | Retry trùng timestamp, đặc biệt trên v3 | Kiểm tra duplicate semantics và event ID |
| InfluxDB 3 báo 404 | Database/resource name không đúng | Kiểm tra db/bucket mapping |
| Telegraf drop metrics khi server ngắt | Output buffer đầy | Kiểm tra buffer limit, retry và disk buffer |
| Dữ liệu chỉ xuất hiện sau refresh | Dashboard cache/refresh interval | Query trực tiếp và kiểm tra panel refresh |

---

## 13. Runbook chẩn đoán từng bước

Thực hiện trên một point đại diện đã biết: measurement/table, tag set, field key, giá trị, timestamp và precision.

### Bước 1 — Ghi lại request

Lưu:
- URL cuối cùng.
- HTTP method và endpoint.
- Query parameters.
- Organization/bucket/database/RP.
- Timestamp và precision.
- HTTP status và response body.
- Thời điểm request và client host.

Không ghi token thật vào log. Thay bằng tên secret hoặc token fingerprint.

### Bước 2 — Xác nhận resource đích

- InfluxDB 1.x: database và RP.
- InfluxDB 2.x: organization và bucket.
- InfluxDB 3: database và table.
- Telegraf: output plugin và routing tag nếu có.

Nếu resource sai, sửa đích ghi hoặc sửa query để đọc đúng resource; không tạo thêm database/bucket trùng tên một cách vội vàng.

### Bước 3 — Đọc status và rejected lines

- 204: toàn batch được xác nhận theo endpoint.
- 422 v2: tìm rejected points.
- 400 v3 native: đọc accept_partial và rejected lines.
- 400 v3 compatibility: toàn batch bị từ chối.
- 401/403: kiểm tra token và quyền.
- 404: kiểm tra resource và route.
- 503: kiểm tra retry/backoff.
- Timeout: query kiểm tra trước khi replay.

### Bước 4 — Kiểm tra timestamp

Chuyển timestamp thành UTC để xác nhận point nằm ở đâu. Kiểm tra precision và clock source. Nếu point ở 1970 hoặc tương lai, sửa precision/clock trước khi sửa dashboard.

### Bước 5 — Query raw data

Dùng query có:
- Đúng database/bucket.
- Đúng table/measurement.
- Time range tuyệt đối bao quanh point.
- Không lọc tag/field lúc đầu.
- Giới hạn số dòng.

Nếu raw query trả dữ liệu, chuyển sang bước 6. Nếu raw query không trả dữ liệu, tiếp tục kiểm tra đích, timestamp, retention, rejected lines và duplicate identity.

### Bước 6 — Thêm filter từng điều kiện

Thêm lần lượt:
1. Field.
2. Tag.
3. Measurement/table.
4. Aggregation.
5. Dashboard variable.

Điều kiện nào làm point biến mất là nơi cần kiểm tra tiếp. So sánh chính xác chữ hoa/thường và kiểu dữ liệu.

### Bước 7 — Kiểm tra retention

Đối chiếu timestamp point với retention của database/bucket/RP. Với InfluxDB 3 Core, nhớ rằng dữ liệu hết retention bị lọc khỏi query ngay cả khi storage chưa xóa xong.

### Bước 8 — Kiểm tra Telegraf

Xác nhận:
- Input plugin thu metric.
- Processor không đổi tên/loại metric.
- Output filter không drop metric.
- URL, token và bucket/database đúng.
- Output buffer không đầy.
- Không bật omit_timestamp hoặc sync=false ngoài ý muốn.

### Bước 9 — Kiểm tra dashboard

Dùng đúng data source, cùng time range và token đọc. Tắt filter/variable lần lượt. Kiểm tra cache, refresh và transformation.

### Bước 10 — Ghi kết luận

Mỗi sự cố cần ghi:
- Root cause.
- Bằng chứng (response/query/log).
- Phạm vi dữ liệu bị ảnh hưởng.
- Khoảng thời gian thiếu dữ liệu.
- Cách phục hồi/backfill nếu có.
- Thay đổi phòng ngừa.
- Cách xác nhận dashboard đã hiển thị lại.

---

## 14. Bài thực hành: write trả 204 nhưng Grafana không có điểm

Giả sử:
- InfluxDB OSS 2.x tại http://localhost:8086.
- Organization platform.
- Bucket telemetry.
- Measurement sensors.
- Tag site=factory-a, sensor_id=s-01.
- Field temperature.
- Timestamp 1765101600 (giây).

### Bước 1 — Ghi point với precision chính xác

~~~bash
curl -i --request POST \
  "http://localhost:8086/api/v2/write?org=platform&bucket=telemetry&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensors,site=factory-a,sensor_id=s-01 temperature=25.5 1765101600'
~~~

Kỳ vọng 204 No Content. Ghi lại response và thời điểm thực hiện.

### Bước 2 — Query rộng bằng Flux

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) => r._measurement == "sensors")
    |> limit(n: 20)
~~~

Nếu có point, timestamp nằm đúng time range và write path hoạt động.

### Bước 3 — Thêm field/tag filters

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2025-12-07T09:00:00Z,
        stop: 2025-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
~~~

Nếu bước 2 có dữ liệu nhưng bước 3 không có, so sánh tên field và tag values.

### Bước 4 — Kiểm tra Grafana

- Data source phải dùng cùng InfluxDB URL.
- Organization là platform.
- Bucket là telemetry.
- Time picker phải bao phủ ngày 2025-12-07.
- Panel query không lọc site hoặc sensor_id sang giá trị khác.
- Query inspector phải cho thấy request đã dùng đúng time range.

### Bước 5 — Kiểm tra giả thuyết precision sai

Nếu request trước đó gửi cùng timestamp nhưng không có precision=s, API v2 mặc định hiểu số là nanosecond. Query time range năm 2025 sẽ không thấy point nằm gần Unix epoch. Ghi một point test mới với precision đúng; không sửa dữ liệu cũ bằng cách chỉ thay time picker.

---

## 15. Bài thực hành: Telegraf thu thập được nhưng output không có dữ liệu

Giả sử Telegraf đã chạy input plugin và metric xuất hiện trong log debug, nhưng bucket không có measurement mong đợi.

### Bước 1 — Kiểm tra output plugin

Với InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "LOAD_FROM_SECRET_STORE"
  organization = "platform"
  bucket = "telemetry"
  timeout = "5s"
~~~

Với InfluxDB 3.x (Telegraf 1.38.0+):

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "LOAD_FROM_SECRET_STORE"
  database = "telemetry"
  omit_timestamp = false
  sync = true
~~~

Không đặt hai plugin cùng lúc trừ khi chủ ý gửi cùng metric đến hai đích.

### Bước 2 — Kiểm tra filter

Tìm namepass, namedrop, tagpass, tagdrop, fieldpass, fielddrop và processor rename. Thử tạm bỏ filter trong môi trường test để xác định metric bị loại ở tầng nào.

### Bước 3 — Kiểm tra output buffer

Xem log retry, buffer limit và thời gian server unreachable. Nếu buffer đã đầy, metric cũ có thể đã bị drop. Tăng buffer hoặc cấu hình disk buffer để chịu outage dài hơn; sau đó query lại theo timestamp thực tế của metric.

### Bước 4 — Kiểm tra routing tag

Nếu dùng bucket_tag hoặc database_tag, query đúng bucket/database mà metric được route tới. Một tag routing có thể làm metric đi vào database khác dù output plugin vẫn ghi thành công.

### Bước 5 — Kiểm tra timestamp

Nếu metric bị ghi bằng timestamp event cũ, query theo time range của event. Nếu omit_timestamp=true, query theo thời điểm ingest. Đảm bảo dashboard dùng đúng giả định thời gian.

---

## 16. Checklist production để tránh sự cố tái diễn

### Write path

- [ ] Ghi log host, endpoint và resource đích.
- [ ] Log HTTP status và response body khi lỗi.
- [ ] Có request/batch ID để đối soát.
- [ ] Precision được khai báo rõ ràng.
- [ ] Timestamp và NTP được kiểm tra.
- [ ] Line Protocol được validate trước khi gửi.
- [ ] Field type ổn định.
- [ ] Retry có backoff/jitter.
- [ ] Timeout được xử lý như trạng thái chưa xác định, không mặc định là chưa ghi.
- [ ] Hiểu duplicate point semantics của version đích.

### Destination và permissions

- [ ] Database/bucket/org/RP đúng.
- [ ] Token write có đúng scope.
- [ ] Token read của dashboard có quyền tương ứng.
- [ ] Telegraf output URL không trỏ nhầm môi trường.
- [ ] Không có bucket/database tag routing ngoài ý muốn.
- [ ] DBRP mapping đúng nếu dùng InfluxQL với v2.

### Query và visibility

- [ ] Có raw query kiểm tra point.
- [ ] Time range bao phủ timestamp.
- [ ] Field/tag filter đúng kiểu và đúng chữ hoa/thường.
- [ ] Aggregation/group không làm mất bucket.
- [ ] Retention phù hợp với timestamp.
- [ ] Dashboard data source đúng URL/org/bucket/database.
- [ ] Dashboard variables và refresh được kiểm tra.
- [ ] Có query kiểm thử sau mỗi thay đổi cấu hình.

### Telegraf

- [ ] Input plugin hoạt động.
- [ ] Output plugin đúng thế hệ.
- [ ] Processor không rename/drop metric ngoài ý muốn.
- [ ] Output filters đã được rà soát.
- [ ] Buffer limit và disk buffer phù hợp outage.
- [ ] Output routing tag được kiểm tra.
- [ ] omit_timestamp và sync được đặt có chủ đích.
- [ ] Có cảnh báo khi buffer gần đầy hoặc output retry kéo dài.

**Ghi nhớ:** Khi write báo thành công nhưng không thấy dữ liệu, đừng bắt đầu bằng việc sửa dashboard. Hãy xác nhận đúng host và resource, đọc response theo đúng endpoint/version, kiểm tra timestamp precision, query thô với time range tuyệt đối, rồi mới thêm filter và kiểm tra giao diện. Đặc biệt, phân biệt 422 partial write của InfluxDB 2.x, 400 partial write mặc định của native v3 /api/v3/write_lp, và 400 reject toàn batch của API tương thích v1/v2 trên InfluxDB 3. Với Telegraf, input đã thu thập không có nghĩa output đã ghi; routing tag, filter và buffer đều có thể làm metric không đến nơi dashboard đang đọc.

## Tài liệu tham khảo chính thức

1. [Troubleshoot issues writing data — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — status code, partial writes, rejected points và precision.
2. [Troubleshoot issues writing data — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — status, rejected lines, precision và write errors.
3. [Write data — InfluxDB 3 Core API](https://docs.influxdata.com/influxdb3/core/api/write-data/) — native /api/v3/write_lp, API tương thích v1/v2, precision và partial-write behavior.
4. [Write data to InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/) — chọn endpoint và Telegraf output plugin theo version.
5. [Line protocol reference — InfluxDB 1 OSS](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — measurement, tags, fields, timestamp, precision và NTP.
6. [Line protocol reference — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — table/tag/field/timestamp, escaping và duplicate points.
7. [Quick start — InfluxDB OSS v2 API](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — endpoint /api/v2/write, org, bucket, token và 204.
8. [Query InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/) — from, range và time-bound queries.
9. [Explore data using InfluxQL — InfluxDB 1 OSS](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — tag filters, time syntax, GROUP BY time và timezone.
10. [Perform a basic SQL query — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — database/table, SELECT và time predicates.
11. [Data retention — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — bucket retention và shard-group enforcement.
12. [Data retention — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — query-time retention filtering và semantics của 0d/none.
13. [Telegraf InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/) — URL, token, organization, bucket và bucket routing.
14. [Telegraf InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — database routing, timestamp và WAL sync.
15. [Write data with Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/) — batch, buffer, retry, drop behavior và output filters.
