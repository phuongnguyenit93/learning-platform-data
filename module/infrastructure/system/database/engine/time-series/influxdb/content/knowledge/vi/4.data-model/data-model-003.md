# Tag key, tag value và vai trò của thuộc tính định danh

> **Chương:** Mô hình dữ liệu  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Thiết kế và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics hệ thống, cảm biến và sự kiện. Bài này tập trung vào **tag key, tag value và thuộc tính định danh**, rồi áp dụng vào thu thập với Telegraf, truy vấn theo phiên bản InfluxDB, retention, dashboard và giám sát vận hành.

## 1. Mục tiêu và vấn đề thực tế

Hình dung một nhà máy có nhiều cảm biến. Lúc 10:00, hệ thống nhận hai điểm nhiệt độ:

- Sensor **s-17** ở **plant-a** đo **26,4°C**.
- Sensor **s-18** ở **plant-a** đo **31,2°C**.

Nếu chỉ lưu **temperature_c=26.4** và **temperature_c=31.2**, truy vấn không biết mỗi giá trị thuộc thiết bị nào. Nếu lưu cùng một thời điểm nhưng không có nhãn phân biệt, các điểm còn có thể **trùng danh tính** trong một measurement/table. Tags giải quyết việc gắn **ngữ cảnh định danh và phân loại** cho các giá trị đo.

Sau bài học, người học có thể:

1. Phân biệt **tag key**, **tag value**, **tag set**, **field**, **timestamp**, **measurement** (InfluxDB 1.x/2.x) và **table** (InfluxDB 3).
2. Xác định thuộc tính nào mô tả **nguồn đo**, **ngữ cảnh đo** và **phép đo thực tế**; chọn tag hay field dựa vào cách truy vấn và tính ổn định.
3. Giải thích sự kết hợp **measurement/table + tag set + timestamp** xác định một point; phân biệt **định danh vật lý** với **định danh dữ liệu**.
4. Tính/ước lượng **series cardinality** và nhận biết cách một tag biến động gây bùng nổ số series trên engine TSM.
5. Thiết kế tên và giá trị tag nhất quán, chống nhầm dữ liệu giữa site/device và tránh lỗi **case-sensitive**, empty value, escaping, field/tag trùng tên.
6. Viết dữ liệu mẫu bằng **line protocol**, kiểm tra nhãn bằng **InfluxQL (1.x)**, **Flux (OSS 2.x)** và **SQL (3 Core)**; minh họa cách Telegraf chuyển tags vào InfluxDB.
7. Hiểu đúng giới hạn của tag khi làm đa thuê bao, phân quyền, retention, cảnh báo và truy vết thiết bị.

Một quy tắc dễ nhớ: **field trả lời “đã đo được giá trị gì?”, tag trả lời “giá trị đó của ai/ở đâu/trong ngữ cảnh nào?”, timestamp trả lời “khi nào?”**. Đây là quy tắc khởi đầu, không phải lời giải cho mọi trường hợp.

## 2. Đọc tag key và tag value ngay trong line protocol

### 2.1. Cấu trúc một point

Ví dụ về dữ liệu cảm biến sử dụng InfluxDB line protocol:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2 1735689600000000000
~~~

Dòng trên có bốn phần:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| **Measurement** (v1/v2) hoặc **table** (v3) | **environment** | Nhóm dữ liệu đo môi trường có schema thống nhất |
| **Tag key** | **device**, **site** | Tên thuộc tính metadata phân biệt nguồn/ngữ cảnh |
| **Tag value** | **s-17**, **plant-a** | Giá trị chuỗi tương ứng với tag key |
| **Field set** | **temperature_c=26.4**, **humidity_pct=64.2** | Các giá trị đo thực sự, tính toán được |
| **Timestamp** | **1735689600000000000** | Unix nanosecond của **2025-01-01T00:00:00Z** |

Cú pháp tổng quát:

~~~text
<measurement-or-table>[,<tag_key>=<tag_value>,...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

- Dấu phẩy ngay sau **environment** mở đầu danh sách tags; các cặp tag được nối bằng dấu phẩy.
- Dấu **=** nối một tag key với tag value. **device=s-17** là **một tag**, không phải một field.
- Dấu cách **không được escape** đầu tiên phân tách phần measurement/tags với field set; dấu cách tiếp theo phân tách field set với timestamp.
- Mỗi point phải có **ít nhất một field**; tags là tùy chọn.
- Timestamp không phải tag. Nó biểu diễn thời điểm đo, thông thường nên được giữ từ thiết bị/gateway thay vì gán lúc nhận nếu dữ liệu có thể đến muộn.

Ở đây **device** và **site** là tag keys; **s-17** và **plant-a** là tag values. **device** không phải tên measurement; **plant-a** không phải một field value; một thuộc tính định danh có thể là tag nhưng không tự động là **khóa chính của một bảng quan hệ**.

### 2.2. Tag key đặt tên thuộc tính; tag value chỉ là một giá trị của thuộc tính đó

Giả sử có ba point:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a temperature_c=26.8 1735689660000000000
environment,device=s-18,site=plant-a temperature_c=31.2 1735689600000000000
~~~

Trong ba dòng:

- **device** xuất hiện ba lần nhưng là **một tên tag key** trong schema; có **hai giá trị phân biệt**, **s-17** và **s-18**.
- **site** có một giá trị phân biệt là **plant-a**.
- Hai điểm của **s-17** ở hai timestamp thuộc cùng một **tag set**.
- Điểm của **s-18** tại timestamp bằng điểm thứ nhất vẫn thuộc một tag set khác nên vẫn được nhận diện riêng.

**Tag set** là toàn bộ các cặp key=value gắn với point, ví dụ:

~~~text
{device=s-17, site=plant-a}
{device=s-18, site=plant-a}
~~~

Thứ tự logic của các cặp trong tag set không làm thay đổi ý nghĩa “thiết bị s-17 tại plant-a”. Tuy nhiên **cách sắp thứ tự tags khi gửi line protocol có thể tác động hiệu năng và schema vật lý tùy engine**; phần 7 giải thích cụ thể.

### 2.3. Tag value là chuỗi, kể cả khi nhìn giống số hoặc boolean

~~~text
machine_status,device=17,enabled=true,site=plant-a status_code=2i,is_healthy=true 1735689600000000000
~~~

Ở đây:

| Biểu thức | Loại dữ liệu | Vì sao? |
| --- | --- | --- |
| **device=17** | Tag value **"17"** dạng chuỗi | Nằm trước dấu cách phân tách field set |
| **enabled=true** | Tag value **"true"** dạng chuỗi | Tag không mang kiểu boolean |
| **status_code=2i** | Field số nguyên | Nằm trong field set, hậu tố **i** |
| **is_healthy=true** | Field boolean | Nằm trong field set, không có dấu ngoặc kép |

Không thực hiện phép toán cộng/trừ trực tiếp với tag như thể đó là số đo. Muốn tổng hợp nhiệt độ, áp suất, số request hoặc dung lượng, hãy đặt các giá trị đó trong **fields**. Tags chủ yếu phục vụ **lọc, nhóm, chia series và phân loại**.

## 3. Thuộc tính định danh là gì?

### 3.1. Định danh nguồn, định danh ngữ cảnh và giá trị đo

Trong hệ thống IoT, ta thường phân biệt:

| Thuộc tính | Ví dụ | Vai trò | Mô hình hóa thường gặp |
| --- | --- | --- | --- |
| **device_id** | s-17 | Định danh thiết bị tạo dữ liệu | Tag |
| **site** | plant-a | Nơi đặt thiết bị tại thời điểm đo | Tag nếu thường lọc theo site |
| **line** | line-2 | Dây chuyền sản xuất | Tag nếu có số nhóm hữu hạn |
| **sensor_type** | temperature | Loại nguồn/loại phép đo | Tag hoặc tách measurement, tùy workload |
| **temperature_c** | 26.4 | Giá trị liên tục cần tính AVG/MAX | Field |
| **battery_pct** | 82.0 | Giá trị định lượng có thể thay đổi | Field |
| **firmware_version** | 2.8.1 | Thuộc tính phiên bản thay đổi theo thời gian | Tag nếu cần so nhóm bản phát hành; field nếu chỉ cần xem trạng thái/lịch sử |
| **request_id** | ID gần như duy nhất mỗi sự kiện | Truy vết từng request | Thường field hoặc lưu trong log/tracing ở v1/v2 |
| **received_at** | 2025-01-01T00:00:02Z | Thời điểm pipeline nhận message | Metadata theo dõi ingest, không thay timestamp đo |

**device_id** là danh tính nguồn đo. **site** và **line** mô tả **ngữ cảnh có thể đổi khi chuyển thiết bị**. Cả hai nhóm đều có thể dùng làm tag nếu cần so sánh/filter theo lịch sử. Song khi **site** thay đổi, tag set thay đổi, do đó từ góc nhìn time-series sẽ có **hai series khác nhau**, dù phần cứng vẫn là s-17.

### 3.2. Phân biệt identity của tài sản với identity của point

Đừng đánh đồng ba mức danh tính:

- **Danh tính tài sản (asset identity):** chiếc cảm biến vật lý s-17, bất kể thay pin hoặc chuyển nhà máy. Có thể là **device_id** ổn định từ một registry.
- **Danh tính series:** một measurement/table cùng **toàn bộ tập tags**. Ví dụ **environment,device=s-17,site=plant-a**.
- **Danh tính point:** danh tính series cùng **timestamp**, ví dụ điểm của s-17 tại plant-a lúc **2025-01-01T00:00:00Z**.

Một thiết bị có thể tạo nhiều series: khi site thay đổi, khi firmware được lưu trong tags, hoặc khi nguồn phát nhiều phép đo được chia theo measurement/table. Một series có vô số điểm ở các timestamp khác nhau. **Tag không bảo đảm thiết bị chỉ được ghi một lần**, và cùng một **device_id** có thể xuất hiện ở nhiều bảng/bucket/database.

~~~mermaid
flowchart LR
    A["Asset ID: device s-17"] --> B["Từ 01/01: site plant-a"]
    A --> C["Từ 02/01: site plant-b"]
    B --> D["Series A: environment + device=s-17, site=plant-a"]
    C --> E["Series B: environment + device=s-17, site=plant-b"]
    D --> F["Các point theo timestamp"]
    E --> G["Các point theo timestamp"]
~~~

Nếu mục tiêu là **đếm số thiết bị vật lý duy nhất trong tháng**, không đếm thô số series; sensor chuyển nhà máy có thể được tính thành hai series. Cần định nghĩa “thiết bị hoạt động ở đâu vào thời điểm nào” và truy vấn distinct theo device_id hoặc đối chiếu registry tài sản.

### 3.3. Danh tính phải ổn định và duy nhất trong phạm vi đã định

Trước khi đặt **device_id** làm tag, hãy xác định:

1. **Phạm vi duy nhất:** **s-17** là duy nhất toàn doanh nghiệp hay chỉ duy nhất trong một site? Nếu chỉ duy nhất theo site, danh tính cần ghép **site+device** hoặc gán thêm **asset_id** toàn cục.
2. **Khả năng tái sử dụng:** không cấp lại device_id cũ cho một thiết bị khác nếu cần phân tích liên tục theo lịch sử; nếu buộc tái sử dụng, cần có ID phiên bản/giai đoạn hợp lệ.
3. **Ổn định theo thời gian:** không tạo device_id mới theo mỗi lần restart hay mỗi batch nếu đó vẫn là một nguồn.
4. **Chuẩn hóa ký tự:** quyết định dùng **s-17** hay **S-17**, trim khoảng trắng hay không; InfluxDB phân biệt chữ hoa và thường.
5. **Ngữ cảnh lịch sử:** nếu chuyển site, tag site nên thể hiện **site tại thời điểm phát sinh phép đo**, không ghi lại lịch sử với giá trị site hiện tại làm sai bản đồ lịch sử.

Một ID trong tags nên là ID **đã được hệ thống nguồn xác minh**, không phải tên hiển thị dễ đổi như **“Máy nén tầng 2”**. Tên hiển thị có thể tra từ registry trên dashboard hoặc nằm ở field nếu nghiệp vụ cần lưu lịch sử.

## 4. Tag hay field: tiêu chí ra quyết định

### 4.1. Câu hỏi cần hỏi trước khi thêm tag

Hãy xét một thuộc tính theo thứ tự sau:

1. **Thuộc tính có diễn tả metadata của nguồn/ngữ cảnh không?** Nếu là phép đo định lượng cần tính toán, ưu tiên field.
2. **Người dùng có thường lọc/nhóm theo thuộc tính này không?** Nếu có, tag thường tiện nhất, đặc biệt trên InfluxDB OSS 1.x/2.x.
3. **Giá trị có ổn định trong phạm vi một chuỗi không?** Thay đổi thường xuyên có thể làm sinh nhiều series khi đặt ở tag.
4. **Số giá trị và số tổ hợp sẽ lớn đến đâu?** Tính theo tag set đầy đủ, không chỉ nhìn số giá trị của một tag.
5. **Thuộc tính có nhạy cảm hoặc là dữ liệu cá nhân không?** Tags không phải cơ chế phân quyền; tránh đưa bí mật/PII vào nhãn, nhất là nhãn dễ lộ trong logs, diagnostics hoặc URLs truy vấn.

Không có quy tắc rằng **mọi thuộc tính giống ID đều phải là field** hoặc **mọi ID đều phải là tag**. **device_id** phân biệt nguồn liên tục phù hợp làm tag; **request_id** gần như duy nhất mỗi phép đo có thể gây chi phí không chấp nhận được ở engine TSM, dù nó cũng là một “ID”.

### 4.2. Các quyết định minh họa

| Thuộc tính | Nên chọn trong hệ thống cảm biến OSS 2.x điển hình | Giải thích |
| --- | --- | --- |
| **site=plant-a** | Tag | Ít giá trị, thường lọc dashboard và cảnh báo |
| **device=s-17** | Tag | Cần xem đường riêng của mỗi sensor; số sensor có thể quản lý |
| **room=lab-1** | Tag nếu hay lọc; khác thì field/registry | Cân nhắc tổ hợp tag set và ngữ cảnh thay đổi |
| **temperature_c=26.4** | Field | Cần MIN/MAX/AVG, đo liên tục |
| **battery_pct=82** | Field | Giá trị thay đổi theo mỗi phép đo |
| **request_id=...** | Field/log trace | Hầu như duy nhất mỗi point, nổ cardinality trên TSM |
| **error_code=E17** | Tag nếu ít mã và hay lọc; field nếu mã đa dạng | Phụ thuộc phân bố và workload |
| **firmware_version=2.8.1** | Quyết định theo nhu cầu | Tag để phân tích theo release; field nếu đổi liên tục hay không cần lọc |
| **tenant_id=org-42** | Tag *có điều kiện*, cần thiết kế phân quyền riêng | Nhãn phân loại không tự cô lập dữ liệu giữa các tenant |

Ví dụ các điểm **không nên** mô hình hóa như sau trên TSM nếu có một ID mới mỗi sự kiện:

~~~text
# KHÔNG NÊN với cardinality rất cao:
http_requests,host=web-1,request_id=a1b2c3 latency_ms=12.4
http_requests,host=web-1,request_id=d4e5f6 latency_ms=18.7
http_requests,host=web-1,request_id=g7h8i9 latency_ms=9.8
~~~

Đối với dashboard latency theo host và status, thay bằng:

~~~text
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=12.4,request_id="a1b2c3"
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=18.7,request_id="d4e5f6"
http_requests,host=web-1,method=GET,status_class=2xx latency_ms=9.8,request_id="g7h8i9"
~~~

Trong trường hợp cần tra cứu từng request theo ID với tốc độ cao, một hệ thống **logs/traces có index dành cho request ID** có thể phù hợp hơn việc liên tục quét các field string trong InfluxDB. Mẫu trên minh họa lựa chọn schema, không có nghĩa truy vấn field **request_id** sẽ nhanh trên TSM.

## 5. Tag set, series key, point identity và điểm trùng

### 5.1. Trên InfluxDB OSS 1.x/2.x dùng TSM

Một **series key** được xác định bởi **measurement + tập tags**. Field values và timestamp **không thuộc series key**. Một **point** được xác định bởi **measurement + tag set + timestamp** trong ngữ cảnh không gian dữ liệu tương ứng.

Ví dụ:

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,device=s-17,site=plant-a humidity_pct=64.2 1735689600000000000
environment,device=s-18,site=plant-a temperature_c=31.2 1735689600000000000
~~~

Hai dòng đầu có **cùng measurement, cùng tag set và cùng timestamp**, nên cùng danh tính point. Trong InfluxDB 1.x/2.x TSM, ghi các field set bổ sung vào cùng point tạo **hợp nhất fields**; nếu cùng field key bị ghi đè, **giá trị ghi sau** có thể thắng theo hành vi được tài liệu sản phẩm mô tả. Dòng thứ ba có **device=s-18**, thuộc series khác, dù timestamp bằng nhau. Đừng áp dụng quy tắc ghi đè của TSM sang InfluxDB 3.

Một lỗi nguy hiểm là vô tình loại tag **device**:

~~~text
environment,site=plant-a temperature_c=26.4 1735689600000000000
environment,site=plant-a temperature_c=31.2 1735689600000000000
~~~

Hai phép đo khác sensor giờ có cùng danh tính point. Hệ thống không còn đủ thông tin để giữ hai đường sensor độc lập. Điều này giải thích tại sao **định danh nguồn** là yêu cầu **đúng dữ liệu**, không chỉ là tối ưu tốc độ truy vấn.

### 5.2. Trên InfluxDB 3 Core

InfluxDB 3 Core dùng mô hình **database → table → tag columns, field columns, time**. Tài liệu mô tả **khóa của một hàng trong table** là **tag set + timestamp**; tên table xác định phạm vi chứa hàng. Tag có thể xuất hiện dưới dạng cột chuỗi (và có thể null khi không hiện diện).

InfluxDB 3 có cơ chế hợp nhất điểm trùng nhưng **không bảo đảm kết quả “last write wins” xác định cho các field xung đột cùng khóa** khi dữ liệu được xử lý/flush. Không xây nghiệp vụ cập nhật trạng thái hiện tại bằng cách ghi lặp **cùng table, tag set và timestamp**, kỳ vọng giá trị mới chắc chắn thắng. Với trạng thái thay đổi, dùng các point với timestamp sự kiện mới; nếu cần một nguồn sự thật có khả năng update/transaction, quản lý trạng thái trong hệ thống phù hợp rồi chỉ xuất metrics/time series sang InfluxDB.

**Điểm cần nhớ:** Với mọi phiên bản, tag set không chỉ là nhãn trình bày. **Một thay đổi dù nhỏ ở tag value có thể đổi series/khóa point và cách tổng hợp dữ liệu**.

## 6. Cardinality: chi phí khi dùng thuộc tính định danh

### 6.1. Phân biệt tag value cardinality và series cardinality

- **Tag value cardinality:** số giá trị phân biệt của **một tag key**, ví dụ **site** có 4 giá trị.
- **Series cardinality:** số **cặp measurement + tag set** phân biệt trong phạm vi dữ liệu được xét. Trên TSM, đây là một chỉ số quan trọng cho tài nguyên index/bộ nhớ và tốc độ ingest/query.
- **Số point:** lượng mẫu theo thời gian. Một series đo mỗi 10 giây có **8.640 timestamp trong một ngày**, nhưng vẫn là **một series** nếu tags không đổi.

Giả sử có **4 sites**, mỗi site có **25 devices**, mỗi device có **3 nhóm phép đo** tương ứng ba measurements riêng biệt. Nếu mỗi device thuộc đúng một site và có đủ ba measurements:

~~~text
Số thiết bị vật lý = 4 × 25 = 100
Số tag set (device, site) = 100
Số series = 100 × 3 measurements = 300
Số point nếu mỗi series đo 10 giây/lần trong 1 ngày
          = 300 × 8640 = 2.592.000
~~~

Đây là ví dụ đã xác định rõ giả định. Nếu các tags có thể kết hợp tự do, **tích số giá trị mỗi tag chỉ là cận trên gần đúng** cho số tổ hợp; số series thực phụ thuộc các tổ hợp đã xuất hiện. Không được tự nhân số **sites × toàn bộ devices** nếu mỗi device chỉ thuộc một site, vì như vậy sẽ đếm sai.

### 6.2. Khi một ID mới xuất hiện mỗi point

Vẫn dùng **100 devices**, mỗi thiết bị phát **một point mỗi 10 giây**. Nếu mỗi point thêm tag **request_id** duy nhất:

~~~text
100 devices × 6 points/phút × 60 phút × 24 giờ
= 864.000 giá trị request_id khác nhau/ngày
≈ 864.000 tag set khác nhau/ngày
≈ 864.000 series chỉ cho một measurement, nếu mỗi request_id thực sự duy nhất
~~~

Trong khi đó, không có **request_id** thì chỉ khoảng **100 series** cho measurement đó khi tags ổn định. Số point trong ngày **không đổi**, nhưng gánh nặng **series/index** trên TSM có thể tăng khoảng **8.640 lần**. Mức tác động cụ thể cần đo bằng môi trường thực tế; ví dụ cho thấy cardinality có thể phình to vì danh tính được gán sai cấp.

### 6.3. Khác biệt giữa TSM và InfluxDB 3 Core

| Khía cạnh | OSS 1.x/2.x dùng TSM | InfluxDB 3 Core |
| --- | --- | --- |
| Tag và truy vấn | Tags được index riêng; lọc theo tag thường hiệu quả hơn lọc field value | Tags là cột chuỗi, tham gia khóa hàng, sắp xếp/lọc qua engine lưu trữ cột |
| Tác động của cardinality | Series cardinality cao có thể làm tăng chi phí index/RAM và chậm thao tác | Engine được thiết kế để hỗ trợ tag-value/series cardinality rất lớn; **không có cùng nút thắt index TSM** |
| Thiết kế cần cân nhắc | Giới hạn tag biến động cao; đo số series, index, query latency | Tránh quá nhiều cột/tags, chuỗi kích thước lớn, schema thưa và truy vấn trả quá nhiều hàng |
| Tag ưu tiên | Chọn tags phục vụ lọc và nhóm; cân nhắc cardinality chặt chẽ | Chọn tags đại diện danh tính/ngữ cảnh, chú ý thứ tự cột/tag ở **lần ghi đầu tiên** |

Tài liệu của InfluxDB 3 Core mô tả khả năng hỗ trợ tag-value cardinality **rất lớn, không bị giới hạn như TSM**. Điều đó **không có nghĩa tags vô hạn là miễn phí**: row width, file sizes, lưu trữ, bộ nhớ truy vấn, chi phí sắp xếp và độ lớn kết quả vẫn tăng theo khối lượng và schema. Tránh máy móc chép ngưỡng cardinality của TSM áp cho InfluxDB 3 Core, nhưng cũng tránh thêm hàng chục tags chỉ vì engine mới.

## 7. Quy tắc tên, ký tự, tính nhất quán và thứ tự tags

### 7.1. Case-sensitive: tên khác một ký tự là giá trị khác

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4
environment,device=S-17,site=plant-a temperature_c=26.8
environment,device=s-17,site=Plant-A temperature_c=27.1
~~~

InfluxDB phân biệt **s-17** với **S-17**; **plant-a** với **Plant-A**. Ba dòng có các tag sets khác nhau. Một ứng dụng gửi **device_id** còn ứng dụng khác gửi **deviceId** cũng tạo **hai tag keys** khác nhau, dẫn tới câu truy vấn lọc thiếu dữ liệu. Hãy chọn naming convention như **snake_case** cho key, canonical lowercase cho IDs nếu phù hợp nghiệp vụ, và áp dụng ngay tại nguồn/Telegraf processor.

### 7.2. Escaping và dấu nháy

Trong line protocol, **tag key và tag value đều là chuỗi**; không đặt dấu nháy kép quanh tag value để biểu diễn kiểu string. Dấu nháy đặt ở tag có thể được hiểu là **một phần giá trị**, gây sai danh tính.

~~~text
# Đúng: value là "plant a" (space được escape)
environment,device=s-17,site=plant\ a temperature_c=26.4

# Đúng: value là "plant,a" (comma được escape)
environment,device=s-17,site=plant\,a temperature_c=26.4

# Đúng: value là "a=b" (equal sign được escape)
environment,device=s-17,site=a\=b temperature_c=26.4

# Sai về ngữ nghĩa mong muốn: dấu nháy có thể trở thành một phần tag value
environment,device=s-17,site="plant-a" temperature_c=26.4
~~~

Các ví dụ trên giả định cú pháp escaping line protocol. **Field string** có quy tắc khác: đặt trong nháy kép, ví dụ **model="thermometer-v2"**. Cần tránh **tag key trùng tên field key** trong cùng measurement/table. Trên InfluxDB 3 Core, trùng tên làm phát sinh **column conflict** và có thể khiến write bị từ chối; trên TSM có thể gây hành vi truy vấn khó hiểu.

### 7.3. Giá trị thiếu, rỗng và đổi schema

**Tag value rỗng khác tag vắng mặt về mặt nghiệp vụ**, nhưng InfluxDB 3 Core **không cho giá trị tag rỗng ở line protocol**; nên **bỏ tag khỏi dòng** khi không có giá trị thực sự. Null/vắng mặt trong mô hình 3 không được coi là cùng chuỗi với literal **"unknown"**.

Không tự gán **device=unknown** cho mọi thiết bị mất ID: các point có thể trùng danh tính nếu còn tags và timestamp giống nhau. Nếu cần một nhóm dữ liệu không xác định, dùng quy tắc ingestion rõ ràng và theo dõi **unknown_device_count** riêng. Với thiết bị không có ID, nên **quarantine** hoặc bổ sung ID đáng tin ở gateway trước khi ghi.

Tránh tên key dựa trên giá trị động, ví dụ:

~~~text
# THIẾT KẾ XẤU: mỗi sensor tạo một tag key mới
environment,sensor_17=on temperature_c=26.4
environment,sensor_18=on temperature_c=31.2

# THIẾT KẾ TỐT: một tag key ổn định, tag value thay đổi có quy tắc
environment,device=s-17 temperature_c=26.4
environment,device=s-18 temperature_c=31.2
~~~

Ở InfluxDB 3, tag key mới có thể trở thành **cột schema mới**. Số lượng cột tăng không kiểm soát sẽ gây **wide schema** và gặp giới hạn cột của phiên bản/cấu hình, khác với bài toán tag value cardinality.

### 7.4. Thứ tự tags có ý nghĩa vận hành khác nhau theo engine

- **InfluxDB OSS 1.x/2.x TSM:** tài liệu line protocol khuyên **sắp tag keys theo thứ tự từ điển theo bytes** trước khi gửi để tối ưu hiệu năng/chuẩn hóa điểm ghi.
- **InfluxDB 3 Core:** thứ tự cột vật lý được xác định từ lần ghi đầu tiên vào table, ảnh hưởng hiệu năng filter/sort. Tài liệu schema design khuyên đặt các tag thường truy vấn nhất **trước** khi định hình schema từ lần ghi đầu. Ví dụ nếu thường lọc **site** rồi **device**, cần lên kế hoạch thứ tự ấy ngay khi tạo table bằng ghi dữ liệu.

Hai gợi ý tối ưu này thuộc **hai engine khác nhau**; không nên xem là một chỉ thị trái ngược trong cùng phiên bản. Với InfluxDB 3 Core, kiểm tra tài liệu version cụ thể trước khi cố “đổi thứ tự cột” của table đã ghi; thứ tự đã cố định từ first write và có thể yêu cầu tái tạo table khi thiết kế lại.

## 8. Quy trình thu thập: gắn danh tính đúng ngay từ đầu

### 8.1. Nên gắn tag ở sensor, gateway hay Telegraf?

Có ba nguồn thông tin:

| Nơi phát sinh tag | Thích hợp cho | Rủi ro cần chặn |
| --- | --- | --- |
| **Sensor/application** | device_id phần cứng, mã ứng dụng, service name | ID có thể giả mạo hoặc bị firmware tự thay |
| **Gateway/MQTT broker** | site/line xác minh bởi deployment, tenant/site mapping | Gateway gán nhầm site khiến ghi sai lịch sử |
| **Telegraf processors / agent config** | env, region, cluster, metadata deployment chung | Gắn cùng giá trị mặc định cho mọi thiết bị trong nhiều site |

Tính đúng đắn của **device_id** và **site** nên được đảm bảo bằng hợp đồng dữ liệu. Đừng chỉ tin một payload gửi từ nguồn không xác thực; gateway có thể map authenticated device identity sang canonical ID và vị trí triển khai.

### 8.2. Ví dụ MQTT → Telegraf → InfluxDB OSS 2.x

Giả định: MQTT broker ở **127.0.0.1:1883**, InfluxDB OSS 2.x ở **127.0.0.1:8086**, organization **plant-ops**, bucket **env_raw** đã tồn tại; **INFLUX_TOKEN** được cấp quyền ghi.

**Nội dung payload từ sensor/gateway** (line protocol):

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
~~~

Không có timestamp trong payload mẫu thử nên thời gian sẽ được gán khi parse/ingest theo hành vi thành phần. Với dữ liệu production có thể đến muộn, nguồn nên truyền **event timestamp** hợp lệ đúng precision.

**Cấu hình Telegraf minh họa**:

~~~toml
[agent]
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  qos = 1
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

**Phát một message thử** khi broker không yêu cầu xác thực:

~~~bash
mosquitto_pub -h 127.0.0.1 -t factory/line-2/environment \
  -m 'environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2'
~~~

Trong cấu hình này:

1. **inputs.mqtt_consumer** subscribe topic **factory/+/environment** và parse dữ liệu theo **data_format = "influx"**; không cần suy đoán tên tag từ tên topic.
2. **device** và **site** đã có trong payload line protocol; Telegraf giữ ngữ nghĩa tag khi xuất tới InfluxDB.
3. **outputs.influxdb_v2** dùng organization/bucket/token của OSS 2.x; không dùng nguyên cấu hình này cho native InfluxDB 3 Core.
4. Nếu agent có thêm **host tag** hoặc các **global tags** mặc định, cần kiểm tra tag set cuối cùng sau khi ingest: một tag ngoài ý muốn cũng thay đổi danh tính series và tăng cardinality.
5. MQTT QoS, buffer và retry giúp giảm mất mẫu nhưng không mặc định cung cấp bảo đảm exactly-once từ thiết bị đến cơ sở dữ liệu. Nếu phát lại cùng tag set + timestamp, cần hiểu quy tắc xử lý point trùng của engine.

Khi hệ thống lưu **line** trong topic nhưng payload thiếu **line** tag, có thể thêm metadata tại gateway hoặc Telegraf processor với mapping đã kiểm chứng. Không giả định Telegraf tự lấy **line-2** từ MQTT topic và biến thành tag nếu parser/config chưa khai báo điều đó.

### 8.3. Khi đích là InfluxDB 3 Core

Telegraf phiên bản có **outputs.influxdb_v3** có thể gửi native đến InfluxDB 3 Core. Mô hình tag key/tag value của point vẫn được giữ, nhưng cấu hình output dùng **database** và API native v3, không dùng organization/bucket như output v2.

Ví dụ đoạn output **thay thế** output ở trên cho sản phẩm 3 Core có plugin tương thích:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "$INFLUXDB3_AUTH_TOKEN"
  database = "env_prod"
~~~

Giả định database **env_prod** đã tồn tại, token hợp lệ và Telegraf hỗ trợ plugin. Nếu phiên bản Telegraf dùng **outputs.influxdb_v2** để gọi API tương thích của InfluxDB 3 Core, đó là **endpoint compatibility**, không phải dấu hiệu Core có cấu trúc bucket/organization như OSS 2.x.

## 9. Truy vấn tags theo phiên bản: ba ví dụ cùng ý nghĩa

Yêu cầu nghiệp vụ chung: **đo nhiệt độ trung bình mỗi 5 phút, riêng site plant-a, tách từng device trong 1 giờ gần nhất**. Các query dùng dữ liệu **environment** liên tục được ghi như ví dụ ở mục 8.

### 9.1. InfluxDB OSS 1.x — InfluxQL

Chọn database và retention policy phù hợp trước khi truy vấn:

~~~sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= now() - 1h
  AND "site" = 'plant-a'
GROUP BY time(5m), "device"
fill(none);
~~~

Lệnh **WHERE "site" = 'plant-a'** lọc tag value; **GROUP BY "device"** phân nhóm theo định danh sensor. Có thể xem danh sách tag keys/values trên measurement bằng InfluxQL:

~~~sql
SHOW TAG KEYS FROM "environment";
SHOW TAG VALUES FROM "environment" WITH KEY = "site";
~~~

Đây là cú pháp **InfluxQL** của dòng 1.x; không dán nguyên vào Flux Data Explorer và kỳ vọng tương thích.

### 9.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "env_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "mean_by_device")
~~~

Trong Flux, tags thường xuất hiện như các **cột** và là một phần **group key** của các bảng series đầu vào. Lọc **r.site** chọn site; các series theo **device** được giữ tách biệt qua **aggregateWindow** theo group key mặc định. Nếu pipeline có thao tác **group(columns: ...)**, phải kiểm tra lại group key: gom tất cả device thành một bảng trước khi tính AVG có thể vô tình xóa ý nghĩa “mỗi device một đường”.

Muốn xác định danh sách ID device thay vì tính AVG, có thể dùng lựa chọn **schema.tagValues** trong Flux với bucket, tag và điều kiện thời gian được chọn; nhớ giới hạn time range để tránh lấy toàn bộ lịch sử khi không cần thiết.

### 9.3. InfluxDB 3 Core — SQL

Chọn database thích hợp khi kết nối đến InfluxDB 3 Core:

~~~sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  device,
  AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= NOW() - INTERVAL '1 hour'
  AND site = 'plant-a'
GROUP BY 1, device
ORDER BY window_start, device;
~~~

Ở InfluxDB 3 Core, **device** và **site** là các cột chuỗi. **GROUP BY device** giữ định danh device; nếu bỏ device khỏi GROUP BY thì kết quả là trung bình gộp các sensor trong plant-a. Có thể xem các device xuất hiện trong khoảng gần đây:

~~~sql
SELECT DISTINCT device
FROM environment
WHERE time >= NOW() - INTERVAL '1 day'
  AND site = 'plant-a'
ORDER BY device;
~~~

Không coi **Flux** là ngôn ngữ native của InfluxDB 3 Core: phiên bản Core hỗ trợ **SQL và InfluxQL**, không chạy Flux Tasks/Queries của OSS 2.x như một phần khả năng native.

## 10. Thiết kế dashboard và cảnh báo theo đúng thuộc tính định danh

### 10.1. Một dashboard hữu ích cần giữ đúng nhóm

Đối với nhà máy có **plant-a** và **plant-b**, dashboard nên có bộ lọc **site**, biến **device** phụ thuộc site (nếu device_id chỉ duy nhất theo site), và các panel:

- **Nhiệt độ gần nhất của từng device**, kèm timestamp của mẫu mới nhất.
- **MAX hoặc AVG theo cửa sổ** cho mỗi device; dùng AVG cho xu hướng, MAX khi cần phát hiện spike.
- **Số thiết bị hoạt động theo site** dựa trên thiết bị có mẫu trong 2 phút gần nhất, không dùng số series thay cho số asset khi thiết bị đổi tag theo lịch sử.
- **Danh sách device không có dữ liệu** bằng cách so registry thiết bị phải hoạt động với tập device đã gửi mẫu. Nếu chỉ truy vấn tập series có điểm, thiết bị im lặng có thể biến khỏi dashboard mà không có cảnh báo.

Các phép đếm distinct có ý nghĩa **trong phạm vi thời gian và tag filter**. Một câu **COUNT(*)** đếm points, không đếm thiết bị; một câu **COUNT DISTINCT(device)** có thể khác số series, đặc biệt khi một device đã chuyển site hoặc đổi firmware tags.

### 10.2. Không dùng tag làm cơ chế phân quyền

Tag **tenant_id=acme** hữu ích để phân đoạn dữ liệu, nhưng **không tự động bảo đảm người dùng tenant A chỉ xem được dữ liệu A**. Quyền truy cập thuộc hệ thống xác thực/ủy quyền, bucket/database, API, data source hoặc dịch vụ proxy. Nếu môi trường đa tenant có yêu cầu cách ly mạnh, thiết kế phân vùng/ủy quyền theo sản phẩm InfluxDB được triển khai; không dựa vào convention rằng người dùng “nhớ thêm WHERE tenant_id”.

Các tags chứa **email, số điện thoại, IP nội bộ nhạy cảm, định danh cá nhân** có thể xuất hiện trong logs, query errors, diagnostics hoặc danh sách label của dashboard. Chỉ lưu những định danh cần thiết, có chính sách retention/visibility; có thể ánh xạ sang ID giả danh khi nghiệp vụ cho phép.

### 10.3. Retention và sự biến thiên tag

Retention quản lý **giữ dữ liệu bao lâu**, không tự hợp nhất các series của một sensor. Nếu s-17 chuyển **plant-a → plant-b**, các point lịch sử vẫn giữ tag site cũ cho đến khi bị retention xóa; dashboard muốn xem **lịch sử cùng một thiết bị** nên lọc bằng **device_id** (khi ID là duy nhất toàn cục) qua toàn bộ sites rồi hiển thị site theo thời gian.

Với hệ thống cảnh báo, tag set là **nhãn phân tuyến cảnh báo**: alert nên mang device, site, ngưỡng, đơn vị và timestamp. Nếu nguồn đổi từ **device=s-17** thành **device=S-17**, hệ thống có thể xem là một nhãn khác; alert về thiết bị cũ có thể dừng hoặc bị tính “mất dữ liệu”. Chuẩn hóa tag từ sớm để tránh mất tính liên tục vận hành.

## 11. Thiết kế schema cho hai tình huống cụ thể

### 11.1. Theo dõi nhiệt độ nhà máy

**Yêu cầu:** lọc theo site, theo dõi từng device, tính MAX nhiệt độ trong 5 phút, lưu 7 ngày raw và 90 ngày tổng hợp.

**Đề xuất:**

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4,humidity_pct=64.2
environment,device=s-18,site=plant-a temperature_c=31.2,humidity_pct=59.1
environment,device=s-25,site=plant-b temperature_c=24.9,humidity_pct=67.7
~~~

- Một measurement/table **environment** cho phép chia theo device/site; nếu sensor có cấu trúc dữ liệu quá khác nhau mới cân nhắc nhiều measurements/tables.
- **device** và **site** là tags, **temperature_c** và **humidity_pct** là fields; đây là schema dễ hiểu và dùng được với InfluxDB 1/2/3 qua endpoint phù hợp.
- Lưu **raw** và **rollup** theo chính sách retention bằng tính năng tương ứng phiên bản: TSM 1.x có CQ/retention policy, OSS 2.x có Tasks/bucket, InfluxDB 3 Core có SQL/Processing Engine/job bên ngoài và retention database.
- Khi số device tăng, theo dõi cardinality thực (đặc biệt TSM), tỉ lệ missing tag, thiết bị trùng ID và độ trễ ingest.

### 11.2. Theo dõi API latency

**Yêu cầu:** phân tích request latency theo service, route template và status class; đôi khi phải truy một request cụ thể.

**Đề xuất:**

~~~text
http_requests,service=orders,route=/orders/{id},status_class=2xx latency_ms=15.3,request_id="abc123"
http_requests,service=orders,route=/orders/{id},status_class=5xx latency_ms=245.2,request_id="xyz987"
~~~

- **service**, **route template** (không phải URL chứa UUID thật), **status_class** có số giá trị tương đối kiểm soát được nên phù hợp làm tags.
- **latency_ms** là field để thống kê p95/p99/mean (đảm bảo hàm và loại aggregate phù hợp).
- **request_id** giữ ở field hoặc trace store; không đưa vào tag trên TSM khi mỗi request có ID mới.
- Nếu công ty có route động **/orders/786215**, đừng dùng nguyên URL làm tag: mỗi order ID có thể tạo tag value mới, trong khi **/orders/{id}** ổn định.

Hai ví dụ cho thấy thiết kế tags cần xuất phát từ **câu hỏi truy vấn** và **ý nghĩa định danh**, không đơn thuần chia theo tên cột “ID hay không ID”.

## 12. Kiểm tra schema và xử lý lỗi

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm chứng |
| --- | --- | --- |
| Dashboard thấy hai đường cho một sensor | **s-17** và **S-17**; site/tag biến động; extra host tag | Liệt kê distinct tag values và các tag set mẫu |
| Dữ liệu hai sensor thành một đường | Thiếu **device** trong một phần dữ liệu | Xem payload line protocol/raw query theo timestamp |
| Số series tăng đột biến | Gắn **request_id**, transaction ID, URL động làm tag | Đếm cardinality theo tag set, so với kỳ vọng thiết bị |
| Filter site trả rỗng | Ghi **Plant-A** nhưng query **plant-a**, tag key viết khác | So cả tag key và tag value nguyên văn |
| Một site có quá nhiều device trùng tên | Device ID chỉ duy nhất cục bộ | Chuẩn hóa asset_id toàn cục hoặc nhóm theo site+device |
| Write trả lỗi schema tại InfluxDB 3 | Trùng tag/field key, vượt giới hạn cột, kiểu column không nhất quán | Xem lỗi write, sửa schema và test trên bảng mới nếu cần |
| Truy vấn theo device bị chậm | Cửa sổ quá rộng, cardinality quá cao, lọc field thay tag | Giới hạn time range và chọn nhãn phù hợp engine |
| Điểm không xuất hiện dù có phản hồi ghi | Timestamp sai/precision sai, retention, tag filter sai | Đối chiếu thời điểm và danh tính point |
| Alert không nhận ra sensor ngắt | Chỉ xét thiết bị có dữ liệu trong cửa sổ | So tập ID từ registry với tập ID đang gửi |
| Hai điểm có cùng time bất ngờ ghi đè | Cùng measurement/table + tag set + timestamp | Bổ sung nhãn nguồn thực hoặc timestamp chính xác; kiểm tra retry |

**Quy trình kiểm tra một point:**

1. Chép nguyên dòng line protocol và chỉ ra measurement/table, tag keys, tag values, fields, timestamp.
2. Xác định **tag set có đủ để phân biệt các nguồn cùng measurement tại cùng timestamp chưa**.
3. So tag key/value theo **case, khoảng trắng, escaping, nguồn canonical**.
4. Truy vấn raw trong **khoảng thời gian tuyệt đối** đủ để thấy point; sau đó mới chạy aggregate.
5. Đối chiếu số lượng device thực với distinct IDs và số series, tránh đếm nhầm point/series/asset.
6. Kiểm tra output cuối của Telegraf, quyền ghi, retention, lỗi từ server và schema vật lý tương ứng phiên bản.

## 13. Bài tập áp dụng có đáp án

**Bài 1 — Tìm tag key và tag value**

~~~text
cpu,host=web-01,region=ap-southeast-1 usage_idle=91.2,cores=8i 1735689600000000000
~~~

**Đáp án:** Tag keys là **host**, **region**; tag values tương ứng **web-01**, **ap-southeast-1**. Fields là **usage_idle** (float) và **cores** (integer). Timestamp là Unix ns. **cpu** là measurement ở OSS 1.x/2.x hoặc table ở v3.

**Bài 2 — Hai point có cùng identity không?**

~~~text
environment,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
environment,site=plant-a,device=s-17 humidity_pct=64.2 1735689600000000000
~~~

**Đáp án:** Có **cùng measurement, cùng tag set và cùng timestamp**. Đổi thứ tự viết tags không tạo identity mới về mặt logic. Trên TSM 1.x/2.x, hai field sets được hợp nhất; trên InfluxDB 3 Core, phải tuân theo quy tắc điểm trùng của Core, nhất là khi field bị xung đột.

**Bài 3 — Đếm series**

Một measurement có **3 sites**, mỗi site **20 devices**, mỗi device phát **1 point/giây** trong một giờ; tags chỉ là **site** và **device** với ID ổn định. Có bao nhiêu series và point?

**Đáp án:** Có **60 series** (3 × 20) và **216.000 points** (60 × 3.600), nếu mỗi device xuất hiện ở đúng một site và không mất mẫu. Nếu thêm **request_id duy nhất mỗi point** vào tag set, gần như toàn bộ 216.000 points sẽ thuộc 216.000 series khác nhau.

**Bài 4 — Thiết kế tag cho HTTP metrics**

Một API có **100.000 request/ngày**, chỉ **12 route templates**, cần cảnh báo p95 latency theo route. Nên dùng tag **route=/orders/{id}** hay **path=/orders/784219**?

**Đáp án:** Dùng **route template** để số giá trị kiểm soát được, thuận tiện group và alert; **path** chứa ID order sẽ bùng nổ cardinality trên TSM. Latency vẫn là **field**, không phải tag.

**Bài 5 — Thiết bị chuyển nhà máy**

Sensor **s-17** hoạt động tại **plant-a** ngày 1/1 và tại **plant-b** ngày 2/1. Hai ngày có phải cùng series nếu **site** là tag không? Có cần đổi device ID không?

**Đáp án:** **Hai series khác nhau** vì tag set khác nhau. **Không cần đổi device_id** nếu vẫn là cùng sensor; khi xem lịch sử thiết bị, lọc theo device_id ổn định, còn khi báo cáo theo địa điểm hãy giữ site tại thời điểm đo.

**Bài 6 — Chọn tag hay field cho ID**

Một event có **trace_id** mới ở mọi request, nhưng dashboard chỉ cần tỷ lệ lỗi theo **service** và **status_class**. Đâu là cách thiết kế hợp lý trên OSS 2.x?

**Đáp án:** **service** và **status_class** là tags; **trace_id** là field string hoặc ghi ở tracing system. Điều này tránh sinh thêm một series trên mỗi request và vẫn hỗ trợ nhóm lỗi cần thiết.

## 14. Tổng kết và tài liệu chính thức

**Tag key** gọi tên thuộc tính định danh/phân loại; **tag value** là chuỗi biểu thị giá trị của thuộc tính đó. **Tag set** là tổng hợp các cặp ấy, tham gia xác định series và point cùng với measurement/table và timestamp. Khi làm metrics/cảm biến/sự kiện, chọn tags phải đồng thời đảm bảo **tính đúng danh tính**, **câu truy vấn muốn trả lời**, **số tổ hợp tag** và **hành vi của phiên bản InfluxDB đang chạy**.

Nguồn tham khảo chính thức để kiểm tra chi tiết trước khi áp dụng:

1. [InfluxDB OSS 2.x — Data elements: tags, series, point](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/).
2. [InfluxDB OSS 2.x — Tags versus fields và schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
3. [InfluxDB OSS 1.x — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/).
4. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
5. [InfluxDB OSS 1.x — Duplicate points FAQ](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
6. [InfluxDB 3 Core — Schema design, primary key và query priority](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
7. [InfluxDB 3 Core — Line protocol và duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
8. [Flux — range, filter và aggregateWindow](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
9. [Telegraf — MQTT Consumer input](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).
10. [InfluxDB 3 Core — Cấu hình Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/).

> **Nguyên tắc thiết kế:** Trước khi thêm một tag mới, hãy trả lời ba câu hỏi: **giá trị này phân biệt nguồn hoặc nhóm nào**, **nó có thể sinh bao nhiêu tag sets trong vận hành thực tế**, và **dashboard/cảnh báo sẽ lọc hoặc nhóm theo nó như thế nào**. Nếu chưa trả lời được, cần xem lại mục đích của tag trước khi ghi vào production.
