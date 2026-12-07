# SHOW MEASUREMENTS, TAG KEYS, FIELD KEYS và lệnh khám phá được hỗ trợ

> **Chương:** InfluxQL. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học hướng dẫn khám phá cấu trúc dữ liệu chuỗi thời gian bằng các metaquery InfluxQL: SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW FIELD KEYS, SHOW TAG VALUES, SHOW SERIES và các lệnh liên quan. Nội dung phân biệt khả năng hỗ trợ giữa InfluxDB 1.x, InfluxDB OSS 2.x qua DBRP compatibility và InfluxDB 3 Core; tập trung vào phạm vi database/measurement, điều kiện lọc, kết quả trả về, giới hạn và cách dùng an toàn trên dữ liệu lớn.

## 1. Mục tiêu và phạm vi

Khi tiếp nhận một database InfluxDB chưa quen thuộc, câu hỏi đầu tiên thường không phải “viết SELECT thế nào?” mà là:

- Database có những measurement nào?
- Measurement nào có tag site, host, sensor?
- Các field nào được lưu và kiểu dữ liệu của chúng là gì?
- Tag sensor đang có những giá trị nào?
- Một measurement có những tổ hợp tag nào (series)?
- Những lệnh khám phá nào thực sự được phiên bản đang chạy hỗ trợ?

InfluxQL có nhóm lệnh **metaquery** bắt đầu bằng SHOW. Các lệnh này trả về thông tin schema hoặc metadata, thay vì các điểm đo như SELECT.

Sau bài này, người học có thể:

1. Dùng đúng SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW FIELD KEYS và hiểu kết quả từng lệnh.
2. Dùng SHOW TAG VALUES để liệt kê giá trị tag có giới hạn và phạm vi rõ ràng.
3. Dùng SHOW SERIES để kiểm tra tổ hợp measurement/tag trong các phiên bản hỗ trợ.
4. Áp dụng FROM, WHERE, regex, LIMIT, OFFSET đúng cú pháp và biết giới hạn của điều kiện.
5. Xác định database context trong 1.x, DBRP mapping trong OSS 2.x và database/table model của 3 Core.
6. Không nhầm lệnh schema exploration với lệnh quản trị hoặc cardinality metaquery chưa được hỗ trợ.

**Phạm vi:** tập trung vào khám phá schema bằng InfluxQL. Bài không đi sâu vào SELECT/aggregate, thiết kế schema, HTTP write API hoặc Flux. Các ví dụ giả định dữ liệu đã tồn tại; mọi lệnh SHOW bên dưới đều dùng để đọc metadata.

## 2. InfluxQL metaquery và mô hình dữ liệu

InfluxQL được xây dựng cho mô hình InfluxDB 1.x:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Database | Không gian chứa measurements và retention policies |
| Retention policy (RP) | Chính sách lưu giữ dữ liệu của database |
| Measurement | Nhóm điểm có cùng loại dữ liệu, tương đương khái niệm table trong mô hình quan hệ |
| Tag key/value | Metadata dạng chuỗi dùng để định danh, lọc và nhóm |
| Field key/value | Giá trị đo hoặc thuộc tính có kiểu float/integer/string/boolean |
| Series | Một measurement kết hợp với một tập tag key/value cụ thể |

Ví dụ line protocol:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2 1796644800000000000
weather,site=hn-01,sensor=th-08 temperature_c=27.1,humidity_pct=70.5 1796644810000000000
cpu,host=app-01,cpu=cpu-total usage_idle=94.8,usage_user=3.2 1796644800000000000
~~~

Từ ba dòng minh họa:

- Measurement: weather, cpu.
- Tag keys: site, sensor, host, cpu.
- Tag values: hn-01, th-07, th-08, app-01, cpu-total.
- Field keys: temperature_c, humidity_pct, usage_idle, usage_user.
- Series của weather: một series cho sensor=th-07 và một series cho sensor=th-08 (cùng site).

Timestamp trên chỉ minh họa nanosecond; không dùng mốc lịch sử này để thử query now() - 1d nếu dữ liệu thực hành có retention ngắn.

**Metaquery trả lời câu hỏi về cấu trúc và tập nhãn**, không thay thế query dữ liệu. Ví dụ SHOW FIELD KEYS cho biết temperature_c là field float, nhưng không trả lời nhiệt độ hiện tại là bao nhiêu; cần SELECT cho giá trị đo.

## 3. Cú pháp chung: chọn database và phạm vi

### 3.1. InfluxDB 1.x

Trong Influx CLI, chọn database:

~~~sql
USE factory
SHOW MEASUREMENTS
~~~

Hoặc chỉ định database ngay trong câu lệnh:

~~~sql
SHOW MEASUREMENTS ON "factory"
SHOW TAG KEYS ON "factory"
SHOW FIELD KEYS ON "factory"
~~~

ON giúp làm rõ phạm vi database. Nếu gọi InfluxQL qua HTTP v1 /query, có thể truyền database bằng query parameter db thay cho USE.

### 3.2. InfluxDB OSS 2.x

InfluxDB OSS 2.x tổ chức dữ liệu bằng organization và bucket. InfluxQL là giao diện tương thích với mô hình cũ, cần **DBRP mapping** (database/retention policy → bucket) để xác định bucket tương ứng.

Ví dụ khái niệm:

~~~text
organization = training
bucket       = iot_raw
DBRP mapping = database "factory", retention policy "autogen" -> bucket "iot_raw"
~~~

Khi dùng v1-compatible query API, request xác định db và có thể rp:

~~~bash
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-urlencode "db=factory" \
  --data-urlencode 'q=SHOW MEASUREMENTS'
~~~

Tên database/RP phải có mapping phù hợp. Không coi bucket name và database name là tự động đồng nhất nếu chưa cấu hình DBRP.

### 3.3. InfluxDB 3 Core

Trong 3 Core, InfluxQL vẫn dùng các từ vựng measurement/tag/field để tương thích, nhưng mô hình lưu trữ đã thay đổi:

- Database 1.x và retention policy được hợp nhất thành một database entity.
- Measurement tương đương table.
- SHOW không cần ON database trong ví dụ CLI; chọn database bằng tham số --database.
- InfluxDB 3 Core hỗ trợ SQL và InfluxQL; không hỗ trợ Flux.

Chạy bằng CLI:

~~~bash
influxdb3 query \
  --language influxql \
  --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW MEASUREMENTS"
~~~

Hoặc dùng HTTP native v3 query endpoint:

~~~bash
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

--database/db xác định database context. Một measurement trong InfluxQL 3 Core tương ứng table; không suy diễn retention policy 1.x vẫn là một resource riêng.

## 4. SHOW MEASUREMENTS: liệt kê measurement

### 4.1. Cú pháp cơ bản

~~~sql
SHOW MEASUREMENTS
~~~

Lệnh trả về danh sách measurement có dữ liệu trong phạm vi database hiện tại. Đây là điểm khởi đầu để biết database chứa nhóm dữ liệu nào.

Ví dụ kết quả:

~~~text
name: measurements
name
----
cpu
http_requests
weather
~~~

Tên measurement trong kết quả là tên nguồn dữ liệu, không phải danh sách field hoặc tag.

### 4.2. Lọc bằng tag key/value

Có thể lọc measurement dựa trên tag:

~~~sql
SHOW MEASUREMENTS WHERE "site" = 'hn-01'
~~~

Lệnh trả về measurement có ít nhất một điểm mang tag site=hn-01. Điều kiện của SHOW MEASUREMENTS là **tag predicate**; không dùng field predicate như temperature_c > 25 để lọc danh sách measurement.

### 4.3. Lọc tên bằng regex

~~~sql
SHOW MEASUREMENTS WITH MEASUREMENT =~ /^weather/
~~~

Regex trên chọn measurement bắt đầu bằng weather. Có thể kết hợp điều kiện tag:

~~~sql
SHOW MEASUREMENTS
  WITH MEASUREMENT =~ /^(weather|cpu)/
  WHERE "site" = 'hn-01'
  LIMIT 20
~~~

Ví dụ kết hợp này chỉ có ý nghĩa với measurement nào có tag site; measurement cpu có thể không có tag đó và không xuất hiện.

### 4.4. LIMIT và OFFSET

~~~sql
SHOW MEASUREMENTS LIMIT 10 OFFSET 20
~~~

LIMIT giới hạn số tên measurement trả về, OFFSET bỏ qua một số kết quả trước đó. Dùng chúng khi cần xem từng phần của danh sách lớn. Thứ tự trả về không nên được xem là hợp đồng sắp xếp ổn định nếu chưa có quy định của phiên bản.

## 5. SHOW TAG KEYS: khám phá nhãn phân nhóm

### 5.1. Cú pháp cơ bản

~~~sql
SHOW TAG KEYS
SHOW TAG KEYS FROM "weather"
~~~

Không có FROM, lệnh khám phá tag keys trong database và kết quả có thể được nhóm theo measurement. Có FROM, phạm vi thu hẹp vào measurement chỉ định.

Ví dụ:

~~~text
name: weather
tagKey
------
sensor
site
~~~

### 5.2. Lọc bằng tag value

~~~sql
SHOW TAG KEYS FROM "weather" WHERE "site" = 'hn-01'
~~~

Điều kiện WHERE của SHOW TAG KEYS hỗ trợ so sánh tag, không phải field. Ví dụ trên tìm các tag keys của dữ liệu weather có tag site=hn-01.

### 5.3. Kết hợp nhiều measurement

~~~sql
SHOW TAG KEYS
WHERE "host" = 'app-01'
LIMIT 50
~~~

Lệnh có thể trả tag keys theo từng measurement chứa tag value tương ứng. Kết quả nhiều nhóm có thể xuất hiện với các tên measurement khác nhau; đừng gộp chúng thành một schema duy nhất nếu mỗi measurement có bộ tag khác nhau.

### 5.4. Phân biệt tag key với tag value

SHOW TAG KEYS trả **tên nhãn**, ví dụ site, sensor, host. Nó không trả danh sách hn-01, th-07 hoặc app-01; dùng SHOW TAG VALUES để liệt kê giá trị.

## 6. SHOW FIELD KEYS: khám phá field và kiểu dữ liệu

### 6.1. Cú pháp cơ bản

~~~sql
SHOW FIELD KEYS
SHOW FIELD KEYS FROM "weather"
~~~

Lệnh trả về field keys và kiểu dữ liệu của field. Nếu không có FROM, nó liệt kê field keys trên các measurement trong database.

Ví dụ:

~~~text
name: weather
fieldKey       fieldType
--------       ---------
humidity_pct   float
temperature_c  float
~~~

### 6.2. Đọc fieldType

Các kiểu thường gặp:

| fieldType | Ví dụ line protocol | Ý nghĩa |
| --- | --- | --- |
| float | temperature_c=26.7 | Số thực |
| integer | retry_count=3i | Số nguyên có hậu tố i |
| string | message="sensor offline" | Chuỗi |
| boolean | healthy=true | Boolean |

Field key cùng tên cần có kiểu phù hợp với hợp đồng dữ liệu. SHOW FIELD KEYS giúp phát hiện field nào đang là string thay vì float hoặc field mới bất ngờ xuất hiện.

### 6.3. Lưu ý về type conflict theo phiên bản

Trong InfluxDB 1.x/TSM, kiểu field không được thay đổi trong cùng shard; cùng field key có thể có kiểu khác ở các shard khác nhau. SHOW FIELD KEYS có thể trả nhiều kiểu cho cùng field key khi dữ liệu lịch sử không đồng nhất. Khi đọc kết quả, không kết luận rằng toàn database chỉ có một kiểu nếu thấy nhiều dòng.

Trong InfluxDB 3 Core, schema/table có kiểu cột nhất quán hơn; write sai kiểu có thể bị từ chối. Dùng SHOW FIELD KEYS để kiểm tra schema hiện tại và kết hợp với log lỗi ghi để tìm producer gửi sai kiểu.

## 7. SHOW TAG VALUES: liệt kê giá trị tag

### 7.1. Cú pháp cơ bản

SHOW TAG VALUES cần mệnh đề WITH KEY để chỉ rõ tag key cần liệt kê:

~~~sql
SHOW TAG VALUES FROM "weather" WITH KEY = "sensor"
~~~

Ví dụ kết quả:

~~~text
name: weather
key     value
---     -----
sensor  th-07
sensor  th-08
~~~

### 7.2. Lọc theo thời gian và tag

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY = "sensor"
  WHERE time >= now() - 1d
~~~

Có thể lọc các tag values theo điều kiện tag:

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY IN ("sensor", "site")
  WHERE "site" = 'hn-01'
  LIMIT 100
~~~

WITH KEY = chọn một tag key; WITH KEY IN (...) chọn nhiều key. Regex trên KEY cũng có thể dùng khi cần chọn một nhóm tên tag, theo khả năng phiên bản.

### 7.3. Lưu ý quan trọng riêng cho InfluxDB 3 Core

Trong InfluxDB 3 Core:

- Nếu không có WHERE time predicate, SHOW TAG VALUES mặc định chỉ trả các tag values duy nhất trong **ngày gần nhất**.
- Nên chỉ định FROM gồm **1–50 tables** cần khám phá.
- Không có FROM, query engine phải đọc dữ liệu từ mọi table để tìm unique tag values; database có nhiều table/tag value có thể gây chậm, timeout hoặc tiêu tốn tài nguyên.

Vì vậy, trên 3 Core nên viết:

~~~sql
SHOW TAG VALUES
  FROM "weather"
  WITH KEY = "sensor"
  WHERE time >= now() - 1d
  LIMIT 100
~~~

Đừng hiểu kết quả rỗng là tag chưa từng tồn tại nếu bạn chưa mở rộng time range. Với dữ liệu lịch sử, chỉ định khoảng thời gian chứa điểm đo.

## 8. SHOW SERIES: khám phá tổ hợp measurement và tags

### 8.1. Series là gì?

Trong mô hình TSM 1.x/2.x, series là một measurement kết hợp với một tag set. Ví dụ:

~~~text
weather,site=hn-01,sensor=th-07
weather,site=hn-01,sensor=th-08
~~~

Đây là hai series vì tag set khác nhau. Field values và timestamp không tạo series identity mới.

### 8.2. Cú pháp và ví dụ

~~~sql
SHOW SERIES
SHOW SERIES FROM "weather"
SHOW SERIES FROM "weather" WHERE "site" = 'hn-01' LIMIT 20
~~~

Kết quả gần với phần measurement/tag set của line protocol:

~~~text
key
---
weather,site=hn-01,sensor=th-07
weather,site=hn-01,sensor=th-08
~~~

WHERE của SHOW SERIES lọc theo tag, không theo field. Dùng LIMIT để tránh trả một danh sách series quá lớn.

### 8.3. Khác biệt InfluxDB 3 Core

Feature support hiện hành của InfluxDB 3 Core liệt kê SHOW SERIES, nhưng InfluxQL đang được tái kiến trúc và không phải mọi metaquery đều có semantics giống TSM. Nếu cần dùng trong ứng dụng, xác minh trên đúng bản Core đang chạy và không mặc định khả năng tương thích với 1.x.

Không dùng SHOW SERIES toàn database như dashboard thường xuyên trên dữ liệu lớn. Nó hữu ích cho điều tra schema, nhưng danh sách tổ hợp tag có thể lớn và không thay thế công cụ giám sát hiệu năng.

## 9. Các lệnh khám phá khác và giới hạn hỗ trợ

### 9.1. SHOW DATABASES và SHOW RETENTION POLICIES

Trong InfluxDB 1.x:

~~~sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
~~~

Hai lệnh giúp xác định database và retention policies trước khi khám phá measurement. Chúng là lệnh khám phá tài nguyên, không phải lệnh liệt kê field/tag.

Trong InfluxDB OSS 2.x, InfluxQL compatibility sử dụng DBRP mapping để biểu diễn database/RP kiểu cũ. Quản trị bucket/org vẫn nên dùng API/CLI v2 tương ứng thay vì giả định mọi lệnh quản trị v1 được hỗ trợ.

Trong InfluxDB 3 Core, database và retention được mô hình hóa khác 1.x; SHOW RETENTION POLICIES có thể trả các giá trị placeholder phục vụ feature parity, không phải thuộc tính retention thực của database. Dùng lệnh/API quản trị database của 3 Core để xem retention thực tế.

### 9.2. Cardinality metaqueries

InfluxDB 1.x/OSS 2.x có các lệnh liên quan cardinality như:

~~~sql
SHOW SERIES CARDINALITY
SHOW TAG KEY CARDINALITY
SHOW FIELD KEY CARDINALITY
~~~

Một số biến thể exact cardinality có thể được hỗ trợ tùy phiên bản/edition. Chúng phục vụ ước lượng hoặc đếm cấu trúc series/tag/field; chi phí và hỗ trợ khác nhau.

Với InfluxDB 3 Core, tài liệu feature support nêu các cardinality metaqueries có khả năng **không được hỗ trợ** vì series cardinality không còn là giới hạn hiệu năng như storage engine TSM. Không thiết kế quy trình production phụ thuộc các lệnh này trên Core; dùng công cụ/schema API và metrics phù hợp engine 3.

### 9.3. Lệnh quản trị không phải schema exploration

Các lệnh như SHOW USERS, SHOW GRANTS, SHOW SHARDS, SHOW STATS, SHOW DIAGNOSTICS hoặc SHOW CONTINUOUS QUERIES có mục tiêu quản trị/diagnostics và khả năng hỗ trợ tùy phiên bản. Chúng không phải thay thế cho SHOW MEASUREMENTS, SHOW TAG KEYS hay SHOW FIELD KEYS.

Không chạy DROP, DELETE, CREATE, ALTER hoặc lệnh thay đổi dữ liệu trong một bài lab khám phá chỉ đọc.

### 9.4. Ma trận tổng quan theo phiên bản

| Lệnh | InfluxDB 1.x | InfluxDB OSS 2.x InfluxQL compatibility | InfluxDB 3 Core |
| --- | --- | --- | --- |
| SHOW MEASUREMENTS | Có | Có, theo InfluxQL support | Có |
| SHOW TAG KEYS | Có | Có | Có |
| SHOW FIELD KEYS | Có | Có | Có |
| SHOW TAG VALUES | Có | Có trong schema exploration; kiểm tra query surface/version | Có |
| SHOW SERIES | Có | Có | Được feature support liệt kê; xác minh bản triển khai |
| SHOW DATABASES | Có | Qua compatibility/DBRP, phạm vi mapping | Có trong feature support; database là mô hình Core |
| SHOW RETENTION POLICIES | Có | Phụ thuộc compatibility mapping | Có cú pháp nhưng giá trị không phản ánh retention thật |
| SHOW TAG/FIELD KEY CARDINALITY | Có, tùy biến thể | Một số biến thể được hỗ trợ | Cardinality metaqueries có thể không hỗ trợ |

**Lưu ý:** InfluxDB OSS 2.x InfluxQL không phải bản sao đầy đủ của InfluxDB 1.x. InfluxQL trên 2.x dùng API compatibility và DBRP; một số lệnh v1 không được hỗ trợ. InfluxDB 3 Core cũng đang tiếp tục hoàn thiện InfluxQL, nên tra feature support của đúng version trước khi phụ thuộc lệnh trong automation.

## 10. Đọc kết quả và hiểu giới hạn của WHERE

### 10.1. Bảng kết quả khác nhau theo lệnh

| Lệnh | Cột thường gặp | Ý nghĩa |
| --- | --- | --- |
| SHOW MEASUREMENTS | name | Tên measurement |
| SHOW TAG KEYS | name, tagKey (hoặc tagKey theo measurement) | Measurement và tên tag |
| SHOW FIELD KEYS | name, fieldKey, fieldType | Measurement, tên field và kiểu |
| SHOW TAG VALUES | name, key, value | Measurement, tag key và giá trị |
| SHOW SERIES | key | Measurement cộng tag set |

Khi lệnh trả nhiều nhóm, CLI có thể hiển thị nhiều result sets. Không mặc định mọi kết quả là một bảng phẳng có cùng schema.

### 10.2. WHERE trong SHOW là điều kiện metadata

WHERE ở các metaquery schema chủ yếu lọc theo **tag key/value**. Không dùng điều kiện field như:

~~~sql
-- Không phải cách lọc SHOW MEASUREMENTS hợp lệ
SHOW MEASUREMENTS WHERE temperature_c > 25
~~~

Nếu cần tìm measurement có điểm temperature_c > 25, phải query dữ liệu bằng SELECT hoặc dùng công cụ phân tích dữ liệu phù hợp; SHOW chỉ khám phá metadata.

### 10.3. LIMIT và OFFSET không phải bộ lọc thời gian

LIMIT giới hạn số dòng metadata trả về; OFFSET bỏ qua số dòng đầu. Chúng không thu hẹp thời gian quét dữ liệu. Đối với SHOW TAG VALUES trên 3 Core, thêm time predicate và FROM phù hợp để giới hạn phạm vi quét.

### 10.4. Phân biệt tên measurement, tag key và field key

Một nguồn weather có thể có:

- Measurement: weather.
- Tag keys: site, sensor.
- Field keys: temperature_c, humidity_pct.

Nếu SHOW FIELD KEYS FROM weather trả sensor, có thể producer đã ghi sensor như field thay vì tag. Điều đó không nhất thiết là lỗi cú pháp; cần đối chiếu mục tiêu truy vấn và contract schema.

## 11. Quy trình khám phá schema có hệ thống

Thực hiện tuần tự để tránh truy vấn phạm vi quá rộng:

1. **Xác định phiên bản và database context.** 1.x chọn database/RP; 2.x xác minh DBRP mapping; 3 Core chọn database bằng CLI/API.
2. **Liệt kê measurement.** Dùng SHOW MEASUREMENTS, thêm regex/tag predicate nếu đã biết phạm vi.
3. **Chọn một measurement cần hiểu.** Tránh quét tất cả nếu database có nhiều measurement.
4. **Liệt kê tag keys.** Dùng SHOW TAG KEYS FROM weather để hiểu cách phân nhóm.
5. **Liệt kê field keys và types.** Dùng SHOW FIELD KEYS FROM weather để biết phép đo và kiểu.
6. **Liệt kê một số tag values.** Dùng SHOW TAG VALUES FROM ... WITH KEY = ...; trên 3 Core thêm time predicate và FROM.
7. **Xem series khi cần.** Chỉ dùng SHOW SERIES trong phạm vi có giới hạn, đặc biệt trên database lớn.
8. **Ghi nhận giới hạn version.** Không tự động hóa cardinality hoặc admin SHOW nếu feature support chưa xác nhận.

### 11.1. Bộ lệnh khám phá mẫu

InfluxDB 1.x CLI:

~~~sql
USE factory
SHOW DATABASES
SHOW RETENTION POLICIES ON "factory"
SHOW MEASUREMENTS
SHOW TAG KEYS FROM "weather"
SHOW FIELD KEYS FROM "weather"
SHOW TAG VALUES FROM "weather" WITH KEY = "sensor" LIMIT 50
SHOW SERIES FROM "weather" LIMIT 50
~~~

InfluxDB 3 Core CLI:

~~~bash
influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" "SHOW MEASUREMENTS"

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" 'SHOW TAG KEYS FROM "weather"'

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" 'SHOW FIELD KEYS FROM "weather"'

influxdb3 query --language influxql --database iot_raw \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  'SHOW TAG VALUES FROM "weather" WITH KEY = "sensor" WHERE time >= now() - 1d LIMIT 50'
~~~

Trên 3 Core, SHOW RETENTION POLICIES không phải cách kiểm tra retention thật; dùng database administration API/CLI. Với 2.x, thay bằng API/CLI tương ứng nếu cần kiểm tra bucket và mapping.

## 12. Lab: khám phá một database cảm biến

### 12.1. Điều kiện

Chọn database thử nghiệm đã có measurement weather, tags site và sensor, fields temperature_c và humidity_pct. Chỉ chạy các lệnh SHOW dưới đây. Không tạo/xóa measurement hoặc database để làm lab.

### 12.2. Nhiệm vụ và kết quả mong đợi

| Nhiệm vụ | Lệnh | Điều cần ghi nhận |
| --- | --- | --- |
| Liệt kê nhóm dữ liệu | SHOW MEASUREMENTS | Có weather và các measurement khác nào? |
| Tìm measurement theo tiền tố | SHOW MEASUREMENTS WITH MEASUREMENT =~ /^wea/ | Chỉ còn tên bắt đầu bằng wea |
| Tìm measurement theo site | SHOW MEASUREMENTS WHERE site = 'hn-01' | Measurement có dữ liệu mang tag site này |
| Tìm nhãn của weather | SHOW TAG KEYS FROM weather | Có site, sensor không? |
| Tìm field và kiểu | SHOW FIELD KEYS FROM weather | temperature_c/humidity_pct có float không? |
| Liệt kê sensor | SHOW TAG VALUES FROM weather WITH KEY = sensor WHERE time >= now() - 1d | Có th-07/th-08 trong ngày gần nhất? |
| Xem series | SHOW SERIES FROM weather WHERE site = 'hn-01' LIMIT 20 | Mỗi tổ hợp site/sensor là một series |

Trên InfluxDB 3 Core, thêm dấu ngoặc kép quanh measurement/tag identifiers nếu tên có ký tự đặc biệt hoặc để rõ ràng; chọn database bằng --database. Nếu dữ liệu không nằm trong ngày gần nhất, thay time predicate bằng khoảng thời gian chứa dữ liệu. Nếu lệnh không được hỗ trợ trong phiên bản cụ thể, ghi lại phiên bản và lỗi thay vì thay thế bằng lệnh quản trị không liên quan.

### 12.3. Bài tập giải thích kết quả

1. Vì sao SHOW TAG KEYS FROM weather không trả temperature_c? Vì đây là field key, không phải tag key.
2. Vì sao SHOW FIELD KEYS FROM weather không trả sensor? Vì sensor là tag trong schema mẫu.
3. Vì sao SHOW TAG VALUES không thấy sensor cũ trên 3 Core? Có thể time range mặc định chỉ là một ngày gần nhất; thêm WHERE time.
4. Vì sao SHOW MEASUREMENTS WHERE temperature_c > 25 không hợp lệ? Vì metaquery lọc measurement theo tag, không theo field values.
5. Vì sao SHOW SERIES có thể trả rất nhiều dòng? Vì mỗi tổ hợp measurement/tag set là một series; số tổ hợp tăng theo tag values.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| SHOW MEASUREMENTS rỗng | Sai database, DBRP chưa map, token thiếu quyền, chưa có điểm trong database | Kiểm tra context, DBRP và quyền; không vội kết luận server mất dữ liệu |
| Measurement có nhưng SHOW TAG KEYS không có tag mong đợi | Tag thực tế được ghi thành field hoặc producer không gửi tag | Đối chiếu line protocol/raw points và schema contract |
| SHOW FIELD KEYS trả nhiều type cho cùng key trên 1.x | Type thay đổi qua shard groups | Xác định shard/time range và sửa producer để dùng một kiểu ổn định |
| SHOW TAG VALUES rỗng trên 3 Core | Default chỉ một ngày, thiếu FROM hoặc time predicate không bao phủ dữ liệu | Chỉ định FROM và khoảng thời gian cần khám phá |
| SHOW TAG VALUES chậm | Quét quá nhiều table/unique values | Chỉ định 1–50 tables, tag key cụ thể, time range và LIMIT |
| SHOW SERIES trả quá nhiều kết quả | Tag set cardinality lớn hoặc phạm vi toàn database | Giới hạn FROM/WHERE/LIMIT; tránh chạy định kỳ không cần thiết |
| SHOW RETENTION POLICIES không phản ánh retention thật trên Core | Mô hình RP 1.x không còn tương ứng trực tiếp | Dùng database configuration API/CLI 3 Core |
| Lệnh cardinality báo không hỗ trợ | InfluxDB 3 Core không hỗ trợ metaquery cardinality như TSM | Dùng cách quan sát phù hợp engine/edition; không ép chạy lệnh cũ |
| API trả 401/403 | Token thiếu/sai hoặc không có quyền query | Cấp quyền read đúng database và xác thực đúng scheme |
| API trả 404 hoặc query không tìm thấy database | Sai tên database hoặc endpoint | Xác minh host, path và database context |

## 14. Checklist khi khám phá schema

- [ ] Xác định đúng phiên bản/edition InfluxDB.
- [ ] Chọn đúng database; với OSS 2.x đã xác minh DBRP mapping.
- [ ] Dùng SHOW MEASUREMENTS để liệt kê measurement trước.
- [ ] Dùng SHOW TAG KEYS FROM ... để khám phá tag keys theo measurement.
- [ ] Dùng SHOW FIELD KEYS FROM ... để kiểm tra field names và types.
- [ ] Dùng SHOW TAG VALUES FROM ... WITH KEY = ... có phạm vi rõ.
- [ ] Trên 3 Core, thêm FROM và time predicate cho SHOW TAG VALUES.
- [ ] Dùng SHOW SERIES với WHERE/LIMIT khi cần xem tag combinations.
- [ ] Không dùng field predicates trong WHERE của các metaquery schema.
- [ ] Không giả định cardinality metaqueries hoặc SHOW admin được hỗ trợ ở mọi version.
- [ ] Không dùng SHOW RETENTION POLICIES của 3 Core làm nguồn retention thực.
- [ ] Chỉ dùng quyền read; không chạy DROP/DELETE/ALTER trong lab khám phá.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Explore schema with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/): SHOW SERIES, MEASUREMENTS, TAG KEYS, TAG VALUES, FIELD KEYS và cardinality.
- [InfluxDB OSS 2.x — Explore schema using InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-schema/): các metaquery schema và hành vi field type qua shards.
- [InfluxDB OSS 2.x — InfluxQL support](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/spec/): cú pháp và các câu lệnh InfluxQL được hỗ trợ.
- [InfluxDB OSS 2.x — DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/): ánh xạ database/retention policy tới bucket.
- [InfluxDB 3 Core — Explore schema with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/explore-schema/): SHOW MEASUREMENTS, TAG KEYS, TAG VALUES, FIELD KEYS và lưu ý FROM/time range.
- [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): trạng thái hỗ trợ metaquery và cardinality.
- [InfluxDB 3 Core — InfluxQL SHOW statements](https://docs.influxdata.com/influxdb3/core/reference/influxql/show/): cú pháp SHOW theo Core.
- [InfluxDB 3 Core — Query with influxdb3 CLI](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb3-cli/): chọn database và --language influxql.
- [InfluxDB 3 Core — Query data with InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/): khác biệt database/RP, measurement/table và ngôn ngữ query.

**Kết quả cần nhớ:** SHOW MEASUREMENTS cho biết **có nhóm dữ liệu nào**; SHOW TAG KEYS cho biết **có nhãn nào để lọc/nhóm**; SHOW FIELD KEYS cho biết **có giá trị đo nào và kiểu gì**; SHOW TAG VALUES cho biết **nhãn đang mang giá trị nào**; SHOW SERIES cho biết **tổ hợp measurement/tag nào tồn tại**. Trước khi dùng trong script, hãy xác minh cú pháp, database context và feature support của đúng thế hệ InfluxDB.
