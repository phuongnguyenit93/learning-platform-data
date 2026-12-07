# Định danh, dấu nháy, tag, field và biểu thức lọc

> **Chương:** InfluxQL  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Đọc và viết biểu thức InfluxQL đúng ngữ nghĩa: phân biệt identifier với literal, dùng dấu nháy đơn/kép đúng chỗ, chọn tag và field, lọc theo kiểu dữ liệu, thời gian và biểu thức chính quy. Ví dụ tập trung vào InfluxDB 1.x/2.x và chỉ rõ các điểm cần kiểm tra khi dùng InfluxDB 3 Core.

## 1. Vì sao một dấu nháy sai có thể làm truy vấn rỗng?

Một hệ thống nhà máy lưu dữ liệu trong measurement `sensor_readings`. Mỗi điểm có tag `site` và `device_id`, field `temperature_c` và `state`, cùng timestamp. Người vận hành muốn tìm máy bơm ở nhà máy A có nhiệt độ từ 38 °C trở lên trong một giờ gần nhất.

Truy vấn đúng phải nói rõ **cột nào là identifier** và **giá trị nào là dữ liệu**:

```sql
SELECT "temperature_c", "state", "site"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND "temperature_c" >= 38.0
  AND "state" = 'running'
  AND time >= now() - 1h
  AND time < now()
```

Trong truy vấn này:

- `"temperature_c"`, `"state"`, `"site"`, `"sensor_readings"` và `"device_id"` là **identifier**: tên field, tag, measurement.
- `'plant-a'`, `'pump-07'` và `'running'` là **string literal**: giá trị đem so sánh.
- `38.0` là **numeric literal**: ngưỡng của field số.
- `time` là cột thời gian đặc biệt; `now() - 1h` và `now()` xác định cửa sổ truy vấn.

Lỗi thường gặp là dùng `"plant-a"` thay cho `'plant-a'`. Khi đó InfluxQL có thể hiểu `plant-a` là **tên cột** để so sánh, không phải giá trị tag. Một số truy vấn vẫn chạy nhưng trả về rỗng, khiến người dùng nghi ngờ dữ liệu ghi sai.

Sau bài, người học có thể:

1. Nhận diện identifier và literal trong `SELECT`, `FROM`, `WHERE`.
2. Quote measurement, tag key, field key và giá trị chuỗi theo đúng cú pháp.
3. Viết điều kiện cho tag string, field string, số, boolean và timestamp.
4. Kết hợp `AND`/`OR`, khoảng thời gian và regex mà không vô tình mở rộng tập kết quả.
5. Kiểm tra truy vấn sai kiểu, sai quote, sai tên cột hoặc sai time range.

## 2. Mô hình đọc truy vấn: tên cột khác giá trị cột

InfluxQL là ngôn ngữ truy vấn dạng SQL được thiết kế cho dữ liệu chuỗi thời gian. Câu lệnh đọc cơ bản:

```sql
SELECT <field_expression>[, <tag_expression>...]
FROM <measurement_expression>
WHERE <conditional_expression>
```

Trong một measurement, InfluxQL làm việc với các thành phần:

| Thành phần | Ý nghĩa trong truy vấn | Ví dụ |
| --- | --- | --- |
| Measurement | Tập dữ liệu được truy vấn; tương đương table trong cách gọi của InfluxDB 3 | `sensor_readings` |
| Tag key | Tên thuộc tính dạng chuỗi dùng làm metadata/nhãn | `site`, `device_id` |
| Tag value | Giá trị chuỗi của tag | `'plant-a'`, `'pump-07'` |
| Field key | Tên đại lượng hoặc thuộc tính đo | `temperature_c`, `state` |
| Field value | Giá trị có kiểu: float, integer, unsigned integer, boolean hoặc string | `38.4`, `true`, `'running'` |
| Timestamp | Thời điểm của điểm dữ liệu; InfluxQL truy cập qua cột `time` | `'2026-12-07T08:00:00Z'` |

`time` là tên cột thời gian đặc biệt. Không dùng `time` làm tag key hoặc field key; InfluxDB từ chối ghi các điểm có tag/field mang tên này. Trong `WHERE`, có thể dùng `time` trực tiếp để giới hạn thời gian.

**Identifier** trả lời câu hỏi “đọc cột/measurement nào?”. **Literal** trả lời “so sánh với giá trị nào?”. Dấu nháy là một phần của cú pháp để phân biệt hai loại này, không phải cách trang trí chuỗi.

Một điểm dữ liệu minh họa:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4,state="running" 1796630400000000000
```

Khi truy vấn:

- `site` và `device_id` là tag keys; giá trị của chúng luôn là chuỗi.
- `temperature_c` là field key có giá trị số.
- `state` là field key có giá trị chuỗi.
- `time` là timestamp của điểm, không phải tag hay field.

Quy tắc ghi line protocol được định nghĩa ở một tầng khác; ở đây chỉ cần hiểu **InfluxQL đọc tên đã được lưu**. Dấu escape của line protocol không được chép nguyên sang câu truy vấn. Nếu tên được lưu là `device-id`, InfluxQL quote identifier bằng `"device-id"`.

## 3. Identifier và literal: dùng dấu nháy đúng vai trò

### 3.1. Dấu nháy kép cho identifier

Dùng dấu nháy kép `"..."` để quote identifier, đặc biệt khi tên:

- Chứa ký tự ngoài chữ ASCII, chữ số và dấu gạch dưới, ví dụ `"level description"`, `"temp-c"`.
- Bắt đầu bằng chữ số, ví dụ `"1h"`.
- Có phân biệt chữ hoa/chữ thường, ví dụ `"pH"`.
- Trùng với từ khóa InfluxQL, ví dụ `"group"` hoặc `"select"`.

Ví dụ:

```sql
SELECT "level description", "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
```

Tên đơn giản như `cpu` hoặc `temperature_c` có thể không cần dấu nháy trong nhiều trường hợp, nhưng **quote identifier nhất quán** giúp giảm lỗi khi schema thay đổi hoặc tên trùng keyword.

Identifier có thể chứa Unicode và dấu nháy kép được escape theo quy tắc identifier của InfluxQL; không dùng dấu nháy đơn để quote tên cột. Ví dụ một identifier có dấu nháy kép bên trong phải escape ký tự `"` theo cú pháp `\"`.

### 3.2. Dấu nháy đơn cho string literal và timestamp literal

Dùng dấu nháy đơn `'...'` cho:

- Giá trị tag: `"site" = 'plant-a'`.
- Giá trị field kiểu string: `"state" = 'running'`.
- Timestamp dạng chuỗi RFC3339 hoặc ngày/giờ: `time >= '2026-12-07T08:00:00Z'`.

Không đặt dấu nháy quanh giá trị số hoặc boolean:

```sql
WHERE "temperature_c" >= 38.0
  AND "online" = true
```

Nếu một string literal có dấu nháy đơn trong nội dung, escape dấu đó theo cú pháp chuỗi InfluxQL. Ví dụ tên trạng thái nguồn là `operator's mode`:

```sql
WHERE "state" = 'operator\'s mode'
```

### 3.3. Cùng một dấu nháy nhưng ngữ nghĩa khác nhau

| Cú pháp | InfluxQL hiểu là | Đúng/sai trong điều kiện |
| --- | --- | --- |
| `"location"` | Identifier có tên `location` | Đúng khi chỉ tên tag/field |
| `'santa_monica'` | String literal | Đúng khi so sánh giá trị tag/string field |
| `"santa_monica"` | Identifier có tên `santa_monica` | Không phải giá trị tag |
| `38.4` | Numeric literal | Đúng khi so sánh field số |
| `'38.4'` | String literal | Sai kiểu nếu field thực là float |
| `true` | Boolean literal | Đúng khi so sánh field boolean |
| `'true'` | String literal | Không tương đương boolean `true` |
| `'2026-12-07T08:00:00Z'` | Timestamp literal | Đúng khi lọc cột `time` |
| `"2026-12-07T08:00:00Z"` | Identifier | Không phải timestamp literal |

Một lỗi đặc biệt nguy hiểm là `"location" = "London"`. Vế trái là identifier `location`; vế phải cũng là identifier `London`. Muốn so sánh giá trị chuỗi London, phải viết `"location" = 'London'`. Lỗi này có thể tạo truy vấn không có kết quả mà không nhất thiết báo cú pháp sai.

### 3.4. Quote tên measurement và tên đầy đủ

Trong InfluxDB 1.x, measurement có thể được chỉ định cùng database và retention policy:

```sql
SELECT "water_level"
FROM "NOAA_water_database"."autogen"."h2o_feet"
WHERE "location" = 'santa_monica'
```

Mỗi thành phần tên được quote riêng. Không bọc toàn bộ chuỗi `"database.rp.measurement"` nếu ý định là chỉ định ba thành phần phân cấp.

Nếu truy vấn trong database mặc định của session/API, có thể chỉ ghi:

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
```

Ở InfluxDB 2.x, InfluxQL được cung cấp qua lớp tương thích API v1; bucket và organization được ánh xạ qua cấu hình/request tương ứng. InfluxDB 3 Core dùng database và table; không áp dụng nguyên mô hình retention policy của InfluxDB 1.x cho cấu trúc dữ liệu 3 Core.

## 4. Tag và field trong `SELECT` và `WHERE`

### 4.1. Chọn field và tag

`SELECT` cần ít nhất một field expression. Có thể thêm tag expression để đưa nhãn vào kết quả:

```sql
SELECT "temperature_c", "site", "device_id"
FROM "sensor_readings"
```

Ở đây `temperature_c` là field; `site` và `device_id` là tag. Dùng `SELECT *` để xem tất cả field và tag:

```sql
SELECT *
FROM "sensor_readings"
WHERE time >= now() - 15m
```

Khi chỉ cần một số cột, chọn rõ field/tag cần dùng thay vì `*` để kết quả dễ đọc và giảm dữ liệu trả về. InfluxQL không dùng `GROUP BY` để nhóm theo field; `GROUP BY` làm việc với tag và khoảng thời gian.

### 4.2. Tag luôn là chuỗi

Tag values luôn có kiểu chuỗi, kể cả khi nhìn giống số hoặc boolean. Ví dụ:

```text
device_metrics,site=plant-a,device_id=pump-07 rack_number=7i,online=true
```

Trong dữ liệu trên:

- `site` có giá trị tag `'plant-a'`.
- `device_id` có giá trị tag `'pump-07'`.
- `rack_number` là field integer `7`.
- `online` là field boolean `true`.

Điều kiện tag dùng string literal:

```sql
WHERE "rack_number" = '7'
```

không tương đương với field integer:

```sql
WHERE "rack_number" = 7
```

Nếu `rack_number` là **tag key**, dùng `'7'`; nếu là **field key kiểu integer**, dùng `7`. Không suy luận kiểu chỉ từ tên cột hoặc cách hiển thị trong dashboard.

### 4.3. Field có kiểu dữ liệu

Field có thể là float, integer, unsigned integer (tùy engine), boolean hoặc string. Giá trị literal trong `WHERE` phải khớp với kiểu field; cách biểu diễn unsigned integer cần kiểm tra theo engine/phiên bản:

| Field type | Literal so sánh | Ví dụ |
| --- | --- | --- |
| Float | Số thập phân | `"temperature_c" >= 38.0` |
| Integer | Số nguyên | `"packet_count" > 100` |
| Boolean | `true` / `false` | `"online" = true` |
| String | Chuỗi trong dấu nháy đơn | `"state" = 'running'` |

Không viết `"temperature_c" = '38.0'` nếu field là float; đó là so sánh với string. Tương tự, `"online" = 'true'` không phải boolean comparison. Nếu truy vấn không có kết quả, kiểm tra kiểu field đã ghi và dữ liệu thực tế trước khi đổi điều kiện.

### 4.4. Trùng tên tag key và field key

Trong InfluxDB, cùng một tên có thể vô tình xuất hiện ở vai trò tag và field trong schema cũ hoặc dữ liệu từ nhiều nguồn. Khi đó câu truy vấn trở nên khó hiểu vì identifier có thể chỉ đến một trong hai loại.

Trong InfluxDB 1.x/2.x, `SELECT` hỗ trợ cú pháp `::tag` và `::field` để chỉ rõ loại identifier ở một số biểu thức:

```sql
SELECT "status"::tag, "status"::field
FROM "device_metrics"
```

Chỉ dùng cú pháp này khi phiên bản/engine đang chạy hỗ trợ. Với schema mới, cách đơn giản hơn là đặt tên khác nhau, ví dụ tag `device_state` và field `status_message`. Tránh tạo cùng key cho hai vai trò nếu không có lý do tương thích rõ ràng.

## 5. Viết biểu thức lọc `WHERE`

`WHERE` nhận một hoặc nhiều điều kiện so sánh. Mỗi điều kiện trả về đúng hoặc sai; `AND` và `OR` kết hợp chúng.

### 5.1. Toán tử so sánh

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `=` | Bằng | `"site" = 'plant-a'` |
| `<>` | Khác | `"state" <> 'stopped'` |
| `!=` | Khác, tương đương `<>` | `"state" != 'stopped'` |
| `>` | Lớn hơn (field số hoặc time) | `"temperature_c" > 40.0` |
| `>=` | Lớn hơn hoặc bằng | `"temperature_c" >= 38.0` |
| `<` | Nhỏ hơn | `"pressure_bar" < 2.0` |
| `<=` | Nhỏ hơn hoặc bằng | `time <= now()` |
| `=~` | Khớp biểu thức chính quy trên chuỗi | `"device_id" =~ /^pump-/` |
| `!~` | Không khớp biểu thức chính quy trên chuỗi | `"site" !~ /-test$/` |

Điều kiện số `>`/`<` áp dụng cho numeric field và timestamp; không dùng để sắp thứ tự các tag string. Regex chỉ áp dụng cho giá trị chuỗi. Để lọc tag chính xác, ưu tiên `=` hoặc `!=`.

### 5.2. Kết hợp `AND`, `OR` và dấu ngoặc

`AND` yêu cầu mọi điều kiện đều đúng; `OR` chỉ cần một điều kiện đúng. Khi kết hợp hai loại, **dùng dấu ngoặc để thể hiện ý định**, không dựa vào trí nhớ về precedence:

```sql
SELECT "temperature_c", "state", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND ("state" = 'warning' OR "state" = 'critical')
  AND time >= now() - 1h
  AND time < now()
```

Điều kiện trên chọn các điểm thuộc plant A, có state là warning **hoặc** critical, trong một giờ gần nhất. Nếu bỏ ngoặc:

```sql
WHERE "site" = 'plant-a'
  AND "state" = 'warning'
  OR "state" = 'critical'
```

thì ý nghĩa có thể khác: nhánh `OR` không còn được giới hạn cùng điều kiện site/time như người viết mong đợi. Hãy nhóm các điều kiện theo logic nghiệp vụ và đặt ngoặc tường minh.

### 5.3. Kết hợp tag và field trong cùng biểu thức

Một truy vấn thực tế thường dùng tag để xác định thiết bị/địa điểm và field để lọc giá trị đo:

```sql
SELECT "temperature_c", "pressure_bar", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "device_id" = 'pump-07'
  AND "temperature_c" >= 38.0
  AND "pressure_bar" < 2.5
  AND time >= now() - 30m
  AND time < now()
```

Đọc điều kiện từ trái sang phải:

1. `site` và `device_id` thu hẹp theo nhãn thiết bị.
2. `temperature_c` và `pressure_bar` lọc theo số đo.
3. `time` giới hạn thời gian.

Thứ tự viết điều kiện không làm thay đổi ý nghĩa logic, nhưng cách nhóm rõ ràng giúp người đọc kiểm tra nhanh từng lớp lọc.

## 6. Lọc theo thời gian

Timestamp của InfluxQL được truy cập bằng identifier đặc biệt `time`. Nên giới hạn time range trong hầu hết truy vấn để chỉ đọc khoảng dữ liệu cần thiết.

### 6.1. Dùng RFC3339 timestamp

```sql
SELECT "water_level"
FROM "h2o_feet"
WHERE time >= '2015-08-18T00:00:00Z'
  AND time < '2015-08-19T00:00:00Z'
```

Timestamp dạng chuỗi phải dùng dấu nháy đơn. Dấu `Z` chỉ UTC; nếu dùng offset khác, ghi rõ offset để tránh hiểu sai múi giờ.

### 6.2. Dùng Unix timestamp hoặc thời gian tương đối

InfluxQL hỗ trợ số nguyên Unix timestamp theo nanosecond và biểu thức thời gian:

```sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time >= 1796630400000000000
  AND time < 1796634000000000000
```

Hoặc:

```sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time >= now() - 1h
  AND time < now()
```

Duration literal gồm số và đơn vị liền nhau, ví dụ `10s`, `5m`, `1h`, `7d`. Không thêm khoảng trắng giữa số và đơn vị. Nếu dùng epoch integer, nhớ rằng InfluxQL diễn giải số nguyên timestamp theo nanosecond; nhầm giây với nanosecond có thể đưa time range ra xa dữ liệu thật.

### 6.3. Dùng khoảng nửa mở `[start, end)`

Mẫu `time >= start AND time < end` thường dễ ghép các cửa sổ liên tiếp:

```sql
-- Ca sáng
WHERE time >= '2026-12-07T06:00:00Z'
  AND time <  '2026-12-07T14:00:00Z'

-- Ca chiều bắt đầu đúng lúc ca sáng kết thúc
WHERE time >= '2026-12-07T14:00:00Z'
  AND time <  '2026-12-07T22:00:00Z'
```

Điểm ở ranh giới 14:00 chỉ thuộc cửa sổ thứ hai; không bị đếm hai lần. Đây là cách viết hữu ích khi đối soát theo giờ, ca trực hoặc ngày.

### 6.4. Không dùng `OR` để truy vấn hai khoảng thời gian rời nhau

InfluxQL không hỗ trợ ghép hai time range rời bằng `OR` trong cùng `WHERE`:

```sql
-- Không hỗ trợ để lấy hai khoảng rời nhau
WHERE
  (time >= '2026-12-07T06:00:00Z' AND time < '2026-12-07T07:00:00Z')
  OR
  (time >= '2026-12-07T18:00:00Z' AND time < '2026-12-07T19:00:00Z')
```

Thay vào đó, gửi **hai truy vấn riêng** và hợp nhất kết quả ở client, hoặc dùng ngôn ngữ truy vấn khác có hỗ trợ kiểu truy vấn cần thiết. Vẫn có thể dùng `OR` để ghép điều kiện tag/field trong cùng một time range.

## 7. Biểu thức chính quy cho tag và field kiểu chuỗi

InfluxQL hỗ trợ regex literal đặt giữa hai dấu gạch chéo `/.../`. Dùng:

- `=~` để chọn giá trị chuỗi khớp regex.
- `!~` để chọn giá trị chuỗi không khớp regex.

Ví dụ lọc các thiết bị có mã bắt đầu bằng `pump-`:

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "device_id" =~ /^pump-/
  AND time >= now() - 1h
```

Hoặc chỉ chọn thiết bị pump-01 tới pump-04:

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "device_id" =~ /^pump-0[1-4]$/
  AND time >= now() - 1h
```

### 7.1. Neo đầu/cuối chuỗi để tránh khớp rộng

Regex `/pump/` có thể khớp mọi giá trị chứa chuỗi `pump`, chẳng hạn `pump-01`, `backup-pump` hoặc `pump-room`. Nếu muốn mã bắt đầu bằng pump, dùng `/^pump/`; nếu muốn chính xác toàn bộ dạng pump-hai chữ số, dùng `/^pump-[0-9]{2}$/`.

Ví dụ loại trừ các site thử nghiệm:

```sql
SELECT "temperature_c", "site"
FROM "sensor_readings"
WHERE "site" !~ /-test$/
  AND time >= now() - 30m
```

InfluxQL dùng cú pháp regular expression của Go. Các regex được áp dụng cho giá trị dạng chuỗi; không dùng regex để lọc numeric field như `temperature_c` hoặc boolean field như `online`.

### 7.2. Regex trong `SELECT` và `FROM`

Trong InfluxQL, regex còn có thể chọn nhóm field/tag key trong `SELECT` hoặc measurement trong `FROM`:

```sql
SELECT /temperature_.*/
FROM /sensor_.*/
WHERE time >= now() - 15m
```

Khi dùng regex ở `SELECT`, ít nhất một field key phải khớp để truy vấn trả về kết quả; regex ở đây có thể chọn cả field và tag key phù hợp. Tính năng regex trong `SELECT`/`FROM` và các metaquery có thể khác theo engine; kiểm tra bảng hỗ trợ của phiên bản đang chạy trước khi dùng trong dashboard quan trọng.

### 7.3. Regex có chi phí cao hơn so sánh chính xác

Regex linh hoạt nhưng thường tốn công xử lý hơn phép so sánh bằng. Nếu đã biết chính xác thiết bị hoặc site, ưu tiên:

```sql
WHERE "device_id" = 'pump-07'
```

thay vì:

```sql
WHERE "device_id" =~ /^pump-07$/
```

Dùng regex khi thật sự cần khớp theo mẫu, và giới hạn time range. Với nhiều mẫu regex phức tạp hoặc dữ liệu lớn, kiểm tra latency thực tế trước khi đưa vào dashboard refresh liên tục.

## 8. Các truy vấn mẫu từ cảm biến tới sự kiện

Các ví dụ dưới đây giả định measurement `sensor_readings` có tag `site`, `device_id` và field `temperature_c`, `pressure_bar`, `state`, `online`. Thay tên và giá trị theo schema thật.

### 8.1. Chọn các field và tag cần xem

```sql
SELECT "temperature_c", "pressure_bar", "site", "device_id"
FROM "sensor_readings"
WHERE time >= now() - 15m
  AND time < now()
ORDER BY time DESC
LIMIT 100
```

Truy vấn lấy hai field số và hai tag, chỉ trong 15 phút gần nhất, sắp xếp điểm mới trước và giới hạn 100 hàng.

### 8.2. Lọc ngưỡng nhiệt độ của một site

```sql
SELECT "temperature_c", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND "temperature_c" >= 38.0
  AND time >= now() - 1h
  AND time < now()
ORDER BY time DESC
```

Tag `site` thu hẹp địa điểm; field `temperature_c` áp ngưỡng số. Nếu `temperature_c` được lưu thành string, điều kiện numeric không phù hợp; cần sửa kiểu ghi hoặc truy vấn theo kiểu dữ liệu thực.

### 8.3. Tìm thiết bị offline hoặc báo trạng thái bất thường

```sql
SELECT "online", "state", "device_id"
FROM "sensor_readings"
WHERE "site" = 'plant-a'
  AND ("online" = false OR "state" = 'fault')
  AND time >= now() - 30m
  AND time < now()
ORDER BY time DESC
```

`online` là boolean field nên so sánh bằng `false` không có dấu nháy. `state` là string field nên dùng `'fault'`. Nếu `state` thực tế là tag thì vẫn dùng string literal, nhưng cần xác nhận vai trò của cột trước khi diễn giải kết quả.

### 8.4. Tìm sự kiện theo loại và mức độ

Giả sử measurement `machine_events` có tag `site`, `machine_id` và field string `event_type`, `severity` cùng field boolean `acknowledged`:

```sql
SELECT "event_type", "severity", "acknowledged", "machine_id"
FROM "machine_events"
WHERE "site" = 'plant-a'
  AND ("severity" = 'critical' OR "severity" = 'high')
  AND "acknowledged" = false
  AND time >= now() - 24h
  AND time < now()
ORDER BY time DESC
LIMIT 500
```

Ở đây `severity` và `event_type` là string field, `acknowledged` là boolean field, `machine_id` là tag. Điều kiện được nhóm rõ để chỉ lấy event chưa xác nhận và có severity high/critical.

### 8.5. Đọc dữ liệu NOAA mẫu để luyện quote

Bộ dữ liệu ví dụ `h2o_feet` có field `water_level` và tag `location`. Truy vấn chọn mực nước lớn hơn 5 feet tại Santa Monica:

```sql
SELECT "water_level", "location", "level description"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND "water_level" > 5.0
  AND time >= '2015-08-18T00:00:00Z'
  AND time < '2015-08-19T00:00:00Z'
```

`level description` có khoảng trắng nên phải quote identifier bằng dấu nháy kép. `santa_monica` là giá trị tag nên phải quote bằng dấu nháy đơn. Đây là ví dụ tốt để tự kiểm tra hai vai trò quote trong cùng một câu truy vấn.

## 9. Lỗi phổ biến và cách sửa

| Câu truy vấn sai hoặc dấu hiệu | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `WHERE "site" = "plant-a"` trả rỗng | `"plant-a"` bị hiểu là identifier | Viết `WHERE "site" = 'plant-a'` |
| `WHERE "temperature_c" = '38.4'` trả rỗng | Field là float nhưng literal là string | Viết `WHERE "temperature_c" = 38.4` |
| `WHERE "online" = 'false'` không khớp | `'false'` là string, không phải boolean | Viết `WHERE "online" = false` |
| `WHERE site = plant-a` lỗi hoặc rỗng | Giá trị tag không được quote; dấu gạch ngang có thể bị phân tích như toán tử | Viết `WHERE "site" = 'plant-a'` |
| `SELECT 'temperature_c' FROM 'sensor_readings'` không chọn cột/measurement | Dùng string literal thay identifier | Viết `SELECT "temperature_c" FROM "sensor_readings"` |
| `SELECT level description` lỗi cú pháp | Identifier có khoảng trắng chưa quote | Viết `SELECT "level description"` |
| `WHERE time > "2026-12-07T08:00:00Z"` không hợp lệ | Timestamp literal dùng dấu nháy đơn | Viết `WHERE time > '2026-12-07T08:00:00Z'` |
| Regex không khớp dữ liệu mong đợi | Chưa neo regex hoặc pattern không khớp toàn chuỗi | Dùng `^`/`$` phù hợp và thử với giá trị mẫu |
| Truy vấn quá nhiều dữ liệu | Thiếu time range hoặc dùng `SELECT *` không cần thiết | Giới hạn `time`, chọn field/tag cần dùng |
| Truy vấn theo hai ca rời cho kết quả rỗng | InfluxQL không hỗ trợ nhiều time range bằng `OR` | Gửi hai truy vấn riêng và hợp nhất ở client |

### 9.1. Trình tự debug một truy vấn rỗng

1. **Xác nhận database/measurement:** đang query đúng database, bucket/retention policy và measurement/table chưa?
2. **Kiểm tra tên identifier:** field/tag/measurement có viết đúng hoa thường, dấu gạch dưới, dấu cách và dấu câu không?
3. **Kiểm tra quote:** identifier dùng dấu nháy kép; string/time literal dùng dấu nháy đơn.
4. **Kiểm tra kiểu dữ liệu:** tag string, field string, số và boolean có literal tương ứng không?
5. **Nới time range có kiểm soát:** thử một khoảng rộng hơn hoặc chọn một ngày có dữ liệu đã biết; không bỏ hẳn time filter trên production.
6. **Bỏ bớt điều kiện:** giữ một điều kiện mỗi lần để tìm predicate loại hết kết quả.
7. **Kiểm tra regex:** thay regex bằng exact match để xác định vấn đề nằm ở pattern hay dữ liệu.
8. **Kiểm tra phiên bản/feature support:** nhất là khi cùng truy vấn chạy ở InfluxDB 1.x/2.x nhưng không chạy ở InfluxDB 3 Core.

## 10. Thực hành: từ truy vấn đơn giản tới biểu thức kết hợp

Lab dùng InfluxDB 1.x/2.x có InfluxQL tương thích và measurement mẫu `h2o_feet` hoặc một measurement test có schema tương tự. Không ghi dữ liệu mới; chỉ chạy truy vấn đọc.

### Bước 1 — Chọn toàn bộ dữ liệu gần đây

```sql
SELECT *
FROM "h2o_feet"
WHERE time >= now() - 1h
  AND time < now()
LIMIT 20
```

Quan sát tên cột trong kết quả và phân biệt tag với field. `SELECT *` hữu ích để khám phá ban đầu; không nên giữ trong truy vấn dashboard production nếu chỉ cần vài cột.

### Bước 2 — Chọn field, tag và lọc string

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND time >= now() - 24h
  AND time < now()
```

Thử đổi `'santa_monica'` thành `"santa_monica"` và quan sát khác biệt. Ghi lại vì sao dấu nháy kép không phải string literal.

### Bước 3 — Thêm điều kiện numeric

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" = 'santa_monica'
  AND "water_level" > 5.0
  AND time >= now() - 24h
  AND time < now()
```

So sánh kết quả khi dùng `'5.0'` thay cho `5.0`. Nếu field là float, chỉ literal số mới đúng kiểu.

### Bước 4 — Thử regex cho tag value

```sql
SELECT "water_level", "location"
FROM "h2o_feet"
WHERE "location" =~ /^santa/
  AND time >= now() - 24h
  AND time < now()
```

Sau đó đổi regex thành `/^santa_monica$/` để giới hạn đúng toàn bộ giá trị tag. So sánh với exact match `= 'santa_monica'` về độ rõ và hiệu năng.

### Bước 5 — Tự tạo ma trận thử nghiệm

| Thử nghiệm | Thay đổi | Kết quả cần giải thích |
| --- | --- | --- |
| Identifier quote | Bỏ dấu nháy kép ở `"level description"` | Vì sao identifier có khoảng trắng cần quote? |
| Literal quote | Đổi `'santa_monica'` thành `"santa_monica"` | Vì sao vế phải không còn là string literal? |
| Field type | Đổi `5.0` thành `'5.0'` | Vì sao numeric field không so sánh với string? |
| Boolean | Dùng `false` và `'false'` | Khác nhau về kiểu literal ra sao? |
| Time | Dùng dấu nháy đơn và kép cho RFC3339 | Dấu nào là timestamp literal? |
| Regex | So sánh `/^santa/` với `/^santa_monica$/` | Regex nào khớp rộng hơn? |
| Time range | Bỏ một điều kiện time | Vì sao phạm vi kết quả thay đổi? |

## 11. Khác biệt theo thế hệ InfluxDB và lưu ý hiệu năng

### 11.1. InfluxDB 1.x

InfluxDB 1.x dùng mô hình database, retention policy và measurement. InfluxQL là ngôn ngữ truy vấn chính. Identifier, dấu nháy, tag/field và `WHERE` theo các quy tắc trình bày ở trên. Khi query measurement ngoài database/retention policy mặc định, có thể viết đầy đủ:

```sql
SELECT "water_level"
FROM "NOAA_water_database"."autogen"."h2o_feet"
WHERE "location" = 'santa_monica'
```

### 11.2. InfluxDB 2.x

InfluxDB OSS 2.x dùng bucket và organization, đồng thời hỗ trợ Flux làm ngôn ngữ truy vấn chính trong nhiều workflow. InfluxQL vẫn có thể dùng qua **API tương thích v1** cho ứng dụng cũ; query được ánh xạ theo bucket/DB và retention policy tương ứng. Vì vậy cùng một câu InfluxQL có thể cần thông tin bucket/organization ở request/session.

Nếu một dashboard hoặc client chạy InfluxQL qua compatibility API, vẫn phải phân biệt identifier/literal và kiểu tag/field như trên. Đừng nhầm rằng InfluxQL là cú pháp Flux; hai ngôn ngữ có cách truy cập cột và biểu thức lọc khác nhau.

### 11.3. InfluxDB 3 Core

InfluxDB 3 Core hỗ trợ cả SQL và InfluxQL. InfluxQL được thiết kế lại để làm việc với storage engine 3; quá trình triển khai tính năng vẫn đang tiếp diễn. Mô hình dữ liệu cũng thay đổi: database/retention policy kiểu v1 được gộp thành database entity, còn measurement tương đương table. Do đó:

- Cú pháp quote identifier và literal vẫn phải được viết đúng.
- Một số metaquery hoặc clause cũ có thể chưa được hỗ trợ.
- Không mặc định mọi câu InfluxQL của v1/2 chạy giống hệt trên mọi release Core.
- Kiểm tra [InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) trước khi phụ thuộc vào một clause, function hoặc metaquery trong ứng dụng.

### 11.4. Thói quen giúp truy vấn rõ và hiệu quả

- **Giới hạn thời gian:** dùng `time >= start AND time < end` thay vì truy vấn toàn bộ lịch sử.
- **Ưu tiên exact match:** `"site" = 'plant-a'` dễ hiểu và thường hiệu quả hơn regex khi đã biết giá trị.
- **Chỉ chọn cột cần thiết:** thay `SELECT *` bằng danh sách field/tag rõ ràng trong dashboard và ứng dụng.
- **Quote identifier nhất quán:** giảm nhầm lẫn với keyword, dấu cách, dấu gạch ngang và chữ hoa/thường.
- **Dùng đúng kiểu literal:** tag/string field dùng chuỗi; field số dùng số; boolean dùng `true`/`false`.
- **Dùng ngoặc cho OR:** thể hiện logic rõ ràng và tránh predicate bị áp dụng sai phạm vi.
- **Đo trên engine thực tế:** InfluxDB 1.x/2.x TSM và InfluxDB 3 Core có khác biệt về query engine và mức hỗ trợ; benchmark truy vấn quan trọng trên đúng phiên bản.

### 11.5. Kiểm tra schema khi chưa rõ tag hay field

Trên InfluxDB 1.x/2.x, có thể dùng metaquery để xem các key:

```sql
SHOW TAG KEYS FROM "sensor_readings"
SHOW FIELD KEYS FROM "sensor_readings"
```

Nếu một tên không nằm trong danh sách tag keys, đừng mặc định nó là tag; kiểm tra field keys và dữ liệu thực tế. Trên InfluxDB 3 Core, mức hỗ trợ metaquery đang được triển khai; kiểm tra feature support của release hiện tại trước khi dùng các lệnh `SHOW` này trong runbook.

## 12. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 3 Core — InfluxQL quotation](https://docs.influxdata.com/influxdb3/core/reference/influxql/quoting/): phân biệt dấu nháy đơn cho string/timestamp literal và dấu nháy kép cho identifier.
2. [InfluxDB 3 Core — WHERE clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/where/): toán tử, kiểu dữ liệu, time range, regex và giới hạn nhiều khoảng thời gian.
3. [InfluxDB 3 Core — SELECT statement](https://docs.influxdata.com/influxdb3/core/reference/influxql/select/): chọn field/tag và measurement expression.
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/): trạng thái hỗ trợ clause, function và metaquery theo phiên bản.
5. [InfluxDB 3 Core — InfluxQL reference](https://docs.influxdata.com/influxdb3/core/reference/influxql/): mô hình identifier, literal và cú pháp ngôn ngữ.
6. [InfluxDB OSS 2.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v2/reference/syntax/influxql/spec/): quy tắc identifier, keyword, literal, regex và cú pháp 2.x.
7. [InfluxDB OSS 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): ví dụ thực tế cho SELECT, WHERE, tag, field, regex và time.
8. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): các lỗi thường gặp khi quote identifier, string và timestamp.

**Ghi nhớ:** Dấu nháy kép xác định **tên**; dấu nháy đơn xác định **giá trị chuỗi hoặc timestamp**. Tag value là chuỗi, field value có kiểu; literal phải khớp kiểu đó. Biểu thức lọc nên kết hợp tag, field và time range rõ ràng, dùng ngoặc khi có `OR`, và chỉ dùng regex khi thực sự cần. Khi đổi từ InfluxDB 1.x/2.x sang 3 Core, kiểm tra feature support thay vì giả định mọi cú pháp cũ đều có sẵn.
