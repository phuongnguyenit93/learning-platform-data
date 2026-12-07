# Phân biệt metadata trong InfluxDB 1.x với InfluxDB 2.x

> **Chương:** Bộ máy TSM (1.x/2.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Bài này so sánh cách InfluxDB 1.x và InfluxDB 2.x tổ chức, quản lý và khám phá metadata. Trọng tâm gồm hai lớp cần phân biệt: metadata quản trị lưu trữ và truy cập (database, retention policy, organization, bucket, user, token) và metadata mô tả schema chuỗi thời gian (measurement, series, tag key/value, field key/type).

Điểm thay đổi lớn nhất giữa hai thế hệ nằm ở lớp quản trị. InfluxDB 1.x đặt dữ liệu trong database và retention policy; InfluxDB 2.x tổ chức tài nguyên theo organization và bucket, đồng thời dùng API token để kiểm soát quyền truy cập. Tuy nhiên, mô hình point cơ bản vẫn quen thuộc: measurement, tags, fields và timestamp. Một hệ thống nâng cấp từ 1.x lên 2.x không cần hiểu bucket như một loại measurement mới; bucket là phạm vi lưu trữ và retention ở lớp cao hơn.

Bài tập trung vào InfluxDB OSS 1.x và OSS 2.x theo mô hình TSM. Không đồng nhất metadata quản trị với file TSM/TSI trên đĩa: TSM/TSI là lớp lưu trữ và chỉ mục, còn database/RP hoặc organization/bucket là các khái niệm quản lý mà operator và client nhìn thấy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt metadata quản trị với schema metadata của measurement và series.
2. Giải thích cấu trúc database → retention policy → measurement trong InfluxDB 1.x.
3. Giải thích organization → bucket và retention period trong InfluxDB 2.x.
4. Nhận diện những thành phần không đổi: measurement, tag, field, timestamp và series identity.
5. Dùng các lệnh InfluxQL SHOW để khám phá metadata trong 1.x.
6. Dùng CLI, HTTP API và Flux schema package để khám phá metadata trong 2.x.
7. Phân biệt retention policy độc lập với retention period của bucket.
8. Hiểu DBRP mapping và cách ánh xạ một database có nhiều retention policy sang 2.x.
9. Tránh các lỗi thường gặp khi di trú, cấp quyền và kiểm tra schema.

## 2. Metadata có hai lớp khác nhau

### 2.1. Metadata quản trị (administrative metadata)

Đây là thông tin dùng để tổ chức nơi lưu dữ liệu, vòng đời dữ liệu và quyền truy cập.

| Nhóm | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Phạm vi lưu trữ logic | Database | Bucket thuộc một organization |
| Chính sách lưu giữ | Retention policy (RP) gắn với database | Retention period cấu hình trên bucket |
| Phạm vi người dùng | User và grants | Organization, user, authorization/token |
| Quyền truy cập dữ liệu | Grants trên database | Token có quyền read/write đối với resource |
| Tương thích API cũ | InfluxQL /query, /write | API v1-compatible cộng DBRP mapping |
| Công cụ quản trị | influx CLI 1.x, HTTP API, InfluxQL | influx CLI 2.x, /api/v2/*, UI |

Trong 1.x, database là vùng chứa logic cho measurement và các retention policy. Trong 2.x, organization gom nhóm user, bucket và tài nguyên như dashboard/task; bucket là nơi ghi dữ liệu và có retention period riêng.

### 2.2. Schema metadata (data-schema metadata)

Schema metadata mô tả cấu trúc chuỗi thời gian bên trong phạm vi lưu trữ.

| Thành phần | Ý nghĩa |
| --- | --- |
| Measurement | Tên nhóm dữ liệu logic, ví dụ cpu, temperature, http_requests |
| Tag key | Tên thuộc tính metadata được index, ví dụ host, region, device_id |
| Tag value | Giá trị string của tag, ví dụ api-01, hcm, sensor-17 |
| Field key | Tên phép đo hoặc giá trị, ví dụ usage_user, temp_c, requests_total |
| Field value | Giá trị thực tế của field; có thể là số, string hoặc boolean theo quy tắc kiểu dữ liệu |
| Series | Một measurement kết hợp với một tag set cụ thể |
| Timestamp | Thời điểm của point |

Các thành phần schema này không biến mất khi chuyển từ 1.x sang 2.x. Cách khám phá schema thay đổi theo query language/API, nhưng ý nghĩa measurement/tag/field vẫn là nền tảng của dữ liệu.

### 2.3. Đừng nhầm metadata với data point

Một point ví dụ trong line protocol:

~~~text
cpu,host=api-01,region=hcm usage_user=12.5,usage_system=3.2 1700000000000000000
~~~

Phân tích:

- Measurement: cpu.
- Tag keys: host, region.
- Tag values: api-01, hcm.
- Field keys: usage_user, usage_system.
- Field values: 12.5, 3.2.
- Timestamp: 1700000000000000000 (nanosecond nếu write precision là ns).

Series identity được tạo bởi measurement và tag set. Timestamp phân biệt các point theo thời gian; field values là payload đo lường của point. Tag thường được index để lọc/group nhanh; field dùng lưu giá trị quan sát và không được index như tag.

Một series ví dụ là:

~~~text
cpu,host=api-01,region=hcm
~~~

Nếu thêm host=api-02, đó là series khác. Nếu chỉ thay đổi usage_user từ 12.5 thành 18.0 ở timestamp khác, vẫn là cùng series.

### 2.4. Cùng một schema có thể nằm trong các phạm vi quản trị khác nhau

Cùng point cpu,host=api-01 usage_user=12.5 ... có thể được ghi vào:

- InfluxDB 1.x: database telegraf, retention policy autogen.
- InfluxDB 2.x: organization platform, bucket telegraf-autogen.

Measurement, tags, fields và timestamp không cần đổi chỉ vì database/RP được thay bằng bucket. Phần phải ánh xạ là phạm vi lưu trữ và quyền truy cập.

## 3. InfluxDB 1.x: database và retention policy

### 3.1. Cấu trúc quản trị

Trong InfluxDB 1.x, cấu trúc logic thường được hiểu như sau:

~~~text
InfluxDB instance
  └── Database: telegraf
       ├── Retention policy: autogen
       │    ├── Measurement: cpu
       │    ├── Measurement: mem
       │    └── Measurement: disk
       └── Retention policy: downsampled_daily
            ├── Measurement: cpu
            └── Measurement: mem
~~~

Một database có thể có nhiều retention policy. Mỗi RP quy định thời gian giữ dữ liệu, shard group duration, replication factor và việc RP đó có phải mặc định hay không. Khi query/write không chỉ rõ RP, InfluxDB sử dụng RP mặc định của database.

Ví dụ một database có hai RP:

~~~sql
CREATE DATABASE "telegraf";

CREATE RETENTION POLICY "autogen"
ON "telegraf"
DURATION INF
REPLICATION 1
SHARD DURATION 7d
DEFAULT;

CREATE RETENTION POLICY "downsampled_daily"
ON "telegraf"
DURATION 365d
REPLICATION 1
SHARD DURATION 30d;
~~~

autogen giữ dữ liệu vô thời hạn trong ví dụ; downsampled_daily giữ tối đa 365 ngày. Tên RP không phải retention duration: autogen là tên policy, còn DURATION INF mới mô tả thời gian giữ.

### 3.2. Database và RP tham gia vào ngữ cảnh query/write

Trong InfluxQL, có thể chọn database bằng USE trong CLI hoặc tham số db trong HTTP API. Retention policy có thể được chỉ rõ bằng cú pháp measurement đầy đủ:

~~~sql
SELECT MEAN("usage_user")
FROM "telegraf"."autogen"."cpu"
WHERE time > now() - 1h
GROUP BY time(5m);
~~~

Dạng đầy đủ là database.retention_policy.measurement. Nếu dùng FROM cpu mà không chỉ rõ RP, query sử dụng RP mặc định theo database context.

RP là một phần của đường dẫn lưu trữ, không phải một tag hoặc measurement. Hai RP có thể chứa cùng measurement và tag set nhưng có thời gian lưu giữ khác nhau.

### 3.3. Metadata người dùng và quyền truy cập

Trong 1.x, user được xác thực bằng username/password nếu authentication được bật. Grants gắn quyền vào database:

~~~sql
SHOW USERS;
SHOW GRANTS FOR "telegraf_writer";

GRANT READ ON "telegraf" TO "dashboard_reader";
GRANT WRITE ON "telegraf" TO "telegraf_writer";
~~~

Quyền thường được cấp theo database; không có lớp organization/bucket/token như mô hình native của 2.x. Một số triển khai 1.x có authentication tắt theo cấu hình, do đó phải xác minh auth-enabled và chính sách bảo vệ HTTP endpoint thay vì giả định mọi instance đều yêu cầu đăng nhập.

## 4. Khám phá schema metadata bằng InfluxQL trong 1.x

### 4.1. Liệt kê database và retention policy

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telegraf";
~~~

SHOW DATABASES liệt kê database mà tài khoản được phép nhìn thấy. SHOW RETENTION POLICIES cho biết tên, duration, shard group duration, replication factor và policy mặc định.

Ví dụ output rút gọn:

~~~text
name      duration   shardGroupDuration   replicaN   default
----      --------   ------------------   --------   -------
autogen   0s         168h                  1          true
archive   365d       720h                  1          false
~~~

Duration 0s trong output retention policy biểu thị không giới hạn thời gian giữ. Hãy phân biệt duration của RP với shardGroupDuration: một cái là vòng đời dữ liệu, cái còn lại là phạm vi thời gian mà một shard group bao phủ.

### 4.2. Liệt kê measurement

~~~sql
SHOW MEASUREMENTS ON "telegraf";

SHOW MEASUREMENTS ON "telegraf"
WITH MEASUREMENT =~ /^cpu/;
~~~

Lệnh này giúp xác định các measurement đang có trong database. Measurement là tên logic, không phải danh sách field và tag. Có thể dùng điều kiện regex hoặc điều kiện tag để thu hẹp kết quả.

### 4.3. Liệt kê series

~~~sql
SHOW SERIES ON "telegraf"
FROM "cpu"
LIMIT 10;
~~~

SHOW SERIES trả về series key, tức measurement cùng tag set. Đây là cách nhìn trực tiếp các tổ hợp tag đang tạo ra series. Cần lưu ý: tài liệu InfluxDB 1.x quy định SHOW SERIES chỉ trả series trong retention policy mặc định của database; nếu database không có RP mặc định, truy vấn này có thể thất bại.

Không nên chạy SHOW SERIES không giới hạn trên database có cardinality lớn trong giờ cao điểm. Kết quả có thể rất lớn và không cần thiết nếu mục tiêu chỉ là xem một measurement/tag cụ thể.

### 4.4. Liệt kê tag keys và tag values

~~~sql
SHOW TAG KEYS ON "telegraf" FROM "cpu";

SHOW TAG VALUES
ON "telegraf"
FROM "cpu"
WITH KEY = "host";
~~~

Lệnh đầu cho biết các tag key như host, region, cpu. Lệnh thứ hai liệt kê các giá trị của tag key host, ví dụ api-01, api-02.

Có thể lọc thêm tag values để kiểm tra một vùng cụ thể:

~~~sql
SHOW TAG VALUES
ON "telegraf"
FROM "cpu"
WITH KEY = "host"
WHERE "region" = 'hcm';
~~~

Tag values là metadata dùng phân loại series. Nếu một tag key nhận giá trị duy nhất cho từng request hoặc từng UUID, số series có thể tăng rất nhanh. Khi khám phá metadata, cần xem cả số lượng tag values chứ không chỉ tên tag key.

### 4.5. Liệt kê field keys và kiểu dữ liệu

~~~sql
SHOW FIELD KEYS ON "telegraf" FROM "cpu";
~~~

Ví dụ output:

~~~text
name: cpu
fieldKey       fieldType
--------       ---------
usage_user     float
usage_system   float
usage_idle     float
process_count  integer
~~~

SHOW FIELD KEYS giúp phát hiện field name và kiểu dữ liệu. Trong InfluxDB 1.x, cùng field key có thể có kiểu khác nhau giữa các shard. Metadata query có thể liệt kê nhiều kiểu cho một field key; đừng giả định chỉ có một kiểu trên toàn database nếu dữ liệu đã tồn tại lâu hoặc ingest từng ghi sai kiểu.

### 4.6. Giới hạn khi đọc metadata theo thời gian

Một số meta query có thể lọc theo thời gian ở mức shard. Kết quả do đó có độ hạt xấp xỉ shard group duration, không nhất thiết là một ranh giới chính xác theo từng giây. SHOW MEASUREMENTS cũng không hỗ trợ lọc theo time theo cùng cách. Khi điều tra schema lịch sử, hãy xem shard group duration và thời gian tồn tại của dữ liệu.

## 5. InfluxDB 2.x: organization và bucket

### 5.1. Cấu trúc quản trị

Trong InfluxDB 2.x, organization là workspace gom nhóm user và tài nguyên. Bucket là nơi lưu dữ liệu, đồng thời mang retention period:

~~~text
InfluxDB instance
  └── Organization: platform
       ├── Bucket: telegraf-live (retention 30d)
       │    ├── Measurement: cpu
       │    ├── Measurement: mem
       │    └── Measurement: disk
       ├── Bucket: telegraf-archive (retention 365d)
       │    ├── Measurement: cpu
       │    └── Measurement: mem
       └── Bucket: _monitoring
~~~

Một organization có thể sở hữu nhiều bucket. Một bucket có một retention period áp dụng cho dữ liệu trong bucket đó. Nếu cần hai nhóm dữ liệu cùng measurement nhưng có vòng đời khác nhau, thường tạo hai bucket riêng.

Organization không phải database và bucket không phải measurement:
- Organization xác định phạm vi quản trị, thành viên và tài nguyên.
- Bucket xác định nơi ghi dữ liệu và retention period.
- Measurement vẫn là tên nhóm point nằm bên trong bucket.

### 5.2. Retention period thay cho retention policy

Trong 1.x, một database có thể có nhiều RP độc lập. Trong 2.x, thời gian giữ dữ liệu được cấu hình trực tiếp trên từng bucket. Ví dụ:

~~~text
Organization: platform
  Bucket: metrics-raw          retention: 30d
  Bucket: metrics-downsampled  retention: 365d
  Bucket: audit-events         retention: 0 (infinite)
~~~

Retention period là thuộc tính bucket, không còn là một đối tượng RP riêng mà người quản trị tạo bằng CREATE RETENTION POLICY. 0 biểu thị retention vô hạn trong API bucket; các khoảng retention hữu hạn phải tuân theo giới hạn tối thiểu của phiên bản/dịch vụ đang dùng.

### 5.3. User và API token

InfluxDB 2.x yêu cầu xác thực. User là thành viên/owner trong organization; API token đại diện quyền truy cập API/CLI với tập quyền read/write cho resource cụ thể.

Ví dụ, một token có thể chỉ được đọc bucket metrics-raw, token khác chỉ được ghi vào bucket metrics-raw. Tách token theo workload giúp thu hồi hoặc giới hạn quyền mà không phải chia sẻ một credential quản trị toàn instance.

Không đồng nhất token với bucket:
- Bucket là tài nguyên chứa dữ liệu.
- Token là credential xác thực và ủy quyền.
- Organization là phạm vi mà tài nguyên và thành viên được nhóm lại.

Token được tạo với quyền cụ thể; khi cần thay đổi quyền, thường phải tạo authorization mới với tập permission phù hợp và thay credential ở client. Không nhúng token thật vào tài liệu, log hoặc repository.


## 6. Khám phá metadata quản trị trong InfluxDB 2.x

### 6.1. Liệt kê organization

Dùng Influx CLI:

~~~bash
influx org list
~~~

Hoặc gọi HTTP API:

~~~http
GET /api/v2/orgs
Authorization: Token <API_TOKEN>
~~~

Kết quả organization có ID, name, trạng thái và liên kết tới các resource. API có phân trang; nếu instance có nhiều organization, cần đọc tiếp các trang thay vì giả định một response luôn chứa toàn bộ kết quả.

Organization là phạm vi mà bucket, user và một số tài nguyên được nhóm lại. Trong OSS, operator token có thể xem resource ở nhiều organization; token thông thường bị giới hạn theo quyền của nó.

Lệnh `influx org list` thường cần operator token để liệt kê organization trên toàn instance. Một token chỉ thuộc phạm vi organization thông thường có thể chỉ nhìn thấy organization mà nó được cấp quyền; kết quả ít hơn kỳ vọng không tự chứng minh instance chỉ có một organization.

### 6.2. Liệt kê bucket và retention

~~~bash
influx bucket list --org platform
~~~

API tương ứng:

~~~http
GET /api/v2/buckets?org=platform
Authorization: Token <API_TOKEN>
~~~

Metadata bucket thường gồm:
- Bucket ID và tên bucket.
- Organization ID sở hữu bucket.
- Retention rules/retention period.
- Thời điểm tạo/cập nhật và các liên kết resource.

Bucket ID là định danh resource; tên bucket là nhãn dễ đọc dùng trong query/CLI. Khi tự động hóa, nên lưu ID trả về từ API/CLI thay vì suy luận ID từ tên.

### 6.3. Liệt kê user authorization và token

~~~bash
influx auth list
~~~

API:

~~~http
GET /api/v2/authorizations
Authorization: Token <API_TOKEN>
~~~

Authorization mô tả user sở hữu/scoped token, organization và danh sách permission read/write trên resource. Khi kết quả thiếu token hoặc authorization mong đợi, kiểm tra quyền của token đang dùng để gọi API; không phải token nào cũng có quyền liệt kê mọi authorization.

Token là dữ liệu nhạy cảm. Không đưa giá trị token thật vào output của bài học, log hoặc ảnh chụp màn hình. Một số dịch vụ cloud trả token đã redacted khi liệt kê; trong OSS, quyền truy cập API authorization cần được bảo vệ cẩn thận.

### 6.4. Liệt kê DBRP mapping

~~~bash
influx v1 dbrp list
~~~

API:

~~~http
GET /api/v2/dbrps?org=platform
Authorization: Token <API_TOKEN>
~~~

DBRP mapping chứa:
- Database name theo quy ước 1.x.
- Retention policy name theo quy ước 1.x.
- Bucket ID đích trong 2.x.
- Organization sở hữu mapping.
- Cờ default cho retention policy mặc định của database.

Đây là metadata tương thích cho client/API 1.x. Một ứng dụng Flux native dùng tên bucket trực tiếp; nó không cần coi DBRP là cấu trúc lưu trữ gốc.

## 7. Khám phá schema metadata bằng Flux trong 2.x

### 7.1. Liệt kê bucket trong organization

Trong Flux, hàm `buckets()` trả về bucket có thể truy cập trong organization hiện tại:

~~~flux
buckets()
~~~

Kết quả có thể chứa organization ID, bucket name, bucket ID, retention policy liên quan và retention period. Hàm này khám phá container quản trị; nó không liệt kê measurement hoặc field bên trong bucket.

### 7.2. Liệt kê measurement

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "telegraf-live",
    start: -90d,
)
~~~

Hàm trả một cột `_value` chứa tên measurement. Có thể dùng `start` và `stop` để xác định khoảng thời gian cần khám phá.

### 7.3. Liệt kê tag keys, tag values và field keys

~~~flux
import "influxdata/influxdb/schema"

schema.measurementTagKeys(
    bucket: "telegraf-live",
    measurement: "cpu",
    start: -90d,
)

schema.measurementTagValues(
    bucket: "telegraf-live",
    measurement: "cpu",
    tag: "host",
    start: -90d,
)

schema.measurementFieldKeys(
    bucket: "telegraf-live",
    measurement: "cpu",
    start: -90d,
)
~~~

Ba hàm tương ứng trả về tag key, tag value và field key trong measurement được chọn. Nếu cần khám phá toàn bucket, có thể dùng `schema.tagKeys()`, `schema.tagValues()` và `schema.fieldKeys()` với bucket tương ứng.

### 7.4. Giới hạn thời gian mặc định của schema package

Các hàm `schema.measurements()`, `schema.tagKeys()`, `schema.tagValues()` và `schema.fieldKeys()` mặc định chỉ xem dữ liệu trong 30 ngày gần nhất. Tham số `start` mặc định là `-30d`; `stop` mặc định là thời điểm hiện tại và là mốc loại trừ (exclusive).

Các hàm trong schema package được hỗ trợ từ Flux 0.88.0+. Một số bản InfluxDB 2.x đời đầu đi kèm Flux cũ hơn; khi đó cần kiểm tra phiên bản Flux thực tế và API schema mà runtime hỗ trợ. Các hàm schema cũ trong package `influxdata/influxdb/v1` đã được đánh dấu deprecated từ Flux 0.88.0 để chuyển sang schema package.

Nếu measurement hoặc tag chỉ xuất hiện trong dữ liệu cũ hơn 30 ngày, kết quả mặc định có thể không liệt kê chúng. Mở rộng khoảng thời gian khi kiểm tra schema lịch sử:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(
    bucket: "telegraf-live",
    start: 2024-01-01T00:00:00Z,
    stop: 2025-01-01T00:00:00Z,
)
~~~

Các hàm schema package phải được thực thi trong ngữ cảnh InfluxDB; tài liệu Flux nêu chúng không được hỗ trợ trong Flux REPL độc lập. Nếu query trong REPL không chạy, kiểm tra môi trường thực thi trước khi kết luận schema không tồn tại.

### 7.5. Khám phá schema không đồng nghĩa với đọc dữ liệu

Schema function trả danh sách tên measurement/tag/field dựa trên dữ liệu trong time range. Nó không cho biết mọi point, mọi giá trị field hoặc mọi series key đã tồn tại từ trước tới nay. Muốn xác minh dữ liệu thực tế, chạy query dữ liệu với measurement, field và time range cụ thể.

Ví dụ đọc các field của measurement cpu:

~~~flux
from(bucket: "telegraf-live")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> keep(columns: ["_time", "host", "_value"])
~~~

Schema metadata giúp biết cần query cột nào; data query mới trả các điểm quan sát.

## 8. So sánh trực tiếp InfluxDB 1.x và 2.x

| Khía cạnh | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Ranh giới quản trị | Database | Organization chứa bucket |
| Nơi lưu point | Database + retention policy | Bucket |
| Retention | RP là đối tượng riêng trong database | Retention period là thuộc tính bucket |
| Một database nhiều chính sách lưu giữ | Có thể có nhiều RP | Thường ánh xạ mỗi DB/RP thành một bucket |
| Measurement | Giữ nguyên | Giữ nguyên |
| Tag keys/values | Giữ nguyên | Giữ nguyên |
| Field keys/values | Giữ nguyên | Giữ nguyên |
| Series identity | Measurement + tag set | Measurement + tag set trong bucket |
| Khám phá schema | InfluxQL SHOW statements | Flux schema package và query/API |
| Khám phá container | SHOW DATABASES, SHOW RETENTION POLICIES | influx org list, influx bucket list, API |
| Xác thực | User/password, authentication có thể bật/tắt theo cấu hình | User, organization và API token; API yêu cầu xác thực |
| Quyền dữ liệu | Grants theo database | Token permission theo resource |

### 8.1. Điều gì được giữ nguyên khi nâng cấp?

- Tên measurement không tự biến thành bucket.
- Tag key/value vẫn là metadata phân loại series.
- Field key/value vẫn là dữ liệu đo lường.
- Timestamp vẫn xác định thời điểm của point.
- Series identity vẫn dựa trên measurement và tag set.

### 8.2. Điều gì cần thiết kế lại?

- Database và RP phải được ánh xạ sang bucket.
- User/grants cần được chuyển sang user membership và token permissions.
- Client phải chọn native 2.x API/Flux hoặc v1-compatible API.
- Query quản trị như CREATE DATABASE không thể dùng như trước trên compatibility API.
- Retention, token scope và organization cần được kiểm thử riêng sau di trú.
## 9. DBRP mapping: cầu nối giữa database/RP và bucket

### 9.1. Vì sao cần DBRP mapping?

InfluxDB 2.x có API tương thích 1.x cho client cũ sử dụng database và retention policy. DBRP mapping ánh xạ một cặp database + retention policy sang một bucket trong organization.

Ví dụ:
- Request 1.x gửi database=telegraf, retention policy=autogen.
- Mapping tìm bucket đích telegraf/autogen.
- Request 1.x gửi database=telegraf, retention policy=downsampled_daily.
- Mapping tìm bucket khác là telegraf/downsampled_daily.

DBRP là metadata định tuyến cho API tương thích. Khi query/write bằng API 2.x native hoặc Flux, client chỉ định bucket trực tiếp.

Tên retention policy trong DBRP mapping là nhãn tương thích theo quy ước 1.x; nó không tạo một retention policy độc lập bên trong 2.x. Thời gian giữ dữ liệu thực tế do retention period của bucket đích quyết định. Vì vậy, không suy ra retention duration từ tên `rp` trong mapping.

### 9.2. Một database có nhiều RP phải ánh xạ thành nhiều bucket

Giả sử InfluxDB 1.x có:

~~~sql
CREATE DATABASE "telegraf";

CREATE RETENTION POLICY "autogen"
ON "telegraf"
DURATION INF
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "downsampled_daily"
ON "telegraf"
DURATION 365d
REPLICATION 1;
~~~

Khi chuyển sang 2.x, thiết kế tương ứng là:

~~~text
Organization: platform
  Bucket: telegraf/autogen
      retention: infinite
  Bucket: telegraf/downsampled_daily
      retention: 365d
~~~

Không gộp hai RP vào một bucket nếu cần giữ vòng đời dữ liệu độc lập. Nếu gộp, dữ liệu có thể bị áp dụng chung retention và mất khả năng phân biệt luồng raw với luồng downsampled theo chính sách ban đầu.

### 9.3. Tạo bucket và mapping bằng CLI

Ví dụ với Influx CLI 2.x:

~~~bash
influx bucket create --name "telegraf/autogen" --org "platform" --retention 0s
influx bucket create --name "telegraf/downsampled_daily" --org "platform" --retention 365d
~~~

Lưu lại bucket ID do lệnh trả về. Sau đó tạo mapping rõ ràng nếu mapping chưa được tạo tự động:

~~~bash
influx v1 dbrp create --db "telegraf" --rp "autogen" --bucket-id "<BUCKET_ID_AUTOGEN>" --default
influx v1 dbrp create --db "telegraf" --rp "downsampled_daily" --bucket-id "<BUCKET_ID_DOWNSAMPLED>"
~~~

Kiểm tra mapping:

~~~bash
influx v1 dbrp list
~~~

Retention 0s trong ví dụ biểu thị không giới hạn. Với retention hữu hạn, cần kiểm tra giới hạn tối thiểu và đơn vị mà đúng bản InfluxDB OSS 2.x đang chạy hỗ trợ.

### 9.4. Lưu ý theo phiên bản 2.x

Tài liệu InfluxDB OSS 2.10 mô tả virtual DBRP mapping được tạo tự động khi tạo bucket theo quy ước tên database/retention_policy. Bucket tên telegraf/autogen có thể tạo mapping ảo cho database telegraf, RP autogen; nếu database chưa có default RP, mapping đó có thể được đặt mặc định.

Hành vi virtual mapping và lệnh CLI cần được kiểm tra trên đúng bản 2.x đang dùng. Với bản cũ hơn hoặc bucket không theo quy ước tên, hãy kiểm tra influx v1 dbrp list và tạo mapping thủ công khi cần.

Mỗi tổ hợp database + retention policy chỉ được ánh xạ tới một bucket tại một thời điểm. Nếu tạo mapping mới cho cùng tổ hợp, mapping cũ có thể bị thay thế. Trước khi sửa mapping production, ghi lại bucket đích hiện tại và xác minh client nào đang sử dụng.

### 9.5. Hai kiểu truy cập sau di trú

**Client native 2.x** dùng bucket:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
~~~

**Client tương thích 1.x** gửi request InfluxQL theo database/RP, và DBRP mapping định tuyến request tới bucket tương ứng. Hai cách truy cập có thể đọc cùng dữ liệu nhưng sử dụng metadata định tuyến khác nhau.

## 10. API tương thích 1.x trong InfluxDB 2.x

### 10.1. Endpoint query/write

InfluxDB 2.x cung cấp endpoint tương thích:
- /query nhận InfluxQL theo quy ước request 1.x.
- /write nhận dữ liệu theo quy ước write 1.x.
- DBRP mapping dùng database và RP trong request để tìm bucket đích.

Một request query tương thích thường có db, có thể có rp, và tham số q chứa InfluxQL. Native API 2.x sử dụng organization, bucket và token; Flux query thường đi qua /api/v2/query.

### 10.2. Compatibility API không phải toàn bộ InfluxDB 1.x

InfluxDB 2.x hỗ trợ InfluxQL qua compatibility API với một số giới hạn. Các lệnh quản trị database của 1.x không được hỗ trợ đầy đủ; tài liệu nêu INTO không được hỗ trợ, trong khi DELETE và DROP MEASUREMENT là các ngoại lệ trong nhóm thao tác quản lý dữ liệu được cho phép.

Do đó, không dùng /query compatibility endpoint để thay thế toàn bộ quy trình quản trị 1.x. Tạo bucket bằng API/CLI 2.x, quản lý user/token bằng authorization API và quản lý DBRP mapping bằng lệnh/API DBRP.

### 10.3. Org không bị thay thế bởi database parameter

Trong request v1-compatible, db và rp giúp xác định DBRP mapping. Organization vẫn là phạm vi sở hữu bucket/mapping trong 2.x. Client native 2.x thường chỉ định org và bucket; client tương thích 1.x tiếp tục gửi database/RP và dựa vào mapping.

Không suy luận rằng một database tên telegraf trong request cũ chính là organization telegraf. Đây là hai lớp metadata khác nhau.

## 11. Những lỗi thường gặp khi đọc hoặc di trú metadata

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy measurement trong Flux schema query | Khoảng mặc định chỉ là 30 ngày gần nhất | Mở rộng start/stop |
| Schema function báo lỗi trong Flux REPL | Hàm schema cần ngữ cảnh thực thi trong InfluxDB | Chạy query qua InfluxDB, không dùng Flux REPL độc lập |
| Bucket có dữ liệu nhưng InfluxQL client không thấy | Thiếu DBRP mapping hoặc mapping sai org/bucket | Kiểm tra influx v1 dbrp list |
| Một DB cũ chỉ đọc được một retention policy | Chỉ tạo một bucket/mapping cho database | Tạo bucket riêng cho từng cặp DB/RP |
| Dữ liệu đi vào bucket sai | DBRP mapping trỏ sai bucket hoặc default RP sai | Kiểm tra database, RP, bucket ID và cờ default |
| SHOW SERIES thiếu series | Lệnh chỉ trả series trong default RP | Kiểm tra RP mặc định và dùng query đúng phạm vi |
| Field key xuất hiện nhiều kiểu | Dữ liệu giữa các shard có field type khác nhau | Kiểm tra shard và lịch sử ingest; chuẩn hóa field type |
| API trả 401/403 | Token thiếu quyền hoặc sai organization | Kiểm tra token scope và resource permission |
| Không dùng được CREATE DATABASE trên 2.x | Database không còn là resource native của 2.x | Tạo bucket bằng CLI/API 2.x |
| Thay đổi mapping làm client đọc dữ liệu khác | DBRP mapping cũ bị thay thế | Lưu mapping hiện tại, kiểm tra consumer trước khi đổi |
| Token quản trị bị dùng chung cho Telegraf | Cấp quyền quá rộng | Tạo token riêng với quyền ghi đúng bucket |
| Schema query trả kết quả không đầy đủ | Time range quá hẹp hoặc token thiếu quyền đọc | Mở rộng time range và kiểm tra quyền |

### 11.1. Cardinality và metadata tag

Tag key/value là metadata được index; mỗi tổ hợp measurement + tag set có thể tạo series riêng. Một tag như host, region hoặc device_id thường hữu ích để lọc và group. Một tag chứa request UUID, session ID hoặc timestamp có thể tạo cardinality rất cao.

Khi kiểm tra metadata, đừng chỉ đếm measurement. Hãy kiểm tra tag key nào có nhiều giá trị, series nào tăng nhanh và liệu một giá trị biến thiên liên tục có đang bị đặt nhầm vào tag hay không. Những giá trị đo thay đổi liên tục thường nên là field.

### 11.2. Không so sánh số lượng metadata nếu phạm vi khác nhau

Kết quả SHOW TAG VALUES trong 1.x có thể xét database/RP/time context; schema function trong 2.x có thể mặc định chỉ nhìn 30 ngày. Nếu so sánh hai danh sách mà không đồng nhất retention, time range và measurement, có thể tưởng rằng metadata bị mất trong quá trình migration.

Hãy so sánh cùng:
- Measurement.
- Tag key và tag values.
- Field key và kiểu dữ liệu.
- Khoảng thời gian dữ liệu còn tồn tại.
- Phạm vi RP ở 1.x và bucket/DBRP ở 2.x.


## 12. Bài lab: kiểm kê metadata và ánh xạ từ 1.x sang 2.x

### 12.1. Tình huống

Một hệ thống monitoring đang chạy InfluxDB 1.x:
- Database: telegraf.
- RP autogen: giữ dữ liệu raw vô hạn, là RP mặc định.
- RP downsampled_daily: giữ dữ liệu tổng hợp 365 ngày.
- Measurement: cpu, mem.
- Tag keys: host, region.
- Field keys của cpu: usage_user, usage_system, usage_idle.

Mục tiêu là chuyển metadata sang InfluxDB 2.x mà giữ nguyên ý nghĩa dữ liệu, retention và đường truy cập của client cũ trong giai đoạn chuyển tiếp.

### 12.2. Bước 1 — Kiểm kê InfluxDB 1.x

Chạy các lệnh read-only:

~~~sql
SHOW DATABASES;

SHOW RETENTION POLICIES ON "telegraf";

SHOW MEASUREMENTS ON "telegraf";

SHOW TAG KEYS ON "telegraf" FROM "cpu";

SHOW TAG VALUES ON "telegraf" FROM "cpu" WITH KEY = "host";

SHOW FIELD KEYS ON "telegraf" FROM "cpu";
~~~

Ghi lại database, RP mặc định, duration, measurement, tag keys/values và field types. Nếu cần series key, chạy SHOW SERIES với measurement và LIMIT phù hợp; tránh dump toàn bộ series khi cardinality lớn.

### 12.3. Bước 2 — Thiết kế organization và bucket trong 2.x

Tạo hoặc chọn organization platform. Thiết kế hai bucket:

| Bucket | Nguồn 1.x | Retention mục tiêu |
| --- | --- | --- |
| telegraf/autogen | telegraf.autogen | Vô hạn |
| telegraf/downsampled_daily | telegraf.downsampled_daily | 365 ngày |

Measurement cpu/mem và tag/field không cần đổi tên nếu không có yêu cầu schema riêng.

### 12.4. Bước 3 — Tạo bucket và DBRP mapping

Tạo bucket theo ví dụ mục 9.3. Lấy bucket ID từ kết quả CLI, tạo mapping cho từng DB/RP và đánh dấu autogen là default. Sau đó chạy influx v1 dbrp list để kiểm tra:
- Có đủ hai mapping.
- Cả hai trỏ đúng bucket ID.
- Chỉ autogen được đặt default cho database telegraf.
- Không có mapping cũ trỏ nhầm sang bucket khác.

### 12.5. Bước 4 — Kiểm tra metadata trong 2.x

~~~bash
influx org list
influx bucket list --org platform
influx v1 dbrp list
influx auth list
~~~

Sau đó dùng Flux để kiểm tra measurement và schema:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "telegraf/autogen", start: -90d)

schema.measurementTagKeys(
    bucket: "telegraf/autogen",
    measurement: "cpu",
    start: -90d,
)

schema.measurementFieldKeys(
    bucket: "telegraf/autogen",
    measurement: "cpu",
    start: -90d,
)
~~~

Nếu dữ liệu cũ hơn 90 ngày, mở rộng start theo thời gian cần kiểm kê. So sánh kết quả với inventory 1.x trong cùng phạm vi dữ liệu.

### 12.6. Bước 5 — Kiểm tra client native và client tương thích

Với client native 2.x, query trực tiếp bucket:

~~~flux
from(bucket: "telegraf/autogen")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> limit(n: 5)
~~~

Với client cũ dùng InfluxQL, gửi query qua compatibility endpoint với database=telegraf và RP=autogen. Xác minh mapping định tuyến đến đúng bucket; thử cả RP mặc định và RP downsampled_daily.

Không chỉ kiểm tra query đọc. Thực hiện một write thử nghiệm vào môi trường kiểm thử, xác nhận point xuất hiện trong bucket đích, measurement/tag/field đúng và retention policy đúng. Không chạy write thử vào production nếu chưa có quy trình kiểm soát dữ liệu thử.

### 12.7. Bước 6 — Đối soát trước cutover

- So sánh số measurement và field keys.
- So sánh tag keys và tập tag values trong cùng time range.
- So sánh một số series đại diện và điểm đầu/cuối.
- Kiểm tra kiểu dữ liệu field.
- Kiểm tra retention period và DBRP default.
- Xác minh token của từng writer/reader chỉ có quyền cần thiết.
- Chạy thử dashboard, alert và Telegraf/client đang dùng.
- Lập phương án rollback về endpoint 1.x nếu query/write hoặc mapping sai.

## 13. Checklist quản trị metadata

### Khi vận hành InfluxDB 1.x

- [ ] Database và retention policy được đặt tên có quy ước.
- [ ] Mỗi database có RP mặc định rõ ràng.
- [ ] Duration, shard group duration và replication factor được ghi lại.
- [ ] User/grants được giới hạn theo database.
- [ ] SHOW MEASUREMENTS, SHOW TAG KEYS, SHOW TAG VALUES và SHOW FIELD KEYS được dùng để kiểm tra schema.
- [ ] SHOW SERIES có LIMIT hoặc filter phù hợp với cardinality.
- [ ] Field type được kiểm tra qua các shard.

### Khi vận hành InfluxDB 2.x

- [ ] Organization sở hữu bucket đã xác định rõ.
- [ ] Bucket name, bucket ID và retention period được lưu trong inventory.
- [ ] Token được chia theo workload và quyền read/write cần thiết.
- [ ] DBRP mapping tồn tại cho từng client/API 1.x còn hoạt động.
- [ ] Default mapping khớp RP mặc định trước di trú.
- [ ] Flux schema query có start/stop phù hợp với lịch sử cần kiểm tra.
- [ ] Schema functions chạy trong InfluxDB context, không phải Flux REPL độc lập.
- [ ] Không sử dụng compatibility API như API quản trị database đầy đủ.
- [ ] Không để token thật trong source code hoặc log.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phân biệt hai lớp metadata

Measurement, tag key và field key thuộc metadata nào? Bucket và organization thuộc metadata nào?

**Đáp án:** Measurement/tag/field là schema metadata mô tả dữ liệu. Bucket và organization là metadata quản trị, xác định phạm vi lưu trữ và workspace.

### Bài 2 — Database có hai RP

Một database 1.x có RP raw 30 ngày và RP archive 365 ngày. Khi chuyển sang mô hình bucket 2.x, nên tạo bao nhiêu bucket nếu cần giữ retention riêng?

**Đáp án:** Hai bucket, một bucket cho mỗi cặp database/RP. Một bucket chỉ có một retention period áp dụng cho dữ liệu trong bucket.

### Bài 3 — Bucket có phải measurement không?

Bucket telemetry chứa measurement cpu, mem và disk. Bucket và measurement có cùng vai trò không?

**Đáp án:** Không. Bucket là nơi lưu trữ và có retention period; measurement là nhóm point nằm bên trong bucket.

### Bài 4 — Tại sao Flux schema không thấy tag cũ?

Một tag chỉ xuất hiện cách đây 8 tháng, nhưng schema.tagKeys() không truyền start. Nguyên nhân có thể là gì?

**Đáp án:** Schema functions mặc định chỉ xem 30 ngày gần nhất. Cần mở rộng start và stop để bao gồm dữ liệu cũ.

### Bài 5 — DBRP mapping làm gì?

Client 1.x gửi database=telegraf, rp=autogen. InfluxDB 2.x dùng metadata nào để định tuyến request?

**Đáp án:** DBRP mapping ánh xạ cặp database + retention policy sang bucket ID trong organization.

### Bài 6 — Có thể dùng CREATE DATABASE trên InfluxDB 2.x không?

Một script quản trị 1.x gửi CREATE DATABASE qua /query compatibility endpoint. Vì sao không nên kỳ vọng nó hoạt động?

**Đáp án:** Compatibility API chỉ hỗ trợ một phần InfluxQL; các lệnh quản trị database 1.x không được hỗ trợ đầy đủ. Dùng bucket API/CLI native của 2.x.

### Bài 7 — SHOW SERIES thiếu dữ liệu

SHOW SERIES trả ít series hơn số series dự kiến. Cần kiểm tra điều gì trước?

**Đáp án:** Kiểm tra RP mặc định của database vì SHOW SERIES trong InfluxDB 1.x chỉ trả series trong default RP. Sau đó kiểm tra measurement, filter và time/shard scope.

### Bài 8 — Field key có nhiều kiểu

SHOW FIELD KEYS cho cùng field key thấy integer ở shard này và float ở shard khác. Có thể kết luận metadata query sai không?

**Đáp án:** Không. InfluxDB 1.x có thể có field type khác nhau giữa các shard. Cần kiểm tra lịch sử ingest và chuẩn hóa kiểu dữ liệu.

### Bài 9 — Token và bucket

Một Telegraf agent chỉ cần ghi vào bucket metrics-raw. Có nên dùng operator token cho agent không?

**Đáp án:** Không nên. Tạo token chỉ có quyền write vào bucket cần thiết, tách biệt token vận hành khỏi token quản trị.

### Bài 10 — Đổi DBRP mapping

Một DBRP pair đang trỏ bucket A. Operator tạo mapping mới cùng database/RP nhưng trỏ bucket B. Rủi ro là gì?

**Đáp án:** Mapping cũ có thể bị thay thế; client compatibility có thể bắt đầu đọc/ghi bucket B. Cần ghi lại mapping hiện tại và kiểm tra consumer trước khi thay đổi.

## 15. Ghi nhớ

- Metadata quản trị xác định nơi lưu dữ liệu, retention và quyền; schema metadata mô tả measurement, series, tag và field.
- InfluxDB 1.x dùng database và retention policy; một database có thể có nhiều RP và một RP được đặt mặc định.
- InfluxDB 2.x dùng organization và bucket; bucket mang retention period.
- Measurement, tag key/value, field key/value, timestamp và series identity vẫn là mô hình point chung giữa hai thế hệ.
- InfluxQL 1.x dùng SHOW DATABASES, SHOW RETENTION POLICIES, SHOW MEASUREMENTS, SHOW SERIES, SHOW TAG KEYS, SHOW TAG VALUES và SHOW FIELD KEYS để khám phá metadata.
- InfluxDB 2.x dùng influx org list, influx bucket list, influx auth list, API /api/v2/* và Flux schema package.
- Flux schema functions mặc định giới hạn 30 ngày; mở rộng start/stop khi kiểm tra lịch sử và chạy trong InfluxDB context.
- DBRP mapping nối từng cặp database + RP của client 1.x với bucket trong 2.x; một database có nhiều RP thường cần nhiều bucket.
- Compatibility API 1.x không thay thế đầy đủ API quản trị 2.x. Dùng bucket API/CLI cho quản trị native.
- Tách token theo workload, bảo vệ credential và kiểm tra mapping/retention trước cutover.

## Tài liệu tham khảo chính thức

1. [InfluxDB 1.x — Explore your schema using InfluxQL: SHOW DATABASES, RETENTION POLICIES, SERIES, TAG KEYS, TAG VALUES và FIELD KEYS](https://docs.influxdata.com/influxdb/v1/query_language/schema_exploration/)
2. [InfluxDB 2.x — InfluxDB data schema: measurement, tag, field và TSM/TSI](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-schema/)
3. [InfluxDB 2.x — Manage buckets: bucket và retention period](https://docs.influxdata.com/influxdb/v2/admin/buckets/)
4. [InfluxDB 2.x — Organizations API: organization là workspace nhóm user, bucket và resource](https://docs.influxdata.com/influxdb/v2/api/organizations/)
5. [InfluxDB 2.x — Buckets API: metadata bucket và retention rules](https://docs.influxdata.com/influxdb/v2/api/buckets/)
6. [InfluxDB 2.x — Explore your data schema with Flux: buckets và schema functions](https://docs.influxdata.com/influxdb/v2/query-data/flux/explore-schema/)
7. [Flux — schema package: measurements, tag keys, tag values và field keys](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/schema/)
8. [InfluxDB 2.x — Database and retention policy mapping: DBRP](https://docs.influxdata.com/influxdb/v2/reference/api/influxdb-1x/dbrp/)
9. [InfluxDB 2.x — Manually upgrade from InfluxDB 1.x to 2.10: DBRP mapping và migration](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/)
10. [InfluxDB 2.x — InfluxDB 1.x compatibility API: query/write và giới hạn InfluxQL](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/)
11. [InfluxDB 2.x — Security and access endpoints: authorization và token permissions](https://docs.influxdata.com/influxdb/v2/api/security-and-access-endpoints/)

*Tài liệu tập trung vào InfluxDB OSS 1.x và OSS 2.x theo mô hình TSM. Các lệnh/API tương thích cần được kiểm tra trên đúng minor release đang triển khai; đặc biệt virtual DBRP mapping được tài liệu hóa cho OSS 2.10. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*








