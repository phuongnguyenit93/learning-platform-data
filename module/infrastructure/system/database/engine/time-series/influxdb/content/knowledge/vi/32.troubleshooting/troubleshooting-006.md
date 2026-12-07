# Điểm trùng, field bị thay thế và sai khác do khóa dữ liệu

Bài này tập trung vào cách InfluxDB nhận diện một point và lý do các lần ghi có thể hợp nhất hoặc tách dữ liệu. Phần hành vi ghi đè mô tả InfluxDB OSS 1.x/2.x dùng TSM; phần InfluxDB 3 được tách riêng vì cách giải quyết xung đột field khác nhau.

## 1. Khóa của một point gồm những gì?

Trong InfluxDB 1.x và 2.x, khóa point là measurement + tag set + timestamp. Field set không tham gia khóa.

~~~text
temperature,site=hcm,device_id=sensor-01 value=31.2 1735689600000000000
~~~

| Thành phần | Ví dụ | Có tham gia khóa point? | Vai trò |
|---|---|---|---|
| Measurement | `temperature` | Có | Nhóm loại dữ liệu |
| Tag set | `site=hcm,device_id=sensor-01` | Có | Danh tính/thuộc tính được index của series |
| Timestamp | `1735689600000000000` | Có | Thời điểm của point |
| Field set | `value=31.2,quality="good"` | Không | Các giá trị được lưu tại point |

Trong InfluxDB 1.x và 2.x, một series được xác định bởi measurement và tag set; một point là vị trí timestamp trong series đó:

~~~text
series key = measurement + tag set
point key  = series key + timestamp
~~~

Field key và field value không tạo thêm series và không làm point trở thành một bản ghi độc lập. Ví dụ `value=31.2` và `quality="good"` có thể cùng thuộc một point. Nếu một lần ghi khác gửi cùng measurement, tag set và timestamp nhưng chỉ có field value, InfluxDB vẫn coi đó là lần ghi vào point cũ.

Tag set là toàn bộ tập cặp key/value, không phải thứ tự các tag trong dòng line protocol. Hai dòng dưới đây có cùng khóa:

~~~text
temperature,site=hcm,device_id=sensor-01 value=31.2 1735689600000000000
temperature,device_id=sensor-01,site=hcm value=31.2 1735689600000000000
~~~

Đổi giá trị tag, thêm tag, bỏ tag hoặc đổi measurement sẽ tạo một series/point khác. Tag và measurement phân biệt chữ hoa/chữ thường; `device_id=sensor-01` và `device_id=Sensor-01` là hai giá trị khác nhau. Việc bỏ site hoàn toàn cũng khác với ghi site=hcm.

## 2. InfluxDB 1.x và 2.x xử lý duplicate point như thế nào?

Trong mô hình TSM của InfluxDB OSS 1.x và 2.x, khi ghi một point có cùng measurement, tag set và timestamp với point đã tồn tại, InfluxDB tạo hợp của field set cũ và field set mới:

- Field key chỉ có ở point cũ được giữ lại.
- Field key chỉ có ở point mới được thêm vào.
- Nếu hai field set có cùng field key, giá trị của lần ghi mới thay thế giá trị cũ.

Đây là hành vi được thiết kế có chủ ý. Ví dụ, hai request sau không tạo hai point:

~~~text
# Lần ghi thứ nhất
device_status,device_id=sensor-01 status="active",temperature=72.5,battery=91i 1735689600000000000

# Lần ghi thứ hai: cùng measurement, tag set và timestamp
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1735689600000000000
~~~

Sau hai lần ghi trong InfluxDB 1.x/2.x, point có field set tương đương:

~~~text
device_status,device_id=sensor-01 status="inactive",temperature=73.1,battery=91i 1735689600000000000
~~~

`status` và `temperature` lấy giá trị từ lần ghi thứ hai. `battery` vẫn còn vì lần ghi thứ hai không gửi field này. Điều đó giải thích hai triệu chứng thường gặp:

1. Giá trị field thay đổi dù ứng dụng tưởng rằng mình đang ghi một sự kiện mới.
2. Field cũ vẫn xuất hiện dù producer đã ngừng gửi field đó; một write thiếu field không có nghĩa là xóa field cũ khỏi point.

### 2.1. Lần ghi mới không nhất thiết là sự kiện mới

Trong TSM, “giá trị mới thắng” nói về xung đột field trong những lần ghi cùng khóa point. Nó không có nghĩa InfluxDB so sánh timestamp của hai event rồi tự chọn event có thời gian nghiệp vụ mới hơn. Timestamp là một phần của khóa; thứ tự xử lý/ghi và cơ chế lưu trữ mới quyết định giá trị field trùng khóa trong tình huống duplicate.

Nếu hai producer ghi đồng thời cùng khóa, không nên thiết kế nghiệp vụ dựa vào việc producer nào chắc chắn thắng. Nếu thứ tự sự kiện có ý nghĩa, hãy làm cho từng sự kiện có khóa riêng hoặc giữ lịch sử theo mô hình append-only.

### 2.2. Duplicate có thể là đúng hoặc sai về nghiệp vụ

Hợp nhất field có thể đúng khi hai thành phần bổ sung thuộc cùng một lần lấy mẫu:

~~~text
weather,station=west temperature=28.4 1735689600000000000
weather,station=west humidity=76.0 1735689600000000000
~~~

Nếu hai dòng thực sự là hai thuộc tính của cùng mẫu đo, một point có cả temperature và humidity là kết quả mong muốn.

Ngược lại, nếu hai dòng là hai sự kiện độc lập, ví dụ hai lần đổi trạng thái của cùng thiết bị trong cùng timestamp, hợp nhất có thể làm mất một trạng thái. Khi đó, producer phải cung cấp một thành phần phân biệt trong khóa hoặc dùng mô hình append-only phù hợp.

## 3. Vì sao hai lần ghi vô tình có cùng khóa?

### 3.1. Timestamp bị làm tròn quá thô

Đây là nguyên nhân rất phổ biến. Nếu nhiều mẫu của cùng thiết bị được gửi trong một giây nhưng client ghi timestamp theo giây, các mẫu có thể rơi vào cùng timestamp. Với cùng measurement và tag set, chúng trở thành duplicate.

Ví dụ hai mẫu được đo cách nhau 200 ms:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600
temperature,device_id=sensor-01 value=30.8 1735689600
~~~

Nếu request khai báo `precision=s`, cả hai timestamp biểu diễn cùng một giây. Lần ghi thứ hai sẽ ghi đè field value của point đó trong TSM.

Độ chính xác timestamp phải khớp với tham số precision của API/SDK:

| Precision | Đơn vị của số timestamp |
|---|---|
| ns | Nanosecond |
| us | Microsecond |
| ms | Millisecond |
| s | Second |

Ví dụ cùng một thời điểm:

~~~text
# Nanosecond
1735689600123456789

# Millisecond
1735689600123

# Second
1735689600
~~~

Không gửi số nanosecond nhưng khai báo precision là giây; InfluxDB sẽ hiểu con số đó là giây và timestamp nằm ngoài khoảng dự kiến. Ngược lại, gửi timestamp giây nhưng khai báo precision là nanosecond khiến điểm bị đặt gần năm 1970.

InfluxDB 1.x khuyến nghị dùng precision thô nhất có thể để giảm chi phí xử lý, nhưng cần cân bằng với tần suất lấy mẫu. “Thô nhất” không có nghĩa là luôn dùng giây. Hãy chọn đơn vị đủ phân giải để hai sự kiện độc lập của cùng series không va vào cùng timestamp.

### 3.2. Timestamp bị tạo từ thời gian nhận thay vì thời gian sự kiện

Nếu không gửi timestamp, InfluxDB dùng thời gian UTC trên máy chủ lúc nhận dữ liệu. Khi nhiều producer hoặc nhiều batch ghi dữ liệu, thời điểm nhận có thể không phản ánh thời điểm cảm biến thực sự đo được giá trị. Khi replay dữ liệu, timestamp nhận mới còn có thể khiến dữ liệu cũ bị xếp vào hiện tại.

Nên gửi timestamp quan sát được từ thiết bị hoặc ứng dụng khi có thể. Chuẩn hóa timezone về UTC và đồng bộ đồng hồ nguồn bằng NTP/PTP theo yêu cầu hệ thống. Nếu timestamp của thiết bị không đáng tin cậy, lưu thêm thời điểm nhận dưới một field riêng để điều tra độ trễ; không nhầm thời gian nhận với khóa của event.

### 3.3. Hai producer dùng chung measurement và tag set

Giả sử hai gateway cùng gửi dữ liệu cho một thiết bị:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600000000000
temperature,device_id=sensor-01 value=30.8 1735689600000000000
~~~

Nếu cần giữ cả hai lần đo, tag set hiện tại thiếu thông tin phân biệt. Có thể thêm một tag có ý nghĩa nghiệp vụ và số lượng giá trị có kiểm soát, ví dụ gateway=edge-a hoặc source=primary. Trước khi thêm tag, cần xác định hai nguồn thực sự đại diện cho hai series khác nhau hay chỉ là hai bản sao gửi lại cùng một event.

Đừng thêm tag ngẫu nhiên cho mọi lần retry. Làm như vậy biến một lần ghi lặp thành một series khác, khiến dữ liệu duplicate không còn được hợp nhất và làm tăng cardinality.

### 3.4. Replay, retry hoặc batch gửi lại

Retry là cần thiết để chống mất dữ liệu khi mạng gián đoạn. Nếu retry gửi lại đúng measurement, tag set, field set và timestamp, InfluxDB 1.x/2.x thường tạo kết quả idempotent về mặt giá trị. Nhưng nếu payload thay đổi giữa các lần retry, cùng field key có thể bị thay thế; nếu timestamp được tạo lại mỗi lần retry, cùng một event có thể xuất hiện thành nhiều point.

Các tình huống thường gặp:

- Consumer đọc lại message sau timeout và sinh timestamp mới thay vì dùng event time gốc.
- Hai instance xử lý cùng một message vì cơ chế consumer group hoặc khóa idempotency cấu hình sai.
- Job backfill ghi lại lịch sử với precision khác batch ban đầu.
- Telegraf hoặc ứng dụng chạy hai output cùng ghi vào một bucket.
- Một batch bị gửi lại sau khi client không nhận được response, dù máy chủ đã xử lý request đầu.

Hãy giữ event timestamp ổn định qua retry. Nếu cần nhận diện một event nghiệp vụ duy nhất, lưu event_id để đối soát ở tầng ứng dụng; cần nhớ rằng event_id dạng field không tham gia khóa point.

### 3.5. Tag set không nhất quán làm dữ liệu bị tách

Không phải mọi sai khác khóa đều gây ghi đè. Một tag bị thêm hoặc bỏ có thể làm dữ liệu tách thành hai series:

~~~text
temperature,device_id=sensor-01 value=30.1 1735689600000000000
temperature,device_id=sensor-01,site=hcm value=30.8 1735689600000000000
~~~

Hai dòng này không phải duplicate vì tag set khác nhau. Truy vấn chỉ lọc site=hcm sẽ không thấy dòng đầu; truy vấn nhóm theo tag có thể tạo series riêng hoặc cột tag có giá trị thiếu. Các biến thể như site=HCM, site=hcm, device=sensor-01 và device_id=sensor-01 cũng tạo khóa khác nhau.

Kiểm tra cách chuẩn hóa tag key/value tại tất cả producer. Thống nhất tên key, chữ hoa/chữ thường, quy ước giá trị, giá trị mặc định và cách xử lý tag thiếu. Không tự thêm tag với giá trị rỗng; trong line protocol, tag value rỗng không phải cách biểu diễn tốt cho “không biết”.

## 4. Phân biệt duplicate point với lỗi field type

Field bị thay thế do duplicate key khác với lỗi xung đột kiểu dữ liệu. Một field có cùng key nhưng kiểu không tương thích có thể khiến write bị từ chối thay vì overwrite.

Ví dụ:

~~~text
sensor,device_id=sensor-01 temperature=28.5 1735689600000000000
sensor,device_id=sensor-01 temperature=28i 1735689601000000000
~~~

Dòng đầu ghi temperature là float. Dòng thứ hai dùng hậu tố i, nên là integer. Trong InfluxDB 1.x, field type không được thay đổi trong cùng shard; nếu ghi khác kiểu vào shard đó, write sẽ báo field type conflict. InfluxDB 2.x cũng có thể trả partial write/schema conflict khi batch hoặc bucket có field cùng series nhưng kiểu khác. Đây là lỗi schema cần sửa ở producer, không phải cách để tạo một point mới.

Line protocol biểu diễn các kiểu số như sau:

~~~text
value=12.5       # float
value=12         # float trong line protocol mặc định
value=12i        # integer
value=12u        # unsigned integer
value="12"       # string
value=true       # boolean
~~~

Không để cùng field key lúc là số, lúc là chuỗi trạng thái. Nếu ý nghĩa dữ liệu thay đổi, dùng field key mới hoặc measurement/schema mới có chủ đích. Với InfluxDB 1.x, SHOW FIELD KEYS FROM measurement giúp kiểm tra field type đã được ghi nhận; lưu ý hành vi type discrepancy giữa các shard có thể làm truy vấn SELECT * khó hiểu. Với InfluxDB 3 dùng explicit schema, field/tag phải tuân theo kiểu và cột đã khai báo; xung đột schema có thể bị từ chối.

Một lỗi schema khác là dùng cùng tên cho tag key và field key trong cùng measurement/table. Trong InfluxDB 1.x, kết quả truy vấn có thể hiển thị một cột với hậu tố _1; khi cần phân biệt, dùng cú pháp ép kiểu ::tag hoặc ::field trong InfluxQL. Trong InfluxDB 3 Core, tag và field trở thành các cột trong table, nên tên cột trùng gây column conflict và write bị từ chối. Hãy đặt tên tag và field khác nhau ngay từ schema contract.

## 5. Khác biệt quan trọng của InfluxDB 3

Không áp dụng kết luận “lần ghi mới nhất thắng” của InfluxDB 1.x/2.x TSM cho InfluxDB 3 Core.

Trong InfluxDB 3 Core, point được nhận diện bởi **table + tag set + timestamp**. Các write trùng khóa được hợp nhất thành một point và field set được gộp. Tuy nhiên, khi nhiều write cùng đặt một field key, InfluxDB 3 Core **không bảo đảm giá trị nào được giữ lại**. Query có thể trả về một trong các giá trị và giá trị được lưu lâu dài cũng có thể là một trong các bản. Kết quả phụ thuộc write rate, buffer/snapshot, compaction và, trong cluster nhiều ingest node, node nhận write.

Do đó:

- Không dùng duplicate write để cập nhật trạng thái hiện tại trong InfluxDB 3 Core.
- Không thêm field version=1, version=2 với hy vọng làm point thành duy nhất; field không tham gia khóa.
- Không dựa vào sleep vài giây giữa hai write để ép thứ tự; flush và compaction không tuân theo một khoảng chờ cố định.
- Dùng mô hình append-only: mỗi thay đổi là một point mới với timestamp duy nhất, rồi query point mới nhất.

Ví dụ lưu lịch sử trạng thái:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1735689600000000000
device_status,device_id=sensor-01 status="active",temperature=73.1 1735689900000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1735690200000000000
~~~

Truy vấn trạng thái gần nhất bằng SQL:

~~~sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor-01'
ORDER BY time DESC
LIMIT 1;
~~~

Nếu cần lọc các thay đổi kể từ một mốc thời gian nghiệp vụ, có thể lưu thêm field last_change_timestamp trong từng point append-only. Field này hỗ trợ lọc/query, nhưng bản thân nó vẫn không làm point trở nên duy nhất.

Trong InfluxDB 3 Enterprise và các sản phẩm InfluxDB 3 khác, hãy đọc đúng tài liệu của sản phẩm/phiên bản. Một số dịch vụ clustered cố gắng ưu tiên write mới nhất nhưng thứ tự vẫn không được bảo đảm nếu duplicate được flush cùng lúc. Quy tắc an toàn cho dữ liệu cần lịch sử là append-only.

## 6. Quy trình chẩn đoán khi field bị thay thế hoặc dữ liệu bị tách

### Bước 1: Thu thập line protocol thực tế

Lấy payload cuối cùng mà client gửi, không chỉ xem object trước khi serialize. Ghi lại:

- Measurement/table sau khi escape.
- Tất cả tag key/value sau khi chuẩn hóa.
- Field key, giá trị và kiểu dữ liệu.
- Timestamp nguyên bản.
- Precision được khai báo ở query parameter, SDK hoặc Telegraf output.
- Endpoint, bucket/database, RP và danh tính producer.
- Event ID, batch ID, retry count và thời điểm gửi.

Không ghi token, password hoặc header xác thực vào log chẩn đoán. Nếu payload chứa dữ liệu nhạy cảm, chỉ log khóa và kiểu dữ liệu cần thiết hoặc dùng dữ liệu đã ẩn danh.

### Bước 2: Tính khóa point cho từng dòng

Chuẩn hóa mỗi dòng thành bộ ba:

~~~text
(measurement, sorted_tag_set, timestamp_after_precision_conversion)
~~~

So sánh hai dòng bị nghi ngờ. Nếu cả ba phần giống nhau, trong InfluxDB 1.x/2.x chúng cùng một point. Nếu khác ít nhất một phần, hãy tìm nguyên nhân dữ liệu bị tách thay vì bị ghi đè.

Ví dụ:

| Lần ghi | Measurement | Tag set | Timestamp | Kết luận |
|---|---|---|---:|---|
| A | temperature | device_id=sensor-01 | 1735689600000000000 | Khóa A |
| B | temperature | device_id=sensor-01 | 1735689600000000000 | Cùng khóa A |
| C | temperature | device_id=sensor-01,source=edge-a | 1735689600000000000 | Khóa khác |
| D | temperature | device_id=sensor-01 | 1735689600000000001 | Khóa khác |
| E | temperature_raw | device_id=sensor-01 | 1735689600000000000 | Khóa khác |

### Bước 3: Kiểm tra timestamp và precision

Đối chiếu giá trị timestamp từ source với giá trị sau khi SDK serialize. Kiểm tra:

1. Đơn vị timestamp nguồn là ns, us, ms hay s?
2. Request/SDK có khai báo cùng precision không?
3. Có ép timestamp về đầu giây, đầu phút hoặc bucket time window không?
4. Có dùng thời gian hiện tại khi retry thay vì timestamp gốc của event không?
5. Hai máy có đồng bộ thời gian và timezone đúng không?

Nếu nhiều point rơi đúng vào các biên giây/phút hoặc timestamp kết thúc bằng nhiều số 0, kiểm tra code truncate/round timestamp và precision của writer.

### Bước 4: Kiểm tra tag set và producer

So sánh tag set sau serialization giữa các producer. Tìm các khác biệt:

- Thiếu tag ở một số dòng.
- Một producer dùng device, producer khác dùng device_id.
- Tag value khác chữ hoa/chữ thường hoặc có khoảng trắng.
- Một producer thêm source, region, tenant trong khi producer khác không có.
- Hai instance cùng xử lý một event hoặc Telegraf có hai output cùng đẩy vào đích.

Kiểm tra SHOW TAG KEYS cho measurement và truy vấn theo từng tag value để phát hiện series bị tách. Nếu cần điều tra series hiện có, dùng SHOW SERIES với điều kiện tag phù hợp; tránh chạy lệnh liệt kê toàn bộ trên hệ thống cardinality rất lớn.

Ví dụ InfluxQL trên InfluxDB 1.x:

~~~sql
SHOW TAG KEYS FROM "temperature"
SHOW SERIES FROM "temperature" WHERE "device_id" = 'sensor-01'
~~~

### Bước 5: Kiểm tra field set và field type

Trong InfluxDB 1.x:

~~~sql
SHOW FIELD KEYS FROM "device_status"

SELECT *
FROM "telemetry"."autogen"."device_status"
WHERE "device_id" = 'sensor-01'
  AND time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
~~~

Trong InfluxDB 2.x, có thể truy vấn bucket bằng Flux:

~~~flux
from(bucket: "telemetry")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:01:00Z)
  |> filter(fn: (r) => r._measurement == "device_status")
  |> filter(fn: (r) => r.device_id == "sensor-01")
  |> keep(columns: ["_time", "_measurement", "_field", "_value", "device_id"])
~~~

Flux thường biểu diễn mỗi field dưới dạng một dòng với _field và _value. Vì vậy, một point có ba field có thể hiển thị thành ba dòng trong kết quả Flux dạng long; đừng nhầm điều đó với ba point duplicate.

Đối chiếu field type với line protocol. Nếu request bị từ chối do field type conflict, kiểm tra kiểu cũ và kiểu mới trong cùng measurement/series/shard hoặc schema của bucket.

Đừng xử lý lỗi type conflict bằng cách đổi timestamp tùy tiện; việc đó chỉ che giấu sự không nhất quán schema.

### Bước 6: Phân biệt lỗi ở producer, ingest và query

| Dấu hiệu | Nơi cần kiểm tra đầu tiên |
|---|---|
| Raw payload đã có timestamp trùng | Producer, scheduler, clock hoặc retry |
| Payload khác nhưng khóa giống nhau | Field set và logic tạo khóa của producer |
| Payload có tag set khác nhau | Chuẩn hóa schema/tag tại producer |
| Server báo partial write/type conflict | Kiểu field, schema và shard/bucket |
| Bucket có dữ liệu nhưng dashboard không thấy | Query filter, time range, tag, DBRP/bucket |
| InfluxDB 3 trả giá trị không ổn định cho duplicate | Thiết kế append-only; không dựa vào overwrite |

Một HTTP response thành công chỉ cho biết request được chấp nhận theo quy tắc của endpoint. Nó không chứng minh rằng ứng dụng đã tạo một point độc lập như mong đợi. Luôn kiểm tra point key và kết quả query.

## 7. Cách sửa theo nguyên nhân

### 7.1. Nếu hai event độc lập bị gộp trong InfluxDB 1.x/2.x

Chọn một chiến lược làm khóa của hai event khác nhau:

**Dùng timestamp sự kiện đủ chính xác.** Nếu hai mẫu đo thực sự xảy ra ở hai thời điểm khác nhau, gửi timestamp thực với precision đủ chi tiết. Không làm tròn về giây nếu thiết bị có thể phát nhiều mẫu trong một giây.

**Thêm tag phân biệt có ý nghĩa.** Ví dụ source=edge-a và source=edge-b nếu cần giữ series riêng cho hai nguồn. Tài liệu InfluxDB 2.x cũng đề xuất thêm một tag duy nhất hoặc tăng timestamp để giữ hai giá trị duplicate. Tuy nhiên, tag ngẫu nhiên cho mỗi event làm tăng cardinality và có thể khiến schema của các point không đồng nhất. Chỉ thêm tag khi đó thực sự là chiều phân tích cần query.

**Dùng measurement riêng khi ý nghĩa dữ liệu khác nhau.** Không dùng một measurement để trộn hai loại event có schema/ý nghĩa khác nhau chỉ để tránh collision.

**Dùng kho event chuyên dụng nếu cần định danh từng event với UUID và truy vấn theo event ID.** Có thể giữ UUID ở field để đối soát, nhưng nhớ field không thay đổi point key trong TSM. Nếu cần bảo đảm mỗi UUID là một bản ghi độc lập, phải thiết kế khóa InfluxDB phù hợp hoặc dùng hệ thống lưu event có primary key phù hợp hơn.

### 7.2. Nếu field cũ còn tồn tại sau lần ghi mới

Trong TSM, write thiếu field không xóa field cũ. Nếu mục đích là cập nhật cùng một point, hãy gửi đầy đủ field set mong muốn và hiểu rằng field không gửi sẽ tiếp tục tồn tại. Nếu mục đích là xóa hẳn point sai, cần thực hiện delete có phạm vi hẹp rồi ghi lại point hoàn chỉnh theo quy trình được kiểm soát.

Không thể khôi phục giá trị field đã bị overwrite chỉ bằng truy vấn InfluxDB. Cần lấy lại từ nguồn gốc, log event, message queue, bản sao lưu hoặc bản export trước khi ghi đè. Sau khi đã xác minh dữ liệu đúng, mới sửa point bị ảnh hưởng.

Khi sửa dữ liệu đã tồn tại:

1. Xác định chính xác bucket/database, RP, measurement, tag set và timestamp.
2. Xuất/backup dữ liệu liên quan trước khi delete hoặc rewrite.
3. Xác định các field khác cùng point để không vô tình xóa dữ liệu hợp lệ.
4. Dùng delete predicate/time range hẹp nhất được hệ thống hỗ trợ.
5. Ghi lại point hoàn chỉnh với timestamp, precision và field types đúng.
6. Query lại và so sánh với bản nguồn.

### 7.3. Nếu tag set không nhất quán

Sửa bộ chuẩn hóa tag dùng chung cho các producer. Đặt một schema contract cho measurement, tag keys, tag value format và field types. Ví dụ, tất cả producer phải dùng device_id, site và source với quy ước chữ thường. Với dữ liệu cũ đã bị tách thành nhiều series, cần truy vấn/đối soát và có kế hoạch rewrite hoặc giữ nguyên lịch sử; chỉ sửa producer không tự hợp nhất dữ liệu cũ.

### 7.4. Nếu precision sai

Sửa đúng ở nơi serialize hoặc khai báo API:

~~~bash
# Timestamp tính bằng milliseconds:
curl --request POST \
  "http://localhost:8086/write?db=telemetry&precision=ms" \
  --data-binary 'temperature,device_id=sensor-01 value=30.8 1735689600123'
~~~

Đừng chuyển đổi timestamp hai lần. Nếu ứng dụng đã chuyển time.Time thành nanoseconds, không nhân thêm 1_000_000 hoặc khai báo precision=ms. Kiểm tra unit test cho phép chuyển đổi epoch, và test tích hợp bằng một timestamp đã biết.

### 7.5. Nếu đang dùng InfluxDB 3

Đổi mô hình cập nhật tại chỗ thành append-only. Mỗi thay đổi có timestamp riêng; query trạng thái hiện tại bằng ORDER BY time DESC LIMIT 1 hoặc selector tương ứng. Nếu cần giữ thời điểm thay đổi để truy vấn “đã đổi kể từ lúc nào”, lưu last_change_timestamp như một field bổ sung trên từng point.

Không dùng version field để làm khóa. Nếu cần ghi các event cùng thời điểm vật lý nhưng vẫn giữ riêng, cân nhắc một tag phân biệt phù hợp, một timestamp thứ tự ở độ phân giải đủ cao hoặc hệ thống event log có định danh riêng. Khi dùng tag unique cho mỗi event, đánh giá số lượng tag value, kích thước index/schema và khả năng query. Tránh dựa vào thời gian chờ giữa hai write để buộc overwrite.

## 8. Thiết kế producer để tránh lặp và mất dữ liệu

Một producer tốt cần bảo đảm ba thuộc tính:

1. **Timestamp ổn định:** cùng một event khi retry luôn dùng lại event timestamp ban đầu.
2. **Tag set ổn định:** cùng một loại series luôn dùng cùng bộ tag keys và quy ước giá trị.
3. **Payload có chủ đích:** các field cùng point thực sự mô tả một mẫu đo; không dùng field để phân biệt những event cần lưu riêng.

Ví dụ producer nhận event:

~~~json
{
  "event_id": "evt-7f31",
  "device_id": "sensor-01",
  "observed_at": "2025-01-01T00:00:00.123Z",
  "temperature": 30.8
}
~~~

Khi retry, giữ nguyên observed_at và event_id. Có thể log event_id để tìm lần gửi trùng, nhưng nếu ghi event_id dưới dạng field, nó không tách point. Chỉ đưa event_id thành tag khi thật sự cần khóa riêng và đã đánh giá tác động cardinality; với event ID duy nhất trên từng point, cardinality có thể tăng rất nhanh trong InfluxDB 1.x/2.x.

Với Telegraf, kiểm tra precision ở output, processor thay đổi timestamp, aggregator và plugin có thể tạo nhiều measurement cùng một chu kỳ. Nếu Telegraf đọc từ message queue, xác minh message timestamp được giữ qua parser/processor. Nếu hai output cùng ghi một bucket, xác định có chủ đích hay là cấu hình trùng.

Với SDK, ưu tiên API nhận timestamp có kiểu dữ liệu rõ ràng (time.Time, Instant, DateTimeOffset) và khai báo precision tương ứng. Tránh dùng chuỗi timestamp tự nối hoặc ép số epoch bằng phép nhân không kiểm soát.

## 9. Ví dụ thực hành: tái hiện và sửa duplicate

### Tình huống

Một gateway gửi hai mẫu nhiệt độ trong cùng một giây. Client chuyển timestamp về giây và gửi precision=s.

~~~text
temperature,site=hcm,device_id=sensor-01 value=30.1 1735689600
temperature,site=hcm,device_id=sensor-01 value=30.8 1735689600
~~~

Trong InfluxDB 1.x/2.x, hai dòng cùng khóa. Query trả về một point với value=30.8; giá trị 30.1 không còn là field value của point đó.

### Chẩn đoán

1. Lấy hai payload thô từ log gateway.
2. Xác nhận measurement bằng temperature.
3. So sánh tag set; cả hai cùng site=hcm,device_id=sensor-01.
4. So sánh timestamp; cả hai bằng 1735689600.
5. Xác nhận request khai báo precision=s.
6. Kết luận hai mẫu đo độc lập bị ép vào cùng point key.

### Sửa

Nếu nguồn có thời gian mili giây, giữ nguyên timestamp milliseconds và khai báo precision=ms:

~~~text
temperature,site=hcm,device_id=sensor-01 value=30.1 1735689600123
temperature,site=hcm,device_id=sensor-01 value=30.8 1735689600323
~~~

Hai point có timestamp khác nhau nên được lưu riêng trong TSM. Nếu chạy InfluxDB 3, mô hình append-only với timestamp duy nhất cũng là lựa chọn phù hợp; không ghi hai trạng thái vào cùng timestamp rồi trông chờ giá trị cuối cùng thắng.

## 10. Bảng quyết định nhanh

| Triệu chứng | Kiểm tra khóa | Hành vi mong đợi trong TSM 1.x/2.x | Hướng xử lý |
|---|---|---|---|
| Field bị đổi giá trị | Measurement, tag set, timestamp giống nhau | Field trùng lấy giá trị write mới | Kiểm tra retry, producer và timestamp |
| Field cũ vẫn còn | Cùng khóa, write mới thiếu field cũ | Field cũ được giữ trong union | Gửi field set đầy đủ hoặc delete/rewrite có kiểm soát |
| Có hai series cho cùng thiết bị | Tag set khác nhau | Hai series riêng | Chuẩn hóa tag keys/values |
| Hai mẫu trong một giây thành một điểm | Timestamp bị làm tròn về giây | Duplicate point | Dùng precision phù hợp với tần suất |
| Write bị từ chối | Field cùng series có type khác | Type conflict/schema error | Chuẩn hóa field type |
| InfluxDB 3 trả giá trị duplicate không ổn định | Cùng table, tag set, timestamp | Field trùng không có winner xác định | Append-only, timestamp duy nhất |
| Thêm version field nhưng vẫn mất giá trị | Field không thuộc point key | Vẫn là duplicate | Thay đổi timestamp/tag key hoặc mô hình dữ liệu |

## 11. Những điều không nên làm

- Không dùng sleep ngắn để hy vọng một write chắc chắn thắng write trước, đặc biệt trong InfluxDB 3.
- Không thêm field version, retry_count hoặc event_id rồi kỳ vọng chúng làm point duy nhất.
- Không đổi timestamp sang thời gian hiện tại mỗi lần retry; việc này tạo bản ghi mới cho cùng một event.
- Không thêm tag ngẫu nhiên cho từng lần gửi để né duplicate; cardinality và khả năng truy vấn có thể xấu đi.
- Không đổi field từ float sang string hoặc integer tùy tiện để biểu diễn trạng thái.
- Không giả định write thành công đồng nghĩa dữ liệu đã được ghi thành point riêng.
- Không xóa cả measurement hoặc series chỉ để sửa một point nếu chưa đánh giá phạm vi ảnh hưởng.

## 12. Tài liệu tham khảo

- [InfluxDB OSS v1 — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — định danh point, hợp field set và cách xử lý field trùng.
- [InfluxDB OSS v1 — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — line protocol, duplicate point, duplicate tag/field key và kiểu dữ liệu.
- [InfluxDB OSS v1 — Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_tutorial/) — precision timestamp và field type theo shard.
- [InfluxDB OSS v2 — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — union field set, giá trị field trùng, thêm tag hoặc tăng timestamp để giữ point riêng.
- [InfluxDB OSS v2 — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) — thành phần line protocol, timestamp và duplicate key.
- [InfluxDB OSS v2 — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/) — partial write, field type conflict và retention violations.
- [InfluxDB OSS v2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — lựa chọn tag/field và tác động cardinality.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — duplicate point không deterministic và append-only patterns.
- [InfluxDB 3 Core — Schema design](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — giới hạn cột và quy tắc tên tag/field.
- [InfluxDB 3 Clustered — Optimize writes](https://docs.influxdata.com/influxdb3/clustered/write-data/best-practices/optimize-writes/) — duplicate writes, write ordering và flush.
