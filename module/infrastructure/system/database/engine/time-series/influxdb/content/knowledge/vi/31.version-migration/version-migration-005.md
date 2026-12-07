# Đánh giá kiểu dữ liệu, khóa chính, schema và cardinality trước khi nạp

## 1. Vì sao phải đánh giá dữ liệu trước khi migration?

Migration sang InfluxDB không chỉ là đổi endpoint rồi phát lại Line Protocol. Trước khi nạp dữ liệu, cần xác định mỗi giá trị sẽ được lưu dưới kiểu nào, một điểm dữ liệu được nhận diện bằng những thuộc tính nào, các bảng có cấu trúc ổn định ra sao và tổ hợp tag sẽ tạo ra bao nhiêu series hoặc độ phức tạp của khóa hàng.

Nếu bỏ qua bước này, dữ liệu vẫn có thể được ghi nhưng kết quả sau migration không còn tương đương nguồn: số nguyên bị chuyển thành float, timestamp lệch ba hoặc sáu chữ số, nhiều sự kiện bị gộp thành một point, tag chứa ID duy nhất làm TSM index phình to, hoặc một table trong InfluxDB 3 trở thành schema rất rộng và thưa.

Phạm vi bài học là **đánh giá hợp đồng dữ liệu trước lần nạp đầu tiên**. Cần phân biệt InfluxDB 1.x/2.x dùng TSM với InfluxDB 3 Core/Enterprise dùng mô hình table và primary key theo timestamp cùng tag set. Từ đó mới quyết định cách ánh xạ dữ liệu nguồn, thiết kế schema đích và đặt tiêu chí chấp nhận batch thử.

## 2. Lập hồ sơ dữ liệu nguồn

Đừng thiết kế schema chỉ dựa trên tên cột hoặc một vài dòng mẫu. Hãy thống kê toàn bộ nguồn dữ liệu, khoảng thời gian và các giá trị thực tế.

### 2.1. Những thông tin phải kiểm kê

| Hạng mục | Câu hỏi cần trả lời | Rủi ro nếu bỏ qua |
|---|---|---|
| Nguồn và phiên bản | Đang lấy từ InfluxDB 1.x, bucket TSM 2.x hay cơ sở dữ liệu khác? | Dùng sai mô hình database/bucket/measurement/table |
| Measurement hoặc bảng nguồn | Những loại dữ liệu nào có cùng ý nghĩa và cấu trúc? | Gộp các loại bản ghi không đồng nhất vào một table |
| Kiểu từng cột | Là integer, unsigned, decimal, float, boolean, string, timestamp hay JSON? | Type conflict, mất độ chính xác hoặc query phải cast liên tục |
| Null và giá trị thiếu | Null có nghĩa là chưa đo, không áp dụng hay lỗi cảm biến? | Nhầm giá trị thiếu với 0, false hoặc chuỗi rỗng |
| Khóa nguồn | Primary key là một cột hay tổ hợp nhiều cột? Có unique trong toàn bộ lịch sử không? | Point bị ghi đè hoặc gộp do trùng identity |
| Thời gian | Cột nào là event time, đơn vị là giây, mili giây, micro giây hay nano giây? | Dữ liệu lệch thời gian hoặc rơi ngoài retention |
| Tag candidate | Thuộc tính nào được lọc/group thường xuyên và có bao nhiêu giá trị khác nhau? | Cardinality cao trên TSM hoặc primary key quá phức tạp ở v3 |
| Tần suất và khối lượng | Số điểm mỗi giây/ngày, số thiết bị, thời gian lưu và tốc độ tăng? | Ước lượng sai dung lượng và chi phí ingest |
| Quy tắc cập nhật | Nguồn append-only hay cập nhật lại cùng một bản ghi? | Hiểu nhầm InfluxDB là cơ sở dữ liệu hỗ trợ upsert tùy ý |

### 2.2. Lập thống kê kiểu dữ liệu và giá trị

Với mỗi cột, thu thập tối thiểu:

- Kiểu được khai báo ở nguồn và kiểu quan sát được trong dữ liệu thực tế.
- Min, max, số chữ số thập phân, độ dài chuỗi lớn nhất và các giá trị bất thường.
- Số lượng null, chuỗi rỗng, sentinel như `-1`, `9999`, `N/A` hoặc `unknown`.
- Số giá trị phân biệt (distinct count), tỷ lệ giá trị lặp và tốc độ thay đổi.
- Có dữ liệu vượt miền kiểu đích dự kiến hay không.

Không tự động diễn giải `0`, `-1` hoặc chuỗi rỗng là null. Hãy hỏi ý nghĩa nghiệp vụ của chúng. Ví dụ `0°C` là một phép đo hợp lệ; `-1` có thể là số lần retry âm không hợp lệ hoặc mã báo lỗi do hệ thống nguồn quy định.

### 2.3. Kiểm tra khóa và timestamp trước khi chọn schema

Giả sử nguồn có bảng:

```sql
SELECT
    device_id,
    observed_at,
    COUNT(*) AS row_count
FROM staging.sensor_readings
GROUP BY device_id, observed_at
HAVING COUNT(*) > 1;
```

Truy vấn này tìm những bản ghi trùng theo tổ hợp thiết bị và thời điểm. Nếu nguồn có primary key riêng, hãy kiểm tra cả khóa đó và xác định vì sao cùng một thiết bị/thời điểm lại có nhiều dòng: dữ liệu đến từ nhiều cảm biến con, nhiều phép đo trong cùng chu kỳ, hay nguồn đang gửi lại bản ghi đã xử lý.

Đừng xóa duplicate chỉ vì hai dòng có cùng timestamp. Hai sự kiện thật có thể xảy ra trong cùng một mili giây. Cần xác định khóa nghiệp vụ thực sự trước khi quyết định gộp, giữ riêng hoặc đưa ID vào tag set.

Timestamp cần được kiểm tra theo cả đơn vị và múi giờ. Giá trị epoch `1760000000` là giây, `1760000000000` là mili giây, còn `1760000000000000000` là nano giây. Nhầm đơn vị làm thời gian nhảy xa hàng nghìn hoặc hàng triệu lần. Line Protocol mặc định dùng nanosecond; nếu gửi giây, mili giây hoặc micro giây, phải khai báo precision tương ứng trên write API hoặc chuyển đổi đúng sang ns trước khi ghi. InfluxDB biểu diễn timestamp ns bằng số nguyên 64-bit, trong khoảng `1677-09-21T00:12:43.145224194Z` đến `2262-04-11T23:47:16.854775806Z`. Chuẩn hóa thời gian về UTC và giữ event time gốc khi nó khác thời điểm ingest.

## 3. Ánh xạ kiểu dữ liệu sang InfluxDB

Line Protocol là định dạng ghi của InfluxDB 1.x, 2.x và 3.x, nhưng tập kiểu dữ liệu và quy tắc kiểm tra có khác biệt theo thế hệ. Bảng dưới đây là hướng dẫn lập mapping; phải kiểm tra phiên bản cụ thể của server và client trước khi nạp toàn bộ.

### 3.1. Kiểu số

| Kiểu ở nguồn | InfluxDB 1.x/2.x (TSM) | InfluxDB 3 Core/Enterprise | Quyết định trước migration |
|---|---|---|---|
| Số nguyên có dấu | Integer 64-bit, Line Protocol dùng hậu tố `i` | Integer 64-bit, hậu tố `i` | Kiểm tra min/max nằm trong miền signed 64-bit |
| Số nguyên không dấu | Các bản TSM hỗ trợ unsigned integer qua hậu tố `u`; xác nhận compatibility của phiên bản và client | Unsigned integer 64-bit, hậu tố `u` | Không ép về signed nếu nguồn có thể vượt `2^63 - 1` |
| Decimal / số thực | Numeric mặc định không có hậu tố được diễn giải là float 64-bit | Float mặc định là IEEE-754 64-bit | Kiểm tra độ chính xác; cân nhắc lưu đơn vị nhỏ nhất dưới dạng integer |
| Boolean | `true`/`false` không đặt trong dấu nháy | `true`/`false` không đặt trong dấu nháy | Không ghi `"true"` nếu muốn boolean; chuỗi có dấu nháy là string |
| String | Field string đặt trong dấu nháy kép | Field string đặt trong dấu nháy kép | Giới hạn độ dài và chuẩn hóa encoding |
| UUID / mã định danh | Thường biểu diễn thành string; tag hay field tùy vai trò | Không có kiểu UUID riêng trong SQL; biểu diễn string | Không tự biến ID thành số nếu cần giữ số 0 đầu hoặc ký tự |
| JSON / cấu trúc lồng | Không có kiểu JSON field riêng trong mô hình Line Protocol cơ bản | Không có kiểu JSON/array SQL tổng quát trong danh sách kiểu được hỗ trợ | Tách thuộc tính cần query thành cột riêng; chỉ giữ JSON string khi cần lưu payload nguyên bản |

Trong Line Protocol, số không có hậu tố thường được hiểu là float. Vì vậy:

```text
sensor_reading temperature_c=21.75,battery_mv=3610i,alarm=false 1760000000123456789
sensor_reading temperature_c=21.75,battery_mv=3610,alarm="false" 1760000000123456789
```

Dòng đầu ghi `battery_mv` là integer và `alarm` là boolean. Dòng sau ghi `battery_mv` thành float và `alarm` thành string. Hai cách ghi không tương đương, dù giá trị nhìn qua có vẻ giống nhau.

### 3.2. Decimal và độ chính xác

InfluxDB 3 SQL có `BIGINT`, `BIGINT UNSIGNED`, `FLOAT`, `DOUBLE` và các kiểu chuỗi, nhưng không cung cấp kiểu SQL `DECIMAL` tổng quát như nhiều hệ quản trị quan hệ. Nếu dữ liệu có yêu cầu chính xác thập phân, chẳng hạn giá trị tiền hoặc năng lượng tích lũy:

1. Nếu scale cố định, lưu đơn vị nhỏ nhất dưới dạng integer. Ví dụ `12.34` đơn vị tiền có thể lưu `1234` cent và ghi rõ quy tắc scale trong hợp đồng dữ liệu.
2. Nếu chấp nhận sai số số thực, dùng float và đặt ngưỡng sai số khi đối soát.
3. Nếu phải giữ biểu diễn thập phân chính xác nhưng không cần tính toán trực tiếp trong InfluxDB, có thể giữ chuỗi gốc ở field string; cần chấp nhận việc query số học sẽ phức tạp hơn.

Không chuyển mọi decimal sang float chỉ vì Line Protocol chấp nhận số thực. Kiểm tra số chữ số có nghĩa và sai số sau khi chuyển đổi bằng các giá trị biên của nguồn.

### 3.3. Kiểu trường thay đổi theo thời gian

Ở InfluxDB 1.x/2.x, kiểu của một field không thể khác nhau trong cùng một shard. Kiểu khác có thể xuất hiện ở shard khác, nhưng truy vấn qua nhiều shard có thể cần cast và kết quả hợp nhất kiểu không còn trực quan. Ví dụ field `temperature` ban đầu là float nhưng batch sau ghi chuỗi `"sensor offline"` sẽ gây type conflict nếu cùng shard.

InfluxDB 2.x không cho đổi kiểu field đã lưu trên đĩa bằng một thao tác sửa schema đơn giản. Cách an toàn thường là tạo field mới với tên có nghĩa, chuyển đổi dữ liệu có kiểm soát sang bucket mới hoặc thực hiện pipeline chuyển đổi riêng rồi đối soát.

Với InfluxDB 3, hãy giữ một kiểu ổn định cho mỗi cột và kiểm tra type của batch thử trước khi import lịch sử. InfluxDB 3 Enterprise 3.12 có thể dùng explicit schema mode để khai báo trước tên cột và kiểu field; khi đó write sai kiểu sẽ bị từ chối. Schema mode này chỉ có ở Enterprise, không có ở Core.

## 4. Xác định point identity và primary key

Đây là quyết định có ảnh hưởng trực tiếp tới việc dữ liệu có bị gộp hoặc ghi đè khi migration hay không.

### 4.1. InfluxDB 1.x/2.x: measurement + tag set + timestamp

Trong TSM, một point được nhận diện bởi measurement, tag set và timestamp. Field key là các giá trị nằm trong point; chúng không làm cho hai point có cùng measurement, tag set và timestamp trở thành hai point độc lập.

Khi ghi lại cùng identity nhưng có field set khác, InfluxDB hợp nhất field set cũ và mới. Với field trùng tên, hành vi tài liệu hóa của InfluxDB 2.x là giá trị ghi mới thắng.

Ví dụ:

```text
device_status,device_id=TH-014 state="running",temperature_c=24.1 1760000000000000000
device_status,device_id=TH-014 state="stopped" 1760000000000000000
```

Sau write thứ hai, đây không phải hai sự kiện độc lập. Chúng cùng measurement, tag set và timestamp; field `state` bị cập nhật theo quy tắc duplicate point, còn field `temperature_c` vẫn nằm trong field set đã hợp nhất.

### 4.2. InfluxDB 3: timestamp + tag set là primary key của row

Trong InfluxDB 3 Core, primary key của một row là timestamp kết hợp với tag set của point. Table name xác định bảng chứa row. Tag có giá trị null không tham gia tag set của primary key. Field không thuộc primary key, do đó thêm `event_id` thành field không làm hai point có cùng timestamp và tag set trở thành hai row khác nhau.

Có một khác biệt quan trọng khi duplicate write: InfluxDB 3 Core hợp nhất field set cho các point trùng identity, nhưng nếu hai write đặt giá trị khác nhau cho cùng field thì kết quả giữ lại không được bảo đảm. Không dựa vào thứ tự request hoặc thời gian chờ ngắn để ép giá trị mới thắng. Khi nhiều duplicate được flush cùng nhau, một trong các giá trị có thể được lưu.

Vì vậy, **không dùng duplicate overwrite làm cơ chế upsert hoặc lưu trạng thái mới nhất trong InfluxDB 3**. Với dữ liệu trạng thái thay đổi theo thời gian, hãy ghi mỗi lần thay đổi thành một point append-only có timestamp duy nhất theo thời gian sự kiện, rồi query bản ghi mới nhất.

### 4.3. Ánh xạ khóa chính từ cơ sở dữ liệu quan hệ

Không sao chép máy móc toàn bộ primary key của bảng quan hệ thành tag. Hãy phân loại từng thành phần:

| Thành phần khóa nguồn | Cách cân nhắc trong InfluxDB |
|---|---|
| `device_id` xác định cảm biến và được lọc thường xuyên | Thường là tag vì là metadata nhận diện thiết bị |
| `site_id`, `region`, `service` | Tag nếu là chiều lọc/group phổ biến và có tập giá trị được kiểm soát |
| `event_id` duy nhất cho mỗi bản ghi | Field nếu chỉ cần truy vết; tag nếu bắt buộc tham gia identity của point |
| `observed_at` | Timestamp của point nếu đó là thời điểm sự kiện/quan sát |
| `ingested_at` | Field riêng nếu cần so sánh độ trễ ingest với event time |
| Số đo, trạng thái, payload | Field; chúng là dữ liệu quan sát chứ không phải chiều nhận diện |

Nếu hai sự kiện của cùng thiết bị có thể có cùng timestamp và cùng tag set nhưng vẫn phải giữ riêng, cần quyết định trước cách tạo identity:

- Nếu độ phân giải timestamp nguồn đủ để mỗi sự kiện có thời điểm duy nhất, dùng event time đó làm timestamp.
- Nếu các sự kiện có thể trùng thời điểm nhưng phải phân biệt, cân nhắc thêm ID vào tag set. Điều này làm ID tham gia primary key nhưng có thể tăng cardinality rất lớn ở TSM 1.x/2.x.
- Nếu ID duy nhất không cần dùng để lọc hoặc phân biệt point trong InfluxDB, giữ nó ở field và chấp nhận rằng field không làm thay đổi point identity.
- Nếu workload thực chất là một sổ sự kiện cần bảo toàn từng row theo khóa quan hệ, hãy đánh giá xem phần dữ liệu đó có phù hợp với time-series identity hay nên tiếp tục nằm ở hệ thống lưu trữ sự kiện/quan hệ chuyên dụng.

Không tự ý cộng thêm nano giây vào timestamp chỉ để làm khóa duy nhất. Việc này thay đổi thời gian sự kiện. Nếu cần sequence phụ, lưu sequence như field hoặc thiết kế tag/identity theo yêu cầu nghiệp vụ, đồng thời giữ nguyên event time gốc.

## 5. Thiết kế schema đích trước lần ghi đầu

### 5.1. Ánh xạ database, bucket, measurement và table

| Thế hệ | Container dữ liệu | Đơn vị mô tả cấu trúc điểm |
|---|---|---|
| InfluxDB 1.x | Database + retention policy | Measurement |
| InfluxDB 2.x / Cloud TSM | Bucket | Measurement |
| InfluxDB 3 Core/Enterprise | Database | Table |

Khi chuyển từ v2 sang v3, bucket tương đương database trong InfluxDB 3 Core và measurement tương đương table. Đừng coi đây là đổi tên duy nhất: v3 có schema cột và primary key row dựa trên timestamp cùng tag set. Cần đánh giá lại các bảng nguồn có cấu trúc không đồng nhất.

### 5.2. Chọn tag hay field theo mục đích sử dụng

**Tag** phù hợp với metadata mô tả nguồn hoặc ngữ cảnh và thường được dùng để lọc/group: `host`, `device_id`, `region`, `service`, `sensor_model`.

**Field** phù hợp với giá trị đo hoặc thuộc tính biến thiên: `temperature_c`, `pressure_kpa`, `battery_mv`, `is_alarm`, `message`, `event_id`.

Một thuộc tính không tự động là tag chỉ vì nó nằm trong primary key của hệ thống nguồn. Hãy xét đồng thời ba yếu tố:

1. Nó có phân biệt các nguồn dữ liệu hoặc chiều phân tích thường dùng không?
2. Số giá trị phân biệt có tăng không giới hạn theo mỗi bản ghi không?
3. Nó có cần tham gia point identity để ngăn các bản ghi trùng timestamp/tag set bị hợp nhất không?

Ví dụ `request_id`, `trace_id`, UUID, email, hash ngẫu nhiên và command line thường có độ biến thiên rất cao. Trên TSM, đưa chúng thành tag có thể tạo lượng series lớn và tiêu tốn index memory. Trên v3, cardinality tag không có cùng kiểu phạt bộ nhớ như TSM, nhưng mỗi tag vẫn là một cột trong schema và tham gia primary key; quá nhiều tag làm khóa phức tạp và có thể giảm hiệu quả sort/query.

### 5.3. Giữ schema đồng nhất và tránh cột trùng tên

Các point trong một measurement/table nên có cùng tập tag key và field key theo một hợp đồng rõ ràng. Nếu nguồn A gửi `source`, `code`, `price` còn nguồn B gửi `src`, `currency`, `cost`, `volume`, việc ghi chung một table sẽ tạo nhiều cột null và schema thưa.

Khi hai loại sự kiện có bộ thuộc tính khác nhau rõ rệt, cân nhắc tách thành table riêng. Không dùng tên tag và field trùng nhau trong cùng table của InfluxDB 3; tag và field là các cột duy nhất, trùng tên sẽ gây column conflict.

Giữ mỗi thuộc tính thành một key riêng. Tránh nhúng nhiều thuộc tính vào measurement hoặc một tag như `sensor=plant-a.model-m2.id-TH014`; cách đó buộc query dùng regex và khó thay đổi schema. Dùng các tag độc lập như `site`, `model`, `device_id`.

### 5.4. Đặc điểm schema riêng của InfluxDB 3

Trong InfluxDB 3 Core, lần ghi đầu tiên quyết định thứ tự cột vật lý của table. Các cột xuất hiện sớm hơn thường có lợi thế khi filter/truy vấn. Vì vậy, trước khi gửi batch đầu tiên:

1. Xem các truy vấn phổ biến sẽ lọc theo tag nào.
2. Sắp xếp tag được lọc nhiều nhất trước, tiếp theo là các tag ít được truy vấn hơn.
3. Ghi một batch schema mẫu có đầy đủ tag/field dự kiến, không để một batch thử nhỏ tạo ra thứ tự cột ngoài ý muốn.
4. Giữ số cột hợp lý; schema quá rộng làm tăng chi phí ingest, sort và query.

Không thêm tag/field cùng tên với cột đã có. Các tag được thêm sau lần ghi đầu sẽ nằm sau trong thứ tự cột; thứ tự cột đã hình thành không thể đổi bằng cách sắp xếp lại dòng Line Protocol ở batch sau.

### 5.5. Explicit schema mode trong InfluxDB 3 Enterprise 3.12

Từ InfluxDB 3 Enterprise 3.12, có thể tạo database với `schema_mode = explicit`. Ở chế độ này, table và column phải được khai báo trước; write chứa table hoặc column chưa khai báo sẽ bị từ chối. Đây là cách kiểm soát schema drift hữu ích khi chuẩn bị một migration có hợp đồng dữ liệu cố định.

```bash
influxdb3 create database \
  --schema-mode explicit \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  migration_target

influxdb3 create table \
  --database migration_target \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --tags site,device_id \
  --fields temperature_c:float64,battery_mv:int64,alarm:bool \
  sensor_reading
```

Các lệnh minh họa cách khai báo database, table, tag và field. Thay tên, kiểu cột và token theo schema đã được duyệt; kiểm tra cú pháp với CLI đúng phiên bản triển khai trước khi chạy trên môi trường thật. Hãy khai báo ít nhất một field khi tạo table; ở Enterprise 3.12 với upgraded storage engine, table chỉ có tag mà không có field có thể không query được.

Các giới hạn cần biết:

- Explicit schema mode chỉ có trong InfluxDB 3 Enterprise; Core từ chối yêu cầu tạo database ở chế độ này.
- Chế độ schema được cố định lúc tạo database; không thể chuyển database implicit thành explicit hoặc ngược lại.
- Schema evolution là add-only: có thể thêm cột nhưng không thể xóa, đổi tên hoặc đổi kiểu cột đã khai báo.
- Nếu thêm cột trên một node cluster, node khác cần đồng bộ catalog trước khi chấp nhận write tới cột mới.

Explicit schema kiểm soát table, column và kiểu khai báo; nó không thay thế kiểm tra quy tắc nghiệp vụ như miền giá trị, đơn vị đo, scale decimal hay ý nghĩa null. Vì vậy, hãy hoàn thiện mapping và danh sách cột trước khi tạo database explicit. Nếu dự kiến còn phải đổi kiểu hoặc đổi tên thường xuyên, hãy xử lý trong staging database hoặc tạo database đích mới thay vì kỳ vọng có thể sửa schema tại chỗ.

## 6. Ước lượng cardinality theo phiên bản

Cardinality không phải số lượng point. Một thiết bị có thể ghi hàng triệu point nhưng chỉ tạo một series nếu measurement và tag set không đổi. Ngược lại, mỗi lần thêm một tag value mới có thể tạo thêm tổ hợp series.

### 6.1. InfluxDB 1.x/2.x: tag index và high cardinality

Ở TSM, measurement và tag được index để tăng tốc truy vấn. Series cardinality của InfluxDB 2.x là số tổ hợp measurement và tag set khác nhau được lưu/index. Tag chứa giá trị thay đổi liên tục như UUID, request ID, hash hoặc chuỗi ngẫu nhiên có thể làm số tổ hợp tăng rất nhanh, kéo theo bộ nhớ index và áp lực vận hành.

Ước lượng ban đầu theo từng measurement:

```text
series_estimate ≈ số tổ hợp tag set thực tế
upper_bound ≈ distinct(tag_1) × distinct(tag_2) × ... × distinct(tag_n)
```

Tích các distinct count chỉ là upper bound. Các tag phụ thuộc nhau có thể không tạo ra mọi tổ hợp. Ví dụ `region` phụ thuộc vào `site`, vì mỗi site chỉ thuộc một region; hãy dùng dữ liệu thực để đếm distinct tag set thay vì chỉ nhân số lượng danh nghĩa.

Ví dụ một measurement có:

- `region`: 5 giá trị.
- `site`: 80 giá trị, mỗi site thuộc một region.
- `device_id`: 12.000 giá trị.
- `firmware`: 6 giá trị.

Upper bound ngây thơ là `5 × 80 × 12.000 × 6 = 28.800.000` tổ hợp. Con số thực có thể thấp hơn do quan hệ phụ thuộc hoặc thiết bị không xuất hiện ở mọi firmware/site. Dù vậy, đây là tín hiệu để đo cardinality thực tế trước khi import.

Để giảm cardinality TSM:

- Không đưa timestamp, request ID, trace ID, UUID ngẫu nhiên hoặc giá trị mỗi row thành tag nếu không cần lọc/index theo chúng.
- Đưa số đo, counter, payload biến thiên và giá trị duy nhất vào field.
- Dùng tag cho các chiều dùng để filter/group thường xuyên và có tập giá trị hợp lý.
- Không tạo measurement hoặc key mới theo từng giá trị dữ liệu; giữ tên measurement/key ổn định.
- Dùng lệnh/API cardinality của đúng phiên bản để xác nhận ước lượng trên dữ liệu thực.

### 6.2. InfluxDB 3: cardinality không còn cùng giới hạn của TSM

InfluxDB 3 Core dùng storage engine hỗ trợ tag value và series cardinality rất lớn; cardinality của tag không gây cùng kiểu suy giảm hiệu năng tổng thể như index memory của các phiên bản trước. Vì thế không nên áp dụng nguyên xi mọi ngưỡng high-cardinality của TSM cho v3.

Điều đó không có nghĩa là nên đưa mọi cột thành tag. Trong v3, tag set tham gia primary key của row. Quá nhiều tag làm primary key phức tạp, có thể ảnh hưởng sorting; quá nhiều tag và field tạo wide schema, tăng tài nguyên ingest/persist và làm query phải xử lý nhiều cột. Bảng vẫn có giới hạn số cột theo cấu hình.

Hãy phân biệt hai chỉ số:

| Khái niệm | TSM 1.x/2.x | InfluxDB 3 |
|---|---|---|
| Nhiều giá trị tag | Có thể làm tăng index memory và gây high-cardinality pressure | Không có cùng kiểu phạt cardinality lên overall performance |
| Nhiều tag key trong một table | Làm tăng số tổ hợp tag set và số series | Làm primary key phức tạp hơn |
| Nhiều field/tag column | Tăng số series/metadata và độ phức tạp schema | Tạo wide schema, tăng chi phí persist/query và có thể chạm column limit |
| ID duy nhất theo từng row | Tag thường rất đắt về cardinality | Không bị phạt cùng cách, nhưng vẫn là cột/key; chỉ dùng nếu cần cho identity hoặc query |

Mục tiêu migration không phải làm cardinality bằng 0 hay đưa mọi giá trị phân biệt thành field. Mục tiêu là schema biểu diễn đúng identity, hỗ trợ truy vấn thực tế và phù hợp với storage engine đích.

## 7. Ví dụ mapping trước khi nạp dữ liệu cảm biến

Giả sử nguồn quan hệ có bảng `sensor_readings`:

| Cột nguồn | Kiểu nguồn | Ý nghĩa |
|---|---|---|
| `row_id` | BIGINT | ID kỹ thuật của bản ghi nguồn |
| `device_id` | VARCHAR | Mã cảm biến |
| `site_code` | VARCHAR | Vị trí lắp đặt |
| `firmware_version` | VARCHAR | Phiên bản firmware |
| `observed_at` | TIMESTAMP | Thời điểm cảm biến lấy mẫu |
| `temperature` | DECIMAL(8,3) | Nhiệt độ Celsius |
| `battery_mv` | INTEGER | Điện áp pin mV |
| `alarm` | BOOLEAN | Cờ cảnh báo |
| `payload` | JSON | Payload gốc từ thiết bị |

Một mapping khả thi nếu hệ thống có một mẫu trên mỗi thiết bị tại mỗi timestamp:

| Thuộc tính đích | Loại | Lý do |
|---|---|---|
| Table `sensor_reading` | Table/measurement | Một cấu trúc phép đo ổn định |
| `site`, `device_id` | Tag | Chiều nhận diện và lọc phổ biến |
| `firmware` | Tag hoặc field | Tag nếu thường dùng để phân nhóm và số phiên bản được kiểm soát; field nếu chỉ cần truy vết |
| `temperature_c` | Float field | Giá trị đo thập phân, chấp nhận sai số float đã kiểm tra |
| `battery_mv` | Integer field | Số nguyên có đơn vị rõ |
| `alarm` | Boolean field | Trạng thái đúng/sai |
| `row_id` | Field integer hoặc bỏ | ID kỹ thuật không cần làm tag nếu không tham gia identity |
| `payload_json` | String field hoặc lưu riêng | Chỉ giữ trong InfluxDB nếu cần tra cứu payload; nên tách thuộc tính thường query thành field riêng |
| `observed_at` | Timestamp | Event time của phép đo |

Ví dụ Line Protocol:

```text
sensor_reading,site=plant-a,device_id=TH-014,firmware=2.4.1 temperature_c=23.125,battery_mv=3610i,alarm=false,row_id=987654321i 1760000000123456789
```

Ví dụ này giả định `device_id + timestamp` xác định duy nhất một phép đo. Nếu có nhiều phép đo độc lập cùng thiết bị và cùng timestamp, mapping phải được xem lại trước khi dùng. `row_id` là field nên không tham gia point identity; muốn phân biệt point trong trường hợp timestamp/tag set trùng nhau thì phải giải quyết identity bằng timestamp hoặc tag theo đánh giá ở mục 4.

Nếu `temperature` cần giữ chính xác tuyệt đối ba chữ số thập phân, có thể chuyển thành `temperature_milli_c=23125i` thay vì float; tài liệu schema phải ghi rõ scale `1/1000 °C`. Không để một batch ghi `temperature_c=23.125` còn batch khác ghi `temperature_c="23.125"` hoặc ghi integer không chủ đích.

## 8. Quy trình kiểm chứng trước bulk load

### Bước 1 — Chốt data contract

Lập bảng mapping cho từng measurement/table: tên đích, tag keys, field keys, kiểu field, đơn vị, timestamp precision, khóa nhận diện và cách xử lý null. Ghi rõ những trường không được tự động thêm vào schema.

### Bước 2 — Đo cardinality và kiểm tra duplicate

Đếm distinct cho từng tag candidate, tổ hợp tag set thực tế và số point trùng theo timestamp cùng khóa nghiệp vụ. Chạy kiểm tra theo từng measurement/table thay vì chỉ nhìn tổng số row của toàn nguồn.

### Bước 3 — Chuẩn hóa dữ liệu trong staging

- Chuẩn hóa timezone UTC và đơn vị timestamp.
- Chuyển số sang kiểu đích, kiểm tra overflow và scale.
- Chuẩn hóa boolean và string encoding.
- Tách các loại sự kiện có cấu trúc khác nhau.
- Giải quyết duplicate theo quy tắc nghiệp vụ; không để engine tự quyết định bản ghi nào là đúng.
- Ghi lại số dòng bị loại, chuyển kiểu, thiếu dữ liệu hoặc không hợp lệ.

### Bước 4 — Ghi batch nhỏ vào database/bucket thử

Nạp một lát dữ liệu đại diện gồm giá trị bình thường, min/max, null, dữ liệu lịch sử, nhiều tag combination và trường hợp duplicate. Kiểm tra response của write API và log partial/rejected writes. Với InfluxDB 3 Enterprise explicit schema, xác nhận tất cả table/column đã được khai báo và kiểu write khớp kiểu đã định nghĩa.

### Bước 5 — Đối soát sau write

Đối chiếu tối thiểu:

- Tổng số row/point được kỳ vọng theo từng khoảng thời gian.
- Min/max timestamp và độ phân giải thời gian.
- Min/max, sum, count và một số percentile của các field số quan trọng.
- Tỷ lệ null/field thiếu và phân bố giá trị boolean/string.
- Số lượng thiết bị/site/region và cardinality thực tế.
- Những point có cùng identity; xác nhận không có sự kiện độc lập bị gộp.
- Các truy vấn nghiệp vụ phổ biến có thể filter theo tag và trả kết quả đúng.

Đừng chỉ so sánh tổng row count. Hai tập dữ liệu có cùng số dòng vẫn có thể khác thời gian, kiểu, đơn vị hoặc point identity.

### Bước 6 — Quyết định cho phép nạp toàn bộ

Chỉ bắt đầu bulk load khi:

- Không còn type conflict chưa được giải thích.
- Timestamp đã xác nhận đơn vị, timezone và precision.
- Khóa point đích bảo toàn các bản ghi cần giữ riêng.
- Cardinality TSM nằm trong ngân sách bộ nhớ/index đã kiểm chứng; schema v3 không quá rộng hoặc quá nhiều tag không cần thiết.
- Không có tag key/field key trùng tên hoặc schema drift ngoài dự kiến.
- Batch thử đã được query và đối soát với nguồn.
- Có quy tắc retry/idempotency phù hợp với hành vi duplicate của đúng phiên bản đích.

## 9. Các lỗi preflight thường gặp

| Lỗi | Biểu hiện | Cách ngăn chặn |
|---|---|---|
| Số nguyên bị hiểu thành float | `count=10` thay vì `count=10i` | Xác định kiểu và hậu tố Line Protocol trước khi export |
| Chuỗi `"true"` bị hiểu là string | Query boolean không lọc đúng | Ghi boolean không có dấu nháy |
| Decimal mất chính xác | Giá trị tiền/năng lượng sai ở chữ số cuối | Dùng scaled integer hoặc quy tắc sai số được duyệt |
| Millisecond bị coi là nanosecond | Dữ liệu nằm sai mốc thời gian | Khai báo precision trên write API và kiểm tra min/max timestamp |
| ID duy nhất bị đưa thành tag trên TSM | Series cardinality và memory tăng đột biến | Đưa ID vào field nếu không cần nó làm identity/filter |
| ID chỉ là field trong khi timestamp/tag set trùng | Các sự kiện độc lập bị gộp | Thiết kế lại point identity; field không phải primary key |
| Ghi đè cùng primary key ở InfluxDB 3 | Giá trị cũ/mới không xác định | Dùng append-only và timestamp sự kiện duy nhất |
| Nhiều schema khác nhau ghi chung một table | Table có nhiều cột null | Tách table theo cấu trúc dữ liệu |
| Thêm tag tùy tiện sau lần write đầu ở v3 | Thứ tự cột không tối ưu cho query | Chốt query priority và tag order trước lần ghi đầu |
| Đổi kiểu field sau khi đã nạp | Write bị reject hoặc cần pipeline chuyển đổi | Chốt type contract, tạo field/table/database mới khi cần đổi kiểu |

## 10. Checklist đánh giá trước khi nạp

- [ ] Đã xác nhận phiên bản và storage engine của nguồn/đích.
- [ ] Đã lập inventory measurement/table và khoảng thời gian dữ liệu.
- [ ] Đã thống kê kiểu thực tế, min/max, null và giá trị bất thường của từng field.
- [ ] Đã kiểm tra signed/unsigned, decimal scale và giới hạn 64-bit.
- [ ] Đã xác định timestamp nguồn, UTC, precision và cột event time.
- [ ] Đã kiểm tra timestamp ngoài miền 64-bit nanosecond của InfluxDB.
- [ ] Đã phân biệt khóa kỹ thuật, khóa nghiệp vụ, tag set và timestamp.
- [ ] Đã kiểm tra duplicate theo identity dự kiến ở đích.
- [ ] Đã quyết định tag/field theo query pattern và mức biến thiên của dữ liệu.
- [ ] Đã ước lượng cardinality riêng cho từng measurement/table trên TSM.
- [ ] Đã đánh giá số tag key, số cột và primary key complexity trên InfluxDB 3.
- [ ] Đã giữ schema đồng nhất và tránh tag/field trùng tên.
- [ ] Đã sắp xếp tag theo query priority trước lần ghi đầu tiên vào table v3.
- [ ] Nếu dùng Enterprise 3.12 explicit schema, đã khai báo table/column và chấp nhận giới hạn add-only.
- [ ] Đã nạp batch thử, kiểm tra lỗi write và đối soát kết quả với nguồn.
- [ ] Đã xác định retry/idempotency và cách xử lý duplicate theo phiên bản đích.

## 11. Ghi nhớ

- InfluxDB TSM 1.x/2.x và InfluxDB 3 có khác biệt quan trọng về cardinality, schema và duplicate point; không áp dụng một quy tắc duy nhất cho mọi thế hệ.
- Field là dữ liệu đo; tag là metadata tham gia index hoặc primary key. ID nguồn chỉ nên là tag khi cần lọc hoặc phân biệt point.
- Timestamp là một phần của point identity. Sai đơn vị hoặc precision có thể làm dữ liệu sai lệch hoặc tạo duplicate.
- InfluxDB 1.x/2.x không cho field đổi kiểu tùy ý trong cùng shard; InfluxDB 3 cũng cần một schema cột ổn định và explicit schema mode của Enterprise 3.12 có thể khóa hợp đồng dữ liệu trước write.
- Trong InfluxDB 3, cùng table + timestamp + tag set là cùng primary key. Duplicate overwrite không xác định; dùng append-only cho lịch sử trạng thái.
- InfluxDB 3 chịu cardinality tag lớn tốt hơn TSM, nhưng schema quá rộng và primary key có quá nhiều tag vẫn ảnh hưởng hiệu năng.
- Migration chỉ sẵn sàng khi kiểu, identity, timestamp, schema và cardinality đều đã được kiểm tra trên batch đại diện.

## 12. Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/) — point, measurement, tag set và field set.
2. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — kiểu dữ liệu, precision và field type discrepancy.
3. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/) — giới hạn đổi kiểu field trong TSM.
4. [InfluxDB OSS 2 — Schema design](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/) — chọn tag/field và thiết kế schema giảm cardinality.
5. [InfluxDB OSS 2 — Frequently asked questions](https://docs.influxdata.com/influxdb/v2/reference/faq/) — field type discrepancy giữa shard, duplicate point và timestamp precision.
6. [InfluxDB OSS 2 — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/) — nguyên nhân và đo high cardinality.
7. [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) — database/table, primary key, tag/field, column order, wide và sparse schema.
8. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) — kiểu dữ liệu, timestamp, duplicate point và append-only patterns.
9. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — kiểu SQL/Arrow được hỗ trợ và kiểu chưa hỗ trợ.
10. [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/) — explicit schema mode, khai báo cột, giới hạn add-only và điều kiện phiên bản.
11. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — thay đổi schema, bulk import và tương thích catalog theo phiên bản.
