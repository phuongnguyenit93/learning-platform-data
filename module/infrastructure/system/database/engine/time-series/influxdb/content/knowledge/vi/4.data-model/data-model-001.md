# Measurement và table: ranh giới nhóm dữ liệu

> **Chương:** Mô hình dữ liệu  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Trọng tâm:** Xác định khi nào nhiều phép đo nên thuộc cùng một *measurement* (InfluxDB 1.x/2.x) hoặc *table* (InfluxDB 3), và khi nào cần tách chúng thành các nhóm dữ liệu khác nhau.

## 1. Vấn đề cốt lõi: đặt ranh giới nhóm dữ liệu ở đâu?

Giả sử một nhà máy gửi dữ liệu nhiệt độ, độ ẩm, điện năng và trạng thái máy mỗi 10 giây. Ta có ít nhất ba cách lưu:

1. Một measurement/table chung `telemetry` chứa tất cả thông tin.
2. Một measurement/table cho **mỗi thiết bị**, chẳng hạn `sensor_01`, `sensor_02`, v.v.
3. Một số measurement/table ổn định theo **họ tín hiệu** như `environment`, `power_meter` và `machine_state`; thiết bị cụ thể được nhận diện bằng tag.

Cách thứ ba thường là điểm xuất phát tốt vì giữ được cấu trúc nhất quán, dễ lọc theo thiết bị, dễ áp dụng phép tổng hợp và tránh tạo tên nhóm dữ liệu theo từng giá trị động. Tuy nhiên, nếu nhiệt độ và độ ẩm phát cùng thời điểm, chúng có thể là hai field trong **cùng một point**; nếu tín hiệu đến khác nhịp, việc ghép chúng thành một table quá rộng sẽ tạo nhiều hàng thiếu giá trị. Quyết định cuối cùng phải theo **ý nghĩa dữ liệu, các field và tag chung, thời điểm lấy mẫu, kiểu truy vấn, retention và khả năng của từng phiên bản InfluxDB**.

**Mục tiêu sau bài học:**

- Giải thích measurement/table là ranh giới logic nào trong mô hình time series, khác database/bucket, series, tag, field và timestamp ra sao.
- Nhận biết mapping giữa InfluxDB 1.x/2.x và InfluxDB 3; không nhầm “table” lưu trữ với “table kết quả” của Flux.
- Thiết kế nhóm dữ liệu cho metrics, IoT và sự kiện; giải thích tác động của nhóm quá rộng, quá vụn hoặc phụ thuộc giá trị động.
- Đọc line protocol và thực hiện truy vấn minh họa theo đúng ngôn ngữ của từng phiên bản.
- Kiểm tra schema trước khi triển khai Telegraf, retention, dashboard và cảnh báo.

## 2. Measurement và table đứng ở tầng nào?

Dữ liệu trong InfluxDB được tổ chức theo thời gian, nhưng không phải mọi “nhóm” đều cùng cấp. Bảng dưới đây phân biệt ba thế hệ sản phẩm.

| Khái niệm | InfluxDB 1.x (TSM) | InfluxDB 2.x OSS (TSM) | InfluxDB 3 Core/Enterprise |
|---|---|---|---|
| Nhóm dữ liệu cấp cao | `database` | `organization` → `bucket` | `database` |
| Chính sách lưu giữ | `retention policy` (RP) trong database | Retention cấu hình ở bucket | Retention ở database, chính sách và khả năng quản trị tùy sản phẩm/gói |
| Nhóm phép đo cùng bản chất | **Measurement** | **Measurement** | **Table** |
| Ngữ cảnh của điểm | Tag set | Tag set | Các tag column |
| Giá trị đo | Field set | Field set; khi đọc bằng Flux thường biểu diễn dạng `_field`/`_value` | Field column |
| Thời điểm | `time` | `_time` trong kết quả Flux; line protocol vẫn có timestamp | Cột `time` trong SQL |
| Truy vấn tiêu biểu | **InfluxQL** | **Flux**; khả năng InfluxQL qua compatibility nếu cấu hình | **SQL hoặc InfluxQL**; Flux **không** được hỗ trợ |

Trong InfluxDB 1.x, đường dẫn logic là **database → retention policy → measurement → series → point**. Trong InfluxDB 2.x, thường là **organization → bucket → measurement → series → point**. InfluxDB 3 dùng **database → table → rows/columns**. Phần mapping này là **tương ứng về mục đích**, không phải một lệnh đổi tên hoặc bảo đảm chuyển dữ liệu không cần migration.

**Ví dụ cùng một ý tưởng:**

- InfluxDB 1.x: measurement `environment` trong database `factory`, RP `autogen` hoặc một RP được đặt tên.
- InfluxDB 2.x: measurement `environment` trong bucket `factory_raw`.
- InfluxDB 3 Core: table `environment` trong database `factory`.

Tên `environment` nhận diện **họ phép đo**, trong khi `factory_raw`/`factory` tạo ranh giới quản trị rộng hơn. Tạo bảng/measurement mới không tự động tạo quyền truy cập, chính sách giữ dữ liệu hay một hệ thống cảnh báo độc lập.

### 2.1. Vì sao InfluxDB 3 gọi là table?

Trong InfluxDB 3, mỗi table có các cột: `time`, các **tag** và các **field**. Dữ liệu được lưu và truy vấn bằng engine dạng cột; SQL có thể `SELECT ... FROM environment`. Theo tài liệu InfluxData, **measurement của 1.x/2.x tương ứng với table của 3.x**. Cách gọi mới làm thao tác với SQL tự nhiên hơn.

Tuy nhiên, table của InfluxDB 3 **không tự động là bảng OLTP trong PostgreSQL/MySQL**: không nên suy diễn rằng nó hỗ trợ mọi ràng buộc khóa ngoại, transaction nhiều bảng, cập nhật bản ghi và workflow giao dịch. InfluxDB 3 vẫn được thiết kế ưu tiên các chuỗi giá trị gắn thời điểm.

### 2.2. Một “table” trong Flux không phải table lưu trữ

Trong InfluxDB 2.x, Flux trả về **stream of tables**. Mỗi table của kết quả có **group key**, thường gồm các cột tag cùng `_measurement`, `_field`. Lệnh `group()`, `pivot()` hoặc `aggregateWindow()` có thể đổi số lượng và cấu trúc bảng kết quả mà **không tạo, xóa hay đổi measurement trong bucket**.

Vì vậy:

- `_measurement == "environment"` nghĩa là đang lọc **measurement gốc** trong bucket.
- Hai Flux tables trong một kết quả **không** chứng tỏ đã lưu hai measurements.
- “Table” ở câu “InfluxDB 3 table” nghĩa là **đối tượng lưu trữ**, còn “Flux table” ở 2.x nghĩa là **cấu trúc trung gian của kết quả truy vấn**.

## 3. Một dòng line protocol cho biết ranh giới nhóm

Cùng một họ tín hiệu môi trường được biểu diễn bằng line protocol:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
```

Các timestamp đều tương ứng **2025-01-01 00:00:00 UTC**, sử dụng độ chính xác nanosecond. Mỗi dòng là một point, chứa:

| Phần | Ví dụ | Ý nghĩa và ranh giới |
|---|---|---|
| Measurement/table | `environment` | Cả ba point thuộc **cùng một họ phép đo** |
| Tag `site` | `hn_plant`, `dn_plant` | Chiều lọc/nhóm theo nhà máy; **không** bắt buộc tách table |
| Tag `device_id` | `s07`, `s08`, `s09` | Định danh nguồn đo; tạo series khác nhau theo tag set |
| Field `temperature_c` | `28.5` | Giá trị đo có đơn vị °C, kiểu float |
| Field `humidity_pct` | `61.0` | Giá trị đo độ ẩm %, cùng thời điểm và nguồn |
| Timestamp | `1735689600000000000` | Thời điểm **quan sát**, không phải tên nhóm |

**Cú pháp tổng quát:** 

```text
<measurement_or_table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Trong 1.x/2.x, phần đầu là **measurement**; trong 3.x là **table**. Các tag là chuỗi, field có thể số thực, số nguyên, boolean hoặc chuỗi; field string cần dấu nháy kép, integer trong line protocol dùng hậu tố `i`. Dấu cách phân ranh giới, dấu phẩy phân tag/field. Muốn ghi timestamp không phải nanosecond thì phải truyền `precision` phù hợp với endpoint; một số API InfluxDB 3 v3 có tự suy đoán độ chính xác, còn v1/v2 mặc định là nanosecond. Trong bài này luôn dùng nanosecond tường minh.

### 3.1. Cùng measurement, khác series

Với InfluxDB 1.x/2.x, một **series** được xác định theo measurement và tập tag key/value. Chẳng hạn:

- `environment,site=hn_plant,device_id=s07` là một series.
- `environment,site=hn_plant,device_id=s08` là series khác.
- Thêm điểm lúc 00:01 cho `s07` vẫn thuộc series của `s07`.

**Field value không nằm trong tag set và không nên đưa vào tên measurement.** Trong một measurement, nhiều series có thể mang cùng các field hoặc có một số field khác nhau. Query theo site cần lọc tag; query giá trị nhiệt độ cần đọc field.

Với InfluxDB 3, **khóa nhận dạng point/row** liên quan đến timestamp cùng tag set; thứ tự tag trong schema ban đầu ảnh hưởng sắp xếp dữ liệu. Cardinality cao không có cùng chi phí index TSM như 1.x/2.x, nhưng số lượng tag và độ rộng schema vẫn tốn tài nguyên.

### 3.2. Hai point có cùng timestamp có phải hai hàng khác nhau?

Ví dụ hai dòng gửi tới table `environment`:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5 1735689600000000000
environment,site=hn_plant,device_id=s07 humidity_pct=61.0 1735689600000000000
```

Chúng có **cùng measurement/table, cùng tag set và cùng timestamp**, nên cùng danh tính point theo mô hình time series. Nếu có thể, hãy gửi cả hai field trong **một dòng** để giữ tính nhất quán và giảm số lần ghi:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
```

**Cảnh báo riêng cho InfluxDB 3 Core:** nếu ghi lại **cùng field** cho một point với hai giá trị khác nhau, việc overwrite **không được bảo đảm tính xác định**; các query có thể thấy một trong hai giá trị. Không xây dựng mô hình “update bản ghi hiện tại” dựa trên giả định *last write wins*. Với dữ liệu sửa đổi, nên thiết kế sự kiện bất biến có timestamp/phiên bản thích hợp và phép đọc chọn bản hợp lệ bằng quy tắc nghiệp vụ.

## 4. Chọn một hay nhiều measurement/table: các quy tắc thực dụng

Một measurement/table nên gom những point mà **người dùng thường truy vấn như cùng một loại tín hiệu**. Hãy bắt đầu bằng câu hỏi “Một hàng điển hình có field nào, phát ở nhịp nào, mang các tag nào?” rồi kiểm tra bằng các query thực tế.

### 4.1. Khi nên đặt chung

Các tín hiệu thường phù hợp cùng measurement/table khi chúng:

1. Cùng **thực thể quan sát**: cùng thiết bị, host hoặc endpoint.
2. Cùng **mốc thời gian/nhịp thu thập**, hoặc thường được ghi đồng bộ.
3. Dùng **bộ tag tương thích**: chẳng hạn `site`, `device_id`.
4. Có **ý nghĩa liên quan** và thường xuất hiện cùng một dashboard/query.
5. Có **kiểu field ổn định**, không trộn giá trị cùng tên nhưng khác đơn vị/loại.

Ví dụ nhiệt độ và độ ẩm đo cùng lúc:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s07 temperature_c=28.7,humidity_pct=60.8 1735689660000000000
```

Các field này chia sẻ tag và time; lưu chung giúp truy vấn tương quan dễ dàng. Một table `environment` vẫn có thể chứa hàng nghìn `device_id`: **số lượng thiết bị không nên làm tăng số tên measurement/table**.

### 4.2. Khi nên tách

Xem xét tách nhóm khi có **khác biệt thực sự về ngữ nghĩa hoặc cấu trúc**:

- Cảm biến môi trường và đồng hồ điện có field, đơn vị, tag, tốc độ lấy mẫu và logic tổng hợp khác nhau.
- Trạng thái máy (`state="running"`, `state="stopped"`) là **event/state change**, không có cùng ngữ nghĩa aggregate với nhiệt độ.
- Một nguồn ghi hàng chục field mỗi phút, nguồn khác ghi vài field mỗi giờ: ép vào một table 3.x có thể tạo schema nhiều `NULL`.
- Nhiều thuộc tính chỉ có ở một phân hệ, khiến số lượng cột phình rộng, hoặc xuất hiện xung đột kiểu dữ liệu.
- Các nhóm cần chính sách retention/tenant isolation khác nhau: phải tách ở **cấp bucket/database phù hợp**, không trông chờ đo lường khác tên sẽ mặc nhiên có retention và phân quyền riêng.

Ví dụ chia thành ba họ:

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
power_meter,site=hn_plant,meter_id=m09 power_kw=3.7,energy_kwh=201.5 1735689600000000000
machine_state,site=hn_plant,machine_id=c02 state="running",reason="scheduled" 1735689600000000000
```

`power_kw` là công suất tức thời, `energy_kwh` là bộ đếm năng lượng tích lũy: **không cộng trung bình** hai field chỉ vì cùng table. Phép tổng hợp phụ thuộc ý nghĩa field (AVG công suất, DELTA hoặc chênh lệch bộ đếm năng lượng có xét reset). `state` là field chuỗi; muốn đếm thời gian máy chạy cần định nghĩa khoảng hiệu lực, nhất là khi event chỉ phát khi có thay đổi.

### 4.3. Bảng quyết định cho các trường hợp dễ nhầm

| Tình huống | Đề xuất khởi đầu | Lý do |
|---|---|---|
| 5.000 cảm biến cùng schema `temperature_c`, `humidity_pct` | **1** nhóm `environment` + tag `device_id` | Không sinh một tên nhóm cho mỗi ID |
| Nhiều datacenter cùng thu CPU host | Nhóm `cpu`, tag `host`, `dc` | Thường query theo host/dc/time |
| Nhiệt độ và sự kiện mở cửa | `environment` và `door_event` | Đơn vị, nhịp và ngữ nghĩa thời gian khác |
| Một cảm biến đo nhiệt độ °C; cảm biến khác đo °F | Chuẩn hóa thành `temperature_c`; hoặc đặt tên field thể hiện đơn vị | Không trộn các đơn vị trong cùng field |
| 10 loại telemetry chỉ chung `tenant_id` nhưng field/tag hoàn toàn khác | Nhiều nhóm theo họ tín hiệu | Tránh table quá rộng, thưa |
| Cần retention 7 ngày cho raw, 1 năm cho summary | Bucket/RP/database phù hợp + pipeline tổng hợp | Tên measurement/table riêng không đủ để bảo đảm retention |
| Một field đổi kiểu float → string | Sửa pipeline/schema và tách version nếu cần | Tránh field type conflict và hiểu sai dữ liệu |

**Quy tắc phản ví dụ:** `temperature_hn_s07` hay `cpu_host_284` là tên nhóm chứa **giá trị của tag**. Cách đặt tên này khiến query phải dựa trên mẫu tên thay vì `WHERE device_id = ...`, số nhóm tăng theo lượng thiết bị và việc bảo trì schema khó khăn.

## 5. So sánh hai thiết kế cho cùng hệ thống IoT

Giả sử một tổ chức có 100 nhà máy × 100 thiết bị/nhà máy = **10.000 thiết bị**. Mỗi thiết bị gửi nhiệt độ và độ ẩm mỗi phút.

### Thiết kế A — Mỗi thiết bị một measurement/table

```text
environment_s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment_s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
```

Để xem trung bình của toàn nhà máy, hệ thống phải duy trì danh sách tên nhóm hoặc mẫu tìm tên động. Mỗi thiết bị mới sinh một nhóm mới. Việc đổi mã hoặc chuyển nhà máy khó xử lý; metadata bị gắn vào tên đối tượng lưu trữ.

### Thiết kế B — Một nhóm ổn định, dùng tag nhận diện

```text
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
```

Query lọc `site`, nhóm theo `device_id`. Có thể thêm nhà máy hoặc thiết bị mà không đổi tên measurement/table. Nhiều giá trị `device_id` vẫn tăng số series và khối lượng dữ liệu: trên 1.x/2.x (TSM/TSI) cần đặc biệt kiểm soát cardinality; trên 3.x chi phí cardinality khác nhưng vẫn cần đo hiệu năng theo số tag, kích thước và cách sắp xếp cột.

### Ước lượng số point và vì sao nó không quyết định số table

- 10.000 thiết bị × 60 phút × 24 giờ = **14,4 triệu point/ngày** nếu mỗi thiết bị gửi **một point/phút với hai field**.
- Nếu gửi nhiệt độ và độ ẩm thành **hai point có timestamp khác nhau**, có thể thành **28,8 triệu point/ngày** và schema/query cũng khác.
- Tổng số point/giây **không tự chỉ ra** cần bao nhiêu table. Cần đo thêm field/point, byte/point, số tag/series, độ trễ query, số cột, retention và lượng ghi theo burst.

## 6. InfluxDB 1.x: measurement gắn với database và retention policy

InfluxDB 1.x dùng **InfluxQL**. Ví dụ này giả định đã chọn database `factory` và measurement `environment` chứa các điểm ở mục 3.

Xem nhóm dữ liệu hiện có và thành phần schema:

```sql
-- InfluxQL trên InfluxDB 1.x
SHOW MEASUREMENTS;
SHOW TAG KEYS FROM "environment";
SHOW FIELD KEYS FROM "environment";
```

Tính nhiệt độ trung bình theo cửa sổ 5 phút, tách từng thiết bị của một nhà máy:

```sql
SELECT MEAN("temperature_c") AS "mean_temperature_c"
FROM "environment"
WHERE "site" = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY time(5m), "device_id" fill(none)
```

Ở đây, `FROM "environment"` chọn **measurement**; `"site"`, `"device_id"` lọc/nhóm **tag**, `"temperature_c"` là **field**, `time` chọn cửa sổ. `GROUP BY time(5m)` gom dữ liệu theo thời gian nhưng **không tạo measurement mới**.

Trong 1.x, retention policy thuộc **database**. Một measurement có thể tồn tại trong các RP khác nhau với dữ liệu tương ứng; khi đọc cần xác định RP mặc định hoặc tham chiếu đầy đủ. **Không nên** tạo `environment_7days` rồi mặc nhiên nghĩ tên measurement sẽ tự xóa điểm sau 7 ngày. Retention và continuous query/downsampling cần được cấu hình thực sự.

### 6.1. Cardinality của 1.x/2.x liên quan thế nào đến ranh giới?

Số **series** phụ thuộc tập hợp measurement + tag set; một lượng lớn `request_id` hoặc `event_id` duy nhất ở **tag** tạo nhiều series. Trên engine TSM/TSI, đây là nguồn chi phí index và memory quan trọng. Thường nên để `host`, `site`, `device_id` làm tag khi cần filter/group; các ID duy nhất mỗi sự kiện cần cân nhắc field hoặc hệ thống log/sự kiện tùy mục tiêu.

Dù vậy, không nên “chữa cardinality” bằng một measurement cho mỗi request: ta chỉ chuyển sự bùng nổ cardinality sang số measurement và làm truy vấn khó hơn. Cần thiết kế đúng model dữ liệu.

## 7. InfluxDB 2.x: bucket giữ measurement, Flux trả bảng kết quả

InfluxDB 2.x OSS TSM dùng **bucket** để chứa các measurement. Ví dụ giả định bucket `factory_raw` có dữ liệu line protocol ở mục 3. Truy vấn **Flux**:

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
  |> yield(name: "mean_temperature_c")
```

Giải thích từ **dữ liệu lưu** đến **kết quả query**:

1. `from(bucket:)` chọn bucket chứa nhiều measurement.
2. `_measurement` lọc measurement `environment`; `_field` lọc field nhiệt độ.
3. Flux biểu diễn giá trị trong `_value`, thời gian trong `_time` và giữ các tag như `site`, `device_id`.
4. Những tag được giữ trong group key quyết định việc aggregate được tính theo series nào. Lệnh `aggregateWindow()` biến đổi **table kết quả**; không làm thay đổi measurement `environment` đã lưu.

**Ví dụ dễ nhầm:** dùng `pivot()` để tạo cột `temperature_c` và `humidity_pct` trên cùng hàng trong Flux chỉ thay đổi **hình dạng kết quả**. Nó không chuyển dữ liệu thành table kiểu InfluxDB 3, và không đổi cấu trúc dữ liệu đã ghi vào bucket.

Trong 2.x, **bucket** thường là ranh giới retention và tổ chức dữ liệu theo quyền truy cập. Nếu dữ liệu thô chỉ cần 14 ngày nhưng aggregate cần một năm, thiết kế hai bucket với quy trình ghi/tổng hợp phù hợp. Giữ một measurement chung ở nhiều bucket không có nghĩa tự động có cùng dữ liệu hay cùng chính sách lưu giữ.

## 8. InfluxDB 3: table là đơn vị schema cột thực sự

InfluxDB 3 Core/Enterprise dùng các table chứa `time`, tag column và field column. Một point line protocol vào `environment` trở thành row có dạng logic:

| time (UTC) | site (tag) | device_id (tag) | temperature_c (field) | humidity_pct (field) |
|---|---|---|---:|---:|
| 2025-01-01 00:00:00 | hn_plant | s07 | 28.5 | 61.0 |
| 2025-01-01 00:00:00 | hn_plant | s08 | 29.1 | 59.2 |
| 2025-01-01 00:00:00 | dn_plant | s09 | 27.8 | 65.3 |

Đây là bảng **minh họa dữ liệu logic**, không phải bảng được tạo bằng SQL `CREATE TABLE` của PostgreSQL. Trong InfluxDB 3, table có thể được hình thành khi ghi line protocol đầu tiên hoặc qua API/CLI quản lý table tùy bản.

### 8.1. Query SQL trực tiếp vào table

Trên InfluxDB 3 Core, dùng SQL:

```sql
-- SQL dành cho InfluxDB 3 Core; không chạy trên InfluxDB 1.x.
SHOW TABLES;
SHOW COLUMNS FROM environment;

SELECT
  time,
  site,
  device_id,
  temperature_c,
  humidity_pct
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
ORDER BY time DESC, device_id;
```

Tính trung bình theo 5 phút trên cùng table:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  device_id,
  AVG(temperature_c) AS mean_temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T01:00:00Z'
GROUP BY window_start, device_id
ORDER BY window_start, device_id;
```

Tên `environment` ở `FROM` là tên **table**. `site`, `device_id`, `temperature_c`, `humidity_pct` là các cột chứ không dùng dạng `_field`/`_value` của Flux. InfluxDB 3 cũng hỗ trợ InfluxQL trong phạm vi được sản phẩm cung cấp, nhưng **không hỗ trợ Flux**. Không đem query Flux của mục 7 chạy thẳng trên 3 Core.

### 8.2. Ranh giới nhóm ảnh hưởng schema nhiều hơn ở 3.x

InfluxDB 3 có khả năng lưu trữ/query kiểu cột, mang lại một số đặc tính cần chủ động thiết kế:

- **Schema on write:** tên và kiểu cột được định hình qua các lần ghi. Đổi kiểu `temperature_c` từ float sang chuỗi có thể gây **lỗi schema/type conflict**. Cần chuẩn hóa ở collector.
- **Tag order quan trọng:** lần ghi đầu định hình thứ tự cột khóa chính/tag để phục vụ sắp xếp; các tag thêm về sau được đặt sau. Nên đặt các tag thường lọc trước và giữ mẫu tag đồng nhất khi khởi tạo table.
- **Tag và field là cột khác loại:** trùng tên tag key và field key trong cùng table gây xung đột; ví dụ không cùng lúc sử dụng `status` dưới dạng tag ở host A và field ở host B.
- **Schema rộng (wide):** quá nhiều cột làm tăng chi phí ingest, sort, query. Tài liệu InfluxDB 3 Core nêu giới hạn **500 cột/table (bao gồm time)** tại phiên bản được ghi nhận; cần kiểm tra lại bản triển khai/gói.
- **Schema thưa (sparse):** nếu các hàng có bộ field/tag ít giao nhau, nhiều cột chứa `NULL`; nên xem xét tách table theo họ dữ liệu tương đồng.
- **Cardinality:** engine 3 xử lý số lượng giá trị tag khác TSM/TSI của 1.x/2.x, nên **không** áp dụng máy móc lời khuyên “high-cardinality tag luôn là field”. Vẫn phải kiểm tra số cột, khóa sắp xếp, workload và chi phí thực.

**Ví dụ schema thưa khó vận hành:**

```text
telemetry,device_id=s07,source=environment temperature_c=28.5,humidity_pct=61.0 1735689600000000000
telemetry,meter_id=m09,source=power voltage_v=220.0,current_a=1.4 1735689600000000000
telemetry,service=checkout,source=http duration_ms=82.0,status_code=200i 1735689600000000000
```

Nếu tất cả vào table `telemetry`, các tag `device_id`/`meter_id`/`service` và nhiều field không cùng xuất hiện, tạo cấu trúc khó query và có nhiều `NULL`. Cách cải tiến: chia `environment`, `power_meter`, `http_requests`, với tag/field nhất quán trong từng nhóm. Từng nhóm có thể cùng database nếu retention và quyền truy cập phù hợp.

### 8.3. Đừng nhầm table với quyền thay đổi bất kỳ point nào

InfluxDB 3 Core không cung cấp ngữ nghĩa ghi lại một point giống transaction UPSERT đáng tin cậy ở OLTP. Khi cần chỉnh sửa một phép đo đã ghi, thiết kế ingest có phiên bản, cờ hiệu chỉnh hoặc pipeline bù và quy tắc chọn bản đọc. Điều này đặc biệt quan trọng với dữ liệu thiết bị có đồng hồ sai hoặc backfill.

## 9. Telegraf: nơi quyết định tên measurement trước khi ghi

Telegraf thường biến dữ liệu input plugin thành metric có **measurement name**, tag và field rồi gửi qua output plugin. Ví dụ trên **InfluxDB 2.x** với nguồn CPU từ Telegraf:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "demo"
  bucket = "factory_raw"
```

Giả định đã tạo organization `demo` và bucket `factory_raw`; token lấy từ biến môi trường, có quyền ghi tương ứng. Telegraf `inputs.cpu` thông thường tạo measurement `cpu` với các field như `usage_idle`, cùng các tag phân biệt host và CPU. Cấu hình này **không** tự tạo measurement `environment` ở ví dụ IoT.

Dữ liệu MQTT/sensor có thể được parse thành line protocol hoặc map qua plugin thích hợp. **Việc chọn đúng measurement/table nằm ở tầng mapping/collector:** tên metric, tag và field đầu ra phải thể hiện cùng một hợp đồng schema đã thống nhất. Nếu plugin sinh tên measurement dựa vào từng `device_id`, cần thay đổi transform mapping ở collector trước khi ghi, thay vì cố xử lý tại dashboard.

Ở InfluxDB 1.x, Telegraf thường dùng `outputs.influxdb`; ở 2.x dùng `outputs.influxdb_v2`; ở InfluxDB 3, Telegraf mới có `outputs.influxdb_v3` (hoặc dùng compatibility API theo tài liệu của đúng bản). Tên measurement do collector sinh ra được hiểu là **table name** khi ghi vào 3.x, nhưng cấu hình URL, token, database/bucket và endpoint khác nhau theo thế hệ; không coi việc nâng phiên bản là chỉ thay cổng.

### 9.1. Hợp đồng ingest tối thiểu cho một table

Ví dụ hợp đồng `environment`:

| Thuộc tính | Quy định |
|---|---|
| Tên nhóm | `environment`, không mang ID thiết bị |
| Tags bắt buộc | `site`, `device_id` (chuỗi ổn định) |
| Fields | `temperature_c`: float; `humidity_pct`: float |
| Đơn vị | °C và %RH, chuẩn hóa trước khi gửi |
| Timestamp | Thời điểm sensor quan sát, UTC, precision rõ ràng |
| Nhịp | 1 phút/điểm/thiết bị; có thể backfill trễ |
| Dữ liệu sai | Loại hoặc cách ly giá trị thiếu/nhầm kiểu; không tự đẩy chuỗi `"N/A"` vào field float |
| Retention | Quyết định ở RP/bucket/database của phiên bản tương ứng |
| Query kiểm chứng | 15 phút gần nhất, trung bình 5 phút theo site và device |

Trong triển khai thực tế, nên có schema contract được version hóa ở pipeline ingest để tránh một nhóm thiết bị đổi tên field còn nhóm khác giữ tên cũ. Bài tập này minh họa những quy tắc tổ chức; bản đồ thuộc tính cụ thể do kiến trúc hệ thống quyết định.

## 10. Measurement/table và retention, cảnh báo, hiệu năng

### 10.1. Retention không phải thuộc tính ngầm của tên nhóm

Nếu `environment` cần giữ raw 14 ngày còn thống kê theo giờ phải giữ 2 năm:

- **InfluxDB 1.x:** chọn RP cho raw và RP cho aggregate; continuous query hoặc quy trình downsample ghi kết quả vào RP mong muốn.
- **InfluxDB 2.x:** tổ chức raw/summary trong các bucket có retention tương ứng; dùng task/pipeline thích hợp khi cần tổng hợp.
- **InfluxDB 3.x:** thiết lập retention và cách duy trì aggregate theo khả năng database/sản phẩm (Core, Enterprise, Cloud khác nhau). Đặc biệt kiểm tra giới hạn query lịch sử của Core trước khi hứa dashboard nhiều năm.

Tạo hai tên `environment_raw` và `environment_hourly` **không đủ** để bảo đảm được giữ số ngày khác nhau nếu cả hai nằm chung phạm vi retention. Ngoài ra, việc đổi tên measurement/table không tự di chuyển dữ liệu cũ.

### 10.2. Cảnh báo cần đúng ranh giới và đúng field

Giả sử yêu cầu cảnh báo nhiệt độ máy trên 85°C kéo dài 5 phút:

- Tìm dữ liệu từ `environment` (measurement/table).
- Lọc `site`/`device_id` (tag), đọc `temperature_c` (field) và thời gian.
- Xác định định nghĩa “kéo dài 5 phút”: tất cả sample liên tiếp? Trung bình 5 phút? Hay giá trị cuối cùng có vượt?
- Phát hiện **không có dữ liệu mới** để không hiểu im lặng của cảm biến là trạng thái bình thường.
- Gửi cảnh báo qua hệ thống rule/notification phù hợp phiên bản và quy trình on-call.

Một nhóm `telemetry` chứa cả trạng thái máy và nhiệt độ khiến logic rule dễ nhầm lẫn, nhất là khi field của hai loại sự kiện không cùng tồn tại.

### 10.3. Hiệu năng đo theo query, không theo số table đơn lẻ

Các chỉ số cần benchmark khi quyết định ghép/tách:

- Điểm ghi/giây, số field trên điểm, số thiết bị, burst, duplicate, dữ liệu gửi trễ.
- Số measurement/table, số tag key, số giá trị tag, cardinality của series (1.x/2.x), số cột và độ thưa (3.x).
- p95 độ trễ của query với `WHERE time ... AND site ...`, GROUP BY device/time, dashboard có nhiều người dùng.
- Dung lượng disk/index/cột/Parquet, chi phí backup/restore, lưu lâu và compaction.
- Độ ổn định schema khi Telegraf hoặc firmware thiết bị nâng phiên bản.

Đừng “cứ nhiều table là chậm” hay “cứ một table lớn là nhanh”. Query workload, engine và cấu trúc field/tag mới quyết định.

## 11. Anti-pattern và cách khắc phục

| Anti-pattern | Dấu hiệu | Cách sửa |
|---|---|---|
| Một measurement cho từng thiết bị | `sensor_001`, `sensor_002`, ... | Một nhóm theo loại phép đo + tag `device_id` |
| Nhét mọi kiểu event vào `telemetry` | Rất nhiều cột thiếu giá trị, field không tương thích | Tách theo họ tín hiệu và bộ field/tag đồng nhất |
| Cho giá trị động vào tên nhóm | `temperature_site_hn`, `temperature_site_dn` | Tên nhóm `temperature`, tag `site` |
| Cho field thay đổi đơn vị mà không đổi schema | `temperature` có lúc °C, lúc °F | Chuẩn hóa đơn vị, đặt field rõ `temperature_c` |
| Dùng tag và field trùng tên trong table 3 | Có `status` khi là tag, khi là field | Quy ước tách `state_label` và `status_code`, thống nhất kiểu |
| Ghi field thay đổi kiểu | `temperature_c=28.5` rồi `temperature_c="N/A"` | Validate input, tách data quality khỏi field đo |
| Dùng ID sự kiện làm tag ở TSM | Series cardinality tăng cùng số request | Cân nhắc field hoặc kho event/log, kiểm tra nhu cầu lọc |
| Gộp point khác timestamp chỉ vì cùng thiết bị | Table 3 nhiều `NULL` khi field phát khác nhịp | Cân nhắc nhóm theo cadence, hoặc chuẩn hóa pipeline khi có nghĩa |
| Đồng nhất table Flux với table InfluxDB 3 | Nghĩ `pivot()` đã đổi cách lưu | Phân biệt biểu diễn query và đối tượng lưu |
| Tưởng tên table quyết định retention/alert | Đặt hậu tố `_30days` hoặc `_critical` rồi thôi | Cấu hình retention, query và rule ở hệ thống có thẩm quyền |

## 12. Quy trình thiết kế nhóm dữ liệu trong dự án thật

```mermaid
flowchart TD
    A["Liệt kê tín hiệu và câu hỏi truy vấn"] --> B{"Các tín hiệu có cùng thực thể, tag, nhịp và ngữ nghĩa?"}
    B -- "Có" --> C["Phác thảo một measurement / table"]
    B -- "Không" --> D["Tách theo họ tín hiệu"]
    C --> E["Kiểm tra field, kiểu, đơn vị, timestamp"]
    D --> E
    E --> F{"Schema rộng/thưa hoặc xung đột kiểu?"}
    F -- "Có" --> D
    F -- "Không" --> G["Định nghĩa tag ổn định và ranh giới retention"]
    G --> H["Chọn InfluxDB 1.x/2.x/3.x và query mẫu"]
    H --> I["Thử ingest từ collector và benchmark query"]
    I --> J{"Đạt độ trễ, chi phí và độ đúng?"}
    J -- "Chưa" --> E
    J -- "Đạt" --> K["Chốt schema contract, dashboard và alert"]
```

Quy trình này khiến quyết định nhóm dữ liệu có thể kiểm chứng, thay vì lệ thuộc thói quen đặt tên:

**Bước 1 — Thu câu hỏi thực tế.** Ví dụ “p95 CPU theo host”, “nhiệt độ và độ ẩm của từng site mỗi 5 phút”, “máy nào không gửi dữ liệu trong 2 phút”. Viết truy vấn dự kiến trước khi quyết định tên nhóm.

**Bước 2 — Chỉ ra thực thể/nhịp dữ liệu.** Một row/point đại diện điều gì? Nếu hai metric không cùng thời điểm, có thật sự cần ghép thành một row không?

**Bước 3 — Chốt tag và field.** Nhãn nào cần filter/group, giá trị nào cần tính AVG/SUM/DELTA, khóa nào có cardinality cao, thuộc tính nào thuộc dữ liệu nghiệp vụ khác?

**Bước 4 — Chọn scope của retention và truy cập.** Measurement/table là nhóm dữ liệu; database/bucket/RP mới là ranh giới lưu giữ quan trọng. Phân tách tenant và quyền truy cập cần thiết kế tại tầng sản phẩm phù hợp.

**Bước 5 — Benchmark trên phiên bản cụ thể.** Cùng một line protocol có thể được ghi trong 1.x, 2.x, 3.x nhưng chi phí index, khả năng query và giới hạn schema khác nhau. Ghi lại phiên bản, cấu hình và dữ liệu test.

**Bước 6 — Giữ hợp đồng khi triển khai.** Telegraf, SDK, ETL, dashboard và alert cùng dựa trên một mô hình tên/tag/field/time. Nếu cần đổi schema, chuẩn bị mapping, giai đoạn dual write hoặc migration và cách xác minh dữ liệu.

## 13. Bài tập thực hành thiết kế

### Tình huống

Có các nguồn sau:

- 500 máy lạnh báo `temperature_c` và `humidity_pct` mỗi 30 giây; tags `building`, `device_id`.
- 100 công tơ điện báo `power_kw` mỗi 5 giây và `energy_kwh` mỗi phút; tags `building`, `meter_id`.
- 20 microservice báo latency HTTP mỗi 10 giây; tags `service`, `route_template`, `status_class`.
- Hệ thống quản lý ghi sự kiện bảo trì máy lạnh khi kỹ thuật viên xác nhận, gồm mã phiếu và nội dung mô tả.

**Yêu cầu:** thiết kế tên measurement/table, tag/field, nơi giữ thông tin nghiệp vụ, query cảnh báo và retention. Chưa cần chạy server, hãy viết ba dòng line protocol và giải thích vì sao chọn cấu trúc đó.

### Lời giải tham khảo

| Họ tín hiệu | Nhóm nên cân nhắc | Tag tiêu biểu | Field tiêu biểu | Lưu ý |
|---|---|---|---|---|
| Môi trường | `environment` | `building`, `device_id` | `temperature_c`, `humidity_pct` | Cùng point nếu cùng nhịp và timestamp |
| Điện năng | `power_meter`; cân nhắc tách `energy_counter` khi phát khác nhịp | `building`, `meter_id` | `power_kw`, `energy_kwh` | Khác cadence; cần xác định cách gộp và xử lý reset |
| HTTP metrics | `http_request_metrics` hoặc nhóm metrics phù hợp | `service`, `route_template`, `status_class` | `request_count`, `duration_ms` hoặc histogram phù hợp | Dùng route **template**, không đưa request_id vào tag TSM |
| Sự kiện bảo trì | Event store/RDBMS; đưa bản tóm tắt telemetry vào nhóm riêng nếu cần | `building`, `device_id` | `maintenance_count`, `last_maintenance_time` tùy thiết kế | Mã phiếu, mô tả và transaction thường thuộc hệ thống nghiệp vụ |

**Lưu ý của lời giải:** `duration_ms` theo khoảng có thể là một giá trị đã aggregate, không đại diện đầy đủ phân phối request. Nếu cần p95 thật sự trên toàn cụm, phải giữ histogram/distribution hoặc dữ liệu đủ chi tiết; **không** lấy trung bình các giá trị p95 từng service. Bài này yêu cầu lựa chọn **ranh giới lưu**, không chỉ chọn tên đẹp.

Mẫu line protocol:

```text
environment,building=b01,device_id=ac15 temperature_c=26.8,humidity_pct=62.5 1735689600000000000
power_meter,building=b01,meter_id=e12 power_kw=4.2 1735689600000000000
http_request_metrics,service=checkout,route_template=/orders/:id,status_class=2xx request_count=136i 1735689600000000000
```

Để đáp ứng retention 14 ngày raw và 1 năm aggregate, cần tổ chức lại **RP/bucket/database** theo phiên bản và thiết kế job tổng hợp riêng. Nếu InfluxDB 3 Core là đích đến, hãy kiểm tra quy tắc schema, tag order, retention và giới hạn truy vấn dài hạn trước khi đồng bộ dữ liệu thực.

### Câu hỏi tự kiểm tra

1. **Một thiết bị mới xuất hiện có cần một measurement mới?** Thường không. Nếu cùng họ tín hiệu/schema, thêm giá trị `device_id` mới.
2. **Có thể chứa hai field trong cùng một point?** Có, khi chúng có cùng measurement/table, tag set và timestamp; đó thường là cách ghi hiệu quả cho phép đo đồng thời.
3. **Tên `environment_30days` có làm dữ liệu tự hết hạn sau 30 ngày?** Không. Phải cấu hình retention ở đúng phạm vi của phiên bản.
4. **Flux trả ra ba “tables” nghĩa là bucket chứa ba measurements?** Không. Flux table được phân nhóm theo group key và thao tác query.
5. **InfluxDB 3 có SQL thì table của nó tương đương hoàn toàn bảng OLTP?** Không. Mô hình vẫn ưu tiên time-series, không thay toàn bộ ngữ nghĩa giao dịch quan hệ.
6. **Nên đưa `temperature_c` thành tag để dễ lọc?** Không theo mặc định: đây là giá trị đo cần phép toán số học, nên là field.
7. **Tại sao phải phân biệt InfluxDB 1.x/2.x/3.x?** Vì cách quản lý database/bucket/RP, ngôn ngữ query, tổ chức schema và giới hạn engine khác nhau.

## 14. Tài liệu đối chiếu chính thức

Các đường dẫn sau dẫn tới tài liệu theo **dòng sản phẩm cụ thể**. Trước khi triển khai, đối chiếu phiên bản/gói và cấu hình thực tế:

- [InfluxDB 1.x — Line protocol và measurement](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB 1.x — Truy vấn InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/).
- [InfluxDB 2.x — Data schema và Flux result tables](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-schema/).
- [InfluxDB 2.x — Schema design best practices](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Schema design: table, tags, fields, sparse/wide schema](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Line protocol, table và duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Giới hạn cột/database](https://docs.influxdata.com/influxdb3/core/admin/databases/).
- [InfluxDB 3 Core — `SHOW TABLES`, `SHOW COLUMNS`](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).

**Ghi nhớ:** measurement trong InfluxDB 1.x/2.x và table trong InfluxDB 3 đều diễn đạt một **họ dữ liệu time series**. Ranh giới hợp lý xuất phát từ **cùng thực thể, cùng ngữ nghĩa và bộ tag/field/time nhất quán**. Database/bucket/retention policy là ranh giới lưu giữ và quản lý khác cấp; series là những dòng tín hiệu được phân biệt bằng tag; field là phép đo cần tính toán. Một schema tốt giúp Telegraf ghi chính xác, truy vấn rõ ràng và cảnh báo đáng tin cậy trên đúng thế hệ InfluxDB.
