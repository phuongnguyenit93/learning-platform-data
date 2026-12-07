# Xây dashboard Grafana và kiểm tra cảnh báo mất dữ liệu

> **Chương:** Thực hành tổng hợp. **Phạm vi:** kết nối Grafana với InfluxDB, xây dashboard giám sát telemetry và data freshness, tạo alert phát hiện sensor/host ngừng gửi dữ liệu, kiểm tra trạng thái No Data/Missing Series/Error, định tuyến thông báo và thực hiện bài lab mất kết nối rồi phục hồi. Ví dụ phân biệt InfluxDB 1.x/2.x/3.x và query language tương ứng.

Một dashboard đẹp chưa chắc phát hiện được dữ liệu đã ngừng chảy. Khi sensor mất mạng, panel có thể chỉ trống; khi một thiết bị biến mất khỏi kết quả truy vấn nhiều chiều, alert instance cũ có thể được Grafana đánh dấu là MissingSeries rồi resolve. Nếu không có danh sách thiết bị được kỳ vọng phải gửi dữ liệu, hệ thống không biết một series biến mất là sự cố hay thiết bị đã được tháo khỏi vận hành.

Bài thực hành này xây hai lớp quan sát:

1. **Dashboard:** cho biết hệ thống đang thu thập gì, dữ liệu mới đến đâu, thiết bị nào đang hoạt động và xu hướng metrics ra sao.
2. **Alerting:** so sánh dữ liệu quan sát được với danh sách nguồn phải có, phát hiện mất telemetry theo từng thiết bị, đồng thời phân biệt lỗi truy vấn hoặc mất kết nối datasource.

Điểm quan trọng là phải có **expected inventory** (danh sách nguồn dữ liệu đang được kỳ vọng) hoặc một heartbeat độc lập. Chỉ truy vấn các series đang tồn tại không đủ để phát hiện chắc chắn một series đã biến mất.

## 1. Mục tiêu thực hành

Sau bài này, bạn có thể:

1. Kết nối Grafana tới InfluxDB bằng đúng product, query language và credentials.
2. Tạo dashboard theo dõi ingest, sensor values, data freshness và tình trạng thiết bị.
3. Dùng dashboard variables để lọc theo site, device và khoảng thời gian.
4. Viết query InfluxQL, Flux hoặc SQL đúng với thế hệ InfluxDB.
5. Tạo inventory cho những thiết bị phải gửi telemetry.
6. Viết alert phát hiện thiết bị không có dữ liệu mới trong ngưỡng thời gian.
7. Phân biệt No Data, Missing Series và Error trong Grafana Alerting.
8. Tạo contact point, notification policy và nội dung thông báo có ngữ cảnh.
9. Mô phỏng mất dữ liệu, khôi phục đường truyền và xác minh alert lifecycle.
10. Lưu dashboard, alert rules và test evidence để có thể bàn giao cho đội vận hành.

## 2. Kiến trúc lab và luồng dữ liệu

Giả sử hệ thống có nhiều cảm biến nhiệt độ ở các nhà máy. Telegraf hoặc ứng dụng thiết bị gửi dữ liệu vào InfluxDB; Grafana đọc dữ liệu để hiển thị và đánh giá alert.

```mermaid
flowchart LR
    S[Sensor / Gateway] --> T[Telegraf or App]
    T -->|Line Protocol| I[(InfluxDB)]
    E[Device Inventory] --> I
    I -->|Queries| G[Grafana]
    G --> D[Dashboard panels]
    G --> A[Grafana-managed alert rules]
    A --> N[Contact point / Notification policy]
    N --> O[On-call / Email / Webhook]
```

Trong luồng này, inventory là dữ liệu mô tả những thiết bị đang được kỳ vọng hoạt động. Inventory phải được quản lý từ nguồn cấu hình đáng tin cậy, chẳng hạn CMDB, registry thiết bị hoặc deployment configuration. Không tạo inventory bằng cách lấy danh sách tag values từ chính telemetry đang cần kiểm tra: khi sensor ngừng gửi, danh sách đó có thể mất luôn thiết bị cần cảnh báo.

### 2.1 Dữ liệu telemetry mẫu

Line protocol cho một sensor:

```text
sensor_reading,site=plant-a,device_id=sensor-01 temperature_c=23.6,humidity_pct=61.4 1796630400000000000
```

Các tag `site` và `device_id` dùng để lọc/nhóm; fields `temperature_c` và `humidity_pct` là giá trị đo. Timestamp là event time do thiết bị hoặc gateway tạo. Giữ timestamp gốc qua retry; không thay bằng thời điểm Grafana query hoặc thời điểm Telegraf flush.

### 2.2 Inventory mẫu

Với InfluxDB 3, có thể lưu danh sách thiết bị dự kiến trong table `device_inventory`; với InfluxDB 2.x, lưu trong measurement cùng tên ở bucket cấu hình riêng:

```text
device_inventory,site=plant-a,device_id=sensor-01 enabled=true,expected_interval_seconds=60i 1796600000000000000
device_inventory,site=plant-a,device_id=sensor-02 enabled=true,expected_interval_seconds=60i 1796600000000000000
device_inventory,site=plant-b,device_id=sensor-03 enabled=true,expected_interval_seconds=60i 1796600000000000000
```

Chỉ thiết bị có `enabled=true` mới nằm trong tập cần cảnh báo. Khi thiết bị được tháo khỏi hệ thống, cập nhật inventory theo quy trình quản lý tài sản; nếu không, Grafana sẽ báo mất dữ liệu cho một thiết bị không còn cần gửi.

Nếu inventory được lưu theo dạng time-series và mỗi lần thay đổi tạo point mới, query phải lấy trạng thái mới nhất của từng `(site, device_id)` rồi mới lọc `enabled=true`. Không lọc `enabled=true` trước khi lấy last value, vì một point cũ còn enabled có thể khiến thiết bị đã decommission vẫn bị xem là expected.

Giữ inventory lâu hơn cửa sổ truy vấn last-seen. Nếu database có retention ngắn, có thể đặt inventory ở database/bucket riêng hoặc phát lại snapshot inventory định kỳ. Một inventory point hết retention sẽ khiến thiết bị biến mất khỏi tập expected và làm cảnh báo mất dữ liệu không còn phát hiện được.

### 2.3 Chọn chu kỳ thu thập và ngưỡng stale

Nếu thiết bị gửi mỗi 60 giây, ngưỡng stale 5 phút có thể là điểm khởi đầu. Không đặt threshold bằng đúng chu kỳ gửi: jitter, batch flush, mạng di động và retry có thể tạo trễ ngắn bình thường.

Một cách tính ban đầu:

\[
T_{stale} = k \times T_{expected} + T_{network\_allowance}
\]

Ví dụ chu kỳ 60 giây, cho phép trễ mạng/flush 60 giây và hệ số 3 thì ngưỡng khoảng 240 giây. Chọn threshold bằng số liệu latency/arrival thực tế và mức độ quan trọng của telemetry.

## 3. Chọn datasource và query language theo InfluxDB version

Grafana có InfluxDB data source tích hợp sẵn. Query language cần khớp product/edition; không chọn Flux chỉ vì dashboard cũ đang dùng Flux.

| InfluxDB product | Query language trong Grafana | Ghi chú |
|---|---|---|
| OSS 1.x | InfluxQL; Flux từ 1.8+ | InfluxQL là lựa chọn chính; Flux phụ thuộc phiên bản |
| OSS 2.x | Flux, InfluxQL | InfluxQL cần DBRP mapping |
| Enterprise 1.x | InfluxQL, Flux | Kiểm tra version và cấu hình |
| Cloud TSM | InfluxQL, Flux | Có thể có eventual consistency |
| OSS 3.x | SQL, InfluxQL | Flux không được hỗ trợ |
| Enterprise 3.x | SQL, InfluxQL | Dùng SQL cho query mới |
| Cloud Dedicated / Clustered | SQL, InfluxQL | Chọn theo query needs và datasource support |
| Cloud Serverless | SQL, InfluxQL, Flux | Kiểm tra product/API surface trước khi cấu hình |

Với InfluxDB 3, SQL là lựa chọn được InfluxData khuyến nghị cho triển khai mới. InfluxQL vẫn hữu ích khi duy trì dashboard cũ; Flux không chạy trên InfluxDB 3.x. Các query language dùng endpoint và cấu hình datasource khác nhau.

### 3.1 Thêm InfluxDB datasource

Trong Grafana:

1. Mở **Connections → Data sources**.
2. Chọn **Add data source → InfluxDB**.
3. Đặt tên dễ nhận biết, ví dụ `InfluxDB-Telemetry-Prod`.
4. Nhập URL của InfluxDB API và chọn đúng Product.
5. Chọn Query language phù hợp với version.
6. Điền các trường Database settings và Authentication.
7. Chọn **Save & test**; sửa lỗi trước khi tạo dashboard.

Các trường thường gặp:

| Thế hệ / ngôn ngữ | Thông tin kết nối cần chuẩn bị |
|---|---|
| InfluxDB 1.x + InfluxQL | URL, database, user/password nếu bật auth; retention policy nếu cần |
| InfluxDB 2.x + Flux | URL, organization, default bucket và API token |
| InfluxDB 2.x + InfluxQL | URL, database/retention policy và DBRP mapping |
| InfluxDB 3.x + SQL | URL, database và token |
| InfluxDB 3.x + InfluxQL | URL, DBRP/database mapping theo product và token |

Dùng token chỉ có quyền đọc database/bucket cần hiển thị. Không dùng admin token cho datasource dashboard thông thường. Với InfluxDB 2.x, token phải có read permission trên bucket; với InfluxDB 3, token phải được cấp quyền query database tương ứng. Lưu secret trong Grafana secure fields hoặc secret manager; không đưa token vào query, dashboard JSON hay panel description.

Nếu Save & test thất bại, kiểm tra URL/port, TLS CA, token, product selection, query language, database/bucket và DBRP mapping. Query language sai version có thể khiến health check hoặc panel query lỗi dù endpoint vẫn truy cập được.

## 4. Thiết kế dashboard theo câu hỏi vận hành

Tạo dashboard mới trong Grafana bằng **Dashboards → New → New dashboard → Add visualization**. Đặt tên có phạm vi và owner, ví dụ `Plant Telemetry – Fleet Health`. Thêm mô tả nêu rõ dashboard theo dõi thiết bị nào, data source nào, chu kỳ gửi dự kiến, ngưỡng stale và link tới runbook.

Một dashboard thực dụng nên đi từ tổng quan đến chi tiết:

| Hàng | Panel | Câu hỏi cần trả lời | Visualization |
|---|---|---|---|
| 1 | Expected / Reporting / Stale devices | Bao nhiêu thiết bị đang được kỳ vọng, đang gửi và đã stale? | Stat |
| 1 | Latest ingest age | Dữ liệu mới nhất cách hiện tại bao lâu? | Stat |
| 1 | Write volume | Ingest có đang giảm hoặc dừng hoàn toàn? | Time series |
| 2 | Temperature by device | Sensor nào có nhiệt độ bất thường? | Time series |
| 2 | Humidity by device | Độ ẩm biến động ra sao? | Time series |
| 3 | Device last-seen table | Thiết bị nào đang stale, lần cuối gửi khi nào? | Table |
| 3 | Missing devices by site | Mất dữ liệu tập trung ở site nào? | Bar chart |
| 4 | Maintenance / deployment events | Có thay đổi vận hành nào trùng thời điểm mất dữ liệu? | Annotations / table |

### 4.1 Thứ tự và đơn vị

- Đặt các Stat tổng quan ở đầu dashboard để người trực thấy tình trạng ngay khi mở.
- Đặt chart xu hướng ở giữa, bảng thiết bị chi tiết ở cuối.
- Tách nhiệt độ (°C) và độ ẩm (%) thành panel riêng hoặc dùng trục Y riêng; không vẽ hai đại lượng khác đơn vị trên một trục.
- Đặt legend theo `site` và `device_id`, tránh tên series khó hiểu.
- Dùng màu/threshold nhất quán: xanh là bình thường, vàng là gần stale, đỏ là quá ngưỡng.
- Bật tooltip để đối chiếu timestamp và giá trị tại điểm bất thường.

### 4.2 Time range và refresh

Đặt mặc định `Last 6 hours` hoặc khoảng thời gian phù hợp chu kỳ vận hành. Refresh 30–60 giây là điểm bắt đầu cho telemetry phút; nếu dữ liệu chỉ cập nhật mỗi 15 phút thì refresh mỗi 5 giây chỉ tăng tải query. Dùng dashboard time picker để xem lịch sử khi điều tra; alert rule có evaluation range riêng và không phụ thuộc time picker của dashboard.

### 4.3 Tài liệu và annotations

Thêm Text panel ghi:

- Ý nghĩa của từng panel và đơn vị đo.
- Chu kỳ gửi dự kiến và stale threshold.
- Owner/on-call và liên kết runbook.
- Cách phân biệt sensor offline với lỗi datasource.

Nếu có bảng events/deployments, cấu hình annotation query để đánh dấu thời điểm deploy, maintenance hoặc thay đổi cấu hình trên biểu đồ. Annotation query cần trả cột time và text; với SQL có thể dùng `$__timeFilter(time)` để giới hạn theo dashboard range.

## 5. Tạo dashboard variables để lọc site và device

Variables giúp một dashboard phục vụ nhiều nhà máy mà không cần nhân bản panel. Mở dashboard **Edit → Dashboard options → Variables**, sau đó tạo query variable `site` và `device_id`.

### 5.1 Variable site

Tạo variable:

- Name: `site`
- Type: Query
- Data source: InfluxDB datasource đã cấu hình
- Multi-value: bật nếu cần so sánh nhiều site
- Include All: bật nếu dashboard hỗ trợ xem toàn bộ site
- Refresh: On dashboard load hoặc On time range change tùy nguồn giá trị.

Ví dụ truy vấn danh sách site:

**InfluxQL:**

```sql
SHOW TAG VALUES FROM "sensor_reading" WITH KEY = "site" WHERE $timeFilter
```

**Flux:**

```flux
import "influxdata/influxdb/schema"

schema.tagValues(
  bucket: "telemetry",
  tag: "site",
  predicate: (r) => r._measurement == "sensor_reading",
  start: v.timeRangeStart,
  stop: v.timeRangeStop
)
```

**SQL (InfluxDB 3):**

```sql
SELECT DISTINCT site
FROM sensor_reading
WHERE $__timeFilter(time)
ORDER BY site
```

Metadata query mặc định có thể trả về tag values tồn tại ở toàn retention, kể cả sensor đã ngừng gửi từ lâu. Nếu muốn dropdown chỉ hiển thị site có dữ liệu trong time range hiện tại, thêm time filter và đặt Refresh = On time range change. Nếu muốn hiển thị cả site đang offline để điều tra, lấy danh sách từ inventory thay vì telemetry.

### 5.2 Variable device_id phụ thuộc site

Tạo query variable `device_id` phụ thuộc vào `$site`, để chọn site trước rồi mới chọn sensor. Ví dụ SQL:

```sql
SELECT DISTINCT device_id
FROM device_inventory
WHERE enabled = TRUE
  AND site IN (${site:sqlstring})
ORDER BY device_id
```

Với InfluxQL, dùng tag values và filter site:

```sql
SHOW TAG VALUES FROM "sensor_reading"
WITH KEY = "device_id"
WHERE "site" =~ /^$site$/
```

Đối với multi-value variables, dùng format phù hợp của Grafana như `${site:regex}` cho regex filter hoặc `${site:sqlstring}` cho SQL string list. Không nối chuỗi thủ công nếu biến có thể chứa ký tự đặc biệt.

### 5.3 Chọn All và kiểm soát query load

Nếu bật Include All, kiểm tra query khi All được chọn; một regex hoặc danh sách rất lớn có thể làm query nặng. Dùng chained variables vừa đủ, vì mỗi cấp phụ thuộc có thể kích hoạt truy vấn metadata mới. Với fleet lớn, cân nhắc lọc theo site trước rồi device sau, và giới hạn thời gian refresh metadata.

Với SQL query dùng `IN (${site:sqlstring})`, không đặt All value thành regex wildcard `.*` rồi coi đó là danh sách SQL hợp lệ. Tắt Include All cho variable SQL hoặc thiết kế giá trị All thành tập giá trị SQL được mở rộng đúng cách; kiểm tra query sau interpolation trước khi chia sẻ dashboard.

## 6. Tạo panel query cho sensor và ingest

Mỗi panel cần có một câu hỏi, query time-bounded và format phù hợp. Trong raw InfluxQL, luôn thêm `$timeFilter`, aggregation và `GROUP BY time($__interval)` cho dữ liệu dày; nếu bỏ time filter hoặc trả hàng trăm nghìn raw points, panel có thể rất chậm.

### 6.1 Panel nhiệt độ theo device

**InfluxQL (v1.x hoặc v2.x compatibility):**

```sql
SELECT mean("temperature_c") AS "temperature_c"
FROM "sensor_reading"
WHERE $timeFilter
  AND "site" =~ /^$site$/
  AND "device_id" =~ /^$device_id$/
GROUP BY time($__interval), "device_id" fill(null)
```

**Flux (InfluxDB 2.x):**

```flux
from(bucket: "telemetry")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c"
  )
  |> filter(fn: (r) =>
    r.site =~ /^${site:regex}$/ and
    r.device_id =~ /^${device_id:regex}$/
  )
  |> aggregateWindow(
    every: v.windowPeriod,
    fn: mean,
    createEmpty: false
  )
```

**SQL (InfluxDB 3):**

```sql
SELECT
  $__dateBin(time) AS time,
  site,
  device_id,
  AVG(temperature_c) AS temperature_c
FROM sensor_reading
WHERE $__timeFilter(time)
  AND site IN (${site:sqlstring})
  AND device_id IN (${device_id:sqlstring})
GROUP BY 1, site, device_id
ORDER BY time, site, device_id
```

Trong panel options, chọn visualization **Time series**, unit Celsius (°C), display name chứa site/device và legend dễ đọc. Với humidity, đổi field sang `humidity_pct` và unit sang percent. Nếu dùng multi-value variable, kiểm tra interpolation format; một biến có một giá trị và một biến có nhiều giá trị phải đều chạy đúng.

### 6.2 Panel write volume

Dùng số sample theo time bucket để phát hiện ingest giảm hoặc dừng. Đây là tín hiệu tổng hợp, không thay thế alert theo từng device.

**InfluxQL:**

```sql
SELECT COUNT("temperature_c") AS "samples"
FROM "sensor_reading"
WHERE $timeFilter
GROUP BY time($__interval) fill(0)
```

**Flux:**

```flux
from(bucket: "telemetry")
  |> range(start: v.timeRangeStart, stop: v.timeRangeStop)
  |> filter(fn: (r) =>
    r._measurement == "sensor_reading" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(
    every: v.windowPeriod,
    fn: count,
    createEmpty: false
  )
```

**SQL:**

```sql
SELECT
  $__dateBin(time) AS time,
  COUNT(*) AS samples
FROM sensor_reading
WHERE $__timeFilter(time)
GROUP BY $__dateBin(time)
ORDER BY time
```

Chọn `fill(0)` cho InfluxQL khi mục tiêu là hiển thị bucket không có sample thành 0; với Flux/SQL, việc tạo bucket rỗng phụ thuộc query và gap-fill behavior. Không dùng giá trị 0 để thay missing data nếu cần alert phát hiện mất nguồn: 0 có thể là kết quả hợp lệ của aggregation, trong khi query không trả series là một trạng thái khác.

### 6.3 Panel bảng thiết bị và last seen

Bảng này giúp người vận hành điều tra thiết bị cụ thể. Với InfluxDB 3 SQL, lấy timestamp mới nhất theo từng device:

```sql
SELECT
  site,
  device_id,
  MAX(time) AS last_seen
FROM sensor_reading
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device_id
ORDER BY last_seen ASC
```

Bảng trên chỉ hiển thị thiết bị có dữ liệu trong 24 giờ. Nó hữu ích để xem thiết bị đang hoạt động gần đây, nhưng không liệt kê được thiết bị đã im lặng lâu hơn 24 giờ. Để phát hiện mất dữ liệu, dùng query inventory ở phần tiếp theo; không dùng riêng panel này làm nguồn sự thật cho expected device count.

### 6.4 Chuẩn hóa panel và hiệu năng

- Giới hạn time range, dùng aggregation phù hợp và tránh query raw points khi không cần.
- Chọn Min time interval theo chu kỳ thu thập; không group theo 1 giây nếu dữ liệu chỉ đến mỗi phút.
- Đặt alias/display name rõ ràng, units đúng và thresholds có ý nghĩa.
- Dùng transformations chỉ khi cần đổi định dạng; ưu tiên query đã trả đúng schema.
- Dùng Explore để kiểm tra query trước khi đưa vào dashboard.
- Khi panel trống, xác minh query trực tiếp trên InfluxDB, time filter, measurement/table, field type và permissions trước khi đổi visualization.

## 7. Phát hiện mất dữ liệu bằng expected inventory và last-seen

### 7.1 Vì sao chỉ đặt No Data là chưa đủ?

Có ba tình huống khác nhau:

1. **No Data:** query chạy thành công nhưng không trả bất kỳ point/series nào.
2. **Missing Series:** query vẫn trả dữ liệu cho một số dimensions, nhưng một device/series trước đó không còn xuất hiện.
3. **Error:** query không thực thi được do timeout, permission, datasource/network hoặc syntax.

Nếu toàn bộ telemetry dừng, Grafana có thể đưa alert rule vào No Data. Nhưng nếu chỉ một sensor ngừng gửi trong khi các sensor khác vẫn gửi, query nhiều chiều vẫn có dữ liệu. Grafana coi series biến mất là MissingSeries; alert instance cũ mặc định được giữ hai evaluation intervals rồi chuyển Normal/MissingSeries và bị loại khỏi danh sách. Hành vi này giảm noise cho workload ephemeral, nhưng không tự tạo alert “sensor offline”.

Cách đáng tin cậy là tạo một dòng kết quả cho **mọi thiết bị được kỳ vọng**, kể cả khi không có telemetry. Query sẽ so inventory với last-seen và trả `missing=1` hoặc `missing=0` cho từng thiết bị.

### 7.2 InfluxDB 3 SQL: LEFT JOIN inventory với telemetry

Giả sử có hai bảng `device_inventory` và `sensor_reading`. Bảng inventory có `site`, `device_id`, `enabled`; telemetry có `site`, `device_id`, `time` và fields đo. Query alert:

```sql
WITH expected AS (
  SELECT site, device_id
  FROM (
    SELECT
      site,
      device_id,
      last_value(enabled ORDER BY time) AS enabled
    FROM device_inventory
    GROUP BY site, device_id
  ) AS inventory_state
  WHERE enabled = TRUE
),
observed AS (
  SELECT site, device_id, MAX(time) AS last_seen
  FROM sensor_reading
  WHERE time >= now() - INTERVAL '24 hours'
  GROUP BY site, device_id
)
SELECT
  e.site,
  e.device_id,
  CASE
    WHEN o.last_seen IS NULL THEN 1
    WHEN o.last_seen < now() - INTERVAL '5 minutes' THEN 1
    ELSE 0
  END AS missing
FROM expected AS e
LEFT JOIN observed AS o
  ON e.site = o.site
  AND e.device_id = o.device_id
ORDER BY e.site, e.device_id
```

Query trả một row cho mỗi thiết bị đang enabled. `missing=1` nghĩa không có sample trong cửa sổ quan sát hoặc last_seen cũ hơn 5 phút; `missing=0` nghĩa thiết bị còn gửi gần đây. Cửa sổ observed 24 giờ phải dài hơn stale threshold và phù hợp retention; nếu retention ngắn hơn, điều chỉnh cửa sổ và hiểu rằng thiết bị không gửi lâu hơn cửa sổ sẽ được xem như chưa từng có sample gần đây.

Khi tạo Grafana alert từ query dạng table, giữ một cột numeric (`missing`) và các cột phân loại (`site`, `device_id`) để tạo alert instance theo thiết bị. Đặt condition `missing IS ABOVE 0` hoặc Reduce/Threshold tương đương. Kiểm tra Preview để chắc mỗi row được nhận diện bằng labels site/device_id.

### 7.3 InfluxDB 2.x Flux: left join inventory với last-seen

Flux 0.172+ có `join.left()` cho left outer join. Ví dụ dưới đây lấy danh sách thiết bị enabled từ bucket inventory, lấy sample gần nhất từ bucket telemetry, rồi tạo cờ missing:

```flux
import "join"

expected =
  from(bucket: "inventory")
    |> range(start: -365d)
    |> filter(fn: (r) =>
      r._measurement == "device_inventory" and
      r._field == "enabled"
    )
    |> group(columns: ["site", "device_id"])
    |> last()
    |> filter(fn: (r) => r._value == true)
    |> keep(columns: ["site", "device_id"])
    |> group()

observed =
  from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
      r._measurement == "sensor_reading" and
      r._field == "temperature_c"
    )
    |> group(columns: ["site", "device_id"])
    |> last()
    |> keep(columns: ["site", "device_id", "_time"])
    |> group()

join.left(
  left: expected,
  right: observed,
  on: (l, r) => l.site == r.site and l.device_id == r.device_id,
  as: (l, r) => ({
    site: l.site,
    device_id: l.device_id,
    last_seen: r._time
  })
)
  |> map(fn: (r) => ({
    site: r.site,
    device_id: r.device_id,
    missing:
      if exists r.last_seen then
        (if r.last_seen < now() - 5m then 1 else 0)
      else 1
  }))
```

Hai input được `group()` về cùng group key trước khi join; điều này quan trọng vì Flux join chỉ so sánh các table có group key tương ứng. Inventory phải còn tồn tại trong khoảng `range(start: -365d)`; nếu inventory chỉ ghi một lần lâu hơn khoảng này, hãy tăng range hoặc phát snapshot inventory định kỳ. Không dùng query này trên InfluxDB 3 vì Flux không được hỗ trợ ở thế hệ đó.

### 7.4 InfluxQL: giới hạn và cách xử lý

InfluxQL không có JOIN tổng quát như SQL hoặc Flux join package. Với fleet nhỏ và danh sách thiết bị cố định, có thể tạo một Grafana-managed alert rule riêng cho từng device:

```sql
SELECT last("temperature_c")
FROM "sensor_reading"
WHERE time > now() - 5m
  AND "site" = 'plant-a'
  AND "device_id" = 'sensor-01'
```

Nếu query của device đó không trả dữ liệu, cấu hình No Data state của rule thành Alerting hoặc dùng No Data notification có route riêng. Đặt tên rule và annotation chứa site/device vì `DatasourceNoData` là alert instance riêng và không kế thừa toàn bộ labels của series gốc.

Với fleet lớn hoặc thay đổi thường xuyên, không tạo thủ công hàng nghìn rule. Dùng watchdog/inventory service bên ngoài để tính last-seen theo expected devices rồi ghi một measurement cảnh báo vào InfluxDB, hoặc dùng một nguồn inventory hỗ trợ join. Ghi rõ giới hạn này trong kiến trúc; đừng nhầm việc Grafana tự resolve MissingSeries với một cảnh báo thiết bị đã offline.

## 8. Tạo Grafana-managed alert rule cho mất telemetry

Grafana hiện khuyến nghị Grafana-managed alert rules cho alert rule mới. Các rule này có thể query InfluxDB, dùng expressions và cấu hình riêng cách xử lý No Data/Error. No Data và Error states chỉ áp dụng cho Grafana-managed rules; không mặc định giả định data source-managed rule có cùng behavior.

### 8.1 Tạo rule từ query inventory

1. Mở **Alerting → Alert rules → New alert rule**.
2. Đặt tên rõ ràng, ví dụ `InfluxDB - Sensor telemetry missing`.
3. Chọn InfluxDB datasource.
4. Dán query inventory/last-seen phù hợp với InfluxDB version.
5. Chọn format trả về dạng Table nếu query trả `site`, `device_id`, `missing`.
6. Preview query và xác minh có một row cho mỗi thiết bị enabled.
7. Tạo condition: Reduce `Last` trên cột `missing`, sau đó Threshold `IS ABOVE 0`.
8. Đặt evaluation group/interval, pending period và labels/annotations.
9. Cấu hình No Data/Error handling.
10. Preview alert instances và Save rule.

Query alert nên trả giá trị numeric duy nhất để so ngưỡng; các cột site/device đóng vai trò labels. Khi query trả `missing=0`, alert instance bình thường; khi trả `missing=1`, alert instance tương ứng chuyển Pending rồi Alerting sau pending period.

### 8.2 Evaluation interval và pending period

Ví dụ cấu hình ban đầu:

| Setting | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| Stale threshold trong query | 5 phút | Last-seen cũ hơn 5 phút được coi là mất dữ liệu |
| Evaluation interval | 1 phút | Grafana kiểm tra rule mỗi phút |
| Pending period | 2 phút | Điều kiện phải tồn tại liên tục 2 phút trước khi firing |
| Keep firing for | 1 phút | Giữ alert ngắn sau khi condition hết để tránh flapping |

Độ trễ phát hiện thực tế lớn hơn stale threshold vì còn evaluation interval và pending period. Với threshold 5 phút, evaluation 1 phút và pending 2 phút, thời gian từ sample cuối tới notification có thể xấp xỉ 7–8 phút. Chọn giá trị theo SLA phát hiện và tần suất gửi của sensor.

### 8.3 Labels và annotations

Dùng labels ổn định để định tuyến:

- `service`: `database_engine_time_series_influxdb`
- `severity`: `warning` hoặc `critical`
- `team`: owner/on-call team
- `site`: lấy từ kết quả query
- `device_id`: lấy từ kết quả query

Annotations nên nói rõ điều kiện và hành động:

```yaml
summary: "Sensor telemetry missing: {{ $labels.device_id }}"
description: >-
  Device {{ $labels.device_id }} at {{ $labels.site }} has not reported
  telemetry within the configured stale threshold. Check gateway,
  Telegraf output, network path, and the last successful write.
runbook_url: "https://runbooks.example.net/telemetry/device-missing"
```

Thay runbook URL bằng tài liệu vận hành thực tế. Không đưa token, password hoặc dữ liệu nhạy cảm vào labels/annotations vì chúng có thể xuất hiện trong notification và alert history.

### 8.4 Cấu hình No Data và Error

Trong phần **Configure no data and error handling**:

- **No Data:** mặc định Grafana tạo alert instance riêng tên `DatasourceNoData`. Có thể chọn Alerting nếu muốn trạng thái rule chuyển Alerting khi không có dữ liệu, Normal nếu bỏ qua, hoặc Keep Last State nếu muốn giữ trạng thái trước.
- **Error:** query timeout, lỗi quyền hoặc datasource không truy cập được sẽ thành Error state. Không xem Error là thiết bị offline; đây có thể là lỗi hạ tầng giám sát.
- **Missing Series:** series biến mất trong query nhiều chiều không đồng nghĩa No Data. Grafana-managed alert mặc định giữ alert instance cũ hai evaluation intervals rồi đánh dấu Normal/MissingSeries và evict.

Với query inventory, nếu tất cả thiết bị đều được liệt kê thì một sensor offline vẫn trả một row `missing=1`; do đó alert per-device không biến mất. Nếu toàn bộ inventory query không trả row hoặc datasource hỏng, No Data/Error alert sẽ báo vấn đề ở lớp kiểm tra. Route riêng `DatasourceNoData` và `DatasourceError` vì chúng có labels khác alert instance ban đầu; notification policy chỉ match labels thực tế của alert đặc biệt này.

## 9. Contact point và notification policy

### 9.1 Tạo contact point

1. Mở **Alerting → Contact points**.
2. Chọn **Add contact point** và đặt tên theo nhóm nhận thông báo.
3. Chọn integration được tổ chức sử dụng, ví dụ email, Slack, webhook hoặc incident-management system.
4. Cấu hình đích nhận và message template.
5. Dùng **Test** để xác nhận Grafana gửi được notification.
6. Lưu contact point và giới hạn quyền chỉnh sửa theo team.

Không đưa URL webhook có secret hoặc API key vào dashboard. Dùng secure configuration và quy trình rotate credential.

### 9.2 Route bằng notification policies

Notification policy định tuyến alert theo labels. Một cấu trúc có thể dùng:

| Matcher | Contact point | Mục đích |
|---|---|---|
| `service=database_engine_time_series_influxdb`, `severity=critical` | On-call / incident | Mất telemetry ảnh hưởng vận hành |
| `service=database_engine_time_series_influxdb`, `severity=warning` | Team email/chat | Một số thiết bị stale |
| `alertname=DatasourceNoData` | Monitoring platform owner | Query không trả dữ liệu |
| `alertname=DatasourceError` | Monitoring platform owner | Datasource/query evaluation lỗi |

Alert instance `DatasourceNoData`/`DatasourceError` có nhãn riêng như alertname, datasource UID và rule name; không giả định nó mang theo site/device labels của alert gốc. Kiểm tra labels thật trong Preview hoặc Alert instances rồi mới tạo matcher.

### 9.3 Grouping và chống notification storm

Nếu hàng trăm sensor cùng mất kết nối, không gửi một notification riêng cho từng thiết bị. Group theo `alertname`, `site` hoặc `team`; để device_id trong alert instance/annotation. Cấu hình:

- Group wait để gom các alert gần nhau.
- Group interval để cập nhật nhóm alert đang firing.
- Repeat interval để nhắc lại nếu sự cố kéo dài.
- Mute timing/silence cho maintenance đã lên lịch.

Không mute alert mất dữ liệu trong toàn bộ thời gian dài chỉ để tránh noise. Tạo maintenance window có owner, thời gian bắt đầu/kết thúc và xác nhận alert trở lại sau khi kết thúc.

## 10. Bài lab end-to-end: từ telemetry tới cảnh báo

Lab này giả định có InfluxDB 2.x với bucket `telemetry` và `inventory`, hoặc InfluxDB 3 với database/table tương ứng. Dùng môi trường test riêng, không dừng agent production để thử nghiệm.

### Bước 1 — Chuẩn bị dữ liệu

1. Tạo database/bucket `telemetry` để nhận sensor readings.
2. Tạo database/bucket hoặc table inventory với danh sách thiết bị đang enabled.
3. Ghi ít nhất ba device ở hai site khác nhau.
4. Đảm bảo `device_id` và `site` là tags/dimensions ổn định ở cả inventory và telemetry.
5. Xác minh timestamp là event time và precision đã được cấu hình đúng.

Gửi sample vào InfluxDB 2.x:

```bash
curl --request POST \
  "$INFLUX_URL/api/v2/write?org=$INFLUX_ORG&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary 'sensor_reading,site=plant-a,device_id=sensor-01 temperature_c=23.6,humidity_pct=61.4 1796630400000000000'
```

Gửi sample vào InfluxDB 3 Core:

```bash
curl --request POST \
  "$INFLUX_URL/api/v3/write_lp?db=telemetry&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --data-binary 'sensor_reading,site=plant-a,device_id=sensor-01 temperature_c=23.6,humidity_pct=61.4 1796630400000000000'
```

Dùng đúng endpoint và precision của product. Nếu hệ thống thu thập qua Telegraf, xác minh output ghi đúng database/bucket và tag keys trước khi tạo dashboard.

### Bước 2 — Kiểm tra datasource

1. Trong Grafana, mở Explore.
2. Chọn InfluxDB datasource.
3. Chạy query nhỏ cho một sensor và khoảng thời gian ngắn.
4. Xác nhận time, `device_id` và field values hiển thị đúng.
5. Nếu query không có dữ liệu, kiểm tra time range, database/bucket, measurement/table, permissions và query language.

### Bước 3 — Tạo dashboard

Tạo dashboard `Plant Telemetry – Fleet Health` với các panel:

- Stat: expected devices.
- Stat: reporting devices.
- Stat: stale devices.
- Time series: temperature theo device.
- Time series: humidity theo device.
- Time series: samples per interval.
- Table: device last seen và trạng thái.
- Text: stale threshold, owner, runbook và quy tắc xử lý.

Thêm variables `site` và `device_id`; thử chọn từng site, nhiều device và All. Đặt refresh phù hợp với chu kỳ ingest.

### Bước 4 — Tạo query summary expected/reporting/stale

Với InfluxDB 3 SQL, có thể dùng chung CTE inventory và last-seen để tạo Stat panels:

```sql
WITH expected AS (
  SELECT site, device_id
  FROM (
    SELECT
      site,
      device_id,
      last_value(enabled ORDER BY time) AS enabled
    FROM device_inventory
    GROUP BY site, device_id
  ) AS inventory_state
  WHERE enabled = TRUE
),
observed AS (
  SELECT site, device_id, MAX(time) AS last_seen
  FROM sensor_reading
  WHERE time >= now() - INTERVAL '24 hours'
  GROUP BY site, device_id
),
status AS (
  SELECT
    e.site,
    e.device_id,
    CASE
      WHEN o.last_seen IS NULL THEN 1
      WHEN o.last_seen < now() - INTERVAL '5 minutes' THEN 1
      ELSE 0
    END AS missing
  FROM expected AS e
  LEFT JOIN observed AS o
    ON e.site = o.site AND e.device_id = o.device_id
)
SELECT
  COUNT(*) AS expected_devices,
  SUM(CASE WHEN missing = 0 THEN 1 ELSE 0 END) AS reporting_devices,
  COALESCE(SUM(missing), 0) AS stale_devices
FROM status
```

Tạo ba Stat panels từ ba cột kết quả hoặc dùng một Table panel tổng hợp. Nếu chia thành ba query riêng, giữ cùng điều kiện inventory, time window và stale threshold để các con số không mâu thuẫn.

Nếu `expected_devices=0`, kiểm tra inventory rỗng, token không đọc được bảng inventory hoặc query đang trỏ nhầm database. Không diễn giải trạng thái này là “không có thiết bị stale”; nên có kiểm tra riêng để cảnh báo inventory không khả dụng.

### Bước 5 — Tạo alert rule

Dùng query per-device ở mục 7.2 hoặc Flux ở mục 7.3. Cấu hình threshold `missing > 0`, evaluation mỗi phút và pending 2 phút. Đặt labels service/team/severity và annotations có site/device/runbook. Preview để chắc một alert instance được tạo cho từng thiết bị stale.

### Bước 6 — Tạo contact point và route

Tạo contact point cho nhóm trực, gửi test notification, rồi tạo notification policy theo service/severity. Thêm route riêng cho DatasourceNoData và DatasourceError. Xác minh notification có tên rule, site, device, last-seen context và runbook.

## 11. Kiểm thử mất dữ liệu và phục hồi

Không dừng agent trên production để thử alert. Dùng một device test, một gateway riêng hoặc chặn traffic ở môi trường staging.

### 11.1 Test bình thường

1. Bật ba sensor trong inventory.
2. Cho mỗi sensor gửi heartbeat/reading theo chu kỳ đã định.
3. Kiểm tra query inventory trả ba rows và `missing=0` cho cả ba.
4. Kiểm tra dashboard Stat: expected=3, reporting=3, stale=0.
5. Kiểm tra alert rule ở Normal và không có notification bất thường.

### 11.2 Test mất một thiết bị

1. Dừng agent hoặc chặn network của `sensor-02` trong staging.
2. Giữ `sensor-01` và `sensor-03` tiếp tục gửi.
3. Quan sát dashboard: reporting giảm, stale tăng; các panel khác vẫn có dữ liệu.
4. Sau stale threshold cộng evaluation/pending period, xác minh alert instance của `sensor-02` chuyển Alerting.
5. Xác minh notification có đúng site, device_id, rule và runbook.
6. Không chấp nhận trường hợp alert instance chỉ biến mất khỏi UI mà không có cảnh báo.

Test này chứng minh vì sao MissingSeries mặc định không đủ: query vẫn trả series cho hai thiết bị còn hoạt động, còn thiết bị thứ ba đã biến mất. Query inventory LEFT JOIN vẫn giữ row cho thiết bị thứ ba và đặt `missing=1`.

### 11.3 Test mất toàn bộ telemetry

1. Dừng tất cả test agents hoặc chặn output tới InfluxDB.
2. Xác minh inventory query vẫn chạy và trả `missing=1` cho mọi thiết bị.
3. Kiểm tra các alert per-device firing hoặc notification đã được group theo site.
4. Nếu InfluxDB datasource không truy cập được, xác minh rule vào Error state và notification route tới monitoring owner.
5. Nếu query chạy thành công nhưng không có row (ví dụ inventory bị xóa/hết retention), xác minh No Data được xử lý theo policy.

Phân biệt mất telemetry với mất datasource: nếu datasource không query được, không thể kết luận riêng thiết bị nào offline. Notification cần nói rõ đây là lỗi hệ thống giám sát/datasource.

### 11.4 Test phục hồi

1. Khôi phục network hoặc bật lại Telegraf/input.
2. Gửi một point mới với event timestamp hiện tại và tag identity đúng.
3. Chờ query inventory thấy last_seen mới và `missing=0`.
4. Xác minh alert chuyển Recovering/Normal theo keep-firing policy.
5. Kiểm tra notification resolved và dashboard reporting count trở về expected.
6. Xác minh không có duplicate hoặc timestamp cũ làm last_seen sai.

### 11.5 Test bảo trì có kế hoạch

Khi một sensor được tháo khỏi vận hành, cập nhật inventory `enabled=false` trước khi ngừng gửi hoặc dùng mute timing có thời hạn. Sau bảo trì, bật lại inventory và kiểm tra sensor gửi heartbeat. Không để thiết bị đã decommission ở trạng thái enabled vô thời hạn; điều đó tạo alert stale kéo dài và làm sai expected count.

## 12. Troubleshooting dashboard và alert

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Dashboard trắng | Sai time range, measurement/table, bucket/database hoặc query language | Thử query trong Explore; xác minh datasource Save & test |
| InfluxQL panel v2 không có dữ liệu | Thiếu DBRP mapping hoặc database/RP sai | Kiểm tra DBRP mapping và retention policy |
| SQL v3 báo table not found | Sai case hoặc tên table | Dùng `SHOW TABLES` và `SHOW COLUMNS IN sensor_reading` |
| SQL panel không lọc thời gian | Thiếu macro `$__timeFilter(time)` | Kiểm tra raw query sau interpolation |
| Panel hiện dữ liệu dạng text | Field numeric đã được ghi thành string | Kiểm tra field type trong InfluxDB; sửa producer/schema |
| Variable vẫn hiển thị device cũ | Metadata query lấy toàn retention | Thêm time filter hoặc lấy từ inventory theo mục đích |
| Một sensor mất nhưng không có alert | Query trả các series khác; Grafana coi sensor cũ là MissingSeries | Dùng expected inventory và LEFT JOIN, hoặc rule tĩnh per-device |
| Toàn bộ query không có data | No Data state chưa được cấu hình/route | Kiểm tra Grafana-managed rule và DatasourceNoData route |
| Alert vào Error | Token hết hạn, permission, timeout, datasource/network | Xem query inspector, datasource health và alert error |
| Alert firing quá chậm | Stale threshold + evaluation + pending quá dài | Tính tổng detection delay và điều chỉnh theo SLA |
| Alert luôn stale | Inventory còn enabled nhưng thiết bị đã decommission | Đồng bộ registry và trạng thái enabled |
| Thiết bị online nhưng vẫn stale | Query theo field không được gửi ở mọi batch hoặc timestamp sai | Dùng heartbeat field riêng; kiểm tra event time/precision |
| Nhiều notification lặp | Không group hoặc repeat interval quá ngắn | Điều chỉnh notification policy/grouping |
Với InfluxDB 3, table names trong SQL phân biệt chữ hoa/chữ thường theo schema thực tế. Với SQL panel, dùng macro `$__timeFilter(time)` để áp dashboard time range. Với InfluxQL raw editor, luôn giới hạn time range và dùng aggregation/group-by để tránh trả quá nhiều points.

Nếu query last-seen dựa trên `temperature_c` nhưng thiết bị có thể chỉ gửi humidity hoặc heartbeat, query có thể báo stale giả. Tốt hơn là phát một field heartbeat riêng theo chu kỳ hoặc chọn field luôn được gửi ở mọi batch.

### 12.1 Kiểm tra theo lớp

Khi điều tra, đi theo thứ tự:

1. **Nguồn phát:** thiết bị/gateway có còn tạo event không; clock có đúng không?
2. **Telegraf/agent:** input có collect, processor có filter/drop, output có retry hoặc buffer đầy không?
3. **Network/API:** DNS, TLS, token, HTTP status và write response có đúng không?
4. **InfluxDB:** measurement/table, tags, field type, timestamp, retention và query result có đúng không?
5. **Grafana datasource:** product, query language, database/bucket, DBRP và read permission.
6. **Dashboard panel:** time filter, variable interpolation, unit, aggregation và transformations.
7. **Alert rule:** query có trả đúng rows/series, numeric field, condition, evaluation interval, pending và No Data/Error behavior.
8. **Notification:** contact point test, notification policy matcher, grouping, mute timing và delivery log.

Không thay threshold trước khi biết lỗi nằm ở data path, query hay notification. Nếu dashboard query sai, alert dùng cùng query có thể sai theo; nếu query đúng nhưng notification không tới, điều tra contact point/policy riêng.

## 13. Checklist nghiệm thu dashboard và cảnh báo

- [ ] Đã xác định đúng InfluxDB product, edition, version và query language.
- [ ] Datasource Save & test thành công và dùng token chỉ có quyền đọc.
- [ ] DBRP mapping đã cấu hình nếu InfluxQL yêu cầu.
- [ ] Telemetry có timestamp event time, tags site/device và field types ổn định.
- [ ] Inventory phản ánh đúng thiết bị enabled đang được kỳ vọng gửi dữ liệu.
- [ ] Inventory có retention/refresh đủ dài để không tự biến mất.
- [ ] Dashboard có Stat expected/reporting/stale và latest ingest age.
- [ ] Dashboard có panel temperature, humidity, write volume và last-seen table.
- [ ] Dashboard có mô tả, owner, stale threshold và runbook.
- [ ] Variables site/device lọc đúng cả single-value, multi-value và All.
- [ ] Panel queries có time filter, aggregation và units đúng.
- [ ] SQL/Flux/InfluxQL query được kiểm tra trực tiếp trong Explore.
- [ ] Query last-seen dùng field/heartbeat được gửi đều đặn.
- [ ] Query missing-data trả một row cho mỗi expected device.
- [ ] Query alert trả một numeric condition field và labels phân loại.
- [ ] Alert threshold, evaluation interval và pending period phù hợp SLA.
- [ ] No Data và Error được cấu hình riêng cho Grafana-managed rules.
- [ ] Đã hiểu MissingSeries mặc định có thể resolve/evict sau hai evaluation intervals.
- [ ] DatasourceNoData/DatasourceError có notification route phù hợp.
- [ ] Contact point đã gửi test notification thành công.
- [ ] Notification policy group theo site/team để tránh storm.
- [ ] Đã test mất một sensor trong khi các sensor khác vẫn gửi.
- [ ] Đã test mất toàn bộ telemetry và datasource unreachable.
- [ ] Đã test phục hồi, resolved notification và dashboard trở về bình thường.
- [ ] Có runbook xử lý device offline, Telegraf, InfluxDB, Grafana và notification.
- [ ] Dashboard và alert rules được lưu/provision theo quy trình tổ chức.
- [ ] Đã lưu test evidence: query, threshold, thời gian firing/resolved và notification.

## 14. Kết luận

Dashboard Grafana phải trả lời được hệ thống đang thu thập dữ liệu gì, dữ liệu mới đến đâu và thiết bị nào đang hoạt động. Alert mất dữ liệu phải dựa trên tập thiết bị được kỳ vọng, không chỉ dựa trên các series đang xuất hiện trong query. Một query inventory LEFT JOIN last-seen giữ lại cả thiết bị không còn gửi; nhờ đó Grafana có thể tạo alert instance `missing=1` cho đúng thiết bị.

Cần phân biệt No Data, Missing Series và Error. No Data có nghĩa query chạy nhưng không trả dữ liệu; Missing Series có nghĩa một dimension biến mất trong khi các dimension khác còn dữ liệu; Error là query hoặc datasource không thực thi được. Grafana-managed alert rules có cách xử lý riêng cho ba trạng thái này. Nếu chỉ dựa vào No Data, mất một sensor giữa hàng trăm sensor khác có thể không tạo cảnh báo.

Chọn query language đúng version: InfluxQL cho hệ thống 1.x và compatibility, Flux cho 2.x, SQL/InfluxQL cho 3.x. Với InfluxDB 3, dùng SQL để join expected inventory và observed last-seen; với Flux 0.172+ có thể dùng `join.left()` trên InfluxDB 2.x; InfluxQL không có JOIN tổng quát nên cần rule tĩnh theo device hoặc watchdog/inventory service ngoài. Kiểm thử cả một thiết bị mất, toàn bộ telemetry dừng, datasource lỗi và quá trình phục hồi trước khi đưa alert vào production.

### Tài liệu tham khảo chính thức

- [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/).
- [Grafana — InfluxDB query editor and macros](https://grafana.com/docs/grafana/latest/datasources/influxdb/query-editor/).
- [Grafana — InfluxDB template variables](https://grafana.com/docs/grafana/latest/datasources/influxdb/template-variables/).
- [Grafana — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/).
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/).
- [Grafana — Handle missing data in Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/guides/missing-data/).
- [Grafana — No Data and Error states](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/).
- [Grafana — Configure Grafana-managed alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-grafana-managed-rule/).
- [Grafana — Notifications, contact points and notification policies](https://grafana.com/docs/grafana/latest/alerting/fundamentals/notifications/).
- [InfluxDB 3 Core — Basic SQL queries and time ranges](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/).
- [Flux — join.left() function](https://docs.influxdata.com/flux/v0/stdlib/join/left/).
- [Flux — Join data and outer joins](https://docs.influxdata.com/flux/v0/join-data/).
