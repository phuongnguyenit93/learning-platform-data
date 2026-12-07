# JOIN và UNION theo hỗ trợ của sản phẩm, phiên bản

> **Chương:** SQL cơ bản (3.x)  
> **Phạm vi:** Phân biệt JOIN và UNION trong SQL của InfluxDB 3; chọn đúng kiểu kết hợp dữ liệu chuỗi thời gian; hiểu điều kiện ghép, null, duplicate, kiểu cột và các giới hạn theo sản phẩm/dialect.  
> **Nguyên tắc:** InfluxDB 3 SQL hỗ trợ JOIN và UNION. InfluxQL là ngôn ngữ khác và không có JOIN. Flux có các hàm join/union riêng trong InfluxDB 2.x; cú pháp Flux không phải SQL.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích JOIN ghép dữ liệu theo chiều ngang dựa trên điều kiện khóa, còn UNION nối các tập kết quả theo chiều dọc.
2. Chọn INNER, LEFT, RIGHT hoặc FULL OUTER JOIN theo yêu cầu giữ bản ghi.
3. Viết điều kiện JOIN cho dữ liệu cảm biến, metrics và sự kiện bằng timestamp cùng tag định danh thiết bị.
4. Nhận biết JOIN theo timestamp là phép so khớp chính xác, không tự tìm điểm gần nhất.
5. Tránh nhân bản hàng ngoài ý muốn khi khóa JOIN không duy nhất ở một hoặc cả hai phía.
6. Dùng UNION và UNION ALL đúng mục đích; chuẩn hóa số cột, thứ tự cột và kiểu dữ liệu.
7. Phân biệt hỗ trợ của SQL với InfluxQL và Flux.
8. Kiểm tra tính năng theo sản phẩm và release đang chạy trước khi triển khai truy vấn.

## 2. JOIN và UNION giải quyết hai bài toán khác nhau

InfluxDB 3 lưu dữ liệu theo database và table (measurement). Một hệ thống có thể lưu nhiệt độ, áp suất, trạng thái máy và sự kiện cảnh báo trong các table khác nhau. Khi truy vấn, có hai nhu cầu thường gặp:

- Ghép các cột liên quan của hai table vào cùng một hàng, ví dụ nhiệt độ tại một thiết bị cùng với sự kiện xảy ra đúng thời điểm đó. Đây là **JOIN**.
- Nối các hàng từ nhiều table có cấu trúc đầu ra tương thích thành một tập kết quả, ví dụ đưa nhiệt độ và áp suất vào cùng một danh sách sự kiện đo. Đây là **UNION**.

| Tiêu chí | JOIN | UNION / UNION ALL |
|---|---|---|
| Cách kết hợp | Theo chiều ngang: thêm cột từ phía còn lại | Theo chiều dọc: thêm hàng vào cùng kết quả |
| Điều kiện | `ON` xác định cột khóa dùng để ghép | Không có `ON`; hai SELECT phải có schema tương thích |
| Số cột đầu ra | Thường nhiều cột hơn đầu vào | Số cột phải bằng số cột của mỗi nhánh |
| Bản ghi không có cặp | Phụ thuộc INNER/LEFT/RIGHT/FULL | Vẫn được nối nếu SELECT của nhánh trả ra hàng |
| Duplicate | Có thể nhân hàng khi khóa không duy nhất | `UNION` loại hàng trùng; `UNION ALL` giữ mọi hàng |
| Dùng khi | Cần bổ sung thuộc tính hoặc sự kiện cho một bản ghi | Cần hợp nhất nhiều nguồn cùng một dạng hàng |

Ví dụ trực quan:

~~~text
JOIN

sensor_metrics                 sensor_events
time       device temp         time       device severity
10:00:00   s17    28.6         10:00:00   s17    warn
10:01:00   s17    29.1         10:02:00   s17    crit

LEFT JOIN theo time + device
time       device temp  severity
10:00:00   s17    28.6  warn
10:01:00   s17    29.1  NULL

UNION ALL

temperature_readings          pressure_readings
time       device value       time       device value
10:00:00   s17    28.6        10:00:00   s17    101.2

Nối hàng thành một kết quả chuẩn hóa
metric       time       device value
temperature  10:00:00   s17    28.6
pressure     10:00:00   s17    101.2
~~~

Không dùng UNION để cố ghép hai phép đo vào hai cột trên cùng một hàng. Không dùng JOIN nếu chỉ cần xếp chồng các bản ghi có cùng schema.

## 3. Ranh giới hỗ trợ: SQL, InfluxQL và Flux

InfluxDB 3 cung cấp SQL và InfluxQL. SQL là query language chính của thế hệ v3; InfluxQL được duy trì cho các workload tương thích với InfluxDB v1. Hai ngôn ngữ có bề mặt cú pháp và mức tính năng khác nhau.

| Sản phẩm / dialect | SQL JOIN | SQL UNION | Ghi chú |
|---|---|---|---|
| InfluxDB 3 Core — SQL | Có | Có | Tài liệu SQL Core mô tả JOIN và UNION; Core hiện có giới hạn time range query riêng |
| InfluxDB 3 Enterprise — SQL | Có | Có | SQL dựa trên Apache DataFusion; tài liệu mô tả JOIN, UNION và các truy vấn phức tạp |
| InfluxDB 3 Cloud — SQL | Có | Có | Dịch vụ cloud-hosted dựa trên Enterprise; dùng tài liệu Cloud tương ứng |
| InfluxDB Cloud Serverless — SQL | Có | Có | API surface khác Core/Enterprise nhưng tài liệu SQL có JOIN và UNION |
| InfluxDB Cloud Dedicated — SQL | Có | Có | Tài liệu SQL Dedicated mô tả JOIN và UNION |
| InfluxDB Clustered — SQL | Có | Có | Tài liệu SQL Clustered mô tả JOIN và UNION |
| InfluxDB 3 — InfluxQL | Không có JOIN | Không có mệnh đề SQL UNION | InfluxQL không cung cấp đầy đủ tính năng SQL |
| InfluxDB 1.x/2.x — InfluxQL | Không có JOIN | Không có mệnh đề SQL UNION | Đây không phải SQL engine của InfluxDB 3 |
| InfluxDB 2.x — Flux | Có hàm `join` | Có hàm `union()` | Là function pipeline của Flux, không phải câu lệnh SQL |

**Lưu ý về phiên bản:** các trang tham chiếu JOIN/UNION hiện hành mô tả cú pháp theo từng sản phẩm, nhưng không nêu một số phiên bản tối thiểu chung để áp dụng cho mọi sản phẩm và deployment. Vì vậy không suy ra feature floor từ một trang tài liệu của sản phẩm khác. Ghi lại server product/version, đối chiếu release notes và chạy truy vấn kiểm tra trên đúng instance trước khi đưa vào production.

### 3.1. SQL trong InfluxDB 3

InfluxDB 3 SQL dùng query engine dựa trên Apache DataFusion và bổ sung chức năng dành cho dữ liệu chuỗi thời gian. Tài liệu InfluxData nêu rõ SQL hỗ trợ các truy vấn phức tạp gồm JOIN, UNION, window functions và nhiều biểu thức khác.

CLI trên InfluxDB 3 Core/Enterprise có thể chỉ định database và query language:

~~~bash
influxdb3 query \
  --database sensor_lab \
  "SELECT time, device_id FROM sensor_metrics
   WHERE time >= now() - INTERVAL '1 hour'"
~~~

SQL là language mặc định trong ví dụ CLI. Nếu muốn chạy InfluxQL, cần chọn `--language influxql`. Với Cloud products, dùng query interface/API được sản phẩm đó hỗ trợ; không giả định mọi dịch vụ có cùng endpoint hoặc cách xác thực.

### 3.2. InfluxQL không phải SQL rút gọn

InfluxQL có cú pháp giống SQL ở các phần như SELECT, WHERE và GROUP BY, nhưng không có toàn bộ khả năng của SQL. Tài liệu InfluxData nêu rõ InfluxQL không hỗ trợ JOIN. Cú pháp InfluxQL cũng không có mệnh đề UNION của SQL.

Do đó:

- Không sao chép `SELECT ... JOIN ...` vào query InfluxQL.
- Không giả định `UNION ALL` hoạt động chỉ vì InfluxQL chấp nhận SELECT.
- Nếu workload cần JOIN/UNION trong InfluxDB 3, chọn SQL và xác minh SQL endpoint/API của sản phẩm.
- Nếu đang duy trì ứng dụng InfluxQL cũ, có thể tiếp tục dùng các truy vấn InfluxQL được hỗ trợ; phần kết hợp dữ liệu phải được xử lý ở tầng ứng dụng hoặc chuyển đổi có chủ đích sang SQL.

### 3.3. Flux trong InfluxDB 2.x có join/union riêng

Flux có package/hàm `join` để ghép streams và hàm `union()` để hợp nhất streams. Đây là mô hình stream-of-tables và pipeline function, khác cú pháp SQL JOIN/UNION. Không gửi Flux script đến SQL query endpoint của InfluxDB 3 và mong engine tự chuyển đổi.

## 4. JOIN trong InfluxDB 3 SQL

JOIN kết hợp các hàng từ table bên trái và table bên phải khi các giá trị trong điều kiện `ON` khớp nhau. JOIN thường dùng để ghép:

- Metrics với trạng thái hoặc sự kiện của thiết bị.
- Số liệu sản xuất với bản ghi lỗi trên cùng dây chuyền.
- Dữ liệu cảm biến với metadata thiết bị được lưu trong table khác.
- Các bảng đo có chung `time`, `device_id`, `site` hoặc một khóa nghiệp vụ khác.

### 4.1. Các kiểu JOIN được hỗ trợ

| Kiểu | Hàng được giữ | Khi nào dùng |
|---|---|---|
| `INNER JOIN` | Chỉ hàng có cặp khớp ở cả hai phía | Chỉ phân tích thời điểm có cả metric và event |
| `LEFT JOIN` / `LEFT OUTER JOIN` | Tất cả hàng bên trái; cột bên phải là NULL nếu không khớp | Giữ toàn bộ metrics và bổ sung event nếu có |
| `RIGHT JOIN` / `RIGHT OUTER JOIN` | Tất cả hàng bên phải; cột bên trái là NULL nếu không khớp | Giữ mọi event và bổ sung metric khi có |
| `FULL JOIN` / `FULL OUTER JOIN` | Tất cả hàng hai phía; phía không khớp có NULL | Đối soát hai nguồn độc lập và tìm dữ liệu chỉ có ở một bên |

Ví dụ dùng bảng sản xuất `prod_line` và bảng `errors`:

~~~sql
SELECT
    prod_line.time,
    prod_line.station,
    prod_line.produced,
    errors.level,
    errors.message
FROM prod_line
LEFT JOIN errors
    ON prod_line.time = errors.time
   AND prod_line.station = errors.station
ORDER BY prod_line.time;
~~~

LEFT JOIN giữ mọi điểm sản xuất, kể cả khi tại thời điểm đó không có lỗi. Khi không có hàng tương ứng trong `errors`, các cột `level` và `message` trả về NULL.

### 4.2. Điều kiện ON: so khớp bằng

Tài liệu JOIN của InfluxDB 3 mô tả điều kiện `ON` dùng toán tử so sánh bằng `=` để so sánh các cột ở hai phía. Có thể kết hợp nhiều điều kiện bằng `AND`, ví dụ:

~~~sql
ON metrics.time = events.time
AND metrics.device_id = events.device_id
AND metrics.site = events.site
~~~

Đừng chỉ JOIN bằng `time` nếu nhiều thiết bị cùng ghi tại một timestamp. Nếu chỉ ghép theo time, dữ liệu của thiết bị này có thể kết hợp nhầm với event của thiết bị khác.

**JOIN theo timestamp là so khớp chính xác.** Nếu metric được ghi lúc `10:00:00.000` và event lúc `10:00:00.200`, điều kiện bằng trên timestamp không khớp. JOIN không tự tìm event gần nhất hoặc trong một khoảng ± vài giây.

Khi nguồn có chu kỳ lấy mẫu khác nhau, hãy:

1. Xác định độ phân giải nghiệp vụ, ví dụ một phút.
2. Dùng `date_bin()` hoặc phép tổng hợp phù hợp để đưa hai nguồn về cùng time bucket.
3. Gom mỗi phía về tối đa một hàng cho từng khóa bucket/device nếu muốn tránh nhân hàng.
4. JOIN trên bucket timestamp và định danh thiết bị.

### 4.3. Ví dụ JOIN metrics với event theo thời gian chính xác

Giả sử:

- `sensor_metrics` có `time`, `device_id`, `temperature_c`.
- `sensor_events` có `time`, `device_id`, `severity`, `event_type`.

Truy vấn sau giữ tất cả metrics và thêm event nếu cùng thiết bị, cùng timestamp:

~~~sql
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity,
    e.event_type
FROM sensor_metrics AS m
LEFT JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
WHERE m.time >= now() - INTERVAL '1 hour'
ORDER BY m.time, m.device_id;
~~~

Nếu chỉ muốn các phép đo có event khớp, đổi `LEFT JOIN` thành `INNER JOIN`. Nếu muốn giữ toàn bộ event, đảo phía trái/phải hoặc dùng `RIGHT JOIN`.

### 4.4. JOIN sau khi căn chỉnh theo time bucket

Nếu metrics được ghi mỗi giây nhưng event có timestamp không trùng chính xác, có thể gom dữ liệu thành từng phút trước khi JOIN:

~~~sql
WITH metric_1m AS (
    SELECT
        date_bin(
            INTERVAL '1 minute',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS bucket_time,
        device_id,
        avg(temperature_c) AS avg_temperature_c
    FROM sensor_metrics
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, device_id
),
event_1m AS (
    SELECT
        date_bin(
            INTERVAL '1 minute',
            time,
            '1970-01-01T00:00:00Z'::TIMESTAMP
        ) AS bucket_time,
        device_id,
        count(*) AS event_count
    FROM sensor_events
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, device_id
)
SELECT
    m.bucket_time,
    m.device_id,
    m.avg_temperature_c,
    COALESCE(e.event_count, 0) AS event_count
FROM metric_1m AS m
LEFT JOIN event_1m AS e
    ON m.bucket_time = e.bucket_time
   AND m.device_id = e.device_id
ORDER BY m.bucket_time, m.device_id;
~~~

Hai CTE được lọc theo cùng khoảng thời gian và gom về một hàng cho mỗi phút/thiết bị trước khi JOIN. `COALESCE(..., 0)` chỉ phù hợp ở đây vì `event_count` có ý nghĩa là số sự kiện; không dùng quy tắc này để biến mọi field đo bị thiếu thành số 0.

`date_bin()` tạo time buckets có cùng mốc căn chỉnh. Đây là ghép theo bucket nghiệp vụ, không phải nearest-neighbor join. Nếu một thiết bị có nhiều event trong cùng phút, CTE đã gom chúng thành `event_count`; nếu cần giữ từng event, phải chọn cách xử lý quan hệ một-nhiều có chủ đích.

## 5. Những lỗi JOIN thường gặp

### 5.1. Thiếu điều kiện định danh thiết bị

Query chỉ JOIN theo `time` có thể ghép chéo dữ liệu của nhiều thiết bị cùng thời điểm. Thêm `device_id`, `site`, `station` hoặc các khóa cần thiết vào `ON`.

### 5.2. Khóa không duy nhất làm nhân số hàng

Giả sử bên trái có hai metrics cùng `time/device_id`, bên phải có ba events cùng `time/device_id`. JOIN theo hai cột đó tạo tối đa sáu hàng cho khóa này. Đây là quan hệ many-to-many hợp lệ theo SQL, nhưng có thể làm tổng, count hoặc biểu đồ bị phóng đại.

Trước khi JOIN:

- Kiểm tra số hàng trên mỗi khóa.
- Aggregate hoặc deduplicate từng phía nếu mục tiêu là một hàng cho mỗi khóa.
- Nếu cần một event duy nhất, xác định quy tắc chọn event (ví dụ severity cao nhất hoặc event mới nhất) trước khi JOIN.
- Không dùng `DISTINCT` sau JOIN như cách che giấu một khóa không đúng.

### 5.3. Tên cột trùng nhau

Nếu hai table cùng có `time`, `device_id` hoặc `site`, tham chiếu không định danh có thể gây lỗi ambiguous column. Dùng alias và fully-qualified column:

~~~sql
SELECT
    m.time AS metric_time,
    e.time AS event_time,
    m.device_id,
    m.temperature_c,
    e.severity
FROM sensor_metrics AS m
FULL OUTER JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id;
~~~

Đặt alias rõ ràng cho hai cột time nếu muốn phân biệt chúng trong output. Với FULL OUTER JOIN, một phía có thể NULL; nếu cần một timestamp chung cho kết quả, có thể dùng `COALESCE(m.time, e.time) AS time`.

### 5.4. NULL không bằng NULL

Trong SQL, phép so sánh `NULL = NULL` không trả TRUE. Nếu khóa JOIN có giá trị NULL, các hàng đó không khớp theo phép bằng thông thường. Thiết kế khóa ghép nên dùng các cột định danh có giá trị đầy đủ; nếu nghiệp vụ cần xử lý missing key, xác định quy tắc riêng và kiểm thử kỹ.

### 5.5. JOIN sai độ phân giải thời gian

Không JOIN timestamp của nguồn lấy mẫu 1 giây với timestamp của nguồn lấy mẫu 1 phút rồi mong server tự căn chỉnh. Nếu cần liên kết theo phút, hãy tạo bucket ở cả hai phía và JOIN trên cùng bucket key; nếu cần event gần nhất theo thời gian, chọn giải pháp xử lý phù hợp ngoài điều kiện equality JOIN đã được tài liệu hóa.

## 6. UNION và UNION ALL trong InfluxDB 3 SQL

UNION kết hợp kết quả của hai hoặc nhiều SELECT thành một result set. Mỗi SELECT có thể đọc một table/measurement khác nhau, miễn là schema đầu ra tương thích.

### 6.1. Điều kiện tương thích schema

Mỗi nhánh SELECT phải có:

- Cùng số lượng cột.
- Cột theo cùng thứ tự.
- Kiểu dữ liệu giống nhau hoặc tương thích.

Tên cột kết quả được xác định theo phần SELECT đầu tiên trong biểu thức UNION. Dùng alias nhất quán để người dùng kết quả không phải đoán cột nào đến từ nguồn nào.

### 6.2. UNION loại hàng trùng, UNION ALL giữ tất cả

| Cú pháp | Duplicate | Dùng khi |
|---|---|---|
| `UNION` | Loại các hàng trùng hoàn toàn trong kết quả | Muốn tập kết quả có hàng duy nhất theo toàn bộ cột được chọn |
| `UNION ALL` | Giữ mọi hàng, kể cả hàng giống nhau | Muốn hợp nhất dữ liệu gốc, event hoặc measurements mà không làm mất bản ghi |

`UNION` so sánh toàn bộ hàng trong projection, không tự hiểu duplicate theo `device_id + time` nếu truy vấn có thêm cột `metric` hoặc `source`. Nếu muốn deduplicate theo khóa nghiệp vụ, cần viết logic rõ ràng bằng GROUP BY/window/selector phù hợp.

Với telemetry, `UNION ALL` thường là lựa chọn an toàn hơn khi mỗi hàng là một lần đo có ý nghĩa. Dùng `UNION` chỉ khi loại bỏ hàng trùng hoàn toàn là yêu cầu nghiệp vụ.

### 6.3. Chuẩn hóa hai measurement khác schema

Giả sử:

- `temperature_readings`: `time`, `device_id`, `temperature_c`.
- `pressure_readings`: `time`, `device_id`, `pressure_kpa`.

Hai table không có cùng field key, nhưng có thể chiếu thành một schema chung:

~~~sql
SELECT
    'temperature' AS metric,
    time,
    device_id,
    CAST(temperature_c AS DOUBLE) AS value
FROM temperature_readings
WHERE time >= now() - INTERVAL '1 hour'

UNION ALL

SELECT
    'pressure' AS metric,
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value
FROM pressure_readings
WHERE time >= now() - INTERVAL '1 hour'

ORDER BY time, device_id, metric;
~~~

Hai nhánh cùng trả bốn cột theo thứ tự `metric`, `time`, `device_id`, `value`. Cột `metric` cho biết nguồn/ý nghĩa của giá trị; `CAST` đưa hai kiểu số về cùng kiểu `DOUBLE`. `UNION ALL` giữ toàn bộ readings.

Không gộp temperature và pressure vào một cột value nếu downstream không có cách phân biệt đơn vị. Cột `metric` hoặc `unit` là metadata quan trọng để tránh diễn giải nhầm 28.6°C thành 28.6 kPa.

### 6.4. UNION hai truy vấn cùng schema

UNION cũng hữu ích khi dữ liệu cùng measurement được chia thành hai nhóm truy vấn, chẳng hạn các bản ghi cảnh báo critical và warning:

~~~sql
SELECT
    time,
    device_id,
    severity,
    event_type
FROM sensor_events
WHERE severity = 'critical'
  AND time >= now() - INTERVAL '24 hours'

UNION ALL

SELECT
    time,
    device_id,
    severity,
    event_type
FROM sensor_events
WHERE severity = 'warning'
  AND time >= now() - INTERVAL '24 hours'

ORDER BY time DESC;
~~~

Nếu hai điều kiện không thể trùng nhau, UNION và UNION ALL có thể cho cùng kết quả. Tuy nhiên, UNION ALL biểu đạt rõ ý định giữ mọi hàng và tránh bước loại duplicate không cần thiết.

### 6.5. Khi schema không khớp

Nếu một nhánh trả INTEGER còn nhánh kia trả DOUBLE, hãy cast về kiểu chung. Nếu một nhánh không có cột tương ứng, tạo giá trị có kiểu phù hợp:

~~~sql
SELECT
    time,
    device_id,
    temperature_c AS value,
    'temperature' AS metric
FROM temperature_readings

UNION ALL

SELECT
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value,
    'pressure' AS metric
FROM pressure_readings;
~~~

Nếu thiếu cột trong một nguồn, có thể dùng `CAST(NULL AS DOUBLE) AS value` hoặc một giá trị NULL với kiểu được xác định rõ. Đừng dựa vào ép kiểu ngầm khi các nhánh có kiểu dữ liệu khác nhau.

## 7. Chọn JOIN hay UNION trong bài toán thực tế

| Bài toán | Cách phù hợp | Lý do |
|---|---|---|
| Gắn severity của event vào metric cùng thiết bị/cùng timestamp | JOIN | Cần thêm cột event vào hàng metric |
| Giữ mọi metric dù không có event | LEFT JOIN | Bảo toàn phía metrics |
| Tìm event không có metric tương ứng | RIGHT JOIN hoặc đổi phía với LEFT JOIN | Bảo toàn phía event |
| Đối soát mọi hàng của hai nguồn | FULL OUTER JOIN | Giữ cả hai phía và nhận biết hàng thiếu cặp |
| Gộp nhiệt độ và áp suất thành danh sách readings | UNION ALL | Hai loại đo trở thành các hàng có schema chung |
| Gộp cảnh báo từ hai hệ thống nguồn | UNION ALL | Nối các event rows theo schema chuẩn hóa |
| Loại các hàng trùng hoàn toàn sau khi gộp | UNION | Deduplicate toàn bộ projection |
| Đưa hai field đo vào hai cột cùng timestamp | JOIN hoặc aggregate/pivot logic phù hợp | Cần ghép theo khóa, không phải nối hàng |

Một câu hỏi hữu ích trước khi viết SQL: **kết quả cần thêm cột cho mỗi bản ghi, hay thêm bản ghi vào danh sách?** Câu trả lời thường xác định JOIN hay UNION.

## 8. Phạm vi và giới hạn theo sản phẩm

### 8.1. Những gì tài liệu SQL hiện hành xác nhận

Các trang SQL reference theo từng sản phẩm InfluxDB 3 hiện hành mô tả JOIN và UNION:

| Product docs | JOIN types được liệt kê | UNION / UNION ALL |
|---|---|---|
| Core | INNER, LEFT, RIGHT, FULL | Có |
| Enterprise | INNER, LEFT, RIGHT, FULL | Có |
| Cloud | INNER, LEFT, RIGHT, FULL | Có |
| Cloud Serverless | INNER, LEFT, RIGHT, FULL | Có |
| Cloud Dedicated | INNER, LEFT, RIGHT, FULL | Có |
| Clustered | INNER, LEFT, RIGHT, FULL | Có |

Đây là phạm vi theo SQL reference hiện hành. API surface, authentication, deployment model và giới hạn truy vấn vẫn khác nhau giữa các sản phẩm. Một truy vấn chạy được trên Core không tự động chứng minh các giới hạn vận hành hoặc API của Cloud Serverless, Cloud Dedicated hay Clustered giống nhau.

### 8.2. Giới hạn truy vấn riêng của Core

Tài liệu InfluxDB 3 Core hiện hành nêu query time range bị giới hạn khoảng **72 giờ**, áp dụng cho cả dữ liệu gần đây và lịch sử. Giới hạn này là đặc điểm của Core được tài liệu mô tả; không áp dụng suy luận sang Enterprise hoặc mọi Cloud product.

Khi JOIN hai table trong Core:

- Giữ time range của cả hai nhánh trong giới hạn sản phẩm.
- Đặt filter thời gian trong từng CTE/SELECT nguồn trước khi JOIN.
- Nếu cần phân tích lịch sử dài hơn, kiểm tra product/edition phù hợp hoặc chia truy vấn theo các cửa sổ được hỗ trợ.

### 8.3. Không có một minimum version chung trong trang cú pháp

Các trang JOIN/UNION hiện hành mô tả tính năng và cú pháp theo sản phẩm, nhưng không công bố một version floor thống nhất cho toàn bộ sản phẩm. Vì vậy:

1. Xác định chính xác sản phẩm đang chạy: Core, Enterprise, Cloud, Serverless, Dedicated hay Clustered.
2. Ghi nhận server release/version từ thông tin quản trị/logs của instance.
3. Đọc đúng bộ docs theo product đó, không trộn tài liệu Cloud Serverless với Core.
4. Kiểm tra release notes nếu cần xác định tính năng được thêm hoặc thay đổi ở release nào.
5. Chạy feature probe nhỏ với JOIN và UNION trên staging hoặc database kiểm thử.
6. Chỉ sau khi kiểm tra thành công mới đưa truy vấn vào ứng dụng production.

Phiên bản CLI và phiên bản server là hai thông tin khác nhau; không dùng `influxdb3 --version` của client làm bằng chứng duy nhất cho feature set của server.

## 9. Cách kiểm tra JOIN và UNION trên đúng instance

### 9.1. Xác định table và column trước

Trên InfluxDB 3 SQL:

~~~sql
SHOW TABLES;
~~~

~~~sql
SHOW COLUMNS IN sensor_metrics;
~~~

Kiểm tra tên cột, kiểu dữ liệu và tên table trước khi viết JOIN. Đặc biệt xác nhận cột time, tag thiết bị và field đo tồn tại ở đúng hai phía.

### 9.2. Feature probe cho JOIN

Chạy query nhỏ, có time range rõ:

~~~sql
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity
FROM sensor_metrics AS m
LEFT JOIN sensor_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
WHERE m.time >= now() - INTERVAL '5 minutes'
LIMIT 20;
~~~

Nếu lỗi:

- Xác nhận query language đang là SQL, không phải InfluxQL.
- Xác nhận sản phẩm/release hỗ trợ SQL JOIN.
- Kiểm tra table và cột có đúng tên/case không.
- Qualify cột trùng tên bằng alias.
- Kiểm tra điều kiện ON có dùng equality và các cột có kiểu tương thích.
- Kiểm tra time range theo giới hạn product.

### 9.3. Feature probe cho UNION ALL

~~~sql
SELECT
    time,
    device_id,
    CAST(temperature_c AS DOUBLE) AS value,
    'temperature' AS metric
FROM temperature_readings
WHERE time >= now() - INTERVAL '5 minutes'

UNION ALL

SELECT
    time,
    device_id,
    CAST(pressure_kpa AS DOUBLE) AS value,
    'pressure' AS metric
FROM pressure_readings
WHERE time >= now() - INTERVAL '5 minutes'
LIMIT 20;
~~~

Nếu lỗi schema:

- Đếm số cột của từng nhánh.
- So sánh thứ tự cột.
- So sánh kiểu dữ liệu; cast về kiểu chung.
- Đặt alias nhất quán.
- Xác minh mỗi nhánh đều trả kiểu timestamp và identifier phù hợp.

### 9.4. Test dữ liệu ranh giới

Một query chỉ chạy thành công chưa chứng minh kết quả đúng. Tạo hoặc chọn tập dữ liệu nhỏ có các tình huống:

- Một metric có event khớp chính xác.
- Một metric không có event.
- Một event không có metric.
- Hai events có cùng device/time.
- Hai devices có cùng timestamp.
- Hai nguồn có timestamp lệch nhau vài mili giây.
- Hai nhánh UNION có hàng trùng hoàn toàn.
- Hai nhánh UNION có field numeric khác kiểu.

Kiểm tra số hàng, NULL, duplicate và cột đầu ra để xác nhận semantics.

## 10. Tối ưu JOIN và UNION

### 10.1. Lọc từng phía trước khi JOIN

Đưa time range và filter tag vào mỗi nhánh trước khi ghép. Không đọc toàn bộ lịch sử nếu chỉ cần một giờ:

~~~sql
WITH recent_metrics AS (
    SELECT time, device_id, temperature_c
    FROM sensor_metrics
    WHERE time >= now() - INTERVAL '1 hour'
      AND site = 'hcm'
),
recent_events AS (
    SELECT time, device_id, severity, event_type
    FROM sensor_events
    WHERE time >= now() - INTERVAL '1 hour'
      AND site = 'hcm'
)
SELECT
    m.time,
    m.device_id,
    m.temperature_c,
    e.severity,
    e.event_type
FROM recent_metrics AS m
LEFT JOIN recent_events AS e
    ON m.time = e.time
   AND m.device_id = e.device_id
ORDER BY m.time;
~~~

### 10.2. Chỉ chọn cột cần thiết

Tránh `SELECT *` khi hai table có nhiều cột trùng tên hoặc payload lớn. Liệt kê cột cần dùng, đặt alias và không kéo thêm field không cần thiết.

### 10.3. Kiểm soát số hàng trước khi JOIN

Nếu mỗi phía có nhiều hàng cho cùng một khóa, kết quả có thể tăng theo tích số hàng khớp. Aggregate/deduplicate trước JOIN khi nghiệp vụ yêu cầu một hàng cho mỗi khóa. Đừng aggregate tùy tiện nếu cần giữ từng event riêng.

### 10.4. Ưu tiên UNION ALL khi không cần deduplicate

`UNION` phải loại duplicate trong kết quả; bước này có thể tốn thêm tài nguyên. Nếu mọi reading/event đều có ý nghĩa và muốn giữ lại toàn bộ, dùng `UNION ALL`.

### 10.5. Đặt ORDER BY ở kết quả cuối

UNION không đảm bảo thứ tự hàng giữa các nhánh. Nếu consumer cần dữ liệu theo thời gian, đặt `ORDER BY` ở cuối biểu thức UNION. Với JOIN cũng nên chỉ rõ thứ tự khi output được dùng làm báo cáo hoặc API response.

## 11. Bài thực hành tổng hợp

### Bài 1 — Giữ toàn bộ metrics

Yêu cầu: hiển thị tất cả nhiệt độ của thiết bị, kể cả khi không có event.

**Đáp án:** Dùng `LEFT JOIN` với metrics ở phía trái; ghép theo cả time và device_id. Hàng không có event vẫn tồn tại và cột event là NULL.

### Bài 2 — Chỉ lấy các phép đo có cảnh báo

Yêu cầu: chỉ xem metrics có event tương ứng.

**Đáp án:** Dùng `INNER JOIN`; kiểm tra khóa ghép có đủ time và device_id. Nếu event và metric không cùng timestamp, cần căn chỉnh time bucket trước.

### Bài 3 — Đối soát event không có metric

Yêu cầu: giữ mọi event để tìm thiết bị gửi cảnh báo nhưng không có metric cùng thời điểm.

**Đáp án:** Dùng `RIGHT JOIN` với metrics bên trái và events bên phải, hoặc đảo hai phía và dùng `LEFT JOIN`. Lọc các cột của phía metrics là NULL để tìm event không có cặp.

### Bài 4 — Gộp hai loại cảm biến

Yêu cầu: tạo một danh sách readings có cột metric, time, device_id và value.

**Đáp án:** Chuẩn hóa hai SELECT cùng số cột, thứ tự và kiểu; dùng `UNION ALL` để giữ mọi lần đo. Thêm metric label để phân biệt đơn vị/ý nghĩa.

### Bài 5 — UNION có làm mất dữ liệu không?

Yêu cầu: hai nguồn có cùng một hàng time/device/value; muốn giữ cả hai nguồn để kiểm toán.

**Đáp án:** Dùng `UNION ALL`. Nếu dùng `UNION`, hàng trùng hoàn toàn có thể bị loại. Có thể thêm source label để phân biệt nguồn, nhưng vẫn chọn UNION ALL nếu cần giữ mọi bản ghi.

### Bài 6 — Vì sao JOIN trả nhiều hàng hơn dự kiến?

Yêu cầu: một metric ghép với ba event cùng device/time nhưng kết quả có ba hàng.

**Đáp án:** Đây là quan hệ một-nhiều: một khóa phía metrics khớp ba hàng phía events. Nếu cần một hàng, aggregate hoặc chọn event đại diện trước khi JOIN.

### Bài 7 — Vì sao hai timestamp gần nhau không ghép?

Yêu cầu: metric lúc 10:00:00.000, event lúc 10:00:00.200 nhưng INNER JOIN theo time không trả hàng.

**Đáp án:** Điều kiện bằng so khớp timestamp chính xác. Cần căn hai nguồn vào bucket chung hoặc thiết kế xử lý time tolerance ở tầng phù hợp; JOIN không tự ghép nearest timestamp.

### Bài 8 — InfluxQL có chạy được JOIN không?

Yêu cầu: chuyển nguyên SQL JOIN sang InfluxQL.

**Đáp án:** Không. InfluxQL không hỗ trợ JOIN. Dùng SQL trên InfluxDB 3 hoặc chuyển logic kết hợp sang ứng dụng/luồng xử lý khác.

## 12. Checklist trước khi phát hành query

- [ ] Đã xác nhận đúng sản phẩm và server version.
- [ ] Đang chạy SQL, không nhầm với InfluxQL hoặc Flux.
- [ ] JOIN có kiểu phù hợp với mục tiêu giữ hàng.
- [ ] Điều kiện ON có đủ khóa thiết bị/site và timestamp cần thiết.
- [ ] Đã hiểu timestamp được so khớp chính xác hay đã căn time bucket.
- [ ] Đã kiểm tra khóa không duy nhất và nguy cơ nhân hàng.
- [ ] Các cột trùng tên đã được qualify bằng alias.
- [ ] Đã xác định cách xử lý NULL ở phía không có cặp.
- [ ] UNION có cùng số cột, thứ tự và kiểu dữ liệu tương thích.
- [ ] Đã chọn UNION hay UNION ALL theo yêu cầu duplicate.
- [ ] Đã thêm metric/source label khi hợp nhất các field khác ý nghĩa hoặc đơn vị.
- [ ] Mỗi nhánh đã có time range và filter phù hợp.
- [ ] Đã kiểm tra giới hạn sản phẩm, bao gồm query time range của Core nếu áp dụng.
- [ ] Đã test với dữ liệu khớp, không khớp, duplicate và timestamp lệch.

## 13. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — JOIN clause](https://docs.influxdata.com/influxdb3/core/reference/sql/join/).
2. [InfluxDB 3 Core — UNION clause](https://docs.influxdata.com/influxdb3/core/reference/sql/union/).
3. [InfluxDB 3 Enterprise — JOIN clause](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/join/).
4. [InfluxDB 3 Enterprise — UNION clause](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/union/).
5. [InfluxDB 3 Cloud — JOIN clause](https://docs.influxdata.com/influxdb3/cloud/reference/sql/join/).
6. [InfluxDB 3 Cloud — UNION clause](https://docs.influxdata.com/influxdb3/cloud/reference/sql/union/).
7. [InfluxDB Cloud Serverless — JOIN clause](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/sql/join/).
8. [InfluxDB Cloud Serverless — UNION clause](https://docs.influxdata.com/influxdb3/cloud-serverless/reference/sql/union/).
9. [InfluxDB Cloud Dedicated — SQL reference](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/).
10. [InfluxDB Cloud Dedicated — JOIN clause](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/join/).
11. [InfluxDB Cloud Dedicated — UNION clause](https://docs.influxdata.com/influxdb3/cloud-dedicated/reference/sql/union/).
12. [InfluxDB Clustered — SQL reference](https://docs.influxdata.com/influxdb3/clustered/reference/sql/).
13. [InfluxDB Clustered — JOIN clause](https://docs.influxdata.com/influxdb3/clustered/reference/sql/join/).
14. [InfluxDB Clustered — UNION clause](https://docs.influxdata.com/influxdb3/clustered/reference/sql/union/).
15. [Which InfluxDB 3 should I use? — product and query language support](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
16. [InfluxDB 3 Core — query data and 72-hour time range limitation](https://docs.influxdata.com/influxdb3/core/get-started/query/).
17. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/).
18. [InfluxDB 3 Enterprise — query data, SQL vs InfluxQL](https://docs.influxdata.com/influxdb3/enterprise/get-started/query/).
19. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
20. [Flux join and InfluxQL comparison](https://docs.influxdata.com/influxdb/v1/flux/flux-vs-influxql/).

**Điểm chốt:** JOIN thêm cột bằng cách ghép hàng theo khóa; UNION thêm hàng bằng cách chuẩn hóa các SELECT về cùng schema. Trong InfluxDB 3, cả hai thuộc SQL và được tài liệu hóa cho các sản phẩm v3; InfluxQL không có JOIN và không phải nơi dùng cú pháp SQL UNION. Luôn xác nhận product/version, khóa ghép, timestamp, null, duplicate và kiểu cột trước khi đưa truy vấn vào production.
