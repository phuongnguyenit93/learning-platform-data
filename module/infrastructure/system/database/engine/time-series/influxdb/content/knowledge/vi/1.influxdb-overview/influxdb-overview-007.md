# Kiến thức cần có và trình tự học từ mô hình dữ liệu đến vận hành

> **Phạm vi:** Tổng quan InfluxDB trong mô-đun **DATABASE_ENGINE_TIME_SERIES_INFLUXDB**. Bài học hướng tới cách tổ chức, truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt các thế hệ InfluxDB và ngôn ngữ truy vấn; thực hành thu thập bằng Telegraf, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Năng lực cần đạt

Sau bài này, người học phải làm được sáu việc có thể kiểm chứng:

1. **Thiết kế điểm dữ liệu:** hiểu measurement/table, tag, field, timestamp; biểu diễn một phép đo bằng line protocol đúng kiểu dữ liệu và độ chính xác thời gian.
2. **Nhận diện phiên bản:** biết mình đang dùng InfluxDB 1.x, OSS 2.x hay InfluxDB 3 Core/Enterprise; dùng đúng InfluxQL, Flux hoặc SQL.
3. **Thu thập và đọc lại:** ghi được dữ liệu từ nguồn mẫu hoặc Telegraf, truy vấn thấy đúng phép đo, đúng nhãn, đơn vị và thời điểm.
4. **Phân tích thời gian:** lọc theo time range và tag, lấy giá trị mới nhất, tính trung bình/max theo cửa sổ; nhận biết khoảng không có dữ liệu.
5. **Quản lý vòng đời:** nêu được retention cho dữ liệu thô và dữ liệu tổng hợp, giới hạn truy vấn lịch sử, nhu cầu backup/restore.
6. **Vận hành:** nhận diện lỗi ghi, mất dữ liệu, độ trễ ingest/query, cảnh báo nhiễu, lỗi quyền và cách chẩn đoán theo từng tầng.

Luồng học xuyên suốt:

~~~mermaid
flowchart LR
    A["Nguồn: metrics, cảm biến, sự kiện"] --> B["Thu thập: Telegraf/SDK"]
    B --> C["Chuẩn hóa measurement, tags, fields, time"]
    C --> D["API ghi + xác thực"]
    D --> E["Lưu giữ / retention / downsampling"]
    E --> F["Truy vấn: InfluxQL / Flux / SQL"]
    F --> G["Dashboard + cảnh báo"]
    G --> H["Giám sát, tối ưu, khôi phục"]
    H -. "phản hồi thiết kế" .-> C
~~~

**Nguyên tắc học:** đi từ một phép đo thật nhỏ đến luồng dữ liệu hoàn chỉnh. Mỗi chặng có kết quả đọc lại hoặc cách kiểm tra được; một lệnh ghi thành công chưa đủ chứng minh dashboard sẽ đúng.

## 2. Kiến thức nền trước khi sử dụng InfluxDB

### 2.1. Dữ liệu chuỗi thời gian là gì?

Một phép đo thường trả lời bốn câu hỏi: **đo cái gì**, **ở nguồn nào**, **được giá trị bao nhiêu**, **lúc nào**. Ví dụ cảm biến th-07 tại trạm hn-01 đo nhiệt độ 26,7 °C và độ ẩm 74,2% lúc 10:00 UTC. Hệ chuỗi thời gian thường nhận hàng loạt phép đo mới, duy trì lịch sử và truy vấn theo khoảng thời gian; nó khác cách dùng bảng nghiệp vụ chỉ lưu “trạng thái mới nhất”.

Nắm các khái niệm: Unix timestamp, UTC và múi giờ khi hiển thị, lịch lấy mẫu, cửa sổ 1 phút/5 phút, đồng hồ thiết bị sai lệch, điểm trùng, dữ liệu đến muộn, mẫu thiếu, min/max/mean, tốc độ thay đổi và phân vị.

| Loại tín hiệu | Ví dụ | Phép xử lý hợp lý |
| --- | --- | --- |
| **Gauge** | Nhiệt độ 26,7 °C, RAM đang sử dụng 63% | Min/max/mean theo khoảng thời gian. |
| **Counter** | Tổng số HTTP request từ khi khởi động: 125.000 | Tính mức tăng hoặc rate; phải xét counter reset. |
| **Event** | Thiết bị mất kết nối, cửa mở, deployment thành công | Lưu thời điểm, loại và ngữ cảnh sự kiện; không tính trung bình chuỗi sự kiện một cách máy móc. |

Ví dụ, counter đi từ 9.980 xuống 12 sau restart **không** có nghĩa “âm 9.968 request”; đó có thể là một lần reset. Tương tự, việc không có mẫu nhiệt độ phải được tách khỏi một mẫu nhiệt độ bằng 0.

### 2.2. Kiến thức hệ thống tối thiểu

Người học cần đọc được TOML và JSON, biết HTTP method, URL, header, token, mã phản hồi; thao tác CLI, log; phân biệt port, HTTPS/TLS và DNS. SQL cơ bản (SELECT/WHERE/GROUP BY) hữu ích cho InfluxQL và InfluxDB 3; cách đọc pipeline và hàm hữu ích cho Flux trên 2.x. Chưa cần dựng hạ tầng giám sát lớn: chỉ cần một máy chủ InfluxDB xác định phiên bản, một nguồn mẫu, một Telegraf tương thích và công cụ query.

## 3. Mô hình dữ liệu: học trước khi thiết kế agent

Ví dụ một điểm dữ liệu theo **InfluxDB line protocol**:

~~~text
weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81,healthy=true 1704067200000000000
~~~

Timestamp này là **2024-01-01T00:00:00Z** khi hiểu là **nanosecond**. Đây là mốc minh họa cú pháp, không phải điểm dữ liệu nên dùng cho bài lab thời gian thực có retention ngắn.

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Measurement** (table trong InfluxDB 3) | weather | Nhóm phép đo có ngữ nghĩa và schema chung. |
| **Tag** | site=hn-01, sensor=th-07 | Nhãn dạng chuỗi để định danh nguồn/ngữ cảnh và thường lọc, nhóm. |
| **Field** | temperature_c=26.7, humidity_pct=74.2, battery_v=3.81, healthy=true | Giá trị đo: float, integer, string hoặc boolean. |
| **Timestamp** | 1704067200000000000 | Thời điểm phép đo; không mặc nhiên là lúc người dùng mở dashboard. |

Trước khoảng trắng đầu tiên là measurement và tag set; giữa khoảng trắng đầu tiên và thứ hai là field set; phần sau là timestamp tùy chọn. Một điểm có thể có nhiều field. **12i** là integer, **12.0** là float, **true** là boolean; giá trị string field phải có nháy kép, ví dụ state="open". Measurement và tag không đặt trong nháy kép; các ký tự đặc biệt như dấu cách, phẩy và bằng cần escape theo line protocol.

Nếu ghi cùng measurement, tag set và timestamp, cần xét quy tắc ghép/ghi đè field của phiên bản và không mặc định “gửi lại tạo thêm một sự kiện độc lập”. Việc chọn khóa định danh cho event khác việc chọn khóa của một mẫu cảm biến định kỳ.

### 3.1. Quy tắc chọn tag và field

Hãy hỏi: thuộc tính này có phải ngữ cảnh định danh tương đối ổn định và người dùng thường lọc/nhóm theo nó không? Nếu đúng, tag thường phù hợp; nếu là số đo, trạng thái hoặc nội dung biến đổi, chọn field.

| Thuộc tính | Gợi ý | Vì sao |
| --- | --- | --- |
| site, region, host, sensor_id | Tag nếu thường dùng lọc/nhóm | Phân biệt các nguồn đo. |
| temperature_c, humidity_pct, cpu_usage | Field | Giá trị cần thống kê và biến động theo thời gian. |
| request_id, trace_id ngẫu nhiên mỗi request | Tránh dùng tag hàng loạt, đặc biệt ở 1.x/2.x | Số tổ hợp tag có thể tăng cực lớn. |
| error_message, payload chi tiết | Field hoặc hệ log/event riêng | Nội dung dài, thay đổi liên tục, ít dùng nhóm đường biểu đồ. |
| event_type có ít giá trị | Có thể là tag | Hữu ích khi lọc sự kiện theo loại, nếu schema được thống nhất. |

**Cardinality** phản ánh số lượng chuỗi định danh khác nhau. Trong engine **TSM** của 1.x/2.x, measurement, tag set và field key liên quan đến số series/index cần quản lý; cardinality cao có thể gây áp lực bộ nhớ và độ trễ. InfluxDB 3 sử dụng kiến trúc khác, mở rộng khả năng làm việc với cardinality cao, nhưng số bảng, cột, dữ liệu/file và truy vấn vẫn tiêu tốn tài nguyên. Không nên biến mỗi giá trị sinh ngẫu nhiên thành tag chỉ vì đang dùng 3.x.

**Chốt schema sớm:** đặt tên field kèm đơn vị (temperature_c), thống nhất kiểu. Nếu ban đầu gửi temperature_c=26.7 (float) rồi lại gửi temperature_c="26.7" (string), cơ chế ràng buộc kiểu có thể báo lỗi hoặc phát sinh xung đột schema. Không dùng cùng tên lúc là tag, lúc là field.

### 3.2. Độ chính xác và thời gian

Cùng thời điểm 2024-01-01T00:00:00Z:

| Precision | Unix timestamp |
| --- | --- |
| s | 1704067200 |
| ms | 1704067200000 |
| ns | 1704067200000000000 |

Sai precision có thể khiến điểm rơi vào ngày/năm sai xa hoặc bị từ chối. Với **demo thời gian thực**, có thể bỏ timestamp để máy chủ dùng lúc nhận; với **cảm biến thực**, thường cần timestamp nguồn để phản ánh thời gian đo, kể cả khi đường truyền chậm. Chọn chuẩn UTC ở tầng lưu/truy vấn, chuyển múi giờ tại nơi hiển thị. Cần xác định chính sách cho mẫu đến muộn, đồng hồ lệch và khoảng không có mẫu.

### 3.3. Ước lượng quy mô bằng số liệu

Giả sử **2.000 cảm biến**, mỗi cảm biến gửi **một điểm gồm ba field** mỗi **10 giây**:

~~~text
Điểm/giây = 2.000 / 10                  = 200 points/s
Điểm/ngày = 200 x 86.400                = 17.280.000 points/day
7 ngày    = 17.280.000 x 7             = 120.960.000 points
~~~

Ba field trên một điểm không nhất thiết là ba request ghi. Những phép tính này chỉ ước lượng **số điểm**: dung lượng thật còn phụ thuộc tag, số series, nén, engine, retention, index và backup. Cần đo throughput và kích thước thực trên workload đại diện trước khi sizing production.

## 4. Bản đồ phiên bản và ngôn ngữ truy vấn

| Thành phần | InfluxDB 1.x OSS/Enterprise | InfluxDB OSS 2.x | InfluxDB 3 Core/Enterprise |
| --- | --- | --- | --- |
| Tổ chức | **Database + retention policy** | **Organization + bucket** có retention | **Database + table**, retention ở database |
| Query | **InfluxQL**; Flux chỉ có ở một số bản 1.8+ khi bật | **Flux**, **InfluxQL** qua tương thích DBRP | **SQL**, **InfluxQL**; **không hỗ trợ Flux** |
| Lưu trữ | TSM | TSM | Engine thế hệ 3, Arrow/DataFusion và Parquet/object storage |
| Ghi dữ liệu | Line protocol qua API v1, Telegraf output influxdb | API /api/v2/write, Telegraf output influxdb_v2 | Native v3 và API ghi tương thích v1/v2; Telegraf output influxdb_v3 ở bản mới |
| Cổng self-host mặc định | 8086 | 8086 | 8181 |
| Hướng cảnh báo | Kapacitor/hệ ngoài thường gặp | Checks, Tasks, notification rules | Processing Engine/hệ ngoài theo edition |

**Không suy phiên bản chỉ từ cổng.** Máy chủ có thể đổi port hoặc mở compatibility API. Cũng cần tách biệt InfluxDB OSS 2.x với Cloud (TSM), Cloud Serverless/Dedicated, 3 Cloud, 3 Core và 3 Enterprise vì hạn mức và tính năng không giống nhau.

Chọn đường học phù hợp:

- Đang duy trì **1.x**: nắm database, retention policy, InfluxQL và tích hợp hiện có trước khi nghĩ đến migration.
- Dùng **OSS 2.x**: nắm organization, bucket, token, Flux, DBRP mapping và Tasks.
- Dùng **3 Core/Enterprise**: học database/table, SQL, InfluxQL, kiến trúc lưu trữ mới và giới hạn edition; không mang Flux Task của 2.x sang nguyên trạng.

## 5. Trình tự học từ mô hình dữ liệu đến vận hành

| Chặng | Câu hỏi trọng tâm | Bài thực hành | Tiêu chí qua chặng |
| --- | --- | --- | --- |
| **0. Xác định môi trường** | Đang chạy phiên bản nào, endpoint và quyền gì? | Ghi phiên bản, URL, cách auth; không ghi giá trị token. | Kết nối và chọn đúng tài liệu sản phẩm. |
| **1. Thiết kế schema** | Tags, fields, timestamp, unit được chọn ra sao? | Thiết kế weather và ba dòng line protocol. | Đọc ngược được từng điểm, nhận ra lỗi precision/cardinality. |
| **2. Ghi và đọc** | API ghi thành công được xác nhận thế nào? | Gửi một điểm, query không aggregate. | Đọc lại đúng điểm mới ghi. |
| **3. Truy vấn thời gian** | Lọc, nhóm 5 phút, xử lý dữ liệu trống thế nào? | Một query time range, tag filter, mean/max. | Giải thích được cửa sổ và số liệu trả về. |
| **4. Thu thập liên tục** | Input, output, buffering và retry hoạt động ra sao? | Telegraf đọc CPU hoặc MQTT và gửi đều đặn. | Có dòng mới tự động và hiểu khi nào mất mẫu. |
| **5. Quản lý retention** | Giữ raw, summary và backup bao lâu? | Chọn thời hạn, cách downsample, thử query lịch sử. | Tách retention, giới hạn truy vấn và backup. |
| **6. Cảnh báo** | Điều kiện bất thường, mất dữ liệu, chống nhiễu? | Thiết kế hai alert và giả lập. | Có FIRING, RESOLVED và thông tin xử lý. |
| **7. Vận hành** | Luồng đang khỏe không, chẩn đoán ở tầng nào? | Dashboard vận hành, lỗi token/mất nguồn, runbook. | Xác định nguyên nhân qua bằng chứng. |

Không đảo chặng schema và thu thập: một agent vẫn chạy dù nhãn hoặc thời gian của dữ liệu đang sai, và sai từ nguồn thường tốn kém hơn sửa query.

## 6. Lab nối từ line protocol đến query

Ba nhánh bên dưới là **môi trường riêng**. Chỉ chạy ví dụ tương ứng với phiên bản thực tế; SQL chuẩn, Flux và InfluxQL không thể hoán đổi cú pháp.

### 6.1. Nhánh A — InfluxDB OSS 2.x

Giả định: đã tạo organization **training**, bucket **iot_raw**, token có quyền phù hợp, server ở http://localhost:8086. Đặt biến môi trường **INFLUX_TOKEN** tại máy lab; không chép token thực vào repository/log. Lệnh dưới dùng cURL trên shell có mở rộng biến kiểu Bash:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=ns" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81'
~~~

Không truyền timestamp nên máy chủ gắn thời điểm ghi. **HTTP 204** là phản hồi chấp nhận thành công; vẫn phải **query đọc lại** để loại trừ nhầm bucket, bộ lọc tag hoặc cửa sổ thời gian.

Ví dụ **Flux trên OSS 2.x** lấy trung bình nhiệt độ trong cửa sổ 5 phút trong giờ qua:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "weather" and
    r._field == "temperature_c" and
    r.site == "hn-01" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_mean_5m")
~~~

**from** chọn bucket; **range** giới hạn thời gian; **filter** xác định measurement, field và tags; **aggregateWindow** gom mẫu vào cửa sổ rồi lấy trung bình. Dữ liệu của Flux thường có cột _time, _measurement, _field, _value. **createEmpty: false** bỏ những cửa sổ rỗng, vì vậy kết quả không chứng minh cảm biến đã gửi liên tục.

Khi nghi ngờ đã ghi nhưng không thấy dữ liệu, kiểm tra raw trước:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "weather")
  |> limit(n: 20)
~~~

Sau 15 phút, điểm vừa ghi sẽ không còn thuộc truy vấn -15m. Ghi điểm mới hoặc nới phạm vi, nhưng vẫn phải nằm trong retention.

### 6.2. Nhánh B — InfluxDB 1.x

Giả sử **database iot** của 1.x có measurement weather cùng schema. **InfluxQL** tính mean theo 5 phút:

~~~sql
SELECT MEAN("temperature_c") AS "mean_c"
FROM "weather"
WHERE time >= now() - 1h AND "site" = 'hn-01'
GROUP BY time(5m), "sensor"
fill(none)
~~~

Đây là **InfluxQL**, không phải SQL chuẩn và không phải Flux. InfluxDB OSS 2.x cũng hỗ trợ truy vấn InfluxQL qua compatibility API nếu có **DBRP mapping** phù hợp; không thể chỉ thay chữ database bằng bucket rồi giả định câu lệnh hoạt động. Trong 1.x, quản lý database/retention policy cũng là bước vận hành bắt buộc.

### 6.3. Nhánh C — InfluxDB 3 Core

Giả sử 3 Core chạy ở http://localhost:8181 và biến môi trường **INFLUXDB3_AUTH_TOKEN** đã thiết lập (token có quyền quản trị để tạo database). Ví dụ CLI tạo database có retention 30 ngày, ghi điểm mới và đọc lại:

~~~bash
influxdb3 create database --retention-period 30d iot_raw

influxdb3 write --database iot_raw \
  'weather,site=hn-01,sensor=th-07 temperature_c=26.7,humidity_pct=74.2,battery_v=3.81'

influxdb3 query --database iot_raw \
  "SELECT time, site, sensor, temperature_c
   FROM weather
   ORDER BY time DESC
   LIMIT 10"
~~~

Trong 3 Core, measurement weather được truy vấn dưới dạng table weather. SQL tổng hợp theo cửa sổ:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  sensor,
  AVG(temperature_c) AS mean_c
FROM weather
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hn-01'
  AND sensor = 'th-07'
GROUP BY 1, site, sensor
ORDER BY window_start;
~~~

Chạy bằng CLI **influxdb3 query --database iot_raw** (mặc định ngôn ngữ sql), hoặc endpoint/query UI tương thích. 3 Core cũng có **--language influxql** nếu cần tương thích InfluxQL; **không hỗ trợ Flux**.

**Lưu ý quan trọng về 3 Core:** theo tài liệu, khoảng thời gian truy vấn được giới hạn thông thường **xấp xỉ 72 giờ** ở cấu hình số file truy vấn mặc định, dù dữ liệu cũ có thể được giữ bằng retention dài hơn. **Retention 30 ngày không đồng nghĩa với truy vấn tùy ý 30 ngày bằng 3 Core.** Khi cần phân tích lịch sử dài, cần xem InfluxDB 3 Enterprise, công cụ đọc Parquet hoặc kiến trúc bổ sung. Tăng giới hạn quét file có thể làm query chậm và tăng nguy cơ cạn RAM.

### 6.4. Câu hỏi tự kiểm tra

1. Vì sao hai điểm có cùng timestamp nhưng sensor tag khác nhau được xem là hai nguồn đo riêng?
2. Trung bình 5 phút có biểu diễn đúng đỉnh nhiệt độ kéo dài 2 giây không? Khi nào dùng max?
3. Nếu cảm biến không gửi gì trong 20 phút, query bỏ empty windows cho thấy điều gì? Loại cảnh báo nào cần thêm?
4. Vì sao port 8086 hoặc tên endpoint /api/v2/write không tự khẳng định server đang chạy OSS 2.x?

## 7. Thu thập liên tục với Telegraf

**Telegraf** là agent theo plugin: **inputs** lấy số liệu từ CPU, RAM, MQTT, HTTP, dịch vụ; **processors/aggregators** xử lý; **outputs** gửi dữ liệu. Chạy thực tế cần ít nhất một input và một output.

Ví dụ **Telegraf → InfluxDB OSS 2.x**, file cấu hình **telegraf.conf**:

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
  token = "${INFLUX_TOKEN}"
  organization = "training"
  bucket = "iot_raw"
~~~

Đặt biến môi trường INFLUX_TOKEN ở môi trường chạy Telegraf và bảo vệ token. Kiểm tra input trước, rồi chạy một lượt có ghi:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

**--test** thu thập rồi in ra stdout và **không ghi** output. **--once** chạy một chu kỳ gồm cả output, nên gửi metric tới InfluxDB. Để agent chạy liên tục, dùng **telegraf --config telegraf.conf** qua trình quản lý dịch vụ. Kiểm chứng bằng Flux (2.x):

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and r._field == "usage_idle"
  )
  |> limit(n: 20)
~~~

**Nếu thu thập vào InfluxDB 3 Core:** với **Telegraf 1.38+**, có output **influxdb_v3** dùng API ghi native, chỉ thay đoạn output và giữ input CPU:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "iot_raw"
~~~

Nếu cần dùng Telegraf cũ, output **influxdb_v2** có thể ghi qua compatibility API của 3 Core; khi ấy **organization = ""** và **bucket = "iot_raw"** là tên database v3, không dùng organization training như nhánh OSS 2.x.

Khi nối MQTT/cảm biến thật, cần xác định input payload, ai gắn timestamp, chu kỳ lấy mẫu, batch, retry, buffer, khả năng mất mẫu sau sự cố mạng và trật tự dữ liệu đến muộn. Nếu input chưa tạo được metric đúng, không nên bắt đầu bằng sửa câu lệnh SQL.

## 8. Lưu giữ, tổng hợp và phục hồi

Đặt retention dựa trên mục đích sử dụng:

| Tầng | Dữ liệu | Độ phân giải | Giữ liệu ví dụ | Mục đích |
| --- | --- | --- | --- | --- |
| raw | weather với từng phép đo | 10 giây | 7 ngày | Điều tra hiện tượng ngắn và kiểm tra sensor. |
| summary_5m | min/max/mean/count | 5 phút | 90 ngày | Dashboard ngày/tuần và báo cáo. |
| summary_1h | min/max/sum/count | 1 giờ | 1 năm | Xu hướng mùa vụ và số liệu dài hạn. |

Quản trị theo phiên bản:

1. **InfluxDB 1.x:** retention policy thuộc database; cần hiểu shard, thời hạn và quy tắc quản trị theo bản đang chạy.
2. **InfluxDB OSS 2.x:** retention thuộc **bucket**; có thể dùng **Flux Tasks** để downsample sang bucket khác hoặc pipeline ngoài, và phải theo dõi task thất bại/chạy trùng/dữ liệu đến trễ.
3. **InfluxDB 3 Core:** retention đặt ở **database** khi tạo; trên Core không đổi trực tiếp retention sau khi tạo, muốn đổi thường phải tạo database mới và di chuyển dữ liệu. Điểm quá thời hạn có thể không còn query được trước khi bị xóa vật lý hoàn toàn. Giới hạn truy vấn lịch sử của Core là vấn đề **khác** retention.

Khi tổng hợp, phải xem phép thống kê có thể tổng hợp tiếp đúng cách không. **AVG của các AVG** chỉ đáng tin khi trọng số số mẫu bằng nhau; lưu thêm **sum/count** để tính mean có trọng số. Nếu cần phát hiện nhiệt độ tăng đột ngột, lưu cả **max**, không chỉ mean. Với sự kiện, phải cân nhắc giữ lịch sử riêng thay vì xóa đồng loạt theo metric raw.

**Retention không phải backup.** Cần xác định nơi lưu bản sao, RPO (mất dữ liệu tối đa chấp nhận), RTO (thời gian khôi phục), quyền khôi phục, lịch test và khả năng đọc đúng dữ liệu sau restore. Lệnh/snapshot/backup có thể khác nhau giữa OSS, Cloud, Core và Enterprise; chọn tài liệu đúng edition trước khi triển khai.

## 9. Cảnh báo: cả vượt ngưỡng và mất dữ liệu

Tối thiểu tạo **hai** loại cảnh báo:

| Tín hiệu | Điều kiện minh họa | Giảm nhiễu | Hành động |
| --- | --- | --- | --- |
| **Nhiệt độ cao** | max(temperature_c) trong 5 phút > 35 °C | Xác nhận đơn vị; yêu cầu 2 cửa sổ liên tiếp; ngưỡng phục hồi thấp hơn ngưỡng kích hoạt (hysteresis). | Kiểm tra dữ liệu raw và an toàn thiết bị. |
| **Im lặng/mất mẫu** | Không có điểm mới từ cảm biến quan trọng qua hơn 3 chu kỳ gửi dự kiến | Xét jitter, lịch bảo trì và thời gian nguồn tạm ngừng hợp lệ. | Kiểm tra agent, mạng, token, lỗi ghi, thiết bị. |

Các ngưỡng chỉ minh họa, phải hiệu chỉnh theo thiết bị. Với cảm biến 10 giây/mẫu, 3 chu kỳ tương đương khoảng 30 giây nếu không có jitter. Cảnh báo mất dữ liệu không được phụ thuộc vào kết quả aggregate có **createEmpty: false**, bởi bỏ cửa sổ trống có thể che giấu tình trạng im lặng.

Trong **OSS 2.x**, quy trình thông dụng là **Check → status trong _monitoring → Notification Rule → Notification Endpoint**, hoặc custom check/Flux Task. Trên 1.x thường có Kapacitor/hệ ngoài; trên 3.x có thể dùng Processing Engine hoặc hệ alert ngoài tùy edition. Không mặc định giao diện cảnh báo của OSS 2.x sẽ tồn tại nguyên vẹn trên 3 Core.

Một cảnh báo vận hành tốt phải có: tên rõ, nguồn bị ảnh hưởng, query và window, ngưỡng kích hoạt và khôi phục, xử lý no-data, mức độ, chống lặp, endpoint, dashboard liên quan, người phụ trách và runbook. Kiểm tra được cả trạng thái **FIRING** và **RESOLVED** trong môi trường lab.

## 10. Quan sát và tối ưu vận hành

| Nhóm | Chỉ số nên theo dõi | Câu hỏi điều tra |
| --- | --- | --- |
| **Ingestion** | Points/s, write errors, retries, lag từ timestamp sự kiện đến lúc truy vấn thấy | Input ngừng, buffer đầy, token sai, server từ chối? |
| **Query** | p50/p95 latency, timeout, lượng dữ liệu/file quét | Query lọc time/tag đủ sớm chưa, có cần summary? |
| **Storage** | Tăng dung lượng, tuổi dữ liệu, sự chậm trễ của downsample/retention | Raw và summary đang trùng lặp hoặc giữ quá lâu? |
| **Data quality** | Mẫu thiếu/trùng, timestamp tương lai, đổi kiểu field, đơn vị sai | Thiết bị sai đồng hồ hoặc mapping sai? |
| **Security/recovery** | Lỗi auth, token quyền quá rộng, TLS, kết quả restore thử | Có thể khôi phục số liệu và quyền đúng cam kết? |

Thứ tự tối ưu hợp lý:

1. **Đúng schema và đơn vị nguồn:** tên field ổn định, tag cần thiết; tránh nhãn ngẫu nhiên làm bùng cardinality trên TSM.
2. **Giảm dữ liệu phải quét:** time range và tag filter rõ, giới hạn kết quả. Đừng lấy toàn bộ lịch sử để vẽ 24 giờ.
3. **Dùng độ phân giải phù hợp:** dashboard 12 tháng không cần mọi mẫu 10 giây; tổng hợp mà vẫn giữ min/max/count đúng mục đích.
4. **Điều chỉnh đường ghi:** batch hợp lý, retry/backoff, nén khi thích hợp, theo dõi buffer và tác động khi agent mất kết nối.
5. **Đo trước và sau thay đổi:** so p95 query, points/s, độ trễ ingest, RAM/CPU, dung lượng và tính đúng dữ liệu.

**Đặc thù Core:** giới hạn số Parquet file trên mỗi query có thể hạn chế phạm vi truy vấn; tùy ý tăng giới hạn có thể làm query chậm và cạn bộ nhớ. Đối với phân tích lịch sử dài hoặc sản xuất, cần xem yêu cầu edition và kiến trúc lưu trữ.

### 10.1. Ba tình huống runbook

**A. Telegraf chạy nhưng dashboard không có dữ liệu:** dùng --test để xem input, --once để kiểm tra write; xem log và HTTP code; đối chiếu URL, token, org/bucket/database; query 15 phút gần nhất **không aggregate**; sau cùng kiểm tra timestamp/precision, timezone và retention.

**B. Query đột ngột chậm:** so khoảng thời gian và bộ lọc, cardinality/series, số bảng/file, tải CPU/RAM/I/O; thử thu hẹp time range và dùng summary; đo p95 trước/sau. Trên 3 Core kiểm tra giới hạn lịch sử và file trước khi tăng cấu hình.

**C. Dashboard hiển thị sai:** đọc lại raw của đúng sensor; đối chiếu đơn vị, UTC, field type, dữ liệu đến muộn và công thức (rate của counter, mean có trọng số, max theo cửa sổ). Không nên che lỗi nguồn bằng chỉnh đường biểu diễn.

## 11. Bài tập tổng hợp: từ cảm biến đến vận hành

**Bối cảnh:** một nhà máy có **500 cảm biến nhiệt độ** trên **20 trạm**, mỗi cảm biến gửi một mẫu mỗi **15 giây**. Kỹ thuật viên cần xem raw trong **14 ngày**, biểu đồ tổng hợp mỗi **5 phút** trong **90 ngày** và nhận cảnh báo khi vượt 35 °C kéo dài hoặc một trạm ngừng gửi. Hãy chọn **một sản phẩm InfluxDB cụ thể** và ghi rõ phiên bản khi đề xuất giải pháp.

**Sản phẩm cần nộp:**

1. **Schema contract**: measurement/table, tag/field, đơn vị °C, kiểu giá trị, timestamp nguồn; giải thích chọn sensor_id và station_id.
2. **Sizing**: 500/15 ≈ **33,3 points/s**; 33,3 × 86.400 ≈ **2.880.000 points/ngày** nếu mỗi sensor gửi một điểm/chu kỳ. Phân biệt số điểm với số field và dung lượng vật lý.
3. **Minh chứng ghi–đọc**: một dòng line protocol, API hoặc Telegraf phù hợp; query raw và query aggregate 5 phút bằng ngôn ngữ của phiên bản đã chọn.
4. **Vòng đời**: raw 14 ngày, summary 5 phút 90 ngày, lưu min/max và sum/count nếu cần, kiểm soát task/pipeline chạy lỗi hoặc dữ liệu đến muộn.
5. **Hai alert và runbook**: ngưỡng nhiệt độ và mất dữ liệu; cửa sổ, mức ưu tiên, người nhận, thử kích hoạt và khôi phục.
6. **Theo dõi vận hành**: points/s, ingest lag, error, query latency, dung lượng, backup/restore; cách đối chiếu số mẫu kỳ vọng và thực nhận.

**Gợi ý đánh giá:** site/station_id/sensor_id là tags hợp lý khi cần lọc từng nguồn; temperature_c là field số. Không được dùng timestamp máy chủ thay cho thời gian đo của thiết bị mà không cân nhắc gián đoạn mạng. Cảnh báo no-data độc lập với cảnh báo nhiệt độ. Nếu chọn 3 Core, phải giải thích rõ hạn chế query lịch sử khoảng 72 giờ và phương án cho báo cáo 90 ngày.

## 12. Tự đánh giá trước khi sang các chủ đề chuyên sâu

- [ ] Chỉ ra được measurement/table, tags, fields, timestamp và precision trong một dòng line protocol.
- [ ] Nêu được vì sao nhiệt độ là field, vì sao request_id ngẫu nhiên làm tăng cardinality trên TSM 1.x/2.x.
- [ ] Xác minh sản phẩm/phiên bản và chạy đúng một ngôn ngữ query được hỗ trợ.
- [ ] Ghi thành công một điểm, sau đó **đọc lại** đúng giá trị bằng bộ lọc thời gian.
- [ ] Phân biệt gauge, counter, event; mean/max/rate; cửa sổ trống và mẫu giá trị 0.
- [ ] Chạy Telegraf --test và --once, hiểu lệnh nào thật sự gửi output.
- [ ] Phân biệt retention policy 1.x, bucket retention 2.x và database retention 3 Core; biết retention khác backup.
- [ ] Có cách cảnh báo **giá trị sai** và **dữ liệu biến mất**.
- [ ] Chẩn đoán được luồng **nguồn → Telegraf → API → storage → query → dashboard**.

Đạt các tiêu chí này mới nên chuyển sang schema nâng cao, truy vấn gap filling, high cardinality, nhiều nguồn đo, tích hợp hệ giám sát và diễn tập sự cố có tải thực tế.

## 13. Nguồn tham khảo theo phiên bản

Các liên kết sau giúp kiểm tra lại cú pháp, giới hạn và API đúng sản phẩm khi triển khai:

- [Nhận diện phiên bản InfluxDB](https://docs.influxdata.com/platform/identify-version/): phân biệt OSS, Cloud, Core, Enterprise và cổng thường gặp.
- [InfluxDB OSS 2.x: Write API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/) và [Flux query](https://docs.influxdata.com/influxdb/v2/query-data/flux/): org, bucket, token, truy vấn theo cửa sổ.
- [InfluxDB OSS 2.x: Alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/): checks, notification rules, endpoints.
- [InfluxDB 3 Core: Schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) và [SQL/InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/): mô hình table và giới hạn query.
- [InfluxDB 3 Core: Database và retention](https://docs.influxdata.com/influxdb3/core/admin/databases/) và [Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/): lựa chọn giữ liệu, output native/compatibility.
- [Telegraf: Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): phân biệt --test và --once.

**Kết quả cuối bài:** người học có thể giải thích được phép đo đi từ lúc xuất hiện đến lúc hiển thị, vì sao có thể sai, được giữ bao lâu, và khi nào hệ thống phải cảnh báo. Đó là nền tảng để học sâu các phần còn lại của InfluxDB.
