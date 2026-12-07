# SELECT, FROM, WHERE và giới hạn thời gian truy vấn

> **Chương:** InfluxQL. **Phạm vi:** viết câu truy vấn đọc dữ liệu chuỗi thời gian bằng InfluxQL, tập trung vào ba mệnh đề **SELECT**, **FROM**, **WHERE** và cách giới hạn khoảng thời gian. Ví dụ dùng InfluxDB OSS 1.x với database **telemetry**, retention policy **autogen** và measurement **env_sensor**. Bài giúp đọc đúng field, chọn đúng measurement/RP, lọc tag và field, xác định cửa sổ thời gian và tránh quét dữ liệu quá rộng.

Một truy vấn InfluxQL tốt phải trả lời bốn câu hỏi: cần lấy **giá trị nào**, dữ liệu nằm trong **measurement nào**, cần **lọc điều kiện nào**, và khoảng thời gian nào là đủ. SELECT chọn dữ liệu hoặc phép tính; FROM xác định nguồn; WHERE lọc point theo tag, field và timestamp. Ba phần này kết hợp với nhau để truy vấn đúng dữ liệu, kiểm soát lượng dữ liệu đọc và giữ cho dashboard phản hồi ổn định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết truy vấn InfluxQL có đủ SELECT, FROM, WHERE.
2. Phân biệt field key, tag key, measurement, retention policy và database trong câu truy vấn.
3. Chọn một field, nhiều field, tất cả field, hàm tổng hợp hoặc biểu thức số học trong SELECT.
4. Chỉ rõ measurement và retention policy trong FROM, hiểu database context từ CLI hoặc HTTP API.
5. Viết điều kiện WHERE cho tag, field và timestamp; dùng đúng dấu nháy, toán tử và regex.
6. Dùng thời gian tương đối với now() và duration, hoặc thời gian tuyệt đối RFC3339/epoch.
7. Tạo cửa sổ thời gian không chồng lấn bằng cận dưới bao gồm và cận trên loại trừ.
8. Phân biệt time filter với LIMIT, SLIMIT và ORDER BY.
9. Đọc kết quả, nhận biết query không có dữ liệu và tối ưu truy vấn cho workload thực tế.

## 2. Mô hình dữ liệu mà InfluxQL truy vấn

Trong InfluxDB 1.x, một point được ghi trong một **measurement**, thuộc một **retention policy**, nằm trong một **database**. Point có timestamp, tag set và field set.

Ví dụ dữ liệu cảm biến:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2,battery_pct=94i 1796601600000000000
env_sensor,site=hcm,device_id=s-02 temperature_c=31.1,humidity_pct=61.0,battery_pct=87i 1796601610000000000
env_sensor,site=hn,device_id=s-03 temperature_c=27.8,humidity_pct=58.4,battery_pct=91i 1796601620000000000
```

| Thành phần | Ví dụ | Vai trò khi truy vấn |
|---|---|---|
| Database | telemetry | Không gian dữ liệu; chọn qua USE telemetry hoặc tham số db của HTTP API |
| Retention policy | autogen | Quy định dữ liệu được lưu trong bao lâu; có thể chỉ rõ trong FROM |
| Measurement | env_sensor | Nhóm point cùng loại |
| Tag keys | site, device_id | Nhãn dạng chuỗi, thường dùng lọc và nhóm |
| Field keys | temperature_c, humidity_pct, battery_pct | Giá trị đo, được chọn hoặc tính toán trong SELECT |
| Timestamp | Epoch nanoseconds cuối dòng | Trục thời gian dùng trong WHERE time và kết quả |

Trong ví dụ, site và device_id là tag; temperature_c, humidity_pct và battery_pct là field. temperature_c là float, battery_pct là integer. Các truy vấn phải dùng đúng tên và kiểu dữ liệu: site = 'hcm' là điều kiện tag chuỗi; temperature_c > 30 là điều kiện field số.

## 3. Khung câu truy vấn InfluxQL

Một truy vấn đọc cơ bản:

```sql
SELECT <field-or-expression>
FROM <measurement>
WHERE <condition>
```

Ví dụ:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

Ý nghĩa:

- SELECT temperature_c: trả về giá trị field nhiệt độ.
- FROM autogen.env_sensor: đọc measurement env_sensor trong retention policy autogen.
- WHERE time > now() - 1h: chỉ lấy point có timestamp trong một giờ gần nhất.

Trong InfluxQL native 1.x, database context thường được chọn bên ngoài câu query:

- CLI: chạy USE telemetry, sau đó chạy câu InfluxQL.
- HTTP API: truyền db=telemetry cùng tham số q đến /query.
- Nếu cần chỉ rõ nguồn, InfluxQL hỗ trợ đường dẫn measurement được định danh theo database, retention policy và measurement; trong ví dụ HTTP đã chọn database bằng db, nên FROM autogen.env_sensor là đủ.

Không nhầm FROM với tên bucket của InfluxDB 2.x. Ở InfluxDB 1.x, cấu trúc lưu trữ là database/retention policy/measurement.

## 4. SELECT: chọn field và biểu thức cần đọc

### 4.1 Chọn một field

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 30m
```

Kết quả gồm timestamp và giá trị temperature_c của từng point phù hợp. Tên field được đặt trong dấu nháy kép để thể hiện đây là identifier. Giữ cách viết có nháy giúp nhất quán khi tên chứa ký tự đặc biệt hoặc trùng từ khóa.

### 4.2 Chọn nhiều field

```sql
SELECT "temperature_c", "humidity_pct", "battery_pct"
FROM "autogen"."env_sensor"
WHERE time > now() - 15m
  AND "site" = 'hcm'
```

Mỗi field là một cột trong kết quả. Việc chọn rõ field giúp dashboard chỉ tải dữ liệu cần dùng, giảm kích thước response và giúp người đọc thấy rõ schema được sử dụng.

### 4.3 Chọn tất cả field bằng wildcard

```sql
SELECT *
FROM "autogen"."env_sensor"
WHERE time > now() - 5m
```

SELECT * lấy tất cả field keys trong measurement. Đây là cách thuận tiện để khám phá dữ liệu trong lab. Trong ứng dụng production, nên chọn field cụ thể vì schema có thể tăng theo thời gian và response có thể lớn hơn dự kiến. Wildcard không có nghĩa là bỏ qua điều kiện thời gian; vẫn nên giới hạn cửa sổ truy vấn.

### 4.4 Dùng hàm tổng hợp trong SELECT

InfluxQL hỗ trợ hàm tổng hợp như mean(), min(), max(), sum(), count() và last(). Ví dụ lấy nhiệt độ trung bình của toàn bộ các point trong một giờ:

```sql
SELECT mean("temperature_c") AS "mean_temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

AS đặt tên alias cho cột kết quả. mean() trả về một giá trị tổng hợp cho tập dữ liệu được chọn; nếu cần nhiều cửa sổ thời gian, có thể kết hợp GROUP BY time(...). Phần nhóm theo cửa sổ là bước tiếp theo sau khi đã chọn đúng nguồn và khoảng thời gian.

Ví dụ lấy giá trị mới nhất theo từng series:

```sql
SELECT last("temperature_c")
FROM "autogen"."env_sensor"
WHERE time > now() - 24h
```

last() chọn giá trị field có timestamp mới nhất trong phạm vi query. Nếu một thiết bị không gửi dữ liệu trong 24 giờ, nó sẽ không có kết quả; không diễn giải kết quả rỗng thành nhiệt độ bằng 0.

### 4.5 Biểu thức số học

Có thể tính toán trên field trong SELECT:

```sql
SELECT ("temperature_c" * 1.8) + 32 AS "temperature_f"
FROM "autogen"."env_sensor"
WHERE time > now() - 10m
```

Ví dụ chuyển Celsius sang Fahrenheit. Biểu thức chỉ được tính trên các point phù hợp; alias giúp tên cột phản ánh ý nghĩa kết quả. Khi biểu thức dùng field có kiểu không tương thích hoặc có giá trị thiếu, query có thể lỗi hoặc không tạo ra giá trị như mong muốn; kiểm tra kiểu field và dữ liệu thực tế.

### 4.6 SELECT không biến tag thành field

Tag và field có vai trò khác nhau. Field là giá trị đo thường được đưa vào phép tính số học/hàm tổng hợp. Tag là nhãn chuỗi dùng định danh, lọc hoặc phân nhóm. Ví dụ:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
```

Ở đây site chỉ là điều kiện lọc tag; không phải field nhiệt độ. Nếu cần phân tích theo tag, có thể đưa tag vào GROUP BY trong phần truy vấn phù hợp. Không chuyển tag có cardinality cao thành field chỉ để làm query chạy được; hãy giữ schema phù hợp mục đích ingest.

## 5. FROM: xác định measurement và retention policy

### 5.1 Chọn measurement

```sql
SELECT *
FROM "env_sensor"
WHERE time > now() - 10m
```

FROM chỉ ra measurement nguồn. Tên measurement có thể đặt trong dấu nháy kép; đây là cách an toàn khi tên chứa ký tự đặc biệt hoặc trùng từ khóa.

Measurement không phải database. Nếu đang dùng HTTP API và gửi db=telemetry, thì FROM env_sensor chọn measurement trong database đó (theo RP mặc định hoặc ngữ cảnh được chỉ định).

### 5.2 Chỉ rõ retention policy

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

Cú pháp autogen.env_sensor chỉ rõ retention policy autogen và measurement env_sensor. Nếu bỏ retention policy, InfluxDB dùng RP mặc định của database. Việc chỉ rõ RP hữu ích khi cùng một measurement được lưu ở nhiều RP, ví dụ dữ liệu raw và dữ liệu tổng hợp.

### 5.3 Database context trong CLI và HTTP

Trong CLI:

```sql
USE telemetry
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
```

Trong HTTP API native 1.x, chọn database bằng query parameter:

```bash
curl --get "http://localhost:8086/query" --user "$INFLUX_READ_USER" --data-urlencode "db=telemetry" --data-urlencode 'q=SELECT "temperature_c" FROM "autogen"."env_sensor" WHERE time > now() - 1h'
```

Cả hai cách đều cung cấp database context telemetry. Câu InfluxQL trong tham số q vẫn dùng SELECT, FROM, WHERE; không đưa db=... vào như một phần của cú pháp SQL.

### 5.4 Nguồn không tồn tại hoặc RP sai

Nếu query trả lỗi measurement/RP/database không tồn tại, kiểm tra lần lượt:

1. Database context đã chọn đúng chưa (USE hoặc db).
2. Measurement có đúng tên và đúng chữ hoa/thường không.
3. Retention policy có tồn tại không; nếu bỏ RP, database có default RP không.
4. Measurement có point trong time range hay không.
5. Tên có cần quote vì chứa dấu cách, dấu gạch hoặc ký tự đặc biệt không.

Một query hợp lệ nhưng không có point có thể trả kết quả rỗng; đó khác với lỗi database hoặc syntax.

## 6. WHERE: lọc point theo tag, field và thời gian

WHERE giới hạn tập point được đọc. Có thể kết hợp điều kiện trên tag, field và time.

### 6.1 Lọc tag bằng giá trị chuỗi

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time > now() - 1h
```

Tag value là chuỗi nên đặt trong dấu nháy đơn. Identifier như tên tag key đặt trong dấu nháy kép. Các điều kiện tag phổ biến:

| Toán tử | Ví dụ | Ý nghĩa |
|---|---|---|
| = | "site" = 'hcm' | Bằng |
| != hoặc <> | "site" != 'hn' | Khác |
| =~ | "device_id" =~ /^s-0/ | Khớp regex |
| !~ | "device_id" !~ /^test/ | Không khớp regex |

Regex được viết giữa dấu /.../; nên neo đầu/cuối (ký tự ^, $) khi cần khớp prefix/suffix cụ thể. Regex phù hợp khi cần lọc nhiều tag value theo một mẫu, nhưng biểu thức quá rộng có thể làm query tốn công hơn một điều kiện equality rõ ràng.

Ví dụ chọn các thiết bị có ID bắt đầu bằng s-0:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "device_id" =~ /^s-0/
  AND time > now() - 30m
```

### 6.2 Lọc field bằng giá trị

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" >= 30
  AND "site" = 'hcm'
  AND time > now() - 1h
```

temperature_c là field số nên so sánh với số 30, không đặt trong dấu nháy. Có thể lọc field theo các toán tử so sánh =, !=, <>, >, >=, <, <=.

Với field kiểu string, dùng literal chuỗi trong dấu nháy đơn, ví dụ state = 'running'. Với boolean, dùng true hoặc false. Không so sánh một field string với số hoặc field số với chuỗi nếu không có chuyển đổi kiểu phù hợp.

Lọc field và lọc tag có ý nghĩa khác nhau: tag là metadata thường được index để lọc series; field là giá trị đo. Khi thiết kế truy vấn thường xuyên theo một chiều phân loại ổn định, cân nhắc mô hình hóa chiều đó thành tag nếu cardinality phù hợp. Không đưa giá trị liên tục hoặc ID duy nhất có cardinality rất cao thành tag chỉ để tiện filter.

### 6.3 Kết hợp AND, OR và ngoặc

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
  AND "site" = 'hcm'
  AND ("device_id" = 's-01' OR "device_id" = 's-02')
```

AND yêu cầu mọi điều kiện liên quan đều đúng; OR cho phép một trong các nhánh đúng. Dùng ngoặc để thể hiện rõ nhóm logic, nhất là khi kết hợp AND và OR. Tránh viết điều kiện dài không có ngoặc rồi dựa vào suy đoán về thứ tự ưu tiên.

### 6.4 Lọc field chuỗi và tag chuỗi

Hai điều kiện dưới đây có thể trông giống nhau nhưng nhắm vào loại dữ liệu khác nhau:

```sql
-- state là field kiểu string
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "state" = 'running'
  AND time > now() - 1h
```

```sql
-- site là tag
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time > now() - 1h
```

Giá trị chuỗi đều đặt trong dấu nháy đơn, nhưng state là field và site là tag. Khi cần tối ưu, xác nhận schema thực tế để biết một key là tag hay field; InfluxQL không tự chuyển kiểu chỉ vì tên giống nhau.

## 7. Giới hạn thời gian bằng time

Trong time-series database, điều kiện thời gian thường là điều kiện quan trọng nhất. Query không có time filter có thể đọc toàn bộ lịch sử còn được giữ trong retention policy. Hãy xác định khoảng thời gian đủ cho câu hỏi nghiệp vụ và đưa điều kiện time vào WHERE.

### 7.1 Thời gian tương đối với now()

now() trả về thời điểm hiện tại theo đồng hồ server. Có thể trừ một duration:

| Biểu thức | Khoảng thời gian |
|---|---|
| now() - 5m | 5 phút gần nhất |
| now() - 1h | 1 giờ gần nhất |
| now() - 24h | 24 giờ gần nhất |
| now() - 7d | 7 ngày gần nhất |
| now() - 4w | 4 tuần gần nhất |

Ví dụ dashboard hiển thị nhiệt độ một giờ gần nhất:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time > now() - 1h
  AND time <= now()
```

Có thể dùng duration ns, u, ms, s, m, h, d, w theo cú pháp InfluxQL. now() được đánh giá theo thời gian server; nếu đồng hồ server lệch, khoảng truy vấn tương đối cũng bị lệch theo.

### 7.2 Khoảng thời gian tuyệt đối RFC3339

Dùng timestamp tuyệt đối khi cần tái lập báo cáo hoặc truy vấn đúng một ca vận hành:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z'
```

Z biểu thị UTC. RFC3339 giúp người đọc nhìn rõ ngày giờ và múi giờ, giảm nhầm lẫn khi hệ thống chạy ở nhiều khu vực. Nếu cần truy vấn theo giờ địa phương, hãy đổi ranh giới sang UTC một cách tường minh trước khi gửi query.

### 7.3 Timestamp epoch trong WHERE

InfluxQL cũng nhận epoch timestamp dạng số; mặc định là nanoseconds:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= 1796601600000000000
  AND time <  1796605200000000000
```

Đây là cùng kiểu biểu diễn thời gian tuyệt đối nhưng khó đọc hơn RFC3339. Chỉ dùng epoch khi client đã chuẩn hóa đơn vị rõ ràng. Tham số epoch=s của HTTP query chỉ thay đổi **định dạng timestamp trả về**, không làm cho literal số trong WHERE time tự chuyển thành seconds.

### 7.4 Cửa sổ nửa mở: >= start và < end

Khi chạy báo cáo theo giờ hoặc chia truy vấn thành nhiều batch, nên dùng cận dưới bao gồm và cận trên loại trừ:

```sql
-- Cửa sổ thứ nhất: 00:00:00 đến trước 01:00:00
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-07T01:00:00Z';

-- Cửa sổ tiếp theo: 01:00:00 đến trước 02:00:00
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T01:00:00Z'
  AND time <  '2026-12-07T02:00:00Z'
```

Cách chia này đảm bảo một point ở đúng 01:00:00Z chỉ thuộc cửa sổ thứ hai, không bị tính hai lần. Nếu dùng >= start AND <= end cho cả hai cửa sổ liền kề, điểm ở ranh giới có thể bị lặp trong báo cáo.

### 7.5 Không có time filter

Truy vấn sau không giới hạn thời gian:

```sql
SELECT mean("temperature_c")
FROM "autogen"."env_sensor"
```

Nó có thể tổng hợp tất cả dữ liệu còn tồn tại trong retention policy. Kết quả có thể hợp lệ nhưng tốn thời gian và tài nguyên khi measurement lớn. Dùng trong lab hoặc khi thực sự cần toàn bộ lịch sử; dashboard và API người dùng thường nên yêu cầu time range rõ ràng.

## 8. Kết hợp SELECT, FROM, WHERE trong các tình huống thực tế

### 8.1 Dashboard nhiệt độ theo site

Lấy các giá trị nhiệt độ ở HCM trong 30 phút gần nhất:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time >= now() - 30m
  AND time <= now()
```

### 8.2 Tìm cảm biến vượt ngưỡng

Lấy những mẫu nhiệt độ từ 30°C trở lên trong một giờ:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" >= 30
  AND time >= now() - 1h
  AND time <= now()
```

Nếu cần biết thiết bị nào phát mẫu, chọn tag hoặc phân nhóm theo tag trong phần truy vấn thích hợp. Đừng giả định chỉ vì tag có trong schema là nó tự động trở thành một field value trong mọi kết quả.

### 8.3 Kiểm tra trạng thái thiết bị

Giả sử measurement device_status có field string state và tag device_id:

```sql
SELECT "state"
FROM "autogen"."device_status"
WHERE "state" != 'online'
  AND time >= now() - 15m
```

Truy vấn trả các trạng thái không phải online trong 15 phút. Nếu không có kết quả, có thể mọi trạng thái quan sát được đều online, nhưng cũng có thể thiết bị không gửi dữ liệu. Cần một query/alert riêng cho độ mới của heartbeat.

### 8.4 Lấy các điểm mới nhất

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND time >= now() - 24h
ORDER BY time DESC
LIMIT 20
```

ORDER BY time DESC sắp xếp điểm mới trước; LIMIT 20 giới hạn số point trả về theo series. Điều kiện time >= now() - 24h vẫn cần thiết để giới hạn phạm vi đọc. LIMIT không thay thế time filter: nó giới hạn số hàng trả về, không diễn đạt rõ dữ liệu cũ đến mức nào được phép xét.

## 9. LIMIT, SLIMIT và time range là ba khái niệm khác nhau

Các từ khóa này thường bị nhầm:

| Cú pháp | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| WHERE time ... | Phạm vi timestamp của dữ liệu được xét | time > now() - 1h |
| LIMIT N | Số point trả về cho mỗi series | LIMIT 100 |
| SLIMIT N | Số series được trả về | SLIMIT 10 |
| ORDER BY time DESC | Thứ tự point theo timestamp | Điểm mới nhất trước |

Ví dụ giới hạn cả khoảng thời gian lẫn số point:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= now() - 1d
ORDER BY time DESC
LIMIT 100
```

Query chỉ xét dữ liệu trong 1 ngày và trả tối đa 100 point mỗi series theo thứ tự mới nhất. Nếu measurement có hàng nghìn series, LIMIT 100 không đồng nghĩa tổng response tối đa chỉ 100 point; cân nhắc SLIMIT, tag filter và phạm vi series cần thiết.

## 10. Quy tắc quote identifier và literal

InfluxQL có hai kiểu quote dễ nhầm:

| Thành phần | Cách viết | Ví dụ |
|---|---|---|
| Identifier (measurement, RP, field/tag key) | Dấu nháy kép | "env_sensor", "temperature_c" |
| String literal (tag/field value kiểu string) | Dấu nháy đơn | 'hcm', 'running' |
| Số | Không cần quote | 30, 28.4 |
| Boolean | Không cần quote | true, false |
| Regex | Dấu /.../ | /^s-0/ |

Ví dụ đúng:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "temperature_c" >= 30
  AND "maintenance_mode" = false
```

Tránh các lỗi sau:

- Dùng "hcm" như string literal thay vì 'hcm'.
- Dùng 'temperature_c' như identifier thay vì "temperature_c".
- Đặt số 30 thành '30' khi field là số.
- Bỏ dấu nháy khỏi tên có dấu cách/ký tự đặc biệt.
- Ghép trực tiếp input người dùng vào query mà không validate/escape; query injection có thể làm thay đổi điều kiện hoặc mở rộng dữ liệu được đọc.

## 11. Hiệu năng và giới hạn truy vấn thời gian

### 11.1 Luôn bắt đầu bằng time range

Với measurement lớn, time predicate giúp InfluxDB xác định shard/time range cần đọc. Một truy vấn không có WHERE time có thể quét nhiều shard hơn và tăng thời gian phản hồi. Chọn cửa sổ vừa đủ với câu hỏi:

- Live dashboard: vài phút đến vài giờ.
- Điều tra sự cố: khoảng trước/sau thời điểm xảy ra lỗi.
- Báo cáo định kỳ: một ngày/tuần/tháng, thường chia theo các cửa sổ nhỏ.
- Kiểm toán lịch sử: có chủ đích, có giới hạn tài nguyên và thời gian chạy.

### 11.2 Lọc tag để thu hẹp series

Nếu biết site hoặc device, thêm tag predicate:

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= now() - 1h
```

Tag equality thường là điều kiện hiệu quả để chọn series. Tránh regex rộng hoặc điều kiện tag không cần thiết. Tuy nhiên, không biến mọi giá trị field thành tag; cardinality tăng quá cao có thể làm tăng chi phí index và vận hành.

### 11.3 Chọn field cần thiết

Thay SELECT * bằng các field cụ thể khi biết dashboard cần gì. Chọn ít field giúp giảm dữ liệu trả về, bộ nhớ phía client và công việc serialize. Với hàm tổng hợp, chỉ chọn các phép tính cần thiết và tránh truy vấn raw points khi chỉ cần một số liệu tóm tắt.

### 11.4 Phân biệt giới hạn query và giới hạn response

Time filter thu hẹp phạm vi timestamp được xét; LIMIT và SLIMIT kiểm soát số point/series trả về; chunked ở HTTP API chia response thành nhiều phần. Chunking giúp client tiêu thụ kết quả lớn ổn định hơn, nhưng không tự biến một query toàn lịch sử thành query rẻ. Cần kiểm soát cả khoảng thời gian, số series, số field và số point.

### 11.5 Tránh cửa sổ quá rộng trên dashboard

Không để dashboard tự động chạy query nhiều năm mỗi lần refresh nếu chỉ cần 15 phút gần nhất. Dùng time picker với giá trị mặc định hợp lý, truyền time bounds rõ ràng, và dùng retention policy phù hợp độ phân giải dữ liệu. Nếu báo cáo dài hạn cần độ phân giải thấp, dùng dữ liệu rollup đã được chuẩn bị thay vì liên tục scan raw data.

## 12. Chẩn đoán kết quả truy vấn

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Query lỗi measurement not found | Sai database, RP hoặc measurement | Kiểm tra USE/db, tên RP và measurement |
| HTTP 200 nhưng series rỗng | Không có point trong time range hoặc filter | Mở rộng range có kiểm soát, kiểm tra tag/field |
| Không thấy điểm mới nhất | Time filter ở quá khứ, clock lệch hoặc thiết bị ngừng gửi | Kiểm tra now(), timestamp và heartbeat |
| Query trả quá nhiều series | Thiếu tag filter, chọn phạm vi site/device quá rộng | Thêm tag predicate, cân nhắc SLIMIT |
| Query trả quá nhiều cột | Dùng SELECT * | Chỉ chọn field cần thiết |
| Giá trị không đúng đơn vị thời gian | Nhầm epoch seconds với nanoseconds trong time literal | Dùng RFC3339 hoặc chuyển đổi đúng đơn vị |
| Query tổng hợp không có giá trị | Field không tồn tại/không đúng kiểu hoặc range rỗng | SHOW FIELD KEYS, kiểm tra series và time range |
| Hai báo cáo liền kề lặp điểm ở ranh giới | Dùng <= end cho cả hai cửa sổ | Dùng >= start AND < end |

Lưu ý: SHOW FIELD KEYS và các lệnh khám phá schema cũng là InfluxQL, nhưng không thay thế việc kiểm tra query đọc thực tế. Khi query trả rỗng, hãy phân biệt lỗi cú pháp, lỗi nguồn và điều kiện hợp lệ nhưng không có dữ liệu.

## 13. Thực hành: truy vấn dữ liệu cảm biến

**Bối cảnh:** database telemetry có RP autogen, measurement env_sensor; tags gồm site, device_id; fields gồm temperature_c, humidity_pct, battery_pct.

### Bước 1 — Chọn database

Trong CLI:

```sql
USE telemetry
```

Hoặc khi gọi HTTP API, truyền db=telemetry.

### Bước 2 — Đọc hai field trong một giờ

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE time >= now() - 1h
  AND time <= now()
```

Kiểm tra kết quả có timestamp và hai field đúng như mong đợi.

### Bước 3 — Lọc một site và thiết bị

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "device_id" = 's-01'
  AND time >= now() - 30m
```

Đối chiếu tag với inventory của thiết bị. Nếu kết quả rỗng, xác minh thiết bị có point trong khoảng đó và tag value đúng chính tả.

### Bước 4 — Tìm mẫu vượt ngưỡng

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE "temperature_c" > 30
  AND "site" = 'hcm'
  AND time >= now() - 2h
```

Kết quả là các điểm nhiệt độ vượt 30°C tại HCM trong 2 giờ. Query này chỉ tìm mẫu vượt ngưỡng; nó chưa tự tạo alert hoặc thông báo.

### Bước 5 — Đọc 20 điểm mới nhất

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "device_id" = 's-01'
  AND time >= now() - 24h
ORDER BY time DESC
LIMIT 20
```

Xác nhận point mới nhất đứng đầu và tất cả timestamp nằm trong 24 giờ.

### Bước 6 — Gọi qua HTTP API

```bash
curl --get "http://localhost:8086/query" --user "$INFLUX_READ_USER" --data-urlencode "db=telemetry" --data-urlencode "q=SELECT temperature_c FROM autogen.env_sensor WHERE site = 'hcm' AND time >= now() - 1h AND time <= now()"
```

cURL --data-urlencode mã hóa tham số q; nếu chỉ truyền username bằng --user, cURL sẽ hỏi password tương tác. Trong ứng dụng tự động, lấy credential từ secret store hoặc file netrc được giới hạn quyền truy cập.

## 14. Bài tập tự kiểm tra

### Bài A — Chọn field

Yêu cầu: đọc nhiệt độ và độ ẩm của measurement env_sensor trong 15 phút gần nhất.

**Đáp án:**

```sql
SELECT "temperature_c", "humidity_pct"
FROM "autogen"."env_sensor"
WHERE time >= now() - 15m
```

### Bài B — Lọc tag và field

Yêu cầu: chỉ lấy mẫu tại site HCM có nhiệt độ lớn hơn 32°C trong 2 giờ gần nhất.

**Đáp án:**

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE "site" = 'hcm'
  AND "temperature_c" > 32
  AND time >= now() - 2h
```

### Bài C — Chọn khoảng thời gian tuyệt đối

Yêu cầu: truy vấn từ 08:00 UTC đến trước 09:00 UTC ngày 07/12/2026.

**Đáp án:**

```sql
SELECT "temperature_c"
FROM "autogen"."env_sensor"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T09:00:00Z'
```

### Bài D — Nhận diện lỗi quote

Câu query dùng WHERE "site" = "hcm" nhưng site là tag chuỗi. Sửa thế nào?

**Đáp án:** WHERE "site" = 'hcm'; double quotes dành cho identifier, single quotes dành cho string literal.

### Bài E — Time range hay LIMIT?

Một dashboard dùng LIMIT 100 nhưng không có WHERE time. Vì sao điều đó chưa đủ?

**Đáp án:** LIMIT giới hạn số point trả về theo series, không xác định dữ liệu cũ đến mức nào được xét. Cần thêm time range phù hợp để giới hạn phạm vi truy vấn.

### Bài F — Cửa sổ liền kề

Hai báo cáo lần lượt chạy cho 00:00–01:00 và 01:00–02:00. Vì sao dùng >= start AND < end?

**Đáp án:** Point đúng tại 01:00 chỉ thuộc cửa sổ thứ hai, tránh đếm lặp ở ranh giới.

## 15. Checklist trước khi đưa query vào ứng dụng

- [ ] SELECT chỉ lấy field hoặc biểu thức thực sự cần.
- [ ] FROM trỏ đúng measurement và retention policy.
- [ ] Database context đúng với USE hoặc tham số db của HTTP API.
- [ ] WHERE phân biệt tag và field; literal string dùng dấu nháy đơn.
- [ ] Điều kiện thời gian được khai báo tường minh và đúng UTC/epoch.
- [ ] Khoảng thời gian đủ hẹp cho mục tiêu; cửa sổ liền kề dùng cận trên loại trừ.
- [ ] LIMIT/SLIMIT chỉ dùng để giới hạn kết quả, không thay thế time filter.
- [ ] Không dùng SELECT * trong dashboard production nếu không cần tất cả field.
- [ ] Query không có dữ liệu được phân biệt với query sai database/RP/measurement.
- [ ] Input người dùng được validate/escape; không nối trực tiếp vào InfluxQL.

## 16. Kết luận

SELECT, FROM và WHERE là bộ khung cốt lõi của truy vấn InfluxQL. SELECT xác định field hoặc phép tính, FROM xác định measurement và retention policy trong database context, còn WHERE giới hạn point theo tag, field và timestamp. Một time range rõ ràng giúp truy vấn có phạm vi xác định, giảm dữ liệu phải đọc và tránh dashboard vô tình quét toàn bộ lịch sử. Khi phân biệt đúng tag với field, quote identifier/literal chính xác và dùng cận thời gian nửa mở, truy vấn trở nên dễ kiểm tra và tái lập.

### Tài liệu chính thức

- [InfluxDB OSS 1.x — InfluxQL SELECT statement](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/).
- [InfluxDB OSS 1.x — Explore data with SELECT](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
- [InfluxDB OSS 1.x — InfluxQL syntax](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB OSS 1.x — Regular expressions](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#regular-expressions).
- [InfluxDB OSS 1.x — Time syntax and duration literals](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/#the-time-syntax).
- [InfluxDB OSS 1.x — HTTP Query API](https://docs.influxdata.com/influxdb/v1/api/query/).
