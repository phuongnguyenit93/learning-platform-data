# Phân tích cùng bộ dữ liệu bằng InfluxQL, Flux và SQL theo nhánh phiên bản

Bài thực hành này dùng một bộ dữ liệu cảm biến duy nhất để chạy truy vấn tương đương trên ba thế hệ InfluxDB. Bạn sẽ ghi cùng line protocol vào InfluxDB 1.x, 2.x và 3 Core; truy vấn bằng InfluxQL, Flux hoặc SQL theo khả năng của từng nhánh; sau đó đối chiếu timestamp, nhóm thiết bị và giá trị trung bình để xác nhận kết quả.

Mục tiêu không chỉ là làm cho câu truy vấn chạy được. Một phép chuyển đổi đúng phải giữ nguyên ý nghĩa của measurement, tag, field, khoảng thời gian, cửa sổ tổng hợp và kết quả. Cùng một từ khóa hoặc tên hàm không bảo đảm hai ngôn ngữ có cùng ngữ nghĩa.

## 1. Bản đồ các nhánh phiên bản

| Nhánh | Ngôn ngữ chính trong bài | Ngôn ngữ khác có thể dùng | Mô hình định tuyến |
|---|---|---|---|
| InfluxDB OSS 1.x | InfluxQL | Flux trên 1.8+ nếu bật | Database và retention policy |
| InfluxDB OSS 2.x | Flux | InfluxQL qua compatibility API | Organization, bucket; DBRP mapping cho InfluxQL |
| InfluxDB 3 Core | SQL | InfluxQL với tập tính năng riêng | Database và table; không hỗ trợ Flux |

Các nhánh cần lưu ý:

- InfluxDB 1.x dùng InfluxQL qua endpoint /query. Flux có từ bản 1.8 nhưng tắt mặc định và cần bật trong cấu hình HTTP.
- InfluxDB 2.x dùng Flux qua /api/v2/query. InfluxQL có thể tiếp tục dùng qua /query nếu cặp database/retention policy (DBRP) được ánh xạ tới bucket.
- InfluxDB 3 Core hỗ trợ SQL và InfluxQL. Flux không được hỗ trợ. InfluxQL ở Core có một số giới hạn khác với InfluxDB 1.x/2.x.

Phạm vi lệnh và API trong bài tập trung vào InfluxDB OSS 1.x, OSS 2.x và 3 Core. InfluxDB Enterprise, Cloud và Clustered có thể có API, quyền hoặc giới hạn khác; hãy kiểm tra tài liệu của đúng sản phẩm trước khi áp dụng.

## 2. Mục tiêu của lab

Sau khi hoàn thành, bạn có thể:

1. Tạo cùng một measurement và schema trên ba thế hệ.
2. Ghi line protocol với timestamp cố định và precision rõ ràng.
3. Cấu hình retention 30 ngày theo mô hình của từng thế hệ.
4. Viết truy vấn InfluxQL, Flux và SQL để tính trung bình nhiệt độ theo thiết bị trong các cửa sổ 10 phút.
5. So sánh kết quả, ranh giới thời gian và cách mỗi ngôn ngữ biểu diễn dữ liệu.
6. Chẩn đoán lỗi do sai endpoint, sai ngôn ngữ, sai bucket/DBRP hoặc tính năng không được hỗ trợ.

<text></text>

## 3. Bộ dữ liệu chuẩn

Ta mô phỏng hai cảm biến ở cùng một khu vực nhà máy. Mỗi cảm biến gửi ba mẫu đo, cách nhau hai phút.

Measurement: **environment**

Tags:

- **site**: khu vực lắp đặt, dùng để lọc hoặc phân vùng.
- **device**: mã thiết bị, dùng để nhóm dữ liệu theo cảm biến.

Fields:

- **temperature**: nhiệt độ, kiểu số thực.
- **humidity**: độ ẩm tương đối, kiểu số thực.
- **battery_v**: điện áp pin, kiểu số thực.

Tất cả timestamp là Unix time theo giây. Cùng một bộ line protocol sẽ được dùng trên cả ba nhánh.

### 3.1. Nội dung file environment.lp

Tạo file có tên **environment.lp** với đúng sáu dòng:

~~~text
environment,site=plant-a,device=sensor-01 temperature=21.5,humidity=45.2,battery_v=3.71 1796536000
environment,site=plant-a,device=sensor-02 temperature=22.0,humidity=46.0,battery_v=3.68 1796536000
environment,site=plant-a,device=sensor-01 temperature=21.7,humidity=45.0,battery_v=3.70 1796536120
environment,site=plant-a,device=sensor-02 temperature=22.4,humidity=46.2,battery_v=3.67 1796536120
environment,site=plant-a,device=sensor-01 temperature=22.1,humidity=44.8,battery_v=3.69 1796536240
environment,site=plant-a,device=sensor-02 temperature=22.8,humidity=46.1,battery_v=3.66 1796536240
~~~

Các timestamp tương ứng:

| Unix seconds | UTC |
|---:|---|
| 1796536000 | 2026-12-06 05:46:40 |
| 1796536120 | 2026-12-06 05:48:40 |
| 1796536240 | 2026-12-06 05:50:40 |

Một dòng line protocol có cấu trúc:

~~~text
measurement,tag_key=tag_value field_key=field_value timestamp
~~~

Tên measurement và tag nằm trước dấu cách đầu tiên; field set nằm giữa dấu cách đầu tiên và timestamp cuối dòng. Dấu phẩy phân tách tag hoặc field; dấu cách phân tách measurement/tag set với field set. Nếu tag value có dấu cách hoặc ký tự đặc biệt, phải escape theo quy tắc line protocol.

Trong lab này, device và site là tag vì thường dùng để lọc/nhóm. Temperature, humidity và battery_v là field vì chúng là giá trị đo. Giữ kiểu field nhất quán ở mọi điểm: không ghi temperature khi là float ở một dòng rồi đổi sang string ở dòng kế tiếp.

### 3.2. Kết quả thô cần có

| Thời điểm UTC | Device | Temperature | Humidity | Battery |
|---|---|---:|---:|---:|
| 05:46:40 | sensor-01 | 21.5 | 45.2 | 3.71 |
| 05:46:40 | sensor-02 | 22.0 | 46.0 | 3.68 |
| 05:48:40 | sensor-01 | 21.7 | 45.0 | 3.70 |
| 05:48:40 | sensor-02 | 22.4 | 46.2 | 3.67 |
| 05:50:40 | sensor-01 | 22.1 | 44.8 | 3.69 |
| 05:50:40 | sensor-02 | 22.8 | 46.1 | 3.66 |

Ta sẽ truy vấn khoảng UTC từ 05:45:00 đến trước 06:00:00 ngày 2026-12-06. Hai biên được cố định để không phụ thuộc thời điểm chạy lab. Timestamp mẫu nằm trong cửa sổ retention 30 ngày tại thời điểm biên soạn bài; nếu thực hành sau khi dữ liệu đã hết retention, hãy tạo lại timestamp gần hiện tại và cập nhật đồng bộ mọi time range trong truy vấn.

## 4. Chuẩn bị InfluxDB 1.x

Trong InfluxDB 1.x, dữ liệu được lưu trong database và retention policy. Tạo database tên **metrics** và retention policy **thirty_days** có thời hạn 30 ngày:

~~~sql
CREATE DATABASE "metrics";

CREATE RETENTION POLICY "thirty_days"
ON "metrics"
DURATION 30d
REPLICATION 1
DEFAULT;
~~~

Kiểm tra policy:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
~~~

Đảm bảo thirty_days được đánh dấu default và thời hạn là 30 ngày. Ví dụ dùng replication factor 1 cho máy chủ đơn; nếu chạy cluster, đặt replication factor theo topology thực tế. Nếu policy đã tồn tại, kiểm tra cấu hình trước khi ghi; không tạo policy trùng tên.

### 4.1. Ghi bộ dữ liệu

Endpoint ghi của InfluxDB 1.x là /write. Chỉ rõ database, retention policy và precision theo giây:

~~~sh
curl --request POST \
  "http://localhost:8086/write?db=metrics&rp=thirty_days&precision=s" \
  --header "Content-Type: text/plain" \
  --data-binary @environment.lp
~~~

Nếu authentication được bật, bổ sung thông tin xác thực theo cấu hình của server. Không đặt mật khẩu thật vào tài liệu, shell history hoặc file chia sẻ.

Phản hồi HTTP 204 cho biết write request được chấp nhận. Sau khi ghi, đọc lại dữ liệu bằng InfluxQL:

~~~sql
SELECT "temperature", "humidity", "battery_v"
FROM "environment"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-06T05:45:00Z'
  AND time < '2026-12-06T06:00:00Z'
ORDER BY time ASC;
~~~

Trong InfluxDB 1.x, database và retention policy được chọn qua request parameters. Câu query có thể chỉ nêu measurement vì request đã định tuyến đến database metrics và RP thirty_days.

### 4.2. Truy vấn InfluxQL qua HTTP

~~~sh
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=thirty_days" \
  --data-urlencode 'q=SELECT "temperature" FROM "environment" WHERE "site" = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'''
~~~

GET /query nhận InfluxQL trong tham số q. Dùng --data-urlencode để mã hóa khoảng trắng và dấu nháy. Khi authentication bật, dùng cơ chế được cấu hình trên InfluxDB 1.x.

### 4.3. Flux tùy chọn trên InfluxDB 1.8+

Nếu máy chủ là InfluxDB 1.8 trở lên và đã bật Flux trong cấu hình HTTP, có thể đọc cùng database/RP bằng Flux. Với InfluxDB 1.x, tên bucket Flux ghép database và retention policy theo dạng database/retention-policy:

~~~flux
from(bucket: "metrics/thirty_days")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> mean()
~~~

Gửi truy vấn bằng POST /api/v2/query với Content-Type là application/vnd.flux và Accept là application/csv. Khi authentication bật, endpoint Flux của InfluxDB 1.8 dùng credential theo cơ chế tương thích của 1.x. Flux trên InfluxDB 1.8 là đường truy vấn đọc; không giả định có thể ghi kết quả trở lại server bằng Flux to().

## 5. Chuẩn bị InfluxDB 2.x

Trong InfluxDB 2.x, database/RP được thay bằng bucket. Tạo organization tên **lab**, sau đó tạo bucket **metrics-30d** với retention 720 giờ (30 ngày).

~~~sh
influx bucket create \
  --name metrics-30d \
  --org lab \
  --retention 720h
~~~

Lưu bucket ID trả về. Tạo token có quyền ghi và đọc bucket này. Không dùng token chỉ có quyền đọc để gửi dữ liệu.

### 5.1. Tạo DBRP mapping cho InfluxQL

Để cùng câu InfluxQL cũ truy cập bucket mới, tạo mapping:

~~~sh
influx v1 dbrp create \
  --db metrics \
  --rp thirty_days \
  --bucket-id BUCKET_ID \
  --default
~~~

Thay BUCKET_ID bằng ID thực tế. Mapping này cho biết cặp tên cũ metrics/thirty_days trỏ đến bucket metrics-30d. DBRP không sao chép dữ liệu và không tự tạo bucket; bucket phải tồn tại trước.

Kiểm tra mapping:

~~~sh
influx v1 dbrp list
~~~

Đối chiếu database, RP, bucket ID và cờ default. Nếu InfluxQL không tìm thấy dữ liệu trong khi Flux đọc được, DBRP mapping là một trong những nơi cần kiểm tra đầu tiên.

### 5.2. Ghi cùng file line protocol

Endpoint v2 là /api/v2/write:

~~~sh
curl --request POST \
  "http://localhost:8086/api/v2/write?org=lab&bucket=metrics-30d&precision=s" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @environment.lp
~~~

Thay INFLUX_TOKEN bằng token có quyền ghi vào bucket. Phản hồi 204 cho biết dữ liệu được ghi. Timestamp precision là s vì các timestamp trong file là Unix seconds; nếu bỏ precision, server mặc định nanoseconds và thời điểm sẽ sai.

### 5.3. Truy vấn bằng Flux

Flux là ngôn ngữ truy vấn gốc của InfluxDB 2.x. Tạo file **query.flux**:

~~~flux
from(bucket: "metrics-30d")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> aggregateWindow(
        every: 10m,
        fn: mean,
        createEmpty: false,
        offset: 0s,
        timeSrc: "_start"
    )
    |> sort(columns: ["_time"])
~~~

Chạy bằng CLI:

~~~sh
influx query --org lab --file query.flux
~~~

Hoặc gửi bằng HTTP:

~~~sh
curl --request POST "http://localhost:8086/api/v2/query?org=lab" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data-binary @query.flux
~~~

Đọc pipeline:

1. from() chọn bucket metrics-30d.
2. range() giới hạn khoảng thời gian. Start được tính, stop không được tính.
3. filter() chỉ giữ measurement environment, field temperature và tag site=plant-a.
4. group() gom dữ liệu theo device để mỗi cảm biến được tổng hợp riêng.
5. aggregateWindow() tính mean trong mỗi cửa sổ 10 phút.
6. timeSrc="_start" đặt timestamp kết quả tại đầu cửa sổ. Nếu dùng mặc định _stop, nhãn thời gian có thể khác InfluxQL và SQL dù giá trị trung bình giống nhau.

Flux trả kết quả theo mô hình bảng. Giá trị đo nằm trong _value; timestamp nằm trong _time; device là tag column. Khi so sánh với InfluxQL hoặc SQL, hãy chuẩn hóa tên cột và timestamp trước khi kết luận kết quả khác nhau.

### 5.4. Đối chiếu InfluxQL trên cùng bucket

InfluxDB 2.x vẫn hỗ trợ InfluxQL qua endpoint tương thích 1.x. Do bucket đã được ánh xạ thành metrics/thirty_days, dùng request:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_TOKEN" \
  --data-urlencode "db=metrics" \
  --data-urlencode "rp=thirty_days" \
  --data-urlencode 'q=SELECT MEAN("temperature") AS "avg_temperature" FROM "environment" WHERE "site" = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'' GROUP BY time(10m), "device"'
~~~

Compatibility API của InfluxDB 2.x hỗ trợ SELECT ở chế độ chỉ đọc. Không dùng endpoint này để chạy SELECT INTO hoặc lệnh quản trị database kiểu 1.x. Nếu cần ghi kết quả của một pipeline, dùng Flux to() hoặc task phù hợp.

## 6. Chuẩn bị InfluxDB 3 Core

InfluxDB 3 Core lưu dữ liệu trong database; measurement xuất hiện như table, còn tag và field trở thành các cột. Database dùng implicit schema mode, nghĩa là table và cột được tạo từ dữ liệu line protocol ghi vào.

Tạo database metrics với retention 30 ngày:

~~~sh
influxdb3 create database \
  --retention-period 30d \
  --token INFLUXDB3_ADMIN_TOKEN \
  metrics
~~~

Trong Core, retention period được cố định khi tạo database. Nếu cần thay đổi thời hạn lưu sau này, phải tạo database mới với retention phù hợp và di chuyển dữ liệu. Vì vậy, hãy xác định 30 ngày trước khi tạo database cho lab.

### 6.1. Ghi cùng file line protocol

InfluxDB 3 Core có endpoint ghi native /api/v3/write_lp:

~~~sh
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=metrics&precision=second" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary @environment.lp
~~~

Ở đây precision=second khớp timestamp trong file. API v3 có chế độ auto-detect precision, nhưng bài thực hành khai báo tường minh để tránh nhầm seconds với nanoseconds. Token phải được cấp quyền ghi vào database metrics.

Có thể ghi bằng CLI:

~~~sh
influxdb3 write \
  --database metrics \
  --token INFLUXDB3_TOKEN \
  --precision s \
  --file environment.lp
~~~

Đọc lại dữ liệu để xác nhận database đã có table environment và sáu điểm. Không giả định ghi thành công đồng nghĩa truy vấn đã chọn đúng database.

### 6.2. Truy vấn bằng SQL

SQL là ngôn ngữ truy vấn native của InfluxDB 3 Core. Trong SQL, measurement environment được truy vấn như table environment; tag site và device là các cột, field temperature cũng là cột.

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS window_start,
    device,
    AVG(temperature) AS avg_temperature
FROM environment
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-06T05:45:00Z'
  AND time < TIMESTAMP '2026-12-06T06:00:00Z'
GROUP BY 1, device
ORDER BY 1, device;
~~~

Hàm DATE_BIN gom timestamp vào cửa sổ 10 phút. Origin Unix epoch được chỉ định rõ để căn cửa sổ giống InfluxQL time(10m) và Flux aggregateWindow với offset 0. Nếu đổi origin, các điểm có thể rơi vào cửa sổ khác và kết quả tổng hợp sẽ thay đổi.

Chạy bằng CLI:

~~~sh
influxdb3 query \
  --database metrics \
  "SELECT DATE_BIN(INTERVAL '10 minutes', time, TIMESTAMP '1970-01-01T00:00:00Z') AS window_start, device, AVG(temperature) AS avg_temperature FROM environment WHERE site = 'plant-a' AND time >= TIMESTAMP '2026-12-06T05:45:00Z' AND time < TIMESTAMP '2026-12-06T06:00:00Z' GROUP BY 1, device ORDER BY 1, device"
~~~

Hoặc gọi HTTP API:

~~~sh
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT DATE_BIN(INTERVAL '10 minutes', time, TIMESTAMP '1970-01-01T00:00:00Z') AS window_start, device, AVG(temperature) AS avg_temperature FROM environment WHERE site = 'plant-a' AND time >= TIMESTAMP '2026-12-06T05:45:00Z' AND time < TIMESTAMP '2026-12-06T06:00:00Z' GROUP BY 1, device ORDER BY 1, device"
~~~

SQL trả về các cột window_start, device và avg_temperature. Nếu ứng dụng đang mong tên cột _time hoặc _value của Flux, hãy alias cột SQL hoặc chuyển đổi ở tầng ứng dụng; đừng nhầm khác biệt định dạng kết quả với khác biệt dữ liệu.

### 6.3. Đối chiếu InfluxQL trên InfluxDB 3 Core

InfluxDB 3 Core cũng hỗ trợ InfluxQL, nhưng tập tính năng khác với InfluxDB 1.x/2.x. Dùng endpoint v3:

~~~sh
curl --get "http://localhost:8181/api/v3/query_influxql" \
  --header "Authorization: Bearer INFLUXDB3_TOKEN" \
  --header "Accept: text/csv" \
  --data-urlencode "db=metrics" \
  --data-urlencode 'q=SELECT MEAN(temperature) AS avg_temperature FROM environment WHERE site = '\''plant-a'\'' AND time >= '\''2026-12-06T05:45:00Z'\'' AND time < '\''2026-12-06T06:00:00Z'\'' GROUP BY time(10m), device'
~~~

InfluxQL trên Core hỗ trợ truy vấn time series phổ biến, nhưng một số metaquery và clause chưa có. Ví dụ, SLIMIT và SOFFSET chưa được hỗ trợ trong InfluxDB 3 Core. Flux không được hỗ trợ; nếu một truy vấn Flux từ InfluxDB 2.x cần chuyển sang Core, phải viết lại bằng SQL hoặc InfluxQL.

## 7. Kết quả kỳ vọng và cách đối chiếu

Với cùng khoảng thời gian và cùng dữ liệu, phép tổng hợp theo cửa sổ 10 phút phải cho bốn kết quả:

<text></text>

| Đầu cửa sổ UTC | Device | Trung bình temperature |
|---|---|---:|
| 05:40:00 | sensor-01 | 21.6 |
| 05:40:00 | sensor-02 | 22.2 |
| 05:50:00 | sensor-01 | 22.1 |
| 05:50:00 | sensor-02 | 22.8 |

Giải thích phép tính:

- Cửa sổ 05:40–05:50 chứa hai điểm đầu của mỗi thiết bị. sensor-01: (21.5 + 21.7) / 2 = 21.6. sensor-02: (22.0 + 22.4) / 2 = 22.2.
- Cửa sổ 05:50–06:00 chứa điểm thứ ba của mỗi thiết bị. Trung bình của một điểm bằng chính giá trị điểm đó: 22.1 và 22.8.

Vì query range bắt đầu lúc 05:45 nhưng cửa sổ tổng hợp căn theo Unix epoch, nhãn cửa sổ đầu tiên là 05:40. Đây không phải điểm dữ liệu trước thời gian truy vấn; đó là thời điểm bắt đầu của cửa sổ chứa các điểm từ 05:46:40 và 05:48:40.

### 7.1. Vì sao phải đồng bộ cách gắn nhãn cửa sổ?

| Ngôn ngữ | Cách tạo cửa sổ | Nhãn thời gian trong bài |
|---|---|---|
| InfluxQL | GROUP BY time(10m) | Đầu cửa sổ |
| Flux | aggregateWindow(every: 10m, timeSrc: "_start") | Đầu cửa sổ |
| SQL | DATE_BIN(INTERVAL '10 minutes', time, Unix epoch) | Đầu cửa sổ |

Flux aggregateWindow mặc định có thể dùng _stop làm nguồn timestamp kết quả. Nếu bỏ timeSrc="_start", giá trị trung bình vẫn đúng nhưng nhãn thời gian có thể là cuối cửa sổ. Khi so sánh CSV hoặc vẽ biểu đồ, sai khác nhãn này dễ bị hiểu nhầm là lệch dữ liệu.

SQL DATE_BIN mặc định căn theo Unix epoch nếu không truyền origin. Bài lab truyền origin tường minh để người học thấy rõ quy tắc căn cửa sổ. InfluxQL time() cũng căn cửa sổ theo ranh giới duration định sẵn, không lấy timestamp điểm đầu làm mốc riêng cho từng query.

### 7.2. So sánh trung bình trên toàn khoảng thời gian

Để kiểm tra thêm, bỏ GROUP BY time và chỉ nhóm theo device. Kết quả toàn khoảng:

| Device | Phép tính | Mean temperature |
|---|---|---:|
| sensor-01 | (21.5 + 21.7 + 22.1) / 3 | 21.7666667 |
| sensor-02 | (22.0 + 22.4 + 22.8) / 3 | 22.4 |

InfluxQL:

~~~sql
SELECT MEAN("temperature") AS "avg_temperature"
FROM "environment"
WHERE "site" = 'plant-a'
  AND time >= '2026-12-06T05:45:00Z'
  AND time < '2026-12-06T06:00:00Z'
GROUP BY "device";
~~~

Flux:

~~~flux
from(bucket: "metrics-30d")
    |> range(
        start: 2026-12-06T05:45:00Z,
        stop: 2026-12-06T06:00:00Z
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "plant-a"
    )
    |> group(columns: ["device"])
    |> mean()
~~~

SQL:

~~~sql
SELECT device, AVG(temperature) AS avg_temperature
FROM environment
WHERE site = 'plant-a'
  AND time >= TIMESTAMP '2026-12-06T05:45:00Z'
  AND time < TIMESTAMP '2026-12-06T06:00:00Z'
GROUP BY device
ORDER BY device;
~~~

Ba kết quả phải khớp trong sai số làm tròn hiển thị. Nếu không khớp, xác minh lại time range, device grouping, filter site, field name và số điểm được ghi trước khi nghi ngờ hàm mean/avg.

## 8. Dùng Telegraf trong luồng thực tế

Trong lab, file line protocol được gửi trực tiếp bằng curl để cô lập khác biệt giữa các query engine. Trong hệ thống thật, Telegraf thu thập metrics từ input plugin, có thể biến đổi qua processor/aggregator rồi ghi bằng output plugin.

Chọn output plugin theo đích:

| Đích | Telegraf output plugin | Ghi chú |
|---|---|---|
| InfluxDB 1.x | outputs.influxdb | Cấu hình database và retention policy |
| InfluxDB 2.x | outputs.influxdb_v2 | Cấu hình organization, bucket và token |
| InfluxDB 3 Core/Enterprise | outputs.influxdb_v3 | Có từ Telegraf 1.38.0; ghi qua API v3 native |

Ví dụ output cho InfluxDB 2.x:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "lab"
  bucket = "metrics-30d"
~~~

Ví dụ output cho InfluxDB 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "metrics"
~~~

Để gửi cùng một input đến nhiều đích trong giai đoạn so sánh, Telegraf có thể cấu hình nhiều output plugin. Theo dõi trạng thái ghi của từng output và không giả định hai đích đã nhận dữ liệu giống nhau chỉ vì agent vẫn đang chạy.

Với Telegraf 1.38 trở lên, ưu tiên outputs.influxdb_v3 cho workload mới trên InfluxDB 3. Các phiên bản Telegraf cũ hơn có thể dùng output v1/v2 compatibility API nếu cần giữ workload cũ. Đọc tài liệu plugin để xác minh option theo đúng phiên bản agent.

## 9. Cách xử lý khi kết quả giữa các ngôn ngữ không khớp

Không thay đổi nhiều thành phần cùng lúc. Kiểm tra theo thứ tự:

1. **Xác nhận cùng dữ liệu:** mỗi nhánh phải có đủ sáu điểm. Query thô không có filter tổng hợp trước.
2. **Xác nhận schema:** measurement/table là environment; tag site và device; field temperature kiểu float.
3. **Xác nhận retention:** InfluxDB 1.x đang đọc RP thirty_days; InfluxDB 2.x DBRP trỏ đúng bucket metrics-30d; InfluxDB 3 Core query database metrics.
4. **Xác nhận precision:** file ghi bằng seconds và các API đều được khai báo precision tương ứng.
5. **Xác nhận time range:** start 05:45:00Z inclusive, stop 06:00:00Z exclusive.
6. **Xác nhận grouping:** cả ba truy vấn đều nhóm theo device.
7. **Xác nhận cửa sổ:** mọi truy vấn dùng 10 phút, căn theo Unix epoch và xuất nhãn đầu cửa sổ.
8. **Xác nhận field:** chỉ temperature được tổng hợp.
9. **Xác nhận dữ liệu thiếu:** createEmpty=false trong Flux để không sinh bảng/cửa sổ rỗng; không tự điền giá trị vào các khoảng không có điểm.
10. **Xác nhận phiên bản:** nếu một statement thất bại, kiểm tra feature support của đúng sản phẩm trước khi viết lại.

### Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| InfluxQL trên 2.x không thấy dữ liệu, Flux thấy dữ liệu | DBRP thiếu hoặc trỏ sai bucket | Chạy influx v1 dbrp list, đối chiếu db/RP và bucket ID |
| Flux trả lỗi khi gửi /query | Đã gửi Flux đến endpoint InfluxQL | Dùng POST /api/v2/query |
| InfluxDB 1.x không nhận Flux | Phiên bản cũ hơn 1.8 hoặc Flux chưa bật | Kiểm tra phiên bản và flux-enabled |
| InfluxDB 3 Core báo Flux không hỗ trợ | Core không có Flux query engine | Chuyển sang SQL hoặc InfluxQL |
| Timestamp Flux lệch 10 phút so với InfluxQL | Flux aggregateWindow dùng _stop làm nhãn | Đặt timeSrc="_start" và kiểm tra offset |
| SQL trả lỗi cột temperature không tồn tại | Ghi sai measurement, field hoặc table chưa được tạo | Kiểm tra line protocol và schema table |
| Giá trị query nhỏ hơn kỳ vọng | Query range thiếu điểm hoặc filter device/site quá chặt | Query raw, đếm điểm theo thiết bị rồi thêm filter từng bước |
| Timestamp lệch rất xa | Precision ghi không khớp đơn vị timestamp | Ghi lại với precision=s, second hoặc đơn vị đúng |
| SQL query dài thất bại trên Core | Vượt giới hạn query time range mặc định của Core | Chia query thành các khoảng nhỏ hơn và kiểm tra cấu hình đúng sản phẩm |

## 10. Thử thách mở rộng

Sau khi bốn giá trị trung bình khớp nhau, mở rộng lab theo các bước:

### 10.1. So sánh độ ẩm theo thiết bị

Thay temperature bằng humidity trong filter và SELECT. Kết quả trung bình theo 10 phút:

| Đầu cửa sổ UTC | Device | Mean humidity |
|---|---|---:|
| 05:40:00 | sensor-01 | 45.1 |
| 05:40:00 | sensor-02 | 46.1 |
| 05:50:00 | sensor-01 | 44.8 |
| 05:50:00 | sensor-02 | 46.1 |

### 10.2. Tìm thiết bị có điện áp pin thấp

Viết truy vấn chỉ trả các điểm battery_v dưới ngưỡng 3.68 V. Giữ nguyên time range và lọc theo device. So sánh:

- InfluxQL: WHERE battery_v < 3.68.
- Flux: filter trên r._field == "battery_v" và r._value < 3.68.
- SQL: WHERE battery_v < 3.68.

Nhớ rằng Flux thường trả field/value dưới dạng _field và _value; SQL của InfluxDB 3 biểu diễn field như cột. Nếu quên lọc _field trong Flux, có thể vô tình so sánh _value của temperature hoặc humidity với ngưỡng điện áp.

### 10.3. Tạo cảnh báo

Định nghĩa điều kiện cảnh báo: temperature trung bình trong cửa sổ 10 phút vượt 22.5 độ C ở một thiết bị. Xác định:

- Cửa sổ thời gian và cách căn cửa sổ.
- Thiết bị nào thỏa điều kiện.
- Tần suất đánh giá và xử lý khi không có điểm.
- Ngưỡng hysteresis hoặc thời gian duy trì để tránh cảnh báo chập chờn.

Thực hiện truy vấn phát hiện điều kiện trước, sau đó tích hợp vào hệ thống alert phù hợp với phiên bản. Không giả định query language tự cung cấp cùng một cơ chế alert giữa InfluxDB 1.x, 2.x và 3 Core.

## 11. Checklist hoàn thành lab

### Chuẩn bị và ghi dữ liệu

- [ ] Đã tạo file environment.lp với sáu dòng.
- [ ] Đã xác nhận timestamp theo giây và timezone UTC.
- [ ] Đã tạo database/RP, bucket/DBRP hoặc database Core theo đúng nhánh.
- [ ] Đã đặt retention 30 ngày.
- [ ] Đã ghi dữ liệu và đọc lại đủ sáu điểm.
- [ ] Đã kiểm tra tag site/device và field temperature/humidity/battery_v.

### Truy vấn

- [ ] InfluxDB 1.x trả kết quả InfluxQL.
- [ ] InfluxDB 2.x trả kết quả Flux.
- [ ] InfluxDB 2.x InfluxQL compatibility định tuyến qua DBRP đúng.
- [ ] InfluxDB 3 Core trả kết quả SQL.
- [ ] InfluxDB 3 Core InfluxQL compatibility trả kết quả tương ứng.
- [ ] Flux query dùng timeSrc="_start" để đồng nhất nhãn cửa sổ.
- [ ] SQL DATE_BIN dùng origin Unix epoch.

### Đối chiếu

- [ ] Bốn giá trị trung bình theo cửa sổ khớp bảng kết quả kỳ vọng.
- [ ] Hai giá trị trung bình toàn khoảng khớp 21.7666667 và 22.4.
- [ ] Không có khác biệt do timestamp precision hoặc time range.
- [ ] Đã ghi lại ngôn ngữ và endpoint của từng nhánh.
- [ ] Đã ghi lại tính năng nào không được hỗ trợ trên phiên bản đích.

## Tài liệu tham khảo

- [Query data with InfluxQL — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/query_language/) — cú pháp InfluxQL, SELECT, WHERE và GROUP BY.
- [Query API — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/api/query/) — endpoint /query, tham số db/rp/q và response.
- [Write API — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/api/write/) — endpoint /write, line protocol và precision.
- [Enable Flux — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux có từ 1.8+ và cách bật flux-enabled.
- [Query InfluxDB with Flux — InfluxDB OSS 1.x](https://docs.influxdata.com/influxdb/v1/flux/get-started/query-influxdb/) — bucket naming convention database/retention-policy và range/filter.
- [Query data with Flux — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — truy vấn bucket và các phép biến đổi Flux.
- [Query API — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/api/query/) — POST /api/v2/query, org/orgID, header và query body.
- [Quick start — InfluxDB OSS 2.x API](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — ghi line protocol bằng /api/v2/write và query bằng Flux.
- [Query data with InfluxQL — InfluxDB OSS 2.x](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP mapping và giới hạn InfluxQL compatibility API.
- [Write data — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/api/write-data/) — endpoint v3, line protocol và timestamp precision.
- [Create a database — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/admin/databases/create/) — tạo database, retention period và schema mode.
- [Query data in InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL, InfluxQL, Flux không hỗ trợ và giới hạn time range.
- [Basic SQL query — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT, FROM, WHERE và time boundaries.
- [SQL time and date functions — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN và căn cửa sổ thời gian.
- [InfluxQL date and time functions — InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/date-time/) — now() và GROUP BY time().
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — output plugins cho InfluxDB 1.x, 2.x và 3.x.
- [Telegraf InfluxDB 3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — cấu hình outputs.influxdb_v3 và yêu cầu Telegraf 1.38+.

> Lab dùng timestamp cố định và một bộ dữ liệu nhỏ để đối chiếu ngữ nghĩa truy vấn. Trong production, hãy dùng time range có kiểm soát, kiểm tra quyền truy cập, giữ secret trong secret store và kiểm tra giới hạn tính năng theo đúng sản phẩm/phiên bản đang vận hành.
