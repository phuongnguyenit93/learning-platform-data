# Giải thích lựa chọn schema, phiên bản và đánh đổi vận hành

> **Chương:** Thực hành tổng hợp  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Bài toán xuyên suốt:** Thiết kế nền tảng telemetry cho nhà máy có nhiều cảm biến, sự kiện thiết bị, dashboard vận hành và dữ liệu tổng hợp dài hạn. Bài viết so sánh InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core; phân biệt rõ Core với Enterprise khi quyết định triển khai production.

## 1. Bài toán cần giải quyết

Một doanh nghiệp có ba cơ sở sản xuất, 24 dây chuyền và khoảng 600 thiết bị cảm biến môi trường. Mỗi thiết bị gửi nhiệt độ, độ ẩm, áp suất và điện áp pin mỗi 10 giây. Ngoài phép đo định kỳ, thiết bị phát sự kiện như mất kết nối, vượt ngưỡng, mở cửa bất thường và thay pin.

Nhóm vận hành cần:

- Dashboard cập nhật gần thời gian thực, lọc theo cơ sở, dây chuyền và thiết bị.
- Xem lịch sử 15 phút, 24 giờ và 30 ngày để tìm nguyên nhân sự cố.
- So sánh trung bình, cực đại và số mẫu theo dây chuyền.
- Tra cứu sự kiện theo loại, mức độ nghiêm trọng và thời gian.
- Giữ dữ liệu thô trong 30 ngày, dữ liệu tổng hợp 5 phút trong khoảng 13 tháng.
- Có thể mở rộng số cảm biến, thêm cơ sở và tích hợp Telegraf.
- Xác định rõ mục tiêu sẵn sàng, khả năng phục hồi, chi phí lưu trữ và công sức vận hành.

Nếu mỗi thiết bị gửi một point gồm bốn field sau mỗi 10 giây, tốc độ đầu vào trung bình là:

~~~text
600 devices / 10 seconds = 60 points/second
60 * 86,400 = 5,184,000 points/day
5,184,000 * 30 = 155,520,000 raw points/30 days
~~~

Đây là ước lượng point, chưa tính sự kiện, retry, bản sao, index, WAL, Parquet, metadata hoặc overhead lưu trữ. Khi sizing thật, phải đo kích thước point và throughput thực tế trên workload đại diện.

Điểm quan trọng của bài toán là chọn schema và thế hệ InfluxDB cùng nhau. Một schema phù hợp với TSM 1.x/2.x có thể vẫn chạy trên Core 3 nhưng không tận dụng tốt thứ tự cột hoặc mô hình truy vấn mới. Ngược lại, thiết kế tag quá tự do theo Core 3 có thể tạo series cardinality lớn nếu đưa trở lại TSM.

## 2. Chốt yêu cầu trước khi chọn phiên bản

Đừng bắt đầu bằng câu hỏi “phiên bản nào nhanh nhất”. Trước tiên hãy xác định workload và các giới hạn không thể thương lượng.

| Nhóm yêu cầu | Câu hỏi cần trả lời | Ảnh hưởng đến thiết kế |
|---|---|---|
| Ingest | Bao nhiêu point/giây, burst tối đa, payload size? | Batch size, WAL, buffer, network |
| Query | Lọc theo site, line, device hay event ID? | Tag/field, thứ tự tag, table layout |
| Latency | Dashboard cần p95 bao nhiêu? | Index, cache, query shape, edition |
| Cardinality | Có bao nhiêu thiết bị và dimension biến động? | Series count trong TSM; primary key/tag layout trong Core |
| Retention | Dữ liệu thô và rollup giữ bao lâu? | Database/bucket/RP và lịch tổng hợp |
| Availability | Có cần multi-node, replica, failover? | Core single-node hay Enterprise/managed |
| History | Có cần truy vấn nhiều tháng/năm với hiệu năng ổn định? | Compaction, Parquet, edition và storage tier |
| Query language | Đội ngũ đang dùng InfluxQL, Flux hay SQL? | Chi phí chuyển đổi dashboard, task và ứng dụng |
| Compliance | Có yêu cầu audit, support, certification? | Edition, triển khai và chính sách bảo mật |
| Operations | Ai trực, backup/restore, nâng cấp, capacity? | Tổng chi phí sở hữu, không chỉ chi phí máy |

Tách yêu cầu thành ba lớp:

1. **Bắt buộc:** ví dụ HA, RPO, RTO, thời gian lưu trữ, bảo mật.
2. **Ưu tiên:** ví dụ SQL, tích hợp Grafana, query lịch sử dài.
3. **Có thể thay đổi:** ví dụ tên bucket, lịch rollup, kích thước batch.

Quyết định phiên bản dựa trên lớp bắt buộc trước. Một hệ thống một node có thể đáp ứng ingest nhưng không đáp ứng yêu cầu HA; tăng CPU không giải quyết được thiếu replica hoặc failover.

## 3. Thiết kế schema từ truy vấn thực tế

### 3.1. Nguyên tắc chọn tag, field và timestamp

- **Measurement/table:** nhóm các điểm có cùng ý nghĩa và cấu trúc dữ liệu.
- **Tag:** metadata nhận diện nguồn hoặc ngữ cảnh, thường dùng để lọc và nhóm.
- **Field:** giá trị đo, trạng thái hoặc thuộc tính biến động theo từng point.
- **Timestamp:** thời điểm sự kiện xảy ra, nên lấy từ nguồn đo và chuẩn hóa UTC.

Ví dụ:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2,pressure_kpa=100.8,battery_v=3.6 1796601600000000000
~~~

Trong ví dụ:

- environment là measurement trong 1.x/2.x và table trong Core 3.
- site, line, device_id và sensor_kind là tag.
- temperature_c, humidity_pct, pressure_kpa và battery_v là field.
- Timestamp là Unix nanosecond UTC.

Tag value là chuỗi. Field có thể là float, integer, unsigned integer, Boolean hoặc string tùy phiên bản. Không gửi số đo dưới dạng chuỗi nếu cần tính toán số học.

### 3.2. Tag nào nên được dùng?

Chọn tag khi giá trị mô tả nguồn hoặc ngữ cảnh và thường xuất hiện trong điều kiện lọc hoặc GROUP BY:

| Thuộc tính | Vai trò đề xuất | Lý do |
|---|---|---|
| site | Tag | Ít giá trị, thường lọc theo cơ sở |
| line | Tag | Dùng nhóm dashboard theo dây chuyền |
| device_id | Tag có điều kiện | Hữu ích khi tra cứu từng thiết bị; cần đánh giá cardinality trên TSM |
| sensor_kind | Tag | Nhóm loại cảm biến có tập giá trị hữu hạn |
| firmware_version | Tag nếu truy vấn thường xuyên | Có thể tạo thêm series khi version thay đổi |
| temperature_c | Field | Giá trị số biến động |
| humidity_pct | Field | Giá trị số biến động |
| battery_v | Field | Giá trị số biến động |
| sample_count | Field integer | Dữ liệu đếm |
| online | Field Boolean | Trạng thái đo tại thời điểm point |
| request_id | Thường là field hoặc lưu hệ thống khác | Giá trị gần như duy nhất, ít dùng để nhóm time-series |
| event_id | Field hoặc hệ thống tra cứu chuyên biệt | Mỗi sự kiện có ID riêng; tag có thể làm tăng cardinality TSM |

Không có quy tắc “mọi ID đều phải là tag” hoặc “ID luôn là field”. Quyết định phụ thuộc phiên bản và truy vấn. Trong TSM 1.x/2.x, tag được index; quá nhiều giá trị tag duy nhất tạo high series cardinality và tăng áp lực bộ nhớ. Trong Core 3, engine hỗ trợ cardinality tag/series lớn hơn nhiều, nhưng mỗi tag vẫn là thành phần của primary key; quá nhiều tag làm khóa phức tạp và ảnh hưởng sorting. Hãy chọn tag theo truy vấn thực tế, không theo mong muốn index mọi cột.

### 3.3. Ước lượng cardinality cho TSM

Trong TSM, series key được hình thành từ measurement và tag set. Số series thực tế là số tổ hợp tag set duy nhất đã xuất hiện, không phải tổng số dòng.

Có thể dùng phép nhân cardinality từng tag để ước lượng upper bound:

~~~text
series_upper_bound ≈
  measurements
  * cardinality(site)
  * cardinality(line)
  * cardinality(device_id)
  * cardinality(sensor_kind)
~~~

Ví dụ với một measurement:

- site: 3 giá trị.
- line: 24 giá trị.
- device_id: 600 giá trị.
- sensor_kind: 2 giá trị.

Upper bound lý thuyết là 86.400 tổ hợp. Nhưng nếu mỗi device chỉ thuộc một site, một line và một sensor_kind thì số series thực tế gần số thiết bị hơn nhiều. Đo series cardinality từ dữ liệu thật thay vì dùng upper bound như số chính xác.

Tránh đưa các giá trị gần như duy nhất vào tag trên TSM nếu không cần lọc nhanh: UUID, trace ID, request ID, session ID, hash, email hoặc nội dung tự do. Lưu chúng ở field hoặc hệ thống phù hợp hơn nếu truy vấn theo chúng không phải workload chính.

### 3.4. Core 3 thay đổi cách đánh giá tag

InfluxDB 3 Core dùng database, table và column. Row được nhận diện bằng timestamp và tag set. Tài liệu Core cho biết storage engine hỗ trợ tag value/series cardinality rất lớn, khác với áp lực high-cardinality của TSM.

Tuy vậy, không nên biến mọi field thành tag:

- Tag vẫn là một phần primary key.
- Nhiều tag làm primary key phức tạp hơn.
- Thứ tự cột đầu tiên ảnh hưởng đến cách dữ liệu được tổ chức và truy vấn.
- Schema rộng hoặc thưa vẫn làm tăng resource và query overhead.
- Giới hạn số column/table vẫn tồn tại.

Với Core, device_id có thể là tag hợp lý nếu truy vấn thường lọc theo thiết bị. event_id chỉ nên là tag khi truy vấn point lookup theo event ID thực sự quan trọng và lợi ích đó đáng với primary key bổ sung. Nếu event ID chỉ cần hiển thị sau khi query theo thời gian/site, field string thường đủ.

### 3.5. Không tạo measurement/table cho từng thiết bị

Không nên tạo:

~~~text
temperature_device_0001
temperature_device_0002
temperature_device_0003
~~~

Cách này làm schema và query khó quản lý, số measurement/table tăng theo số thiết bị. Dùng một measurement/table theo loại dữ liệu và tag để phân biệt nguồn:

~~~text
environment,site=north,device_id=env-0001 temperature_c=21.7 1796601600000000000
environment,site=north,device_id=env-0002 temperature_c=22.1 1796601600000000000
~~~

Tách measurement/table khi cấu trúc dữ liệu hoặc cadence thực sự khác nhau, ví dụ environment, device_event và environment_5m. Không tách chỉ vì mỗi thiết bị có một ID.

## 4. Schema đề xuất cho bài toán nhà máy

### 4.1. Bảng dữ liệu thô: environment

| Thành phần | Nội dung |
|---|---|
| Measurement/table | environment |
| Tags | site, line, device_id, sensor_kind |
| Fields | temperature_c, humidity_pct, pressure_kpa, battery_v |
| Timestamp | Thời điểm lấy mẫu UTC |
| Cadence | 10 giây |
| Retention mục tiêu | 30 ngày |

Mỗi point gói các field có cùng thời điểm lấy mẫu. Điều này giúp một row có đủ giá trị liên quan, tránh tạo nhiều row thưa chỉ vì gửi từng field ở timestamp khác nhau.

Ví dụ:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2,pressure_kpa=100.8,battery_v=3.6 1796601600000000000
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.8,humidity_pct=44.1,pressure_kpa=100.7,battery_v=3.6 1796601610000000000
environment,site=south,line=L07,device_id=env-0198,sensor_kind=climate temperature_c=24.3,humidity_pct=51.0,pressure_kpa=99.9,battery_v=3.4 1796601600000000000
~~~

### 4.2. Bảng sự kiện: device_event

Sự kiện có cadence và schema khác phép đo định kỳ, vì vậy tách thành measurement/table riêng.

| Thành phần | Nội dung |
|---|---|
| Measurement/table | device_event |
| Tags | site, line, device_id, event_type |
| Fields | severity, event_code, message, event_id |
| Timestamp | Thời điểm event xảy ra |
| Ví dụ event_type | threshold_crossed, disconnected, door_open |

Ví dụ:

~~~text
device_event,site=north,line=L02,device_id=env-0042,event_type=threshold_crossed severity=2i,event_code="TEMP_HIGH",message="temperature exceeded limit",event_id="evt-90817" 1796601620000000000
device_event,site=north,line=L02,device_id=env-0042,event_type=disconnected severity=3i,event_code="DEVICE_OFFLINE",message="heartbeat missed",event_id="evt-90818" 1796601630000000000
~~~

event_type là tag vì tập loại sự kiện có giới hạn và thường được dùng để lọc. message là field vì nội dung tự do. event_id được lưu thành field trong ví dụ để tránh tăng series cardinality ở TSM. Nếu hệ thống cần tra cứu theo event_id với độ trễ rất thấp, hãy đánh giá một kho tra cứu/index chuyên biệt hoặc một thiết kế tag có kiểm soát cho Core.

Không dùng event timestamp làm thời điểm ingest. Nếu thiết bị gửi muộn sau khi mất mạng, timestamp nguồn giúp dữ liệu xuất hiện đúng vị trí lịch sử. Lưu thêm ingest timestamp ở pipeline hoặc field riêng khi cần đo độ trễ gửi.

### 4.3. Bảng rollup: environment_5m

Dữ liệu tổng hợp có cấu trúc và retention khác dữ liệu thô. Tách thành measurement/table riêng:

| Thành phần | Nội dung |
|---|---|
| Measurement/table | environment_5m |
| Tags | site, line, device_id, sensor_kind |
| Fields | avg_temperature_c, max_temperature_c, min_temperature_c, avg_humidity_pct, sample_count |
| Timestamp | Mốc đầu cửa sổ 5 phút |
| Retention mục tiêu | Khoảng 13 tháng |

Ví dụ:

~~~text
environment_5m,site=north,line=L02,device_id=env-0042,sensor_kind=climate avg_temperature_c=21.6,max_temperature_c=22.1,min_temperature_c=21.2,avg_humidity_pct=44.4,sample_count=30i 1796601600000000000
~~~

Một cửa sổ 5 phút có 30 mẫu nếu cadence 10 giây và không mất dữ liệu. sample_count giúp phân biệt trung bình đủ mẫu với trung bình được tính từ dữ liệu thiếu. Không giả định cửa sổ nào cũng đủ 30 mẫu; kiểm tra count và ghi trạng thái chất lượng nếu cần.

### 4.4. Tại sao không gom mọi thứ vào một bảng?

Gom metrics, events và rollups vào một bảng rộng sẽ tạo nhiều cột null và khó áp dụng retention khác nhau. Ví dụ một row đo nhiệt độ không có event_code, message hay event_id; row sự kiện lại không có humidity hoặc pressure. Schema thưa làm tăng overhead khi lưu trữ và query.

Tách theo ý nghĩa dữ liệu:

- environment: mẫu định kỳ, numeric fields, cadence đều.
- device_event: sự kiện không đều, message/code và severity.
- environment_5m: dữ liệu tổng hợp, ít point hơn và giữ lâu hơn.

Đừng tách thành hàng trăm bảng nhỏ nếu chúng có cùng cấu trúc và query pattern. Mỗi table bổ sung có chi phí metadata, quản trị và trong Core có thể tạo thêm object-store PUT khi persist.

## 5. Khác biệt schema giữa InfluxDB 1.x, 2.x và 3 Core

### 5.1. InfluxDB OSS 1.x — database, retention policy và measurement

Mô hình lưu trữ:

- Database là vùng dữ liệu.
- Retention policy (RP) xác định dữ liệu được giữ bao lâu và replication/shard group behavior.
- Measurement nhóm point có cấu trúc tương tự.
- Tag và field nằm trong point.
- TSM engine index measurement và tag; field value không được index như tag.

Ví dụ tổ chức:

~~~text
database: factory
  retention policy: raw_30d
    measurement: environment
    measurement: device_event
  retention policy: rollup_13m
    measurement: environment_5m
~~~

Ưu điểm:

- InfluxQL phù hợp workload time-series truyền thống.
- RP và Continuous Query (CQ) cung cấp cách quản lý retention và rollup quen thuộc.
- Hệ thống cũ dùng Kapacitor, Chronograf hoặc InfluxQL có thể tiếp tục vận hành với ít thay đổi.

Đánh đổi:

- TSM nhạy với high series cardinality; tag set quá đa dạng làm tăng memory/index pressure.
- Field type trong cùng shard phải nhất quán; không dùng shard boundary như chiến lược schema migration.
- OSS 1.x không phải lựa chọn mặc định cho một triển khai mới nếu cần các tính năng thế hệ mới.
- HA, clustering và vận hành phụ thuộc edition/kiến trúc; không giả định một node OSS tự có failover.

### 5.2. InfluxDB OSS 2.x — organization, bucket và measurement

Mô hình lưu trữ:

- Organization chứa tài nguyên và quyền.
- Bucket là nơi lưu time-series data, kết hợp retention duration.
- Measurement, tag, field và timestamp vẫn theo mô hình TSM.
- Token cấp quyền truy cập theo scope.
- Flux là ngôn ngữ query native phổ biến; InfluxQL có thể dùng qua compatibility API và DBRP mapping.

Ví dụ tổ chức:

~~~text
organization: operations
  bucket: factory_raw_30d
    measurement: environment
    measurement: device_event
  bucket: factory_rollup_13m
    measurement: environment_5m
~~~

Ưu điểm:

- Tổ chức quyền truy cập theo organization, bucket và token.
- Flux hỗ trợ pipeline transform, group, join và thao tác dữ liệu linh hoạt.
- Tasks/checks phù hợp pipeline xử lý và giám sát trong hệ sinh thái 2.x.
- Có thể giữ InfluxQL cho ứng dụng tương thích nếu thiết lập DBRP mapping phù hợp.

Đánh đổi:

- Vẫn chịu các đặc tính cardinality của TSM; không nên chuyển mọi ID duy nhất thành tag.
- Ứng dụng Flux có thể cần chuyển đổi khi đi sang InfluxDB 3.
- InfluxQL trên bucket cần DBRP mapping vì InfluxQL sử dụng mô hình database/retention policy cũ.
- Không nhầm hành vi của InfluxDB Cloud (TSM) với OSS 2.x khi đánh giá durability, queue và query latency.

### 5.3. InfluxDB 3 Core — database, table và column

Mô hình lưu trữ:

- Database chứa nhiều table.
- Table tương đương measurement ở 1.x/2.x.
- Column biểu diễn time, tag và field.
- Tag value là string; field có thể là integer, unsigned integer, float, string hoặc Boolean.
- Row identity kết hợp timestamp và tag set.
- Dữ liệu được persist theo mô hình Parquet/object storage; WAL hỗ trợ đường ingest và recovery.

Trong Core, database tương đương bucket của mô hình 2.x ở góc độ tổ chức dữ liệu. Database cũng hợp nhất khái niệm database + retention policy của 1.x thành một database có retention period. InfluxQL vẫn có thể sử dụng, nhưng DB/RP cũ được ánh xạ vào mô hình database/table của Core.

Điểm phải quyết định trước lần ghi đầu tiên:

1. Chọn các tag column sẽ dùng cho table.
2. Đặt tag theo thứ tự ưu tiên query trong Line Protocol đầu tiên.
3. Giữ tên tag và field không trùng nhau.
4. Giữ table schema đồng nhất, tránh wide/sparse schema.
5. Định nghĩa field type ổn định.

Trong Core, tag column definitions là bất biến theo schema của table. Không đổi cùng một tên column từ tag sang field hoặc ngược lại; tên tag và field trong một table phải duy nhất. Nếu cần thay semantics, tạo tên column mới hoặc table mới rồi chuyển query theo kế hoạch.

Trong Core, lần ghi đầu tiên xác định thứ tự cột vật lý; cột thường xuất hiện sớm hơn có lợi thế khi filter/access. Thứ tự này không thể sắp xếp lại sau đó; tag được thêm sau sẽ nằm ở cuối thứ tự cột. Hãy dùng workload query để quyết định thứ tự tag trước khi production write.

Ví dụ nếu truy vấn thường lọc site rồi device_id, thứ tự tag trong write đầu tiên nên là site, line, device_id, sensor_kind:

~~~text
environment,site=north,line=L02,device_id=env-0042,sensor_kind=climate temperature_c=21.7,humidity_pct=44.2 1796601600000000000
~~~

Ưu điểm:

- SQL qua DataFusion và InfluxQL phù hợp các đội có nền tảng SQL/time-series.
- Object storage và Parquet phù hợp kiến trúc lưu trữ thế hệ mới.
- Cardinality tag cao không gây cùng kiểu memory pressure như TSM.
- Có các API tương thích write v1/v2 để hỗ trợ client hiện có.

Đánh đổi:

- Core là bản open-source single-node; phù hợp edge, non-critical hoặc workload mà một node đáp ứng yêu cầu.
- Core không thay thế Enterprise khi cần HA, multi-node, replicas hoặc long-range historical query/compaction ở quy mô production.
- Schema rộng vẫn tốn resource; quá nhiều tag làm primary key phức tạp và ảnh hưởng sorting.
- Core có giới hạn database, table và column; phải kiểm tra giới hạn đúng version/edition.
  - Theo tài liệu InfluxDB 3 Core hiện hành tại thời điểm biên soạn, giới hạn được công bố gồm tối đa 5 database, 2.000 table trên toàn instance và 500 column mỗi table (bao gồm column time, nên tối đa 499 tag/field column). Đây là giới hạn của Core, không suy rộng sang Enterprise hoặc dịch vụ managed; xác minh tài liệu đúng release trước khi thiết kế gần ngưỡng.
- Tên database, table và retention không còn ánh xạ một-một với v1 theo cách cũ.

### 5.4. Bảng đối chiếu nhanh

| Khái niệm | OSS 1.x | OSS 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Vùng dữ liệu | Database | Organization + bucket | Database |
| Nhóm point | Measurement | Measurement | Table |
| Retention | Retention policy | Bucket retention | Database retention period |
| Tag/field | Tag + field | Tag + field | Tag/field columns |
| Query chính | InfluxQL | Flux; InfluxQL qua DBRP | SQL và InfluxQL |
| Engine/storage | TSM + WAL | TSM + WAL | WAL + Parquet/object storage |
| Cardinality | High series cardinality có thể tăng memory pressure | Tương tự TSM | Cardinality lớn hơn; vẫn kiểm soát tag count và schema width |
| Rollup | Continuous Query | Tasks | Processing/scheduled pipeline tùy edition/cấu hình hoặc hệ thống ngoài |
| Phù hợp | Hệ thống cũ, InfluxQL/Kapacitor | Hệ thống TSM hiện có, Flux | Edge/single-node/non-critical; Enterprise cho yêu cầu production cao hơn |

## 6. Chọn phiên bản theo yêu cầu vận hành

### 6.1. Khi nào tiếp tục với InfluxDB 1.x?

Tiếp tục 1.x có thể hợp lý khi:

- Hệ thống đang ổn định và có chi phí migration lớn.
- Dashboard, Kapacitor task và ứng dụng phụ thuộc InfluxQL.
- Workload đã được đo và cardinality nằm trong giới hạn vận hành.
- Đội ngũ có runbook backup, restore, upgrade và monitoring.
- Chưa có yêu cầu bắt buộc về tính năng của thế hệ mới.

Không nên giữ 1.x chỉ vì “đã chạy lâu”. Đánh giá tuổi đời dependency, phiên bản binary, bản vá bảo mật, support window, HA và khả năng mở rộng trước khi quyết định tiếp tục.

### 6.2. Khi nào chọn OSS 2.x?

OSS 2.x phù hợp khi:

- Hệ thống đã dùng TSM nhưng cần organization, bucket và token model.
- Đội ngũ có Flux query/task/check cần tiếp tục sử dụng.
- Ứng dụng và thư viện client tương thích với API v2.
- Single-node OSS đáp ứng availability requirement hoặc HA được xử lý ở lớp khác có thiết kế rõ ràng.
- Chi phí chuyển sang Core/Enterprise chưa được chứng minh bằng workload.

Đừng coi 2.x chỉ là 1.x có UI mới. Bucket retention, token scope, Flux và API model làm thay đổi cách vận hành.

### 6.3. Khi nào chọn InfluxDB 3 Core?

Core phù hợp khi:

- Muốn thử engine v3, SQL/InfluxQL và kiến trúc Parquet/object storage.
- Workload edge hoặc non-critical có thể chấp nhận single-node.
- Một node đáp ứng throughput, storage và availability requirement.
- Có kế hoạch quản lý object storage, retention và WAL.
- Đội ngũ có thể chấp nhận thay đổi query language và schema.

Core không phải lựa chọn mặc định cho hệ thống production cần HA hoặc multi-node. Tài liệu InfluxData khuyến nghị InfluxDB 3 Enterprise cho workload production mới; Core được định vị là single-node, edge hoặc non-production. Nếu cần HA, multi-node, replicas hoặc historical query/compaction dài hạn, hãy đánh giá Enterprise hoặc dịch vụ managed phù hợp.

### 6.4. Khi nào cần Enterprise hoặc managed service?

Chọn InfluxDB 3 Enterprise hoặc managed product khi yêu cầu gồm:

- High availability và multi-node.
- Read replicas hoặc tách ingest/query theo kiến trúc cluster.
- Historical query dài hạn và compaction.
- Hỗ trợ thương mại, chứng nhận hoặc yêu cầu bảo mật tổ chức.
- Không muốn tự quản lý toàn bộ control plane và hạ tầng.

So sánh tổng chi phí gồm license/service, object storage, compute, network, backup, on-call và migration. Không chỉ so giá binary hoặc số node.

### 6.5. Decision matrix

| Tình huống | Hướng lựa chọn ban đầu | Điều phải xác minh |
|---|---|---|
| Hệ thống 1.x đang ổn định, InfluxQL/Kapacitor sâu | Tiếp tục 1.x có kế hoạch | Support, cardinality, HA, backup và roadmap |
| Hệ thống cần Flux tasks/check, TSM đang đáp ứng | OSS 2.x | Flux dependency, bucket retention, token và HA |
| Edge gateway một node, workload non-critical | InfluxDB 3 Core | Disk/object store, restart, retention và capacity |
| Production mới cần HA/multi-node | InfluxDB 3 Enterprise hoặc managed | RPO/RTO, replica, compaction, security, cost |
| Đang dùng 2.x và cần SQL/Parquet/high-cardinality | Đánh giá migration 3 | Query conversion, schema, API, retention và rollback |
| Cần query SQL quan hệ phức tạp/transaction nhiều bảng | Đánh giá thêm relational/analytics store | InfluxDB không thay thế mọi OLTP/warehouse workload |

## 7. Query workload quyết định schema như thế nào?

### 7.1. Query A — Dashboard theo site và line

Câu hỏi: nhiệt độ trung bình mỗi dây chuyền trong một giờ gần nhất.

Điều kiện lọc site và nhóm line xuất hiện thường xuyên, nên site và line là tag. temperature_c là field số.

InfluxQL:

~~~sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'north'
GROUP BY time(5m), "line" fill(null);
~~~

Flux trong OSS 2.x:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "north"
    )
    |> group(columns: ["line"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

SQL trong Core:

~~~sql
SELECT
    time,
    line,
    device_id,
    temperature_c
FROM environment
WHERE time >= '2026-12-07T00:00:00Z'
  AND time < '2026-12-07T01:00:00Z'
  AND site = 'north'
ORDER BY time DESC
LIMIT 1000;
~~~

Ví dụ Core trên trả mẫu thô để dashboard tự aggregate hoặc query layer tổng hợp tiếp. Với truy vấn tổng hợp, hãy kiểm tra hàm time-bucket và cú pháp SQL được hỗ trợ bởi đúng phiên bản Core.

### 7.2. Query B — Tra cứu một thiết bị

Câu hỏi: thiết bị env-0042 có nhiệt độ và pin như thế nào trong 30 phút qua?

Nếu device_id là tag, query có thể lọc bằng equality. Trên TSM, tag được index nhưng phải đánh giá chi phí series cardinality. Trên Core, device_id là thành phần primary key và phù hợp nếu truy vấn thiết bị thường xuyên.

InfluxQL:

~~~sql
SELECT "temperature_c", "battery_v"
FROM "environment"
WHERE time >= now() - 30m
  AND "device_id" = 'env-0042'
ORDER BY time DESC;
~~~

Flux:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r.device_id == "env-0042" and
        (r._field == "temperature_c" or r._field == "battery_v")
    )
    |> sort(columns: ["_time"], desc: true)
~~~

SQL Core:

~~~sql
SELECT time, temperature_c, battery_v
FROM environment
WHERE device_id = 'env-0042'
  AND time >= '2026-12-07T00:30:00Z'
  AND time < '2026-12-07T01:00:00Z'
ORDER BY time DESC;
~~~

Nếu thiết bị có ID ngẫu nhiên, tăng liên tục và không phải dimension truy vấn, đừng tự động biến ID đó thành tag trên TSM. Đưa ID vào field hoặc kho khác nếu cần lookup hiếm.

### 7.3. Query C — Phân tích sự kiện

Câu hỏi: các sự kiện threshold_crossed severity cao tại site north trong 24 giờ.

InfluxQL:

~~~sql
SELECT "severity", "event_code", "message", "event_id"
FROM "device_event"
WHERE time >= now() - 24h
  AND "site" = 'north'
  AND "event_type" = 'threshold_crossed'
  AND "severity" >= 2
ORDER BY time DESC;
~~~

Flux:

~~~flux
from(bucket: "factory_raw_30d")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "device_event" and
        r.site == "north" and
        r.event_type == "threshold_crossed" and
        r._field == "severity"
    )
    |> filter(fn: (r) => r._value >= 2)
    |> sort(columns: ["_time"], desc: true)
~~~

SQL Core:

~~~sql
SELECT time, device_id, severity, event_code, message, event_id
FROM device_event
WHERE site = 'north'
  AND event_type = 'threshold_crossed'
  AND severity >= 2
  AND time >= '2026-12-06T01:00:00Z'
  AND time < '2026-12-07T01:00:00Z'
ORDER BY time DESC;
~~~

Event ID trong ví dụ là field; nếu cần truy vấn trực tiếp bằng event_id, đánh giá thêm index/store chuyên biệt. Không hy sinh cardinality và chi phí primary key nếu truy vấn ID không phải workload phổ biến.

## 8. Chọn query language và tính tương thích

### 8.1. InfluxQL

InfluxQL phù hợp khi:

- Ứng dụng cũ đã dùng SELECT, WHERE, GROUP BY time và retention policy.
- Dashboard/Grafana đã có query InfluxQL.
- Đội ngũ muốn giữ cách query time-series gần với InfluxDB 1.x.

InfluxQL có mô hình v1 database + retention policy. Khi dùng với OSS 2.x bucket, cần DBRP mapping để ánh xạ bucket vào database/retention policy. Trong Core 3, database và table tương ứng với mô hình mới; không giả định mọi tên resource cũ được giữ nguyên.

### 8.2. Flux

Flux là lựa chọn phổ biến trong InfluxDB OSS 2.x khi cần pipeline biến đổi:

- filter và range.
- group, aggregateWindow.
- join giữa các stream.
- pivot, map và xử lý dữ liệu theo bước.
- tasks và các workflow dựa trên Flux.

Đánh đổi là đội ngũ phải duy trì kiến thức Flux và kiểm tra khả năng tương thích khi chuyển sang thế hệ 3. Không giả định một Flux script sẽ chạy nguyên trạng trên Core 3; cần chuyển đổi và kiểm thử kết quả.

### 8.3. SQL trong InfluxDB 3

SQL của Core 3 dùng Apache Arrow DataFusion. SQL phù hợp với đội ngũ đã quen SELECT, WHERE, GROUP BY và biểu thức SQL. InfluxQL vẫn có mặt cho tương thích query time-series.

SQL không làm Core trở thành cơ sở dữ liệu OLTP đầy đủ. Hãy kiểm tra các tính năng cần thiết như join, transaction, update/delete, constraints và query semantics theo tài liệu đúng edition. Không chọn InfluxDB chỉ vì có SQL nếu workload thực chất là giao dịch quan hệ.

### 8.4. Bảng chọn query language

| Phiên bản | Query ưu tiên | Tương thích cần chú ý |
|---|---|---|
| OSS 1.x | InfluxQL | TICKscript/Kapacitor và client cũ |
| OSS 2.x | Flux | InfluxQL cần DBRP mapping |
| InfluxDB 3 Core | SQL hoặc InfluxQL | Không coi Flux pipeline là tương thích tự động |
| InfluxDB 3 Enterprise/managed | SQL hoặc InfluxQL theo edition | Kiểm tra API, feature và license của sản phẩm cụ thể |

## 9. Retention, rollup và chi phí lưu trữ

### 9.1. Chia dữ liệu theo vòng đời

Một chính sách mẫu:

| Dữ liệu | Độ chi tiết | Retention | Mục đích |
|---|---|---:|---|
| environment raw | 10 giây | 30 ngày | Debug, dashboard gần đây |
| device_event | Theo sự kiện | 400 ngày | Audit vận hành và phân tích sự cố |
| environment_5m | 5 phút | 13 tháng | Trend và báo cáo |
| environment_1h | 1 giờ | 3–5 năm nếu cần | Báo cáo dài hạn, compliance |

Đây là mục tiêu nghiệp vụ minh họa. Xác nhận yêu cầu pháp lý, chi phí và độ chính xác cần thiết trước khi đặt retention.

Trong Core, database mới mặc định không hết hạn dữ liệu nếu không cấu hình retention; tài liệu hiện hành nêu retention period thực tế tối thiểu là 1 giờ. Vì retention là cấp database, không thể đặt raw 30 ngày và event 400 ngày trong cùng database rồi mong mỗi table tự hết hạn khác nhau.

### 9.2. Cách triển khai theo phiên bản

- **1.x:** database + retention policy; Continuous Query hoặc job ngoài tạo rollup.
- **2.x:** tách bucket theo retention/access; Tasks hoặc pipeline ngoài tạo rollup.
- **3 Core:** database có retention period; database thay cho bucket ở mô hình 2.x và hợp nhất database/RP của 1.x. Vì retention áp dụng ở cấp database, hãy tách database nếu raw, event và rollup có thời gian lưu khác nhau.

Ví dụ Core:

~~~bash
influxdb3 create database \
  --retention-period 30d \
  factory_raw
~~~

Ví dụ tạo database rollup:

~~~bash
influxdb3 create database \
  --retention-period 400d \
  factory_rollup
~~~

Ví dụ database events:

~~~bash
influxdb3 create database \
  --retention-period 400d \
  factory_events
~~~

Kiểm tra số lượng database trước khi phân tách. InfluxDB 3 Core có giới hạn số database, table và column theo tài liệu hiện hành; không tạo database mới cho từng site hoặc thiết bị.

### 9.3. Tính lợi ích của rollup

Raw data có 600 point mỗi 10 giây, tương đương 5.184.000 point/ngày. Nếu rollup mỗi thiết bị một point/5 phút:

~~~text
600 devices * 288 five-minute windows/day = 172,800 points/day
~~~

Rollup giảm số point khoảng 30 lần so với raw trong ví dụ. Lợi ích thật phụ thuộc số field, encoding, tag, compression và query workload. Không xóa raw trước khi xác minh rollup đủ mẫu, đúng timezone và không mất cửa sổ.

### 9.4. Các khoản chi phí thường bị bỏ quên

- Index/series metadata và memory trong TSM.
- Object storage PUT/GET và request overhead trong Core.
- WAL, cache, compaction và temporary disk.
- Replica/HA, backup, cross-region replication.
- Network egress và query concurrency.
- Chi phí chạy job rollup và backfill.
- Thời gian on-call, nâng cấp, migration và kiểm thử restore.

Nhiều table có thể giúp Core cô lập schema và prune file tốt hơn, nhưng cũng làm tăng số object-storage PUT. Một table quá rộng lại làm query và persistence nặng hơn. Tối ưu là tìm điểm cân bằng theo workload.

## 10. Các đánh đổi schema quan trọng

### 10.1. Một measurement/table rộng hay nhiều table hẹp?

| Lựa chọn | Ưu điểm | Nhược điểm |
|---|---|---|
| Một table rộng | Dễ query chung, ít table | Nhiều cột, null, schema khó quản lý |
| Nhiều table theo semantic shape | Schema tập trung, query có thể prune tốt | Tăng metadata và object-store operations |
| Một table mỗi thiết bị | Dễ cô lập từng thiết bị | Table explosion, query khó tổng hợp, vận hành phức tạp |

Với bài toán nhà máy, ba table environment, device_event và environment_5m là điểm khởi đầu hợp lý. Chỉ tách thêm khi cadence, kiểu dữ liệu, quyền truy cập hoặc query workload khác đáng kể.

### 10.2. Tag cardinality hay query speed?

Trong TSM, tag index giúp filter nhanh nhưng mỗi tổ hợp tag tạo series. Tăng cardinality có thể làm tăng RAM, index và chi phí compaction. Dùng tag cho dimension thường truy vấn; field cho giá trị biến động và ID duy nhất ít lọc.

Trong Core, cardinality tag cao được hỗ trợ tốt hơn, nhưng tag set vẫn tạo primary key. Quá nhiều tag làm sorting phức tạp. Không dùng lợi thế cardinality để tạo schema vô hạn.

### 10.3. Wide schema và sparse schema

Wide schema có quá nhiều tag/field column. Sparse schema có nhiều null vì các loại row không cùng cấu trúc hoặc các field được ghi ở timestamp khác nhau.

Trong Core, table schema nên đồng nhất. Ghi các field của cùng một phép đo ở cùng timestamp để tạo row hoàn chỉnh. Nếu một loại event có cột hoàn toàn khác, tách table. Tránh tạo một table có hàng trăm field hiếm khi cùng xuất hiện.

### 10.4. Field type và unit

Không để cùng field thay đổi kiểu giữa các producer:

- temperature_c luôn là float.
- sample_count luôn là integer.
- online luôn là Boolean.
- event_code luôn là string.
- timestamp luôn theo UTC và precision đã thỏa thuận.

Đặt đơn vị trong tên field hoặc metadata rõ ràng. Không trộn Celsius và Fahrenheit vào cùng temperature_c. Nếu đổi semantics, dùng field mới hoặc migration có kiểm soát.

### 10.5. Thứ tự tag ở Core 3

Lần ghi đầu tiên xác định physical column order. Nếu query chủ yếu lọc site rồi line rồi device_id, hãy ghi tag theo thứ tự đó ở point đầu tiên của table. Sau khi table đã nhận dữ liệu, không thể reorder cột cũ bằng cách đổi thứ tự trong producer.

Do đó, hãy chạy schema review trước khi bật ingest production. Gửi một point thử nghiệm không có tag đầy đủ có thể làm schema khởi tạo khác dự kiến.

## 11. Vận hành và capacity planning

### 11.1. Các chỉ số phải theo dõi

| Nhóm | Chỉ số |
|---|---|
| Ingest | Points/s, bytes/s, batch size, write latency, write errors |
| Producer | Telegraf buffer usage, dropped metrics, retry count |
| Query | p50/p95/p99, query concurrency, timeout, scanned data |
| TSM | Series cardinality, memory, WAL, cache, compaction, disk free |
| Core | WAL flush latency, object-store errors, Parquet persistence, query latency, table/column limits |
| Retention | Raw/rollup volume, expiration rate, backfill lag |
| Availability | Node health, readiness, restart count, failover time |
| Data quality | Missing sequence, stale device, null rate, sample_count, duplicate event |

Đặt alert theo SLO và baseline. Ví dụ, write latency tăng trong khi ingest rate không đổi có thể do disk, WAL, network hoặc cardinality; không mặc định nguyên nhân là CPU.

### 11.2. Ước lượng capacity

Tối thiểu cần ước lượng:

1. Point/s và burst.
2. Bytes/point sau serialization.
3. Raw retention và rollup retention.
4. Số series/tag set trong TSM.
5. Số table/column trong Core.
6. WAL/buffer và headroom khi compaction hoặc backfill.
7. Backup/restore bandwidth và RTO.

Không suy dung lượng disk chỉ từ số point. Đo compression ratio với dữ liệu thực; string field dài, tag set lớn và cardinality khác nhau làm storage thay đổi mạnh.

### 11.3. Telegraf và ingest boundary

Telegraf phù hợp thu thập host, network, database và sensor metrics. Hãy chuẩn hóa tag/field ở pipeline:

- Gán site, line, device_id từ inventory đáng tin cậy.
- Chuẩn hóa tên field và unit.
- Không tạo tag từ giá trị ngẫu nhiên hoặc message tự do.
- Kiểm tra timestamp và precision.
- Đặt batch/buffer phù hợp outage window.
- Theo dõi dropped metrics và retry.
- Tách output theo bucket/database khi retention hoặc quyền khác nhau.

Không để Telegraf tự tạo dimension từ mọi thuộc tính JSON mà không có schema contract. Một tag mới không kiểm soát có thể làm series cardinality tăng rất nhanh trên TSM hoặc làm table schema rộng hơn dự kiến trên Core.

### 11.4. Backup, restore và DR

Version quyết định cách backup:

- TSM 1.x/2.x: kiểm tra backup database/bucket, metadata, WAL và quy trình restore theo đúng version.
- Core 3: kiểm tra object storage, WAL/catalog state và hướng dẫn backup/restore đúng edition.
- Enterprise/managed: kiểm tra snapshot, replica và SLA do sản phẩm cung cấp.

Backup thành công chưa chứng minh restore thành công. Thực hiện restore drill, query đối soát count/sequence và đo RPO/RTO. Không dùng file backup của version khác để suy đoán tương thích.

### 11.5. Availability và blast radius

- Một node có thể đáp ứng workload nhưng tạo single point of failure.
- HA không chỉ là có hai process; cần replication, quorum/consistency semantics và fencing.
- Tách raw và rollup theo quyền/retention có thể giảm blast radius.
- Không chia database quá nhỏ nếu edition có giới hạn số database.
- Khi chọn Core, chấp nhận rõ giới hạn single-node hoặc đặt nó ở edge và đồng bộ dữ liệu lên hệ thống có HA.

## 12. Lộ trình chuyển từ 1.x/2.x sang 3

Không xem API compatibility là data migration. Client v1/v2 có thể giúp ghi vào Core, nhưng không tự chuyển retention, query, schema và operational semantics.

### Giai đoạn 1 — Inventory

Thu thập:

- Database, retention policy, bucket và organization.
- Measurement, tag key/value cardinality, field key/type.
- Series cardinality, ingest rate, burst và query latency.
- InfluxQL, Flux, CQ, Tasks, Kapacitor, dashboards và client library.
- Retention, backup, restore, security và token.
- Các tích hợp phụ thuộc endpoint hoặc behavior riêng.

### Giai đoạn 2 — Mapping schema

| Nguồn 1.x/2.x | Đích Core 3 | Công việc |
|---|---|---|
| Database + RP (1.x) | Database | Hợp nhất retention semantics |
| Bucket (2.x) | Database | Map retention/access |
| Measurement | Table | Kiểm tra tên và schema |
| Tag | Tag column | Chọn thứ tự query priority |
| Field | Field column | Giữ kiểu và tên |
| CQ/Task | Processing/scheduled pipeline | Viết lại và kiểm thử |
| Flux query | SQL hoặc InfluxQL | Chuyển và so sánh kết quả |

Không chỉ đổi tên measurement thành table. Kiểm tra tag order, tag/field naming, timestamp, type, sparse schema và retention.

### Giai đoạn 3 — Pilot

Chọn một site hoặc một nhóm thiết bị đại diện:

1. Tạo database/table đích.
2. Ghi dữ liệu mẫu.
3. Kiểm tra schema và column order.
4. Chạy query dashboard quan trọng.
5. So sánh aggregate với nguồn.
6. Thử retention và backup/restore.
7. Đo ingest/query/cost trong cửa sổ đủ dài.

### Giai đoạn 4 — Dual-write hoặc replay

Dual-write có thể giúp so sánh hai hệ thống nhưng tăng tải và có thể tạo sai khác do timestamp, precision hoặc retry. Tốt hơn là dùng một nguồn sự thật như message log/queue để phát lại vào hai đích trong pilot.

Ghi cùng timestamp nguồn, cùng schema version và run ID. Đối soát theo window, tag set, sequence, min/max/avg và số event. Không chỉ so tổng count vì duplicate identity có thể làm count khác nhau.

### Giai đoạn 5 — Cutover và rollback

- Chọn cửa sổ cutover và dừng/đóng băng producer theo kế hoạch.
- Đợi backlog và replay lag về 0.
- Xác nhận query/dashboard, alert, retention và backup.
- Chuyển write endpoint.
- Theo dõi write errors, query latency, missing sequence và object storage.
- Giữ hệ thống cũ read-only trong khoảng rollback đã định.
- Chỉ ngừng hệ thống cũ sau khi chủ sở hữu dữ liệu xác nhận đối soát.

Rollback phải có đường ghi rõ ràng. Nếu hai hệ thống cùng nhận write nhưng không có nguồn event canonical, việc quay lại có thể gây thiếu hoặc trùng dữ liệu.

## 13. Bài tập quyết định cho workload nhà máy

### Bài 1 — 600 thiết bị, 10 giây một mẫu

Có nên tạo 600 measurement riêng không?

**Đáp án:** Không. Dùng measurement/table environment và tag device_id. Tách theo loại dữ liệu hoặc schema, không tách theo từng thiết bị.

### Bài 2 — device_id có phải tag không?

Hệ thống có 600 thiết bị cố định, dashboard thường lọc theo device_id. Quyết định?

**Đáp án:** Tag là lựa chọn hợp lý. Với TSM, 600 giá trị cần được tính vào series cardinality; với Core, device_id là thành phần primary key và nên được đặt thứ tự theo query priority.

### Bài 3 — request_id duy nhất mỗi request

Có nên đưa request_id vào tag trong TSM không?

**Đáp án:** Thường không. Cardinality có thể tăng gần theo số request. Dùng field hoặc hệ thống trace/log chuyên dụng nếu cần tìm kiếm theo ID.

### Bài 4 — event message tự do

Message có nên là tag không?

**Đáp án:** Không. Message có nhiều giá trị và không phải dimension ổn định. Lưu thành string field.

### Bài 5 — event_type hữu hạn

event_type chỉ có threshold_crossed, disconnected, door_open. Có thể là tag không?

**Đáp án:** Có, vì tập giá trị nhỏ và thường được lọc. Vẫn cần đánh giá query và tag count tổng thể.

### Bài 6 — Rollup 5 phút

Một ngày có 600 thiết bị và 288 cửa sổ 5 phút. Có bao nhiêu rollup point nếu mỗi thiết bị có một point/cửa sổ?

**Đáp án:** 600 × 288 = 172.800 point/ngày.

### Bài 7 — Dữ liệu raw và rollup có retention khác nhau

Nên đặt chung một bucket/database không?

**Đáp án:** Có thể nếu retention và access giống nhau. Nếu retention khác, tách bucket ở 2.x; tách RP trong 1.x; tách database trong Core 3 vì retention gắn với database.

### Bài 8 — Hệ thống đang dùng InfluxQL và Kapacitor

Có nên chuyển ngay sang Core không?

**Đáp án:** Không. Kiểm kê dependency và đánh giá chi phí chuyển query/alert trước. Có thể tiếp tục 1.x nếu phù hợp hoặc lập migration pilot sang Enterprise/Core tùy yêu cầu.

### Bài 9 — Đội ngũ dùng Flux joins và tasks

Phiên bản nào ít thay đổi nhất?

**Đáp án:** OSS 2.x tiếp tục hỗ trợ workload Flux. Khi chuyển 3, cần chuyển Flux pipeline sang SQL/InfluxQL hoặc processing pipeline tương ứng và kiểm thử.

### Bài 10 — Production cần HA

Core single-node có đáp ứng không?

**Đáp án:** Không đáp ứng HA/multi-node chỉ bằng bản Core single-node. Đánh giá InfluxDB 3 Enterprise hoặc managed service theo yêu cầu.

### Bài 11 — Core table có nhiều field khác nhau

Một table có 450 cột, nhiều cột hiếm xuất hiện. Rủi ro?

**Đáp án:** Wide và sparse schema làm tăng resource và query overhead; Core có giới hạn column theo version. Tách các nhóm field có schema/cadence khác nhau.

### Bài 12 — Tag order Core

Query thường lọc site trước device_id. Nên làm gì?

**Đáp án:** Trong lần ghi đầu tiên, đưa site trước device_id. Core xác định physical column order ở lần ghi đầu và không thể reorder cột cũ sau đó.

### Bài 13 — Cần giữ event 400 ngày và raw 30 ngày

Core nên tổ chức thế nào?

**Đáp án:** Dùng database riêng cho raw và events, mỗi database có retention phù hợp. Tính vào giới hạn database của Core.

### Bài 14 — Chuyển API nhưng không chuyển dữ liệu

Client v2 ghi được vào Core. Điều đó có nghĩa dashboard Flux chạy nguyên vẹn không?

**Đáp án:** Không. Write API compatibility không đảm bảo query language, retention, task hoặc operational semantics tương thích.

### Bài 15 — Chọn phiên bản cuối cùng

Nhà máy mới cần HA, SQL, historical query dài và support thương mại. Lựa chọn?

**Đáp án:** Đánh giá InfluxDB 3 Enterprise hoặc managed offering phù hợp. Core single-node phù hợp edge/non-critical, không phải đáp án cho yêu cầu HA.

## 14. Checklist trước khi chốt schema và phiên bản

### Schema

- [ ] Mỗi measurement/table mô tả một loại dữ liệu có cấu trúc nhất quán.
- [ ] Tag chỉ chứa metadata dùng để filter/group hoặc nhận diện nguồn.
- [ ] Field chứa giá trị đo và dữ liệu biến động.
- [ ] Không có tag value tự do như message, hash hoặc request ID nếu không cần.
- [ ] Field type và unit được chuẩn hóa.
- [ ] Timestamp lấy từ thời điểm sự kiện và dùng UTC.
- [ ] Không tạo measurement/table cho từng thiết bị.
- [ ] Event và rollup được tách khi cadence/retention/schema khác.
- [ ] Với TSM, đã ước lượng và đo series cardinality.
- [ ] Với Core, đã kiểm tra tag order, primary key, wide/sparse schema và column limits.

### Phiên bản và edition

- [ ] Đã xác định yêu cầu HA, replica, RPO và RTO.
- [ ] Đã chọn query language theo dependency hiện có.
- [ ] Đã xác minh retention semantics của phiên bản.
- [ ] Đã phân biệt OSS 2.x với Cloud TSM.
- [ ] Đã phân biệt Core single-node với Enterprise/managed.
- [ ] Đã kiểm tra giới hạn database/table/column đúng edition/version.
- [ ] Đã xác định backup, restore, upgrade và rollback path.

### Vận hành

- [ ] Đã đo ingest rate, burst, query latency và bytes/point.
- [ ] Đã đặt retention cho raw, events và rollup.
- [ ] Đã tính buffer, WAL, disk/object storage và headroom.
- [ ] Đã cấu hình Telegraf schema/serializer có kiểm soát.
- [ ] Đã có alert cho write error, dropped metrics, buffer, storage và query latency.
- [ ] Đã chạy restore drill.
- [ ] Đã kiểm tra dashboard/alert sau migration.
- [ ] Có manifest để đối soát dữ liệu trước/sau cutover.

## 15. Kết luận kỹ thuật

Không có một schema tối ưu cho mọi thế hệ InfluxDB. Với TSM 1.x/2.x, tag index làm query theo dimension nhanh hơn nhưng high series cardinality có thể làm tăng memory và chi phí vận hành. Với Core 3, cardinality cao được hỗ trợ tốt hơn, nhưng tag set là primary key; thứ tự cột đầu tiên, số tag, schema width và sparsity vẫn quan trọng.

Chọn phiên bản theo workload và yêu cầu vận hành:

- Tiếp tục 1.x nếu hệ thống cũ có lý do rõ ràng và đã được vận hành tốt.
- Dùng OSS 2.x khi cần bucket/token/Flux và TSM vẫn đáp ứng.
- Dùng Core 3 cho edge, non-critical hoặc single-node workload.
- Dùng Enterprise/managed khi production cần HA, multi-node, replicas, historical compaction hoặc support tương ứng.

Đối với bài toán nhà máy, ba schema environment, device_event và environment_5m tạo ranh giới rõ giữa phép đo, sự kiện và dữ liệu tổng hợp. Tách raw/events/rollup theo retention và quyền truy cập. Sau đó đo cardinality, ingest, query latency và chi phí trên dữ liệu đại diện trước khi chốt triển khai.

## 16. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
- [InfluxDB 1.x — Retention policies](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/).
- [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB OSS 2.x — Query with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/).
- [InfluxDB OSS 2.x — Query with InfluxQL and DBRP mapping](https://docs.influxdata.com/influxdb/v2/query-data/influxql/).
- [InfluxDB 3 — Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/).
- [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB 3 Core — Manage databases and retention](https://docs.influxdata.com/influxdb3/core/admin/databases/).
- [InfluxDB 3 Core — Query with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/).
- [InfluxDB 3 Core — Query with InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/influxql/).

**Ghi nhớ:** Hãy bắt đầu từ câu hỏi vận hành và truy vấn, sau đó mới quyết định tag/field, measurement/table, retention và phiên bản. Schema tốt giảm chi phí query, ingest và migration. Quyết định edition phải khớp yêu cầu HA, historical query, support và ngân sách vận hành; một API tương thích không có nghĩa toàn bộ schema và ứng dụng đã tương thích.
