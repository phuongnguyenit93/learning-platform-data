# Định danh có dấu nháy, alias và tên cột đặc biệt

> **Chương: SQL cơ bản (3.x).** Bài học thuộc module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`, giúp tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB. Nội dung tập trung vào cú pháp SQL của **InfluxDB 3 Core** khi tên database object, measurement/table, tag key hoặc field key có chữ hoa/thường, dấu gạch ngang, khoảng trắng, dấu chấm hay trùng từ khóa SQL. Bài cũng hướng dẫn đặt alias cho cột kết quả, đọc đúng tên cột sau alias và tránh nhầm quy tắc SQL với InfluxQL hoặc Line Protocol.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **identifier** (định danh) với **literal** (giá trị dữ liệu) trong câu SQL.
2. Dùng dấu nháy kép `"..."` để tham chiếu table/column có ký tự đặc biệt, khoảng trắng, từ khóa hoặc phân biệt hoa/thường.
3. Hiểu vì sao identifier không đặt trong dấu nháy đơn như string literal.
4. Giải thích sự khác nhau giữa identifier không đặt dấu nháy và identifier có dấu nháy trong SQL InfluxDB 3 Core.
5. Dùng alias bằng cú pháp `AS 'alias'` hoặc string literal đặt ngay sau biểu thức trong `SELECT`.
6. Phân biệt alias của cột kết quả với tên field/tag đã lưu trong InfluxDB.
7. Kết hợp tên cột đặc biệt với `WHERE`, phép tính, hàm tổng hợp và `GROUP BY`.
8. Đọc lỗi thường gặp do nhầm dấu nháy, sai chữ hoa/thường, alias trùng hoặc tên cột không tồn tại.
9. Phân biệt quy tắc quote của SQL 3 Core với InfluxQL và quy tắc escape khi ghi Line Protocol.

## 2. Identifier và literal là hai thành phần khác nhau

Trong SQL, một câu truy vấn dùng identifier để chỉ đối tượng dữ liệu và literal để biểu diễn giá trị.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Table identifier | Tên measurement/table | `"sensor-data"` |
| Column identifier | Tên field, tag hoặc cột thời gian | `"temperature-c"`, `"site-name"` |
| Alias | Tên hiển thị của cột trong kết quả | `'average temperature'` |
| String literal | Giá trị chuỗi dùng để so sánh | `'hcm'`, `'Kitchen'` |
| Timestamp literal | Giá trị thời gian | `'2026-12-07T00:00:00Z'` |
| Numeric literal | Giá trị số | `28.5`, `100` |

Ví dụ:

```sql
SELECT "temperature-c", "site-name"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "temperature-c" >= 30.0
```

Đọc câu lệnh theo đúng vai trò:

- `"sensor-data"` là tên table.
- `"temperature-c"` và `"site-name"` là tên cột.
- `'hcm'` là giá trị chuỗi của tag.
- `30.0` là giá trị số của field.

Dấu nháy kép và nháy đơn không thể thay thế tùy ý. Trong SQL InfluxDB 3 Core, **dấu nháy kép bao identifier; dấu nháy đơn bao string literal**.

## 3. Quy tắc quote identifier trong InfluxDB 3 Core

InfluxDB 3 Core sử dụng SQL engine Apache Arrow DataFusion. SQL reference khuyến nghị đặt dấu nháy kép quanh identifier, kể cả khi tên có vẻ đơn giản.

### 3.1. Dấu nháy kép cho tên table và column

Ví dụ tên không có ký tự đặc biệt:

```sql
SELECT time, host, temperature_c
FROM sensor_environment
```

Ví dụ có dấu gạch ngang:

```sql
SELECT "temperature-c", "site-name"
FROM "sensor-data"
```

Dấu gạch ngang có ý nghĩa trong biểu thức SQL; nếu không đặt tên cột trong dấu nháy kép, parser có thể diễn giải dấu `-` như phép trừ thay vì một phần của identifier.

Ví dụ có khoảng trắng:

```sql
SELECT "water temperature", "buoy location"
FROM buoy
```

Ví dụ có dấu chấm:

```sql
SELECT "cpu.usage", "memory.available"
FROM "host-metrics"
```

Dấu chấm trong identifier đã quote là một phần của tên cột. Nếu không quote, dấu chấm thường được parser hiểu như dấu phân cách giữa qualifier và column name.

### 3.2. Identifier bắt đầu bằng chữ số

Nếu tên cột bắt đầu bằng số, hãy quote:

```sql
SELECT "1h", "2nd_sensor"
FROM "sensor-data"
```

Đây là cách tham chiếu cột đã tồn tại. Quy tắc quote của query không tự cho phép tạo một table/database có tên vi phạm naming restrictions khi ghi dữ liệu hoặc tạo database.

### 3.3. Từ khóa SQL được dùng làm tên cột

Các từ khóa như `SELECT`, `FROM`, `WHERE`, `GROUP`, `ORDER`, `BY`, `LIMIT`, `CASE` và `AS` có ý nghĩa cú pháp. Nếu schema hiện có dùng một từ khóa làm tên field/tag, phải quote:

```sql
SELECT "order", "group", "select"
FROM "application-metrics"
WHERE "group" = 'checkout'
```

Đừng viết:

```sql
-- Dễ bị parser hiểu là từ khóa hoặc cấu trúc cú pháp.
SELECT order, group
FROM application-metrics
```

Nên tránh đặt tên mới trùng từ khóa. Quote là biện pháp để truy vấn dữ liệu đã có tên như vậy, không phải lý do để cố tình tạo schema khó đọc.

### 3.4. Tên hỗn hợp chữ hoa/thường

InfluxDB 3 Core phân biệt tên được quote với tên không quote:

- Identifier **không quote** không phân biệt hoa/thường khi phân giải tên.
- Identifier **được quote** được phân giải có phân biệt hoa/thường.
- Nếu measurement có hai field `ph` và `pH`, identifier không quote `pH` có thể khớp cả hai.
- Dùng `"pH"` để tham chiếu chính xác field `pH`; dùng `"ph"` để tham chiếu field `ph`.

Ví dụ:

```sql
-- Chọn chính xác field pH có chữ H viết hoa.
SELECT "pH"
FROM "Water"

-- Chọn chính xác field ph viết thường.
SELECT "ph"
FROM "Water"
```

Nếu chỉ viết `SELECT pH FROM Water`, truy vấn có thể khớp nhiều cột cùng tên ký tự nhưng khác kiểu chữ. Hãy quote identifier khi schema có tên hỗn hợp hoặc muốn bảo đảm truy vấn không đổi nghĩa khi thêm field mới.

### 3.5. Quy tắc thực hành: quote nhất quán

Có thể chạy một số truy vấn với identifier không quote nếu tên đơn giản. Tuy nhiên, tài liệu InfluxDB 3 Core khuyến nghị luôn quote identifier. Một phong cách nhất quán giúp:

- Tránh lỗi khi tên có dấu gạch ngang, dấu chấm hoặc từ khóa.
- Bảo toàn đúng chữ hoa/thường.
- Giảm khác biệt giữa query viết hôm nay và query khi schema mở rộng.
- Giúp người đọc nhận ra đâu là tên cột, đâu là giá trị chuỗi.

Ví dụ phong cách nhất quán:

```sql
SELECT
    "time",
    "host",
    "usage_idle"
FROM "host-metrics"
WHERE "environment" = 'production'
  AND "time" >= '2026-12-07T00:00:00Z'
ORDER BY "time" DESC
LIMIT 100
```

## 4. Dấu nháy đơn: string literal và timestamp literal

### 4.1. String literal luôn là giá trị, không phải tên cột

Ví dụ:

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

`'hcm'` là giá trị tag. Nếu viết `"hcm"`, SQL sẽ hiểu đó là identifier/cột tên `hcm`, không phải chuỗi văn bản.

Truy vấn sai thường gặp:

```sql
-- Sai: 'temperature-c' là string literal, không phải column reference.
SELECT 'temperature-c'
FROM "sensor-data"
```

Truy vấn trên không đọc field `temperature-c`; nó chọn một hằng chuỗi. Cách đúng:

```sql
SELECT "temperature-c"
FROM "sensor-data"
```

### 4.2. Timestamp cũng là literal

Giá trị thời gian RFC3339 hoặc RFC3339-like được đặt trong dấu nháy đơn:

```sql
SELECT "time", "temperature-c"
FROM "sensor-data"
WHERE "time" >= '2026-12-07T00:00:00Z'
  AND "time" <  '2026-12-08T00:00:00Z'
```

Không quote Unix epoch integer như string. Nếu cần ép Unix epoch nanosecond thành timestamp, dùng cast theo cú pháp SQL được hỗ trợ, ví dụ:

```sql
SELECT 1796601600000000000::TIMESTAMP
```

### 4.3. Phân biệt giá trị tag và tên tag

Một tag key có thể tên `site-name`, còn tag value là `hcm`. Viết:

```sql
SELECT "site-name", "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Không đặt tag value trong dấu nháy kép để mong parser hiểu đó là string. Cũng không đặt tag key trong dấu nháy đơn.

## 5. Tên cột đặc biệt trong dữ liệu time-series

Trong InfluxDB 3 Core, measurement được biểu diễn như một SQL table; timestamp, tags và fields xuất hiện dưới dạng columns. Vì vậy, tên tag/field trong schema trở thành identifier cần tham chiếu chính xác trong câu SQL.

### 5.1. Field key có dấu gạch ngang

Line protocol có thể biểu diễn field key với dấu gạch ngang mà không cần quote trong SQL write syntax:

```text
sensor-data,site-name=hcm temperature-c=28.4 1796601600000000000
```

Khi truy vấn SQL, dùng dấu nháy kép:

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Không nhầm dấu gạch ngang trong line protocol với dấu nháy kép của SQL. Mỗi ngôn ngữ có quy tắc riêng.

### 5.2. Field key có dấu chấm hoặc khoảng trắng

Nếu schema hiện có các field như `cpu.usage` hoặc `water temperature`, tham chiếu nguyên tên trong dấu nháy kép:

```sql
SELECT
    "cpu.usage",
    "water temperature"
FROM "host-metrics"
WHERE "host-name" = 'web-01'
```

Đừng viết `cpu.usage` không quote khi ý định là một column duy nhất. Dấu chấm không quote có thể được hiểu như dấu phân cách qualifier.

### 5.3. Tên Unicode

SQL reference cho phép quote identifier chứa Unicode. Ví dụ tài liệu dùng tên cột có dấu cách; naming restrictions của InfluxDB 3 cũng mô tả hỗ trợ UTF-8 ở tên table/tag/field theo loại identifier.

Ví dụ truy vấn một field có tên tiếng Việt trong schema đã tồn tại:

```sql
SELECT "nhiệt độ"
FROM "cam-bien"
WHERE "khu vực" = 'hcm'
```

Khi thiết kế schema mới, ưu tiên tên đơn giản, ổn định và tương thích với mọi client/connector. Tên Unicode có thể đọc thuận tiện trong một số môi trường nhưng cần kiểm tra encoding của công cụ ghi, query client, CSV/JSON consumer và dashboard.

### 5.4. Cẩn trọng với tên hệ thống và tiền tố dành riêng

Các cột hệ thống như `time` có ý nghĩa đặc biệt trong InfluxDB. Không tạo tag hoặc field mới có tên xung đột với cột hệ thống. Naming restrictions cũng cảnh báo một số prefix như `_` và `iox_` có thể dành cho nội bộ.

Nếu thấy cột bắt đầu bằng dấu gạch dưới, hãy xác định nó là cột hệ thống hay dữ liệu người dùng trước khi alias, join hoặc dùng trong ứng dụng. Không tự ý đổi tên hoặc giả định mọi tên bắt đầu bằng `_` đều là field bình thường.

## 6. Alias: đổi tên cột trong kết quả SELECT

Alias đặt tên dễ đọc cho một biểu thức hoặc field trong **result set**. Alias không đổi tên field/tag đã ghi trong InfluxDB.

### 6.1. Cú pháp alias của SQL InfluxDB 3 Core

Tài liệu SQL InfluxDB 3 Core hỗ trợ đặt một string literal ngay sau identifier trong `SELECT`, hoặc dùng `AS`:

```sql
-- Có AS:
SELECT
    temp AS 'temperature',
    hum AS 'humidity'
FROM home

-- Không cần AS:
SELECT
    temp 'temperature',
    hum 'humidity'
FROM home
```

Hai cách trên có ý nghĩa tương đương theo tài liệu InfluxDB 3 Core. Dùng `AS` thường dễ đọc hơn khi query có nhiều cột hoặc biểu thức.

### 6.2. Alias cho tên cột có ký tự đặc biệt

Có thể quote identifier đầu vào bằng dấu nháy kép rồi đặt alias string literal:

```sql
SELECT
    "temperature-c" AS 'temperature_c',
    "humidity (%)" AS 'humidity_pct',
    "site-name" AS 'site'
FROM "sensor-data"
```

- `"temperature-c"` là tên field đã lưu.
- `'temperature_c'` là alias hiển thị trong kết quả.
- `"humidity (%)"` là identifier có dấu cách và dấu ngoặc.
- `'humidity_pct'` là nhãn cột mới cho client.

Alias giúp API consumer, dashboard hoặc file export nhận tên cột ổn định, dễ dùng hơn tên gốc.

### 6.3. Alias cho biểu thức và hàm tổng hợp

Alias đặc biệt hữu ích với biểu thức tính toán:

```sql
SELECT
    AVG("temperature-c") AS 'avg_temperature_c',
    MAX("temperature-c") AS 'peak_temperature_c',
    MIN("temperature-c") AS 'lowest_temperature_c'
FROM "sensor-data"
WHERE "time" >= '2026-12-07T00:00:00Z'
  AND "time" <  '2026-12-08T00:00:00Z'
```

Nếu không alias, tên cột kết quả có thể là biểu thức hoặc tên hàm khó sử dụng. Alias tạo nhãn ngắn và nhất quán cho code phía sau.

### 6.4. Alias có dấu cách, đơn vị hoặc Unicode

Alias là string literal, nên có thể dùng nhãn đọc được:

```sql
SELECT
    AVG("temperature-c") AS 'Nhiệt độ trung bình (°C)',
    MAX("temperature-c") AS 'Nhiệt độ cao nhất (°C)'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
```

Đối với dashboard hoặc ứng dụng, alias có đơn vị giúp người xem hiểu giá trị ngay. Tuy nhiên, nếu alias được dùng làm key trong code, nhãn có dấu cách/Unicode có thể khó truy cập hơn. Có thể chọn alias machine-friendly như `avg_temperature_c` ở API rồi để lớp trình bày đổi thành nhãn tiếng Việt.

### 6.5. Alias không thay đổi schema nguồn

Ví dụ:

```sql
SELECT
    "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

Kết quả trả về có cột tên `temperature_c`. Nhưng table `sensor-data` vẫn có field key `temperature-c`. Nếu query tiếp theo đọc table nguồn, vẫn phải tham chiếu `"temperature-c"` trừ khi dữ liệu được ghi lại vào schema mới bằng một thao tác riêng.

Không coi alias là migration, rename field hay thay đổi dữ liệu đã lưu.

### 6.6. Chọn alias ổn định và duy nhất

Khi alias nhiều cột:

- Dùng một quy ước thống nhất, ví dụ snake_case cho API.
- Tránh hai biểu thức có cùng alias.
- Bao gồm đơn vị khi tên có thể gây hiểu nhầm.
- Không đặt alias trùng tên cột khác trong cùng result nếu client cần truy cập không nhập nhằng.
- Kiểm tra đúng tên output trong CSV/JSON trước khi cập nhật dashboard.

Ví dụ:

```sql
SELECT
    "host-name" AS 'host',
    "cpu-usage" AS 'cpu_usage_pct',
    "memory-used" AS 'memory_used_bytes'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '15 minutes'
```

## 7. Tên table và column có qualifier

Khi query nhiều table hoặc có join, qualifier giúp chỉ rõ column thuộc nguồn nào. SQL DataFusion hỗ trợ alias table theo cú pháp SQL thông dụng.

Ví dụ:

```sql
SELECT
    m."cpu-usage" AS 'cpu_usage_pct',
    m."host-name" AS 'host'
FROM "host-metrics" AS m
WHERE m."time" >= now() - INTERVAL '15 minutes'
```

Ở đây `m` là table alias; `m."cpu-usage"` là column được quote trong table đó. Nếu tên column có dấu chấm, dấu gạch ngang hoặc trùng keyword, vẫn quote phần column identifier.

Đừng nhầm table alias với output alias:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Table alias | `FROM "host-metrics" AS m` | Tên ngắn để tham chiếu table trong query. |
| Column alias | `m."cpu-usage" AS 'cpu_usage_pct'` | Tên cột trong result set. |

Nếu query chỉ đọc một table và không cần qualifier, có thể bỏ table alias để câu lệnh gọn hơn.

## 8. Kết hợp identifier đặc biệt với WHERE, GROUP BY và ORDER BY

Tên cột phải được quote nhất quán ở mọi vị trí xuất hiện, không chỉ trong `SELECT`.

### 8.1. WHERE

```sql
SELECT
    "time",
    "temperature-c" AS 'temperature_c'
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "temperature-c" >= 30.0
  AND "time" >= now() - INTERVAL '6 hours'
```

Trong `WHERE`:

- `"site-name"` là identifier.
- `'hcm'` là string literal.
- `"temperature-c"` là identifier.
- `30.0` là numeric literal.
- `"time"` là cột timestamp; `now() - INTERVAL '6 hours'` là biểu thức thời gian.

### 8.2. GROUP BY

```sql
SELECT
    "site-name",
    AVG("temperature-c") AS 'avg_temperature_c'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
GROUP BY "site-name"
```

Identifier được quote trong `GROUP BY` giống như trong `SELECT`. Alias ở `SELECT` dùng để đặt tên output; trong ví dụ này, `GROUP BY` tham chiếu column gốc `"site-name"`.

### 8.3. ORDER BY

```sql
SELECT
    "host-name" AS 'host',
    MAX("cpu-usage") AS 'peak_cpu_pct'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '1 hour'
GROUP BY "host-name"
ORDER BY peak_cpu_pct DESC
LIMIT 10
```

Ví dụ trên sắp xếp theo alias `peak_cpu_pct` trong result. Nếu alias hoặc identifier có ký tự đặc biệt, ưu tiên dùng tên output đơn giản hoặc tham chiếu biểu thức/cột theo cú pháp được SQL engine hỗ trợ. Khi client cần tính tương thích cao, đặt alias machine-friendly rồi xác minh truy vấn trên đúng phiên bản Core.

## 9. Phân biệt SQL quoting với InfluxQL và Line Protocol

InfluxDB 3 Core hỗ trợ SQL và InfluxQL, nhưng quy tắc alias giữa hai ngôn ngữ không hoàn toàn giống nhau.

### 9.1. SQL 3 Core và InfluxQL 3 Core

| Thành phần | SQL 3 Core | InfluxQL 3 Core |
|---|---|---|
| Identifier | Dùng `"identifier"` | Dùng `"identifier"` |
| String literal | Dùng `'value'` | Dùng `'value'` |
| Alias | `AS 'alias'` hoặc string literal sau biểu thức | `AS alias`, quote alias bằng identifier nếu cần |
| Case sensitivity | Không quote: không phân biệt; quote: phân biệt | Identifier theo quy tắc InfluxQL, có phân biệt hoa/thường |
| Query engine | Apache Arrow DataFusion SQL | InfluxQL engine |

Ví dụ SQL:

```sql
SELECT temp AS 'temperature label'
FROM home
```

Ví dụ InfluxQL:

```sql
SELECT temp AS "temperature label"
FROM home
```

Không copy alias syntax từ InfluxQL vào SQL chỉ vì cả hai đều truy vấn InfluxDB 3 Core. Hãy kiểm tra đúng endpoint và query language.

### 9.2. SQL quote không phải Line Protocol escaping

Khi ghi dữ liệu bằng Line Protocol, quy tắc escape ký tự khác với SQL:

```text
sensor-data,site-name=hcm temperature-c=28.4 1796601600000000000
```

Trong Line Protocol, một số ký tự như dấu phẩy, dấu bằng và dấu cách cần escape bằng backslash theo vị trí (table, tag key/value, field key). Khi query SQL, tên cột/table được bao bằng dấu nháy kép.

Không thêm dấu nháy SQL vào Line Protocol để cố tạo identifier. Line Protocol có quy tắc riêng; nếu ghi tên có dấu quote như một phần của tên, ký tự quote có thể trở thành một phần dữ liệu thay vì cú pháp query.

### 9.3. Naming restrictions vẫn áp dụng khi quote

Quote identifier giúp parser nhận đúng tên đã tồn tại; nó không bỏ qua các giới hạn lúc tạo database/table hoặc ghi tag/field. Ví dụ:

- Database name có giới hạn ký tự riêng, không mặc định chấp nhận khoảng trắng hoặc dấu chấm.
- Table, tag key và field key có quy tắc đặt tên và giới hạn hệ thống.
- Một số prefix như `_` hoặc `iox_` có thể dành cho hệ thống.
- Tên có dấu cách hoặc dấu chấm trong ví dụ truy vấn không có nghĩa mọi cách ghi mới đều hợp lệ.

Trước khi tạo schema mới, đọc naming restrictions của đúng phiên bản InfluxDB 3 Core và kiểm tra quy tắc Line Protocol. Đối với dữ liệu đã tồn tại hoặc được ingest từ nguồn tương thích, dùng double quotes đúng cú pháp để truy vấn.

## 10. Ví dụ hoàn chỉnh: truy vấn cảm biến với tên cột đặc biệt

Giả sử table `sensor-data` có các cột:

| Tên cột | Vai trò | Kiểu minh họa |
|---|---|---|
| `time` | Timestamp | Timestamp |
| `site-name` | Tag | String |
| `device-id` | Tag | String |
| `temperature-c` | Field | Float |
| `humidity_pct` | Field | Float |
| `pH` | Field | Float |

Mục tiêu là lấy 100 điểm gần nhất ở site HCM, đổi tên output cho dashboard:

```sql
SELECT
    "time" AS 'timestamp',
    "site-name" AS 'site',
    "device-id" AS 'device',
    "temperature-c" AS 'temperature_c',
    "humidity_pct" AS 'humidity_pct',
    "pH" AS 'ph_value'
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "time" >= now() - INTERVAL '24 hours'
ORDER BY "time" DESC
LIMIT 100
```

Query sử dụng:

- Double quotes cho table và column identifiers.
- Single quotes cho tag value `'hcm'`.
- Alias machine-friendly cho tên output.
- Timestamp range để giới hạn dữ liệu.
- `ORDER BY` và `LIMIT` để sắp xếp và giới hạn kết quả.

Tên field gốc `pH` vẫn được tham chiếu chính xác nhờ quote; output alias `ph_value` giúp ứng dụng tránh xử lý chữ hoa/thường hỗn hợp.

## 11. Ví dụ hoàn chỉnh: metrics hệ thống và alias biểu thức

Giả sử table `host-metrics` chứa `host-name`, `cpu-usage[%]` và `memory.used[bytes]` (các tên cột đặc biệt đã tồn tại trong schema và được phép truy vấn).

```sql
SELECT
    "host-name" AS 'host',
    AVG("cpu-usage[%]") AS 'avg_cpu_usage_pct',
    MAX("memory.used[bytes]") AS 'peak_memory_bytes'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '1 hour'
GROUP BY "host-name"
ORDER BY avg_cpu_usage_pct DESC
LIMIT 20
```

Ví dụ cho thấy:

- Identifier có dấu gạch ngang, dấu ngoặc vuông và dấu chấm được quote.
- Alias không cần giữ nguyên ký tự đặc biệt của tên field.
- `GROUP BY` tham chiếu tag key gốc.
- `ORDER BY` sử dụng output alias đơn giản để sắp xếp.

Nếu schema thực tế không cho phép hoặc chưa có các tên field này, thay bằng tên đã xác nhận từ schema. Ví dụ chỉ minh họa cú pháp truy vấn tên cột đặc biệt; quote không tự tạo ra cột chưa tồn tại.

## 12. Đọc kết quả và xử lý trong ứng dụng

Alias ảnh hưởng tên cột trong result set, do đó code phía sau phải đọc đúng alias đã khai báo.

Ví dụ:

```sql
SELECT
    "temperature-c" AS 'temperature_c',
    "site-name" AS 'site'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '15 minutes'
```

Nếu response dạng CSV, header có thể là:

```csv
temperature_c,site
28.4,hcm
28.7,hcm
```

Nếu response dạng JSON, key của object cũng dựa trên tên cột kết quả/alias theo response format. Client không nên giả định key là tên field gốc khi query đã alias.

Checklist cho ứng dụng:

1. Đồng bộ tên alias giữa SQL và DTO/model phía client.
2. Nếu đổi alias, cập nhật dashboard, parser CSV và test contract.
3. Tránh alias trùng nhau trong cùng SELECT.
4. Dùng alias ổn định thay vì phụ thuộc tên biểu thức tự sinh.
5. Kiểm tra encoding UTF-8 nếu alias chứa tiếng Việt hoặc ký tự Unicode.
6. Kiểm tra tên cột output thực tế trên endpoint và format response đang dùng.

## 13. Xây dựng câu SQL động mà không làm hỏng identifier

Nếu dashboard cho phép người dùng chọn metric, không ghép trực tiếp chuỗi nhập vào làm tên cột. Identifier là một phần cú pháp query; parameter binding thường dành cho **giá trị** trong predicate, không thay thế tùy ý tên table/column.

Dùng mapping ở backend:

```python
FIELD_MAP = {
    "temperature": '"temperature-c"',
    "humidity": '"humidity_pct"',
    "ph": '"pH"',
}

requested_metric = request.args.get("metric", "")
column = FIELD_MAP.get(requested_metric)

if column is None:
    raise ValueError("Metric không được hỗ trợ")

# column chỉ có thể là identifier trong allowlist do server quản lý.
query = (
    f"SELECT {column} AS 'metric_value' "
    'FROM "sensor-data" '
    'WHERE "site-name" = $site '
    'AND "time" >= $start_time'
)
```

Ở đây:

- `column` đến từ allowlist hằng của server, không phải raw input.
- `$site` và `$start_time` là giá trị dữ liệu; dùng parameter binding qua API hỗ trợ.
- Alias `'metric_value'` là nhãn kết quả do server quyết định.

Đây là sự kết hợp giữa identifier allowlist và parameterized query. Đừng dùng một hàm tự quote tên cột rồi coi mọi tên người dùng nhập là an toàn; cần xác thực tên đó có thuộc schema và quyền truy cập của user hay không.

## 14. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `column not found` | Sai chính tả hoặc sai hoa/thường của identifier đã quote | Kiểm tra schema, viết đúng tên và quote. |
| `syntax error near - ` | Tên field có dấu gạch ngang nhưng không quote | Dùng `"temperature-c"`. |
| Kết quả có chuỗi cố định thay vì giá trị field | Dùng single quotes quanh tên cột | Đổi `'temperature-c'` thành `"temperature-c"`. |
| Query trả nhiều field cùng tên gần giống | Identifier không quote và phân giải không phân biệt hoa/thường | Dùng `"pH"` hoặc `"ph"`. |
| `expected identifier` hoặc lỗi parser với `order` | Dùng reserved keyword làm column mà không quote | Dùng `"order"`. |
| Tên cột có dấu chấm bị hiểu như qualifier | Dấu chấm không được quote | Dùng `"cpu.usage"`. |
| Alias không xuất hiện trong response | Alias viết sai cú pháp hoặc client đang đọc tên cột gốc | Dùng `AS 'alias'`, kiểm tra response header/schema. |
| Alias có dấu cách nhưng code không đọc được | Client truy cập key theo tên không đúng | Dùng alias machine-friendly hoặc truy cập key chính xác. |
| Query SQL alias giống cú pháp InfluxQL nhưng lỗi | Copy `AS "alias"` từ InfluxQL | Với SQL Core, dùng `AS 'alias'` theo SQL docs. |
| Quote identifier đúng nhưng write vẫn lỗi | Tên vi phạm naming restriction lúc ingest/create | Kiểm tra naming restrictions và Line Protocol, không chỉ query quoting. |
| JSON request lỗi sau khi thêm dấu nháy kép | Query string chưa được JSON-escape | Dùng JSON serializer hoặc client library. |
| Query động bị sai hoặc có nguy cơ injection | Ghép identifier raw từ request | Dùng allowlist cho identifier và bind parameters cho giá trị. |

### 14.1. Bộ kiểm thử nhỏ cho identifier

Với schema thử có các cột `temperature-c`, `pH`, `order` và `site-name`, thử lần lượt:

```sql
-- 1. Tên có dấu gạch ngang.
SELECT "temperature-c" FROM "sensor-data"

-- 2. Tên hỗn hợp chữ hoa/thường.
SELECT "pH" FROM "sensor-data"

-- 3. Tên trùng từ khóa.
SELECT "order" FROM "sensor-data"

-- 4. Tag key đặc biệt và string literal.
SELECT "site-name" FROM "sensor-data"
WHERE "site-name" = 'hcm'

-- 5. Alias output.
SELECT "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

So sánh output của từng truy vấn với schema thật. Không suy ra tên cột chỉ từ tên measurement hoặc từ ví dụ tài liệu.

## 15. Nguyên tắc đặt tên schema mới

Dù SQL có thể quote nhiều identifier, schema mới vẫn nên dễ truy vấn và tương thích.

1. Dùng chữ thường và underscore, ví dụ `temperature_c`, `device_id`.
2. Tránh khoảng trắng, dấu chấm, dấu quote và từ khóa SQL trong tên mới.
3. Tránh phân biệt chỉ bằng chữ hoa/thường như `ph` và `pH`.
4. Không dùng tên trùng cột hệ thống như `time` cho tag/field.
5. Tránh prefix dành cho hệ thống như `_` hoặc `iox_`.
6. Chọn tên tag/field có đơn vị rõ, ví dụ `temperature_c`, `latency_ms`, `bytes_sent`.
7. Duy trì quy ước giữa các nguồn Telegraf, ứng dụng và dashboard.
8. Dùng alias cho nhãn trình bày thay vì đổi schema chỉ để có tên đẹp trên một báo cáo.

Quote là kỹ năng cần thiết để đọc schema hiện có, còn naming convention tốt giúp phần lớn query không phải xử lý ngoại lệ.

## 16. Bài tập thực hành có lời giải

### Bài tập 1 — Chọn đúng dấu nháy

Schema có table `sensor-data`, field `temperature-c`, tag `site-name` và tag value `hcm`.

**Câu hỏi:** viết query lấy nhiệt độ ở site HCM.

**Lời giải:**

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Identifier dùng double quotes; tag value dùng single quotes.

### Bài tập 2 — Truy vấn field có tên hỗn hợp case

Measurement có cả field `ph` và `pH`. Muốn lấy đúng field `pH`.

**Lời giải:**

```sql
SELECT "pH"
FROM "Water"
```

Identifier không quote có thể khớp các tên khác nhau về case; quote để chọn chính xác.

### Bài tập 3 — Alias cho biểu thức

Yêu cầu tính trung bình `temperature-c` và đặt tên output `avg_temperature_c`.

**Lời giải:**

```sql
SELECT AVG("temperature-c") AS 'avg_temperature_c'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
```

Alias chỉ đổi nhãn cột trong result set, không đổi field gốc.

### Bài tập 4 — Reserved keyword làm tên field

Schema có field `order`. Query sau có vấn đề gì?

```sql
SELECT order FROM "application-metrics"
```

**Đáp án:** `order` có thể bị parser hiểu là từ khóa. Quote identifier:

```sql
SELECT "order"
FROM "application-metrics"
```

### Bài tập 5 — Alias SQL và InfluxQL

Bạn đang viết SQL cho InfluxDB 3 Core và dùng:

```sql
SELECT temp AS "temperature label"
FROM home
```

**Đáp án:** đây là cách quote alias theo phong cách identifier/InfluxQL, không phải cú pháp alias được hướng dẫn cho SQL Core. Dùng:

```sql
SELECT temp AS 'temperature label'
FROM home
```

### Bài tập 6 — Identifier hay literal?

Query:

```sql
SELECT 'site-name', "temperature-c"
FROM "sensor-data"
```

**Câu hỏi:** cột đầu tiên có đọc tag `site-name` không?

**Đáp án:** không. `'site-name'` là string literal. Để đọc tag, dùng `"site-name"`.

### Bài tập 7 — Alias có đổi tên field lưu trữ không?

Query:

```sql
SELECT "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

**Đáp án:** không. `temperature_c` chỉ là tên cột trong kết quả. Field gốc trong table vẫn là `temperature-c`.

## 17. Checklist trước khi đưa query vào ứng dụng

- [ ] Đã xác định query chạy bằng SQL của InfluxDB 3 Core.
- [ ] Đã phân biệt identifier với string/numeric/timestamp literal.
- [ ] Table và column identifier được quote bằng dấu nháy kép khi cần.
- [ ] Không dùng single quotes quanh table hoặc column name.
- [ ] Tên hỗn hợp hoa/thường được quote chính xác.
- [ ] Tên có dấu gạch ngang, khoảng trắng, dấu chấm hoặc ký tự đặc biệt được quote.
- [ ] Reserved keyword được quote hoặc đã đổi tên trong schema.
- [ ] Tên cột đặc biệt được xác nhận có thật trong schema.
- [ ] Alias dùng `AS 'alias'` theo SQL Core.
- [ ] Alias là duy nhất, ổn định và phù hợp với client.
- [ ] Client đọc tên output theo alias thay vì giả định tên field gốc.
- [ ] Không nhầm alias với rename/migration schema.
- [ ] Không copy alias syntax InfluxQL sang SQL.
- [ ] Không nhầm SQL quote với Line Protocol escaping.
- [ ] Identifier động được ánh xạ bằng allowlist; giá trị động được parameterize khi API hỗ trợ.
- [ ] Đã kiểm tra response CSV/JSON và encoding UTF-8 trên đúng phiên bản Core.

## 18. Kết luận

Trong SQL của InfluxDB 3 Core, dấu nháy kép `"..."` xác định identifier, còn dấu nháy đơn `'...'` biểu diễn string literal. Quy tắc này đặc biệt quan trọng với field/tag có dấu gạch ngang, dấu chấm, khoảng trắng, từ khóa SQL hoặc chữ hoa/thường hỗn hợp. Quote đúng giúp parser đọc chính xác tên đối tượng và tránh nhầm tên cột thành biểu thức hay giá trị chuỗi.

Alias dùng `AS 'alias'` để đặt tên dễ sử dụng cho cột kết quả; alias không đổi tên field/tag đã lưu. Luôn phân biệt SQL với InfluxQL và Line Protocol vì mỗi ngôn ngữ có quy tắc quote/escape riêng. Với schema mới, ưu tiên tên ngắn, nhất quán, chữ thường và underscore; dùng quote để truy vấn chính xác các tên đặc biệt đã tồn tại và dùng alias để tạo result set rõ ràng cho ứng dụng.

## Tài liệu tham khảo InfluxData chính thức

1. InfluxDB 3 Core — *SQL reference documentation*, identifiers, quoting, literals và reserved keywords: https://docs.influxdata.com/influxdb3/core/reference/sql/
2. InfluxDB 3 Core — *Perform a basic SQL query*, special column names và alias fields/tags: https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/
3. InfluxDB 3 Core — *Naming restrictions and conventions*, table/tag/field names, case sensitivity và reserved prefixes: https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/
4. InfluxDB 3 Core — *Line protocol reference*, escaping special characters khi ghi dữ liệu: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
5. InfluxDB 3 Core — *InfluxQL basic query*, alias syntax của InfluxQL: https://docs.influxdata.com/influxdb3/core/query-data/influxql/basic-query/
6. InfluxDB 3 Core — *InfluxQL quotation*, identifier và string literal trong InfluxQL: https://docs.influxdata.com/influxdb3/core/reference/influxql/quoting/
7. InfluxDB 3 Core — *Troubleshoot InfluxQL errors*, lỗi dùng single quote cho identifier và reserved keyword: https://docs.influxdata.com/influxdb3/core/query-data/influxql/troubleshoot/
