# Ánh xạ bucket, measurement và tag sang database, table trong InfluxDB 3

## Mục tiêu và phạm vi

Khi chuyển từ InfluxDB 1.x hoặc 2.x sang InfluxDB 3 Enterprise, phần lớn dữ liệu vẫn có thể biểu diễn bằng line protocol quen thuộc. Việc quan trọng là ánh xạ đúng ranh giới lưu trữ và schema:

- Bucket của InfluxDB 2.x trở thành database trong InfluxDB 3.
- Measurement của InfluxDB 1.x/2.x trở thành table.
- Tag key/value trở thành tag column với giá trị kiểu chuỗi.
- Field key/value trở thành field column có kiểu dữ liệu cụ thể.
- Timestamp tiếp tục là cột `time`, lưu thời điểm của point theo Unix time UTC.

Với InfluxDB 1.x, cần xử lý thêm retention policy (RP): database và RP được gộp thành một database trong InfluxDB 3. Nếu vẫn cần tương thích với InfluxQL và convention DBRP của v1, dùng tên database dạng `database_name/retention_policy_name`.

Bài học tập trung vào ánh xạ mô hình dữ liệu, schema và các bước đưa dữ liệu sang đích. Các ví dụ nhắm đến InfluxDB 3 Enterprise hiện hành; một số tính năng schema enforcement và table retention phụ thuộc phiên bản Enterprise. Giữ nguyên tên bucket hoặc measurement chưa đủ để bảo đảm migration thành công.

Sau bài học, bạn có thể lập bảng ánh xạ database/RP hoặc organization/bucket, chuyển measurement thành table, phân loại tag/field/time, chọn retention period, xử lý schema conflicts, ghi line protocol và kiểm tra dữ liệu sau migration.

## 1. Bản đồ dữ liệu giữa các thế hệ

### 1.1. Ánh xạ tổng quát

| Thành phần nguồn | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3 Enterprise |
|---|---|---|---|
| Phạm vi lưu trữ | Database + retention policy | Organization + bucket | Database |
| Nhóm dữ liệu | Measurement | Measurement | Table |
| Metadata nhận diện series | Tag key/value | Tag key/value | Tag column/value |
| Giá trị đo | Field key/value | Field key/value | Field column/value có kiểu |
| Thời điểm | Timestamp | Timestamp | `time` |
| Thời hạn lưu | RP duration | Bucket retention | Database/table retention period |
| Query chính | InfluxQL | Flux hoặc InfluxQL compatibility | SQL hoặc InfluxQL |

Hai cặp tương đương quan trọng:

```text
InfluxDB 2 bucket          -> InfluxDB 3 database
InfluxDB 1/2 measurement   -> InfluxDB 3 table
```

Một database InfluxDB 3 có thể chứa nhiều tables. Khi một bucket cũ có nhiều measurements, thông thường tạo một database đích cho bucket đó rồi ghi từng measurement vào một table tương ứng.

### 1.2. Mô hình InfluxDB 1.x

Trong v1, một database có thể có nhiều retention policies. Mỗi RP quy định thời gian giữ dữ liệu, replication factor và shard group duration. Measurement và tag set nằm trong phạm vi database/RP.

Ví dụ:

```text
Database: plant_metrics
  RP: autogen       (không hết hạn)
    measurement: temperature
    measurement: pressure
  RP: short_term    (giữ 7 ngày)
    measurement: temperature
    measurement: pressure
```

Nếu cần giữ hai nhóm dữ liệu với thời hạn khác nhau trong InfluxDB 3, tạo hai databases đích:

| Nguồn DB/RP | Database đích | Retention period đích |
|---|---|---|
| `plant_metrics/autogen` | `plant_metrics/autogen` | `none` |
| `plant_metrics/short_term` | `plant_metrics/short_term` | `7d` |

Hai database có thể có các tables cùng tên như `temperature` và `pressure`. Dữ liệu của hai RP không bị trộn vào cùng một database nếu chúng cần chính sách lưu giữ riêng.

### 1.3. Mô hình InfluxDB 2.x

Trong v2, bucket là đơn vị chứa dữ liệu và retention period. Organization quản lý phạm vi người dùng, token và bucket. Bucket có thể chứa nhiều measurements.

Ví dụ:

```text
Organization: factory-east
  Bucket: telemetry
    measurement: temperature
    measurement: motor_status
    measurement: energy
```

Ánh xạ:

| Nguồn v2 | Đích InfluxDB 3 |
|---|---|
| Organization `factory-east` | Không trở thành một lớp database riêng |
| Bucket `telemetry` | Database `factory-east-telemetry` hoặc tên duy nhất tương đương |
| Measurement `temperature` | Table `temperature` |
| Measurement `motor_status` | Table `motor_status` |
| Measurement `energy` | Table `energy` |

Organization v2 là phạm vi quản trị; database v3 là phạm vi chứa dữ liệu. Nếu nhiều organizations có bucket trùng tên, thêm tiền tố organization vào tên database để tránh xung đột và lưu lại bảng ánh xạ nguồn-đích. Phân quyền người dùng/token cần được thiết kế lại theo cơ chế auth/RBAC của Enterprise; không giả định organization cũ được tự động chuyển thành database.

## 2. Database, table và cột trong InfluxDB 3

### 2.1. Database là ranh giới lưu trữ

Database là vị trí logic chứa time-series data. Một database có thể có nhiều tables, mỗi table đại diện cho một loại dữ liệu có cấu trúc tag/field phù hợp.

Ví dụ database `factory_east` có thể chứa `temperature`, `pressure`, `motor_status` và `energy`. Không nên tạo database cho từng measurement nếu chúng vốn cùng thuộc một bucket và có chung quyền truy cập/retention. Ngược lại, hãy tách database khi cần ranh giới bảo mật, retention, ownership hoặc vòng đời dữ liệu khác nhau.

### 2.2. Table tương đương measurement

Tên measurement trong line protocol trở thành tên table. Ví dụ:

```text
temperature,site=plant-a,sensor_id=s-001 value=26.4 1700000000000000000
```

Trong InfluxDB 3, `temperature` là table; `site` và `sensor_id` là tag columns; `value` là field column; `time` là timestamp.

Một bucket có thể có nhiều measurements, nên một database đích có thể có nhiều tables. Không gộp mọi measurements thành một table duy nhất chỉ để giảm số database; mỗi table nên đại diện cho một nhóm dữ liệu có schema tương đối đồng nhất.

### 2.3. Cột tag, field và time

| Thành phần | Vai trò | Kiểu dữ liệu |
|---|---|---|
| Tag | Metadata nhận diện nguồn/ngữ cảnh | Chuỗi |
| Field | Giá trị đo hoặc thuộc tính của point | `float64`, `int64`, `uint64`, `string`, `bool` |
| `time` | Thời điểm point được ghi nhận | Timestamp Unix, độ chính xác nano giây |

Tag values chỉ là chuỗi. Field values có kiểu số thực, số nguyên có dấu/không dấu, chuỗi hoặc boolean. `time` không phải tag hay field; đây là cột thời gian riêng và không được để trống.

### 2.4. Primary key của một row

Trong InfluxDB 3 Enterprise, primary key của row là tổ hợp:

```text
time + toàn bộ tag set của point
```

Field không tham gia primary key. Hai points có cùng table, timestamp và tag set có cùng identity, kể cả khi field set khác nhau. Tag value null không tham gia tag set của primary key.

Điều này quan trọng khi import hoặc dual-write: nếu hai luồng ghi cùng timestamp và tag set nhưng ghi giá trị khác nhau cho cùng field, không nên dựa vào cơ chế overwrite để bảo đảm giá trị cuối cùng. InfluxDB 3 Enterprise không bảo đảm kết quả overwrite trùng point là xác định; nên dùng timestamp duy nhất cho mỗi lần thay đổi hoặc kiểm soát cửa sổ backfill/live-write.

## 3. Ánh xạ bucket v2 sang database v3

### 3.1. Một bucket thành một database

Đây là quy tắc mặc định dễ quản lý:

```text
v2 organization = factory-east
v2 bucket       = telemetry

v3 database     = factory-east-telemetry
```

Tên database không bắt buộc phải giống bucket. Có thể giữ nguyên `telemetry` nếu tên đó duy nhất trong toàn bộ cluster. Nếu nhiều organizations có bucket cùng tên, tạo tên database duy nhất theo quy ước nội bộ.

### 3.2. Organization không phải một cấp của schema v3

Không ánh xạ một organization thành một database duy nhất nếu organization có nhiều buckets cần retention, quyền truy cập hoặc vòng đời riêng.

| Organization | Bucket | Database đích |
|---|---|---|
| `factory-east` | `telemetry` | `factory-east-telemetry` |
| `factory-east` | `audit` | `factory-east-audit` |
| `factory-west` | `telemetry` | `factory-west-telemetry` |

Giữ mapping manifest gồm organization ID/name, bucket ID/name, database đích và token/permission đích. Bucket ID không phải tên database; không dùng ID làm tên nếu không có lý do vận hành rõ ràng.

### 3.3. Retention của bucket

Bucket v2 có retention period. Khi tạo database v3, đặt retention period tương ứng:

```bash
influxdb3 create database --retention-period 90d factory-east-telemetry
```

Nếu bucket không hết hạn, dùng `none` hoặc để mặc định không hết hạn. Không bỏ qua retention khi tạo database: database v3 mặc định không tự hết hạn dữ liệu.

Trong Enterprise, table có thể đặt retention riêng để ghi đè retention database. Nếu bucket cũ có cùng retention cho mọi measurement thì database retention là đủ; nếu cần một table giữ lâu hơn hoặc ngắn hơn, dùng table-level retention theo khả năng của release Enterprise đang chạy.

## 4. Ánh xạ database và retention policy v1

### 4.1. Mỗi DB/RP combination thành một database đích

InfluxDB 3 không còn retention policy như một đối tượng riêng trong data model. Database v3 có retention period. Vì InfluxQL vẫn dùng convention database/retention policy của v1, InfluxDB 3 hỗ trợ quy ước tên:

```text
database_name/retention_policy_name
```

Ví dụ:

| v1 Database | v1 RP | Database v3 | Retention period |
|---|---|---|---|
| `db` | `rp` | `db/rp` | Theo duration của RP |
| `telegraf` | `autogen` | `telegraf/autogen` | `none` |
| `webmetrics` | `1w-downsampled` | `webmetrics/1w-downsampled` | `7d` |

Quy ước này giúp InfluxQL DBRP mapping nhận diện database/RP cũ. Dấu `/` trong tên database là delimiter tương thích v1, không có nghĩa v3 vẫn tạo retention policy object.

### 4.2. Không nhầm RP name với retention duration

`short_7d` là tên retention policy, còn `7d` là thời hạn lưu. Hai giá trị này có thể giống hoặc khác nhau. Khi migration, cần ghi cả RP name để duy trì định danh DBRP cho InfluxQL và RP duration để thiết lập retention period của database v3.

Ví dụ:

```bash
influxdb3 create database --retention-period 7d telegraf/short_7d
```

### 4.3. Ý nghĩa của RP không chuyển đổi hoàn toàn

Retention policy v1 có thể chứa duration, replication factor và shard group duration. Trong InfluxDB 3, duration được ánh xạ sang retention period; replication factor và shard group duration không trở thành thuộc tính của retention period.

Thiết kế HA/replication của Enterprise là quyết định kiến trúc cluster riêng. Không suy ra replication factor v1 từ số query nodes, compactor nodes hoặc database retention period.

### 4.4. Giá trị retention vô hạn

Trong v1/v2, duration `0` thường được dùng để chỉ dữ liệu không hết hạn. Trong InfluxDB 3, dùng `none` cho retention vô hạn. `0d` hoặc `0h` trong InfluxDB 3 có nghĩa dữ liệu hết hạn ngay tại query time, không tương đương retention vô hạn.

Đây là lỗi migration nguy hiểm: chuyển nguyên `0d` từ cấu hình cũ sang v3 có thể khiến dữ liệu không truy vấn được. Chuẩn hóa mọi giá trị không hết hạn thành `none`.

## 5. Ánh xạ measurement sang table

### 5.1. Giữ một measurement thành một table

Ví dụ nguồn:

```text
Database/RP: plant_metrics/autogen
  measurement: temperature
  measurement: pressure
  measurement: motor_status
```

Đích:

```text
Database: plant_metrics/autogen
  table: temperature
  table: pressure
  table: motor_status
```

Mỗi measurement giữ tên table riêng, trừ khi cần đổi tên để đáp ứng naming restrictions hoặc sửa schema. Khi đổi tên, lưu mapping để sửa query, dashboard và ứng dụng.

### 5.2. Kiểm tra tên measurement trước khi chuyển

Tên table trong InfluxDB 3 Enterprise phân biệt chữ hoa/chữ thường. Ưu tiên chữ ASCII, số, dấu gạch dưới và dấu gạch ngang; tên bắt đầu bằng chữ hoặc số. Tên có khoảng trắng, dấu chấm hoặc ký tự đặc biệt có thể gây khó khăn cho API và SQL.

| Measurement cũ | Table đích | Lý do |
|---|---|---|
| `sensor.temperature` | `sensor_temperature` | Tránh dấu chấm |
| `motor status` | `motor_status` | Tránh khoảng trắng |
| `HTTP-Requests` | `http_requests` | Chuẩn hóa chữ và quy ước |

Không đổi tên âm thầm. Cập nhật mapping manifest, truy vấn SQL/InfluxQL, dashboard và cấu hình Telegraf cùng một đợt cutover.

### 5.3. Không gộp các measurement khác schema một cách máy móc

Một table nên có các tag keys và field keys tương đối đồng nhất giữa các rows. Nếu gộp nhiều measurement không liên quan vào cùng một table, kết quả có thể là schema rộng và thưa với nhiều cột null.

| Measurement | Tags | Fields |
|---|---|---|
| `temperature` | `site`, `sensor_id` | `value`, `quality` |
| `motor_status` | `site`, `motor_id` | `rpm`, `running`, `fault_code` |

Hai loại dữ liệu có entity và field khác nhau; giữ hai tables giúp query dễ hiểu và schema gọn.

## 6. Ánh xạ tag sang tag column

### 6.1. Tag vẫn là metadata kiểu chuỗi

Tag keys và values trong line protocol tiếp tục trở thành tag columns/values. Ví dụ:

```text
temperature,site=plant-a,sensor_id=s-001,zone=north value=26.4 1700000000000000000
```

| Nguồn | Đích |
|---|---|
| Measurement `temperature` | Table `temperature` |
| Tag `site=plant-a` | Tag column `site`, value `plant-a` |
| Tag `sensor_id=s-001` | Tag column `sensor_id`, value `s-001` |
| Tag `zone=north` | Tag column `zone`, value `north` |
| Field `value=26.4` | Field column `value`, kiểu float |
| Timestamp | Cột `time` |

Tag phù hợp với thông tin nhận diện nguồn hoặc ngữ cảnh như `host`, `region`, `site`, `sensor_id`, `device_type` và `status_code`.

### 6.2. Không đổi tag thành field chỉ vì cardinality cao

InfluxDB 3 hỗ trợ tag value và series cardinality rất lớn; cardinality của tag value không còn tạo cùng kiểu penalty tổng thể như TSM. Tuy vậy, tag set vẫn là một phần primary key. Quá nhiều tag columns làm primary key phức tạp và có thể giảm hiệu năng sorting.

Hãy chọn tag cho thuộc tính nhận diện và thường dùng để filter/join; chọn field cho giá trị đo hoặc dữ liệu phân tích. Không đưa mọi giá trị động vào tag một cách tùy tiện.

### 6.3. Tag values phải là chuỗi

Trong line protocol, tag values luôn là string. Nếu nguồn v1/v2 có giá trị số được đặt ở tag, v3 vẫn lưu nó dưới dạng chuỗi. Nếu cần tính toán số học, cân nhắc đưa thuộc tính đó thành field sau khi đổi schema và tên cột một cách có chủ đích.

Ví dụ:

```text
# Tag: rack_id là metadata định danh
temperature,rack_id=12 value=25.1

# Field: rack_id là số liệu cần tính toán
temperature value=25.1,rack_id=12i
```

Hai cách biểu diễn không tương đương. Chọn một cách phù hợp với query và primary key trước khi ghi dữ liệu.

### 6.4. Tag keys của một table cần ổn định

Trong InfluxDB 3 Enterprise, tag columns của table là bất biến theo nghĩa không thể tùy ý chuyển tag hiện có thành field hoặc đổi kiểu của cột. Có thể bổ sung tag/field columns bằng schema evolution được hỗ trợ, nhưng không nên dựa vào việc thay đổi loại cột đã tồn tại.

Nếu nguồn có cùng một tên cột lúc là tag, lúc là field, phải đổi tên một phía trước khi import. Các tag bị thiếu ở một point có thể có giá trị null; tag value rỗng không hợp lệ trong line protocol, nên bỏ tag khỏi point thay vì gửi `key=`.

## 7. Ánh xạ field sang field column

### 7.1. Field là dữ liệu đo có kiểu

Ví dụ:

```text
temperature,site=plant-a,sensor_id=s-001 value=26.4,quality=98i,calibrated=true,unit="celsius" 1700000000000000000
```

| Field key | Giá trị | Kiểu cột |
|---|---:|---|
| `value` | `26.4` | `float64` |
| `quality` | `98i` | `int64` |
| `calibrated` | `true` | `bool` |
| `unit` | `"celsius"` | `string` |

Line protocol dùng số thực mặc định cho numeric literal; hậu tố `i` biểu thị integer có dấu và `u` biểu thị unsigned integer. Chuỗi phải đặt trong dấu ngoặc kép; boolean không đặt trong dấu ngoặc kép.

### 7.2. Chuẩn hóa kiểu dữ liệu trước khi import

Một field key nên có cùng ý nghĩa và kiểu dữ liệu nhất quán trong toàn bộ table. Nếu cùng field `value` lúc là số, lúc là chuỗi như `"N/A"`, hãy chuẩn hóa trước khi ghi:

- Chuyển giá trị lỗi thành null/không ghi field, hoặc
- Đổi field chuỗi sang tên khác như `value_text`, giữ `value` cho numeric, hoặc
- Tách dữ liệu khác kiểu thành table khác nếu chúng là hai loại thực thể khác nhau.

Không dùng string cho mọi field chỉ để tránh type conflict. Field numeric được lưu đúng kiểu giúp truy vấn, so sánh và tổng hợp hiệu quả hơn.

### 7.3. Tên tag và field không được trùng trong một table

TSM có thể cho phép một số schema cũ chứa tag và field trùng tên, nhưng InfluxDB 3 lưu chúng thành các cột duy nhất trong table. Nếu một table có tag `temp` và field `temp`, write bị từ chối do column conflict.

Ví dụ nguồn không hợp lệ:

```text
home,room=Kitchen,temp=F co=0i,hum=56.6,temp=71.0 1672531200000000000
```

Nếu tag và field đều tên `temp`, hãy đổi tên một bên, ví dụ:

```text
home,room=Kitchen,tempScale=F co=0i,hum=56.6,temp=71.0 1672531200000000000
```

Đổi tên ngay trên exported line protocol hoặc ở bước transform trước khi write. Ghi mapping cũ/mới để cập nhật truy vấn.

## 8. Timestamp và đơn vị thời gian

Timestamp nguồn tiếp tục là cột `time`. InfluxDB 3 lưu timestamp UTC với độ chính xác nano giây. Khi chuyển dữ liệu, giữ nguyên thời điểm đo thực tế và chỉ rõ precision của số timestamp.

| Nguồn timestamp | Precision |
|---|---|
| `1700000000` | seconds |
| `1700000000000` | milliseconds |
| `1700000000000000` | microseconds |
| `1700000000000000000` | nanoseconds |

Nếu gửi dữ liệu theo API v1/v2 compatibility, khai báo precision tương ứng. Với API v3, có thể chỉ rõ `precision=second`, `millisecond`, `microsecond` hoặc `nanosecond`; chế độ `auto` dựa trên độ lớn số timestamp.

Không nhân timestamp với 1.000.000.000 nếu nguồn đã là nanoseconds. Sai precision có thể đưa dữ liệu sang thời điểm khác nhiều năm, làm sai kết quả retention và query theo thời gian.

Ví dụ write với millisecond precision:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory_east&precision=millisecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a value=26.4 1700000000000"
```

Ví dụ write với nanosecond precision:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory_east&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a value=26.4 1700000000000000000"
```

## 9. Retention period khi chuyển đổi

### 9.1. Retention policy v1 thành database retention

RP duration được chuyển thành retention period của database đích. Nếu một database v1 có nhiều RPs với thời hạn khác nhau, tạo một database đích cho mỗi DB/RP combination để không làm thay đổi vòng đời dữ liệu.

### 9.2. Bucket retention v2 thành database retention

Một bucket v2 có retention period; khi ánh xạ bucket thành database, đặt database retention tương ứng. Nếu cần retention khác nhau cho từng measurement, Enterprise có table-level retention để ghi đè database retention.

### 9.3. Retention của table

Ví dụ database có retention 90 ngày nhưng table `debug_metrics` chỉ giữ 7 ngày:

```bash
influxdb3 create database --retention-period 90d factory_east
influxdb3 create table --database factory_east --tags host --fields value:float64 --retention-period 7d debug_metrics
```

Table-specific retention ghi đè database retention cho table đó. Những table khác trong database tiếp tục dùng 90 ngày.

### 9.4. Phân biệt thời hạn queryable và thời điểm xóa vật lý

Khi điểm dữ liệu vượt retention period, nó không còn được trả về trong query; việc dọn object khỏi storage diễn ra theo retention enforcement và compaction. Không dùng ngay dung lượng object store để kết luận retention chưa hoạt động.

## 10. Naming và giới hạn schema

### 10.1. Database names

Tên database Enterprise có giới hạn độ dài và ký tự. Dùng chữ ASCII, số, `_`, `-`; có thể dùng một dấu `/` để mã hóa RP v1. Không dùng khoảng trắng, dấu chấm hoặc ký tự đặc biệt. Tên database phân biệt hoa/thường.

Giới hạn tên database là tối đa 511 ký tự ASCII. Chỉ được có tối đa một dấu `/`; dấu này không được đứng đầu hoặc cuối tên. Vì vậy, khi ghép database và RP v1, hãy kiểm tra tổng độ dài và bảo đảm chỉ có đúng một delimiter.

| Hợp lệ | Không nên dùng |
|---|---|
| `factory_east` | `factory east` |
| `plant-metrics` | `plant.metrics` |
| `telegraf/autogen` | `telegraf/autogen/extra` |

Nếu tên DB/RP cũ quá dài hoặc chứa ký tự không hợp lệ, tạo tên database chuẩn hóa và giữ mapping rõ ràng.

### 10.2. Table names và column names

Table names, tag keys và field keys nên bắt đầu bằng chữ hoặc số; ưu tiên chữ/số, `_` và `-`. Tên table phân biệt hoa/thường. Tên cột không được trùng giữa tag và field trong cùng table.

Tránh đặt field/tag key là `time`; đây là tên cột timestamp đặc biệt.

### 10.3. Giới hạn số cột và số table

Trong InfluxDB 3 Enterprise, giới hạn mặc định được tài liệu hiện hành nêu:

- Tối đa 100 databases.
- Tối đa 10.000 tables trên toàn cluster.
- Tối đa 500 columns trong một table, tính cả cột `time`.

Một table vì vậy có tối đa 499 tag/field columns theo mặc định. Có thể cấu hình giới hạn, nhưng tăng quá cao có thể làm schema rộng và giảm hiệu năng. Trước migration, kiểm kê measurement có quá nhiều tag/field keys; cân nhắc chia nhóm field thành các tables logic thay vì tăng giới hạn vô điều kiện.

## 11. Chọn schema mode cho database đích

### 11.1. Implicit schema mode

Đây là mặc định. Khi write line protocol tham chiếu table hoặc column chưa có, InfluxDB 3 Enterprise tạo schema theo dữ liệu ghi vào. Cách này phù hợp khi muốn chuyển workload nhanh và schema đã được kiểm tra.

Ví dụ:

```bash
influxdb3 create database --retention-period 90d factory_east
```

Sau đó write line protocol vào database; table và columns được tạo từ measurement, tags và fields.

### 11.2. Explicit schema mode

Enterprise hỗ trợ explicit schema mode để khai báo database, tables và columns trước khi ghi. Write tham chiếu table/column chưa khai báo hoặc sai kiểu sẽ bị từ chối. Chế độ này phù hợp khi migration cần schema contract rõ ràng.

Ví dụ:

```bash
influxdb3 create database --schema-mode explicit --retention-period 90d factory_east
influxdb3 create table --database factory_east --tags site,sensor_id --fields value:float64,quality:int64 temperature
```

Schema mode được chọn lúc tạo database và không thể đổi sau đó. Core không hỗ trợ explicit schema mode; bài này tập trung Enterprise. Trên cluster Enterprise 3.12, catalog phải commit feature level 3.12 trước khi tạo explicit database; bảo đảm mọi node đã nâng cấp theo yêu cầu trước khi bật.

### 11.3. Schema evolution có giới hạn

Enterprise cho phép thêm tag/field columns bằng `influxdb3 update table`. Schema evolution là add-only: không thể xóa, đổi tên hoặc đổi kiểu một column đã tồn tại. Vì vậy, sửa schema nguồn sau khi import thường cần tạo table/database mới và migrate lại dữ liệu theo mapping mới.

## 12. Chuẩn bị bảng ánh xạ trước khi migrate

Đừng bắt đầu export khi chưa có mapping manifest. Một manifest tối thiểu nên có:

| Trường | Ý nghĩa |
|---|---|
| Source product/version | InfluxDB 1.x hoặc 2.x và release cụ thể |
| Source organization | Organization v2 nếu có |
| Source database/bucket | Database v1 hoặc bucket v2 |
| Source retention policy | RP v1 nếu có |
| Target database | Tên database v3 |
| Source measurement | Tên measurement nguồn |
| Target table | Tên table đích |
| Tag mapping | Tag keys cũ và tên mới nếu đổi |
| Field mapping | Field keys, kiểu dữ liệu và chuyển đổi |
| Timestamp precision | `s`, `ms`, `us` hoặc `ns` |
| Retention | Duration nguồn và retention period đích |
| Exceptions | Tên xung đột, kiểu dữ liệu lệch, field cần tách |

Ví dụ mapping:

| Nguồn | Đích |
|---|---|
| v2 org `factory-east` | Prefix trong naming manifest |
| v2 bucket `telemetry` | database `factory-east-telemetry` |
| measurement `temperature` | table `temperature` |
| tag `site`, `sensor_id` | tag columns `site`, `sensor_id` |
| field `temp_c` | field `temp_c:float64` |
| field `quality` | field `quality:int64` |
| bucket retention 90d | database retention `90d` |

## 13. Quy trình migration từ InfluxDB 1.x

### 13.1. Kiểm kê database và RP

Liệt kê database, retention policies, measurements, tag keys, field keys, field types và thời gian dữ liệu. Mỗi DB/RP combination cần có một database đích nếu phải giữ riêng retention hoặc InfluxQL compatibility.

Kiểm tra schema có tag/field trùng tên và measurement có quá nhiều cột. Sửa trước khi export; đừng chờ write lỗi ở đích mới phát hiện.

### 13.2. Export line protocol

Dùng `influx_inspect export` của InfluxDB 1.x để xuất dữ liệu. Nên export từng database/RP combination thành file riêng:

```bash
influx_inspect export -lponly -database plant_metrics -retention autogen -out plant_metrics_autogen.lp
```

`-lponly` xuất line protocol mà không kèm DDL/DML InfluxQL. Với data directory hoặc WAL directory không ở vị trí mặc định, chỉ định `-datadir` và `-waldir` theo hướng dẫn của v1.

### 13.3. Tạo database đích

Nếu RP `autogen` không hết hạn:

```bash
influxdb3 create database --retention-period none plant_metrics/autogen
```

Nếu RP `short_7d` giữ 7 ngày:

```bash
influxdb3 create database --retention-period 7d plant_metrics/short_7d
```

### 13.4. Import line protocol

Ghi dữ liệu vào database đích bằng native v3 write API:

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=plant_metrics/autogen&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-binary @plant_metrics_autogen.lp
```

Đặt precision khớp với timestamp trong file. Nếu export chứa seconds, dùng `precision=second`; nếu chứa milliseconds, dùng `precision=millisecond`. Không mặc định mọi file export đều dùng nanoseconds nếu chưa xác minh.

Nếu file lớn, chia theo khoảng thời gian hoặc batch để kiểm soát bộ nhớ, retry và tiến độ. Ghi nhận batch/time range đã import để có thể tiếp tục mà không ghi lặp dữ liệu một cách thiếu kiểm soát.

## 14. Quy trình migration từ InfluxDB 2.x

### 14.1. Lập mapping organization/bucket

Liệt kê organizations, bucket names/IDs, retention period, measurements và schema của từng bucket. Tạo database name duy nhất cho mỗi bucket cần chuyển. Nếu hai organizations có bucket cùng tên, đưa organization vào tên database hoặc quy tắc định danh đích.

### 14.2. Chọn cách chuyển dữ liệu

Có ba hướng thường dùng:

1. **Import plugin của Enterprise:** plugin chính thức có thể nhập từ InfluxDB v1/v2/v3, lấy mẫu để chọn batch size, theo dõi tiến độ, pause/resume, phát hiện xung đột tag/field và xử lý lỗi kiểu dữ liệu. Tài liệu plugin nêu yêu cầu InfluxDB 3 Enterprise 3.8.2 trở lên; kiểm tra plugin/version được cài trong deployment trước khi dùng.
2. **Export rồi write line protocol:** đọc dữ liệu nguồn theo các khoảng thời gian, serialize thành line protocol và ghi vào database đích. Cách này dễ kiểm soát transform và mapping.
3. **Dual-write workload:** cho ứng dụng/Telegraf ghi đồng thời đến nguồn v2 và đích v3 trong giai đoạn chuyển tiếp; dùng để chuyển luồng dữ liệu mới, không thay thế bước backfill lịch sử.

Không nhầm compatibility write API với một lệnh tự động copy bucket history. `/api/v2/write` chỉ nhận dữ liệu được client gửi đến; nó không tự đọc toàn bộ bucket cũ.

### 14.3. Ghi workload v2 hiện có vào database v3

InfluxDB 3 Enterprise hỗ trợ v2-compatible endpoint `/api/v2/write`. Tham số `bucket` nhận tên database đích:

```bash
curl --request POST "http://localhost:8181/api/v2/write?bucket=factory-east-telemetry&precision=ns" --header "Authorization: Bearer DATABASE_TOKEN" --header "Content-Type: text/plain; charset=utf-8" --data-binary "temperature,site=plant-a,sensor_id=s-001 temp_c=26.4 1700000000000000000"
```

Với Telegraf v2 output plugin:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb3.example.internal:8181"]
  token = "DATABASE_TOKEN_FROM_SECRET_STORE"
  organization = ""
  bucket = "factory-east-telemetry"
```

Trong cấu hình này, `organization` để chuỗi rỗng; `bucket` là tên database v3. Không đặt tên bucket nguồn nếu mapping manifest đã đổi tên sang database đích.

### 14.4. Giữ tương thích với workload v1

InfluxDB 3 Enterprise có v1-compatible `/write` endpoint và hỗ trợ InfluxQL qua `/query`. Với client v1, dùng convention DBRP `database_name/retention_policy_name` để xác định database đích và giữ cách gọi cũ trong phạm vi compatibility API hỗ trợ.

Nếu viết workload mới, ưu tiên `/api/v3/write_lp`; nếu chuyển workload v1/v2 hiện có, chọn `/write` hoặc `/api/v2/write` tương ứng. Compatibility API giúp giảm thay đổi client nhưng không bảo đảm mọi hành vi query của phiên bản cũ được hỗ trợ nguyên vẹn.

## 15. Ví dụ hoàn chỉnh: bucket telemetry sang database/table

Giả sử bucket v2 `telemetry` chứa measurement `temperature` với tags `site`, `sensor_id`, `zone`; fields `temp_c` (float), `humidity` (float), `quality` (integer), `calibrated` (boolean); timestamp nanoseconds và retention 90 ngày.

### 15.1. Tạo database và table

```bash
influxdb3 create database --retention-period 90d factory-east-telemetry
influxdb3 create table --database factory-east-telemetry --tags site,sensor_id,zone --fields temp_c:float64,humidity:float64,quality:int64,calibrated:bool temperature
```

Đặt tag được query thường xuyên lên trước trong danh sách tag của lần tạo/ghi đầu tiên. Trong Enterprise, thứ tự cột được xác định bởi lần ghi đầu tiên và không thể sắp xếp lại sau đó.

### 15.2. Ghi dữ liệu

```bash
curl --request POST "http://localhost:8181/api/v3/write_lp?db=factory-east-telemetry&precision=nanosecond" --header "Authorization: Bearer DATABASE_TOKEN" --data-raw "temperature,site=plant-a,sensor_id=s-001,zone=north temp_c=26.4,humidity=61.2,quality=98i,calibrated=true 1700000000000000000"
```

### 15.3. Kiểm tra table và columns

```sql
SHOW TABLES;
SHOW COLUMNS IN temperature;
```

Có thể kiểm tra bằng HTTP SQL API:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer DATABASE_TOKEN" --data-urlencode "db=factory-east-telemetry" --data-urlencode "q=SHOW COLUMNS IN temperature"
```

### 15.4. Truy vấn dữ liệu sau migration

```sql
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    humidity,
    quality,
    calibrated
FROM temperature
WHERE time >= now() - INTERVAL '1 day'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 100;
```

Tên tag và field trong kết quả vẫn có thể giữ nguyên để giảm thay đổi query; thay đổi chủ yếu là database/bucket scope và measurement/table naming.

## 16. Tag order, schema homogeneity và hiệu năng

### 16.1. Sắp xếp tag theo query priority

Lần write đầu tiên vào table quyết định thứ tự cột vật lý. Cột xuất hiện sớm hơn thường được filter/truy cập nhanh hơn. Nếu query phổ biến lọc theo `region`, sau đó `host`, hãy đặt `region` trước `host` trong schema/first write.

Thứ tự cột không thể đổi sau khi tạo. Tag column thêm sau được đặt ở cuối. Hãy chốt mapping tag và query pattern trước khi import dữ liệu lớn.

### 16.2. Tránh schema quá rộng và schema thưa

Một table có quá nhiều tag/field columns làm tăng chi phí ingest, sorting và query. Schema thưa xuất hiện khi các point trong cùng table dùng các bộ tag/field keys khác nhau hoặc ghi từng field ở các timestamp khác nhau. Các rows có nhiều null columns làm tăng công việc của query engine.

Trước migration, so sánh schema của các producers cùng ghi vào một measurement. Chuẩn hóa tên tag, field và type; nếu hai producer thực sự có schema khác nhau, cân nhắc hai tables. Đừng tạo một tag key cho từng thuộc tính động.

### 16.3. Không nhầm cardinality với số lượng cột

InfluxDB 3 xử lý tag value cardinality lớn tốt hơn TSM, nhưng table vẫn có giới hạn tổng số columns và primary key phức tạp nếu có quá nhiều tag columns. Một tag key có hàng triệu giá trị không giống với việc tạo hàng triệu tag keys.

## 17. Query và ứng dụng sau khi đổi mô hình

### 17.1. SQL và InfluxQL

InfluxDB 3 Enterprise hỗ trợ SQL và InfluxQL. SQL truy vấn table như relational table:

```sql
SELECT time, site, temp_c
FROM temperature
WHERE site = 'plant-a';
```

InfluxQL vẫn hữu ích cho workload v1 compatibility. Khi dùng InfluxQL, đảm bảo tên database tuân theo DBRP convention nếu query cần database/RP mapping.

### 17.2. Flux cần được chuyển đổi

Không coi Flux query của v2 là truy vấn chạy nguyên trạng trên InfluxDB 3 Enterprise. Khi chuyển từ workload phụ thuộc Flux, lập danh sách query, dashboard và task; chuyển sang SQL hoặc InfluxQL theo chức năng cần dùng và kiểm thử kết quả.

### 17.3. Cập nhật ứng dụng và dashboard

Sau khi đổi database/table:

- Thay bucket parameter bằng database đích trong v2-compatible writes.
- Thay measurement nếu table đã được chuẩn hóa tên.
- Cập nhật tag/field keys đã đổi tên.
- Cập nhật query language và endpoint.
- Cập nhật token/permission cho database mới.
- Cập nhật retention assumptions trong dashboard và alert.

Compatibility API giảm công sức chuyển client, nhưng không tự động sửa dashboard, Flux scripts, tasks, Kapacitor jobs hoặc chính sách quyền.

## 18. Kiểm chứng dữ liệu sau migration

Không kết luận thành công chỉ vì write trả HTTP 204. Hãy so sánh nguồn và đích theo cùng phạm vi thời gian:

1. Số lượng database/bucket hoặc DB/RP combinations.
2. Số lượng measurements/tables.
3. Tag keys, field keys và data types.
4. Timestamp min/max theo từng table.
5. Row/point counts theo các time windows.
6. Giá trị mẫu ở những tag sets và timestamp đã chọn.
7. Query tổng hợp quan trọng: count, min, max, mean/sum.
8. Retention period và dữ liệu ở ranh giới hết hạn.
9. Query latency và lỗi type/schema.

Ví dụ kiểm tra timestamp range:

```sql
SELECT
    MIN(time) AS first_point,
    MAX(time) AS last_point,
    COUNT(*) AS rows
FROM temperature;
```

Kiểm tra phân bố theo site:

```sql
SELECT site, COUNT(*) AS rows
FROM temperature
WHERE time >= now() - INTERVAL '7 days'
GROUP BY site
ORDER BY rows DESC;
```

Nếu row counts khác nhau, kiểm tra duplicate points, tag set, timestamp precision, retention và batch export range trước khi kết luận dữ liệu bị mất.

## 19. Các lỗi migration thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Database đích không thấy table | Measurement chưa được ghi hoặc table name đã đổi | Kiểm tra line protocol và mapping manifest |
| Write báo column conflict | Tag key và field key trùng tên | Đổi tên một phía trước khi import |
| Write bị reject vì type | Một field key có nhiều kiểu trong nguồn | Chuẩn hóa type hoặc tách table |
| Table có nhiều cột null | Producers ghi bộ tag/field keys khác nhau | Chuẩn hóa schema hoặc tách tables |
| Dữ liệu xuất hiện ở thời điểm sai | Timestamp precision bị khai báo sai | Xác minh đơn vị nguồn và chỉ rõ precision |
| Dữ liệu cũ không query được | Retention đích ngắn hơn nguồn hoặc dùng `0d` thay cho `none` | Kiểm tra retention period |
| InfluxQL không tìm thấy DB/RP | Database name không theo DBRP convention | Dùng `database_name/retention_policy_name` |
| V2 write API báo database/bucket không tồn tại | `bucket` gửi tên bucket cũ thay vì database đích hoặc token thiếu quyền | Dùng target database name và database write token |
| Table name không hợp lệ | Measurement có ký tự không được hỗ trợ hoặc tên reserved | Đổi tên table và transform line protocol |
| Duplicate writes cho cùng time/tag trả giá trị không ổn định | Dữ liệu backfill và live write ghi cùng identity nhưng field khác | Kiểm soát cutover hoặc dùng timestamp duy nhất |
| Query Flux không chạy | InfluxDB 3 không hỗ trợ workload Flux như v2 | Chuyển query sang SQL hoặc InfluxQL |

## 20. Bài thực hành

### Bài A — Ánh xạ bucket v2

Một organization có bucket `factory_metrics`, retention 30 ngày, chứa measurement `cpu` và `memory`. Đề xuất mapping.

**Đáp án:** Tạo database v3 duy nhất, ví dụ `factory_metrics`, retention `30d`; tạo tables `cpu` và `memory`; giữ tag/field/time tương ứng.

### Bài B — Ánh xạ DB/RP v1

Database v1 `sensors` có RP `autogen` không hết hạn và RP `7d` giữ 7 ngày. Nên tạo mấy database v3?

**Đáp án:** Hai database: `sensors/autogen` với retention `none` và `sensors/7d` với retention `7d`. Mỗi database có thể chứa tables tương ứng với measurements nguồn.

### Bài C — Xử lý tên tag/field trùng

Measurement có tag `temp=F` và field `temp=72.0`. Điều gì xảy ra khi ghi vào InfluxDB 3?

**Đáp án:** Write bị từ chối do tag/field cùng tên trong một table. Đổi tên một phía, ví dụ tag thành `temp_unit`, rồi cập nhật mapping và query.

### Bài D — Phân loại tag và field

Một point có `sensor_id`, `region`, `temperature`, `battery_voltage`. Hãy phân loại.

**Đáp án:** `sensor_id` và `region` là tag; `temperature` và `battery_voltage` là field; timestamp là `time`.

### Bài E — Retention vô hạn

Nguồn v1 dùng RP duration `0` để giữ dữ liệu vô hạn. Giá trị nào cần đặt ở InfluxDB 3?

**Đáp án:** Dùng `none` hoặc để retention mặc định không hết hạn. Không dùng `0d`, vì giá trị này đánh dấu dữ liệu hết hạn ngay.

## 21. Checklist cutover

- [ ] Đã kiểm kê toàn bộ organization/bucket hoặc database/RP combinations.
- [ ] Đã lập mapping manifest database/table/tag/field.
- [ ] Đã giải quyết tên database/table không hợp lệ.
- [ ] Đã giải quyết tag/field keys trùng tên.
- [ ] Đã chuẩn hóa field types.
- [ ] Đã kiểm tra số columns mỗi table và tránh wide schema.
- [ ] Đã chọn tag columns và thứ tự tag theo query priority.
- [ ] Đã chuyển retention duration sang database/table retention period.
- [ ] Đã dùng `none` cho retention vô hạn.
- [ ] Đã tạo database và schema trước khi bulk import nếu cần explicit mode.
- [ ] Đã xác định timestamp precision.
- [ ] Đã export/import theo batch có checkpoint và retry.
- [ ] Đã kiểm soát duplicate points giữa backfill và live writes.
- [ ] Đã cập nhật Telegraf/client endpoint và database name.
- [ ] Đã chuyển Flux queries sang SQL hoặc InfluxQL.
- [ ] Đã xác minh SHOW TABLES/SHOW COLUMNS và dữ liệu thực tế.
- [ ] Đã so sánh timestamp range, counts và query results.
- [ ] Đã thử cutover/rollback trong môi trường kiểm thử.

## 22. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — database, table, tag, field, primary key, column order và schema restrictions.
2. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/) — bucket/database equivalence, retention và database/table limits.
3. [InfluxDB 3 Enterprise — Create a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/create/) — database naming và InfluxQL DBRP naming convention.
4. [InfluxDB 3 Enterprise — Manage tables](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/) — measurement/table mapping và quản lý schema.
5. [InfluxDB 3 Enterprise — Line protocol reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — table, tag set, field set, timestamp và data types.
6. [InfluxDB 3 Enterprise — Compatibility APIs](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/compatibility-apis/) — `/write`, `/api/v2/write`, bucket-to-database mapping và Telegraf.
7. [InfluxDB 3 Enterprise — v3 write API](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/v3-write-lp/) — native line protocol write và timestamp precision.
8. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — implicit/explicit schema, add-only evolution và type validation.
9. [InfluxDB 3 Enterprise — Information schema](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/information-schema/) — `SHOW TABLES`, `SHOW COLUMNS` và metadata queries.
10. [InfluxDB 3 Clustered — Migrate data from InfluxDB 1.x](https://docs.influxdata.com/influxdb3/clustered/guides/migrate-data/migrate-1x-to-clustered/) — export line protocol, DB/RP mapping và xử lý duplicate tag/field names trước migration.
11. [InfluxDB 3 Enterprise — Import plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/import/) — nhập dữ liệu từ InfluxDB v1/v2/v3, batch, progress, pause/resume và conflict handling.
12. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention precedence và giá trị `none`.
13. [InfluxDB 3 Enterprise — Naming restrictions and conventions](https://docs.influxdata.com/influxdb3/enterprise/reference/naming-restrictions/) — database/table/tag/field naming, giới hạn 511 ký tự và DB/RP slash convention.

**Ghi nhớ:** Bucket v2 trở thành database; measurement trở thành table; tag trở thành tag column; field trở thành typed field column; timestamp trở thành `time`. Với v1, mỗi DB/RP combination cần được ánh xạ riêng nếu phải giữ ranh giới retention hoặc InfluxQL compatibility. Hãy chốt schema, retention, tên và timestamp precision trước khi import; sau đó kiểm chứng cả cấu trúc lẫn dữ liệu bằng query thực tế.
