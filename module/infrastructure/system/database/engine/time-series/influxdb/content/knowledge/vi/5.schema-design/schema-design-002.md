# Chọn tag hay field theo định danh, điều kiện lọc và phép tính

> **Chương:** Thiết kế schema  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Thiết kế tag, field và timestamp trong InfluxDB để thu thập metrics, cảm biến và sự kiện; cân nhắc cardinality, phép tính, truy vấn và các khác biệt giữa InfluxDB 1.x, 2.x, 3.x.

## 1. Vấn đề thực tế: một thuộc tính nên được lưu ở đâu?

Một nhà máy có 10.000 thiết bị, mỗi thiết bị báo nhiệt độ mỗi 10 giây. Dashboard cần hiển thị trung bình 5 phút theo nhà máy, liệt kê thiết bị vượt 85 °C và tìm các thiết bị đã ngừng gửi dữ liệu. Mỗi point có thể chứa `site`, `device_id`, `temperature_c` và thời điểm đo. Nhưng các thành phần **không có vai trò giống nhau**:

- **Tag** mô tả danh tính, nguồn và bối cảnh thường dùng để lọc, phân nhóm: nhà máy, host, thiết bị, dịch vụ, môi trường.
- **Field** chứa giá trị phép đo hoặc thông tin sự kiện cần đọc/tính toán: nhiệt độ, công suất, CPU, latency, counter, trạng thái ghi nhận.
- **Timestamp** là thời điểm quan sát. Nó được lưu theo cấu trúc thời gian của InfluxDB, không cần biến thành tag ngày hoặc field chỉ để lọc theo khoảng.

Quyết định này tác động đến tốc độ lọc, hình dạng câu truy vấn, series cardinality, chi phí lưu trữ và độ chính xác của alert. Đặc biệt, một quy tắc cho **InfluxDB 1.x/2.x dùng TSM** có thể phải điều chỉnh khi triển khai **InfluxDB 3 dùng engine cột**.

Sau bài này, người học phải có thể giải thích vì sao một ID nên là tag hoặc field; chọn thuộc tính theo `WHERE`, `GROUP BY` và phép tính; ước lượng cardinality; viết line protocol; và áp dụng được các quyết định trên InfluxQL 1.x, Flux 2.x và SQL 3.x.

## 2. Nhận diện tag, field và timestamp trên line protocol

Xét point môi trường:

```text
environment,site=hn_plant,line=l02,device_id=s07 temperature_c=28.5,humidity_pct=61.0,battery_v=3.72 1735689600000000000
```

| Phần | Giá trị | Ý nghĩa |
|---|---|---|
| Measurement (1.x/2.x) hoặc table (3.x) | `environment` | Nhóm dữ liệu cùng họ tín hiệu |
| Tag set | `site=hn_plant,line=l02,device_id=s07` | Bối cảnh/định danh dạng chuỗi |
| Field set | `temperature_c=28.5,humidity_pct=61.0,battery_v=3.72` | Giá trị đo, ở đây là float |
| Timestamp | `1735689600000000000` | Unix nanosecond: 2025-01-01 00:00:00 UTC |

Cú pháp tổng quát:

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Dấu cách tách ba phần; dấu phẩy tách các tag và field. Một point **phải có ít nhất một field**. Measurement/table và tag/field key nên là tên ổn định theo schema; không nhúng dữ liệu biến động vào tên. Một point có thể chứa nhiều field nếu chúng được đo cùng nguồn, cùng tag set và timestamp.

Phân biệt kiểu:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,sample_count=4i,healthy=true,note="calibrated" 1735689600000000000
```

`temperature_c=28.5` là float; `sample_count=4i` là integer; `healthy=true` là boolean; `note="calibrated"` là **field string**. Tag `device_id=s07` là chuỗi; tag `site=001` vẫn là **chuỗi** dù trông giống số. InfluxDB 3 còn hỗ trợ unsigned integer trong tập kiểu field. Timestamp là cấu trúc riêng, không phải tag.

**Quan trọng:** tag value không trở thành số chỉ vì chứa ký tự số. Nếu ghi `temperature_c=28.5` trong tag set thay vì field set, engine coi `28.5` là chuỗi phân loại. Việc tính AVG/MIN/MAX trên tag không tương đương phép tính với field số và còn tạo thêm tổ hợp series trên TSM nếu giá trị liên tục thay đổi.

## 3. Ba câu hỏi quyết định

### 3.1. Thuộc tính có mô tả nguồn/bối cảnh hay là giá trị đo?

Thông tin thường có vai trò **tag**: `site`, `device_id`, `host`, `region`, `zone`, `service`, `environment`, `route_template`, `sensor_model`. Các giá trị này giúp xác định point thuộc nhóm nào.

Thông tin thường có vai trò **field**: `temperature_c`, `humidity_pct`, `pressure_kpa`, `cpu_usage_pct`, `latency_ms`, `energy_kwh`, `request_count`. Đó là các giá trị số cần thống kê hoặc kiểm tra ngưỡng.

**Không áp dụng quy tắc ngây thơ “chuỗi là tag, số là field”.** Mã trạng thái HTTP `503` có thể được biểu diễn làm tag string nếu mục tiêu chủ yếu là phân nhóm theo status code; cũng có thể là field integer nếu cần giữ dạng số. Một `note` hay `request_id` có thể là field string. Quyết định dựa trên **vai trò truy vấn và engine**, sau đó mới xét kiểu dữ liệu.

### 3.2. Có lọc, so sánh hoặc nhóm theo giá trị này thường xuyên không?

| Câu hỏi sử dụng | Tag ứng viên | Field cần đọc |
|---|---|---|
| “Nhiệt độ trung bình theo site?” | `site`, `device_id` nếu nhóm tới từng thiết bị | `temperature_c` |
| “CPU từng host trong 15 phút?” | `host`, `dc` | `usage_idle` hoặc `usage_busy` |
| “Tỷ lệ lỗi 5xx theo service và route?” | `service`, `route_template`, `status_class` | `request_count` |
| “Máy nào rung trên 12 mm/s?” | `site`, `machine_id` | `vibration_mm_s` |
| “Điện năng tiêu thụ theo dây chuyền?” | `line`, `meter_id` | `energy_kwh` |
| “Sự kiện của request-id cụ thể?” | Tùy phiên bản và workload | `request_id` có thể là field string |

Trên **InfluxDB 1.x/2.x TSM/TSI**, tag được **lập chỉ mục** để chọn series; field values không được index tương tự, vì vậy query filter trên field có thể phải đọc nhiều điểm trong phạm vi tag/time đã chọn. Trên **InfluxDB 3**, tag là cột liên quan khóa chính/sắp xếp, engine lưu trữ khác, SQL lọc field bình thường. Không áp nguyên mô tả index của TSM sang 3.x.

**Điều kiện `temperature_c > 85` không làm nhiệt độ trở thành tag.** Vẫn nên giữ field số và dùng tag/time để thu hẹp tập đọc. Nếu alert cần thêm phân loại hữu hạn `alarm_level=critical`, có thể thêm một tag dẫn xuất từ quy tắc rõ ràng, nhưng phải xét việc ngưỡng thay đổi theo thiết bị và thời gian.

### 3.3. Có cần tính toán trên giá trị không?

Các phép tính `AVG`, `SUM`, `MIN`, `MAX`, tốc độ thay đổi, percentile, hàm cửa sổ và so sánh ngưỡng nên dùng **field số**. Tên field cần hàm chứa đơn vị và ngữ nghĩa để tránh sai số.

- `temperature_c`: đo ở một thời điểm, có thể lấy min/max/avg.
- `power_kw`: công suất tức thời; không tùy tiện cộng nhiều snapshot và gọi là năng lượng.
- `energy_kwh`: bộ đếm tích lũy; tính chênh lệch và xử lý reset/rollover khi muốn lượng tiêu thụ.
- `requests_total`: counter; tính tăng trưởng/rate và xử lý reset trước khi so sánh.
- `latency_ms`: một mẫu hoặc aggregate có ngữ nghĩa riêng; muốn p95 toàn hệ thống cần phân phối/histogram phù hợp, **không trung bình các p95 của từng host**.

Tag chỉ giúp chọn nhóm. Việc một con số có ý nghĩa hay không vẫn phụ thuộc **kiểu field, đơn vị và công thức tổng hợp**.

## 4. Ma trận chọn tag/field theo tình huống

| Thuộc tính | Quyết định khởi đầu | Lý do | Ngoại lệ/rủi ro |
|---|---|---|---|
| `site`, `region`, `zone` | Tag | Dimension ổn định để lọc/nhóm | Chuẩn hóa tên vùng, tránh nhiều từ đồng nghĩa |
| `host`, `device_id`, `sensor_id` | Tag | Phân biệt nguồn đo | Số host/thiết bị và vòng đời ID ảnh hưởng cardinality |
| `service`, `environment` | Tag | Dimension dashboard/alert | Giữ định nghĩa `prod`/`production` nhất quán |
| `route_template` | Tag | Nhóm endpoint theo mẫu, ví dụ `/orders/:id` | Tránh dùng URL chứa ID đơn hàng động |
| `status_class` (2xx/4xx/5xx) | Tag | Giá trị hữu hạn phục vụ tổng hợp lỗi | Cần logic dẫn xuất chính xác |
| `status_code` 503 | Tag string hoặc field integer | Tùy nhu cầu GROUP BY và phép tính | Không coi tag `"503"` là integer |
| `temperature_c`, `humidity_pct` | Field float | Đo và tổng hợp số | Đơn vị/kiểu phải ổn định |
| `cpu_usage_pct`, `latency_ms` | Field float | Phép tính latency/saturation | Cẩn thận ý nghĩa percentile |
| `request_count`, `sample_count` | Field integer | Count/rate | Phân biệt counter với gauge |
| `energy_kwh` | Field float | Giá trị bộ đếm | Chênh lệch, reset, rollover |
| `machine_state` (running/stopped) | Tag hoặc field string | Tùy nhóm theo state hay ghi nhận trạng thái | Không nhầm sự kiện đổi state với mẫu đo liên tục |
| `request_id`, `event_id`, `trace_id` | Thường field ở TSM; có thể tag ở 3.x | ID mới gần như mỗi event | Đánh giá nhu cầu exact lookup và cardinality |
| `order_id`, `user_id` | Theo use case; thường không là chiều metrics mặc định | ID nghiệp vụ nhiều giá trị | Chi phí index/khóa, quyền dữ liệu, hệ thống nguồn |
| Thời điểm quan sát | Timestamp native | Lọc theo time range | UTC, precision, backfill và đồng bộ đồng hồ |

Đừng tự chuyển tất cả thuộc tính có ít giá trị thành tag. Ngược lại, không nên đưa `site` thành field chỉ vì nó là chuỗi: nếu thường lọc/nhóm theo site, tag là mô hình dễ hiểu hơn.

## 5. Cardinality: vì sao 1.x/2.x và 3.x dẫn tới lựa chọn khác nhau?

**Cardinality của series** không phải là số point theo thời gian. Giả sử 1.000 thiết bị, mỗi thiết bị có một `site` và `device_id` ổn định, mỗi lần ghi một point gồm hai field nhiệt độ/độ ẩm mỗi 10 giây.

- Số tổ hợp tag set khoảng **1.000**, giả định không có thiết bị nào thay site/ID trong giai đoạn đo.
- Trong khái niệm series của tài liệu **InfluxDB 1.x**, measurement + tag set + **field key** phân biệt chuỗi; với hai field ta có thể xem là khoảng **2.000 chuỗi field**.
- Số point mỗi ngày là `1.000 × (86.400 / 10) = 8.640.000` point, nếu một point chứa cả hai field.
- 8,64 triệu point **không** đồng nghĩa 8,64 triệu tag set hay measurement mới.

Nếu thêm tag `request_id`, mỗi point có một ID riêng, thì cardinality của tag set có thể tăng hàng triệu giá trị mỗi ngày. Đây là nguồn rủi ro lớn trên **InfluxDB 1.x/2.x TSM/TSI**: chi phí index/memory, tốc độ đọc/ghi và quản trị series. Vì vậy với các phiên bản này, ID duy nhất từng request thường đặt thành field string hoặc lưu ở hệ thống log/trace chuyên dụng, trừ khi đã đo và có lý do cần lọc bằng tag.

**InfluxDB 3 khác biệt:** theo tài liệu InfluxData, engine cột của 3 Core hỗ trợ cardinality tag value rất cao, tránh kiểu tác động hiệu năng của TSM/TSI; dùng `event_id` làm tag có thể hợp lý nếu exact-ID filter là workload quan trọng. Nhưng **không đồng nghĩa vô hạn tài nguyên thực tế**: số tag key, bề rộng khóa, số cột, kích thước point và dạng truy vấn vẫn tiêu tốn tài nguyên. Phải benchmark trên Core/Enterprise/Cloud đang dùng.

| Đặc điểm | InfluxDB 1.x/2.x TSM | InfluxDB 3 Core/Enterprise |
|---|---|---|
| Tag | String metadata, index để chọn series | String metadata, thuộc khóa định danh/sắp xếp |
| Field | Giá trị đo, không index field value như tag | Cột có kiểu để query SQL/tính toán |
| ID unique mỗi event làm tag | Có thể nổ cardinality/index | Có thể chấp nhận; đo khóa/cột/query |
| Rủi ro chính | Series cardinality, dynamic tag/measurement, RAM index | Khóa có quá nhiều tag, table wide/sparse, tag order, scan/query |
| Nơi áp dụng retention | RP trong 1.x; bucket trong 2.x | Cơ chế database/sản phẩm tương ứng |
| Query phổ biến | InfluxQL 1.x; Flux 2.x | SQL và InfluxQL; không hỗ trợ Flux |

### 5.1. Quy trình đánh giá một ID trước khi làm tag

1. ID đại diện một thiết bị/host ổn định, hay một sự kiện/request mới liên tục?
2. Người dùng thật sự cần `WHERE id = ...` hay chỉ cần click trace/log từ dashboard?
3. Bao nhiêu **giá trị ID mới/ngày** và bao nhiêu tổ hợp tag còn lại?
4. Phiên bản là TSM 1.x/2.x hay engine 3.x?
5. ID có cần nằm trong danh tính point, hay chỉ được lưu để đối chiếu nghiệp vụ?

Ví dụ `device_id=s07` thường là tag trên cả ba thế hệ. `request_id=req-123` có thể là field trên TSM để không tăng series, còn trên 3.x có thể cân nhắc tag khi exact lookup là truy vấn chủ đạo.

## 6. Thiết kế schema cho nhà máy: tốt và chưa tốt

Ba point theo mô hình tốt:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
```

Tên nhóm là `environment`, tag định danh thiết bị/nhà máy, các giá trị đo float trong field, timestamp chính xác của sensor. Thiết kế này phục vụ filter theo `site` và `device_id`, trung bình 5 phút và cảnh báo quá nhiệt.

**Sai lầm 1 — Cho nhiệt độ thành tag:**

```text
environment,site=hn_plant,device_id=s07,temperature_c=28.5 humidity_pct=61.0 1735689600000000000
```

`temperature_c` đã trở thành tag string; không còn là field số để AVG như mong đợi và trên TSM mỗi giá trị mới có thể phát sinh series.

**Sai lầm 2 — Nhúng ID động vào tên nhóm:**

```text
environment_s07_hn_plant temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

Mỗi thiết bị tạo measurement/table mới, dashboard phải tìm pattern tên thay cho lọc tag. Nên dùng một nhóm theo họ tín hiệu và `device_id` làm tag.

**Sai lầm 3 — Gộp nhiều chiều vào một tag value:**

```text
environment,sensor=hn_plant-line02-s07 temperature_c=28.5 1735689600000000000
```

Muốn lọc riêng site/line/device phải parse chuỗi hoặc dùng biểu thức tìm kiếm. Nên tách:

```text
environment,site=hn_plant,line=line02,device_id=s07 temperature_c=28.5 1735689600000000000
```

Một tag key nên biểu diễn một thuộc tính, mỗi tag value chứa giá trị của chính thuộc tính đó.

### 6.1. Chọn field còn cần xét nhịp lấy mẫu

Nếu `temperature_c` và `humidity_pct` được đo cùng thời điểm, đưa cả hai vào **một point** là tự nhiên. Nếu một giá trị cập nhật mỗi 5 giây, giá trị kia mỗi 10 phút, ép vào cùng row với timestamp khác nhau sẽ tạo cột trống `NULL` trong InfluxDB 3. Khi đó có thể cân nhắc table theo nhóm tín hiệu/nhịp thu thập hoặc pipeline đồng bộ có ý nghĩa. Không nên nhân bản một giá trị cũ thành “phép đo mới” nếu điều đó làm sai sự thật thiết bị.

## 7. Ví dụ truy vấn đúng cho InfluxDB 1.x: InfluxQL

Giả định đang chọn database `factory` và measurement `environment` có dữ liệu tương ứng. Tính nhiệt độ trung bình 5 phút theo sensor trong một giờ cố định:

```sql
-- InfluxQL trên InfluxDB 1.x
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY time(5m), "device_id" fill(none)
```

Ở đây `"site"` và `"device_id"` là tag, `"temperature_c"` là field. `time` lọc theo khoảng. Nếu muốn tìm giá trị lớn hơn 85 °C:

```sql
SELECT "temperature_c", "humidity_pct"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND "device_id" = 's07'
  AND "temperature_c" > 85
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
```

**Field filter là hợp lệ** dù field value không được index giống tag trên TSM. Vì vậy nên giới hạn sớm bằng tag và khoảng thời gian. Chuyển `temperature_c` thành tag chỉ để filter sẽ làm sai kiểu và ý nghĩa phép tính.

Một số bản 1.x có cú pháp chọn tag/field khi key trùng tên; không nên dùng điều đó làm chuẩn schema. Hãy đặt tên tag và field khác nhau từ pipeline.

## 8. Ví dụ đúng cho InfluxDB 2.x: Flux

Trong InfluxDB 2.x OSS TSM, ví dụ measurement `environment` nằm trong bucket `factory_raw`. Truy vấn trung bình nhiệt độ:

```flux
from(bucket: "factory_raw")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T01:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "avg_temperature_c")
```

Flux dùng các cột `_measurement` để lọc measurement, `_field` cho tên field, `_value` cho giá trị field và `_time` cho timestamp. Các tag như `site` và `device_id` xuất hiện thành cột/group key trong kết quả. Mỗi bảng kết quả Flux không đồng nghĩa một measurement riêng.

Khi tìm điểm quá nhiệt:

```flux
from(bucket: "factory_raw")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-02T00:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "hn_plant" and
    r.device_id == "s07"
  )
  |> filter(fn: (r) => r._value > 85.0)
```

Lưu ý `r._value > 85.0` là điều kiện trên giá trị số đã được chọn bằng `r._field == "temperature_c"`. Không nhầm `_field` (tên field) với field value.

Nếu muốn trình bày nhiệt độ và độ ẩm cạnh nhau trong query, có thể dùng Flux `pivot()`; đó chỉ là **thay đổi cấu trúc kết quả**, không chuyển field thành tag hoặc sửa dữ liệu đã lưu. **Không chạy Flux trực tiếp trên InfluxDB 3 Core.**

## 9. InfluxDB 3: SQL, khóa point, cardinality và schema

InfluxDB 3 Core/Enterprise dùng **table** thay cho tên gọi measurement ở 1.x/2.x. Các tag là cột string, field là cột có kiểu, `time` là cột thời gian. Cùng dữ liệu của `environment`, SQL có thể được viết:

```sql
-- SQL trên InfluxDB 3 Core/Enterprise
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  site,
  device_id,
  AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY window_start, site, device_id
ORDER BY window_start, site, device_id;
```

Cần lọc ngưỡng field thì dùng câu SQL bình thường:

```sql
SELECT time, site, device_id, temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND device_id = 's07'
  AND temperature_c > 85.0
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-02T00:00:00Z'
ORDER BY time;
```

SQL không làm cho mọi table InfluxDB 3 thành bảng OLTP kiểu PostgreSQL. Nên hiểu rõ những ràng buộc riêng:

1. **Khóa điểm:** table + tag set + timestamp xác định danh tính point. Nếu tag thay đổi, định danh point khác. Field không tham gia khóa điểm.
2. **Không được trùng tên cột tag và field:** nếu một producer ghi `status` làm tag còn producer khác ghi `status` làm field trên cùng table, có thể gây lỗi xung đột schema.
3. **Giữ kiểu field ổn định:** không ghi `temperature_c=29.8` hôm nay rồi `temperature_c="unknown"` vào cùng field ngày mai.
4. **Thứ tự tag lần ghi đầu:** theo hướng dẫn của InfluxDB 3 Core, ưu tiên tag thường lọc trước trong lần tạo table bằng line protocol; thứ tự ảnh hưởng tổ chức cột/khả năng query.
5. **Hạn chế table quá rộng/thưa:** nhiều tag key tạo khóa phức tạp; nhiều field không cùng xuất hiện tạo `NULL`, tốn tài nguyên query.
6. **Không dựa vào overwrite:** nếu ghi cùng table + tag set + timestamp nhưng thay giá trị của cùng field, InfluxDB 3 Core không bảo đảm lần ghi cuối thắng. Muốn lưu lịch sử sửa đổi, dùng mô hình append-only có quy tắc lựa chọn bản hợp lệ.

Ví dụ một event ID có thể được chọn làm tag trên 3.x nếu cần lọc chính xác theo ID:

```text
api_event,service=checkout,event_id=e-10001 duration_ms=73.2,status_code=503i 1735689600000000000
```

Trên TSM 1.x/2.x, `event_id` duy nhất từng request thường làm index quá lớn; ở 3.x, tag như vậy có thể hợp lý nhưng cần cân nhắc liệu dữ liệu này nên thuộc metrics hay trace/log store. Khả năng hỗ trợ tag cardinality cao **không phải lý do tự động chọn tag cho mọi ID**.

## 10. Phân loại dữ liệu thường gây tranh luận

### 10.1. HTTP status code nên là tag hay field?

Nếu muốn đếm tỷ lệ lỗi theo lớp `2xx`/`4xx`/`5xx`, một tag `status_class=5xx` có giá trị hữu hạn và rất hữu ích khi GROUP BY. Nếu cần lưu code chi tiết và xử lý như số, thêm field `status_code=503i`. Dùng cả hai chỉ khi có mục tiêu rõ và pipeline sinh đồng nhất:

```text
http_requests,service=checkout,route_template=/orders/:id,status_class=5xx request_count=1i,status_code=503i,latency_ms=112.7 1735689600000000000
```

Nhưng nếu mỗi request được ghi một point, muốn tính p95 chính xác phải lưu phân phối/histogram hoặc dữ liệu đủ chi tiết; không lấy trung bình các p95 từng host.

### 10.2. Trạng thái máy là tag hay field?

`state=running` có thể là tag nếu thường lọc/nhóm trạng thái; `state="running"` có thể là field string nếu đó là một sự kiện/trạng thái quan sát. Việc máy ở trạng thái running bao lâu không thể suy ra chỉ từ số point nếu máy chỉ gửi khi **đổi trạng thái**; cần xét khoảng hiệu lực của mỗi event.

### 10.3. ID nghiệp vụ và quyền truy vấn

`order_id`, `user_id`, `session_id` có thể có cardinality rất cao. Nếu mục tiêu là thống kê số request theo dịch vụ, thường không cần đưa từng ID này vào metrics time series. Nếu cần tìm giao dịch chính xác, hệ thống giao dịch/log/trace có thể phù hợp hơn. Nếu vẫn cần exact-ID filter trong InfluxDB 3, benchmark trên dữ liệu thật và xác định cơ chế bảo vệ thông tin.

### 10.4. Các label sinh tự động

`pod_uid`, `container_id`, `build_sha`, `request_path` có thể thay đổi nhanh. Ưu tiên chiều ổn định như `service`, `namespace`, `route_template`, `environment` khi xây dựng metrics tổng hợp. Với TSM, không bỏ qua tác động của các tag sinh ra vô hạn giá trị mới; với 3.x, chú ý bề rộng khóa và chi phí query.

## 11. Thu thập bằng Telegraf và giữ hợp đồng schema

Telegraf chuyển dữ liệu từ input plugin thành measurement, tag, field và timestamp rồi ghi vào InfluxDB. Ví dụ cấu hình **dành riêng cho InfluxDB 2.x** khi cảm biến gửi payload MQTT theo định dạng line protocol:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt-broker:1883"]
  topics = ["factory/+/environment"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "example-org"
  bucket = "factory_raw"
```

Một MQTT payload mẫu:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

Token được truyền qua biến môi trường; trong hệ thống thật cần xác thực/TLS cho MQTT và InfluxDB, cơ chế buffer/retry và quyền ghi tối thiểu. Ví dụ chỉ minh họa mapping, không giả định broker/bucket đã sẵn.

Đường ghi **1.x** thường sử dụng `outputs.influxdb`; **2.x** dùng `outputs.influxdb_v2`; **3.x** có `outputs.influxdb_v3` ở bản Telegraf hỗ trợ hoặc API compatibility tương ứng. Endpoint, token, tổ chức/bucket/database và khả năng của plugin thay đổi theo phiên bản. Không chỉ thay số cổng rồi coi cấu hình v2 là native v3.

### 11.1. Checklist ở collector

- `site`, `device_id` là tag string thống nhất; tránh song song `deviceId` và `device_id`.
- `temperature_c`/`humidity_pct` luôn là field float; không đưa `"N/A"` vào field có kiểu số.
- Thời điểm gửi là **thời điểm sensor đo**, dùng UTC và precision tường minh; backfill không được gán toàn bộ time = lúc nhận.
- Không tự đưa `message_uuid` vào tag của TSM nếu ID mới mỗi point và không có nhu cầu filter.
- Trên 3.x, khóa point/table, tag order, tên cột và typed field cần nhất quán từ lần ghi đầu.
- Nếu firmware thay đổi schema, có kế hoạch version/migration và giám sát lỗi ingest thay vì im lặng bỏ qua.

## 12. Tác động đến retention, cảnh báo và vận hành

**Retention:** việc một thuộc tính là tag hay field **không quyết định hạn lưu**. InfluxDB 1.x dùng retention policy trong database; 2.x dùng retention của bucket; 3.x dùng cơ chế gắn với database/sản phẩm. Muốn giữ raw 14 ngày và dữ liệu gộp theo giờ 1 năm, phải có cấu hình retention/downsampling tương ứng, không phải đặt tag `retention=14d`.

**Cảnh báo:** truy vấn theo `site`/`device_id`, dùng `temperature_c` field số để kiểm ngưỡng và thời gian, kèm rule phát hiện không có dữ liệu mới. Cần định nghĩa “vượt ngưỡng 5 phút” là toàn bộ sample, trung bình hay tỷ lệ sample; mỗi cách dẫn đến alert khác. Telegraf/InfluxDB và stack cảnh báo phải phối hợp theo chức năng của phiên bản: không mặc định mọi bản 1.x/2.x/3.x có cùng check/notification engine.

**Vận hành:** theo dõi point/s, số field/point, memory và cardinality series (đặc biệt TSM), số tag/field columns và schema sparsity (3.x), query p95 latency theo cửa sổ 1h/24h, tỷ lệ lỗi kiểu dữ liệu, độ trễ ingestion và hiệu quả index/sort. Hiệu năng phải được đo với truy vấn và data shape thực tế, không quyết định chỉ theo số tag.

## 13. Quy trình thiết kế có thể kiểm tra lại

```mermaid
flowchart TD
    A["Liệt kê phép đo, truy vấn và alert thực tế"] --> B{"Thuộc tính là thời điểm quan sát?"}
    B -- "Có" --> T["Dùng timestamp native"]
    B -- "Không" --> C{"Cần phép tính hoặc là giá trị đo?"}
    C -- "Có" --> F["Field với kiểu/đơn vị rõ"]
    C -- "Không" --> D{"Định danh, metadata, chiều lọc/nhóm?"}
    D -- "Không" --> F
    D -- "Có" --> E{"TSM 1.x/2.x và ID gần như duy nhất?"}
    E -- "Có" --> H["Đánh giá field hoặc log/trace, benchmark cardinality"]
    E -- "Không" --> G["Tag; key/value ổn định"]
    F --> Q["Test line protocol và query theo phiên bản"]
    T --> Q
    G --> Q
    H --> Q
    Q --> R{"Đạt độ đúng, độ trễ, chi phí?"}
    R -- "Chưa" --> A
    R -- "Đạt" --> Z["Chốt schema, collector, retention và alert"]
```

**Thực hiện:**

1. Liệt kê query: lọc `site`, nhóm `device_id`, trung bình `temperature_c`, alert ngưỡng.
2. Đặt tên measurement/table theo **họ tín hiệu**, không gắn ID động.
3. Chọn tag cho context/identity, field cho value cần tính, timestamp cho thời điểm.
4. Kiểm tra bản engine: TSM 1.x/2.x quan tâm series/index, 3.x quan tâm tag order, khóa, schema rộng/thưa.
5. Tạo tập dữ liệu mẫu gồm cả missing/late/duplicate point; kiểm tra query và phép tính.
6. Benchmark ingestion/query, quan sát số series hoặc cột, rồi chốt hợp đồng schema và cách nâng cấp.

### Checklist review

- [ ] Các tag key đại diện một chiều có nghĩa, giá trị đồng nhất và không nhúng nhiều thuộc tính.
- [ ] Field cần tính toán có kiểu số và đơn vị ổn định.
- [ ] Timestamp lấy từ thời điểm quan sát, precision và timezone đúng.
- [ ] Mọi ID có cardinality cao đã được đánh giá theo engine và câu query.
- [ ] Không có tag/field trùng tên trong cùng table InfluxDB 3.
- [ ] Schema không tạo measurement/table động, quá rộng hoặc quá thưa.
- [ ] Query ví dụ đúng ngôn ngữ InfluxQL 1.x, Flux 2.x hoặc SQL 3.x.
- [ ] Retention, downsampling, no-data alert được thiết kế độc lập.
- [ ] Có kiểm thử lỗi field type và benchmark với dữ liệu tương đương thực tế.

## 14. Bài tập có lời giải

### Bài 1 — Cảm biến HVAC

Dữ liệu đầu vào:

```json
{
  "site": "HCM_A",
  "room": "lab_01",
  "sensor_id": "s_125",
  "temperature_c": 29.8,
  "humidity_pct": 63.5,
  "timestamp_ns": 1735689600000000000
}
```

**Yêu cầu:** chọn tag, field, timestamp và viết line protocol.

**Lời giải:**

```text
environment,site=HCM_A,room=lab_01,sensor_id=s_125 temperature_c=29.8,humidity_pct=63.5 1735689600000000000
```

`site`, `room`, `sensor_id` để lọc và nhóm; `temperature_c`, `humidity_pct` là float để tính; timestamp biểu diễn lúc đo. Muốn truy vấn điểm mẫu cố định năm 2025 cần chọn time range năm 2025, không dùng `now() - 1h` ở thời điểm hiện tại.

### Bài 2 — API và request ID

Một request có `service=checkout`, URL `/orders/918273`, `request_id=req-0019234`, `status_code=503`, `latency_ms=112.7`. Hãy thiết kế cho InfluxDB 2.x TSM và nêu khác biệt ở 3 Core.

**Lời giải:** dùng tag `service=checkout`, `route_template=/orders/:id`, có thể thêm `status_class=5xx`. Dùng field `latency_ms=112.7` và `status_code=503i`; trên 2.x TSM nên cân nhắc `request_id="req-0019234"` là field string hoặc lưu ID trong tracing/log để tránh tag cardinality lớn:

```text
http_requests,service=checkout,route_template=/orders/:id,status_class=5xx latency_ms=112.7,status_code=503i,request_id="req-0019234" 1735689600000000000
```

Trên InfluxDB 3 Core, `request_id` **có thể** làm tag khi exact lookup quan trọng nhưng vẫn phải kiểm tra dữ liệu thật, bề rộng khóa/schema và liệu log/trace store phù hợp hơn. Không vì ID trông là chuỗi mà mặc định tag ở mọi phiên bản.

### Bài 3 — Cảnh báo độ rung

Sensor rung có `site`, `device_id` và `vibration_mm_s`. Mục tiêu: vượt 12 mm/s đủ 3 phút, đồng thời báo nếu ngừng gửi dữ liệu 2 phút.

**Lời giải:** `site`, `device_id` là tag; `vibration_mm_s` là field float. Một rule chỉ `vibration_mm_s > 12` chưa đủ: phải xác định các sample liên tục hay trung bình trong cửa sổ 3 phút, và có rule riêng cho **không có sample** trong 2 phút. Kiểm soát đồng hồ thiết bị, dữ liệu gửi bù và ngưỡng phù hợp từng sensor.

### Câu hỏi tự kiểm tra

1. **Giá trị số luôn nên là field?** Không. Mã loại có miền hữu hạn cũng có thể là tag string khi chủ yếu dùng phân nhóm; giá trị cần phép tính số thường là field.
2. **Giá trị chuỗi luôn nên là tag?** Không. Note, message hoặc ID event có thể là field string.
3. **Muốn lọc `temperature_c > 85` phải dùng tag?** Không. Lọc field là hợp lệ; điều kiện tag/time giúp giảm dữ liệu phải đọc trên TSM.
4. **Có 10 triệu point nghĩa là 10 triệu series?** Không. Point theo thời gian và series theo tổ hợp tag/field là hai khái niệm khác nhau.
5. **Vì sao `request_id` cân nhắc khác giữa 2.x và 3.x?** Vì index/cardinality của TSM khác engine cột InfluxDB 3.
6. **`status_class=5xx` có thể thay mọi thông tin `status_code=503i`?** Không, một cái mô tả lớp lỗi, cái còn lại là code chi tiết.
7. **Tag của InfluxDB 3 tham gia danh tính point không?** Có. Table + tag set + timestamp là khóa point.
8. **InfluxDB 3 Core hỗ trợ Flux?** Không. Dùng SQL hoặc InfluxQL theo khả năng sản phẩm.

## 15. Tài liệu InfluxData tham khảo theo phiên bản

- [InfluxDB 1.x — Key concepts: field, tag, series](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/).
- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB 2.x — Schema design: tags, fields, cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB 2.x — Line protocol và kiểu dữ liệu](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB 3 Core — Schema design, tag order, high cardinality, wide/sparse schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol, khóa point, duplicate writes](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).

**Ghi nhớ:** tag dành cho định danh/bối cảnh cần lọc hoặc nhóm; field dành cho giá trị đo cần phép tính, có kiểu và đơn vị nhất quán; timestamp dành cho thời gian quan sát. Sau đó xét ngoại lệ qua workload và phiên bản: **tag trên 1.x/2.x được index nhưng chịu áp lực cardinality; tag trên 3.x có vai trò khóa/sắp xếp và được hỗ trợ bởi engine khác**. Quyết định phải được xác minh bằng dữ liệu thật và các query mà hệ thống sẽ chạy.
