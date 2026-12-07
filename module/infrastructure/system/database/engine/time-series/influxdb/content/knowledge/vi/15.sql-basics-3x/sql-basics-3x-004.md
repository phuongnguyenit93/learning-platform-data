# Lọc tag, field và khoảng thời gian có giới hạn

> **Chương:** SQL cơ bản (3.x). **Phạm vi:** Viết điều kiện WHERE trong SQL của InfluxDB 3 để lọc dữ liệu theo tag định danh, field đo lường và khoảng thời gian hữu hạn. Bài tập trung vào cách nhận diện cột, kết hợp điều kiện, chọn mốc thời gian đúng, giới hạn lượng dữ liệu trả về và truyền tham số an toàn. Ví dụ dùng InfluxDB 3 Core; kiểm tra tài liệu của edition đang triển khai nếu dùng Enterprise hoặc dịch vụ Cloud.

## 1. Vì sao phải lọc đủ tag, field và time?

Một hệ thống cảm biến có thể ghi hàng triệu điểm đo mỗi ngày. Dashboard chỉ cần nhiệt độ của một khu vực, từ một thiết bị, trong một giờ gần nhất. Nếu truy vấn toàn bộ bảng rồi mới lọc ở ứng dụng, server phải đọc và truyền nhiều dữ liệu không cần thiết; ứng dụng cũng tốn bộ nhớ và thời gian xử lý.

Trong InfluxDB 3, SQL xem measurement như một **table**. Cột của table biểu diễn:

- **Time:** thời điểm point được ghi, thường có tên cột time.
- **Tag:** metadata dạng chuỗi dùng để nhận diện hoặc phân loại nguồn dữ liệu, ví dụ site, room, device.
- **Field:** giá trị đo hoặc trạng thái, ví dụ temperature_c, humidity_pct, is_open.

Một truy vấn có giới hạn thường kết hợp cả ba loại điều kiện:

```sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND site = 'hcm'
    AND device = 'ahu-01'
    AND temperature_c >= 30.0
ORDER BY time DESC
LIMIT 100
```

Đọc truy vấn theo thứ tự:

1. FROM chọn table hvac_metrics.
2. WHERE chỉ giữ dữ liệu trong một giờ gần nhất, tại site hcm, từ thiết bị ahu-01, có nhiệt độ từ 30 °C trở lên.
3. SELECT chỉ trả các cột cần dùng.
4. ORDER BY sắp xếp điểm mới nhất lên trước.
5. LIMIT giới hạn số hàng trả về cho dashboard hoặc bước kiểm tra.

**Ba điều kiện trong WHERE có ý nghĩa khác nhau:** tag trả lời dữ liệu đến từ đâu/thuộc đối tượng nào; field trả lời giá trị đo có thỏa ngưỡng không; time giới hạn giai đoạn cần phân tích. LIMIT chỉ giới hạn số hàng kết quả, không thay thế bộ lọc thời gian.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện tag, field và time trong schema SQL của InfluxDB 3.
- Dùng SHOW COLUMNS để kiểm tra kiểu cột trước khi viết điều kiện.
- Lọc tag bằng giá trị chuỗi, lọc field bằng kiểu dữ liệu phù hợp.
- Kết hợp nhiều điều kiện với AND, OR và dấu ngoặc.
- Dùng khoảng thời gian tuyệt đối hoặc tương đối, ưu tiên khoảng nửa mở [start, end).
- Tránh truy vấn không có time bound và hiểu giới hạn query của InfluxDB 3 Core.
- Dùng query parameter để truyền tag, field value và timestamp an toàn từ ứng dụng.

## 2. Nhận diện tag, field và time trong InfluxDB 3

### 2.1. Data model được biểu diễn thành cột SQL

InfluxDB 3 tổ chức dữ liệu theo database → table → columns. Table tương ứng với measurement trong InfluxDB 1.x/2.x; các cột của table thể hiện time, tag và field. Với InfluxDB 3 Core:

| Loại cột | Vai trò | Kiểu dữ liệu thường gặp | Ví dụ |
|---|---|---|---|
| Time | Thời điểm của point | Timestamp với độ chính xác nanosecond | time |
| Tag | Định danh/metadata chuỗi | Dictionary string | site, room, device |
| Field số | Giá trị đo dạng số | Int64, UInt64, Float64 | temperature_c, rpm, energy_wh |
| Field logic | Trạng thái đúng/sai | Boolean | door_open |
| Field chuỗi | Giá trị văn bản | Utf8/string | status, message |

Tag và field đều xuất hiện như cột trong SQL, vì vậy cả hai đều có thể được tham chiếu trong SELECT và WHERE. Sự khác nhau nằm ở vai trò trong mô hình dữ liệu và kiểu lưu trữ. Không phải mọi cột chuỗi đều là tag: field cũng có thể mang giá trị chuỗi.

Trong InfluxDB 3 Core, tag columns thuộc schema của table và định nghĩa tag là bất biến sau khi table được tạo. Hãy thiết kế tag cho thông tin định danh ổn định như sensor_id, building_id, site; đặt các giá trị đo và trạng thái nghiệp vụ vào field.

### 2.2. Kiểm tra table và column trước khi truy vấn

Liệt kê table trong database:

```sql
SHOW TABLES
```

Xem schema của table:

```sql
SHOW COLUMNS FROM hvac_metrics
```

Kết quả có thể cho biết:

| column_name | data_type | Vai trò dự kiến |
|---|---|---|
| time | Timestamp(Nanosecond, None) | Time |
| site | Dictionary(Int32, Utf8) | Tag |
| device | Dictionary(Int32, Utf8) | Tag |
| temperature_c | Float64 | Field |
| humidity_pct | Float64 | Field |
| door_open | Boolean | Field |
| status | Utf8 | Field chuỗi |

Đây là schema minh họa; tên cột và kiểu thực tế phụ thuộc dữ liệu đã ghi. Một cách đọc thường gặp là tag được hiển thị dưới dạng dictionary string, còn field chuỗi có kiểu UTF-8. Hãy dựa vào schema thực tế, không suy ra tag/field chỉ từ tên cột.

Có thể tra metadata bằng information_schema.columns:

```sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'hvac_metrics'
ORDER BY column_name
```

Lệnh này hữu ích khi cần tự động kiểm tra schema hoặc xác minh một cột đã được tạo với kiểu dữ liệu mong đợi.

### 2.3. Chọn đúng kiểu literal

Trong SQL:

- Dùng nháy đơn cho giá trị chuỗi: site = 'hcm'.
- Dùng số không có nháy cho field số: temperature_c >= 30.0.
- Dùng TRUE/FALSE cho field boolean: door_open = TRUE.
- Dùng timestamp literal hoặc biểu thức thời gian cho cột time.
- Dùng nháy kép cho tên cột có dấu cách, ký tự đặc biệt hoặc phân biệt hoa/thường: "level description".

Ví dụ:

```sql
SELECT time, "level description", location, water_level
FROM h2o_feet
WHERE
    time >= now() - INTERVAL '30 minutes'
    AND location = 'santa_monica'
    AND water_level >= 9.78
    AND "level description" = 'below 3 feet'
```

Không dùng nháy kép cho giá trị chuỗi. location = "santa_monica" có thể bị SQL hiểu là tham chiếu identifier thay vì literal; hãy viết location = 'santa_monica'.

## 3. Lọc theo tag

### 3.1. Tag thường dùng để chọn nguồn hoặc phạm vi thiết bị

Ví dụ một table hvac_metrics có tag:

- site: địa điểm triển khai.
- building: tòa nhà.
- floor: tầng.
- device: mã thiết bị.
- sensor_id: mã cảm biến.

Lọc một site:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE site = 'hcm'
```

Lọc một thiết bị trong một tòa nhà:

```sql
SELECT time, building, floor, device, temperature_c
FROM hvac_metrics
WHERE
    building = 'tower-a'
    AND floor = '08'
    AND device = 'ahu-01'
```

Tag là metadata chuỗi; ngay cả khi giá trị trông giống số như floor = '08', vẫn so sánh với literal chuỗi. Không bỏ số 0 đầu bằng cách viết floor = 8.

### 3.2. Lọc nhiều giá trị tag

Dùng OR với dấu ngoặc khi muốn lấy nhiều site:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND time < now()
    AND (site = 'hcm' OR site = 'danang')
```

Với nhiều giá trị cùng một cột, SQL IN giúp câu truy vấn dễ đọc:

```sql
SELECT time, site, device
FROM hvac_metrics
WHERE site IN ('hcm', 'danang', 'cantho')
```

Đừng bỏ dấu ngoặc trong điều kiện hỗn hợp. AND có độ ưu tiên cao hơn OR; câu site = 'hcm' OR site = 'danang' AND device = 'ahu-01' có nghĩa khác với (site = 'hcm' OR site = 'danang') AND device = 'ahu-01'.

### 3.3. Lọc tag theo mẫu chuỗi

Khi cần tìm tag theo tiền tố hoặc mẫu, InfluxDB 3 SQL hỗ trợ toán tử biểu thức chính quy:

```sql
SELECT time, device, site
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND device ~ '^ahu-'
```

Toán tử ~ so khớp regex phân biệt hoa/thường; ~* không phân biệt hoa/thường. Dùng so sánh bằng = khi biết chính xác giá trị tag; regex chỉ nên dùng khi nghiệp vụ thực sự cần mẫu chuỗi.

### 3.4. Tag có giá trị thiếu

Nếu một cột tag có thể không có giá trị ở một số hàng, kiểm tra bằng IS NULL:

```sql
SELECT time, site, device
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND device IS NULL
```

Không viết device = NULL; phép so sánh thông thường với NULL không trả về TRUE như so sánh chuỗi. Dùng IS NULL hoặc IS NOT NULL.

## 4. Lọc theo field

### 4.1. Field số

Field số dùng toán tử so sánh số:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c >= 30.0
```

Ví dụ khác:

```sql
SELECT time, device, rpm, vibration_mm_s
FROM motor_metrics
WHERE
    time >= now() - INTERVAL '10 minutes'
    AND rpm BETWEEN 1200 AND 1800
    AND vibration_mm_s > 4.5
```

BETWEEN phù hợp khi muốn diễn đạt một ngưỡng số bao gồm cả hai đầu. Với khoảng thời gian liên tiếp, nên dùng cặp điều kiện >= và < để tránh trùng mốc giữa hai batch.

### 4.2. Field boolean

Field boolean dùng literal TRUE hoặc FALSE:

```sql
SELECT time, device, door_open
FROM access_events
WHERE
    time >= now() - INTERVAL '24 hours'
    AND door_open = TRUE
```

Nếu cần tìm sự kiện đóng cửa:

```sql
SELECT time, device
FROM access_events
WHERE
    time >= now() - INTERVAL '24 hours'
    AND door_open = FALSE
```

### 4.3. Field chuỗi

Field chuỗi có thể lọc bằng so sánh chuỗi:

```sql
SELECT time, device, status, error_code
FROM service_events
WHERE
    time >= now() - INTERVAL '1 day'
    AND status = 'warning'
    AND error_code = 'E_TEMP_HIGH'
```

status là field chuỗi trong ví dụ. Nó vẫn dùng nháy đơn như tag chuỗi, nhưng vai trò schema khác với tag. Muốn phân biệt hai loại, kiểm tra SHOW COLUMNS hoặc metadata thay vì nhìn cú pháp WHERE.

### 4.4. Kết hợp tag và field

Đây là mẫu truy vấn thường dùng cho giám sát:

```sql
SELECT
    time,
    site,
    device,
    temperature_c,
    humidity_pct
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '2 hours'
    AND time < now()
    AND site = 'hcm'
    AND device = 'ahu-01'
    AND temperature_c >= 30.0
    AND humidity_pct >= 75.0
ORDER BY time DESC
LIMIT 500
```

Kết quả chỉ gồm các điểm:

- Nằm trong khoảng hai giờ gần nhất.
- Đến từ site và thiết bị được chọn.
- Có cả nhiệt độ và độ ẩm thỏa ngưỡng.

Nếu cần tìm điểm thỏa một trong hai ngưỡng, hãy đặt ngoặc:

```sql
WHERE
    time >= now() - INTERVAL '2 hours'
    AND time < now()
    AND site = 'hcm'
    AND (temperature_c >= 30.0 OR humidity_pct >= 75.0)
```

InfluxDB 3 SQL hỗ trợ OR trong WHERE. Đây là khác biệt quan trọng khi chuyển một số query từ InfluxQL cũ; không áp dụng giới hạn cú pháp InfluxQL cho SQL.

## 5. Giới hạn khoảng thời gian

### 5.1. Dùng time column trong WHERE

Timestamp của InfluxDB 3 nằm trong cột time. Có thể so sánh với:

- Timestamp literal.
- Số nguyên Unix timestamp theo nanosecond.
- Biểu thức thời gian, ví dụ now() - INTERVAL '1 hour'.

Ví dụ khoảng thời gian tương đối:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
```

Ví dụ khoảng thời gian tuyệt đối:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= '2026-12-07T00:00:00Z'
    AND time < '2026-12-08T00:00:00Z'
```

Chuỗi timestamp có Z thể hiện UTC. Timestamp của InfluxDB được lưu theo UTC; nếu đầu vào từ ứng dụng là giờ địa phương, hãy chuyển sang UTC rõ ràng trước khi tạo query hoặc dùng biểu thức AT TIME ZONE theo tài liệu SQL. Không gắn nhãn Z cho một giá trị giờ địa phương chưa được chuyển đổi.

### 5.2. Ưu tiên khoảng nửa mở [start, end)

Với truy vấn theo ngày, theo giờ hoặc chia batch, nên dùng:

```sql
time >= '2026-12-07T10:00:00Z'
AND time < '2026-12-07T11:00:00Z'
```

Đây là khoảng nửa mở: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc. Nếu batch kế tiếp dùng:

```sql
time >= '2026-12-07T11:00:00Z'
AND time < '2026-12-07T12:00:00Z'
```

thì point đúng 11:00 chỉ thuộc batch thứ hai. Không có khoảng chồng lấn và cũng không bỏ sót điểm ở biên.

Nếu dùng <= end ở batch đầu và >= start ở batch sau, point tại biên có thể xuất hiện hai lần. Đây là lỗi thường gặp khi xuất dữ liệu, đối soát hoặc phân trang theo cửa sổ thời gian.

### 5.3. Khoảng thời gian tương đối

Dùng now() và INTERVAL khi query theo cửa sổ tính từ thời điểm thực thi:

| Nhu cầu | Điều kiện time |
|---|---|
| 15 phút gần nhất | time >= now() - INTERVAL '15 minutes' AND time < now() |
| 1 giờ gần nhất | time >= now() - INTERVAL '1 hour' AND time < now() |
| 7 ngày gần nhất | time >= now() - INTERVAL '7 days' AND time < now() |
| Một ngày trước, từ 7 đến 6 ngày trước | time >= now() - INTERVAL '7 days' AND time < now() - INTERVAL '6 days' |

now() trả về thời gian hiện tại theo UTC. Trong báo cáo chạy định kỳ, nếu cần cùng một mốc cho nhiều truy vấn, hãy tính start_time và end_time ở ứng dụng rồi truyền cùng bộ timestamp vào các query.

### 5.4. Không bỏ time bound trong truy vấn production

Nếu WHERE không có điều kiện theo time, InfluxDB 3 Core mặc định truy vấn từ Unix epoch (1970-01-01 UTC) đến hiện tại. Truy vấn có thể:

- Quét lượng dữ liệu lớn hơn nhiều so với nhu cầu.
- Chạy lâu hoặc tiêu thụ tài nguyên không cần thiết.
- Trả kết quả bị giới hạn/truncated theo cấu hình hoặc giao diện gọi.
- Tạo tải không ổn định cho dashboard khi người dùng mở bảng dữ liệu rộng.

InfluxDB 3 Core hiện giới hạn khoảng thời gian truy vấn xấp xỉ 72 giờ cho cả dữ liệu gần và dữ liệu lịch sử. Đây là giới hạn riêng của Core; Enterprise có khả năng phân tích lịch sử mở rộng. Kiểm tra edition và tài liệu release đang triển khai trước khi thiết kế báo cáo lịch sử dài ngày.

Nếu cần xử lý lịch sử dài hơn trong Core, chia thành các cửa sổ thời gian không chồng lấn, mỗi query nằm trong giới hạn được hỗ trợ, rồi hợp nhất kết quả ở ứng dụng. Cách chia batch không làm mất giới hạn sản phẩm và cần có checkpoint để tiếp tục khi một batch thất bại.

## 6. Kết hợp điều kiện và xử lý NULL

### 6.1. AND, OR và dấu ngoặc

AND yêu cầu mọi điều kiện phải đúng; OR chỉ cần một điều kiện đúng. Khi trộn chúng, dùng dấu ngoặc để thể hiện logic:

```sql
SELECT time, site, device, temperature_c, status
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '30 minutes'
    AND time < now()
    AND site = 'hcm'
    AND (
        temperature_c >= 30.0
        OR status = 'critical'
    )
```

Query này lấy dữ liệu site hcm trong 30 phút gần nhất khi nhiệt độ cao hoặc trạng thái là critical. Không có ngoặc, thứ tự ưu tiên AND/OR có thể khiến query lấy thêm hàng ngoài site hoặc ngoài time range dự kiến.

### 6.2. NULL không đồng nghĩa với 0 hoặc chuỗi rỗng

Trong SQL, một cột có thể không có giá trị ở một hàng. NULL có nghĩa là không có/không xác định giá trị; nó khác:

- Số 0: giá trị số hợp lệ.
- FALSE: trạng thái boolean hợp lệ.
- Chuỗi rỗng: giá trị chuỗi có độ dài bằng 0.

Tìm hàng thiếu field:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NULL
```

Chỉ lấy hàng có giá trị:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL
    AND temperature_c >= 0
```

Không viết temperature_c = NULL; dùng IS NULL hoặc IS NOT NULL. Các phép so sánh với NULL không cho kết quả TRUE như so sánh số/chuỗi thông thường.

### 6.3. Lưu ý kiểu dữ liệu khi lọc

Một field được ghi với kiểu số phải được so sánh bằng giá trị số:

```sql
temperature_c >= 30.0
```

Nếu field được thiết kế là chuỗi, so sánh với literal chuỗi:

```sql
status = 'warning'
```

Không cố chuyển chuỗi chứa số thành số trong mọi query nếu schema đang không nhất quán. Hãy sửa cách ghi ở nguồn hoặc dùng CAST có chủ đích sau khi xác minh dữ liệu. Schema-on-write giúp giữ kiểu cột rõ ràng; ghi cùng một field với các kiểu không tương thích có thể gây lỗi ghi hoặc tạo schema không như mong đợi.

## 7. Chọn cột và giới hạn kết quả

### 7.1. Chỉ trả những cột cần thiết

SELECT * tiện khi khám phá schema, nhưng thường không phù hợp với query production. Nên chỉ chọn:

```sql
SELECT time, site, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND site = 'hcm'
```

Việc chọn cột cụ thể giúp kết quả gọn, giảm dữ liệu truyền qua API và làm rõ hợp đồng giữa database với ứng dụng. Nếu dùng Grafana hoặc công cụ time-series, hãy đưa cột time vào kết quả để client có thể đặt điểm dữ liệu đúng thời điểm.

### 7.2. ORDER BY và LIMIT

Cho màn hình xem các điểm mới nhất:

```sql
SELECT time, device, temperature_c
FROM hvac_metrics
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
    AND site = 'hcm'
ORDER BY time DESC
LIMIT 200
```

ORDER BY time DESC đưa điểm mới nhất lên đầu; LIMIT 200 giới hạn tối đa 200 hàng. Khi cần xuất toàn bộ dữ liệu của một khoảng, không nên thêm LIMIT nhỏ rồi nghĩ rằng đã lấy đủ dữ liệu. Hãy dùng pagination/cửa sổ thời gian có checkpoint theo thiết kế ứng dụng.

### 7.3. Giới hạn time và LIMIT giải quyết hai vấn đề khác nhau

| Cơ chế | Giới hạn điều gì? | Có thay thế time bound không? |
|---|---|---|
| WHERE time ... | Phạm vi dữ liệu theo thời gian | Không cần thay thế; đây là điều kiện thời gian |
| WHERE tag/field ... | Những point phù hợp với dimension/giá trị | Không |
| LIMIT n | Số hàng tối đa trả về | Không |
| ORDER BY | Thứ tự hàng trong kết quả | Không |

Một query SELECT * FROM hvac_metrics LIMIT 100 vẫn không thể hiện phạm vi thời gian nghiệp vụ. Nó chỉ trả tối đa 100 hàng theo cách engine thực thi; không bảo đảm đó là 100 điểm gần nhất nếu không có ORDER BY time DESC.

## 8. Query parameter: truyền giá trị an toàn từ ứng dụng

### 8.1. Vì sao nên parameterize?

Nếu ứng dụng nhận site, ngưỡng nhiệt độ hoặc mốc thời gian từ người dùng, không nên nối chuỗi trực tiếp vào SQL:

```text
query = "SELECT ... WHERE site = '" + userInput + "'"
```

Khi dữ liệu đầu vào chứa dấu nháy hoặc cú pháp SQL, cách ghép chuỗi có thể làm thay đổi cấu trúc query và mở ra SQL injection.

InfluxDB 3 hỗ trợ named parameter với cú pháp $parameter. Parameter hóa giúp server xử lý giá trị đầu vào như dữ liệu, không phải mã SQL. Với SQL của InfluxDB 3, parameter chỉ được hỗ trợ trong biểu thức điều kiện WHERE.

### 8.2. Query có tham số

```sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM hvac_metrics
WHERE
    time >= $start_time
    AND time < $end_time
    AND site = $site
    AND temperature_c >= $min_temperature
```

Ứng dụng truyền các cặp tên/giá trị:

```json
{
  "start_time": "2026-12-07T00:00:00Z",
  "end_time": "2026-12-07T01:00:00Z",
  "site": "hcm",
  "min_temperature": 30.0
}
```

Timestamp được truyền dưới dạng chuỗi timestamp; tag là chuỗi; ngưỡng field là số thực. Kiểu của parameter phải phù hợp với kiểu cột được so sánh.

### 8.3. Gửi parameter qua HTTP API

InfluxDB 3 Core cung cấp endpoint POST /api/v3/query_sql. Body JSON gồm db, q và params:

```json
{
  "db": "telemetry",
  "q": "SELECT time, site, device, temperature_c FROM hvac_metrics WHERE time >= $start_time AND time < $end_time AND site = $site AND temperature_c >= $min_temperature",
  "params": {
    "start_time": "2026-12-07T00:00:00Z",
    "end_time": "2026-12-07T01:00:00Z",
    "site": "hcm",
    "min_temperature": 30.0
  }
}
```

Request cần authentication theo cấu hình server, thường dùng Bearer token. Không ghi token vào query text, file log hoặc ví dụ được commit. Nếu dùng client library, ưu tiên API query parameterized tương ứng thay vì tự dựng JSON hoặc nối chuỗi.

### 8.4. Những gì không thể parameterize

Parameter không thay thế được tên table, tên cột hoặc cú pháp SQL:

- Không dùng FROM $table để truyền tên table.
- Không dùng SELECT $column để truyền tên cột.
- Không dùng INTERVAL $hours để truyền duration.
- Không dùng parameter ở SELECT, GROUP BY hoặc function argument như avg($value).

Nếu ứng dụng cần chọn table/cột động, hãy dùng danh sách allowlist ở tầng ứng dụng để chọn identifier đã được cho phép; vẫn parameterize giá trị trong WHERE. Không đưa identifier tùy ý từ người dùng vào câu SQL.

## 9. Lab: lọc tag, field và thời gian trên dữ liệu cảm biến

**Điều kiện:** Có InfluxDB 3 Core và database lab chứa table home từ bộ dữ liệu cảm biến mẫu của InfluxData. Table này có tag room và fields như temp, hum, co. Nếu dùng table riêng, thay tên cột theo kết quả SHOW COLUMNS.

### 9.1. Khám phá schema

```sql
SHOW TABLES
```

```sql
SHOW COLUMNS FROM home
```

Xác định:

- time: timestamp.
- room: tag chuỗi, ví dụ Kitchen.
- temp: field nhiệt độ.
- hum: field độ ẩm.
- co: field nồng độ CO.

### 9.2. Lọc tag và khoảng thời gian

Lấy dữ liệu phòng bếp trong một giờ gần nhất:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND room = 'Kitchen'
ORDER BY time DESC
LIMIT 100
```

Kiểm tra chỉ còn dữ liệu có tag room bằng Kitchen và nằm trong cửa sổ thời gian đã chọn.

### 9.3. Thêm điều kiện field

Chỉ lấy điểm có nhiệt độ từ 22 °C trở lên:

```sql
SELECT time, room, temp, hum
FROM home
WHERE
    time >= now() - INTERVAL '1 hour'
    AND time < now()
    AND room = 'Kitchen'
    AND temp >= 22.0
ORDER BY time DESC
LIMIT 100
```

Thay AND temp >= 22.0 bằng:

```sql
AND (temp >= 22.0 OR hum >= 40.0)
```

để lấy điểm có nhiệt độ cao hoặc độ ẩm cao. Quan sát sự khác biệt về số hàng giữa AND và OR.

### 9.4. Thử khoảng thời gian tuyệt đối và hai batch liên tiếp

Batch thứ nhất:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= '2022-01-01T08:00:00Z'
    AND time < '2022-01-01T09:00:00Z'
    AND room = 'Kitchen'
```

Batch thứ hai:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= '2022-01-01T09:00:00Z'
    AND time < '2022-01-01T10:00:00Z'
    AND room = 'Kitchen'
```

Xác minh không có timestamp nào thuộc cả hai batch. Nếu dữ liệu mẫu không có điểm ở đúng ranh giới, vẫn có thể kiểm tra logic điều kiện trên các timestamp đã biết hoặc dùng dữ liệu lab có mốc thời gian được kiểm soát.

### 9.5. Thử query parameterized

Query:

```sql
SELECT time, room, temp
FROM home
WHERE
    time >= $start_time
    AND time < $end_time
    AND room = $room
    AND temp >= $min_temp
```

Parameters:

```json
{
  "start_time": "2022-01-01T08:00:00Z",
  "end_time": "2022-01-01T09:00:00Z",
  "room": "Kitchen",
  "min_temp": 22.0
}
```

Gửi qua POST /api/v3/query_sql với database, query và object params. Thay đổi room và min_temp trong object parameter mà không sửa cấu trúc SQL.

## 10. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tag filter không trả dữ liệu | Sai giá trị tag, chữ hoa/thường, khoảng trắng hoặc tag key không đúng | Kiểm tra SHOW COLUMNS, sample values và chính xác giá trị được ghi |
| Field filter báo lỗi kiểu dữ liệu | So sánh field số với chuỗi hoặc boolean sai kiểu | Kiểm tra schema và dùng literal cùng kiểu |
| Query trả quá nhiều hàng | Thiếu time bound hoặc time range quá rộng | Thêm time >= start AND time < end; chia batch nếu cần |
| Query không trả dữ liệu | Time range sai UTC/local, tag filter quá chặt hoặc field threshold không phù hợp | Kiểm tra từng predicate riêng rồi kết hợp lại |
| Kết quả có timestamp lặp giữa hai file export | Batch dùng <= end ở bước trước và >= start ở bước sau | Dùng khoảng nửa mở [start, end) |
| Query báo không có column | Sai tên field/tag hoặc table khác schema dự kiến | SHOW COLUMNS FROM table |
| So sánh NULL không hoạt động | Dùng = NULL hoặc != NULL | Dùng IS NULL/IS NOT NULL |
| Điều kiện OR lấy thừa dữ liệu | Thiếu ngoặc làm thay đổi thứ tự logic | Nhóm các điều kiện OR trong ngoặc |
| Query parameter báo thiếu giá trị | Placeholder không có cặp key/value tương ứng | Gửi đủ mọi parameter và đúng tên |
| Parameter không thay được table/column | Parameter chỉ hỗ trợ trong biểu thức WHERE | Dùng allowlist identifier ở ứng dụng, parameterize giá trị |
| Core từ chối khoảng lịch sử dài | Query vượt giới hạn thời gian của InfluxDB 3 Core | Chia batch trong giới hạn hoặc chọn edition hỗ trợ lịch sử dài hơn |

## 11. Bài tập củng cố

### Bài 1 — Phân biệt tag và field

Table machine_metrics có các cột time, plant, machine_id, rpm, vibration, running. Phân loại vai trò dự kiến và viết query lấy máy m-01 có rung động trên 5 mm/s trong 15 phút gần nhất.

**Đáp án gợi ý:** plant và machine_id là tag định danh; rpm, vibration, running là field; time là timestamp.

```sql
SELECT time, plant, machine_id, rpm, vibration
FROM machine_metrics
WHERE
    time >= now() - INTERVAL '15 minutes'
    AND time < now()
    AND machine_id = 'm-01'
    AND vibration > 5.0
```

### Bài 2 — Sửa điều kiện thời gian

Hai batch liên tiếp được viết:

```sql
-- Batch A
WHERE time >= '2022-01-01T08:00:00Z'
  AND time <= '2022-01-01T09:00:00Z'

-- Batch B
WHERE time >= '2022-01-01T09:00:00Z'
  AND time <= '2022-01-01T10:00:00Z'
```

Sửa để không lặp điểm ở mốc 11:00.

**Đáp án:**

```sql
-- Batch A
WHERE time >= '2022-01-01T08:00:00Z'
  AND time < '2022-01-01T09:00:00Z'

-- Batch B
WHERE time >= '2022-01-01T09:00:00Z'
  AND time < '2022-01-01T10:00:00Z'
```

### Bài 3 — Phân tích AND và OR

Query sau có lấy dữ liệu của site khác không?

```sql
WHERE site = 'hcm'
  AND temperature_c >= 30
  OR status = 'critical'
```

**Đáp án:** Có thể lấy cả hàng ở site khác nếu status = 'critical', vì AND được ưu tiên trước OR. Nếu yêu cầu site phải luôn là hcm, sửa thành site = 'hcm' AND (temperature_c >= 30 OR status = 'critical').

### Bài 4 — Xử lý NULL

Muốn tìm điểm không có độ ẩm, điều kiện nào đúng: humidity_pct = NULL, humidity_pct = 0 hay humidity_pct IS NULL?

**Đáp án:** humidity_pct IS NULL. Số 0 là giá trị đo; NULL biểu thị không có giá trị.

### Bài 5 — Query parameter

Ứng dụng cho phép người dùng chọn site, start_time, end_time và ngưỡng nhiệt độ. Những giá trị nào nên được parameterize? Có thể parameterize tên table không?

**Đáp án:** Parameterize site, hai timestamp và ngưỡng nhiệt độ trong WHERE. Không thể dùng parameter thay tên table/cột hoặc duration literal; identifier động phải chọn từ allowlist.

### Bài 6 — Truy vấn không giới hạn

Vì sao SELECT * FROM hvac_metrics LIMIT 100 không đủ để bảo đảm truy vấn an toàn cho dashboard?

**Đáp án:** LIMIT chỉ giới hạn số hàng trả về, không xác định khoảng thời gian được quét hoặc dữ liệu nghiệp vụ cần lấy. Cần time bound, tag/field filter phù hợp, ORDER BY nếu cần thứ tự và LIMIT như giới hạn kết quả bổ sung.

## 12. Checklist trước khi chạy query SQL

- [ ] Đã xác minh database, table và schema bằng SHOW TABLES/SHOW COLUMNS.
- [ ] Đã biết cột nào là tag, field và time; không phân loại chỉ dựa vào tên.
- [ ] Tag chuỗi dùng literal nháy đơn; field dùng literal đúng kiểu.
- [ ] Điều kiện AND/OR được nhóm bằng ngoặc theo logic mong muốn.
- [ ] Có cận thời gian bắt đầu và kết thúc rõ ràng.
- [ ] Dùng khoảng nửa mở [start, end) cho batch liên tiếp.
- [ ] Timestamp đầu vào được chuẩn hóa về UTC.
- [ ] Đã chọn cột cần trả về, có time nếu client cần vẽ time series.
- [ ] LIMIT và ORDER BY chỉ được dùng cho mục đích phù hợp, không thay thế time bound.
- [ ] Giá trị đầu vào từ người dùng được parameterize trong WHERE.
- [ ] Không dùng parameter cho tên table/cột hoặc duration; identifier động được kiểm soát bằng allowlist.
- [ ] Query nằm trong giới hạn thời gian và edition đang triển khai.

## 13. Ghi nhớ và tài liệu tham khảo

- Trong InfluxDB 3, measurement là table; time, tag và field đều xuất hiện thành cột SQL.
- Tag thường là metadata chuỗi để nhận diện nguồn/đối tượng; field chứa giá trị đo hoặc trạng thái và có thể là số, boolean hoặc chuỗi.
- WHERE có thể kết hợp điều kiện tag, field và time bằng AND/OR; dùng ngoặc khi trộn logic.
- Dùng time >= start AND time < end để tạo khoảng nửa mở, tránh trùng dữ liệu ở biên khi chia batch.
- Time không có giới hạn có thể mặc định quét từ epoch đến hiện tại; truy vấn lớn có thể chậm hoặc bị truncate. InfluxDB 3 Core có giới hạn query range xấp xỉ 72 giờ.
- Chỉ chọn các cột cần thiết; LIMIT giới hạn hàng trả về nhưng không thay thế time predicate.
- Dùng named parameters trong WHERE cho tag, field value và timestamp; không dùng parameter cho identifier hoặc duration.

Tài liệu chính thức:

1. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — SELECT/FROM/WHERE, tag/field filters, time boundaries và truy vấn không có time bound.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/sql/where/) — điều kiện lọc field, tag, time và toán tử logic.
3. [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/) — database, table, tag/field column types, time precision và tag schema.
4. [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/) — SHOW TABLES, SHOW COLUMNS và information_schema.columns.
5. [InfluxDB 3 Core — Use parameterized queries with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/) — named parameters, kiểu parameter, time parameters, HTTP API và giới hạn vị trí parameter.
6. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — CLI, query time range và giới hạn khoảng 72 giờ của Core.
