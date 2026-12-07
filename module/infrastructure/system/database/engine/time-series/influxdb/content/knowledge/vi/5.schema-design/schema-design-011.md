# Các thiết kế sai thường gặp và cách kiểm chứng bằng dữ liệu mẫu

> **Chương:** Thiết kế schema. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học đi từ những lỗi mô hình dữ liệu InfluxDB cho metrics, cảm biến và sự kiện tới quy trình **chứng minh schema đúng bằng dữ liệu mẫu**. Trọng tâm gồm measurement/table, tags, fields, timestamp, cardinality, kiểu dữ liệu, lỗi điểm trùng, Telegraf và kiểm tra vận hành. Ví dụ được tách cho InfluxDB **1.x/InfluxQL**, **OSS 2.x/Flux**, và **3 Core/SQL**.

## 1. Mục tiêu và cách đánh giá

Sau khi học, người học có thể:

1. Đọc một hợp đồng schema để xác định measurement/table, tag key/value, field key/type/unit và timestamp/precision.
2. Phát hiện những kiểu sai phổ biến: nhúng thông tin nguồn vào tên measurement/key, dùng tag/field sai vai trò, cardinality cao trên TSM, trùng key, xung đột kiểu và sai độ chính xác thời gian.
3. Phân biệt đặc điểm **InfluxDB 3 Core**: bảng quá rộng/quá thưa, thứ tự cột lần ghi đầu tiên và việc ghi trùng điểm không bảo đảm last-write-wins.
4. Tạo bộ fixture nhỏ có giá trị đã biết trước, thực hiện write/readback và so **kết quả dự kiến** với query raw/aggregate.
5. Dùng Telegraf để kiểm tra hợp đồng dữ liệu ngay tại pipeline; đặt quality gate trước khi đưa schema vào production.

Một schema tốt phải giúp **trả lời câu hỏi nghiệp vụ bằng truy vấn đơn giản**, giữ được đơn vị và ý nghĩa thời gian, rồi vận hành được dưới tải thật. Quy trình:

~~~mermaid
flowchart TD
  A["Câu hỏi dashboard, metrics, cảnh báo"] --> B["Schema contract: table, tags, fields, time"]
  B --> C["Fixture và kết quả tính trước"]
  C --> D["Write vào database/bucket thử"]
  D --> E["Readback raw + aggregate"]
  E --> F{"Đúng số lượng, giá trị, ngữ nghĩa?"}
  F -- "Chưa" --> G["Phân tích lỗi schema/ingest/query"]
  G --> B
  F -- "Đạt" --> H["Kiểm tra cardinality, latency, retention"]
  H --> I["Duyệt schema và giám sát"]
~~~

## 2. Bản đồ khái niệm và phiên bản

Một điểm line protocol minh họa:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=61.0,healthy=true 1704067200000000000
~~~

| Phần | Vai trò | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **weather** | Measurement trong 1.x/2.x, tương đương table trong 3 Core | Có nhóm đúng các phép đo cùng ngữ nghĩa không? |
| **site, sensor** | Tags định danh/ngữ cảnh, giá trị string | Có thường lọc/nhóm? Có quá nhiều tổ hợp không? |
| **temperature_c, humidity_pct, healthy** | Fields: float, float, boolean | Kiểu/đơn vị có nhất quán? Phép tính mean/max có hợp lệ? |
| **1704067200000000000** | Timestamp ns = 2024-01-01T00:00:00Z | Event time có đúng UTC và precision không? |

Mốc 2024 chỉ dùng để minh họa cú pháp. Đối với lab retention ngắn, cần tạo timestamp gần thời điểm thực hành.

| Đặc điểm | InfluxDB 1.x (OSS/Enterprise) | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Tổ chức dữ liệu | Database + retention policy | Organization + bucket/retention | Database + table/retention |
| Query dùng trong bài | **InfluxQL** | **Flux**, có InfluxQL compatibility với DBRP mapping | **SQL** hoặc InfluxQL; **không hỗ trợ Flux** |
| Engine chính | TSM | TSM | Arrow/DataFusion, Parquet/object storage |
| Tags/fields | Tags indexed; field values không index theo cách tương đương | Tương tự TSM 1.x | Columnar engine khác; xử lý tag cardinality cao tốt hơn đáng kể |
| Schema risk nổi bật | Series cardinality, xung đột kiểu/shard | Series cardinality, thay đổi field/key | Wide/sparse tables, số cột, type conflict, khóa điểm |
| Điểm trùng | Union fields; trường trùng dùng semantics ghi mới của TSM | Union fields; tương tự TSM | Union fields; trường trùng **không có cam kết giá trị ghi sau sẽ thắng** |

Các edition Cloud và Enterprise có thể khác về API, quota, retention và tính năng. Không suy phiên bản chỉ từ port 8086/8181, vì endpoint có thể được thay đổi hoặc cung cấp compatibility API.

## 3. Danh mục 13 thiết kế sai thường gặp

| Mã | Thiết kế sai | Hậu quả | Kiểm tra bằng dữ liệu |
| --- | --- | --- | --- |
| **S01** | Tên measurement/table chứa sensor/site | Nhiều bảng/measurement, khó query tổng | Thêm sensor mới có phải sửa query? |
| **S02** | Tên field/tag key chứa giá trị nguồn | Field explosion, schema rộng | Có thể dùng cùng field temperature_c để AVG? |
| **S03** | Số đo là tag; metadata cần lọc là field | Sai kiểu, query kém thuận tiện | Thử lọc sensor và AVG temperature. |
| **S04** | Tag request_id/UUID ngẫu nhiên mỗi request | Cardinality cao trên 1.x/2.x | Ước tính số tổ hợp, theo dõi index/series. |
| **S05** | Gộp nguồn hoàn toàn khác schema vào một table | Wide/sparse, nhiều NULL trên 3.x | Đếm số cột và tỷ lệ NULL. |
| **S06** | Đổi kiểu field khi ghi | Write error, query không nhất quán | Thử float và string trong table thử riêng. |
| **S07** | Nhầm đơn vị hoặc đổi kiểu viết tag/key | Mean sai, group bị chia đôi | So dữ liệu quy đổi và tên canonical. |
| **S08** | Sai timestamp/precision/timezone | Dữ liệu ở sai thời điểm, vượt retention | Query raw time và so event time. |
| **S09** | Hai event dùng cùng timestamp + tag set | Va chạm khóa/ghi trùng | Viết hai điểm rồi đọc lại. |
| **S10** | Trùng tên tag key và field key | Query mơ hồ; 3 Core báo column conflict | Kiểm tra key uniqueness trước ghi. |
| **S11** | Tự thay dữ liệu mất bằng 0/giá trị cũ | Dashboard và cảnh báo sai | So raw, COUNT, freshness và fill. |
| **S12** | Không xét retention, số điểm/giây và downsampling | Lưu trữ/chi phí và lịch sử không đạt | Sizing và thử query lịch sử. |
| **S13** | Chỉ thử một giá trị đẹp, không có negative fixtures | Sai khi gặp nguồn mới/dữ liệu bẩn | Kiểm thử kiểu, thiếu field, trùng điểm, late arrival. |

Các lỗi có thể xuất hiện đồng thời. Hãy phân biệt **lỗi tính đúng** (nhầm °C/°F, collision, mất điểm) và **lỗi khả năng vận hành** (cardinality, wide table, query latency). Sửa lỗi hiệu năng không được làm đổi ngữ nghĩa phép đo.

## 4. Hợp đồng schema tham chiếu

Bối cảnh: hai cảm biến **th-07**, **th-08** ở site **hn-01**, đo nhiệt độ và độ ẩm mỗi **10 giây**. Dashboard cần lọc theo sensor, tính mean/max nhiệt độ và phát hiện sensor im lặng.

| Thuộc tính | Kiểu | Quy tắc |
| --- | --- | --- |
| measurement/table **schema_lab_weather** | Tên cố định | Chỉ nhóm các mẫu cùng loại môi trường. |
| **site** | Tag string | Mã canonical viết thường, ví dụ hn-01. |
| **sensor** | Tag string | Mã nguồn đo ổn định, được dùng GROUP BY/filter. |
| **temperature_c** | Field float, °C | Không đổi thành string hoặc °F giữa các mẫu. |
| **humidity_pct** | Field float, % | Có phép kiểm tra miền giá trị phù hợp với thiết bị. |
| **healthy** | Field boolean | false là một phép đo trạng thái, không phải missing. |
| **time** | Unix UTC, precision chỉ định | Timestamp lúc đo; theo dõi riêng ingest lag. |

Đây là **hợp đồng ứng dụng**, InfluxDB không tự kiểm tra toàn bộ quy tắc như nhiệt độ hợp lý hay sensor có thuộc inventory. Những kiểm tra đó cần ở producer/Telegraf/pipeline.

Ví dụ cách đặt tên:

~~~text
# Không nên: measurement biến đổi theo sensor
weather_hn01_th07 temperature_c=25.0
weather_hn01_th08 temperature_c=28.0

# Nên: measurement ổn định, nguồn là tag
weather,site=hn-01,sensor=th-07 temperature_c=25.0
weather,site=hn-01,sensor=th-08 temperature_c=28.0
~~~

Dòng chú thích bắt đầu bằng **#** chỉ để giải thích; không gửi chúng cùng payload line protocol.

## 5. Fixture chuẩn: sáu điểm và đáp án tính trước

Dữ liệu mẫu có hai sensor, ba mốc **T0 = now − 30s**, **T1 = now − 20s**, **T2 = now − 10s**:

| Mốc | Sensor | temperature_c | humidity_pct | healthy |
| --- | --- | ---: | ---: | --- |
| T0 | th-07 | 24.0 | 60.0 | true |
| T1 | th-07 | 26.0 | 61.0 | true |
| T2 | th-07 | 25.0 | 62.0 | true |
| T0 | th-08 | 27.0 | 65.0 | true |
| T1 | th-08 | 29.0 | 66.0 | true |
| T2 | th-08 | 28.0 | 67.0 | false |

**Kết quả phải khớp:** tổng **6 điểm**, **2 sensor**, mỗi sensor **3 điểm**; mean th-07 = **25.0 °C**, mean th-08 = **28.0 °C**, mean toàn nhóm = **26.5 °C**. Min = **24.0 °C**, max = **29.0 °C**; có đúng **một healthy=false**. Ba field trên cùng một điểm không có nghĩa đó là ba phép đo thời gian khác nhau.

Chỉ thực hành trên một **database/bucket riêng tên schema_lab** và measurement/table mới tên **schema_lab_weather**. Nếu chạy lại nhiều lượt trong 10 phút, COUNT sẽ vượt 6. Tạo môi trường thử riêng cho lần chạy mới hoặc chọn khoảng thời gian riêng; không xóa dữ liệu production.

### 5.1. Tạo payload với timestamp gần hiện tại

Các lệnh sau dùng **Bash/POSIX shell**; PowerShell yêu cầu cách tính Unix time và biến tương ứng. Precision là **giây**, được đặt tường minh khi ghi:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30))
T1=$((NOW - 20))
T2=$((NOW - 10))

cat <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

Việc dùng timestamp khác nhau cho từng lần đo giúp tránh vô tình đụng khóa điểm. Nếu **bỏ timestamp**, server thường gắn giờ nhận; không thể suy chắc thứ tự ba mẫu từ thứ tự dòng gửi trong một batch.

## 6. Ghi fixture vào đúng phiên bản

Chọn **một** nhánh; không dùng Flux trên 3 Core hoặc SQL 3 Core trên TSM 1.x. Database/bucket lab phải được tạo sẵn với retention đủ để chứa dữ liệu gần hiện tại.

### 6.1. InfluxDB 1.x — API v1

Giả định database **schema_lab** tồn tại, server 1.x ở cổng 8086, cấu hình auth phù hợp. Lệnh Bash:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
curl -sS -i -X POST \
  "http://localhost:8086/write?db=schema_lab&precision=s" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

Nếu server yêu cầu xác thực, thêm thông tin theo cơ chế đúng của cài đặt, không nhúng mật khẩu vào repository.

### 6.2. InfluxDB OSS 2.x — API /api/v2/write

Giả định **organization training**, **bucket schema_lab**, biến môi trường **INFLUX_TOKEN** có quyền ghi, server 2.x ở 8086:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
curl -sS -i -X POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=schema_lab&precision=s" \
  -H "Authorization: Token $INFLUX_TOKEN" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

HTTP **204** thường là phản hồi chấp nhận ghi thành công. Phải kiểm chứng bằng query raw sau đó; lỗi token, org/bucket hoặc thời gian vẫn có thể khiến dashboard trông như thiếu dữ liệu.

### 6.3. InfluxDB 3 Core — CLI

Giả định InfluxDB 3 Core ở 8181, database schema_lab đã tạo, **INFLUXDB3_TOKEN** có quyền ghi:

~~~bash
NOW=$(date -u +%s)
T0=$((NOW - 30)); T1=$((NOW - 20)); T2=$((NOW - 10))
influxdb3 write --database schema_lab \
  --host http://localhost:8181 \
  --token "$INFLUXDB3_TOKEN" \
  --precision s <<EOF
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=24.0,humidity_pct=60.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=26.0,humidity_pct=61.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-07 temperature_c=25.0,humidity_pct=62.0,healthy=true $T2
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=27.0,humidity_pct=65.0,healthy=true $T0
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=29.0,humidity_pct=66.0,healthy=true $T1
schema_lab_weather,site=hn-01,sensor=th-08 temperature_c=28.0,humidity_pct=67.0,healthy=false $T2
EOF
~~~

CLI 3 Core hỗ trợ **--precision s**. Giới hạn table/column và schema đã tồn tại có thể ảnh hưởng write. Không đưa các thử nghiệm schema sai vào table chuẩn.

## 7. Query readback và phép kiểm có đáp án

### 7.1. InfluxDB 1.x — InfluxQL

Đọc dữ liệu raw từ database **schema_lab**:

~~~sql
SELECT "temperature_c", "humidity_pct", "healthy"
FROM "schema_lab_weather"
WHERE time >= now() - 10m
  AND "site" = 'hn-01'
~~~

Query số điểm và trung bình theo sensor:

~~~sql
SELECT COUNT("temperature_c") AS "n",
       MEAN("temperature_c") AS "mean_c"
FROM "schema_lab_weather"
WHERE time >= now() - 10m
  AND "site" = 'hn-01'
GROUP BY "sensor"
~~~

Kết quả với **chỉ một lượt ghi fixture**: th-07 có **n = 3**, **mean_c = 25.0**; th-08 có **n = 3**, **mean_c = 28.0**. InfluxQL trả kết quả theo series/tag group, không nhất thiết dưới dạng một bảng SQL với sensor là cột.

### 7.2. InfluxDB OSS 2.x — Flux

Truy vấn trung bình field nhiệt độ:

~~~flux
from(bucket: "schema_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    r._measurement == "schema_lab_weather" and
    r._field == "temperature_c" and
    r.site == "hn-01"
  )
  |> group(columns: ["sensor"])
  |> mean()
  |> keep(columns: ["sensor", "_value"])
~~~

Đếm mẫu:

~~~flux
from(bucket: "schema_lab")
  |> range(start: -10m)
  |> filter(fn: (r) =>
    r._measurement == "schema_lab_weather" and
    r._field == "temperature_c"
  )
  |> group(columns: ["sensor"])
  |> count(column: "_value")
~~~

Kỳ vọng **hai kết quả mean = 25.0 và 28.0**, **count = 3 mỗi sensor**. Nếu bỏ lọc _field, một điểm có ba field có thể sinh **ba hàng Flux**; đếm trên stream nhiều field rồi coi đó là số lần sensor gửi sẽ sai.

### 7.3. InfluxDB 3 Core — SQL

~~~sql
SELECT
  sensor,
  COUNT(*) AS row_count,
  COUNT(temperature_c) AS temp_count,
  AVG(temperature_c) AS mean_c,
  MIN(temperature_c) AS min_c,
  MAX(temperature_c) AS max_c
FROM schema_lab_weather
WHERE time >= now() - INTERVAL '10 minutes'
  AND site = 'hn-01'
GROUP BY sensor
ORDER BY sensor;
~~~

Chạy với CLI **influxdb3 query --database schema_lab** hoặc query API tương ứng. Kết quả mong đợi:

| Sensor | row_count | temp_count | mean_c | min_c | max_c |
| --- | ---: | ---: | ---: | ---: | ---: |
| th-07 | 3 | 3 | 25.0 | 24.0 | 26.0 |
| th-08 | 3 | 3 | 28.0 | 27.0 | 29.0 |

SQL **COUNT(*)** đếm hàng; **COUNT(temperature_c)** đếm giá trị nhiệt độ không NULL. Hai con số giống nhau ở fixture chuẩn vì mọi hàng đều có temperature_c, nhưng có thể khác nhau với table thưa. **DATE_BIN** và GROUP BY có thể giúp tạo báo cáo theo cửa sổ sau khi đã kiểm chứng raw.

### 7.4. Khi nào một phép kiểm thất bại?

| Quan sát | Điều tra cụ thể |
| --- | --- |
| Query trả rỗng | Kiểm tra write status, endpoint, token, org/bucket/database, retention, timestamp/precision, query range. |
| Chỉ còn một sensor | Tag sensor bị mất/ghi sai, query lọc sai, hoặc hai nguồn cùng dùng một identity. |
| Một sensor có 2 điểm | Thiếu dữ liệu, lỗi một phần, collision timestamp/tag set, field không tồn tại. |
| Có hơn 3 điểm mỗi sensor | Đã chạy fixture nhiều lần hoặc query -10m lấy dữ liệu thử cũ. |
| Mean sai | Lẫn dữ liệu khác, nhầm đơn vị, field type, hoặc có điểm bị ghi lại. |
| Flux xuất hiện 18 giá trị | Có thể đang xem ba field trên sáu điểm; phải lọc field trước khi đếm. |
| SQL có nhiều NULL | Bảng gộp nhiều kiểu nguồn; parser bỏ field; dữ liệu sparse. |

**Tiêu chí vượt chặng:** giải thích được kết quả bằng **đúng điểm nguồn**, không chỉ xác nhận API ghi trả 204.

## 8. S01–S03: sai cách chia measurement, đặt key và chọn tag/field

### 8.1. S01 — measurement/table chứa dữ liệu nguồn

~~~text
# Anti-pattern
weather_hn01_th07 temperature_c=25.0
weather_hn01_th08 temperature_c=28.0

# Schema đề xuất
weather,site=hn-01,sensor=th-07 temperature_c=25.0
weather,site=hn-01,sensor=th-08 temperature_c=28.0
~~~

Hệ quả của bản sai là tên measurement/table tăng cùng số sensor; câu hỏi “trung bình mọi sensor theo site” phải union/regex nhiều measurement và khó bảo trì. **Thử chứng minh:** thêm sensor th-09; nếu schema đúng, query vẫn giữ nguyên và chỉ thêm một giá trị tag. Với schema sai, tên nguồn mới kéo theo measurement/table mới và thay đổi logic query.

### 8.2. S02 — nhúng thiết bị vào tên field hoặc tag key

~~~text
# Anti-pattern: tên field là một phần dữ liệu
weather temperature_th07=25.0,temperature_th08=28.0

# Tách thuộc tính và giá trị
weather,sensor=th-07 temperature_c=25.0
weather,sensor=th-08 temperature_c=28.0
~~~

Hệ quả: tăng số field keys, khó viết query theo một field chung, về lâu dài tạo bảng rất rộng/thưa ở InfluxDB 3. **Thử chứng minh:** viết một truy vấn mean nhiệt độ trên tất cả sensor bằng cùng một field; nếu phải viết một biểu thức cho mỗi thiết bị, schema chứa dữ liệu bên trong tên cột.

### 8.3. S03 — phép đo là tag, định danh cần lọc lại là field

~~~text
# Anti-pattern: temperature_c là tag string; sensor là field string
weather,temperature_c=25.0 sensor="th-07"

# Phù hợp hơn với workload này
weather,sensor=th-07 temperature_c=25.0
~~~

Tag values chỉ có kiểu **string**, không phù hợp làm nguồn tính **MEAN nhiệt độ**. Field sensor khiến lọc theo thiết bị kém thuận tiện trên TSM vì field không index như tag. Tuy nhiên **không có quy tắc mọi ID phải là tag**: các ID thay đổi mỗi request phải được cân nhắc cùng cardinality.

**Kiểm chứng:** so độ đơn giản và chi phí của query AVG(temperature_c) GROUP BY sensor, và lọc th-07 trong cùng khoảng thời gian. Kết quả numeric phải tính được mà không parse chuỗi nhiệt độ.

## 9. S04 — tag cardinality cao và thiết kế metrics HTTP

Trong engine **TSM 1.x/2.x**, series cardinality chịu ảnh hưởng của measurement, tag set và field key. Nếu mỗi HTTP request tạo tag request_id mới thì số series có thể tăng theo số request, gây áp lực index, bộ nhớ và truy vấn.

~~~text
# Anti-pattern với metrics khối lượng lớn
http_requests,service=api,request_id=req-000001 latency_ms=12.5
http_requests,service=api,request_id=req-000002 latency_ms=18.2

# Ưu tiên nhãn hữu hạn, liên quan đến truy vấn
http_requests,service=api,route=/orders,status_code=200 latency_ms=12.5
http_requests,service=api,route=/orders,status_code=500 latency_ms=18.2
~~~

Nhãn **route** phải là **route template** như /orders/{id}, không phải đường dẫn chứa order ID hoặc user ID cụ thể. Nếu thật sự cần tra cứu từng request_id, cân nhắc hệ tracing/log; chỉ dùng nó trong field khi có mục tiêu rõ hoặc đánh giá giải pháp khác cho event-level queries.

Ước lượng:

~~~text
2.000 sensor × 3 trạng thái × 4 nhóm phép đo = tối đa 24.000 tổ hợp giả định
~~~

Đây là tích số trường hợp **nếu mọi tổ hợp tồn tại**, không nhất thiết là số series thực. Field keys, mối tương quan giữa tags và dữ liệu đã được ghi còn quyết định kết quả. Đừng nhân bừa các tập giá trị rồi công bố số series chính xác.

**Khác biệt 3 Core:** engine thế hệ 3 xử lý tag cardinality cao khác đáng kể TSM; tag values nhiều không gây cùng chi phí index như 1.x/2.x. Tuy nhiên bảng quá rộng, quá nhiều tag trong khóa chính, dữ liệu phải quét, storage và truy vấn vẫn cần đo. Đặc biệt trong **3 Core**, thứ tự cột được quyết định bởi **lần ghi đầu vào table**; các tags thường dùng để lọc nên được bố trí theo mức ưu tiên trước khi tạo table để tăng hiệu quả truy vấn.

## 10. S05–S07: bảng không đồng nhất, kiểu dữ liệu và đơn vị

### 10.1. S05 — một table chứa quá nhiều kiểu bản ghi

~~~text
# Các dòng chỉ để phân tích anti-pattern, không gửi vào table chuẩn
telemetry,source=thermometer temperature_c=25.0
telemetry,source=router bytes_rx=12345i,packets_drop=3i
telemetry,source=app error_text="timeout",http_status=503i
~~~

Cùng measurement/table telemetry chứa các field sets hầu như không giao nhau. Trên **InfluxDB 3 Core**, bảng có nhiều cột NULL tạo **sparse schema**; số field/tag keys càng lớn thì càng dễ thành **wide table** hoặc vượt giới hạn số cột theo cấu hình. Trên TSM 1.x/2.x, schema lẫn ngữ nghĩa khiến query/retention khó quản trị và có thể tăng series.

**Sửa:** tách theo nhóm đồng nhất như **temperature**, **network**, **application_errors** khi chúng có kiểu dữ liệu, lifecycle và truy vấn khác nhau. Nhưng không tách mỗi sensor thành table riêng. **Kiểm chứng:** trên 3 Core, so tỷ lệ giá trị NULL theo cột trên 1.000 rows mẫu, số tag/field columns, số tables và cost SELECT.

### 10.2. S06 — field type đổi thất thường

~~~text
# Field float
weather,sensor=th-07 temperature_c=25.0

# Anti-pattern: cùng field name nhưng đổi thành string
weather,sensor=th-07 temperature_c="25.0"

# Kiểu integer phải có hậu tố i
weather,sensor=th-07 retry_count=12i
~~~

Trên 1.x/2.x (TSM), type conflict có thể bị từ chối **trong cùng shard group**, nhưng dữ liệu khác kiểu ở các shard groups khác nhau đôi khi vẫn tồn tại và làm query phức tạp. Trên 3 Core, cột table có kiểu dữ liệu nhất quán; ghi xung đột sẽ lỗi. **Không thử dòng sai trong measurement chuẩn**: tạo một table/measurement test riêng.

**Sửa:** producer/Telegraf chuyển và validate type trước khi ghi. Khi nhiệt độ không đo được, có thể bỏ field temperature_c và gửi field chất lượng riêng (healthy=false, error_code=17i), không ghi temperature_c="N/A".

### 10.3. S07 — đơn vị và canonicalization thiếu nhất quán

~~~text
# Anti-pattern: tên temperature không ghi đơn vị, nguồn dùng cả C và F
weather,sensor=th-07 temperature=25.0
weather,sensor=th-08 temperature=77.0

# Cùng điều kiện vật lý được chuẩn hóa về độ C
weather,sensor=th-07 temperature_c=25.0
weather,sensor=th-08 temperature_c=25.0
~~~

**25 °C = 77 °F**. Mean trên 25 và 77 khi coi cùng đơn vị sẽ sai. Tên field nên chứa đơn vị (temperature_c) hoặc có contract chuyển đổi bắt buộc trước aggregate. Tương tự, **site=HN-01** và **site=hn-01**, **sensor=TH-07** và **sensor=th-07** có thể thành hai group khác nhau.

**Kiểm chứng:** gửi cùng một giá trị vật lý ở °C và °F qua parser, assert dữ liệu chuẩn có cùng temperature_c; thống kê tag values lạ/chữ hoa và key đồng nghĩa như temp, temperature, temperature_c.

## 11. S08 — timestamp và dữ liệu đến muộn

Cùng thời điểm UTC 2024-01-01T00:00:00Z:

| Precision | Unix timestamp |
| --- | --- |
| s | 1704067200 |
| ms | 1704067200000 |
| us | 1704067200000000 |
| ns | 1704067200000000000 |

Gửi số **giây** vào API đang hiểu **nanosecond** có thể đặt điểm gần năm 1970 hoặc ngoài retention/time range. Gửi số nanosecond với precision=s có thể vượt miền thời gian hỗ trợ và bị từ chối. Ở v3 native API có thể hỗ trợ tự phát hiện precision, nhưng trong bài lab vẫn **chỉ định rõ** precision để tránh nhập nhằng.

**Ba thời gian cần tách:** event time (lúc đo), ingest time (lúc máy chủ nhận/ghi), query time (lúc phân tích). Sensor đo lúc 10:00:00 nhưng mạng chỉ phục hồi lúc 10:00:40 là dữ liệu đến muộn; nếu bỏ timestamp, server có thể gắn 10:00:40, khiến event time thực biến mất khỏi lịch sử. Lưu dữ liệu UTC, chuyển múi giờ ở nơi hiển thị.

**Kiểm chứng:** điểm ghi với T0/T1/T2 phải nằm trong cửa sổ -10m khi đọc lại. Nếu không thấy, đối chiếu time raw, precision, timezone, clock drift, retention và filter tags. Theo dõi riêng **freshness**, **ingest lag**, **coverage**. Dùng LAST không có nghĩa cảm biến vẫn online vì LAST có thể trả mẫu cũ.

## 12. S09 — điểm trùng identity và sự kiện bị gộp

Một identity thông thường là **measurement/table + tag set + timestamp**; field keys **không** tạo identity mới.

~~~text
# Hai dòng có cùng identity; không phải hai event độc lập được bảo đảm
device_status,device=th-07 state="online" 1704067200000000000
device_status,device=th-07 state="offline" 1704067200000000000
~~~

**TSM 1.x/2.x** hợp nhất field sets và với field xung đột thường áp dụng giá trị ghi mới theo semantics của engine này. **InfluxDB 3 Core** cũng hợp nhất field sets nhưng **không bảo đảm giá trị field ghi sau sẽ được giữ** khi identity trùng: flush/compaction có thể dẫn đến kết quả không xác định. Vì vậy, **không dùng overwrite same-time point như UPDATE đáng tin** trên 3 Core.

**Thiết kế hợp lý:** metrics nên có timestamp thật đủ độ phân giải và tag set định danh nguồn; event log cần cơ chế định danh event tương thích tải và khả năng truy xuất. Nếu hai event thực sự xảy ra cùng lúc, có thể cần ID riêng nhưng phải đo tác động high-cardinality trên TSM, hoặc dùng một event/tracing store chuyên dụng. Không tự tăng timestamp làm giả event time chỉ để tránh collision mà không ghi nhận quy ước.

**Negative fixture an toàn:** ghi hai dòng trên vào **table lab mới** và đọc lại. Đầu ra kiểm chứng là hiểu rằng chúng không được đếm như hai sự kiện độc lập; riêng 3 Core **không** dựa vào việc dòng thứ hai sẽ thắng.

## 13. S10 và S11 — tên key trùng, thiếu giá trị và cảnh báo sai

### 13.1. S10 — tag key và field key cùng tên

~~~text
# Anti-pattern: status xuất hiện ở cả phần tags và phần fields
device_status,device=th-07,status=ok status="healthy"
~~~

Với **InfluxDB 3 Core**, tags và fields trở thành các cột trong table; trùng tên gây **column conflict**, write thất bại. Trên 1.x/2.x, cách chọn này gây mơ hồ khi query, nên cũng cần tránh. Hãy đặt tên theo ý nghĩa thực: ví dụ **health_code** là field, **source_type** là tag nếu chúng là hai thuộc tính độc lập.

**Kiểm chứng:** so danh sách tag keys và field keys của schema, xác nhận không trùng nhau trước khi gửi request đầu tiên. Một test có một dòng lỗi cố ý trong table lab riêng phải cho thấy hành vi của **đúng phiên bản**; không dựa vào câu thông báo lỗi của 3 Core để diễn giải kết quả 1.x.

### 13.2. S11 — 0, false, thiếu field và không có điểm

~~~text
# Điểm thực có nhiệt độ bằng 0 °C
weather,sensor=th-07 temperature_c=0.0

# Điểm có field khác, nhưng không có temperature_c
weather,sensor=th-07 healthy=false,error_code=17i

# Không gửi dòng nào: không có điểm tại thời gian dự kiến
~~~

Đây là ba tình trạng khác nhau:

- **temperature_c=0.0:** giá trị số hợp lệ, có thể tính COUNT và mean.
- **healthy=false nhưng không có temperature_c:** có bằng chứng trạng thái sensor, nhưng không có phép đo nhiệt độ.
- **Không có điểm:** có thể mất kết nối, lỗi ingest, sensor ngừng, retention hết hạn, đến muộn hoặc query lọc sai.

InfluxDB line protocol **không có literal NULL** để ghi một field. Sau truy vấn pivot hoặc SQL 3 Core, field không được ghi có thể hiện là **NULL**. Không nên dùng **0** thay NULL hoặc phép đo mất vì sẽ làm giảm mean, che gap và có thể tắt nhầm cảnh báo.

**Kiểm chứng theo phiên bản:** SQL 3 Core dùng **COUNT(*)** và **COUNT(temperature_c)**; Flux 2.x lọc **_field == "temperature_c"** trước khi count; InfluxQL 1.x dùng **COUNT("temperature_c")**. Muốn phát hiện một sensor **hoàn toàn chưa có điểm**, phải dùng inventory/heartbeat làm tập expected thay vì chỉ GROUP BY các series đã tồn tại.

### 13.3. Điều gì xảy ra khi dữ liệu được fill?

Một cửa sổ 1 phút có **6 slot mong đợi** nhưng chỉ có **4 mẫu nhiệt độ**. Mean bốn mẫu là 25 °C. Nếu pipeline điền 0 cho hai slot còn thiếu rồi tính lại mean thì kết quả là **(25 × 4 + 0 × 2) / 6 = 16,67 °C**, không còn là trung bình những gì sensor đo được.

**Cách làm:** lưu song song **observed_count**, **expected_count**, **coverage**, **mean_observed**, **min**, **max** và nhãn **estimated** nếu có nội suy. Alert no-data/low coverage phải dựa trên phép đo thật và trạng thái pipeline. **Flux fill()** chỉ thay NULL ở các hàng đã có; **InfluxQL fill()** hay **SQL DATE_BIN_GAPFILL** đều không tự xác định một sensor chưa từng gửi nếu không có tập nguồn expected.

## 14. S12 — tỷ lệ ghi, retention và downsampling

Trước khi chốt schema, cần sizing theo **điểm và field**, không theo số lượng dashboard. Ví dụ **1.200 sensor**, mỗi sensor gửi **1 điểm gồm 3 field mỗi 15 giây**:

~~~text
Điểm/giây = 1.200 / 15            = 80 points/s
Điểm/ngày = 80 × 86.400           = 6.912.000 points/day
14 ngày dữ liệu thô                = 96.768.000 points
~~~

Đó là số **logical points**, không phải 3 × số điểm chỉ vì một điểm có ba field. Dung lượng đĩa còn phụ thuộc số tag, cardinality, nén, cách lưu engine, retention và bản sao; cần đo bằng workload thật.

Đề xuất vòng đời theo yêu cầu ứng dụng:

| Tầng | Dữ liệu | Chu kỳ | Retention ví dụ | Mục đích |
| --- | --- | --- | --- | --- |
| raw | temperature_c, humidity_pct, healthy | 15 giây | 14 ngày | Chẩn đoán mẫu chi tiết. |
| summary_5m | min/max/mean/sum/count, quality | 5 phút | 90 ngày | Dashboard theo ngày và phát hiện xu hướng. |
| summary_1h | min/max/sum/count | 1 giờ | 12 tháng | Báo cáo dài hạn. |

**AVG của các AVG** không nhất thiết đúng nếu các nhóm có số điểm khác nhau; cần giữ **sum/count** để tính trung bình có trọng số. Khi dùng 3 Core, phân biệt retention với khả năng truy vấn lịch sử của **edition** đang chạy. Khi dùng 2.x, retention gắn với bucket; khi dùng 1.x, retention policy gắn với database. **Retention không thay thế backup**.

## 15. S13 — kiểm thử schema qua Telegraf, không chỉ kiểm API

Telegraf có **inputs**, **processors/aggregators** và **outputs**. Một field sai type hoặc tag xuất hiện bất ngờ có thể được tạo bởi parser, processor hoặc plugin, trước khi write tới InfluxDB.

Quy trình:

1. Chạy **telegraf --config telegraf.conf --test** để lấy một chu kỳ metrics in ra stdout. Theo tài liệu Telegraf, chế độ test chạy thu thập/biến đổi nhưng **không gửi outputs**; input dạng push có thể cần thêm thời gian nhận.
2. Đối chiếu measurement/tag keys/tag values/field keys và kiểu, đơn vị, timestamp với contract. Nếu tag hostname có giá trị khác nhau giữa lần chạy, xem có đang thêm nhãn biến đổi không.
3. Chạy **telegraf --config telegraf.conf --once**: chạy một chu kỳ đầy đủ **có gửi outputs**. Query raw sau đó để xác minh đúng dữ liệu.
4. Nếu input đúng nhưng output sai, kiểm tra URL, token, org/bucket/database, lỗi schema, retry/buffer và precision. Có thể thêm file output ra stdout trong **môi trường thử** để xem dữ liệu trước bước gửi.
5. Thay đổi một processor tại một thời điểm, chạy lại fixture và so chênh lệch; không để parser âm thầm đổi float sang string hoặc chuyển field thành tag.

Ví dụ cấu hình **InfluxDB OSS 2.x** để kiểm tra schema CPU từ Telegraf:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "schema_lab"
~~~

Đây là nguồn **cpu**, không phải bộ sáu điểm **schema_lab_weather** của lab trước. Thực hành 3 Core với phiên bản Telegraf hỗ trợ output native thì dùng:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUXDB3_TOKEN"
  database = "schema_lab"
~~~

Trên InfluxDB 1.x, chọn output **influxdb** tương ứng; trên OSS 2.x là **influxdb_v2**; trên 3 Core ưu tiên **influxdb_v3** khi plugin/phiên bản hỗ trợ hoặc API tương thích theo hướng dẫn sản phẩm. Không dùng cấu hình 2.x cho 3 Core chỉ bằng đổi URL mà không xác minh organization/bucket/database.

### 15.1. Bộ test biên tối thiểu

| Case | Input | Kết quả kỳ vọng |
| --- | --- | --- |
| B01 | Một sensor, ba timestamp khác nhau | Ba điểm, mean theo sensor đúng. |
| B02 | Hai sensor cùng timestamp | Hai identity khác nhau nhờ tag sensor. |
| B03 | temperature_c=0.0 | Được đếm là phép đo thật, không phải missing. |
| B04 | healthy=false | Boolean thật, không phải string "false". |
| B05 | Một điểm có healthy nhưng thiếu temperature_c | Field completeness giảm; đếm hàng khác đếm field. |
| B06 | Nguồn ghi temp_c thay vì temperature_c | Phát hiện field lạ và field chuẩn bị thiếu. |
| B07 | site=HN-01 lẫn site=hn-01 | Có thể chia nhóm sai, cần canonicalization. |
| B08 | Timestamp s bị hiểu là ns | Time đọc lại sai; kiểm tra precision. |
| B09 | Cùng identity ghi hai trạng thái | Không là hai event độc lập; 3 Core không cam kết overwrite mới nhất. |
| B10 | Tag request_id ngẫu nhiên | Cardinality tăng mạnh theo workload trên TSM 1.x/2.x. |
| B11 | Sensor ngừng gửi hoàn toàn | Alert dựa trên inventory/heartbeat, không dựa vào giá trị NULL/0 giả. |
| B12 | Field số chuyển thành string | Bị bắt lỗi khi write/validate, không làm bẩn schema production. |

Chạy **negative fixtures** trong measurement/table khác (ví dụ schema_lab_bad_type) hoặc database/bucket dùng một lần; không cố ghi dữ liệu sai vào table chuẩn rồi xóa thủ công trong production.

## 16. Quality gate trước khi phê duyệt schema

| Cấp độ | Cách kiểm chứng | Tiêu chí PASS |
| --- | --- | --- |
| **Hợp đồng** | Kiểm tra tên keys, types, units, timestamp, retention, queries. | Không trùng tag/field key, không đưa dữ liệu vào tên measurement/key. |
| **Đúng dữ liệu** | Ghi sáu điểm chuẩn và query đọc lại. | COUNT 3/3; MEAN 25/28; đúng 2 sensor; time gần hiện tại. |
| **Bất thường** | Thử field thiếu, 0, false, type mismatch, duplicate. | Trạng thái được phân loại đúng, không sửa ngầm giá trị. |
| **Truy vấn** | Lọc từng sensor, một site, time range, aggregate. | Kết quả đúng và truy vấn dễ duy trì khi thêm sensor mới. |
| **Vận hành** | Tăng points/s có kiểm soát, đo p95 query, ingest errors, RAM, disk. | Thỏa SLO cụ thể và không tăng chi phí bất thường. |
| **Giữ liệu** | Kiểm tra retention và cách downsampling, mô phỏng không có dữ liệu. | Có raw đủ thời gian, summary đúng ngữ nghĩa và alert no-data. |
| **Phục hồi** | Thử backup/restore theo edition. | Khôi phục lại dữ liệu, schema và khả năng query trong RTO/RPO yêu cầu. |

**Một query SELECT * chạy được không chứng minh schema tốt.** Kết quả phải so với fixture đã tính trước, sau đó đo hiệu năng trên phân phối dữ liệu gần sản xuất. Với float có thể chấp nhận sai số làm tròn hợp lý, nhưng không coi lệch đơn vị hoặc nhầm sensor là sai số số học.

## 17. Xử lý schema sai khi đã có dữ liệu lịch sử

Giả sử production có field **temperature** chứa lẫn °C và °F; sửa dashboard bằng một hệ số chung không đủ, vì bạn cần biết từng nguồn đã dùng đơn vị gì. Quy trình xử lý:

1. **Khoanh vùng:** xác định measurement, tags, field, version producer, khoảng thời gian và nguồn sai bằng truy vấn raw/log ingest.
2. **Chốt schema mới:** trường tên **temperature_c** có contract kiểu float, đơn vị °C, timestamp event time và tag canonical; tạo fixture để chứng minh.
3. **Sửa producer/Telegraf:** phát đúng schema mới trước, canary trên ít sensor và query readback. Đừng đổi type của field cũ cùng table một cách mù quáng.
4. **Chọn hướng dữ liệu cũ:** giữ với nhãn legacy, hoặc chuyển đổi/backfill sang bucket/database khác theo khả năng edition. Không dựa vào overwrite cùng identity của 3 Core để sửa lịch sử.
5. **Đối chiếu:** so số mẫu theo sensor/ngày, min/max/mean, missing rate, số tags/columns, p95 query và storage trước/sau.
6. **Đổi query/alerts:** trong giai đoạn chuyển đổi, tránh tính mean gộp hai schema khác đơn vị; định nghĩa rõ ngày cắt chuyển và phương án rollback.
7. **Ngăn tái diễn:** thêm schema contract tests vào pipeline, cảnh báo field key mới, xung đột kiểu, cardinality bất thường và dữ liệu chậm.

Migration từ TSM **1.x/2.x sang 3 Core** không chỉ là đổi endpoint: query language, khả năng chạy Flux, retention, table schema và duplicate semantics khác nhau. Cần kiểm tra từng query và bài kiểm thử dữ liệu ở môi trường đích.

## 18. Bài tập tổng hợp: điều tra một schema hỏng

Một đội vận hành có **1.200 sensor**, mỗi sensor gửi một điểm mỗi **15 giây**. Dưới đây là các dòng minh họa thiết kế cần phân tích, **không gửi tất cả vào production**:

~~~text
weather_hn01_th07,request_id=ef3a temperature=77.0 1704067200
weather_hn01_th07,request_id=b74c temperature="25" 1704067215
weather_hn01_th08,request_id=a91f temperature=81.0 1704067200
device,host=th07,host_status=online host_status="ok" 1704067200
weather_hn01_th07,request_id=ef3a temperature=0.0 1704067200
~~~

### 18.1. Yêu cầu

1. Tìm ít nhất **sáu vấn đề**: tên measurement chứa sensor, tag request_id tăng cardinality, string thay numeric, đơn vị không rõ, precision không chỉ định, duplicate identity và trùng tag/field key.
2. Phân biệt lỗi **chắc chắn** và tình trạng cần **xác minh contract**. Ví dụ temperature=77 chỉ sai đơn vị nếu nguồn được quy định là °C nhưng thực tế lại gửi °F.
3. Thiết kế lại thành measurement **weather**, tags **site/sensor**, fields **temperature_c/healthy**, timestamp UTC; giải thích cách lưu request_id nếu nghiệp vụ đòi truy dấu từng event.
4. Dùng fixture sáu điểm ở mục 5 và **một** query đúng phiên bản để đạt COUNT/AVG đã tính trước.
5. Ước lượng tải: 1.200 / 15 = **80 points/s**; 80 × 86.400 = **6.912.000 points/ngày** nếu tất cả gửi đủ.
6. Đề xuất retention raw, summary 5 phút, cảnh báo no-data, kiểm tra Telegraf và cách đo cardinality/table width/latency phù hợp engine thực.

### 18.2. Gợi ý đáp án

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=25.0,healthy=true
weather,site=hn-01,sensor=th-08 temperature_c=27.2,healthy=true
~~~

Ở fixture đầy đủ, th-07 có **3 điểm, mean 25.0 °C**, th-08 có **3 điểm, mean 28.0 °C**. Nếu một sensor ngừng gửi, query GROUP BY chỉ thấy các nguồn đã có dữ liệu; cần so với inventory/heartbeat để phát hiện sensor im lặng. Các ngưỡng vận hành phải dựa trên tỷ lệ đủ mẫu, freshness và lỗi write, không dùng số 0 để che dữ liệu thiếu.

## 19. Checklist rà soát và nguồn tham khảo

- [ ] Đã viết câu hỏi truy vấn thực tế trước khi chọn tags và fields.
- [ ] Tên measurement/table không chứa ID, tên field/key không chứa giá trị nguồn.
- [ ] Đã kiểm tra tag cardinality cho 1.x/2.x, width/sparsity và first-write tag order cho 3 Core.
- [ ] Kiểu field, đơn vị, canonicalization, time precision và event time thống nhất.
- [ ] Tránh trùng tag key/field key, dữ liệu xung đột kiểu và duplicate point.
- [ ] Có fixtures cho **0, false, thiếu field, sai type, tag lạ, timestamp sai**.
- [ ] Đã đọc lại raw và aggregate, chứng minh COUNT/MEAN đúng theo fixture.
- [ ] Telegraf --test và --once được kiểm chứng ở đúng sản phẩm.
- [ ] Retention, downsampling, backup/restore, cảnh báo no-data được xác định.
- [ ] Có quality gate trước release và kế hoạch migration khi sửa schema cũ.

### Tài liệu chính thức theo phiên bản

- [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/): thiết kế theo query workload và quản trị cardinality trên TSM.
- [InfluxDB OSS 2.x — Handle duplicate points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/): khóa định danh và union field sets.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): integer, duplicate points và hành vi trong 1.x.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/): thiết kế bảng, wide/sparse schemas, thứ tự tag/cột.
- [InfluxDB 3 Core — Line protocol và duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/): nguyên tắc khóa điểm và overwrite không xác định.
- [InfluxDB 3 Core — influxdb3 write CLI](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/): ghi bằng stdin, precision và cú pháp CLI.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): --test, --once và quan sát output.

**Kết quả cuối bài:** một schema chỉ được chấp nhận khi **dữ liệu mẫu đọc lại đúng**, query thể hiện đúng ngữ nghĩa, và tải/retention/cảnh báo có thể vận hành. Việc phát hiện lỗi schema bằng sáu điểm có đáp án rõ ràng thường rẻ hơn rất nhiều so với sửa hàng tỷ điểm đã ghi sai.
