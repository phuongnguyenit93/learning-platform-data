# Kiểu dữ liệu, CAST, NULL và logic ba giá trị

## Mục tiêu: đọc đúng kiểu cột và không hiểu nhầm dữ liệu thiếu

Một hệ thống telemetry có thể ghi nhiệt độ dưới dạng số thực, số lần khởi động dưới dạng số nguyên, trạng thái relay dưới dạng boolean, tên dây chuyền dưới dạng chuỗi và thời điểm đo dưới dạng timestamp. Khi truy vấn, các phép so sánh, cộng trừ, tổng hợp và chuyển đổi kiểu chỉ chính xác nếu hiểu đúng kiểu của từng cột.

Một vấn đề khác thường xuất hiện khi cảm biến chỉ gửi một số field ở mỗi lần đo. Ví dụ một point có nhiệt độ nhưng không có độ ẩm. Khi đọc dữ liệu dạng bảng, cột độ ẩm có thể không có giá trị cho hàng đó. Đây là **NULL**: không có giá trị để đánh giá. NULL không phải số 0, chuỗi rỗng hay trạng thái false.

Trong SQL của InfluxDB 3, điều kiện có thể mang ba trạng thái: `TRUE`, `FALSE` hoặc `UNKNOWN`. Trạng thái thứ ba xuất hiện khi một phép so sánh cần dùng giá trị NULL. Nếu không nắm quy tắc này, truy vấn lọc dữ liệu có thể vô tình bỏ mất hàng, hoặc dashboard có thể biến dữ liệu chưa đo được thành một con số tưởng như hợp lệ.

Bài thuộc chương **SQL cơ bản (3.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Nội dung tập trung vào:

- Các kiểu dữ liệu SQL mà InfluxDB 3 Core hỗ trợ.
- Quan hệ giữa kiểu field/tag/time trong mô hình bảng.
- Dùng `CAST()` và cú pháp `::` để chuyển kiểu.
- Chuyển đổi timestamp, số nguyên có dấu/không dấu và số thực.
- Phân biệt NULL với 0, false, chuỗi rỗng và NaN.
- Logic ba giá trị, `IS NULL`, `COALESCE`, `NULLIF` và các lỗi lọc thường gặp.

Các ví dụ dùng SQL của **InfluxDB 3 Core** theo triển khai Apache Arrow DataFusion. Không áp dụng nguyên xi cho InfluxDB 1.x/2.x, nơi mô hình truy vấn chủ yếu là InfluxQL hoặc Flux. Với InfluxDB 3 Enterprise/Cloud, hãy kiểm tra đúng tài liệu edition và phiên bản đang chạy.

Sau bài học, bạn có thể đọc schema và literal đúng kiểu, chuyển đổi dữ liệu có kiểm soát, phát hiện giá trị thiếu, viết điều kiện lọc không làm rơi nhầm hàng và diễn giải kết quả aggregate một cách an toàn.

## 1. Mô hình bảng và kiểu dữ liệu trong InfluxDB 3

InfluxDB 3 biểu diễn measurement thành table khi truy vấn SQL. Các tag, field và timestamp được hiển thị thành các cột:

| Thành phần InfluxDB | Cột SQL thường thấy | Ý nghĩa |
|---|---|---|
| Measurement | Tên table | Nhóm dữ liệu cùng cấu trúc, ví dụ `environment` |
| Tag | Cột chuỗi | Chiều nhận diện/lọc như `site`, `line`, `device` |
| Field | Cột có kiểu dữ liệu | Giá trị đo hoặc trạng thái như `temperature_c`, `rpm`, `relay_on` |
| Timestamp | `time` | Thời điểm point, độ phân giải nanosecond |

Ví dụ table `environment`:

| time | site | device | temperature_c | humidity_pct | relay_on |
|---|---|---|---:|---:|---|
| 2026-12-07 08:00:00Z | plant-a | sensor-01 | 26.4 | 61.2 | true |
| 2026-12-07 08:01:00Z | plant-a | sensor-01 | 26.7 | 60.9 | true |
| 2026-12-07 08:02:00Z | plant-a | sensor-01 | 27.0 | NULL | true |
| 2026-12-07 08:03:00Z | plant-a | sensor-02 | 25.8 | 58.1 | false |

`site` và `device` là các tag được truy vấn như cột chuỗi. `temperature_c`, `humidity_pct` và `relay_on` là field có kiểu số hoặc boolean. `time` là timestamp.

Ở hàng 08:02, cảm biến không gửi `humidity_pct`. Khi table có cột độ ẩm, giá trị ở hàng này được biểu diễn là NULL. Nó không có nghĩa độ ẩm bằng 0%.

### 1.1. Các kiểu dữ liệu SQL thường dùng

InfluxDB 3 Core dùng Apache Arrow DataFusion cho SQL. SQL type được ánh xạ sang Arrow type trong quá trình xử lý:

| SQL type | Arrow type | Dùng cho |
|---|---|---|
| `STRING`, `VARCHAR`, `CHAR`, `TEXT` | `UTF8` | Tag, tên, mã, nội dung văn bản |
| `BIGINT` | `INT64` | Số nguyên 64-bit có dấu |
| `BIGINT UNSIGNED` | `UINT64` | Số nguyên 64-bit không dấu |
| `DOUBLE` | `FLOAT64` | Số thực 64-bit |
| `FLOAT`, `REAL` | `FLOAT32` | Số thực 32-bit |
| `BOOLEAN` | `Boolean` | `TRUE` hoặc `FALSE` |
| `TIMESTAMP` | `Timestamp(Nanosecond, None)` | Thời điểm với độ phân giải nanosecond |
| `INTERVAL` | `Interval(IntervalMonthDayNano)` | Khoảng thời gian |

Không phải mọi kiểu SQL phổ biến đều được hỗ trợ. Tài liệu InfluxDB 3 Core hiện liệt kê một số kiểu không hỗ trợ như `UUID`, `BLOB`, `CLOB`, `BINARY`, `VARBINARY`, `ARRAY`, `ENUM`, `SET`, `DATETIME` và `BYTEA`. Khi cần một kiểu đặc biệt, kiểm tra danh sách kiểu được hỗ trợ của phiên bản thay vì giả định DataFusion/SQL có toàn bộ kiểu của một hệ quản trị quan hệ khác.

### 1.2. Số nguyên có dấu và không dấu

`BIGINT` có miền giá trị:

- Nhỏ nhất: `-9223372036854775808`.
- Lớn nhất: `9223372036854775807`.

`BIGINT UNSIGNED` có miền giá trị:

- Nhỏ nhất: `0`.
- Lớn nhất: `18446744073709551615`.

Với counter luôn không âm như số byte truyền, số request hoặc số xung encoder, kiểu không dấu có thể biểu diễn miền giá trị lớn hơn. Với nhiệt độ đã scale thành số nguyên, số hiệu chỉnh có thể âm, vì vậy `BIGINT` có dấu phù hợp hơn.

Không chọn unsigned chỉ vì “giá trị thường dương”. Nếu dữ liệu có thể âm do hiệu chỉnh hoặc phép tính delta, hãy dùng kiểu có dấu để giữ được ý nghĩa đó.

### 1.3. FLOAT và DOUBLE khác nhau trong InfluxDB SQL

Đây là điểm dễ nhầm khi chuyển từ PostgreSQL hoặc một hệ SQL khác:

| Kiểu | Độ rộng | Độ chính xác xấp xỉ | Gợi ý |
|---|---:|---:|---|
| `FLOAT` / `REAL` | 32 bit | Khoảng 7 chữ số có nghĩa | Chỉ dùng khi chấp nhận giảm độ chính xác |
| `DOUBLE` | 64 bit | Khoảng 15–16 chữ số có nghĩa | Phù hợp phần lớn phép tính số thực |

InfluxDB lưu giá trị field float nội bộ dưới dạng 64-bit (`FLOAT64`). Trong InfluxDB SQL, ép kiểu sang `FLOAT` sẽ đưa giá trị về 32-bit và có thể mất độ chính xác. Literal số thực như `23.8` mặc định là double precision.

Ví dụ:

```sql
SELECT
    3.141592653589793::FLOAT AS single_precision,
    3.141592653589793::DOUBLE AS double_precision;
```

Kết quả minh họa:

| single_precision | double_precision |
|---:|---:|
| 3.1415927 | 3.141592653589793 |

Không ép một phép đo cần độ chính xác cao về `FLOAT` chỉ để làm cho kiểu trông ngắn gọn. Với dữ liệu cảm biến, cần cân nhắc độ chính xác thiết bị, scale, độ phân giải và sai số đo.

### 1.4. BOOLEAN, TIMESTAMP và INTERVAL

- `BOOLEAN` lưu trạng thái `TRUE` hoặc `FALSE`, ví dụ công tắc, relay hoặc trạng thái lỗi.
- `TIMESTAMP` biểu diễn một thời điểm với độ phân giải nanosecond. Kiểu Arrow được mô tả là timestamp không gắn timezone offset; dữ liệu thời gian InfluxDB được quy chiếu UTC.
- `INTERVAL` biểu diễn khoảng thời gian như `INTERVAL '10 minutes'`, `INTERVAL '2 days 1 hour'` hoặc `INTERVAL '1 month'`.

Timestamp là **một thời điểm**, còn interval là **độ dài khoảng thời gian**. Không dùng một số nguyên bất kỳ thay cho timestamp nếu chưa xác định đơn vị epoch của số đó.

## 2. Literal, identifier và cách viết tên cột

SQL phân biệt tên đối tượng với giá trị literal:

- Dùng dấu nháy đơn cho chuỗi và timestamp literal.
- Dùng dấu nháy kép cho identifier cần phân biệt chữ hoa/thường hoặc có khoảng trắng/ký tự đặc biệt.
- Số nguyên, số thực và boolean viết trực tiếp.

Ví dụ:

```sql
SELECT
    "temperature_c",
    'plant-a' AS site_name,
    26.4 AS sample_temperature,
    TRUE AS sensor_enabled
FROM "environment"
LIMIT 5;
```

Tên identifier không có dấu nháy kép thường không phân biệt hoa/thường. Nếu table có hai cột `ph` và `pH`, viết `pH` không nháy có thể khớp theo quy tắc không phân biệt hoa/thường. Dùng `"pH"` khi muốn tham chiếu chính xác cột có chữ hoa.

Timestamp literal nên dùng định dạng RFC3339 có `Z` hoặc offset rõ ràng:

```sql
SELECT time, temperature_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z';
```

`Z` chỉ UTC. Tránh dùng chuỗi thời gian mơ hồ khi truy vấn giữa các múi giờ hoặc khi đối soát sự kiện.

## 3. CAST: chuyển đổi kiểu có chủ đích

`CAST()` chuyển một biểu thức sang kiểu SQL đích. InfluxDB 3 cũng hỗ trợ cú pháp rút gọn `::`.

Hai cách dưới đây tương đương:

```sql
SELECT CAST(1234.5 AS BIGINT);

SELECT 1234.5::BIGINT;
```

Có thể CAST literal, cột hoặc biểu thức:

```sql
SELECT
    CAST('1234' AS DOUBLE) AS parsed_value,
    '1234'::DOUBLE AS parsed_value_short,
    temperature_c::BIGINT AS temperature_truncated
FROM environment
LIMIT 5;
```

CAST từ số thực sang số nguyên **cắt phần thập phân**, không làm tròn theo quy tắc gần nhất. Alias `temperature_truncated` phản ánh đúng phép biến đổi này.

### 3.1. CAST sang chuỗi

Có thể chuyển số, boolean và timestamp sang các kiểu chuỗi:

```sql
SELECT
    temperature_c::STRING AS temperature_text,
    relay_on::VARCHAR AS relay_text,
    time::TEXT AS time_text
FROM environment
LIMIT 5;
```

Các kiểu `STRING`, `CHAR`, `VARCHAR` và `TEXT` đều ánh xạ tới UTF8 trong Arrow. Chọn kiểu chuỗi để phục vụ trình bày, ghép chuỗi hoặc xuất dữ liệu. Nếu cần tính toán, giữ cột ở kiểu số/boolean thay vì chuyển sang chuỗi rồi ép ngược lại nhiều lần.

### 3.2. CAST chuỗi sang số

Nếu dữ liệu nguồn ghi số dưới dạng text, có thể chuyển sang `DOUBLE` hoặc `BIGINT`:

```sql
SELECT
    '26.45'::DOUBLE AS temperature_c,
    '1200'::BIGINT AS energy_wh,
    '1.25E+3'::DOUBLE AS scientific_value;
```

`DOUBLE` hỗ trợ chuỗi số thông thường và một số dạng như scientific notation, `Inf` và `NaN`. `BIGINT` nhận chuỗi biểu diễn số nguyên. Chuỗi không phải số hoặc vượt miền kiểu đích có thể khiến phép CAST thất bại; không giả định CAST tự bỏ qua bản ghi lỗi.

Với dữ liệu text không đồng nhất, nên làm sạch/chuẩn hóa tại nguồn ingest hoặc tách riêng các giá trị hợp lệ trước khi CAST. Ví dụ, nếu trường `raw_temperature` có chuỗi `26.4`, `27.1` và `sensor_error`, không CAST toàn bộ mà không kiểm tra định dạng:

```sql
SELECT
    raw_temperature,
    CAST(raw_temperature AS DOUBLE) AS temperature_c
FROM sensor_import
WHERE raw_temperature ~ '^[+-]?[0-9]+([.][0-9]+)?$';
```

Biểu thức regex trên chỉ minh họa số thập phân đơn giản. Nếu dữ liệu có scientific notation, dấu phẩy thập phân hoặc đơn vị kèm theo, hãy mở rộng quy tắc xác thực và kiểm thử trên dữ liệu thật. Lọc theo regex cũng không thay thế việc kiểm tra overflow hoặc miền giá trị hợp lệ của cảm biến.

### 3.3. CAST số thực sang số nguyên

InfluxDB SQL cắt phần thập phân khi chuyển số thực sang integer:

```sql
SELECT
    CAST(26.9 AS BIGINT) AS positive_value,
    CAST(-26.9 AS BIGINT) AS negative_value;
```

Kết quả là `26` và `-26`, không phải `27` và `-27`. Nếu nghiệp vụ cần làm tròn, dùng hàm `ROUND()` trước CAST và kiểm tra quy tắc làm tròn cho giá trị âm/nửa đơn vị.

Không dùng CAST sang integer để che sai số hoặc ép một phép đo liên tục thành giá trị chính xác giả tạo. Giữ `DOUBLE` cho nhiệt độ, áp suất, điện áp hoặc latency khi phần thập phân có ý nghĩa.

### 3.4. CAST số sang BOOLEAN

InfluxDB SQL hỗ trợ chuyển đổi:

- Chuỗi `'true'`, `'t'`, `'1'` (không phân biệt hoa/thường với true/t) thành `TRUE`.
- Chuỗi `'false'`, `'f'`, `'0'` thành `FALSE`.
- Số nguyên dương khác 0 thành `TRUE`; số 0 thành `FALSE`.

Ví dụ:

```sql
SELECT
    'true'::BOOLEAN AS enabled_from_text,
    '0'::BOOLEAN AS disabled_from_text,
    1::BOOLEAN AS enabled_from_number,
    0::BOOLEAN AS disabled_from_number;
```

Không chuyển một cột số đo như `temperature_c` sang boolean chỉ để kiểm tra “có dữ liệu hay không”. Dùng `IS NULL`/`IS NOT NULL` cho sự hiện diện của giá trị và dùng phép so sánh số cho ngưỡng nghiệp vụ.

### 3.5. CAST sang TIMESTAMP: đặc biệt chú ý đơn vị epoch

InfluxDB 3 Core hỗ trợ chuyển chuỗi ngày giờ sang `TIMESTAMP`, với định dạng RFC3339/RFC3339-like được tài liệu mô tả. Ví dụ:

```sql
SELECT
    '2026-12-07T08:30:00Z'::TIMESTAMP AS event_time,
    CAST('2026-12-07 08:30:00' AS TIMESTAMP) AS local_style_time;
```

Khi chuyển số nguyên sang timestamp, **đơn vị khác nhau theo signedness**:

| Giá trị đầu vào | Cách hiểu khi CAST sang TIMESTAMP |
|---|---|
| `BIGINT` có dấu | Unix timestamp tính bằng giây |
| `BIGINT UNSIGNED` | Unix timestamp tính bằng nanosecond |
| Cột `time` của InfluxDB | Timestamp nanosecond; `time::BIGINT` cho số nanosecond epoch |

Ví dụ chuyển epoch giây:

```sql
SELECT
    CAST(1796632200 AS BIGINT)::TIMESTAMP AS time_from_seconds;
```

Ví dụ chuyển epoch nanosecond:

```sql
SELECT
    1796632200000000000::BIGINT UNSIGNED::TIMESTAMP AS time_from_nanoseconds;
```

Có thể dùng hàm `to_timestamp_seconds()`, `to_timestamp_millis()`, `to_timestamp_micros()` hoặc `to_timestamp_nanos()` khi đơn vị nguồn đã biết rõ:

```sql
SELECT
    to_timestamp_seconds(1796632200) AS from_seconds,
    to_timestamp_nanos(1796632200000000000) AS from_nanoseconds;
```

**Lỗi nguy hiểm:** lấy một số epoch nanosecond, CAST trực tiếp thành signed `BIGINT`, rồi CAST tiếp thành `TIMESTAMP`. SQL sẽ hiểu signed integer là giây, làm thời điểm sai lệch cực lớn. Với nanosecond epoch, dùng `BIGINT UNSIGNED` trước `TIMESTAMP` hoặc hàm `to_timestamp_nanos()`.

### 3.6. Kiểm tra kiểu dữ liệu thực tế

InfluxDB 3 Core cung cấp `arrow_typeof()` để xem Arrow type của biểu thức:

```sql
SELECT
    arrow_typeof(temperature_c) AS temperature_type,
    arrow_typeof(relay_on) AS relay_type,
    arrow_typeof(time) AS time_type
FROM environment
LIMIT 1;
```

Nếu cần ép sang một Arrow type cụ thể, có `arrow_cast(expression, datatype)`. Trong truy vấn SQL thông thường, ưu tiên CAST sang SQL type như `DOUBLE`, `BIGINT`, `BOOLEAN` hoặc `TIMESTAMP`; chỉ dùng `arrow_cast()` khi thực sự cần định danh Arrow type.

## 4. NULL là gì trong dữ liệu chuỗi thời gian?

NULL biểu thị **không có giá trị để đánh giá**. Trong một table có nhiều field columns, một point có thể không ghi mọi field. Ví dụ point nhiệt độ không có độ ẩm sẽ có `humidity_pct` là NULL trong hàng tương ứng.

Các trường hợp dễ bị nhầm:

| Giá trị | Ý nghĩa | Có phải NULL? |
|---|---|---|
| `0` | Một giá trị số bằng không | Không |
| `FALSE` | Trạng thái boolean tắt/sai | Không |
| `''` | Chuỗi rỗng | Không |
| `'unknown'` | Chuỗi có nội dung unknown | Không |
| `NULL` | Không có giá trị/không xác định | Có |
| `NaN` | Giá trị đặc biệt của số thực | Không phải SQL NULL |

Ví dụ:

```sql
SELECT
    0 IS NULL AS zero_is_null,
    FALSE IS NULL AS false_is_null,
    '' IS NULL AS empty_string_is_null,
    NULL IS NULL AS null_is_null;
```

Chỉ biểu thức cuối trả `TRUE`. Nếu cảm biến gửi nhiệt độ đúng bằng 0°C, đó vẫn là một phép đo có giá trị. Nếu cảm biến không gửi field nhiệt độ, đó mới là trường hợp thiếu giá trị.

### 4.1. Phân biệt thiếu field và giá trị mặc định

Giả sử một thiết bị chỉ gửi `temperature_c`, còn thiết bị khác gửi cả `temperature_c` và `humidity_pct`. Khi truy vấn chung:

```sql
SELECT
    time,
    device,
    temperature_c,
    humidity_pct
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
ORDER BY time;
```

Các hàng không có độ ẩm sẽ có `humidity_pct = NULL`. Không dùng `COALESCE(humidity_pct, 0)` trừ khi nghiệp vụ quy định rõ “không gửi độ ẩm” phải được hiểu là 0%. Trong đa số trường hợp, 0% là một phép đo khác hoàn toàn với việc không có phép đo.

### 4.2. Kiểm tra NULL

Dùng:

```sql
SELECT *
FROM environment
WHERE humidity_pct IS NULL;
```

và:

```sql
SELECT *
FROM environment
WHERE humidity_pct IS NOT NULL;
```

Không viết `humidity_pct = NULL` hoặc `humidity_pct <> NULL`. So sánh bằng/khác với NULL không cho kết quả boolean thông thường; hãy dùng `IS NULL` và `IS NOT NULL`.

## 5. Logic ba giá trị: TRUE, FALSE và UNKNOWN

Trong SQL, một điều kiện so sánh có thể trả về:

- `TRUE`: biểu thức được xác nhận đúng.
- `FALSE`: biểu thức được xác nhận sai.
- `UNKNOWN`: không thể xác định đúng/sai vì ít nhất một toán hạng là NULL.

Ví dụ:

```sql
SELECT
    26.4 > 25 AS known_true,
    20 > 25 AS known_false,
    NULL > 25 AS unknown_result;
```

`NULL > 25` không phải false. Nó là unknown, vì không có giá trị để so sánh.

### 5.1. Bảng chân trị AND và OR

Ký hiệu `U` là `UNKNOWN`:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | U | U | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | U | FALSE | U |
| U | TRUE | U | TRUE |
| U | FALSE | FALSE | U |
| U | U | U | U |

Với `NOT`:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| U | U |

Một điều kiện chứa NULL có thể vẫn được xác định nhờ toán hạng còn lại. Ví dụ `FALSE AND UNKNOWN` chắc chắn là false; `TRUE OR UNKNOWN` chắc chắn là true. Nhưng `TRUE AND UNKNOWN` vẫn unknown.

### 5.2. WHERE chỉ giữ hàng có điều kiện TRUE

Giả sử:

| device | temperature_c |
|---|---:|
| sensor-01 | 26 |
| sensor-02 | 31 |
| sensor-03 | NULL |

Truy vấn:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30;
```

Kết quả chỉ có `sensor-01`:

- `26 < 30` là TRUE, hàng được giữ.
- `31 < 30` là FALSE, hàng bị loại.
- `NULL < 30` là UNKNOWN, hàng cũng bị loại.

Điều đó không chứng minh `sensor-03` có nhiệt độ từ 30°C trở lên. Hệ thống chỉ không biết giá trị nhiệt độ của hàng này.

Nếu yêu cầu là “lấy tất cả thiết bị chưa vượt 30°C, bao gồm cả thiết bị chưa có số đo”, phải viết rõ:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30
   OR temperature_c IS NULL;
```

Nếu yêu cầu là “chỉ lấy thiết bị đã có phép đo và chưa vượt 30°C”, dùng:

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c IS NOT NULL
  AND temperature_c < 30;
```

Hai truy vấn trả lời hai câu hỏi khác nhau. Hãy quyết định rõ cách xử lý dữ liệu thiếu thay vì để NULL bị loại ngầm.

### 5.3. NOT và lỗi thường gặp với NOT IN

`NOT` đảo TRUE/FALSE nhưng không biến UNKNOWN thành TRUE:

```sql
SELECT device, temperature_c
FROM environment
WHERE NOT (temperature_c > 30);
```

Hàng có `temperature_c = NULL` vẫn bị loại vì `NOT UNKNOWN` vẫn là UNKNOWN.

Một bẫy khác là `NOT IN` khi danh sách hoặc subquery có NULL:

```sql
-- Giả sử danh sách có một giá trị NULL:
SELECT *
FROM environment
WHERE device NOT IN ('sensor-01', NULL);
```

Với một device không khớp `sensor-01`, phép so sánh còn lại với NULL tạo UNKNOWN; kết quả `NOT IN` có thể là UNKNOWN và hàng không được giữ. Nếu danh sách loại trừ được lấy từ bảng khác, hãy lọc NULL khỏi danh sách hoặc dùng `NOT EXISTS` với điều kiện nối tường minh.

## 6. So sánh NULL một cách an toàn

Ngoài `IS NULL` và `IS NOT NULL`, InfluxDB 3 Core hỗ trợ:

- `IS DISTINCT FROM`: so sánh null-safe, trả TRUE/FALSE.
- `IS NOT DISTINCT FROM`: tương đương bằng nhau theo cách null-safe.

Ví dụ:

```sql
SELECT
    0 IS DISTINCT FROM NULL AS zero_vs_missing,
    NULL IS DISTINCT FROM NULL AS missing_vs_missing,
    NULL IS NOT DISTINCT FROM NULL AS both_missing;
```

Kết quả:

| zero_vs_missing | missing_vs_missing | both_missing |
|---|---|---|
| TRUE | FALSE | TRUE |

Khác với `=`, `IS NOT DISTINCT FROM` xem hai NULL là tương đương trong phép so sánh. Dùng khi đối chiếu hai cột nullable và muốn kết quả luôn là TRUE/FALSE thay vì UNKNOWN.

## 7. Hàm xử lý NULL: COALESCE, NULLIF và CASE

### 7.1. COALESCE: lấy giá trị không NULL đầu tiên

`COALESCE(a, b, c)` trả về biểu thức đầu tiên khác NULL. Nếu tất cả đều NULL, kết quả là NULL.

Ví dụ:

```sql
SELECT
    device,
    coalesce(humidity_pct, fallback_humidity_pct) AS humidity_for_report
FROM environment;
```

Nếu độ ẩm đo chính không có, query dùng giá trị dự phòng. Chỉ làm vậy nếu fallback có nguồn gốc và ý nghĩa rõ ràng. Nếu không có dữ liệu thay thế đáng tin cậy, giữ NULL sẽ trung thực hơn.

Đặt giá trị mặc định để hiển thị:

```sql
SELECT
    device,
    coalesce(status_text, 'not_reported') AS status_for_display
FROM device_status;
```

`COALESCE` không ghi giá trị mặc định trở lại dữ liệu gốc; nó chỉ thay cách biểu diễn trong kết quả query.

### 7.2. NULLIF: biến một giá trị thành NULL khi bằng giá trị so sánh

`NULLIF(a, b)` trả NULL nếu `a = b`; nếu khác nhau, trả `a`.

Một ứng dụng phổ biến là tránh chia cho 0:

```sql
SELECT
    successful_requests,
    total_requests,
    successful_requests::DOUBLE
        / NULLIF(total_requests, 0) AS success_ratio
FROM service_metrics;
```

Nếu `total_requests = 0`, mẫu số thành NULL và tỷ lệ không được tính thành một con số sai. Kết quả NULL cho biết tỷ lệ không xác định trong trường hợp không có request.

### 7.3. CASE WHEN: phân loại có xét NULL

Ví dụ phân loại nhiệt độ:

```sql
SELECT
    device,
    temperature_c,
    CASE
        WHEN temperature_c IS NULL THEN 'missing'
        WHEN temperature_c >= 80 THEN 'critical'
        WHEN temperature_c >= 65 THEN 'warning'
        ELSE 'normal'
    END AS temperature_state
FROM environment;
```

Đặt nhánh `IS NULL` trước để dữ liệu thiếu có trạng thái riêng. Trong `CASE WHEN`, nhánh chỉ được chọn khi điều kiện là TRUE; điều kiện UNKNOWN không được xem là TRUE và sẽ tiếp tục xét nhánh tiếp theo.

Không viết:

```sql
CASE
    WHEN temperature_c < 65 THEN 'normal'
    ELSE 'warning'
END
```

nếu muốn tách dữ liệu thiếu thành một trạng thái riêng. Với `temperature_c = NULL`, điều kiện `< 65` là UNKNOWN và query rơi vào `ELSE 'warning'`, khiến cảm biến mất dữ liệu bị gắn nhãn cảnh báo nhiệt độ.

## 8. NULL trong phép tính và hàm tổng hợp

### 8.1. Phép tính số thường lan truyền NULL

Nếu một toán hạng cần thiết là NULL, kết quả biểu thức thường là NULL:

```sql
SELECT
    temperature_c + calibration_offset AS calibrated_temperature
FROM environment;
```

Nếu `calibration_offset` là NULL, không thể tính nhiệt độ đã hiệu chỉnh. Không tự thay offset bằng 0 nếu chưa xác nhận quy ước “không có offset” đồng nghĩa “offset bằng 0”.

Nếu nghiệp vụ cho phép mặc định offset bằng 0:

```sql
SELECT
    temperature_c + coalesce(calibration_offset, 0.0)
        AS calibrated_temperature
FROM environment;
```

Hãy giữ một cột/cờ thể hiện offset có được cung cấp hay không nếu điều đó quan trọng cho audit.

### 8.2. COUNT trong InfluxDB 3 Core

Đây là điểm cần đọc đúng tài liệu InfluxDB 3 Core. Tài liệu hiện tại mô tả `count(expression)` là đếm số hàng trong cột được chỉ định và **bao gồm cả giá trị NULL**. Muốn đếm riêng những hàng có giá trị, lọc NULL trong `WHERE`:

```sql
-- Đếm mọi hàng trong khoảng
SELECT COUNT(*) AS row_count
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z';

-- Đếm hàng có nhiệt độ
SELECT COUNT(*) AS temperature_present_count
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL;
```

Không mặc định `COUNT(column)` của InfluxDB 3 Core giống cách đếm non-NULL trong mọi SQL engine khác. Đọc tài liệu aggregate của đúng engine/edition trước khi dùng kết quả count làm chỉ số chất lượng dữ liệu.

### 8.3. AVG và SUM không thay thế kiểm tra độ phủ dữ liệu

Một giá trị trung bình có thể trông hợp lý dù một phần lớn thiết bị không gửi dữ liệu. Khi phân tích metrics, nên xem đồng thời:

- Số hàng trong khoảng thời gian.
- Số hàng có field quan tâm.
- Số thiết bị có dữ liệu.
- Giá trị trung bình/cực trị.

Ví dụ đếm số hàng có nhiệt độ:

```sql
SELECT
    site,
    COUNT(*) AS rows_with_temperature
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site;
```

Nếu cần đếm số thiết bị riêng biệt, dùng hàm distinct/aggregate phù hợp với phiên bản; đừng suy số thiết bị từ số point vì một thiết bị có thể gửi nhiều point trong cùng khoảng.

## 9. Ví dụ thực hành: chuẩn hóa và lọc telemetry

### Tình huống

Một gateway cũ ghi nhiệt độ vào field `temperature_text` dưới dạng chuỗi. Một số hàng có số hợp lệ như `'26.4'`, `'27.1'`, một số hàng chứa `'sensor_error'`, một số hàng không có field. Gateway mới đã ghi `temperature_c` dạng số thực. Dashboard cần một cột nhiệt độ số thống nhất và phải nhận diện hàng thiếu dữ liệu.

### 9.1. Kiểm tra kiểu và số lượng dữ liệu

```sql
SELECT
    arrow_typeof(temperature_text) AS legacy_type,
    arrow_typeof(temperature_c) AS current_type
FROM environment
LIMIT 1;
```

Sau đó kiểm tra các hàng thiếu:

```sql
SELECT time, device, temperature_text
FROM environment
WHERE temperature_text IS NULL
ORDER BY time DESC
LIMIT 20;
```

### 9.2. Chuyển chuỗi số hợp lệ sang DOUBLE

```sql
SELECT
    time,
    device,
    CAST(temperature_text AS DOUBLE) AS temperature_c
FROM environment
WHERE temperature_text IS NOT NULL
  AND temperature_text ~ '^[+-]?[0-9]+([.][0-9]+)?$'
ORDER BY time DESC
LIMIT 100;
```

Query chỉ chọn chuỗi số theo pattern đơn giản. Hàng NULL và `sensor_error` không được đưa vào phép CAST. Nếu chuỗi có scientific notation hoặc format khác, hãy cập nhật regex/logic làm sạch tương ứng.

### 9.3. Kết hợp dữ liệu cũ và mới

Nếu hai cột có cùng đơn vị và ý nghĩa, có thể ưu tiên giá trị mới rồi dùng giá trị legacy khi mới không có:

```sql
SELECT
    time,
    device,
    coalesce(
        temperature_c,
        CASE
            WHEN temperature_text ~ '^[+-]?[0-9]+([.][0-9]+)?$'
            THEN CAST(temperature_text AS DOUBLE)
            ELSE NULL
        END
    ) AS normalized_temperature_c
FROM environment
ORDER BY time DESC
LIMIT 100;
```

Trước khi dùng query này, kiểm tra cả hai cột có đơn vị Celsius, cùng cách hiệu chuẩn và cùng ý nghĩa đo. `COALESCE` chỉ giải quyết giá trị NULL; nó không tự phát hiện sai đơn vị, sai scale hoặc dữ liệu lỗi nhưng vẫn là số.

## 10. Những bẫy thường gặp khi dùng CAST và NULL

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| CAST chuỗi sang số làm query lỗi | Có giá trị không phải số hoặc vượt miền kiểu | Lọc/chuẩn hóa chuỗi trước CAST; kiểm tra miền giá trị |
| Số thực bị mất phần thập phân | CAST sang `BIGINT` cắt phần thập phân | Giữ `DOUBLE` hoặc dùng `ROUND()` nếu cần làm tròn |
| Số thực mất độ chính xác | CAST `DOUBLE` sang `FLOAT` 32-bit | Dùng `DOUBLE` cho dữ liệu cần độ chính xác |
| Counter lớn bị âm hoặc overflow | Chọn sai signed/unsigned hoặc vượt miền | Kiểm tra miền và dùng `BIGINT UNSIGNED` khi phù hợp |
| Timestamp lệch rất xa | Nhầm epoch seconds với nanoseconds | Signed integer sang TIMESTAMP là giây; unsigned là nanosecond |
| Hàng có nhiệt độ NULL biến mất | Điều kiện `temperature_c < ...` trả UNKNOWN | Thêm `OR temperature_c IS NULL` nếu cần giữ hàng thiếu |
| `temperature_c = NULL` không tìm được hàng | Dùng toán tử bằng thay cho kiểm tra NULL | Dùng `IS NULL` |
| Hàng thiếu bị phân loại thành warning | CASE không có nhánh NULL; UNKNOWN rơi xuống ELSE | Kiểm tra `IS NULL` trước các ngưỡng |
| Chia cho 0 | Mẫu số có thể bằng 0 | Dùng `NULLIF(denominator, 0)` |
| Tỷ lệ bị tính thành 0 khi không có mẫu | Dùng COALESCE thay NULL bằng 0 không đúng nghĩa | Giữ NULL hoặc thêm trạng thái không xác định |
| `NOT IN` bỏ mất nhiều hàng | Danh sách/subquery chứa NULL | Loại NULL khỏi tập loại trừ hoặc dùng `NOT EXISTS` |
| COUNT khác kỳ vọng | Giả định COUNT(column) luôn bỏ NULL | Theo tài liệu InfluxDB 3 Core, lọc `IS NOT NULL` để đếm giá trị có mặt |
| Trung bình trông ổn dù thiếu nhiều cảm biến | Chỉ xem aggregate, không xem độ phủ | Theo dõi số hàng/thiết bị có dữ liệu cùng aggregate |
| Chuỗi rỗng bị xem là NULL | Nhầm `''` với NULL | Kiểm tra riêng `column = ''` và `column IS NULL` |

## 11. Quy tắc thiết kế và vận hành

1. **Chọn kiểu ngay ở nguồn ingest.** Nhiệt độ nên được ghi là số thực; trạng thái relay là boolean; mã thiết bị là chuỗi/tag. CAST trong query là công cụ chuyển đổi, không nên là cách sửa schema liên tục.
2. **Dùng DOUBLE cho phép đo cần độ chính xác.** `FLOAT` trong InfluxDB SQL là 32-bit, khác một số hệ SQL coi FLOAT là double precision.
3. **Tách signed và unsigned.** Counter không âm có thể dùng unsigned; delta hoặc số hiệu chỉnh có thể âm cần signed.
4. **Giữ timestamp là TIMESTAMP.** Lọc thời gian trực tiếp trên cột `time`; chỉ CAST sang integer khi cần phân tích epoch hoặc tích hợp định dạng khác.
5. **Không thay NULL bằng zero tùy tiện.** Giá trị thiếu và số đo bằng 0 là hai trạng thái khác nhau.
6. **Viết rõ điều kiện NULL.** Khi lọc ngưỡng, quyết định có giữ hàng thiếu hay không.
7. **Dùng COALESCE có căn cứ.** Chỉ thay NULL bằng fallback có ý nghĩa nghiệp vụ.
8. **Kiểm tra kiểu sau khi chuyển đổi.** Dùng `arrow_typeof()` và đối chiếu một số hàng mẫu.
9. **Cẩn thận với COUNT.** Kiểm tra hành vi của đúng engine; InfluxDB 3 Core docs hiện mô tả count bao gồm NULL.
10. **Kiểm tra phiên bản và edition.** InfluxDB 3 Core SQL dựa trên DataFusion; cú pháp/hàm/kiểu có thể khác giữa Core, Enterprise, Cloud và các thế hệ InfluxDB.

## 12. Bài tập tự luyện và đáp án

### Bài A — Chọn kiểu dữ liệu

Chọn kiểu SQL phù hợp cho các cột:

| Dữ liệu | Kiểu gợi ý | Lý do |
|---|---|---|
| Nhiệt độ `27.35` | `DOUBLE` | Giữ độ chính xác số thực |
| Số lần khởi động `1200` | `BIGINT` | Số nguyên có thể tăng |
| Bộ đếm byte không âm rất lớn | `BIGINT UNSIGNED` | Miền unsigned lớn hơn |
| Relay đang bật/tắt | `BOOLEAN` | Hai trạng thái |
| Tên dây chuyền | `STRING` | Nhãn văn bản |
| Thời điểm point | `TIMESTAMP` | Thời điểm nanosecond |

### Bài B — Chuyển kiểu

Viết biểu thức chuyển chuỗi `'230.75'` sang số thực 64-bit và số thực `230.75` sang integer.

**Đáp án:**

```sql
SELECT
    CAST('230.75' AS DOUBLE) AS voltage_double,
    CAST(230.75 AS BIGINT) AS voltage_integer;
```

Kết quả integer là `230` vì CAST cắt phần thập phân.

### Bài C — Epoch

Một nguồn gửi `1704067200` là Unix seconds. Một nguồn khác gửi `1704067200000000000` là Unix nanoseconds. Chuyển cả hai sang timestamp.

**Đáp án:**

```sql
SELECT
    1704067200::BIGINT::TIMESTAMP AS from_seconds,
    1704067200000000000::BIGINT UNSIGNED::TIMESTAMP AS from_nanoseconds;
```

### Bài D — Logic ba giá trị

Một hàng có `temperature_c = NULL`. Xác định kết quả:

| Biểu thức | Kết quả |
|---|---|
| `temperature_c > 30` | UNKNOWN |
| `temperature_c = 0` | UNKNOWN |
| `temperature_c IS NULL` | TRUE |
| `NOT (temperature_c > 30)` | UNKNOWN |
| `(temperature_c > 30) OR temperature_c IS NULL` | TRUE |

### Bài E — Lọc dữ liệu thiếu

Viết query lấy tất cả thiết bị có nhiệt độ dưới 30°C hoặc chưa gửi nhiệt độ.

**Đáp án:**

```sql
SELECT device, temperature_c
FROM environment
WHERE temperature_c < 30
   OR temperature_c IS NULL;
```

### Bài F — Tránh chia cho 0

Viết query tính tỷ lệ lỗi `failed_requests / total_requests`, nhưng trả NULL khi không có request.

**Đáp án:**

```sql
SELECT
    failed_requests::DOUBLE
        / NULLIF(total_requests, 0) AS error_ratio
FROM service_metrics;
```

## 13. Checklist trước khi đưa SQL vào production

- [ ] Đã xác định đúng edition/phiên bản InfluxDB và SQL engine đang chạy.
- [ ] Đã kiểm tra kiểu dữ liệu thực tế của field/tag/time.
- [ ] Literal chuỗi dùng nháy đơn; identifier đặc biệt/case-sensitive dùng nháy kép.
- [ ] Đã phân biệt `FLOAT` 32-bit và `DOUBLE` 64-bit.
- [ ] Đã chọn `BIGINT` hoặc `BIGINT UNSIGNED` theo miền giá trị.
- [ ] CAST chỉ thực hiện sau khi xác minh dữ liệu nguồn và miền kiểu đích.
- [ ] CAST timestamp đã xác định epoch seconds hay nanoseconds.
- [ ] Đã dùng `IS NULL`/`IS NOT NULL`, không so sánh `= NULL`.
- [ ] Đã quyết định rõ hàng NULL có được giữ trong WHERE hay không.
- [ ] `CASE` có nhánh riêng cho dữ liệu thiếu khi cần.
- [ ] `COALESCE` chỉ dùng fallback có ý nghĩa nghiệp vụ.
- [ ] Đã kiểm tra COUNT theo tài liệu của InfluxDB 3 Core.
- [ ] Đã đối chiếu một số hàng mẫu với nguồn ingest trước khi công bố dashboard.

## Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — kiểu SQL, Arrow mapping, miền integer, FLOAT/DOUBLE, TIMESTAMP và INTERVAL.
2. [InfluxDB 3 Core — Cast values to different types](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/) — `CAST()`, `::`, chuyển chuỗi/số/boolean/timestamp và epoch units.
3. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — literal, identifier, toán tử và cú pháp SQL.
4. [InfluxDB 3 Core — SQL comparison operators](https://docs.influxdata.com/influxdb3/core/reference/sql/operators/comparison/) — phép so sánh và các toán tử NULL-safe `IS DISTINCT FROM`.
5. [InfluxDB 3 Core — SQL conditional functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/conditional/) — `COALESCE`, `NULLIF`, `NVL` và xử lý NULL.
6. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — aggregate, COUNT và các phép tổng hợp.
7. [InfluxDB 3 Core — Miscellaneous SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/misc/) — `arrow_cast()` và `arrow_typeof()`.

**Ghi nhớ:** kiểu dữ liệu quyết định phép toán nào hợp lệ và độ chính xác của kết quả. `CAST()` chuyển đổi biểu thức trong query, không sửa dữ liệu gốc. NULL có nghĩa là không có giá trị để đánh giá; so sánh với NULL tạo UNKNOWN, và WHERE chỉ giữ điều kiện TRUE. Dùng `IS NULL`, `COALESCE`, `NULLIF` và CASE để xử lý thiếu dữ liệu một cách có chủ đích. Với InfluxDB 3 Core, đặc biệt kiểm tra quy tắc COUNT và đơn vị epoch trước khi diễn giải kết quả.
