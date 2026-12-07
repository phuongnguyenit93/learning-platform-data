# Dữ liệu trùng khóa và tác động của việc đổi tag hoặc timestamp

> **Chương:** Line Protocol. **Phạm vi:** Cách InfluxDB nhận diện một điểm dữ liệu, xử lý các lần ghi trùng định danh, và hậu quả khi thay tag hoặc timestamp. Bài học đối chiếu InfluxDB 1.x, InfluxDB 2.x OSS/TSM và InfluxDB 3 Core. Các ví dụ HTTP v3 dùng InfluxDB 3 Core; cú pháp v1/v2 được ghi rõ theo API tương ứng.

Khi một agent gửi lại cùng một mẫu CPU vì timeout, hay một cảm biến gửi hai lần cùng một phép đo, InfluxDB có thể coi lần ghi sau là **điểm trùng**. Trong InfluxDB 1.x và 2.x OSS, các field của hai lần ghi được hợp nhất và giá trị field trùng tên được lần ghi mới ghi đè. Trong InfluxDB 3 Core, các field không xung đột vẫn được hợp nhất, nhưng giá trị field xung đột **không có thứ tự ghi được bảo đảm**. Một thay đổi nhỏ trong tag hoặc timestamp lại làm điểm có định danh khác, có thể tạo series mới hoặc thêm một điểm mới.

Để tránh mất dữ liệu hoặc tạo ra hai chuỗi không mong muốn, cần hiểu chính xác khóa nhận diện trước khi thay đổi payload.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định khóa của một point từ measurement/table, toàn bộ tag set và timestamp.
2. Dự đoán kết quả khi ghi lại point cùng khóa nhưng field set giống hoặc khác nhau.
3. Phân biệt hành vi duplicate point giữa InfluxDB 1.x/2.x OSS và InfluxDB 3 Core.
4. Giải thích vì sao đổi tag value/key tạo series hoặc tag set khác, còn đổi timestamp tạo point khác trong cùng series.
5. Chọn cách xử lý retry, correction, backfill và nhiều sự kiện cùng thời điểm mà không dựa vào overwrite không an toàn.
6. Kiểm tra hậu quả bằng ví dụ line protocol và truy vấn phù hợp với phiên bản.

## 2. Khóa nhận diện một điểm dữ liệu

### 2.1. Point gồm những gì?

Ví dụ:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4,humidity_pct=61.2 1735689600000000000
~~~

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Measurement (InfluxDB 1.x/2.x) hoặc table (InfluxDB 3) | `temperature` | Nhóm dữ liệu cùng loại |
| Tag set | `site=plant-a,device=sensor-01` | Định danh nguồn và chiều phân loại |
| Field set | `temp_c=25.4,humidity_pct=61.2` | Giá trị đo tại thời điểm đó |
| Timestamp | `1735689600000000000` | Thời điểm đo, ở đây là Unix nanosecond |

Trong mô hình line protocol, một point có một measurement/table, một tag set, một field set và tối đa một timestamp. Tag key và tag value là chuỗi; field value có thể là số, boolean hoặc chuỗi. Timestamp là Unix time theo precision mà write API/client đã chọn.

### 2.2. Khóa của point

Để so sánh hai lần ghi, chuẩn hóa các thành phần theo thứ tự sau:

~~~text
point identity = measurement/table
               + toàn bộ tag set
               + timestamp
~~~

Trong đó:

- **Measurement/table** phải giống nhau, kể cả chữ hoa/chữ thường.
- **Toàn bộ tag set** phải giống nhau: cùng tag keys và cùng values. Thứ tự viết tag trong line protocol không làm thay đổi ý nghĩa của tag set.
- **Timestamp** phải biểu diễn cùng một thời điểm ở cùng độ chính xác sau khi API diễn giải đơn vị.

**Field set không tham gia khóa nhận diện point.** Thay giá trị field, thêm field hoặc bỏ field khỏi lần ghi mới không tạo point độc lập nếu measurement/table, tag set và timestamp vẫn giống nhau.

Ví dụ ba dòng sau có cùng khóa point:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
temperature,device=sensor-01,site=plant-a humidity_pct=61.2 1735689600000000000
temperature,site=plant-a,device=sensor-01 temp_c=25.7,humidity_pct=61.2 1735689600000000000
~~~

Dòng thứ hai đổi thứ tự tags, dòng thứ ba đổi giá trị field và thêm field. Chúng vẫn trỏ đến cùng point identity.

### 2.3. Khóa point khác series key

Series key truyền thống trong InfluxDB 1.x/2.x TSM là tổ hợp **measurement + tag set**. Timestamp xác định từng point nằm trên series đó.

~~~text
temperature + site=plant-a,device=sensor-01
  |
  +-- time=10:00:00 -> point A
  +-- time=10:00:10 -> point B
  +-- time=10:00:20 -> point C
~~~

Vì vậy:

- Đổi tag set có thể tạo một series key khác.
- Giữ tag set nhưng đổi timestamp tạo một point mới trên cùng series.
- Giữ cả tag set và timestamp nhưng đổi field set vẫn là cùng point identity.

Trong InfluxDB 3 Core, point được nhận diện bởi **table + tag set + timestamp**. Khái niệm measurement của các thế hệ trước tương ứng với table ở Core; cách lưu trữ bên trong đã thay đổi nhưng nguyên tắc nhận diện point trong line protocol vẫn rõ ràng.

## 3. Điều gì xảy ra khi ghi trùng point?

### 3.1. InfluxDB 1.x và InfluxDB 2.x OSS/TSM

Trong các phiên bản TSM phổ biến, nếu hai lần ghi có cùng measurement, tag set và timestamp:

1. InfluxDB hợp nhất (union) field set cũ và field set mới.
2. Field chỉ có ở bản ghi cũ vẫn còn.
3. Nếu cùng một field key xuất hiện ở cả hai lần ghi, **giá trị của lần ghi mới được dùng**.

Ví dụ lần ghi đầu:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=24.0,dns_lookup_ms=7.0 1735689600000000000
~~~

Lần ghi thứ hai có cùng measurement, tag set và timestamp, nhưng chỉ gửi một field:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=15.0 1735689600000000000
~~~

Kết quả logic trong InfluxDB 1.x/2.x:

~~~text
web,host=api-01,region=ap-southeast-1 first_byte_ms=15.0,dns_lookup_ms=7.0 1735689600000000000
~~~

`first_byte_ms` được cập nhật từ `24.0` thành `15.0`; `dns_lookup_ms` được giữ nguyên vì lần ghi thứ hai không nhắc tới field này. Việc bỏ field khỏi payload mới **không có nghĩa xóa field cũ**.

Điểm quan trọng: “giá trị mới thắng” nói về **thứ tự các lần ghi được xử lý**, không phải timestamp lớn hơn sẽ tự động thắng. Nếu gửi lại một mẫu cũ sau một mẫu mới với cùng point identity, lần ghi lại có thể thay giá trị field về dữ liệu cũ trong TSM.

### 3.2. InfluxDB 3 Core

Trong InfluxDB 3 Core, cùng table, tag set và timestamp vẫn là một point identity. Các field set của những lần ghi trùng được hợp nhất. Tuy nhiên, nếu hai lần ghi cùng đặt **một field key với giá trị khác nhau**, Core **không bảo đảm giá trị nào được giữ lại**. Truy vấn có thể trả một trong hai phiên bản; một trong hai giá trị có thể được lưu lại lâu dài.

Ví dụ:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1700000000000000000
~~~

Hai dòng có cùng point identity. Không được giả định dòng thứ hai chắc chắn trở thành trạng thái cuối. Việc chờ vài giây giữa hai request cũng không tạo bảo đảm về thứ tự overwrite trong Core; kết quả phụ thuộc buffer, snapshot, compaction và, trong hệ thống nhiều ingest nodes, node nhận dữ liệu.

**Không dùng duplicate overwrite trong InfluxDB 3 Core để duy trì bản ghi “last value”.** Ghi mỗi thay đổi thành point append-only có timestamp riêng, sau đó truy vấn bản ghi mới nhất.

### 3.3. So sánh hành vi theo phiên bản

| Hành vi với cùng point identity | InfluxDB 1.x OSS | InfluxDB 2.x OSS/TSM | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Field chỉ có ở lần ghi cũ | Được giữ trong field set hợp nhất | Được giữ | Field sets được hợp nhất |
| Field mới chưa từng có | Được thêm | Được thêm | Được thêm |
| Cùng field key nhưng giá trị khác | Giá trị lần ghi mới thắng | Giá trị lần ghi mới thắng | Không bảo đảm giá trị nào thắng |
| Dùng overwrite để cập nhật trạng thái mới nhất | Có thể dùng với hiểu biết về thứ tự ghi | Có thể dùng với hiểu biết về thứ tự ghi | Không an toàn; dùng append-only |
| Thêm field `version` để phân biệt lần ghi | Không tạo point mới | Không tạo point mới | Không tạo point mới |

Bảng nói về InfluxDB OSS/TSM và InfluxDB 3 Core theo tài liệu tương ứng. Không suy rộng quy tắc overwrite của Core sang tất cả sản phẩm InfluxDB 3; hãy kiểm tra đúng edition và phiên bản đang triển khai.

## 4. Tác động khi thay tag

### 4.1. Đổi tag value tạo tag set khác

Lần ghi đầu:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
~~~

Lần ghi tiếp theo đổi `device`:

~~~text
temperature,site=plant-a,device=sensor-02 temp_c=25.7 1735689600000000000
~~~

Mặc dù measurement và timestamp giống nhau, tag set khác vì `device=sensor-01` đã thành `device=sensor-02`. Đây là **hai point identity khác nhau**, và trong mô hình series key TSM cũng là hai series khác nhau. InfluxDB không tự hiểu đây là “đổi tên” sensor-01 thành sensor-02; dữ liệu cũ vẫn gắn với tag value cũ.

### 4.2. Thêm hoặc bỏ một tag cũng đổi tag set

~~~text
# Point cũ: không có tag firmware
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000

# Point mới: có thêm tag firmware
temperature,site=plant-a,device=sensor-01,firmware=v2 temp_c=25.4 1735689600000000000
~~~

Hai tag set khác nhau: một bộ có hai cặp tag, bộ kia có thêm `firmware=v2`. Không coi tag bị bỏ qua là giá trị rỗng; nếu tag không xuất hiện, tag set thực sự thiếu cặp đó. Vì vậy, cùng timestamp và field vẫn không khiến hai dòng trùng point.

### 4.3. Tác động của việc đổi tag

- **Tăng số series key:** một tag value mới hoặc một tổ hợp tags mới có thể tạo series mới trong TSM/TSI.
- **Tách kết quả truy vấn:** truy vấn `GROUP BY device`, `GROUP BY site` hoặc filter theo tag sẽ phân biệt giá trị cũ và mới.
- **Không tự di chuyển dữ liệu lịch sử:** tag mới chỉ áp dụng cho những points được ghi với tag set mới. Điểm cũ không tự đổi tag.
- **Có thể tạo schema không đồng nhất:** nếu một số points có tag `firmware`, số khác không có, kết quả query có thể chứa null hoặc tách group.
- **Thay đổi cardinality:** tag có giá trị gần duy nhất như request ID, UUID hoặc timestamp có thể làm số tag sets tăng nhanh; tác động phụ thuộc engine và workload.

Nếu `host=web-01` được đổi thành `host=web-01a`, dashboard lọc `host=web-01` không tự động hiển thị dữ liệu mới. Cần cập nhật truy vấn/biểu đồ, hoặc thực hiện migration dữ liệu có kiểm soát nếu muốn lịch sử cũ và mới dùng chung một danh tính logic.

### 4.4. Khi nào đổi tag là đúng?

Đổi tag là đúng khi **danh tính hoặc chiều phân loại thật sự thay đổi**: cảm biến được thay thế bằng thiết bị khác, máy chuyển site, interface được tái định danh, hoặc hệ thống cần tách hai nguồn đo. Nếu chỉ sửa giá trị đo bị sai, không thay tag để né duplicate point; việc đó tạo series mới và làm phân mảnh dữ liệu.

Nếu đổi tag chỉ để giữ hai bản ghi cùng timestamp trong InfluxDB 1.x/2.x, có thể thêm một tag phân biệt, nhưng cần hiểu cái giá phải trả: schema có thêm chiều mới, series key tăng và truy vấn cần xử lý tag đó. Đừng thêm tag ngẫu nhiên cho từng mẫu metrics thông thường nếu không thực sự cần phân biệt từng sự kiện.


## 5. Tác động khi thay timestamp

### 5.1. Timestamp mới tạo point mới trên cùng series

Giữ nguyên measurement và tag set, thay timestamp:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000000000
temperature,site=plant-a,device=sensor-01 temp_c=25.7 1735689660000000000
~~~

Hai dòng có cùng series key `temperature + site=plant-a,device=sensor-01` nhưng có hai timestamp khác nhau, nên là **hai points riêng biệt**. Thay timestamp là cách tự nhiên để lưu hai lần đo theo thời gian.

Nếu ghi lại đúng timestamp của mẫu cũ, đó lại là trường hợp duplicate point ở mục 3. Vì vậy, dữ liệu gửi trễ hoặc retry cần giữ timestamp gốc của sự kiện; không tự gán thời gian hiện tại cho một phép đo cũ nếu mục tiêu là giữ đúng lịch sử.

### 5.2. Bỏ timestamp: server gán thời điểm nhận

Timestamp là phần tùy chọn của line protocol. Khi không có timestamp, InfluxDB dùng thời gian hệ thống UTC của máy chủ nhận dữ liệu. Ví dụ:

~~~text
temperature,site=plant-a,device=sensor-01 temp_c=25.4
~~~

Mỗi lần gửi lại dòng trên có thể nhận một thời gian khác nhau. Nếu client retry sau timeout và server đã ghi lần đầu, lần retry có thể trở thành **point mới** vì timestamp do server gán đã thay đổi. Khi đó retry không còn idempotent theo point identity.

Đối với metrics có thời điểm quan sát rõ ràng, hãy gửi timestamp của mẫu đo. Đối với sự kiện, nên phân biệt `event_time` (lúc sự kiện phát sinh) và `received_at` (lúc InfluxDB nhận); nếu cần cả hai, lưu `event_time` làm timestamp point và lưu `received_at` thành field hoặc metadata thích hợp.

### 5.3. Độ chính xác timestamp có thể làm hai lần đo va chạm

Timestamp được gửi dưới dạng Unix integer và phải được diễn giải với đúng precision. Hai giá trị sau biểu diễn cùng một thời điểm:

~~~text
1735689600                 # epoch seconds
1735689600000000000        # epoch nanoseconds
~~~

Nhưng chỉ khi write request khai báo đúng đơn vị. Ví dụ, nếu gửi `1735689600` mà API hiểu là nanosecond, thời điểm lưu sẽ nằm gần Unix epoch thay vì năm 2025. Ngược lại, gửi giá trị nanosecond nhưng khai báo seconds sẽ vượt miền timestamp hợp lệ hoặc bị từ chối.

Một trường hợp khác: nguồn đo tạo hai sự kiện cách nhau 300 microsecond, nhưng client làm tròn cả hai về cùng millisecond. Sau khi chuyển đổi precision, hai điểm có thể mang cùng timestamp. Nếu tag set cũng giống nhau, chúng trở thành duplicate point. Hậu quả:

- Trong InfluxDB 1.x/2.x, field trùng tên có thể bị lần ghi sau ghi đè; field không trùng tên được hợp nhất.
- Trong InfluxDB 3 Core, field trùng tên không có thứ tự overwrite được bảo đảm.
- Một lần đo có thể không còn được quan sát như một point độc lập.

Hãy dùng precision đủ mịn để phân biệt những lần đo cần phân biệt, và đặt precision tường minh ở write API/SDK. Tăng số chữ số timestamp không tạo ra độ chính xác đồng hồ mới; nó chỉ giữ được độ phân giải mà nguồn thực sự cung cấp.

### 5.4. Thay timestamp có làm series key thay đổi?

| Thay đổi | Series key (TSM) | Point identity | Kết quả |
| --- | --- | --- | --- |
| Cùng measurement/tags, timestamp khác | Giữ nguyên | Khác | Thêm point mới vào cùng series |
| Cùng measurement/tags/time, field value khác | Giữ nguyên | Giống | Duplicate point; cách giải quyết phụ thuộc engine |
| Cùng measurement/time, tag value khác | Khác | Khác | Point mới trên series khác |
| Cùng tags/time, measurement khác | Khác | Khác | Point mới trong measurement/table khác |
| Cùng giá trị epoch nhưng precision khai báo khác | Có thể khác do thời điểm diễn giải khác | Thường khác | Dữ liệu có thể rơi sai thời gian |

Cần so sánh **thời điểm đã được API diễn giải**, không chỉ so sánh chuỗi số thô ở cuối line protocol.

## 6. Phân biệt duplicate point với duplicate key name

“Dữ liệu trùng khóa” đôi khi bị nhầm với việc **tag key và field key dùng cùng tên**. Đây là hai vấn đề khác nhau:

- Duplicate point: cùng measurement/table, tag set và timestamp; field set được hợp nhất theo quy tắc của engine.
- Duplicate key name: một schema dùng cùng tên cho một tag key và một field key, ví dụ tag `location` và field `location`. Đây là vấn đề đặt tên/biểu diễn cột, không phải hai point có cùng identity.

Trong tài liệu InfluxDB 1.x, nếu một measurement có tag key và field key cùng tên, kết quả query có thể hiển thị một cột với hậu tố `_1` (ví dụ `location` và `location_1`). Có thể phải dùng cú pháp phân biệt kiểu `::tag` và `::field` trong InfluxQL. Để tránh khó hiểu và khác biệt giữa các client/phiên bản, **không tái sử dụng cùng tên cho tag key và field key** trong một measurement/table.

Ví dụ thiết kế dễ gây nhầm:

~~~text
environment,location=warehouse-1 location="north wing",temperature_c=25.4
~~~

Ở đây `location` vừa là tag key vừa là field key. Nên chọn tên rõ vai trò:

~~~text
environment,site=warehouse-1 location_name="north wing",temperature_c=25.4
~~~

`site` là tag để lọc/phân nhóm, còn `location_name` là field mô tả.

## 7. Thiết kế ghi dữ liệu an toàn theo từng mục đích

### 7.1. Retry một mẫu metrics đã gửi

Nếu client không nhận được phản hồi write API, có thể không biết server đã ghi dữ liệu hay chưa. Để retry ổn định:

1. Giữ nguyên measurement/table, toàn bộ tags, timestamp và field values của mẫu gốc.
2. Dùng cùng precision và cùng database/bucket.
3. Không thay tag hoặc tạo timestamp mới chỉ vì lần gửi trước timeout.
4. Nếu payload đã được tính lại với giá trị field khác, xử lý nó như **correction**, không coi là retry y hệt.

Trong InfluxDB 1.x/2.x OSS, retry cùng point identity với field values giống nhau thường không đổi ý nghĩa dữ liệu; nếu field values khác, lần ghi mới có thể ghi đè field xung đột. Trong InfluxDB 3 Core, retry cùng payload giống hệt là một cách gửi lại cùng point, nhưng **không dựa vào lần retry để sửa giá trị field khác** do overwrite không xác định.

### 7.2. Sửa một giá trị lịch sử

Giả sử nhiệt độ tại 10:00 đã được ghi là `25.4`, sau đó thiết bị xác nhận giá trị đúng là `24.9`.

- Với InfluxDB 1.x/2.x TSM, có thể ghi lại cùng measurement, tag set và timestamp với `temp_c=24.9` để cập nhật field đó. Field khác trong point được giữ lại nếu không xuất hiện trong bản ghi sửa.
- Với InfluxDB 3 Core, không dùng cách ghi đè cùng point để bảo đảm giá trị sửa sẽ thắng. Hãy chọn quy trình hiệu chỉnh append-only hoặc quy trình xóa/ghi lại được hỗ trợ bởi edition và vận hành của hệ thống.

Nếu correction chỉ gửi `temp_c`, field `humidity_pct` cũ không bị xóa trong mô hình union của TSM. Nếu mục tiêu là thay thế toàn bộ point, phải xác định rõ chính sách xóa/rewrite của phiên bản trước khi thao tác; đừng giả định một line protocol mới thiếu field sẽ xóa field đó.

### 7.3. Lưu trạng thái mới nhất trong InfluxDB 3 Core

Đối với trạng thái thiết bị thay đổi theo thời gian, ghi mỗi lần đổi trạng thái thành một point có timestamp riêng:

~~~text
device_status,device_id=sensor-01 status="active",temperature=72.5 1700000000000000000
device_status,device_id=sensor-01 status="active",temperature=73.1 1700000300000000000
device_status,device_id=sensor-01 status="inactive",temperature=73.1 1700000600000000000
~~~

Cả ba điểm có cùng table và tag set, nhưng timestamp khác nhau. Truy vấn trạng thái gần nhất bằng SQL:

~~~sql
SELECT device_id, status, temperature, time
FROM device_status
WHERE device_id = 'sensor-01'
  AND time >= now() - INTERVAL '7 days'
ORDER BY time DESC
LIMIT 1;
~~~

Hoặc dùng InfluxQL trên endpoint hỗ trợ:

~~~sql
SELECT LAST(status), LAST(temperature)
FROM device_status
WHERE device_id = 'sensor-01'
  AND time >= now() - 7d
GROUP BY device_id;
~~~

Timestamp cần là **thời điểm sự kiện thật sự xảy ra**. Nếu các trạng thái có timestamp bằng nhau do độ phân giải nguồn, hãy xử lý việc phân biệt sự kiện tại nguồn hoặc dùng một định danh riêng có chủ đích. Đừng chỉ tăng timestamp giả tạo mà không đánh giá ảnh hưởng đến thứ tự và thời gian nghiệp vụ.

### 7.4. Nhiều sự kiện có cùng event time

Hai sự kiện có thể phát sinh cùng timestamp ở độ phân giải mà hệ thống hỗ trợ, ví dụ hai lần nhấn nút trong cùng millisecond. Có một số cách xử lý:

| Cách | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| Tăng độ phân giải timestamp | Giữ microsecond/nanosecond nếu nguồn có thể cung cấp | Không giúp nếu clock nguồn chỉ có độ phân giải thấp hơn |
| Bổ sung tag ID sự kiện | Mỗi event có tag value phân biệt nên point identity khác | Tăng tag cardinality; dùng có chọn lọc cho event, không gắn UUID vào mọi metric |
| Điều chỉnh timestamp có quy tắc | Tạo timestamp phân biệt trong một khoảng rất nhỏ | Thay đổi thời điểm biểu diễn; chỉ dùng khi nghiệp vụ cho phép và lưu được event time gốc |
| Lưu event ID như field | Cho phép truy vấn định danh event sau khi đọc | **Không** làm point identity khác; hai point trùng khóa vẫn là duplicate |

Đặc biệt trong InfluxDB 3 Core, thêm field `version`, `sequence` hay `event_id` **không** làm một point mới nếu table, tags và timestamp vẫn giống nhau. Field mới vẫn thuộc cùng point và có thể bị hợp nhất/ghi đè theo quy tắc duplicate. Nếu event ID phải tham gia định danh trong InfluxDB, nó cần là một phần tag set hoặc timestamp phải khác; lựa chọn tag phải cân nhắc cardinality và chi phí truy vấn.

### 7.5. Dùng tag duy nhất để bảo toàn duplicate trong TSM

Tài liệu InfluxDB 2.x mô tả cách thêm một tag tùy chọn có giá trị duy nhất để biến hai point trùng timestamp thành hai tag sets khác nhau:

~~~text
web,host=api-01,region=ap-southeast-1,uniq=1 first_byte_ms=24.0,dns_lookup_ms=7.0 1559260800000000000
web,host=api-01,region=ap-southeast-1,uniq=2 first_byte_ms=15.0 1559260800000000000
~~~

Cả hai point được bảo toàn, nhưng schema của chúng khác nhau vì point thứ hai có tag `uniq` khác. Khi query hoặc group, cần xử lý tag này. Đây là kỹ thuật dành cho trường hợp **thực sự cần hai point riêng**, không phải cách mặc định để tránh duplicate. Đối với metrics đều đặn, dùng timestamp chính xác và tag ổn định sẽ hợp lý hơn.

### 7.6. Field theo dõi thời điểm thay đổi trong Core

Nếu cần lọc các bản ghi có thay đổi kể từ một mốc thời gian, InfluxDB 3 Core gợi ý lưu thêm field `last_change_timestamp` cùng với timestamp point:

~~~text
device_status,device_id=sensor-01 status="active",last_change_timestamp=1700000000000000000i 1700000000000000000
device_status,device_id=sensor-01 status="inactive",last_change_timestamp=1700000600000000000i 1700000600000000000
~~~

Truy vấn:

~~~sql
SELECT device_id, status, time
FROM device_status
WHERE last_change_timestamp >= 1700000000000000000
ORDER BY time DESC;
~~~

Field này giúp lọc theo mốc thay đổi, nhưng vẫn không phải thành phần của point identity. Mỗi trạng thái ở ví dụ có timestamp riêng nên vẫn append-only.


## 8. Thực hành kiểm tra duplicate point trên InfluxDB 3 Core

Bài lab sử dụng InfluxDB 3 Core đang chạy tại `http://localhost:8181`, lệnh `curl` và token có quyền ghi/truy vấn trong biến môi trường `INFLUX_TOKEN`. Hãy chạy trên database thử nghiệm; không thực hiện các lần ghi xung đột có chủ ý trong database production.

### Bước 1. Ghi point ban đầu

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=24.0,dns_lookup_ms=7.0 1735689600000000000'
~~~

Điểm có table `web`, tag set `host=api-01`, hai fields và timestamp đã chỉ định. API v3 Core dùng `precision=nanosecond` tường minh để server diễn giải đúng số epoch.

### Bước 2. Ghi lại cùng point identity nhưng chỉ gửi một field

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=15.0 1735689600000000000'
~~~

Hai request có cùng table, tag set và timestamp. Field `dns_lookup_ms` chỉ có trong lần ghi đầu; field `first_byte_ms` xung đột. Core hợp nhất field sets, nhưng không bảo đảm `first_byte_ms` cuối cùng là `24.0` hay `15.0`. Mục tiêu của bước này là nhận diện rủi ro, không phải kiểm chứng một giá trị thắng cố định.

### Bước 3. Thay tag, rồi thay timestamp

~~~bash
# Cùng timestamp, nhưng thêm tag region: tag set khác, point identity khác.
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01,region=ap-southeast-1 first_byte_ms=16.0 1735689600000000000'

# Cùng tag set ban đầu, nhưng timestamp mới: point mới trên series cũ.
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=duplicate_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'web,host=api-01 first_byte_ms=17.0,dns_lookup_ms=6.0 1735689600000000001'
~~~

Nếu database trống và cả bốn request thành công, sẽ có ba point identities:

1. `web + host=api-01 + time=1735689600000000000` (hai lần ghi đầu trùng identity).
2. `web + host=api-01,region=ap-southeast-1 + time=1735689600000000000` (tag set mới).
3. `web + host=api-01 + time=1735689600000000001` (timestamp mới).

Có bốn request nhưng chỉ ba point identities. Đây là khác biệt giữa **số lần gửi** và **số point**.

### Bước 4. Đọc các point đã ghi

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database duplicate_lab \
  "SELECT time, host, region, first_byte_ms, dns_lookup_ms
   FROM web
   WHERE time >= '2025-01-01T00:00:00Z'
     AND time < '2025-01-01T00:00:01Z'
   ORDER BY time, host, region"
~~~

Kết quả mong đợi về cấu trúc là các dòng phân biệt bởi tag set hoặc timestamp. Hai lần ghi đầu cùng identity được lưu thành một point; không được kỳ vọng giá trị `first_byte_ms` cụ thể do Core không đảm bảo thứ tự overwrite. Nếu cột `region` vắng ở point ban đầu, kết quả có thể thể hiện giá trị null/không có cho hàng đó tùy định dạng trả về.

**Điều cần quan sát:** đổi tag tạo thêm một nhóm/series; đổi timestamp tạo thêm một point trên nhóm tags cũ; đổi field value cùng khóa không tạo thêm point. Hãy kiểm tra chính các giá trị timestamp và tag set trong kết quả, không suy luận từ số request.

## 9. Bảng quyết định: nên giữ khóa hay tạo khóa mới?

| Nhu cầu | Cách ghi phù hợp | Vì sao |
| --- | --- | --- |
| Retry payload đã gửi, không biết server đã nhận chưa | Gửi lại cùng measurement/table, tags, timestamp, precision và field values | Giữ nguyên point identity; tránh tạo thêm point do timestamp mới |
| Cập nhật field đã ghi trong InfluxDB 1.x/2.x TSM | Ghi lại cùng identity, chỉ khi chấp nhận quy tắc union/last-write-wins | Field xung đột được giá trị lần ghi mới thay thế; field khác được giữ |
| Cập nhật trạng thái trong InfluxDB 3 Core | Ghi point mới với event timestamp riêng; truy vấn latest | Duplicate overwrite không xác định |
| Lưu hai phép đo khác nhau có cùng timestamp | Tăng độ phân giải nếu nguồn có; nếu vẫn trùng, dùng định danh riêng có chủ đích | Cần tạo point identity khác mà vẫn phản ánh đúng nghiệp vụ |
| Máy hoặc cảm biến đổi danh tính thật | Dùng tag value mới và quản lý việc chuyển đổi truy vấn/lịch sử | Dữ liệu mới thuộc series/tag set mới |
| Chỉ sửa một field value nhưng không đổi nguồn đo | Giữ tag set và timestamp; áp dụng correction theo đúng engine | Tránh tạo series mới chỉ để né duplicate |
| Thêm field để ghi phiên bản mới của cùng point | Không dùng field làm khóa | Field không tham gia point identity |

## 10. Chẩn đoán các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Gửi hai request nhưng query chỉ thấy một point | Hai request có cùng measurement/table, full tag set và timestamp | So sánh ba thành phần identity; field set không làm point mới |
| Field cũ vẫn còn dù lần ghi sau không gửi field đó | InfluxDB 1.x/2.x hợp nhất field sets | Kiểm tra các field trong payload trước và sau; không hiểu thiếu field là lệnh xóa |
| Giá trị field sau retry không đúng thứ tự mong muốn | Retry cũ đã ghi sau dữ liệu mới trong TSM; hoặc Core có overwrite không xác định | So sánh payload và thời điểm xử lý; không dùng duplicate overwrite trong Core |
| Dữ liệu bị tách thành hai series | Tag value/key đã thay đổi hoặc tag set thiếu/thừa | Kiểm tra toàn bộ tag keys/values, không chỉ một tag |
| Dashboard không thấy dữ liệu mới | Dashboard vẫn lọc tag value cũ | Kiểm tra filter, group by và tên tag value |
| Hai sự kiện sát nhau chỉ còn một point | Timestamp bị làm tròn về cùng precision và tag set giống nhau | So sánh epoch sau khi quy đổi về đơn vị chung |
| Dữ liệu retry xuất hiện thành point mới ở thời điểm hiện tại | Payload bỏ timestamp nên server gán receive time mới | Gửi event timestamp gốc và precision tường minh |
| Write bị lỗi khi sửa field | Cùng field key nhưng kiểu dữ liệu khác, ví dụ float thành string | Kiểm tra schema field type; duplicate point không phải cơ chế đổi kiểu field |
| Query có cột `location` và `location_1` | InfluxDB 1.x có tag key và field key cùng tên | Đổi tên schema hoặc dùng cú pháp `::tag`/`::field` phù hợp |

### Checklist trước khi phát hành thay đổi schema hoặc retry

- [ ] Xác nhận measurement/table và toàn bộ tag set của payload.
- [ ] Xác nhận timestamp là event time hay receive time.
- [ ] Xác nhận đơn vị precision ở client và write API.
- [ ] Xác nhận hành vi duplicate của đúng engine: TSM hay InfluxDB 3 Core.
- [ ] Nếu thay tag, xác định rõ series mới và tác động đến truy vấn/dashboard.
- [ ] Nếu thay timestamp, xác nhận point mới có phản ánh thời điểm nghiệp vụ đúng không.
- [ ] Không dùng field `version` hoặc `event_id` như thể chúng tự làm point identity mới.
- [ ] Với Core, dùng append-only cho trạng thái cần bảo toàn thứ tự thay đổi.

## 11. Bài tập tự kiểm tra

### Bài 1 — Cùng tag, cùng timestamp, field khác

Hai lần ghi:

~~~text
cpu,host=web-01 usage_user=12.0,usage_system=3.0 1735689600000000000
cpu,host=web-01 usage_user=15.0 1735689600000000000
~~~

Hỏi có bao nhiêu point identity? Điều gì xảy ra với hai field?

**Đáp án:** Một point identity vì measurement, tag set và timestamp giống nhau. `usage_system` chỉ có ở lần đầu; `usage_user` có xung đột. InfluxDB 1.x/2.x OSS hợp nhất hai field sets và dùng giá trị `usage_user` từ lần ghi mới. InfluxDB 3 Core hợp nhất field sets nhưng không bảo đảm giá trị cuối của `usage_user`.

### Bài 2 — Đổi tag value

~~~text
cpu,host=web-01 usage_user=12.0 1735689600000000000
cpu,host=web-02 usage_user=12.0 1735689600000000000
~~~

Hỏi hai dòng có phải duplicate không?

**Đáp án:** Không. Tag set khác nhau (`host=web-01` và `host=web-02`), do đó point identities khác nhau; trong mô hình TSM chúng thuộc hai series keys.

### Bài 3 — Đổi timestamp

~~~text
cpu,host=web-01 usage_user=12.0 1735689600000000000
cpu,host=web-01 usage_user=13.0 1735689600000000001
~~~

Hỏi hai dòng có cùng series không? Có cùng point không?

**Đáp án:** Cùng series key vì measurement và tags không đổi; là hai point khác nhau vì timestamp khác.

### Bài 4 — Thêm field ID có giải quyết duplicate trong Core không?

~~~text
device_status,device_id=sensor-01 status="active",version=1i 1700000000000000000
device_status,device_id=sensor-01 status="inactive",version=2i 1700000000000000000
~~~

Hỏi vì sao `version` không làm hai dòng thành hai points?

**Đáp án:** Field set không tham gia point identity. Cả hai dòng vẫn có cùng table, tag set và timestamp. Trong Core, field `version` cũng có thể xung đột; không bảo đảm phiên bản nào được giữ. Cần timestamp riêng hoặc một tag định danh sự kiện có chủ đích.

### Bài 5 — Retry sau timeout

Một agent gửi point có event timestamp 10:00 nhưng bị timeout. Agent không biết server đã ghi hay chưa. Khi retry, nó bỏ timestamp để server tự gán giờ nhận. Vì sao đây là thiết kế không an toàn?

**Đáp án:** Timestamp lần retry có thể khác lần đầu, vì server gán receive time mới. Request retry có thể tạo point thứ hai thay vì cùng point identity. Agent nên giữ timestamp gốc, tag set và precision nhất quán trong mọi lần retry.

### Bài 6 — Chọn cách lưu trạng thái mới nhất

Một cảm biến thay trạng thái `active` sang `inactive`. Hệ thống chạy InfluxDB 3 Core và cần luôn truy vấn được trạng thái cuối cùng một cách tin cậy. Nên ghi đè cùng timestamp hay ghi point mới?

**Đáp án:** Ghi mỗi thay đổi thành point append-only có timestamp riêng theo event time, rồi truy vấn theo `ORDER BY time DESC LIMIT 1` hoặc hàm `LAST` phù hợp. Core không bảo đảm thứ tự overwrite khi ghi duplicate point, nên không dùng cách ghi đè để duy trì last-value.

## 12. Ghi nhớ

- Point identity là **measurement/table + toàn bộ tag set + timestamp**. Field set không tham gia khóa.
- Trong InfluxDB 1.x/2.x OSS TSM, duplicate point hợp nhất field sets; field key trùng nhau dùng giá trị lần ghi mới. Field không được gửi lại vẫn có thể còn.
- Trong InfluxDB 3 Core, duplicate point cũng hợp nhất field sets, nhưng giá trị field xung đột **không được bảo đảm theo thứ tự ghi**. Không dựa vào overwrite để cập nhật last-value.
- Đổi tag value, thêm tag hoặc bỏ tag làm tag set thay đổi; dữ liệu mới thuộc point identity/series khác, lịch sử cũ không tự di chuyển.
- Giữ tags nhưng đổi timestamp tạo point mới trên cùng series. Gửi thiếu timestamp khiến server gán thời điểm nhận; retry có thể trở thành point mới.
- Dùng precision tường minh và giữ event timestamp ổn định trong retry. Field `version` hoặc `event_id` không tự phân biệt point; nếu cần nhiều sự kiện cùng timestamp, chọn định danh khác có chủ đích và cân nhắc cardinality.
- Trước khi thay schema hoặc ghi lại dữ liệu, xác nhận hành vi của đúng engine/edition và thử trên database thử nghiệm.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Line protocol: point identity, duplicate points, overwrite không xác định và append-only patterns](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
2. [InfluxDB 2 OSS — Handle duplicate data points: union field sets, tag duy nhất và tăng timestamp](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/)
3. [InfluxDB 2 OSS — Line protocol: measurement, tag set, field set và timestamp](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
4. [InfluxDB 1 OSS — FAQ: cách xử lý duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
5. [InfluxDB 1 OSS — Line protocol reference: duplicate points và duplicate tag/field keys](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)

*Hành vi duplicate trong bài được phân biệt rõ giữa InfluxDB 1.x/2.x OSS TSM và InfluxDB 3 Core theo tài liệu InfluxData. Hãy kiểm tra đúng phiên bản/edition trước khi dùng quy trình correction hoặc overwrite trên production. Bài này chưa qua vòng Content QA chuyên môn của STEP 6 NEW.*


