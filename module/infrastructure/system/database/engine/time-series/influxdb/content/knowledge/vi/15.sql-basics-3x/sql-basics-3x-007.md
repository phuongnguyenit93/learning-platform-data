# Hàm số học, chuỗi và biểu thức CASE

> **Chương:** SQL cơ bản (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập bằng Telegraf, lưu giữ dữ liệu và tối ưu vận hành.

## 1. Biến đổi dữ liệu ngay trong câu SELECT

InfluxDB 3 Core triển khai SQL dựa trên Apache Arrow DataFusion. Một measurement được biểu diễn như một table; timestamp, tags và fields xuất hiện như các cột. Vì vậy, SQL có thể tính toán trực tiếp trên các cột này để tạo ra giá trị dẫn xuất, nhãn hiển thị và phân loại vận hành.

Ví dụ một bảng `environment` có:

| time | site | device | temperature_c | humidity_pct | target_c |
| --- | --- | --- | ---: | ---: | ---: |
| 10:00 | hn | sensor-01 | 31.2 | 72.0 | 28.0 |
| 10:01 | hn | sensor-01 | 29.4 | 65.0 | 28.0 |
| 10:02 | hcm | sensor-08 | 26.1 | 58.0 | 27.0 |

Từ cùng một hàng, có thể:

- Đổi Celsius sang Fahrenheit bằng biểu thức số học.
- Tính độ lệch so với nhiệt độ mục tiêu.
- Chuẩn hóa nhãn thiết bị bằng hàm chuỗi.
- Dùng `CASE` để gắn mức cảnh báo theo ngưỡng.
- Dùng `COALESCE`/`NULLIF` để xử lý null và mẫu số bằng 0.

Các biểu thức này tạo **cột kết quả của query**. Chúng không sửa field/tag đã lưu trong database. Muốn lưu kết quả dẫn xuất thành dữ liệu mới phải thực hiện một quy trình ghi riêng.

```mermaid
flowchart TD
    A["Cột time / tags / fields"] --> B["SELECT expressions"]
    B --> C["Arithmetic + math functions"]
    B --> D["String functions / concatenation"]
    B --> E["CASE / COALESCE / NULLIF"]
    C --> F["Derived columns"]
    D --> F
    E --> F
    F --> G["Result set cho dashboard / API / report"]
```

## 2. Kiểu dữ liệu và ép kiểu trước khi tính toán

Trước khi dùng toán tử, xác định kiểu của từng operand. InfluxDB 3 SQL sử dụng các kiểu SQL/Arrow; các kiểu thường gặp:

| Kiểu SQL | Mục đích | Ví dụ |
| --- | --- | --- |
| `BIGINT` | Số nguyên có dấu 64-bit | Số request, mã số, counter |
| `BIGINT UNSIGNED` | Số nguyên không dấu 64-bit | Giá trị đếm không âm |
| `DOUBLE` | Số thực 64-bit | Nhiệt độ, latency, tỷ lệ |
| `FLOAT` | Số thực 32-bit | Số đo khi chấp nhận độ chính xác thấp hơn |
| `STRING` / `VARCHAR` / `TEXT` | Chuỗi ký tự | Tag host, site, device |
| `BOOLEAN` | Đúng/sai | Cờ trạng thái |
| `TIMESTAMP` | Thời điểm nanosecond | Cột `time` |

InfluxDB lưu field float dưới dạng 64-bit; ép sang `FLOAT` 32-bit có thể làm giảm độ chính xác. Với tính toán metric, thường giữ `DOUBLE` nếu cần bảo toàn precision. <sup>[1]</sup>

### 2.1. Hai cách CAST

Có thể dùng hàm chuẩn `CAST(expression AS type)` hoặc cú pháp rút gọn `expression::TYPE`:

```sql
SELECT
  CAST('12.75' AS DOUBLE) AS parsed_float,
  '42'::BIGINT AS parsed_integer,
  23.8::STRING AS temperature_text
```

Các ví dụ thường dùng:

```sql
-- Chuyển số nguyên sang số thực để tính tỷ lệ
SELECT request_count::DOUBLE AS request_count_float
FROM service_metrics
LIMIT 5;

-- Chuyển timestamp thành epoch nanoseconds
SELECT time::BIGINT AS time_ns
FROM environment
LIMIT 5;

-- Chuyển tag/field số thành chuỗi để ghép nhãn
SELECT concat('sensor-', device_id::STRING) AS sensor_label
FROM sensor_status
LIMIT 5;
```

Ép kiểu chuỗi không hợp lệ sang số có thể gây lỗi thực thi. Không giả định mọi field string đều chứa numeric text; cần lọc/kiểm tra dữ liệu nguồn hoặc chuẩn hóa ở bước ingest.

### 2.2. Chọn kiểu literal phù hợp

`10` là integer literal; `10.0` là floating-point literal. Khi tính tỷ lệ, dùng literal thực để biểu thức có kiểu phù hợp:

```sql
SELECT
  requests::DOUBLE / 60.0 AS requests_per_second
FROM service_metrics;
```

Nếu cả hai operand là số nguyên, kết quả có thể theo quy tắc phép chia của kiểu số nguyên. Dùng `DOUBLE` tường minh khi cần phần thập phân và kiểm tra kiểu trả về của query.

## 3. Toán tử số học

InfluxDB 3 Core SQL hỗ trợ năm toán tử số học cơ bản:

| Toán tử | Ý nghĩa | Ví dụ | Kết quả |
| --- | --- | --- | ---: |
| `+` | Cộng | `12 + 3` | 15 |
| `-` | Trừ | `12 - 3` | 9 |
| `*` | Nhân | `12 * 3` | 36 |
| `/` | Chia | `12 / 3` | 4 |
| `%` | Chia lấy dư (modulo) | `14 % 5` | 4 |

### 3.1. Tính giá trị dẫn xuất từ metrics

Ví dụ chuyển nhiệt độ từ Celsius sang Fahrenheit và tính độ lệch so với mục tiêu:

```sql
SELECT
  time,
  site,
  device,
  temperature_c,
  temperature_c * 9.0 / 5.0 + 32.0 AS temperature_f,
  temperature_c - target_c AS target_delta_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
```

Công thức chuyển đổi:

\[
F = C \times \frac{9}{5} + 32
\]

`temperature_f` là alias cho biểu thức tính tại thời điểm query; không có field mới nào được ghi vào measurement.

### 3.2. Tính phần trăm sử dụng

Giả sử `used_bytes` và `capacity_bytes` cùng đơn vị byte:

```sql
SELECT
  time,
  host,
  used_bytes,
  capacity_bytes,
  used_bytes::DOUBLE * 100.0
    / NULLIF(capacity_bytes, 0) AS used_percent
FROM disk_metrics
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
```

`NULLIF(capacity_bytes, 0)` đổi mẫu số bằng 0 thành null để tránh phép chia không hợp lệ. Khi dung lượng bằng 0, `used_percent` sẽ là null; consumer cần quyết định hiển thị “unknown” hoặc lỗi cấu hình.

### 3.3. Modulo cho chu kỳ và phân nhóm số nguyên

Toán tử `%` trả phần dư:

```sql
SELECT
  sequence_id,
  sequence_id % 10 AS shard_slot
FROM event_metrics
LIMIT 20;
```

Có thể dùng modulo để tạo bucket logic hoặc kiểm tra chu kỳ. Tuy nhiên, đây chỉ là phép tính trên giá trị; không có nghĩa InfluxDB đã phân mảnh dữ liệu vật lý theo kết quả modulo.

### 3.4. Dấu ngoặc và thứ tự tính

Dùng dấu ngoặc khi công thức có nhiều phép tính:

```sql
SELECT
  (bytes_sent + bytes_received) * 8.0
    / duration_seconds AS throughput_bps
FROM network_transfer;
```

Công thức trên đổi tổng byte sang bit rồi chia cho số giây. Nếu bỏ dấu ngoặc, biểu thức có thể được hiểu khác do thứ tự ưu tiên của toán tử. Viết công thức rõ ràng giúp reviewer dễ xác minh đơn vị và logic.

### 3.5. Phép chia cho 0, null và overflow

- **Mẫu số bằng 0:** dùng `NULLIF(denominator, 0)` hoặc `CASE` để tránh chia cho 0.
- **Operand null:** phép tính thường cho kết quả null; xử lý bằng `COALESCE` nếu có giá trị thay thế hợp lệ.
- **Tràn số nguyên:** phép cộng/nhân counter lớn có thể vượt miền `BIGINT`; ép sang `DOUBLE` nếu chấp nhận số thực và độ chính xác tương ứng.
- **Sai đơn vị:** phép tính có thể hợp lệ về cú pháp nhưng sai nghiệp vụ, ví dụ cộng byte với millisecond.

Đừng thay mọi null bằng 0 một cách tự động. Null có thể có nghĩa là sensor không gửi dữ liệu, còn 0 là một giá trị đo/đếm thực.

## 4. Hàm toán học

Ngoài các toán tử, InfluxDB 3 Core cung cấp các hàm toán học. Một số hàm hay dùng:

| Hàm | Tác dụng | Ví dụ |
| --- | --- | --- |
| `abs(x)` | Giá trị tuyệt đối | `abs(temp - target)` |
| `round(x)` | Làm tròn tới số nguyên gần nhất | `round(temp)` |
| `ceil(x)` | Làm tròn lên | `ceil(latency_ms)` |
| `floor(x)` | Làm tròn xuống | `floor(temperature_c)` |
| `sqrt(x)` | Căn bậc hai | `sqrt(variance)` |
| `power(x, y)` / `pow(x, y)` | Lũy thừa | `power(voltage, 2)` |
| `ln(x)` | Logarithm tự nhiên | `ln(positive_value)` |
| `log10(x)` | Logarithm cơ số 10 | `log10(positive_value)` |
| `signum(x)` | Trả -1 với số âm; trả +1 với số 0 hoặc dương | `signum(delta)` |
| `isnan(x)` | Kiểm tra NaN | `isnan(metric_value)` |

Ví dụ tính sai lệch tuyệt đối và làm tròn:

```sql
SELECT
  time,
  host,
  round(abs(cpu_percent - target_percent)) AS deviation_pct,
  ceil(latency_ms) AS latency_ceiling_ms
FROM service_metrics
WHERE time >= now() - INTERVAL '15 minutes';
```

### 4.1. Chú ý miền xác định

- `sqrt(x)` cần giá trị không âm.
- `ln(x)` và `log10(x)` cần giá trị dương.
- `acos(x)` và `asin(x)` yêu cầu đầu vào trong miền [-1, 1].
- Hàm lượng giác nhận góc theo radian; dùng `radians(degrees)` hoặc `degrees(radians)` khi cần đổi đơn vị.

Không để một vài điểm dữ liệu bất thường làm query thất bại hoặc tạo kết quả vô nghĩa. Dùng `WHERE`/`CASE` để giới hạn miền đầu vào trước khi gọi hàm.

## 5. Toán tử và hàm xử lý chuỗi

Trong InfluxDB 3, tag thường là chuỗi định danh như `host`, `site`, `region`; field có thể là chuỗi mô tả như `status`, `firmware_version` hoặc `event_type`. Hàm chuỗi giúp chuẩn hóa, ghép nhãn và trích xuất thành phần từ các giá trị này.

### 5.1. Nối chuỗi bằng ||, concat() và concat_ws()

Ba cách thường dùng:

```sql
SELECT
  site || '-' || device AS source_key,
  concat('sensor: ', device) AS label,
  concat_ws(' / ', site, device, region) AS display_name
FROM sensor_status
LIMIT 20;
```

| Biểu thức | Ý nghĩa |
| --- | --- |
| `a || '-' || b` | Nối các chuỗi bằng toán tử `||` |
| `concat(a, b, c)` | Nối nhiều đối số thành một chuỗi |
| `concat_ws(' / ', a, b, c)` | Nối nhiều giá trị với separator |

Nếu một cột có thể null, cân nhắc `COALESCE` để tạo nhãn có quy tắc:

```sql
SELECT
  concat_ws(
    '/',
    COALESCE(site, 'unknown-site'),
    COALESCE(device, 'unknown-device')
  ) AS source_label
FROM sensor_status;
```

### 5.2. Chuẩn hóa chữ hoa/thường và khoảng trắng

```sql
SELECT
  site,
  lower(site) AS site_normalized,
  upper(status) AS status_upper,
  trim(device) AS device_trimmed
FROM sensor_status;
```

- `lower()` chuyển chuỗi sang chữ thường.
- `upper()` chuyển chuỗi sang chữ hoa.
- `trim()` bỏ khoảng trắng ở đầu và cuối.
- `ltrim()` / `rtrim()` chỉ bỏ ở một phía.
- `initcap()` viết hoa ký tự đầu mỗi từ.

Đây là biến đổi trong query. Nếu tag gốc có `"Hanoi"` và `"hanoi"`, dùng `lower()` có thể giúp nhóm/hiển thị thống nhất trong kết quả, nhưng không gộp hay sửa hai tag value trong storage.

### 5.3. Thay thế và tách chuỗi

Ví dụ chuẩn hóa tên thiết bị:

```sql
SELECT
  device,
  replace(device, ' ', '_') AS device_key,
  split_part(device, '-', 1) AS device_family,
  split_part(device, '-', 2) AS device_number
FROM sensor_status;
```

Với giá trị `gateway-07-east`, `split_part(device, '-', 1)` trả `gateway` và phần thứ hai trả `07`. Hàm `split_part` đếm vị trí phần từ 1; kiểm tra dữ liệu đầu vào vì chuỗi có thể thiếu delimiter hoặc thành phần.

Một số hàm chuỗi hữu ích:

| Hàm | Công dụng |
| --- | --- |
| `replace(str, old, new)` | Thay tất cả lần xuất hiện của chuỗi con |
| `split_part(str, delimiter, position)` | Tách chuỗi và lấy phần theo vị trí |
| `left(str, n)` / `right(str, n)` | Lấy n ký tự từ trái/phải |
| `length(str)` | Đếm số ký tự |
| `instr(str, substr)` | Tìm vị trí xuất hiện đầu tiên; bắt đầu từ 1, không thấy trả 0 |
| `starts_with(str, prefix)` | Kiểm tra tiền tố |
| `ends_with(str, suffix)` | Kiểm tra hậu tố |
| `contains(str, search)` | Kiểm tra chuỗi con, phân biệt hoa/thường |
| `reverse(str)` | Đảo thứ tự ký tự |

Ví dụ:

```sql
SELECT
  device,
  left(device, 8) AS short_name,
  right(device, 2) AS suffix,
  length(device)::BIGINT AS char_count,
  instr(device, '-')::BIGINT AS first_dash_position
FROM sensor_status;
```

`length()` và `instr()` trả về số nguyên 32-bit; cast sang `BIGINT` khi cần kiểu số nguyên 64-bit tương thích với các phép toán hoặc kết quả khác trong InfluxDB.

### 5.4. Ép kiểu trước khi ghép chuỗi

Không phải mọi kiểu đều có thể nối trực tiếp với chuỗi. Ép số, boolean hoặc timestamp sang `STRING`:

```sql
SELECT
  concat(
    'temperature=',
    temperature_c::STRING,
    ' C at ',
    time::STRING
  ) AS event_description
FROM environment
LIMIT 10;
```

Đối với identifier, dùng dấu ngoặc kép; đối với string literal, dùng dấu nháy đơn. Ví dụ `"deviceName"` là tên cột, còn `'deviceName'` là chuỗi ký tự.

### 5.5. Độ dài ký tự và độ dài byte

`length(str)` đếm ký tự; `octet_length(str)` đếm số byte. Với chuỗi Unicode, số ký tự có thể khác số byte. Khi giới hạn nhãn hiển thị, thường cần số ký tự; khi kiểm tra kích thước payload, số byte có thể phù hợp hơn.

## 6. CASE: phân loại và gán nhãn theo điều kiện

`CASE` trả về một giá trị dựa trên các nhánh `WHEN`. Hai dạng phổ biến:

- **Searched CASE:** mỗi `WHEN` là một điều kiện boolean.
- **Simple CASE:** so sánh một biểu thức với các giá trị trong từng `WHEN`.

### 6.1. Searched CASE cho ngưỡng cảnh báo

```sql
SELECT
  time,
  site,
  device,
  temperature_c,
  CASE
    WHEN temperature_c IS NULL THEN 'unknown'
    WHEN temperature_c >= 35.0 THEN 'critical'
    WHEN temperature_c >= 30.0 THEN 'warning'
    ELSE 'normal'
  END AS temperature_status
FROM environment
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
```

Các nhánh được kiểm tra theo thứ tự từ trên xuống. Khi một điều kiện đúng, giá trị tương ứng được trả về và các nhánh sau không được xét. Vì vậy, đặt ngưỡng cao nhất trước để không bị nhánh tổng quát hơn bắt mất.

Nếu nhiệt độ null, nhãn là `unknown`. Không dùng `ELSE 'normal'` cho tất cả trường hợp khi chưa phân biệt null; nếu không, dữ liệu thiếu có thể bị hiểu nhầm là trạng thái bình thường.

### 6.2. Simple CASE cho mã trạng thái

Khi phân loại một cột theo các giá trị bằng nhau:

```sql
SELECT
  device,
  state_code,
  CASE state_code
    WHEN 0 THEN 'closed'
    WHEN 1 THEN 'open'
    WHEN 2 THEN 'maintenance'
    ELSE 'unknown'
  END AS state_label
FROM door_sensor;
```

Dạng này gọn khi mỗi nhánh chỉ kiểm tra bằng nhau. Nếu cần điều kiện lớn hơn/nhỏ hơn, kết hợp nhiều cột hoặc xử lý null, dùng searched CASE.

### 6.3. Phân loại theo nhiều điều kiện

Có thể kết hợp các cột trong một điều kiện:

```sql
SELECT
  host,
  cpu_percent,
  memory_percent,
  CASE
    WHEN cpu_percent IS NULL OR memory_percent IS NULL
      THEN 'incomplete'
    WHEN cpu_percent >= 95 OR memory_percent >= 95
      THEN 'critical'
    WHEN cpu_percent >= 80 OR memory_percent >= 80
      THEN 'warning'
    ELSE 'healthy'
  END AS host_health
FROM host_metrics;
```

Thứ tự nhánh thể hiện mức ưu tiên. Nhánh `incomplete` được đặt trước để dữ liệu thiếu không bị phân loại thành healthy.

### 6.4. CASE tạo giá trị số

CASE không chỉ trả chuỗi. Có thể tạo một trọng số hoặc điểm số:

```sql
SELECT
  device,
  temperature_c,
  CASE
    WHEN temperature_c IS NULL THEN NULL
    WHEN temperature_c >= 35 THEN 3
    WHEN temperature_c >= 30 THEN 2
    WHEN temperature_c >= 27 THEN 1
    ELSE 0
  END AS alert_level
FROM environment;
```

Các nhánh `THEN` và `ELSE` phải có kiểu tương thích để SQL suy ra một kiểu kết quả chung. Không trộn chuỗi và số tùy tiện trong cùng một CASE; nếu muốn nhãn, trả toàn chuỗi; nếu muốn mức số, trả toàn số.

### 6.5. CASE trong biểu thức tính toán

CASE có thể bao quanh phép tính để tránh mẫu số bằng 0 hoặc áp dụng quy tắc riêng:

```sql
SELECT
  host,
  bytes_sent,
  duration_seconds,
  CASE
    WHEN duration_seconds IS NULL OR duration_seconds = 0
      THEN NULL
    ELSE bytes_sent::DOUBLE / duration_seconds
  END AS bytes_per_second
FROM network_transfer;
```

Trong ví dụ này, tốc độ chỉ được tính khi thời lượng hợp lệ. Có thể dùng `NULLIF(duration_seconds, 0)` để rút gọn, nhưng CASE giúp diễn đạt rõ điều kiện và có thể mở rộng thêm các nhánh nghiệp vụ.

## 7. Kết hợp CASE với COALESCE và NULLIF

`CASE` phân loại theo điều kiện; `COALESCE` và `NULLIF` là hai hàm hữu ích khi xử lý giá trị null trong biểu thức.

### 7.1. COALESCE: chọn giá trị non-null đầu tiên

`COALESCE(a, b, c, ...)` trả về đối số đầu tiên không null. Nếu tất cả đối số đều null, kết quả vẫn null.

```sql
SELECT
  device,
  COALESCE(display_name, device, 'unknown-device') AS device_label
FROM sensor_status;
```

Thứ tự đối số có ý nghĩa: nếu `display_name` có dữ liệu, dùng nó; nếu null, dùng `device`; nếu cả hai null, dùng chuỗi mặc định.

### 7.2. NULLIF: biến giá trị đặc biệt thành null

`NULLIF(a, b)` trả null khi `a = b`; nếu khác nhau, trả `a`:

```sql
SELECT
  host,
  bytes_sent::DOUBLE / NULLIF(duration_seconds, 0) AS bytes_per_second
FROM network_transfer;
```

Nếu duration bằng 0, mẫu số trở thành null và tốc độ không được tính. Đây là cách ngắn gọn để tránh phép chia cho 0.

### 7.3. CASE và COALESCE không giống nhau

| Công cụ | Dùng khi | Ví dụ |
| --- | --- | --- |
| `CASE` | Điều kiện có nhiều nhánh hoặc so sánh ngưỡng | Phân loại CPU thành healthy/warning/critical |
| `COALESCE` | Chọn giá trị thay thế đầu tiên không null | Lấy display_name, nếu thiếu thì dùng device |
| `NULLIF` | Coi một giá trị cụ thể như null | Không chia khi duration bằng 0 |

Không thay null bằng 0 chỉ để query có kết quả. Nếu 0 là giá trị thực, cách thay thế này có thể hợp lý; nếu null biểu thị sensor offline hoặc không có phép đo, cần giữ trạng thái unknown.

### 7.4. Phân biệt NULL và NaN

`NULL` là giá trị không có/không xác định trong SQL; `NaN` là một giá trị số thực đặc biệt. Chúng không đồng nghĩa:

- `COALESCE(value, 0.0)` xử lý null, không thay thế NaN.
- `isnan(value)` kiểm tra giá trị có phải NaN.
- `nanvl(value, fallback)` trả value nếu không phải NaN, nếu là NaN thì trả fallback.

Ví dụ:

```sql
SELECT
  metric_value,
  CASE
    WHEN metric_value IS NULL THEN 'missing'
    WHEN isnan(metric_value) THEN 'not-a-number'
    ELSE 'numeric'
  END AS value_quality,
  nanvl(metric_value, 0.0) AS nan_replaced
FROM derived_metrics;
```

Chỉ dùng fallback số khi nghiệp vụ cho phép. Thay NaN bằng 0 có thể khiến dashboard và alert đánh giá metric như một giá trị đo hợp lệ.

## 8. Ví dụ tổng hợp: tính metric và gắn mức cảnh báo

Giả sử bảng `host_metrics` có `cpu_percent`, `memory_percent`, `requests`, `duration_seconds`, `host` và `region`. Một query có thể vừa tính giá trị dẫn xuất, vừa chuẩn hóa nhãn, vừa phân loại:

```sql
SELECT
  time,
  host,
  region,
  cpu_percent,
  memory_percent,
  requests,
  CASE
    WHEN cpu_percent IS NULL OR memory_percent IS NULL
      THEN 'unknown'
    WHEN cpu_percent >= 95 OR memory_percent >= 95
      THEN 'critical'
    WHEN cpu_percent >= 80 OR memory_percent >= 80
      THEN 'warning'
    ELSE 'healthy'
  END AS health_status,
  abs(cpu_percent - 70.0) AS cpu_distance_from_target,
  requests::DOUBLE
    / NULLIF(duration_seconds, 0) AS requests_per_second,
  concat_ws('/', region, host) AS host_label
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 500;
```

Kết quả:

- `health_status` là nhãn phân loại theo ngưỡng.
- `cpu_distance_from_target` là độ lệch tuyệt đối so với mức mục tiêu minh họa 70%.
- `requests_per_second` tránh chia cho 0; duration không hợp lệ cho kết quả null.
- `host_label` tạo nhãn ghép region/host cho dashboard.

Các giá trị 70, 80 và 95 chỉ là ngưỡng minh họa. Hệ thống thực tế phải lấy ngưỡng từ yêu cầu SLO, baseline và quy tắc vận hành. SQL không tự biết một mức CPU nào là bất thường cho mọi workload.

### 8.1. Tạo nhãn theo trạng thái thiết bị

```sql
SELECT
  time,
  device,
  state_code,
  CASE state_code
    WHEN 0 THEN 'stopped'
    WHEN 1 THEN 'running'
    WHEN 2 THEN 'maintenance'
    ELSE 'unknown'
  END AS state_label,
  concat(
    COALESCE(site, 'no-site'),
    ':',
    COALESCE(device, 'no-device'),
    ' [',
    COALESCE(state_code::STRING, 'null'),
    ']'
  ) AS status_message
FROM device_state
WHERE time >= now() - INTERVAL '1 day'
ORDER BY time DESC;
```

Query này giữ trạng thái gốc và bổ sung hai cột dẫn xuất. Nếu consumer cần lọc theo state code, nên tiếp tục dùng cột số `state_code` thay vì so sánh chuỗi `state_label`.

## 9. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Không thể cộng hoặc chia hai cột | Hai operand có kiểu không tương thích | Dùng `CAST` hoặc `::DOUBLE`/`::BIGINT` có chủ đích |
| Kết quả tỷ lệ không có phần thập phân | Đang tính với kiểu số nguyên | Ép ít nhất một operand sang `DOUBLE` |
| Query lỗi khi duration bằng 0 | Phép chia có mẫu số bằng 0 | Dùng `NULLIF(duration, 0)` hoặc `CASE` |
| Kết quả null dù có dữ liệu | Một operand trong biểu thức là null | Kiểm tra từng cột; dùng `COALESCE` chỉ khi có default hợp lệ |
| NaN vẫn còn sau COALESCE | NaN không phải null | Dùng `isnan()` hoặc `nanvl()` |
| CASE luôn trả nhãn warning | Đặt nhánh ngưỡng thấp trước ngưỡng cao | Sắp xếp điều kiện từ mức ưu tiên cao nhất xuống |
| CASE lỗi do kiểu trả về không thống nhất | Các nhánh THEN/ELSE trả kiểu không tương thích | Chuẩn hóa tất cả nhánh thành cùng kiểu |
| Nối chuỗi lỗi kiểu | Đang nối số hoặc timestamp trực tiếp với string | Ép kiểu bằng `::STRING` |
| Nhãn có chữ hoa/thường không đồng nhất | Giá trị nguồn có casing khác nhau | Dùng `lower()` hoặc `upper()` trong biểu thức |
| split_part trả chuỗi rỗng/khác dự kiến | Chuỗi thiếu delimiter hoặc thành phần | Kiểm tra `instr()`, `starts_with()` hoặc schema nguồn |
| Alias không dùng được trong cùng SELECT expression | Alias chỉ được xác định trong projection, không phải biến có thể dùng ở mọi vị trí | Lặp biểu thức hoặc tách bằng subquery/CTE |
| Tên cột trùng keyword hoặc sai hoa/thường | Identifier cần quote | Dùng dấu ngoặc kép cho identifier; nháy đơn cho string literal |

## 10. Bài tập tự kiểm tra có đáp án

**Câu 1.** Viết biểu thức đổi 25°C sang Fahrenheit.  
**Đáp án:** `25 * 9.0 / 5.0 + 32.0`, kết quả 77°F.

**Câu 2.** Vì sao nên ép `requests` sang `DOUBLE` khi chia cho duration?  
**Đáp án:** Để phép tính trả được tốc độ có phần thập phân thay vì bị giới hạn bởi kiểu số nguyên.

**Câu 3.** Hàm nào biến mẫu số 0 thành null?  
**Đáp án:** `NULLIF(denominator, 0)`.

**Câu 4.** `COALESCE(a, b, 'unknown')` trả gì nếu a null và b là `sensor-01`?  
**Đáp án:** `sensor-01`, vì đó là đối số đầu tiên không null.

**Câu 5.** Viết CASE phân loại latency: null là unknown, từ 500 ms là critical, từ 200 ms là warning, còn lại normal.  
**Đáp án:**

```sql
CASE
  WHEN latency_ms IS NULL THEN 'unknown'
  WHEN latency_ms >= 500 THEN 'critical'
  WHEN latency_ms >= 200 THEN 'warning'
  ELSE 'normal'
END
```

**Câu 6.** `CASE state_code WHEN 1 THEN 'running' ...` thuộc dạng nào?  
**Đáp án:** Simple CASE, vì nó so sánh một biểu thức với các giá trị cụ thể.

**Câu 7.** `length(device)` khác `octet_length(device)` như thế nào?  
**Đáp án:** length đếm ký tự; octet_length đếm byte.

**Câu 8.** `COALESCE(value, 0.0)` có thay NaN bằng 0 không?  
**Đáp án:** Không. COALESCE xử lý null; dùng `nanvl()` hoặc `isnan()` cho NaN.

**Câu 9.** Dùng hàm nào để nối site và device bằng dấu gạch chéo?  
**Đáp án:** `concat_ws('/', site, device)` hoặc toán tử `site || '/' || device` nếu cả hai operand không null.

**Câu 10.** CASE có thể trả số ở nhánh THEN và chuỗi ở ELSE không?  
**Đáp án:** Không nên. Các nhánh phải có kiểu kết quả tương thích; tách thành hai biểu thức nếu cần cả nhãn và mã số.

## 11. Checklist trước khi đưa biểu thức vào dashboard

- [ ] Xác định kiểu của từng cột và literal trước khi cộng, nhân hoặc chia.
- [ ] Dùng `DOUBLE` cho tỷ lệ cần phần thập phân; không ép kiểu nếu làm mất precision.
- [ ] Kiểm tra đơn vị đo của các operand, ví dụ byte/second, Celsius/Fahrenheit, millisecond/second.
- [ ] Dùng `NULLIF()` hoặc `CASE` khi mẫu số có thể bằng 0.
- [ ] Phân biệt null với 0 và NaN; chỉ thay thế khi có quy tắc nghiệp vụ rõ.
- [ ] Đặt nhánh `CASE` theo thứ tự ưu tiên, thường từ ngưỡng nghiêm trọng nhất xuống.
- [ ] Giữ kiểu trả về của mọi nhánh `THEN`/`ELSE` tương thích.
- [ ] Ép số/timestamp sang `STRING` trước khi ghép nhãn.
- [ ] Dùng `lower()`/`upper()` để chuẩn hóa casing khi cần, nhưng không nhầm với sửa tag gốc.
- [ ] Dùng `length()` cho số ký tự và `octet_length()` cho số byte.
- [ ] Đặt alias rõ ràng cho cột dẫn xuất; không giả định alias dùng được trong mọi biểu thức cùng SELECT.
- [ ] Kiểm tra kết quả trên dữ liệu thật, bao gồm null, zero, chuỗi rỗng, giá trị biên và kiểu bất thường.
- [ ] Chỉ lưu dữ liệu dẫn xuất bằng quy trình ghi riêng; SELECT expression không cập nhật measurement.

## 12. Phạm vi hỗ trợ và tài liệu tham khảo

Các ví dụ trong bài nhắm tới **InfluxDB 3 Core SQL**. InfluxDB 3 Core dùng Apache Arrow DataFusion SQL; không nên suy rằng mọi hàm hoặc cú pháp có trong PostgreSQL hay một SQL engine khác đều được hỗ trợ giống hệt.

Danh sách hàm và hành vi có thể thay đổi theo bản InfluxDB 3 và dịch vụ (Core, Enterprise, Cloud Serverless, Cloud Dedicated). Khi triển khai, kiểm tra trang tài liệu của đúng sản phẩm và chạy thử biểu thức trên môi trường có cùng phiên bản. Những hàm có cùng tên giữa các SQL engine cũng có thể khác số lượng đối số, kiểu trả về hoặc cách xử lý null.

### Tài liệu chính thức

1. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): toán tử, biểu thức điều kiện CASE, COALESCE, NULLIF, cú pháp và quy tắc identifier/literal.
2. [InfluxDB 3 Core — SQL arithmetic operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/arithmetic/): cộng, trừ, nhân, chia và modulo.
3. [InfluxDB 3 Core — SQL math functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/math/): abs, round, ceil, floor, sqrt, power, log, isnan và các hàm toán học.
4. [InfluxDB 3 Core — SQL string functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/string/): concat, concat_ws, lower, upper, trim, replace, split_part, length và các hàm chuỗi.
5. [InfluxDB 3 Core — SQL conditional functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/conditional/): COALESCE, NULLIF, NVL, GREATEST, LEAST và xử lý null.
6. [InfluxDB 3 Core — Cast values to different data types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/): CAST, cú pháp ::, kiểu số và chuỗi.
7. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/): kiểu SQL/Arrow, BIGINT, DOUBLE, STRING, BOOLEAN và TIMESTAMP.

**Ghi nhớ:** Toán tử số học tạo giá trị dẫn xuất; hàm chuỗi chuẩn hóa và ghép nhãn; CASE phân loại theo điều kiện. CAST giúp kiểm soát kiểu, COALESCE/NULLIF xử lý null và mẫu số đặc biệt. Hãy giữ đúng đơn vị, kiểu dữ liệu và ý nghĩa của giá trị thiếu; mọi biểu thức trong SELECT chỉ thay đổi kết quả query, không sửa dữ liệu gốc trong InfluxDB.
