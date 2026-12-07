# Vai trò khóa chính, sắp xếp dữ liệu và thiết kế tag

> **Chương:** Bộ máy InfluxDB 3  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế schema cho InfluxDB 3 Core và những điểm tương ứng trong InfluxDB 3 Enterprise. Bài giải thích khóa chính tự sinh từ timestamp và tag set, cách khóa nhận diện một point, ảnh hưởng của thứ tự tag tới thứ tự cột và dữ liệu Parquet, cách chọn tag theo workload truy vấn, cùng khác biệt cardinality so với InfluxDB OSS 1.x/2.x dùng TSM.

## 1. Tại sao khóa chính và tag phải được thiết kế cùng nhau?

Một hệ thống giám sát nhà máy có thể ghi nhiệt độ, độ ẩm và trạng thái của hàng nghìn cảm biến. Mỗi point cần trả lời ba câu hỏi:

- Dữ liệu thuộc bảng/measurement nào?
- Point đến từ thiết bị, khu vực hoặc ngữ cảnh nào?
- Point được quan sát tại thời điểm nào?

Trong InfluxDB 3, timestamp và tag set phối hợp để nhận diện một hàng dữ liệu. Field lưu giá trị đo, còn tag cung cấp thông tin định danh và ngữ cảnh. Cách chọn tag vì vậy ảnh hưởng đồng thời tới tính duy nhất của point, cách ghi dữ liệu trùng, thứ tự lưu trữ và hiệu quả truy vấn.

Ví dụ, hai cảm biến cùng gửi nhiệt độ 24 °C vào cùng một thời điểm. Nếu cả hai point có cùng table, cùng tag set và cùng timestamp, hệ thống xem chúng là cùng một định danh point. Nếu thiếu tag sensor_id, dữ liệu của hai cảm biến có nguy cơ bị gộp vào cùng một hàng.

Bài này tập trung vào mô hình **InfluxDB 3 Core 3.x**; các nguyên tắc khóa chính và thứ tự tag cũng được tài liệu InfluxDB 3 Enterprise mô tả. Những chi tiết riêng của Enterprise sẽ được ghi rõ. Không áp dụng quy tắc cardinality của TSM 1.x/2.x cho InfluxDB 3.

Sau bài học, người học có thể:

- Mô tả khóa chính của một hàng trong InfluxDB 3.
- Phân biệt tag set, field set và timestamp trong định danh point.
- Giải thích điều gì xảy ra khi ghi trùng cùng table, tag set và timestamp.
- Chọn tag để định danh thiết bị, service, region, tenant hoặc event.
- Phân biệt số lượng tag value với số lượng tag column.
- Thiết kế thứ tự tag theo truy vấn thường dùng.
- Hiểu vì sao lần ghi đầu tiên có ý nghĩa đối với thứ tự cột và sort order.
- Dùng SQL và line protocol để kiểm chứng thiết kế.
- Nhận biết khác biệt cardinality giữa TSM 1.x/2.x và InfluxDB 3.
- Lập kế hoạch tạo bảng hoặc migration khi cần thay đổi schema đã hình thành.

## 2. Mô hình dữ liệu của InfluxDB 3

InfluxDB 3 tổ chức dữ liệu theo cấu trúc:

~~~text
Database
  └── Table
        ├── time
        ├── tag columns
        └── field columns
~~~

- **Database** là vùng lưu trữ dữ liệu logic; khái niệm này tương đương bucket trong InfluxDB v2 và database/retention policy trong mô hình InfluxDB v1.
- **Table** là nhóm dữ liệu có cấu trúc chung; tương đương measurement trong InfluxDB v1/v2.
- **Tag** là cột metadata dạng chuỗi, thường dùng để nhận diện nguồn hoặc ngữ cảnh.
- **Field** là cột chứa giá trị đo hoặc dữ liệu nghiệp vụ.
- **Time** là timestamp của point, có độ phân giải nanosecond trong mô hình dữ liệu InfluxDB 3.

Một hàng có thể biểu diễn như sau:

| time | region | host | sensor_id | temperature_c | humidity_pct |
| --- | --- | --- | --- | ---: | ---: |
| 2026-12-07T08:00:00Z | ap-southeast-1 | edge-07 | s-17 | 23.7 | 61.2 |
| 2026-12-07T08:00:00Z | ap-southeast-1 | edge-07 | s-18 | 24.1 | 58.9 |
| 2026-12-07T08:01:00Z | ap-southeast-1 | edge-07 | s-17 | 23.8 | 61.0 |

Trong ví dụ này:

- region, host, sensor_id là tag columns.
- temperature_c, humidity_pct là field columns.
- time là timestamp.
- Hai cảm biến có cùng thời điểm nhưng khác sensor_id, vì vậy tag set khác nhau và hai point có định danh riêng.

Trong InfluxDB 3, tag values chỉ là chuỗi. Field có thể là integer, unsigned integer, float, string hoặc boolean. Không lưu số đo nhiệt độ thành tag chỉ vì nó có thể được lọc; số đo là field.

## 3. Khóa chính của một hàng trong InfluxDB 3

### 3.1. Khóa được xác định tự động

Trong InfluxDB 3 Core, khóa chính của một hàng là tổ hợp:

~~~text
primary key = timestamp + tag set
~~~

Table xác định phạm vi của khóa. Tag set là tập các cặp tag key/value của point. Field set không nằm trong khóa chính.

Có thể hình dung:

~~~text
Table: sensor_readings

Tag set:
  region=ap-southeast-1
  host=edge-07
  sensor_id=s-17

Timestamp:
  2026-12-07T08:00:00Z

Primary key của hàng:
  (region, host, sensor_id, time)
~~~

Đây là khóa do InfluxDB xác định từ schema và point được ghi. Người dùng không khai báo một cột PRIMARY KEY bằng SQL như trong một cơ sở dữ liệu quan hệ thông thường.

### 3.2. Field không làm point trở nên duy nhất

Hai line protocol sau có cùng table, tag set và timestamp:

~~~text
sensor_readings,region=ap-southeast-1,host=edge-07,sensor_id=s-17 temperature_c=23.7 1796630400000000000
sensor_readings,region=ap-southeast-1,host=edge-07,sensor_id=s-17 humidity_pct=61.2 1796630400000000000
~~~

Cả hai ghi cùng một định danh point. InfluxDB 3 Core hợp nhất field set của các lần ghi trùng; kết quả logic có thể chứa cả temperature_c và humidity_pct trong cùng hàng.

Việc thêm một field như version=2i, sequence=10i hoặc event_number=3i không thay đổi khóa chính. Field mới không tạo ra một point riêng.

### 3.3. Tag null không tham gia tag set của khóa

Tài liệu InfluxDB 3 xác định các tag có giá trị NULL không nằm trong tag set của khóa chính. Trong line protocol, tag value rỗng không được chấp nhận; nếu một tag không có giá trị, hãy bỏ tag đó khỏi tag set.

Điều này quan trọng khi thiết kế tag tùy chọn. Ví dụ, nếu tenant_id vắng mặt ở một số point, đừng tùy tiện thay giá trị thiếu bằng chuỗi rỗng. Hãy quyết định rõ point thuộc tenant nào và cách biểu diễn trường hợp không có tenant.

### 3.4. Vì sao khóa chính quan trọng?

Khóa chính quyết định liệu hai lần ghi có phải cùng một point hay không. Nếu thiếu một tag định danh, dữ liệu của hai nguồn có thể va chạm. Nếu timestamp bị làm tròn quá thô, nhiều event khác nhau có thể rơi vào cùng một định danh.

Thiết kế đúng cần bảo đảm:

- Những point phải tách riêng có tag set khác nhau hoặc timestamp khác nhau.
- Những field thuộc cùng một phép đo logic có thể được ghi cùng tag set và timestamp.
- Không dựa vào field value để phân biệt point.
- Không dùng ghi đè cùng khóa để triển khai trạng thái mới nhất trong InfluxDB 3 Core.

## 4. Ghi trùng point và hành vi overwrite trong Core

### 4.1. Các field khác nhau được hợp nhất

Nếu cùng table, tag set và timestamp nhưng các lần ghi có field keys khác nhau, InfluxDB 3 Core hợp nhất các field set của các lần ghi trùng.

Ví dụ:

~~~text
device_metrics,device_id=m-01 cpu_usage=42.5 1796630400000000000
device_metrics,device_id=m-01 memory_used_bytes=8589934592u 1796630400000000000
~~~

Hai dòng có thể tạo một hàng với cả cpu_usage và memory_used_bytes, vì chúng cùng định danh point và bổ sung field khác nhau.

### 4.2. Ghi đè cùng field không xác định

Nếu hai lần ghi trùng khóa cùng đặt một field nhưng giá trị khác nhau, InfluxDB 3 Core không bảo đảm giá trị nào được giữ lại. Query có thể trả về một trong hai giá trị; kết quả phụ thuộc write rate, thời điểm flush/snapshot, compaction và cách dữ liệu đi qua các ingest node trong môi trường cluster.

Ví dụ không nên dùng để cập nhật trạng thái:

~~~text
device_status,device_id=sensor01 status="active" 1700000000000000000
device_status,device_id=sensor01 status="inactive" 1700000000000000000
~~~

Hai point có cùng table, tag set và timestamp. Không thể dựa vào việc dòng thứ hai được gửi sau để khẳng định inactive sẽ thắng.

Chờ vài giây giữa hai write cũng không biến overwrite thành thao tác có thứ tự xác định. InfluxDB 3 Core khuyến nghị dùng mẫu ghi append-only khi cần theo dõi thay đổi.

### 4.3. Thêm field version không giải quyết được va chạm

Ví dụ sau vẫn là cùng một khóa:

~~~text
device_status,device_id=sensor01 status="active",version=1i 1700000000000000000
device_status,device_id=sensor01 status="inactive",version=2i 1700000000000000000
~~~

version là field nên không tham gia định danh. Nếu cần lưu từng lần chuyển trạng thái, hãy dùng timestamp sự kiện riêng hoặc thêm một tag định danh sự kiện nếu nghiệp vụ yêu cầu phân biệt các event có cùng timestamp.

### 4.4. Mẫu append-only cho trạng thái

Ghi mỗi lần thay đổi thành một point với timestamp thực tế của sự kiện:

~~~text
device_status,device_id=sensor01 status="active" 1700000000000000000
device_status,device_id=sensor01 status="inactive" 1700000300000000000
device_status,device_id=sensor01 status="maintenance" 1700000600000000000
~~~

Truy vấn trạng thái gần nhất bằng SQL:

~~~sql
SELECT
    device_id,
    status,
    time
FROM device_status
WHERE
    device_id = 'sensor01'
    AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
~~~

Nếu nhiều event có thể xảy ra cùng timestamp và cần lưu riêng từng event, thêm tag event_id hoặc một tag định danh phù hợp. Không dùng một field event_id với kỳ vọng nó sẽ thay đổi khóa chính.

## 5. Chọn tag hay field?

### 5.1. Dùng tag cho metadata và nhận diện

Các giá trị sau thường phù hợp làm tag:

- sensor_id, device_id, host, service.
- region, site, building, rack.
- environment, cluster, namespace.
- tenant_id, trace_id, event_id khi cần nhận diện hoặc lọc theo chúng.

Tag values là chuỗi và tham gia tag set. Chúng phù hợp với thông tin giúp xác định point đến từ đâu hoặc thuộc ngữ cảnh nào.

### 5.2. Dùng field cho dữ liệu được đo hoặc thay đổi

Các giá trị sau thường phù hợp làm field:

- temperature_c, humidity_pct, pressure_kpa.
- cpu_usage, memory_used_bytes, duration_ms.
- request_count, error_count, energy_wh.
- status, message, is_connected nếu chúng là giá trị dữ liệu cần lưu theo thời điểm.

Field không tham gia khóa chính. Thay đổi field value theo thời gian tạo ra các quan sát khác nhau khi timestamp khác nhau.

### 5.3. Bảng quyết định

| Câu hỏi | Nếu câu trả lời là có | Thiết kế thường phù hợp |
| --- | --- | --- |
| Giá trị nhận diện nguồn hoặc ngữ cảnh? | host, sensor, region | Tag |
| Cần lọc/nhóm thường xuyên theo thuộc tính? | service, site, tenant | Tag |
| Giá trị là số đo hoặc kết quả tính? | nhiệt độ, latency, byte | Field |
| Giá trị thay đổi theo từng lần quan sát? | CPU, nhiệt độ, trạng thái | Field |
| Giá trị phải phân biệt hai point cùng timestamp? | event ID duy nhất | Tag tham gia khóa |
| Giá trị chỉ để hiển thị hoặc phân tích? | message, payload size | Field |

Không nên biến mọi cột có thể lọc thành tag. Hãy xét vai trò của giá trị trong định danh point và tác động của nó lên số cột tag trong bảng.

## 6. Cardinality: InfluxDB 3 khác TSM 1.x/2.x

### 6.1. High cardinality trong TSM

Trong InfluxDB OSS 1.x/2.x dùng TSM, mỗi tổ hợp measurement và tag set tạo series. Index quản lý các series này; số series tăng có thể làm tăng bộ nhớ index và ảnh hưởng tài nguyên. Một tag chứa UUID, hash hoặc request ID riêng cho từng record có thể tạo cardinality rất lớn.

Với các hệ thống TSM, thiết kế schema thường tránh đưa mọi ID duy nhất vào tag. Tùy cấu hình, TSI có thể chuyển một phần index xuống đĩa và giảm áp lực RAM, nhưng cardinality vẫn là yếu tố cần kiểm soát.

### 6.2. InfluxDB 3 hỗ trợ tag value cardinality rất cao

InfluxDB 3 dùng storage engine và mô hình lưu trữ khác TSM. Tài liệu Core nêu storage engine hỗ trợ tag value cardinality và series cardinality rất cao; tag value cardinality không còn tác động tới hiệu năng tổng thể theo kiểu index-in-memory của TSM.

Điều này thay đổi cách cân nhắc ID:

- sensor_id có hàng triệu giá trị vẫn có thể là tag hợp lý.
- trace_id hoặc event_id có thể là tag nếu cần lọc và phân biệt point.
- Không nên áp dụng máy móc quy tắc mọi UUID phải là field từ thiết kế TSM cũ.

Tuy vậy, hỗ trợ cardinality rất cao không có nghĩa tài nguyên là vô hạn hoặc có thể thêm tag key không giới hạn. Cần phân biệt **số lượng giá trị của một tag** với **số lượng cột tag trong schema**.

### 6.3. Nhiều tag column vẫn làm khóa phức tạp

Mỗi tag column bổ sung một thành phần vào tag set và cấu trúc khóa. Quá nhiều tag columns có thể làm schema rộng và tăng độ phức tạp của việc sắp xếp theo primary key.

Vì vậy:
- Dùng nhiều tag value khi cần định danh là phù hợp với InfluxDB 3.
- Giữ số tag key ở mức phục vụ được truy vấn và mô hình dữ liệu.
- Tránh đưa hàng chục thuộc tính không cần thiết vào mọi point.
- Không gom nhiều thuộc tính vào một tag string dài để giảm số cột; cách đó làm query phức tạp và thường phải dùng pattern matching.

## 7. Thứ tự tag ảnh hưởng tới sắp xếp và truy vấn

### 7.1. Primary key là một tập có thứ tự

Trong InfluxDB 3, primary key được tạo từ tập tag và timestamp theo thứ tự xác định của schema. Tài liệu Core và Enterprise mô tả khóa chính là ordered set of tags và time; khóa này xác định thứ tự dữ liệu trong các Parquet files.

Ví dụ thiết kế tag:

~~~text
region, host, service, device_id, time
~~~

Nếu workload thường lọc theo region, sau đó host, hãy đặt hai tag này sớm trong thứ tự tag. Tag ít được truy vấn hơn có thể đặt phía sau.

### 7.2. Thứ tự cột được xác định ở lần ghi đầu tiên

Trong InfluxDB 3 Core, lần ghi đầu tiên vào table xác định thứ tự cột vật lý. Các cột xuất hiện sớm hơn thường nhanh hơn khi filter/truy cập trong quá trình query.

Ví dụ line protocol lần đầu:

~~~text
cpu,region=ap-southeast-1,host=edge-07,service=checkout usage_system=21.4 1796630400000000000
~~~

Thứ tự tag là:

1. region
2. host
3. service

Nếu các query chủ yếu lọc region và host, thứ tự này phù hợp với query workload.

Khi table đã được tạo, thứ tự cột không thể đổi tại chỗ. Tag mới được thêm sau lần ghi đầu tiên sẽ được đặt sau các cột hiện có trong thứ tự cột. Hãy lên kế hoạch trước khi đưa dữ liệu production vào table.

### 7.3. Tạo table trước để kiểm soát tag order

Nếu muốn kiểm soát schema trước khi ingest, có thể tạo table bằng CLI:

~~~bash
influxdb3 create table \
  --database telemetry \
  --tags region,host,service,device_id \
  --fields usage_system:float64,usage_user:float64 \
  cpu
~~~

Thứ tự trong --tags là thứ tự khai báo tag columns. Ví dụ này đặt region, host trước vì chúng là hai điều kiện lọc thường dùng.

Có thể tạo table bằng HTTP API với mảng tags theo thứ tự mong muốn. Kiểm tra cú pháp CLI/API của đúng phiên bản đang chạy trước khi áp dụng vào môi trường production.

Lưu ý: lệnh tạo table thủ công của Core yêu cầu khai báo tag columns; line protocol vẫn biểu diễn tag set là phần tùy chọn của một point.

### 7.4. Đừng nhầm thứ tự vật lý với ORDER BY

ORDER BY trong SQL sắp xếp các hàng trả về cho truy vấn. Nó không thay đổi primary key, không thay đổi tag order và không viết lại thứ tự vật lý của dữ liệu trên đĩa.

Ví dụ:

~~~sql
SELECT time, region, host, usage_system
FROM cpu
WHERE
    time >= now() - INTERVAL '1 hour'
    AND region = 'ap-southeast-1'
ORDER BY time DESC
LIMIT 100;
~~~

ORDER BY time DESC yêu cầu kết quả hiển thị mới nhất trước. Còn thứ tự tag trong schema là quyết định thiết kế lưu trữ và sắp xếp dữ liệu. Hai khái niệm liên quan tới hiệu năng nhưng không thay thế nhau.

## 8. Thiết kế tag theo query workload

### 8.1. Liệt kê truy vấn thực tế trước khi chốt schema

Trước khi tạo table, hãy lấy các truy vấn quan trọng từ dashboard, alert và ứng dụng:

| Truy vấn thường dùng | Tag cần có |
| --- | --- |
| CPU của một region | region |
| CPU của một host trong region | region, host |
| Latency theo service | service |
| Sensor theo site và thiết bị | site, sensor_id |
| Event của một tenant | tenant_id |
| Trace cụ thể | trace_id |
| Event của một thiết bị | device_id, có thể thêm event_type |

Sau đó xếp thứ tự tag theo tần suất và độ quan trọng của các filter. Không nên chọn thứ tự theo thói quen đặt tên alphabet nếu nó không phản ánh truy vấn thực tế.

### 8.2. Ưu tiên filter đơn giản

Nên tách thuộc tính thành tag riêng:

~~~text
sensor_readings,location=kitchen,sensor_model=A612,sensor_id=1726ZA temperature_c=22.1
~~~

Query:

~~~sql
SELECT time, temperature_c
FROM sensor_readings
WHERE sensor_id = '1726ZA'
  AND location = 'kitchen'
  AND time >= now() - INTERVAL '1 hour';
~~~

Không gộp nhiều thuộc tính vào một tag:

~~~text
sensor_readings,sensor=loc-kitchen.model-A612.id-1726ZA temperature_c=22.1
~~~

Với cách gộp này, truy vấn một ID phải dùng pattern matching hoặc tách chuỗi. Các tag riêng cho phép equality filter rõ ràng và dễ bảo trì hơn.

### 8.3. Tag value phải giữ một ý nghĩa ổn định

Không dùng cùng một tag key cho nhiều loại dữ liệu tùy point. Ví dụ location nên luôn biểu diễn location, không khi là region, khi là rack, khi là tenant. Nếu nguồn khác nhau có schema không tương thích, cân nhắc tách table hoặc chuẩn hóa tên tag trước ingest.

Tag value có phân biệt hoa thường. prod, Prod và PRODUCTION có thể trở thành các giá trị khác nhau. Chuẩn hóa casing và quy ước viết từ producer để tránh tạo thêm giá trị không cần thiết.

## 9. Tránh schema rộng và schema thưa

### 9.1. Schema rộng

Schema rộng là table có quá nhiều cột tag và field. Nó có thể:
- Tăng chi phí tài nguyên khi persist dữ liệu.
- Làm primary key phức tạp hơn do có nhiều tag.
- Làm tăng công việc khi truy vấn chọn quá nhiều cột.
- Tiến gần giới hạn số cột được cấu hình cho table.

Nếu một table chứa nhiều loại event hoàn toàn khác nhau với hàng trăm field riêng biệt, hãy xem xét tách table theo loại dữ liệu thay vì đưa tất cả vào một schema lớn.

### 9.2. Schema thưa

Schema thưa xuất hiện khi nhiều hàng có NULL ở nhiều cột. Một nguyên nhân là ghi các point không đồng nhất vào cùng table: nguồn A có price, nguồn B có cost và volume, nhưng các field lại không dùng chung semantics.

Một nguyên nhân khác là ghi các field của cùng một phép đo ở các timestamp khác nhau. Ví dụ:

~~~text
sensor_readings,device=s-17 temperature_c=23.7 1796630400000000000
sensor_readings,device=s-17 humidity_pct=61.2 1796630400000001000
~~~

Hai timestamp khác nhau tạo hai hàng riêng; mỗi hàng thiếu field của hàng kia. Nếu nhiệt độ và độ ẩm được quan sát cùng một thời điểm, ghi chúng trong cùng field set:

~~~text
sensor_readings,device=s-17 temperature_c=23.7,humidity_pct=61.2 1796630400000000000
~~~

Khi schema nhất quán và các field của một point dùng cùng timestamp, dữ liệu thường gọn và dễ truy vấn hơn.

### 9.3. Không dùng tag và field trùng tên

Trong InfluxDB 3, tag và field được lưu thành các cột trong table. Dùng cùng tên cho một tag và một field tạo xung đột cột và write có thể thất bại.

Ví dụ không nên khai báo status vừa là tag vừa là field trong cùng table. Hãy chọn một vai trò nhất quán hoặc đổi tên như status_code và status_message nếu hai cột biểu diễn hai khái niệm khác nhau.

## 10. Thiết kế ví dụ: telemetry nhà máy

### 10.1. Yêu cầu

Một nhà máy có nhiều khu vực, gateway và cảm biến. Truy vấn thường gặp:

- Nhiệt độ trung bình của một khu vực.
- Lịch sử một cảm biến.
- So sánh thiết bị cùng model.
- Tìm cảm biến gửi dữ liệu trong một khoảng thời gian.
- Phân tích các phép đo nhiệt độ và độ ẩm cùng thời điểm.

Schema gợi ý:

| Cột | Vai trò | Lý do |
| --- | --- | --- |
| region | Tag | Lọc theo vùng triển khai |
| site | Tag | Lọc theo nhà máy |
| gateway_id | Tag | Xác định gateway |
| sensor_id | Tag | Xác định nguồn đo |
| sensor_model | Tag | Nhóm thiết bị theo model |
| temperature_c | Field | Giá trị đo |
| humidity_pct | Field | Giá trị đo |
| battery_mv | Field | Giá trị đo |
| time | Timestamp | Thời điểm quan sát |

Nếu dashboard chủ yếu lọc theo region và site, đặt chúng trước trong tag order:

~~~text
sensor_readings,region=ap-southeast-1,site=plant-a,gateway_id=gw-02,sensor_id=s-17,sensor_model=A612 temperature_c=23.7,humidity_pct=61.2,battery_mv=3280i 1796630400000000000
~~~

### 10.2. Query một sensor

~~~sql
SELECT
    time,
    temperature_c,
    humidity_pct,
    battery_mv
FROM sensor_readings
WHERE
    region = 'ap-southeast-1'
    AND site = 'plant-a'
    AND sensor_id = 's-17'
    AND time >= now() - INTERVAL '24 hours'
ORDER BY time DESC;
~~~

Các tag trong WHERE giúp xác định đúng series và phạm vi truy vấn. Timestamp giới hạn cửa sổ dữ liệu.

### 10.3. Query so sánh model

~~~sql
SELECT
    time,
    sensor_model,
    sensor_id,
    temperature_c
FROM sensor_readings
WHERE
    site = 'plant-a'
    AND sensor_model = 'A612'
    AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC;
~~~

site và sensor_model là metadata dùng để lọc và so sánh. temperature_c là field đo nên không được đưa vào tag set chỉ để truy vấn.

## 11. Thiết kế ví dụ: metrics dịch vụ và trace

Một hệ thống API có metrics theo service, region và host. Có thể dùng:

~~~text
http_request,region=ap-southeast-1,service=checkout,host=api-07 duration_ms=42.6,status_code=200i 1796630400000000000
~~~

Tag set xác định region, service và host. Field chứa latency và status code. Nếu cần truy vấn theo trace ID cụ thể trong InfluxDB 3, có thể thêm trace_id làm tag:

~~~text
http_request,region=ap-southeast-1,service=checkout,host=api-07,trace_id=tr-8f31 duration_ms=42.6,status_code=200i 1796630400000000000
~~~

Core hỗ trợ tag value cardinality rất cao, nên không cần áp dụng máy móc hạn chế UUID/trace ID từ TSM. Tuy nhiên, chỉ thêm tag khi trace ID thực sự cần được lọc hoặc dùng để phân biệt point; tránh thêm nhiều tag không phục vụ truy vấn.

Nếu mỗi request là một event độc lập, timestamp phải phản ánh thời điểm request và tag set phải đủ để phân biệt những event có thể trùng timestamp. Field request_id không làm point duy nhất.

## 12. Event ID và timestamp: bảo đảm không gộp nhầm event

Giả sử hai cảnh báo của cùng một thiết bị được phát trong cùng nanosecond. Nếu table, tag set và timestamp giống nhau, chúng có cùng khóa. Nếu cần giữ cả hai event, có hai lựa chọn:

1. Dùng timestamp chính xác hơn theo dữ liệu nguồn nếu hai event thực sự xảy ra ở thời điểm khác nhau.
2. Thêm tag định danh như event_id để hai point có tag set khác nhau.

Ví dụ:

~~~text
device_events,device_id=s-17,event_id=evt-1001 severity="warning",code=301i 1796630400000000000
device_events,device_id=s-17,event_id=evt-1002 severity="critical",code=501i 1796630400000000000
~~~

Hai point khác event_id, nên có tag set khác nhau. Đừng thay event_id thành field nếu mục tiêu của nó là làm cho hai event có cùng timestamp trở thành hai point độc lập.

Không tạo timestamp giả ngẫu nhiên chỉ để tránh trùng nếu timestamp là thời điểm nghiệp vụ cần giữ chính xác. Nếu phải thêm thứ tự phụ, hãy dùng một tag sequence/event ID được sinh theo quy tắc rõ ràng.

## 13. Schema evolution: thay đổi tag sau khi table đã tồn tại

### 13.1. Những gì cần chốt từ đầu

InfluxDB 3 là schema-on-write: table có thể được tạo khi ghi lần đầu hoặc tạo trước bằng CLI/API. Lần ghi đầu tiên xác định thứ tự cột vật lý và thứ tự tag. Các tag được thêm sau đó nằm cuối thứ tự cột.

Không thể đổi thứ tự cột đã hình thành ngay trong table hiện có. Tag/field definitions cũng cần được xem là một phần của schema table; không đổi vai trò một cột từ tag thành field chỉ bằng cách gửi lại line protocol với kiểu khác.

### 13.2. Khi cần đổi tag order

Nếu table đã có dữ liệu và workload mới cần một thứ tự tag khác:

1. Thiết kế schema đích và thứ tự tag dựa trên truy vấn mới.
2. Tạo table mới với tag columns theo thứ tự mong muốn.
3. Ghi dữ liệu mới vào table mới hoặc backfill lịch sử theo quy trình đã kiểm chứng.
4. Đối chiếu row counts, tag values, time range và kết quả truy vấn.
5. Chuyển dashboard/consumer sang table mới.
6. Giữ hoặc ngừng table cũ theo chính sách migration và retention.

Không cố sửa file Parquet hoặc catalog bằng tay để đổi primary key. Hãy dùng API/CLI và quy trình migration được hỗ trợ.

### 13.3. Khi chỉ cần thêm một tag mới

Nếu một thuộc tính mới cần được lọc, có thể bổ sung tag column theo khả năng schema của phiên bản. Nhưng tag mới sẽ nằm sau các cột đã có. Hãy kiểm tra xem nó có cần trở thành điều kiện lọc thường xuyên nhất hay không; nếu có, có thể cần thiết kế table mới thay vì chỉ thêm cột cuối.

## 14. So sánh InfluxDB 3 với TSM 1.x/2.x

| Nội dung | InfluxDB OSS 1.x/2.x TSM | InfluxDB 3 Core/Enterprise |
| --- | --- | --- |
| Mô hình định danh | Measurement + tag set + timestamp xác định point; series được hình thành từ measurement/tag set | Table-scoped primary key từ tag set + timestamp |
| Tag values | Tag được index; cardinality cao có thể tăng index/memory cost | Storage engine hỗ trợ tag value và series cardinality rất cao |
| Tác động số lượng tag columns | Nhiều tag tạo nhiều series và index entry | Nhiều tag columns làm schema rộng và khóa sắp xếp phức tạp |
| Thứ tự tag | Chủ yếu ảnh hưởng series key/index semantics; không có quy tắc first-write Parquet sort key như 3.x | Thứ tự tag lần đầu ảnh hưởng column order và primary-key sort order |
| Lưu trữ | TSM files, WAL, cache, compaction | Columnar Parquet-based storage engine |
| Query phổ biến | InfluxQL ở 1.x; Flux ở 2.x | SQL và InfluxQL; Flux không phải query engine native của Core |

Một lưu ý khi migrate: lời khuyên tránh tag chứa UUID/trace ID trong TSM thường nhằm giảm số series và áp lực index. InfluxDB 3 đã thay đổi giới hạn cardinality, nên phải đánh giá lại theo query workload và số tag columns thực tế. Không bê nguyên guideline cũ sang engine mới.

## 15. Checklist thiết kế tag và primary key

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Point identity | Những point nào phải được phân biệt? | Có tag set/timestamp đủ duy nhất |
| Timestamp | Precision có đủ để phân biệt event? | Không va chạm do làm tròn thời gian |
| Tag role | Tag có phải metadata/identifier? | Không lưu measurement value thành tag |
| Field role | Field có phải giá trị đo hoặc payload? | Field không bị dùng nhầm làm khóa |
| Cardinality | Engine đích là TSM hay InfluxDB 3? | Áp dụng đúng guideline phiên bản |
| Tag columns | Có quá nhiều tag key không? | Schema không rộng không cần thiết |
| Tag order | Tag nào được filter thường xuyên nhất? | Tag ưu tiên nằm đầu |
| First write | Ai tạo table và line đầu tiên? | Thứ tự schema được kiểm soát |
| Query | Filter có dùng tag equality và time bounds? | Truy vấn rõ và phù hợp workload |
| Duplicate | Có ghi cùng time/tagset nhiều lần? | Không dựa vào overwrite trong Core |
| Homogeneity | Các point trong table có schema tương đồng? | Không tạo sparse schema |
| Naming | Tag/field có tên rõ và không trùng? | Mỗi cột một ý nghĩa |
| Migration | Có cần đổi thứ tự tag? | Tạo table đích và đối chiếu |
| Validation | Đã thử các trường hợp trùng timestamp? | Không gộp nhầm point |

## 16. Bài thực hành có đáp án

**Bài 1 — Xác định khóa.** Một hàng có table cpu, tag host=node-01, timestamp T và field usage=30. Thành phần nào tạo primary key?

**Đáp án:** Table cpu xác định phạm vi; primary key của hàng là tag set host=node-01 kết hợp timestamp T. Field usage không tham gia khóa.

**Bài 2 — Hai cảm biến cùng timestamp.** Hai cảm biến cùng gửi lúc 08:00, cùng region và host. Cần tag nào để không gộp thành cùng point?

**Đáp án:** Thêm tag định danh như sensor_id; hai cảm biến có tag set khác nhau.

**Bài 3 — Field ID.** Có thể dùng field event_id để phân biệt hai event cùng timestamp và tag set không?

**Đáp án:** Không. Field không tham gia primary key. Nếu cần phân biệt, dùng timestamp khác hoặc tag định danh event.

**Bài 4 — Duplicate field.** Hai write cùng table, tag set và timestamp, một ghi temperature=20, một ghi temperature=21. Core bảo đảm giá trị cuối là 21 không?

**Đáp án:** Không. InfluxDB 3 Core không bảo đảm thứ tự thắng khi overwrite cùng field của point trùng; hãy dùng append-only với timestamp duy nhất.

**Bài 5 — Tag order.** Dashboard lọc region và host nhiều nhất. Nên đặt chúng ở đâu trong tag order?

**Đáp án:** Đặt region, host trước các tag ít được truy vấn hơn trong lần tạo table/ghi đầu.

**Bài 6 — Thay tag order.** Table đã nhận dữ liệu với thứ tự host, region, service. Có thể đổi tại chỗ thành region, host, service không?

**Đáp án:** Không. Thứ tự cột đã hình thành không thể đổi tại chỗ; tạo table mới với thứ tự mong muốn rồi migration dữ liệu.

**Bài 7 — Cardinality.** Có nên loại trace_id khỏi tag chỉ vì mỗi request có một trace ID riêng trong InfluxDB 3?

**Đáp án:** Không cần áp dụng máy móc quy tắc TSM. InfluxDB 3 hỗ trợ tag value cardinality rất cao; quyết định dựa trên nhu cầu lọc/định danh và chi phí thêm tag column.

**Bài 8 — Schema rộng.** Một table có hàng trăm tag columns, dù mỗi tag chỉ có ít giá trị. Vấn đề gì có thể xuất hiện?

**Đáp án:** Schema rộng và primary key phức tạp hơn, ảnh hưởng sorting và resource usage. Cần giảm tag columns hoặc tách table theo loại dữ liệu.

**Bài 9 — ORDER BY.** ORDER BY time DESC có thay đổi primary key sort order trên Parquet không?

**Đáp án:** Không. Nó chỉ sắp xếp kết quả truy vấn. Primary key và tag order là thuộc tính schema/lưu trữ.

**Bài 10 — Thiết kế line protocol.** Hãy viết point cho sensor s-17 ở site plant-a, region ap-southeast-1, đo nhiệt độ 23.7 °C và độ ẩm 61.2% tại một timestamp.

**Đáp án:**

~~~text
sensor_readings,region=ap-southeast-1,site=plant-a,sensor_id=s-17 temperature_c=23.7,humidity_pct=61.2 1796630400000000000
~~~

Tag order được chọn theo query priority; hai phép đo cùng point có cùng timestamp và tag set.

## 17. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — primary key, tag/field, tag order, wide/sparse schema.
2. [InfluxDB 3 Enterprise — Schema design recommendations](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/) — primary key và thứ tự tag trong storage.
3. [InfluxDB 3 Core — Get started / Data model](https://docs.influxdata.com/influxdb3/core/get-started/) — database, table, column, primary key và sort order.
4. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — point identity, duplicate points và append-only patterns.
5. [InfluxDB 3 Core — Create a table](https://docs.influxdata.com/influxdb3/core/admin/tables/create/) — tạo table và thứ tự tag.
6. [InfluxDB 3 Core — SQL ORDER BY](https://docs.influxdata.com/influxdb3/core/reference/sql/order-by/) — sắp xếp kết quả query.
7. [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — tác động của series cardinality trong TSM.
8. [InfluxDB OSS 2.x — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — tag indexing và guideline thiết kế cho TSM.

> **Nguyên tắc thiết kế:** trong InfluxDB 3, table xác định phạm vi, tag set và timestamp tạo khóa chính, còn field chứa giá trị đo. Chọn tag đủ để phân biệt point; xếp tag theo truy vấn quan trọng ngay từ lần tạo table/ghi đầu; hiểu cardinality của 3.x khác TSM; và không dùng overwrite cùng khóa để quản lý trạng thái mới nhất.
