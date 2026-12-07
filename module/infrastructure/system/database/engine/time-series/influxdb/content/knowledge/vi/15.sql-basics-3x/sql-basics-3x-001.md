# Vai trò SQL và phạm vi phương ngữ DataFusion trong InfluxDB 3

> **Chương:** SQL cơ bản (3.x). **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích vì sao InfluxDB 3 đưa SQL thành ngôn ngữ truy vấn native, Apache Arrow DataFusion đóng vai trò gì trong việc phân tích và thực thi SQL, và phạm vi cú pháp thực tế mà InfluxDB công bố hỗ trợ. Người học sẽ phân biệt SQL của InfluxDB 3 với InfluxQL và Flux, hiểu mô hình database/table/column của InfluxDB 3, biết các nhóm câu lệnh và hàm quan trọng, đồng thời tránh giả định rằng mọi cú pháp của PostgreSQL, MySQL hay mọi bản DataFusion đều chạy nguyên trạng.

## 1. Mục tiêu và phạm vi

InfluxDB được thiết kế cho dữ liệu chuỗi thời gian như metrics máy chủ, telemetry cảm biến, sự kiện thiết bị và số liệu vận hành. Qua các thế hệ, cách truy vấn đã thay đổi:

- InfluxDB 1.x chủ yếu dùng InfluxQL.
- InfluxDB 2.x giới thiệu Flux, đồng thời duy trì một phần InfluxQL compatibility.
- InfluxDB 3 hỗ trợ native SQL và InfluxQL; SQL được xây dựng trên Apache Arrow DataFusion.

SQL trong InfluxDB 3 mở ra cách phân tích gần với hệ sinh thái SQL quen thuộc: lọc theo cột, aggregate, join nhiều bảng, union, CTE và window function. Tuy vậy, khi dùng SQL trong InfluxDB, người học vẫn phải hiểu mô hình dữ liệu time-series, cột time, tags, fields, database và các giới hạn của sản phẩm.

Sau bài này, người học có thể:

1. Giải thích vai trò của SQL trong InfluxDB 3 và vai trò của DataFusion trong query engine.
2. Phân biệt query language, SQL dialect và query engine.
3. Mô tả mô hình database → table → column của InfluxDB 3 và quan hệ với khái niệm bucket/measurement cũ.
4. Nhận biết các nhóm cú pháp SQL được InfluxDB 3 công bố hỗ trợ: SELECT, WHERE, GROUP BY, HAVING, JOIN, UNION, WITH, OVER, ORDER BY và LIMIT.
5. Dùng đúng quy tắc quoting cho identifier, string, timestamp, interval và kiểu dữ liệu.
6. Hiểu các phần mở rộng time-series như time, DATE_BIN, NOW() và selector functions.
7. Chọn SQL hay InfluxQL tùy nhu cầu; không nhầm Flux của InfluxDB 2.x với ngôn ngữ native của InfluxDB 3.
8. Chọn cách gọi query qua CLI, HTTP API hoặc client library và đọc kết quả phù hợp.

**Phạm vi phiên bản:** các cú pháp và ví dụ trong bài dựa trên tài liệu SQL của InfluxDB 3 Core hiện hành. InfluxDB 3 Enterprise, Cloud và các bản phát hành khác có thể bổ sung cấu hình, quyền hoặc tính năng; hãy kiểm tra tài liệu đúng edition và release trước khi đưa query vào production. Bài không phải tài liệu SQL tổng quát cho mọi hệ quản trị quan hệ.

## 2. SQL, DataFusion và InfluxDB: ba khái niệm khác nhau

### 2.1. SQL là ngôn ngữ truy vấn

SQL (Structured Query Language) mô tả dữ liệu cần đọc và cách xử lý dữ liệu đó. Một câu lệnh SQL có thể chỉ định:

- Cột cần trả về bằng SELECT.
- Bảng nguồn bằng FROM.
- Điều kiện lọc bằng WHERE.
- Nhóm dữ liệu bằng GROUP BY.
- Phép ghép bảng bằng JOIN.
- Thứ tự và số hàng bằng ORDER BY, LIMIT.

Ví dụ truy vấn cảm biến:

~~~sql
SELECT
  time,
  room,
  temp
FROM home
WHERE time >= now() - INTERVAL '1 hour'
  AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 100;
~~~

SQL mô tả kết quả mong muốn; bản thân cú pháp không nói dữ liệu được lưu trong file nào hoặc engine đọc Parquet ra sao.

### 2.2. Apache Arrow DataFusion là query engine

InfluxDB 3 Core sử dụng **Apache Arrow DataFusion** làm nền tảng triển khai SQL. DataFusion đảm nhiệm việc phân tích cú pháp, xây dựng và thực thi kế hoạch truy vấn theo mô hình dữ liệu cột của Apache Arrow. Vì vậy, DataFusion là engine đứng sau câu SQL, không phải một database riêng mà người dùng phải triển khai song song với InfluxDB.

Arrow cung cấp hệ thống kiểu dữ liệu và biểu diễn dữ liệu cột trong quá trình xử lý. DataFusion dùng các kiểu Arrow khi thực thi biểu thức và tạo kết quả. Điều này giải thích vì sao kiểu dữ liệu của cột và kiểu của kết quả query có ý nghĩa rõ ràng khi tích hợp với client Arrow/Parquet.

### 2.3. InfluxDB bổ sung ngữ nghĩa time-series

InfluxDB tích hợp DataFusion với mô hình dữ liệu và các chức năng dành cho chuỗi thời gian:

- Database InfluxDB chứa các table (measurement).
- Cột time chứa timestamp.
- Tags và fields được biểu diễn thành các cột trong table.
- Có các hàm time-series như DATE_BIN, selector functions SELECTOR_FIRST/SELECTOR_LAST và các hàm thống kê được tài liệu hóa.
- Query API, CLI và client kết nối tới database của InfluxDB.

Do đó, SQL thực tế là **SQL dựa trên DataFusion, được InfluxDB mở rộng cho time-series**. Người học cần dùng SQL reference của InfluxDB 3 làm hợp đồng tính năng cuối cùng.

### 2.4. DataFusion dialect không đồng nghĩa PostgreSQL/MySQL

SQL có nhiều phương ngữ (dialect). Các hệ quản trị có thể cùng hỗ trợ SELECT nhưng khác nhau ở:

- Quy tắc identifier, kiểu dữ liệu và literal.
- Hàm có sẵn và cách gọi hàm.
- Cú pháp JOIN, window, interval và timestamp.
- Câu lệnh quản trị, DDL, DML và transaction.
- Các phần mở rộng riêng của từng sản phẩm.

Không nên lấy một câu SQL từ PostgreSQL, MySQL, SQL Server hoặc BigQuery rồi mặc định chạy được trên InfluxDB 3. DataFusion có bộ cú pháp và hàm riêng; InfluxDB tiếp tục giới hạn hoặc mở rộng theo phiên bản/edition. Ví dụ, InfluxDB 3 có cột time, giới hạn khoảng thời gian query của Core, selector functions và các API native riêng.

Quy tắc thực hành: **viết theo SQL reference của InfluxDB 3, sau đó thử trên đúng phiên bản server**. Nếu cú pháp không được tài liệu InfluxDB công bố hỗ trợ, không suy luận rằng nó sẽ hoạt động chỉ vì một hệ SQL khác có tính năng tương tự.

## 3. SQL trong InfluxDB 3 đứng ở đâu so với InfluxQL và Flux?

### 3.1. So sánh theo thế hệ

| Thế hệ | Ngôn ngữ truy vấn chính | Ngữ cảnh |
| --- | --- | --- |
| InfluxDB 1.x | InfluxQL | Ngôn ngữ dạng SQL, thiết kế riêng cho time-series |
| InfluxDB 2.x | Flux | Pipeline xử lý stream/table; InfluxQL có compatibility cho một số client |
| InfluxDB 3.x | SQL và InfluxQL | SQL native dựa trên DataFusion; InfluxQL tiếp tục phục vụ query tương thích |

Flux được giới thiệu trong InfluxDB 2.x. Theo tài liệu InfluxDB 3 hiện hành, Flux không được hỗ trợ chính thức trong InfluxDB 3. Khi chuyển từ 2.x sang 3.x, cần chuyển query Flux sang SQL hoặc InfluxQL thay vì giả định query Flux cũ chạy nguyên trạng.

### 3.2. SQL và InfluxQL có mục tiêu khác nhau

InfluxQL là ngôn ngữ giống SQL nhưng được thiết kế riêng cho InfluxDB 1.x và truy vấn time-series. Nó có các từ khóa như SHOW MEASUREMENTS, SHOW TAG KEYS, GROUP BY time() và các hàm MEAN, LAST, DERIVATIVE tùy mức hỗ trợ.

SQL trong InfluxDB 3 cung cấp nhiều khả năng truy vấn quan hệ hơn:

- JOIN hai table theo điều kiện ON.
- UNION kết quả nhiều SELECT.
- CTE qua WITH.
- Window function qua OVER.
- Các hàm SQL chuẩn hóa và hàm time-series được tài liệu hóa.

InfluxQL có thể là lựa chọn phù hợp để giữ lại query cũ trong quá trình migration. Khi cần ghép dữ liệu nhiều table, phân tích theo cửa sổ SQL, CTE hoặc các biểu thức quan hệ phức tạp, SQL thường phù hợp hơn.

### 3.3. Bảng chọn ngôn ngữ

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Tiếp tục dùng query InfluxQL v1 đã có | InfluxQL trên InfluxDB 3 | Giảm thay đổi trong giai đoạn chuyển đổi, trong phạm vi feature support |
| Query mới cần JOIN theo time/device | SQL | Có cú pháp JOIN và điều kiện ON |
| Kết hợp kết quả nhiều SELECT | SQL | Có UNION/UNION ALL |
| Tính moving average hoặc rank trên từng hàng | SQL | Có window function và OVER |
| Query đơn giản theo measurement, tag, time | SQL hoặc InfluxQL | Chọn theo hệ sinh thái client và cú pháp nhóm đang dùng |
| Dùng Flux task hiện có trên InfluxDB 2 | Flux trên 2.x | Flux thuộc thế hệ 2.x; cần chuyển đổi nếu sang 3.x |

Không phải mọi câu SQL đều nhanh hơn mọi câu InfluxQL. Hãy đo query trên dữ liệu và workload thực tế; lựa chọn ngôn ngữ dựa trên khả năng cần thiết, khả năng tương thích và kết quả đo.

## 4. Mô hình dữ liệu InfluxDB 3 khi nhìn qua SQL

### 4.1. Database, table và column

Trong InfluxDB 3 Core:

| Khái niệm InfluxDB 3 | Tương ứng gần nhất ở thế hệ trước |
| --- | --- |
| Database | Bucket của InfluxDB 2; database + retention policy của InfluxDB 1 |
| Table | Measurement |
| Column | Time, tag key hoặc field key |

Ví dụ database factory có table environment:

| time | site | sensor | temperature_c | humidity_pct |
| --- | --- | --- | ---: | ---: |
| 2026-12-07T05:00:00Z | hn-01 | th-07 | 26.7 | 74.2 |
| 2026-12-07T05:00:10Z | hn-01 | th-07 | 26.8 | 74.0 |
| 2026-12-07T05:00:00Z | hn-01 | th-08 | 27.1 | 70.5 |

SQL truy vấn table bằng FROM environment; tags và fields đều được tham chiếu như cột:

~~~sql
SELECT
  time,
  site,
  sensor,
  temperature_c,
  humidity_pct
FROM environment
WHERE site = 'hn-01';
~~~

Điểm khác biệt quan trọng so với mô hình SQL truyền thống: table vẫn có cấu trúc time-series. Cột time là timestamp của điểm đo; tags định danh/nhóm nguồn; fields chứa giá trị đo.

### 4.2. Kiểu cột và Arrow

Các kiểu cột InfluxDB 3 Core thường gặp:

| Vai trò | Kiểu SQL/Arrow thường gặp | Ví dụ |
| --- | --- | --- |
| Timestamp | TIMESTAMP / Arrow Timestamp nanosecond | time |
| Tag | STRING hoặc dictionary-encoded string | site, sensor, host |
| Field số nguyên có dấu | BIGINT / INT64 | retry_count |
| Field số nguyên không dấu | BIGINT UNSIGNED / UINT64 | bytes_total |
| Field số thực | DOUBLE / FLOAT64; FLOAT / FLOAT32 | temperature_c, usage_pct |
| Field boolean | BOOLEAN | sensor_ok |
| Field chuỗi | STRING | state, message |

Kiểu dữ liệu ảnh hưởng phép tính, so sánh, cast và kiểu kết quả trả về. Ví dụ không nên cộng một string với số, hoặc so sánh timestamp với số giây nếu chưa cast đúng kiểu.

### 4.3. Tag, field và time trong khóa dữ liệu

Trong InfluxDB 3 Core, mỗi table có primary key gồm tập tags theo thứ tự xác định và cột time. Tags thường chứa định danh như sensor_id, building_id, host; fields chứa các giá trị cần đo. Cột tag có định nghĩa schema cố định trong table sau khi tạo.

Điều này quan trọng khi dùng SQL:

- Tag có thể dùng trong WHERE, GROUP BY, JOIN và ORDER BY.
- Field dùng trong phép tính và aggregate.
- time dùng làm trục thời gian và khóa ghép phổ biến khi kết hợp dữ liệu cùng thời điểm.
- Hai table có cùng tên tag chưa chắc có cùng ý nghĩa nghiệp vụ; cần xác minh schema và đơn vị.

Không coi tag là một cột phụ không quan trọng. Tag có thể là một phần của primary key và ảnh hưởng cách InfluxDB nhận diện điểm dữ liệu.

## 5. Phạm vi cú pháp SQL được InfluxDB 3 công bố hỗ trợ

Tài liệu SQL reference của InfluxDB 3 Core công bố cấu trúc truy vấn cơ bản gồm các mệnh đề:

| Mệnh đề | Vai trò |
| --- | --- |
| WITH | Khai báo CTE/subquery đặt tên để tái sử dụng trong query |
| SELECT | Chọn cột, biểu thức và phép tính |
| FROM | Chọn table/measurement nguồn |
| JOIN | Ghép các nguồn theo điều kiện ON |
| WHERE | Lọc hàng theo time, tag, field hoặc biểu thức |
| GROUP BY | Nhóm hàng để aggregate |
| HAVING | Lọc nhóm sau aggregate |
| UNION / UNION ALL | Kết hợp kết quả nhiều SELECT |
| ORDER BY | Sắp xếp kết quả |
| LIMIT | Giới hạn số hàng trả về |
| OVER | Xác định cửa sổ cho window function |

Đây là phạm vi SQL được tài liệu InfluxDB liệt kê; không phải tuyên bố rằng toàn bộ cú pháp của mọi sản phẩm SQL đều có mặt. Các phần tiếp theo trình bày cách hiểu và dùng các mệnh đề trong bối cảnh time-series.

### 5.1. SELECT và FROM

SELECT chỉ định các cột cần đọc; FROM chỉ định table:

~~~sql
SELECT
  time,
  room,
  temp,
  hum
FROM home;
~~~

Dùng dấu sao khi cần toàn bộ tags, fields và time:

~~~sql
SELECT *
FROM home
LIMIT 20;
~~~

Trong dashboard hoặc API production, nên liệt kê các cột thật sự cần. SELECT * có thể trả nhiều tag/field hơn mong đợi khi schema phát triển.

### 5.2. WHERE lọc time, tag và field

~~~sql
SELECT time, sensor, temperature_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn-01'
  AND temperature_c >= 25.0;
~~~

SQL xem time, tag và field là các cột của table và có thể dùng predicate trong WHERE. Điều kiện phải so sánh các kiểu tương thích; string dùng dấu nháy đơn, identifier dùng quy tắc quoting riêng.

### 5.3. GROUP BY và HAVING

GROUP BY gom hàng theo giá trị tag hoặc biểu thức; aggregate function tính trên mỗi nhóm:

~~~sql
SELECT
  sensor,
  AVG(temperature_c) AS mean_c,
  MAX(temperature_c) AS max_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY sensor
HAVING AVG(temperature_c) > 25.0
ORDER BY mean_c DESC;
~~~

HAVING lọc kết quả nhóm sau khi aggregate. Dùng WHERE để loại hàng trước khi nhóm; dùng HAVING để lọc nhóm dựa trên giá trị aggregate.

### 5.4. ORDER BY và LIMIT

~~~sql
SELECT time, host, usage_active
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 100;
~~~

ORDER BY time DESC lấy điểm mới nhất trước; LIMIT giới hạn số hàng. Nếu query cần thứ tự ổn định khi nhiều điểm có cùng time, thêm cột phân biệt phù hợp như tag hoặc khóa nghiệp vụ.

### 5.5. JOIN

SQL của InfluxDB 3 hỗ trợ INNER, LEFT, RIGHT và FULL OUTER JOIN theo tài liệu Core:

~~~sql
SELECT
  t.time,
  t.sensor,
  t.temperature_c,
  a.severity,
  a.message
FROM temperature AS t
LEFT JOIN alarm_events AS a
  ON t.sensor = a.sensor
 AND t.time = a.time
WHERE t.time >= now() - INTERVAL '1 hour';
~~~

ON định nghĩa khóa ghép. Ở ví dụ này, một hàng nhiệt độ được ghép với sự kiện của cùng sensor tại cùng timestamp; LEFT JOIN vẫn giữ hàng nhiệt độ nếu không có event tương ứng.

Không giả định join theo timestamp sẽ luôn có một kết quả. Nếu mỗi phía có nhiều hàng trùng sensor + time, join có thể nhân số hàng. Nếu nhịp thu thập khác nhau, timestamp có thể không trùng chính xác; cần bucket thời gian, aggregate hoặc quy tắc căn chỉnh trước khi join.

### 5.6. UNION và UNION ALL

UNION kết hợp các hàng từ nhiều SELECT và loại hàng trùng; UNION ALL giữ cả hàng trùng:

~~~sql
SELECT time, 'temperature' AS metric, temperature_c AS value
FROM environment
WHERE time >= now() - INTERVAL '1 hour'

UNION ALL

SELECT time, 'humidity' AS metric, humidity_pct AS value
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
~~~

Các nhánh UNION phải có số cột và kiểu tương thích. Dùng alias nhất quán để client nhận một schema kết quả có thể xử lý. UNION ALL thường tránh bước loại trùng; chỉ dùng UNION khi semantics nghiệp vụ thực sự cần loại duplicate rows.

### 5.7. WITH và CTE

CTE đặt tên cho query con để tách các bước logic:

~~~sql
WITH recent AS (
  SELECT time, sensor, temperature_c
  FROM environment
  WHERE time >= now() - INTERVAL '1 hour'
)
SELECT
  sensor,
  AVG(temperature_c) AS mean_c
FROM recent
GROUP BY sensor;
~~~

CTE giúp câu query dễ đọc và dễ kiểm tra hơn. Không mặc định CTE luôn được materialize thành bảng tạm hoặc luôn làm query nhanh hơn; hiệu năng phụ thuộc optimizer và kế hoạch thực thi.

### 5.8. OVER và window function

Window function tính trên tập hàng liên quan nhưng vẫn giữ danh tính từng hàng:

~~~sql
SELECT
  time,
  room,
  temp,
  AVG(temp) OVER (PARTITION BY room) AS room_mean
FROM home
WHERE time >= '2026-12-07T04:00:00Z'
  AND time <  '2026-12-07T05:00:00Z'
ORDER BY room, time;
~~~

PARTITION BY room chia các hàng thành từng nhóm room cho phép tính cửa sổ. Khác aggregate GROUP BY, window function có thể trả lại từng hàng gốc cùng giá trị tính thêm.

## 6. Quy tắc identifier, literal và kiểu dữ liệu

### 6.1. Identifier và string literal dùng dấu nháy khác nhau

Trong SQL của InfluxDB 3:

- Dùng dấu nháy kép cho identifier (tên table, cột, tag, field) cần phân biệt hoa/thường hoặc có dấu cách/ký tự đặc biệt.
- Dùng dấu nháy đơn cho string literal.
- Identifier không đặt trong dấu nháy kép được so khớp không phân biệt hoa/thường.
- Tài liệu khuyến nghị luôn đặt identifier trong dấu nháy kép để tránh nhầm lẫn khi schema có tên khác nhau chỉ ở chữ hoa/thường.

Ví dụ:

~~~sql
SELECT
  "time",
  "pH",
  "water temperature",
  "buoy location"
FROM "h2o-temperature"
WHERE "buoy location" = 'santa_monica';
~~~

Nếu table có hai field tên ph và pH, identifier không quote có thể khớp cả hai theo quy tắc case-insensitive. Quote rõ ràng giúp query chọn đúng cột.

### 6.2. String, number và boolean literal

~~~sql
SELECT *
FROM home
WHERE room = 'Kitchen'
  AND temp >= 25.5
  AND sensor_ok = TRUE;
~~~

String literal đặt trong dấu nháy đơn; số nguyên và số thực viết trực tiếp; boolean dùng TRUE/FALSE. Không đặt string literal trong dấu nháy kép vì dấu nháy kép dành cho identifier.

### 6.3. Timestamp literal

Thời điểm có thể được viết theo RFC3339 hoặc dạng gần RFC3339:

~~~sql
SELECT time, temp
FROM home
WHERE time >= '2026-12-07T05:00:00Z'
  AND time <  '2026-12-07T06:00:00Z';
~~~

Unix epoch dạng số nguyên cần cast sang TIMESTAMP nếu dùng như timestamp:

~~~sql
SELECT *
FROM home
WHERE time >= 1796619600000000000::TIMESTAMP;
~~~

Không quote số epoch rồi mong server tự hiểu đó là timestamp. Số nguyên epoch không có cast có thể được hiểu là số, không phải thời điểm.

### 6.4. INTERVAL và thời lượng

SQL dùng interval literal để biểu diễn khoảng thời gian:

~~~sql
SELECT *
FROM home
WHERE time >= now() - INTERVAL '4 minutes';
~~~

Các đơn vị được tài liệu SQL liệt kê gồm nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks, months, years và century. Viết đơn vị tường minh giúp query dễ đọc và giảm nhầm lẫn giữa timestamp với duration.

### 6.5. CAST và kiểu dữ liệu

DataFusion dùng hệ kiểu Arrow để thực thi SQL. InfluxDB SQL hỗ trợ kiểu chuỗi, số nguyên có dấu/không dấu, số thực, boolean, timestamp và các kiểu được liệt kê trong SQL data types reference.

Có thể cast bằng cú pháp CAST:

~~~sql
SELECT CAST(1234.5 AS BIGINT) AS whole_value;
~~~

Hoặc cú pháp rút gọn hai dấu hai chấm:

~~~sql
SELECT
  '99'::BIGINT AS count_value,
  '2026-12-07T05:00:00Z'::TIMESTAMP AS event_time;
~~~

Chuyển kiểu phải có chủ đích. Cast số thực sang số nguyên có thể làm mất phần thập phân; cast chuỗi không đúng định dạng có thể báo lỗi. Với field được ingest từ nhiều producer, kiểm tra schema và kiểu trước khi viết biểu thức.

### 6.6. NULL và biểu thức điều kiện

SQL dùng NULL để biểu thị giá trị thiếu/không xác định. Không so sánh NULL bằng dấu bằng; dùng IS NULL hoặc IS NOT NULL:

~~~sql
SELECT time, sensor, battery_v
FROM environment
WHERE battery_v IS NOT NULL;
~~~

Các biểu thức điều kiện được tài liệu hóa gồm CASE, COALESCE và NULLIF:

~~~sql
SELECT
  sensor,
  COALESCE(state, 'unknown') AS normalized_state,
  NULLIF(retry_count, 0) AS retry_nonzero
FROM device_status;
~~~

COALESCE chọn biểu thức đầu tiên không NULL. NULLIF trả NULL khi hai đối số bằng nhau. Dùng chúng để xử lý giá trị thiếu hoặc mẫu số đặc biệt; không thay NULL bằng 0 nếu 0 mang ý nghĩa đo lường khác với “không có dữ liệu”.

## 7. Hàm SQL và phần mở rộng time-series

DataFusion cung cấp nhiều nhóm hàm SQL; InfluxDB 3 tài liệu hóa tập hàm được hỗ trợ và bổ sung các hàm đặc thù cho time-series. Không cần ghi nhớ toàn bộ danh sách ngay từ đầu. Hãy chọn hàm theo loại câu hỏi và kiểm tra SQL function reference của phiên bản triển khai.

### 7.1. Aggregate functions

Các aggregate thường dùng:

| Hàm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| COUNT | Đếm số hàng/giá trị | Số mẫu trong khoảng |
| AVG / MEAN | Trung bình | Nhiệt độ trung bình |
| SUM | Tổng | Tổng byte hoặc số event |
| MIN | Giá trị nhỏ nhất | Nhiệt độ thấp nhất |
| MAX | Giá trị lớn nhất | Nhiệt độ cao nhất |

Ví dụ:

~~~sql
SELECT
  room,
  COUNT(temp) AS sample_count,
  AVG(temp) AS avg_temp,
  MIN(temp) AS min_temp,
  MAX(temp) AS max_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
ORDER BY room;
~~~

Aggregate thường làm giảm số hàng: nhiều điểm đo trở thành một kết quả cho mỗi nhóm. Khi cần giữ từng hàng và thêm một thống kê bên cạnh, xem window function ở mục 5.8.

### 7.2. Selector functions đặc thù InfluxDB

Selector functions trả về một giá trị được chọn cùng timestamp của giá trị đó. Các hàm được tài liệu hóa gồm:

- SELECTOR_FIRST: giá trị đầu tiên trong phạm vi.
- SELECTOR_LAST: giá trị cuối cùng trong phạm vi.
- SELECTOR_MIN: giá trị nhỏ nhất cùng thời điểm.
- SELECTOR_MAX: giá trị lớn nhất cùng thời điểm.

Ví dụ lấy giá trị và timestamp của lần đọc mới nhất:

~~~sql
SELECT
  SELECTOR_LAST(temperature_c, time)['value'] AS last_temperature,
  SELECTOR_LAST(temperature_c, time)['time'] AS last_time
FROM environment
WHERE time >= now() - INTERVAL '1 hour';
~~~

Selector khác AVG/MIN/MAX thông thường ở chỗ nó có thể trả thời điểm của record được chọn. Điều này hữu ích khi cần biết “giá trị mới nhất được đo lúc nào” hoặc “đỉnh nhiệt độ xuất hiện ở thời điểm nào”.

### 7.3. Hàm ngày giờ và chia cửa sổ

Các hàm thời gian quan trọng:

| Hàm | Vai trò |
| --- | --- |
| NOW() | Thời điểm hiện tại theo UTC |
| DATE_BIN() | Đưa timestamp vào các bin có kích thước cố định |
| DATE_TRUNC() | Cắt timestamp về đầu đơn vị như giờ/ngày/tháng |
| DATE_PART() | Lấy thành phần như năm, tháng, giờ, phút |

Ví dụ tính nhiệt độ trung bình theo cửa sổ một giờ:

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-12-07T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  room,
  AVG(temp) AS avg_temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'
GROUP BY window_start, room
ORDER BY room, window_start;
~~~

DATE_BIN gom timestamp vào các khoảng đều nhau; timestamp origin quyết định ranh giới bin. Với dữ liệu time-series, cần chọn origin và timezone có chủ đích để các dashboard/report dùng cùng ranh giới.

### 7.4. Math, approximate và regular-expression functions

SQL reference còn liệt kê các nhóm hàm:

- Math: ABS, CEIL, FLOOR, ROUND, POWER, SQRT, LOG10 và các hàm lượng giác.
- Approximate: APPROX_MEDIAN, APPROX_DISTINCT, APPROX_PERCENTILE_CONT và biến thể có trọng số.
- Regular expression: REGEXP_MATCH và REGEXP_REPLACE.
- Conditional: COALESCE và NULLIF.
- Window/ranking: ROW_NUMBER, RANK, DENSE_RANK, NTILE, CUME_DIST, PERCENT_RANK.

Các hàm approximate có thể đánh đổi độ chính xác để lấy hiệu quả tính toán; không thay chúng cho exact count/percentile khi nghiệp vụ yêu cầu kết quả chính xác. APPROX_DISTINCT trong tài liệu Core hiện hành được ghi rõ là triển khai cho string.

## 8. Khám phá schema bằng SQL

SQL của InfluxDB 3 sử dụng metadata commands và schema views của DataFusion.

### 8.1. SHOW TABLES

Liệt kê các table (measurement) trong database:

~~~sql
SHOW TABLES;
~~~

Kết quả có các cột như catalog, schema, table name và table type. Table dữ liệu InfluxDB thường thuộc schema iox; ngoài ra còn có các schema system và information_schema phục vụ metadata nội bộ.

### 8.2. SHOW COLUMNS

Xem schema của một table:

~~~sql
SHOW COLUMNS IN environment;
~~~

Kết quả cho biết tên cột, kiểu dữ liệu và khả năng NULL. Đây là bước cần thiết trước khi viết phép tính hoặc JOIN với table khác.

### 8.3. information_schema

DataFusion cung cấp các view metadata theo mô hình SQL:

~~~sql
SELECT
  table_schema,
  table_name,
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_name = 'environment'
ORDER BY column_name;
~~~

Có thể truy vấn information_schema.tables để liệt kê table/view hoặc information_schema.columns để kiểm tra cột. Dùng metadata view khi cần lọc/sắp xếp schema bằng SQL thay vì chỉ đọc output của SHOW.

### 8.4. SHOW ALL và cấu hình session

SHOW ALL trả về các tùy chọn cấu hình session DataFusion. Có thể xem cùng thông tin qua information_schema.df_settings:

~~~sql
SELECT *
FROM information_schema.df_settings
ORDER BY name;
~~~

Các setting hiển thị giúp hiểu môi trường query, nhưng không nên tự thay đổi cấu hình server chỉ để làm một query chạy được. Cấu hình và giới hạn vận hành phải theo đúng hướng dẫn quản trị của edition.

## 9. SQL query chạy qua CLI, HTTP API và client

### 9.1. CLI influxdb3

Lệnh CLI yêu cầu database; ngôn ngữ mặc định là SQL. Có thể chỉ định rõ language để tránh hiểu nhầm khi cùng môi trường dùng cả SQL và InfluxQL:

~~~bash
influxdb3 query \
  --database iot_raw \
  --language sql \
  "SELECT time, sensor, temperature_c
   FROM environment
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time DESC
   LIMIT 20"
~~~

Nếu cần chạy InfluxQL, truyền --language influxql. Không dựa vào cú pháp SQL rồi quên chọn ngôn ngữ khi gọi một API/client có thể nhận nhiều ngôn ngữ.

### 9.2. HTTP API native v3

Endpoint SQL native là /api/v3/query_sql. Request cần database và query:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header "Accept: application/json" \
  --data-urlencode "db=iot_raw" \
  --data-urlencode "q=SELECT time, sensor, temperature_c FROM environment WHERE time >= now() - INTERVAL '1 hour' LIMIT 20"
~~~

Có thể gửi query dài qua POST JSON. API hỗ trợ các format kết quả như json, jsonl, csv, parquet và pretty tùy cách gọi/phiên bản. Client phải đọc Content-Type và parse đúng format; Parquet là binary, JSONL là từng JSON object theo dòng.

### 9.3. Python client và Arrow result

Client InfluxDB 3 Python có thể thực thi SQL và trả Arrow table:

~~~python
import os
from influxdb_client_3 import InfluxDBClient3

client = InfluxDBClient3(
    token=os.environ["INFLUXDB3_AUTH_TOKEN"],
    host="http://localhost:8181",
    database="iot_raw",
)

table = client.query(
    query="""
        SELECT time, host, usage_active
        FROM cpu
        WHERE time >= now() - INTERVAL '30 minutes'
        LIMIT 100
    """,
    language="sql",
)

print(table.schema)
print(table.select(["time", "host", "usage_active"]))
~~~

Arrow table giữ schema và kiểu cột để ứng dụng có thể tiếp tục xử lý bằng PyArrow hoặc thư viện tương thích. Cần giữ token trong biến môi trường/secret manager; không commit token vào mã nguồn hoặc ghi vào log.

### 9.4. Flight SQL và công cụ BI

InfluxDB 3 hỗ trợ các cách kết nối query khác nhau, bao gồm HTTP và Flight (gRPC). Flight SQL hữu ích khi công cụ phân tích đã hỗ trợ Arrow Flight SQL. Tuy nhiên, không phải mọi client Flight SQL hỗ trợ mọi tính năng riêng của InfluxDB; ví dụ parameterized query và prepared statements có các giới hạn được ghi trong tài liệu API. Kiểm tra khả năng của client và server trước khi chọn giao thức.

## 10. Giới hạn time-series và phạm vi thực thi

### 10.1. Giới hạn time range của InfluxDB 3 Core

Tài liệu InfluxDB 3 Core hiện hành nêu giới hạn query time range khoảng **72 giờ**, áp dụng cho cả dữ liệu gần và dữ liệu lịch sử. Đây là giới hạn query để bảo đảm hiệu năng, không phải retention policy.

Ví dụ database có thể lưu dữ liệu lâu hơn 72 giờ nhưng một query Core không nhất thiết được phép quét một khoảng thời gian dài hơn giới hạn đó. Khi cần phân tích 30 ngày, chia thành các cửa sổ nhỏ hơn, chẳng hạn từng 24 giờ, rồi kết hợp kết quả ở tầng ứng dụng hoặc dùng giải pháp/edition có khả năng phù hợp hơn.

### 10.2. Chia khoảng thời gian thành nhiều query

Ví dụ truy vấn một ngày:

~~~sql
SELECT
  sensor,
  COUNT(*) AS sample_count,
  SUM(energy_wh) AS total_energy_wh
FROM power
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
GROUP BY sensor;
~~~

Lặp lại cho từng ngày và lưu mốc start/end cùng kết quả. Khi ghép aggregate:

- Tổng và count có thể cộng giữa các cửa sổ.
- Mean tổng phải tính từ tổng giá trị chia tổng count, không lấy trung bình không trọng số của các mean ngày nếu số mẫu mỗi ngày khác nhau.
- Min tổng là min của các min cửa sổ; max tổng là max của các max cửa sổ.
- Percentile của nhiều cửa sổ không thể lấy bằng cách trung bình percentile từng cửa sổ.

### 10.3. Query không có time predicate

SQL cho phép query không có điều kiện thời gian:

~~~sql
SELECT *
FROM environment;
~~~

Nhưng query không có time bound có thể trả lượng dữ liệu lớn, mất nhiều thời gian hoặc kết quả bị giới hạn/truncated bởi server, API hoặc client. Với time-series, nên xác định time range trước, chọn cột cần thiết và dùng LIMIT khi chỉ cần kiểm tra mẫu.

### 10.4. UTC và hiển thị timezone

Timestamp trong InfluxDB được biểu diễn theo UTC. Có thể dùng AT TIME ZONE trong biểu thức timestamp để diễn giải một thời điểm theo timezone; thao tác này không thay đổi timestamp gốc trong database. Nếu dashboard cần hiển thị giờ địa phương, hãy xử lý timezone rõ ràng ở query hoặc client, không sửa dữ liệu timestamp gốc để phù hợp múi giờ người xem.

### 10.5. Phân biệt chức năng SQL với write API

SQL trong bài này là ngôn ngữ query. Ingest dữ liệu vào InfluxDB vẫn đi qua các cơ chế ghi như line protocol và write API/client tương ứng. Không dùng SELECT/CTE/JOIN như thể đó là cách gửi point mới vào database. Khi cần lưu kết quả dẫn xuất, dùng luồng ghi/processing phù hợp và quản lý nguồn gốc dữ liệu.

## 11. Lab: nhận diện dialect và chạy query SQL trên InfluxDB 3 Core

Lab này chỉ đọc dữ liệu. Dùng database thử nghiệm đã có table home với các cột time, room, temp và hum. Nếu chưa có sample data, nạp bộ dữ liệu Home sensor theo hướng dẫn Get started của InfluxDB 3 Core trước khi làm lab. Không chạy các bước ghi dữ liệu vào database production.

### 11.1. Chuẩn bị môi trường

Đặt host, database và token trong môi trường:

~~~bash
export INFLUXDB3_HOST="http://localhost:8181"
export INFLUXDB3_DATABASE="iot_lab"
export INFLUXDB3_AUTH_TOKEN="REPLACE_WITH_LAB_TOKEN"
~~~

Token cần quyền query database lab. Nếu dùng server có TLS hoặc host khác, cập nhật URL phù hợp.

### 11.2. Chạy SQL native mặc định

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SELECT time, room, temp, hum
   FROM home
   WHERE time >= now() - INTERVAL '1 day'
   ORDER BY time DESC
   LIMIT 20"
~~~

Không truyền language thì CLI mặc định dùng SQL. Ghi nhận các cột và kiểu dữ liệu được trả về; nếu không có hàng, kiểm tra database, table, token và time range.

### 11.3. Khám phá schema

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW TABLES"
~~~

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW COLUMNS IN home"
~~~

Đối chiếu cột time, tag room và fields temp/hum với data model. Ghi lại kiểu SQL/Arrow và khả năng NULL của từng cột.

### 11.4. Aggregate theo room

~~~sql
SELECT
  room,
  COUNT(temp) AS samples,
  AVG(temp) AS mean_temp,
  MAX(temp) AS max_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
ORDER BY room;
~~~

Xác định mỗi hàng kết quả đại diện cho điều gì. So sánh số hàng trả về với số room có dữ liệu trong time range.

### 11.5. Tính theo cửa sổ thời gian

~~~sql
SELECT
  DATE_BIN(
    INTERVAL '1 hour',
    time,
    '2026-12-07T00:00:00Z'::TIMESTAMP
  ) AS hour_start,
  room,
  AVG(temp) AS mean_temp
FROM home
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T06:00:00Z'
GROUP BY hour_start, room
ORDER BY room, hour_start;
~~~

Nếu sample data không nằm trong ngày 7/12/2026, thay hai mốc thời gian bằng khoảng chứa dữ liệu. Mục tiêu là hiểu DATE_BIN, origin, GROUP BY và time range, không phải thu được một bộ số cố định.

### 11.6. Thử SQL JOIN

Nếu database lab có table environment và alarm_events với cột sensor/time:

~~~sql
SELECT
  e.time,
  e.sensor,
  e.temperature_c,
  a.severity
FROM environment AS e
LEFT JOIN alarm_events AS a
  ON e.sensor = a.sensor
 AND e.time = a.time
WHERE e.time >= now() - INTERVAL '1 day'
LIMIT 100;
~~~

Quan sát hàng không có event: cột severity từ phía phải có thể NULL do LEFT JOIN. Nếu khóa không trùng timestamp, không có hàng ghép; đây là vấn đề dữ liệu/khóa, không nhất thiết là lỗi cú pháp.

### 11.7. So sánh SQL và InfluxQL

Cùng truy vấn đơn giản bằng SQL:

~~~sql
SELECT AVG(temp) AS mean_temp
FROM home
WHERE room = 'Kitchen';
~~~

Và InfluxQL:

~~~sql
SELECT MEAN(temp) AS mean_temp
FROM home
WHERE room = 'Kitchen';
~~~

Để chạy InfluxQL, truyền rõ language:

~~~bash
influxdb3 query \
  --host "$INFLUXDB3_HOST" \
  --database "$INFLUXDB3_DATABASE" \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --language influxql \
  "SELECT MEAN(temp) AS mean_temp FROM home WHERE room = 'Kitchen'"
~~~

Hai câu query có mục tiêu tương đương nhưng cú pháp và phạm vi tính năng không hoàn toàn giống nhau. Thử thêm JOIN/CTE/window function bằng SQL để thấy khác biệt về năng lực ngôn ngữ.

### 11.8. Tiêu chí hoàn thành

- Xác định được CLI mặc định dùng SQL và cách chọn InfluxQL.
- Đọc được schema qua SHOW TABLES và SHOW COLUMNS.
- Viết được SELECT có time predicate, tag filter, ORDER BY và LIMIT.
- Tính được aggregate theo tag.
- Hiểu DATE_BIN và GROUP BY theo cửa sổ.
- Giải thích được JOIN cần khóa ON và vì sao có thể xuất hiện NULL.
- Phân biệt SQL native DataFusion với InfluxQL compatibility.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Query không tìm thấy table | Chọn sai database hoặc sai table name | Kiểm tra database context và SHOW TABLES |
| Identifier có dấu cách/case không khớp | Identifier chưa được quote đúng | Dùng dấu nháy kép cho tên cột/table cần chính xác |
| String predicate không khớp | Dùng dấu nháy kép thay cho string literal hoặc sai giá trị | Dùng dấu nháy đơn cho string |
| Timestamp lọc sai khoảng | Literal không đúng timezone/format hoặc thiếu cast epoch | Dùng RFC3339 UTC hoặc cast epoch rõ ràng |
| Interval không parse | Dùng cú pháp interval không theo SQL reference | Dùng INTERVAL '5 minutes', '1 hour' hoặc đơn vị được hỗ trợ |
| Query trả quá nhiều dữ liệu | Thiếu time predicate, chọn SELECT * hoặc thiếu LIMIT | Thu hẹp time range, chọn cột và giới hạn hàng |
| Query lịch sử dài bị từ chối trên Core | Vượt giới hạn time range khoảng 72 giờ | Chia truy vấn thành các cửa sổ nhỏ hơn |
| JOIN tạo nhiều hàng hơn dự kiến | Join key không duy nhất ở một hoặc hai phía | Kiểm tra duplicate keys; aggregate/deduplicate trước khi join |
| JOIN không có dữ liệu ghép | Timestamp/tag key không trùng hoặc type khác nhau | Kiểm tra schema, time alignment và điều kiện ON |
| GROUP BY báo lỗi | SELECT chứa cột không aggregate và không nằm trong grouping | Đưa cột vào GROUP BY hoặc dùng window function nếu cần giữ từng hàng |
| Cast thất bại | Dữ liệu nguồn không chuyển được sang kiểu đích | Kiểm tra kiểu và giá trị bất thường trước khi cast |
| Hàm SQL không tồn tại | Hàm không nằm trong tập InfluxDB công bố hỗ trợ hoặc khác version | Tra SQL functions reference đúng edition/release |
| Query chạy được ở PostgreSQL nhưng lỗi ở InfluxDB | Khác biệt dialect hoặc tính năng | Viết theo InfluxDB SQL reference; không suy diễn tương thích |
| Flux query không chạy trên InfluxDB 3 | Flux không được hỗ trợ chính thức trên InfluxDB 3 | Chuyển query sang SQL hoặc InfluxQL |

### 12.1. Quy trình chẩn đoán theo lớp

1. **Kết nối và quyền:** xác nhận host, token, database và quyền query.
2. **Dialect:** xác nhận client đang gửi SQL hay InfluxQL.
3. **Schema:** kiểm tra table, column và data type.
4. **Syntax:** kiểm tra identifier quoting, literal, interval, alias và mệnh đề.
5. **Time range:** xác nhận timestamp UTC và giới hạn query của edition.
6. **Semantics:** xác nhận JOIN key, GROUP BY, NULL và kiểu aggregate.
7. **Response:** kiểm tra status, Content-Type, format và cách client parse.

Không sửa query ngẫu nhiên khi chưa biết lỗi thuộc lớp nào. Giữ query nhỏ nhất tái hiện lỗi để tách cú pháp khỏi dữ liệu và workload.

## 13. Nguyên tắc viết SQL phù hợp cho InfluxDB 3

1. **Bắt đầu từ câu hỏi time-series:** xác định metric, tag, time range và độ phân giải cần trả về.
2. **Chọn đúng database/table:** database là context bắt buộc khi gọi CLI/API; measurement được truy vấn như table.
3. **Quote identifier có chủ đích:** ưu tiên dấu nháy kép cho tên cột/table; dùng dấu nháy đơn cho string.
4. **Lọc time sớm:** đặt time predicate trong WHERE để giới hạn phạm vi dữ liệu cần đọc.
5. **Chọn cột cần thiết:** tránh SELECT * trong dashboard/query thường xuyên nếu chỉ cần một vài field.
6. **Chọn đúng kiểu dữ liệu:** kiểm tra SHOW COLUMNS, dùng CAST khi cần và không so sánh các kiểu không tương thích.
7. **Chọn GROUP BY hoặc OVER theo kết quả mong muốn:** GROUP BY làm giảm số hàng; window function giữ hàng và thêm giá trị tính.
8. **Định nghĩa JOIN key rõ:** kết hợp tag/device/time theo khóa có ý nghĩa; kiểm tra duplicate và timestamp không đồng bộ.
9. **Chọn hàm theo độ chính xác:** aggregate exact và approximate có mục tiêu khác nhau; không thay thế lẫn nhau tùy tiện.
10. **Giới hạn kết quả:** dùng LIMIT cho truy vấn kiểm tra; chia cửa sổ nếu cần lịch sử vượt giới hạn của Core.
11. **Chọn query interface đúng:** CLI, HTTP API, Python client hoặc Flight SQL phải truyền đúng language/database và parse đúng format.
12. **Kiểm tra release và edition:** tập cú pháp, hàm, quyền và giới hạn có thể thay đổi; SQL reference của đúng bản triển khai là nguồn quyết định.

## 14. Checklist trước khi đưa query vào ứng dụng

- [ ] Đã xác định đúng InfluxDB 3 edition và version.
- [ ] Đã xác nhận SQL hay InfluxQL là query language cần dùng.
- [ ] Database context và token có quyền query đúng database.
- [ ] Table/column tồn tại theo SHOW TABLES/SHOW COLUMNS.
- [ ] Identifier, string literal, timestamp và interval được quote đúng.
- [ ] Kiểu dữ liệu trong biểu thức và phép cast tương thích.
- [ ] Query có time predicate và time range nằm trong giới hạn của Core.
- [ ] SELECT chỉ trả cột cần thiết; có LIMIT nếu dùng để kiểm tra.
- [ ] GROUP BY, HAVING hoặc OVER được chọn theo semantics mong muốn.
- [ ] JOIN có điều kiện ON rõ ràng và đã kiểm tra duplicate keys.
- [ ] Aggregate/selector/approximate function phù hợp yêu cầu độ chính xác.
- [ ] Client parse đúng Content-Type và response format.
- [ ] Token không nằm trong source code hoặc log.
- [ ] Đã thử query trên database lab và đo thời gian/khối lượng kết quả.

## 15. Câu hỏi tự kiểm tra

1. **SQL và DataFusion khác nhau thế nào?** SQL là ngôn ngữ mô tả truy vấn; DataFusion là query engine triển khai và thực thi SQL trong InfluxDB 3.
2. **DataFusion có phải một database khác phải cài riêng không?** Không; nó là engine được InfluxDB 3 sử dụng bên trong query path.
3. **Vì sao không gọi SQL InfluxDB 3 là PostgreSQL dialect?** Vì quy tắc cú pháp, kiểu dữ liệu và tập hàm được xác định bởi DataFusion cùng các phần mở rộng/giới hạn của InfluxDB.
4. **InfluxDB 3 hỗ trợ những ngôn ngữ query nào?** SQL native và InfluxQL; Flux không được hỗ trợ chính thức trên InfluxDB 3.
5. **Measurement tương ứng với khái niệm nào trong InfluxDB 3?** Table.
6. **Tags và fields được biểu diễn thế nào trong SQL?** Đều là columns; tags thường dùng định danh/nhóm, fields chứa giá trị đo.
7. **Dấu nháy kép và dấu nháy đơn dùng cho gì?** Dấu nháy kép cho identifier; dấu nháy đơn cho string literal.
8. **GROUP BY khác window function thế nào?** GROUP BY gom nhiều hàng thành kết quả nhóm; OVER tính trên nhóm hàng nhưng vẫn giữ danh tính từng hàng.
9. **JOIN cần gì để ghép hai table?** Điều kiện ON xác định cột khóa; cần kiểm tra timestamp và tính duy nhất của khóa.
10. **DATE_BIN dùng để làm gì?** Đưa timestamp vào các cửa sổ thời gian có độ dài cố định theo origin.
11. **SHOW COLUMNS giúp gì?** Kiểm tra tên cột, kiểu dữ liệu và khả năng NULL trước khi viết query.
12. **Giới hạn time range khoảng 72 giờ áp dụng ở đâu?** Tài liệu InfluxDB 3 Core hiện hành nêu giới hạn này cho query range, không phải retention.
13. **SQL query có ghi point vào database không?** Không; ghi dữ liệu dùng line protocol/write API/client ghi tương ứng.
14. **Nếu query chạy ở PostgreSQL nhưng lỗi ở InfluxDB 3, xử lý thế nào?** Đối chiếu SQL reference của InfluxDB 3 và kiểm tra dialect, function, type, syntax theo đúng version.

## 16. Tài liệu tham khảo chính thức

- [InfluxDB 3 Core — SQL reference documentation](https://docs.influxdata.com/influxdb3/core/reference/sql/): cú pháp SQL, identifier, literal, operator, clause, JOIN, UNION, window và function.
- [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): SELECT/FROM/WHERE và time boundaries.
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): kiểu SQL, ánh xạ Arrow, cast và numeric types.
- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/): SHOW TABLES, SHOW COLUMNS và information_schema.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): lựa chọn SQL/InfluxQL, CLI, HTTP API, client và giới hạn query time range.
- [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): hướng dẫn SQL, aggregate, cast, compare, gap filling và parameterized query.
- [InfluxDB 3 Core — SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/): danh sách hàm aggregate, selector, time/date, math, string, conditional và window.
- [InfluxDB 3 Core — SQL JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/): cú pháp và các kiểu JOIN.
- [InfluxDB 3 Core — Get started/data model](https://docs.influxdata.com/influxdb3/core/get-started/): database/table/column và các công cụ truy cập InfluxDB 3.
- [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/): khác biệt các sản phẩm InfluxDB 3 và ngôn ngữ query được hỗ trợ.
- [Apache Arrow DataFusion SQL reference](https://datafusion.apache.org/user-guide/sql/index.html): nền tảng SQL của DataFusion; đối chiếu cùng tài liệu InfluxDB để xác định phạm vi sản phẩm.

**Kết quả cần nhớ:** DataFusion là query engine SQL của InfluxDB 3; InfluxDB mở rộng engine này bằng mô hình database/table/time-series và các hàm phù hợp dữ liệu chuỗi thời gian. SQL có khả năng quan hệ rộng hơn InfluxQL ở các thao tác JOIN, UNION, CTE và window function, trong khi InfluxQL hữu ích cho tương thích query cũ. Phương ngữ thực tế được quyết định bởi SQL reference của InfluxDB 3 và phiên bản/edition đang chạy, không phải bởi giả định rằng mọi câu SQL từ một hệ quản trị khác đều tương thích.
