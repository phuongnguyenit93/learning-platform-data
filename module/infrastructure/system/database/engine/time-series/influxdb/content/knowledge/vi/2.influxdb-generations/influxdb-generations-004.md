# InfluxDB 3: database, table, SQL và InfluxQL

> **Phạm vi:** Bài học dùng **InfluxDB 3 Core** làm chuẩn cho cú pháp CLI, HTTP API và ví dụ thực hành. Các khái niệm database, table, SQL và InfluxQL cũng hữu ích cho những triển khai InfluxDB 3 khác, nhưng giới hạn và chức năng quản trị có thể khác ở Enterprise, Cloud và các dịch vụ InfluxDB thế hệ trước. Ví dụ giả định server chạy tại `http://localhost:8181` và bạn có token đủ quyền.

Trong hệ thống giám sát máy chủ, cảm biến nhà máy hoặc thu thập sự kiện ứng dụng, ta thường cần hỏi: *nhiệt độ của từng thiết bị trong một giờ qua là bao nhiêu, thiết bị nào vượt ngưỡng và đường xu hướng thay đổi ra sao?* InfluxDB 3 tổ chức các bản ghi mang timestamp thành **database → table → cột time, tags, fields**; người dùng truy vấn bằng **SQL** hoặc **InfluxQL**. Hiểu đúng cách đặt dữ liệu và chọn ngôn ngữ truy vấn sẽ quyết định khả năng đọc, tổng hợp, cảnh báo và vận hành về sau.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích `database` và `table` trong InfluxDB 3; đối chiếu với `bucket`, `measurement` và `retention policy` của các thế hệ trước.
2. Phân biệt tag, field và timestamp, đọc một dòng line protocol rồi dự đoán schema của table.
3. Dùng InfluxDB 3 Core tạo database, ghi dữ liệu, xem schema và truy vấn cùng một tập dữ liệu bằng SQL lẫn InfluxQL.
4. Chọn SQL hoặc InfluxQL theo nhu cầu phân tích, đồng thời nhận biết những khác biệt quan trọng về cú pháp và tính tương thích.
5. Nhận diện các rủi ro thiết kế schema, lưu giữ dữ liệu và giới hạn truy vấn riêng của InfluxDB 3 Core.

## 2. Đặt InfluxDB 3 vào đúng thế hệ

Không nên suy luận ngôn ngữ truy vấn chỉ từ tên “InfluxDB”: phiên bản triển khai và API đang sử dụng mới quyết định câu lệnh nào hợp lệ.

| Khái niệm | InfluxDB 1.x | InfluxDB 2.x (OSS/TSM) | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Đơn vị dữ liệu lớn | Database kết hợp retention policy (RP) | Bucket | Database, có thời hạn lưu giữ gắn với database |
| Tập dữ liệu cùng loại | Measurement | Measurement | Table; tương đương measurement về ý nghĩa |
| Mô hình một điểm | Measurement, tags, fields, timestamp | Measurement, tags, fields, timestamp | Table, tags, fields, timestamp |
| Ngôn ngữ truy vấn thường gặp | InfluxQL | Flux; một số đường tương thích InfluxQL | SQL và InfluxQL |
| Flux | Không phải ngôn ngữ gốc | Ngôn ngữ truy vấn chủ đạo trong nhiều triển khai 2.x | **Không được hỗ trợ** |
| Truy vấn nâng cao bằng SQL | Không phải giao diện truy vấn tiêu chuẩn | Không phải giao diện truy vấn tiêu chuẩn OSS 2.x | DataFusion SQL: `JOIN`, `UNION`, window functions, v.v. |

**Lưu ý phạm vi:** Bảng nói về dòng sản phẩm tự quản phổ biến, không khẳng định mọi dịch vụ mang nhãn “InfluxDB Cloud” đều có cùng API. InfluxDB 3 Core, Enterprise và các sản phẩm đám mây có thể khác nhau về quota, thời gian truy vấn, retention và vận hành. Không dùng lệnh quản trị Core một cách máy móc cho dịch vụ khác.

Ở InfluxDB 1.x, địa chỉ logic có thể là `database + retention policy + measurement`. Ở InfluxDB 2.x, `bucket` gom dữ liệu và chính sách lưu giữ. Ở InfluxDB 3 Core, `database` là không gian lưu trữ có tên, chứa nhiều `table`; không còn thực thể retention policy riêng theo mô hình lưu trữ v1. Tuy vậy, cơ chế tương thích InfluxQL/v1 có quy ước **DBRP** (database/retention-policy), sẽ xét ở phần 7.

## 3. Mô hình dữ liệu InfluxDB 3: database, table, tags, fields, time

Giả sử hệ thống nhà máy `plant-a` thu thập nhiệt độ, độ ẩm và trạng thái của các cảm biến. Thiết kế có thể là:

~~~text
Database: plantmetrics
  |
  +-- Table: env_sensor
  |     time | site (tag) | device (tag) | temp_c (field)
  |          |            |              | humidity_pct (field)
  |          |            |              | healthy (field)
  |
  +-- Table: equipment_event
        time | site (tag) | device (tag) | status (field) | alarm_code (field)
~~~

- **Database** `plantmetrics` là không gian tên mà client chỉ định khi ghi hoặc truy vấn. Một database chứa nhiều table.
- **Table** `env_sensor` gom các điểm có cùng ngữ nghĩa và schema gần giống nhau. Trong line protocol, tên đứng đầu mỗi dòng được gọi là *measurement* ở v1/v2, nhưng là *table* trong InfluxDB 3.
- **Tag** như `site=plant-a`, `device=s01` là thuộc tính ngữ cảnh/định danh; giá trị của tag là **chuỗi**. Tag phù hợp để lọc, chia nhóm, phân biệt thiết bị hoặc nguồn metrics.
- **Field** như `temp_c=25.3`, `healthy=true` chứa giá trị đo hoặc sự kiện. Field hỗ trợ float, integer, unsigned integer, string và boolean.
- **Timestamp** là thời điểm của điểm dữ liệu, luôn hiện diện; trong SQL cột có tên `time`. Timestamp được biểu diễn theo UTC khi xử lý và có độ chính xác đến nanosecond.

Một điểm viết bằng **line protocol**:

~~~text
env_sensor,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0,healthy=true 1735689600000000000
~~~

Tách thành bốn phần:

| Đoạn | Ý nghĩa |
| --- | --- |
| `env_sensor` | Tên table |
| `site=plant-a,device=s01` | Bộ tags, ngăn với tên table bằng dấu phẩy |
| `temp_c=25.3,humidity_pct=62.0,healthy=true` | Bộ fields, ngăn với tags bằng dấu cách |
| `1735689600000000000` | Unix timestamp theo **nanosecond**, tức 2025-01-01 00:00:00 UTC |

Cú pháp tổng quát:

~~~text
<table>[,<tag>=<value>...] <field>=<value>[,<field>=<value>...] [<timestamp>]
~~~

Timestamp ở cuối có thể **bỏ qua**; server sẽ gán thời gian nhận điểm. Cần ít nhất một field. Giá trị field là chuỗi phải có dấu nháy kép (ví dụ `status="warning"`); số nguyên có hậu tố `i` (ví dụ `alarm_code=17i`), số thực `25.3`, boolean `true`. Không gắn dấu nháy kép cho giá trị tag trong line protocol. Nếu dùng timestamp rõ ràng, ghi đúng đơn vị `precision` của write API: số `1735689600000000000` ở trên là nanosecond, không phải giây.

**Từ line protocol sang bảng SQL:** sau khi ghi dòng trên, table `env_sensor` chứa một hàng với các cột `time`, `site`, `device`, `temp_c`, `humidity_pct`, `healthy`. Các cột tag/field đều xuất hiện như cột của SQL, nhưng loại tag/field vẫn có ý nghĩa khi dùng InfluxQL, tổ chức series và thiết kế schema. Một bản ghi thiếu field nào sẽ có `NULL` ở cột tương ứng.

**Khóa định danh điểm:** trong phạm vi một table, tổ hợp **timestamp + toàn bộ tag set** xác định cùng một điểm. Đừng coi ghi lặp cùng thời điểm và tags là thao tác `UPDATE` đáng tin cậy: InfluxDB 3 Core cảnh báo việc nhiều lần ghi đè một field của cùng điểm **không bảo đảm giá trị nào sẽ được giữ**. Với trạng thái hoặc sự kiện thay đổi, chọn cách ghi append-only với timestamp mới.

### Chọn tags và fields thế nào?

| Dữ liệu | Nên dùng | Lý do |
| --- | --- | --- |
| Site, device, host, region | Tag | Dùng để lọc hoặc chia nhóm chuỗi |
| Nhiệt độ, phần trăm CPU, điện áp | Field số | Có thể tổng hợp `AVG`, `MAX`, tính xu hướng |
| Trạng thái hoạt động có thể thay đổi theo lần đo | Field boolean/string | Là giá trị quan sát ở từng thời điểm |
| Mã sự kiện định danh một nguồn/loại sự kiện | Tag hoặc field tùy câu hỏi truy vấn | Dùng tag nếu thường lọc/phân nhóm theo mã; dùng field nếu là payload đo/sự kiện |
| Thời điểm đo | Timestamp | Dùng cột `time`; tránh sao chép nó thành tag |

InfluxDB 3 có kiến trúc khác các thế hệ TSM và xử lý tag cardinality cao tốt hơn, nhưng điều đó **không** có nghĩa thêm vô hạn tags/columns là miễn phí. Table quá rộng, nhiều cột rỗng và tag set phức tạp vẫn ảnh hưởng chi phí, truy vấn và ghi dữ liệu. Cần giữ tên cột nhất quán; cùng một khóa không được vừa là tag vừa là field trong cùng table.

## 4. Thực hành: tạo database và ghi ba điểm trong InfluxDB 3 Core

Đoạn thực hành sử dụng shell kiểu Bash và **InfluxDB 3 Core đã chạy sẵn** tại `http://localhost:8181`. Máy khách cần lệnh `influxdb3`, `curl` và một token có quyền phù hợp. Trong các lệnh dưới đây, `$INFLUX_TOKEN` là biến môi trường chứa token của **bạn**, không phải chuỗi cần sao chép nguyên văn; tránh lưu token thật trong tài liệu hoặc repository.

### Bước 1: tạo database

~~~bash
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --retention-period 7d \
  plantmetrics
~~~

Lệnh tạo database `plantmetrics` với thời gian lưu giữ 7 ngày. **Trong InfluxDB 3 Core**, `retention-period` được đặt lúc tạo database và **không thể chỉnh sửa** sau đó; muốn đổi phải tạo database khác và chuyển dữ liệu. Nếu không chỉ định, dữ liệu mặc định không hết hạn. Core dùng schema mode `implicit`: table và columns được tạo tự động qua các lần ghi line protocol; không cần chạy SQL `CREATE TABLE` cho ví dụ này.

### Bước 2: ghi dữ liệu thời điểm hiện tại

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=plantmetrics" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0,healthy=true
env_sensor,site=plant-a,device=s02 temp_c=28.1,humidity_pct=58.2,healthy=false
equipment_event,site=plant-a,device=s02 status="warning",alarm_code=17i'
~~~

Ở đây **không khai báo timestamp**, nên server dùng thời điểm nhận. Vì vậy các ví dụ có điều kiện `now() - 1 hour` ở các phần sau sẽ thấy dữ liệu nếu bạn vừa chạy lệnh và các ghi thành công. Có **hai table** tự phát sinh: `env_sensor` (hai hàng) và `equipment_event` (một hàng). Nguồn sự kiện và nguồn đo được tách table để các field có ý nghĩa ổn định.

API ghi riêng của Core là `POST /api/v3/write_lp?db=...`. Cần đặc biệt lưu ý: với `/api/v3/write_lp`, đơn vị timestamp mặc định được suy từ độ lớn số (`precision=auto`); để tránh đoán nhầm trong ứng dụng thật, đặt `precision=second`, `millisecond` hoặc `nanosecond` cho dữ liệu có timestamp cụ thể.

### Bước 3: kiểm tra tên bảng và cột

~~~bash
influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  "SHOW TABLES"

influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  "SHOW COLUMNS IN env_sensor"
~~~

`SHOW TABLES` có thể trả thêm bảng hệ thống và `information_schema`; tìm các dòng thuộc schema `iox` để xác định hai table dữ liệu vừa viết. `SHOW COLUMNS IN env_sensor` hiển thị tên cột, kiểu dữ liệu và tính nullable. `time` là timestamp; `site` và `device` là cột kiểu chuỗi/tag; `temp_c` và `humidity_pct` là số thực, `healthy` là boolean.

Nếu lệnh tạo database báo đã tồn tại, không tạo lại mù quáng; sử dụng database khác cho bài thực hành hoặc kiểm tra quyền/schema hiện có. Nếu nhận `401` hoặc `403`, kiểm tra token và quyền. Nếu nhận `404`, kiểm tra tên database và URL server. Nếu ghi bị từ chối vì kiểu dữ liệu, kiểm tra cách đánh dấu string, integer và sự nhất quán của kiểu cột trên các điểm.

## 5. Truy vấn bằng SQL: lọc, tổng hợp và phân tích

InfluxDB 3 dùng **Apache Arrow DataFusion** cho SQL. Đây là cú pháp SQL để truy vấn dữ liệu chuỗi thời gian; đừng suy ra rằng mọi lệnh thao tác schema kiểu MySQL/PostgreSQL (`INSERT INTO`, `UPDATE`, `CREATE TABLE`) đều có thể thay thế line protocol và API quản trị của InfluxDB 3.

### 5.1. Tìm các cảm biến và dữ liệu mới nhất

~~~sql
SELECT time, site, device, temp_c, humidity_pct, healthy
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 20;
~~~

- `SELECT` lấy các cột muốn xem; với SQL, cả tag và field đều có thể được đưa vào kết quả như các cột.
- `FROM env_sensor` chỉ rõ table.
- `WHERE` chọn cửa sổ thời gian **UTC** tương đối và lọc tag `site`.
- `ORDER BY time DESC` bắt buộc khi bạn muốn kết quả theo thời gian giảm dần; không nên mặc định dữ liệu trả về đã được sắp xếp như mong muốn.

Tìm cảm biến vượt ngưỡng 27 °C:

~~~sql
SELECT time, device, temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND temp_c > 27
ORDER BY time DESC;
~~~

Với ba dòng thực hành ở trên, trong điều kiện ghi thành công, kết quả truy vấn ngưỡng sẽ chứa điểm `s02` có nhiệt độ `28.1`. Đây là câu truy vấn **phát hiện điều kiện**, chưa tự tạo hoặc gửi cảnh báo; để cảnh báo định kỳ cần một lịch chạy, rule hoặc cơ chế Processing Engine/notification thích hợp.

### 5.2. Gom theo cửa sổ thời gian

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
  site,
  AVG(temp_c) AS avg_temp_c,
  MAX(temp_c) AS max_temp_c,
  COUNT(*) AS points
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

`DATE_BIN` đưa mỗi timestamp về mốc đầu khoảng 5 phút. `GROUP BY 1` ở đây tham chiếu biểu thức `DATE_BIN` đầu tiên trong `SELECT`; thêm `site` để tách kết quả theo nhà máy. Đây là cách *downsampling* từ nhiều điểm sang giá trị tổng hợp cho dashboard. Mốc 5 phút là mốc thời gian cố định, không phải “5 phút kể từ điểm đầu tiên”.

Nếu muốn thống kê theo **từng thiết bị**, thêm `device` vào `SELECT` và `GROUP BY`; nếu không, kết quả là trung bình gộp nhiều thiết bị cùng `site`:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
  site,
  device,
  AVG(temp_c) AS avg_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY 1, site, device
ORDER BY bucket_start, device;
~~~

### 5.3. So sánh lần đo với lần đo trước

SQL cho phép dùng window function để tính độ chênh theo chuỗi:

~~~sql
SELECT
  time,
  device,
  temp_c,
  temp_c - LAG(temp_c) OVER (
    PARTITION BY device
    ORDER BY time
  ) AS delta_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY device, time;
~~~

`PARTITION BY device` khiến phép so sánh không trộn dữ liệu của các thiết bị; `LAG` lấy nhiệt độ lần ghi trước. Lần đầu của mỗi thiết bị có `delta_temp_c = NULL` vì không có dòng trước trong phạm vi đã lọc. Nếu một `device` có mặt ở nhiều `site` khác nhau, phải chia chuỗi theo **cả** `site, device`. SQL trong InfluxDB 3 còn hỗ trợ `JOIN`, `UNION`, biểu thức bảng tạm và các phép xử lý nâng cao; khi `JOIN` bằng timestamp, nhớ rằng hai nguồn cảm biến không nhất thiết có thời gian ghi hoàn toàn trùng nhau.

### 5.4. Xem schema khi chưa biết dữ liệu

~~~sql
SHOW TABLES;
SHOW COLUMNS IN env_sensor;

SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor';
~~~

Lệnh `SHOW TABLES` và `SHOW COLUMNS` được minh họa tách nhau để chạy lần lượt; nhiều công cụ API nhận một truy vấn mỗi request. Khi dùng API, đừng gửi cả ba statement trong một chuỗi `q` và mặc định hệ thống sẽ tự tách.

## 6. Truy vấn cùng dữ liệu bằng InfluxQL

**InfluxQL** là ngôn ngữ truy vấn dạng SQL được thiết kế ban đầu cho InfluxDB 1.x, tập trung vào measurement, series, tag và cửa sổ thời gian. InfluxDB 3 Core hỗ trợ InfluxQL bên cạnh SQL để phù hợp truy vấn time series và công cụ hiện có, nhưng InfluxQL **không tương đương SQL DataFusion** về cú pháp hay tập tính năng.

### 6.1. Xem measurements và phân biệt tag/field

~~~sql
SHOW MEASUREMENTS;
SHOW TAG KEYS FROM "env_sensor";
SHOW FIELD KEYS FROM "env_sensor";
~~~

`SHOW MEASUREMENTS` ở ngôn ngữ InfluxQL tương ứng mục đích liệt kê table; các lệnh `SHOW TAG KEYS` và `SHOW FIELD KEYS` giúp nhìn schema theo **vai trò InfluxDB**, điều mà `SHOW COLUMNS` của SQL biểu diễn dưới dạng cột.

### 6.2. Lọc các điểm trong một giờ qua

~~~sql
SELECT "temp_c", "humidity_pct", "device"
FROM "env_sensor"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
ORDER BY time DESC
LIMIT 20;
~~~

So với SQL:

- SQL dùng `now() - INTERVAL '1 hour'`; InfluxQL dùng duration literal `now() - 1h`.
- InfluxQL sử dụng `FROM "env_sensor"` cho measurement; chuỗi tên tag/field trong câu lệnh thường được bao bởi dấu nháy kép; **giá trị** tag string dùng nháy đơn.
- `SELECT` và `WHERE` nhìn có vẻ giống SQL, nhưng hàm, phép gom nhóm, thao tác với series và khả năng hỗ trợ khác nhau.

### 6.3. Trung bình theo time window và tag

~~~sql
SELECT MEAN("temp_c") AS "avg_temp_c"
FROM "env_sensor"
WHERE time >= now() - 1h
GROUP BY time(5m), "site";
~~~

`GROUP BY time(5m)` chia khoảng thời gian thành những cửa sổ cố định; `GROUP BY "site"` chia thêm theo tag. **InfluxQL chỉ cho phép group theo tags và thời gian, không group trực tiếp theo field như SQL.** Khi cần gom theo thuộc tính là field hoặc thực hiện join/window functions phức tạp, SQL thường phù hợp hơn.

Khi so sánh kết quả SQL và InfluxQL, lưu ý InfluxQL có thể biểu diễn dữ liệu theo các series có tag khác nhau, trong khi SQL biểu diễn thành bảng hàng/cột. Thời gian ghi trên một dòng tổng hợp là **mốc bắt đầu cửa sổ**; nó có thể nằm trước ranh giới `WHERE` nếu truy vấn bắt đầu giữa một cửa sổ.

### 6.4. Gọi InfluxQL qua CLI

~~~bash
influxdb3 query --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database plantmetrics \
  --language influxql \
  'SELECT MEAN("temp_c") FROM "env_sensor" WHERE time >= now() - 1h GROUP BY time(5m), "site"'
~~~

Trong `influxdb3 query`, SQL là ngôn ngữ mặc định; thêm `--language influxql` để chạy InfluxQL. Nếu bỏ cờ mà gửi truy vấn có `GROUP BY time(5m)`, SQL sẽ không hiểu đây là cú pháp InfluxQL.

## 7. API truy vấn và vấn đề tương thích

InfluxDB 3 Core cung cấp các endpoint HTTP riêng biệt; **ngôn ngữ nào đi endpoint đó**:

| Mục đích | HTTP API của InfluxDB 3 Core | Yêu cầu chính |
| --- | --- | --- |
| Ghi line protocol | `POST /api/v3/write_lp?db=plantmetrics` | Body là line protocol |
| Truy vấn SQL | `GET/POST /api/v3/query_sql` | `db` và `q` (SQL) |
| Truy vấn InfluxQL | `GET/POST /api/v3/query_influxql` | `db` và `q` (InfluxQL) |
| Tương thích truy vấn InfluxDB v1 | `/query` | Cú pháp và tham số kiểu v1, chỉ truy vấn InfluxQL |
| Tương thích ghi từ client v2 | `/api/v2/write` | Tham số `bucket` chỉ database đích |

Hai lệnh sau tương đương về ý nghĩa lọc dữ liệu; mỗi request có database và câu truy vấn riêng:

~~~bash
# SQL
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"plantmetrics","q":"SELECT time, device, temp_c FROM env_sensor WHERE time >= now() - INTERVAL '\''1 hour'\'' ORDER BY time DESC LIMIT 10","format":"json"}'

# InfluxQL
curl --request POST "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"plantmetrics","q":"SELECT \"temp_c\", \"device\" FROM \"env_sensor\" WHERE time >= now() - 1h ORDER BY time DESC LIMIT 10","format":"json"}'
~~~

Đoạn SQL dùng shell Bash nên có cú pháp thoát dấu nháy đơn `'\''` ở bên trong chuỗi `--data`. Nếu tạo request bằng ngôn ngữ lập trình, hãy để thư viện JSON thực hiện escaping; tránh tự ghép chuỗi từ tham số người dùng. Các API hỗ trợ parameterized queries để giảm lỗi escaping và hạn chế SQL injection.

**DBRP khi dùng client kiểu v1:** InfluxQL truyền thống làm việc với cặp *database + retention policy*. Trong mô hình InfluxDB 3 Core, retention period không còn là RP độc lập, nhưng tên database theo dạng `database_name/retention_policy_name` (ví dụ `telegraf/autogen`) được dùng để ánh xạ DBRP cho các workflow tương thích v1. Khi chuyển dashboard hoặc client InfluxQL cũ, cần kiểm tra cách xác định `db` và `rp`, thay vì giả định tên bucket/DBRP cũ sẽ tự khớp. Trong lab này, truy vấn trực tiếp qua **v3 InfluxQL API** nhắm `db=plantmetrics` như các ví dụ phía trên.

## 8. SQL hay InfluxQL: chọn theo công việc

| Tình huống | Chọn ngôn ngữ | Cơ sở |
| --- | --- | --- |
| Dashboard time series với truy vấn InfluxQL đã có | InfluxQL | Dễ giữ cú pháp `MEAN`, `GROUP BY time(...)`, `SHOW MEASUREMENTS`; kiểm tra tính năng tương thích |
| Analytics phức tạp cần `JOIN`, `UNION`, window functions | SQL | DataFusion SQL cung cấp các khả năng này |
| Phân tích theo trường dữ liệu là field | SQL | SQL `GROUP BY` được theo biểu thức/cột; InfluxQL `GROUP BY` theo tag/time |
| Xem dữ liệu như bảng thông thường và tích hợp BI | SQL | Các cột, hàm và phép xử lý gần hệ sinh thái SQL |
| Chuyển từ Flux trên InfluxDB 2.x sang InfluxDB 3 | Viết lại bằng SQL hoặc InfluxQL | **InfluxDB 3 không chạy Flux**; không chuyển bằng cách đổi endpoint |
| Truy vấn đơn giản về nhiệt độ theo thiết bị | Cả hai | Chọn theo công cụ hiện có và năng lực đội ngũ |

Không giả định toàn bộ các tính năng InfluxQL của 1.x đều hoạt động giống hệt trên 3 Core. Theo tài liệu tính năng của Core, một số mục còn đang được triển khai, ví dụ `SLIMIT` và `SOFFSET`. Khi mang truy vấn cũ sang, hãy kiểm tra bảng hỗ trợ từng hàm/câu lệnh và thử trực tiếp trên phiên bản đang chạy.

## 9. Kết nối Telegraf, lưu giữ dữ liệu và cảnh báo

### Telegraf đưa metrics vào database

Telegraf là agent lấy dữ liệu từ các input plugin (CPU, hệ điều hành, HTTP, cảm biến...) rồi ghi tới output. Với **Telegraf 1.38 trở lên**, InfluxDB 3 Core hỗ trợ output gốc `outputs.influxdb_v3`, dùng `/api/v3/write_lp`:

~~~toml
# Trích đoạn telegraf.conf minh họa
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "REPLACE_WITH_DB_TOKEN"
  database = "plantmetrics"
~~~

Trong môi trường thật, lấy token từ biến môi trường hoặc secret manager, tránh commit token thật. Với Telegraf cũ hơn, `outputs.influxdb_v2` vẫn có thể ghi vào API tương thích `/api/v2/write` của Core; khi đó `bucket` mang **tên database InfluxDB 3** và `organization = ""`. Không đặt cấu hình `outputs.influxdb_v3` cho Telegraf chưa hỗ trợ plugin này.

### Retention, query window và cảnh báo là ba việc khác nhau

- **Retention** quy định tuổi dữ liệu được phép truy vấn. Core cho phép đặt retention lúc tạo database; theo thời gian, điểm hết hạn sẽ bị ẩn khỏi kết quả truy vấn và sau đó được dọn khỏi storage. Mặc định không hết hạn; muốn đổi retention Core cần database mới. Enterprise có khả năng quản trị retention linh hoạt hơn, gồm retention mức table tùy cấu hình.
- **Query window** là độ rộng vùng thời gian trong một câu truy vấn. Theo tài liệu InfluxDB 3 **Core**, phạm vi truy vấn bị giới hạn khoảng **72 giờ**, kể cả khi hỏi một đoạn lịch sử xa hơn. Đây **không phải** retention 72 giờ và không có nghĩa Core chỉ lưu 72 giờ dữ liệu. Khi cần phân tích lịch sử trên vùng dài, phải xem giải pháp/edition phù hợp (ví dụ Enterprise), thay vì chỉ tăng retention.
- **Cảnh báo** phải có bộ thực thi điều kiện (lịch chạy hoặc trigger), kênh gửi thông báo và kiểm soát lặp/trễ. Câu `SELECT ... WHERE temp_c > 27` chỉ trả lại điểm vượt ngưỡng. InfluxDB 3 có Processing Engine và Python plugins/triggers cho một số workflow cảnh báo; cấu hình alert cụ thể thuộc bài vận hành riêng.

### Thực hành tối ưu truy vấn và schema

1. Luôn giới hạn khoảng `time` và chọn cột cần đọc thay cho `SELECT *` khi truy vấn bảng lớn.
2. Thiết kế tags theo những chiều thực sự hay lọc/phân nhóm; ưu tiên schema ổn định, tránh tạo tag và field trùng tên.
3. Ghi các field của cùng một lần đo trong **cùng điểm**; nếu mỗi field có timestamp khác nhau, table có thể sinh nhiều ô `NULL` làm truy vấn tốn kém.
4. Giữ kiểu của một field nhất quán giữa các lần ghi; tránh một lần ghi số nguyên, lần khác ghi chuỗi cho cùng cột.
5. Chọn retention phù hợp chi phí và nhu cầu; thiết kế bảng tổng hợp/downsample dài hạn riêng khi cần.
6. Với các sự kiện mang trạng thái mới, ghi điểm mới có timestamp mới thay vì dựa vào overwrite cùng timestamp và tags.

## 10. Bài tập tự kiểm tra

**Bài 1 — Thiết kế:** Một công ty đo độ rung `vibration_mm_s` và áp suất `pressure_bar` cho nhiều máy trong hai xưởng. Hãy chỉ rõ tên database, table, 2 tags, 2 fields và timestamp. *Gợi ý:* database `plantmetrics`, table `machine_sensor`, tags `site` và `device`; fields số là hai đại lượng đo.

**Bài 2 — Viết hai truy vấn:** Tính nhiệt độ trung bình của từng thiết bị trong 15 phút vừa qua. SQL có thể dùng `AVG(temp_c)` kết hợp `GROUP BY device`; InfluxQL có thể dùng `MEAN("temp_c")` kết hợp `GROUP BY "device"`. Nếu muốn kết quả theo từng cửa sổ 5 phút, bổ sung `DATE_BIN(INTERVAL '5 minutes', time)` trong SQL hoặc `time(5m)` trong InfluxQL.

~~~sql
-- SQL
SELECT device, AVG(temp_c) AS avg_temp_c
FROM env_sensor
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY device;

-- InfluxQL (chạy riêng qua endpoint InfluxQL)
SELECT MEAN("temp_c") AS "avg_temp_c"
FROM "env_sensor"
WHERE time >= now() - 15m
GROUP BY "device";
~~~

**Bài 3 — Tìm lỗi:** Vì sao câu `SELECT MEAN("temp_c") FROM "env_sensor" WHERE time >= now() - 1h GROUP BY "temp_c"` không phải cách đúng để “phân nhóm theo nhiệt độ” trong InfluxQL? **Đáp án:** `temp_c` là **field**, còn `GROUP BY` của InfluxQL hỗ trợ tag hoặc thời gian. Nếu cần phân nhóm theo giá trị/nhóm giá trị của field, dùng SQL và biểu thức nhóm tương ứng.

## 11. Ghi nhớ

- InfluxDB 3 Core: **database chứa table; table chứa `time`, tags và fields**. Trong cách gọi v1/v2, table tương ứng measurement và database có vai trò tương tự bucket của v2.
- **SQL** thích hợp truy vấn bảng và phân tích nâng cao; **InfluxQL** thích hợp truy vấn time series và tương thích từ v1. Không trộn cú pháp `INTERVAL '1 hour'` của SQL với `1h`/`time(5m)` của InfluxQL.
- **Flux không được hỗ trợ trong InfluxDB 3**. Khi nâng cấp từ v2 cần chuyển đổi truy vấn và kiểm tra chức năng InfluxQL trên đúng edition.
- **Retention, query window và thời gian event timestamp** là ba khái niệm riêng; InfluxDB 3 Core có giới hạn truy vấn khoảng 72 giờ và chính sách retention cố định lúc tạo database.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Data model và hướng dẫn thiết kế schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/)
2. [InfluxDB 3 Core — Line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
3. [InfluxDB 3 Core — Tạo database, retention và DBRP](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
4. [InfluxDB 3 Core — SQL và InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/)
5. [InfluxDB 3 Core — Truy vấn qua HTTP API v3](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/)
6. [InfluxDB 3 Core — Mức hỗ trợ tính năng InfluxQL](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
7. [InfluxDB 3 Core — Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/)

*Cú pháp, endpoint và các giới hạn Core trong bài được đối chiếu với tài liệu InfluxData; trước khi triển khai sản xuất cần kiểm tra tài liệu của đúng phiên bản/edition đang vận hành.*
