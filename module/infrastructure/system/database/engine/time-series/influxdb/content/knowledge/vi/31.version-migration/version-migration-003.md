# Chuyển truy vấn InfluxQL hoặc cấu hình DBRP khi chuyển sang 2.x

Khi nâng cấp từ InfluxDB 1.x lên InfluxDB OSS 2.x, một phần công việc quan trọng là giữ cho ứng dụng, dashboard và pipeline đang dùng InfluxQL tiếp tục truy cập đúng dữ liệu. Có hai hướng chính:

- Giữ InfluxQL trong giai đoạn tương thích: dùng InfluxDB 1.x compatibility API và ánh xạ từng cặp database/retention policy (DBRP) sang bucket.
- Chuyển truy vấn sang Flux: dùng mô hình truy vấn gốc của InfluxDB 2.x, đặc biệt khi truy vấn cần xử lý dữ liệu phức tạp hoặc sử dụng tính năng mà InfluxQL compatibility API không hỗ trợ.

Hai hướng có thể cùng tồn tại trong một hệ thống. Chẳng hạn, dashboard cũ tiếp tục dùng InfluxQL trong lúc dịch vụ phân tích mới dùng Flux. Điều cần kiểm soát là mỗi truy vấn phải trỏ đến đúng bucket, có quyền đọc phù hợp và trả về kết quả tương đương về mặt thời gian, nhóm chuỗi và giá trị.

## 1. Vì sao phải xử lý DBRP và truy vấn khi nâng cấp?

Trong InfluxDB 1.x, dữ liệu được tổ chức theo database và retention policy. Một database có thể có nhiều retention policy; mỗi policy xác định thời gian lưu dữ liệu và có thể được đặt làm policy mặc định. Một truy vấn thường tham chiếu measurement trong database và policy, trực tiếp hoặc thông qua policy mặc định.

Trong InfluxDB 2.x, đơn vị lưu trữ là bucket và bucket thuộc về một organization. Thời gian lưu dữ liệu được cấu hình trên bucket. InfluxQL vẫn sử dụng cách gọi database/retention policy của thế hệ 1.x, vì vậy lớp tương thích cần biết cặp DBRP cũ tương ứng với bucket nào.

| InfluxDB 1.x | InfluxDB 2.x | Ý nghĩa khi chuyển đổi |
|---|---|---|
| Database | Không còn là đơn vị lưu trữ độc lập | Tên database cũ được giữ trong DBRP mapping để tương thích |
| Retention policy | Retention period của bucket | Tên RP cũ là một phần của mapping; thời hạn lưu thật nằm trên bucket |
| Database + retention policy | DBRP mapping | Ánh xạ một cặp tên cũ tới một bucket |
| User/password và quyền theo database | Organization, API token và quyền trên bucket | Phải thiết lập thông tin xác thực và quyền đọc/ghi tương ứng |
| InfluxQL | InfluxQL compatibility API hoặc Flux | Chọn giữ truy vấn cũ hay viết lại theo mô hình 2.x |

DBRP mapping là lớp định tuyến tương thích. Nó không tạo bucket, không sao chép dữ liệu, không tự chuyển đổi câu truy vấn và cũng không cấp quyền truy cập. Bucket đích phải tồn tại, có dữ liệu cần truy vấn và token phải có quyền phù hợp.

**Không đồng nhất tên retention policy với thời hạn lưu dữ liệu.** Ví dụ, mapping có tên RP là **autogen** không làm bucket tự động lưu vô hạn. Nếu dữ liệu cần lưu 30 ngày, hãy cấu hình retention period 30 ngày trên bucket. Tên **autogen** chỉ giúp truy vấn InfluxQL cũ tìm được bucket thông qua DBRP.

## 2. Chọn giữ InfluxQL hay chuyển sang Flux

| Tiêu chí | Giữ InfluxQL qua compatibility API | Chuyển sang Flux |
|---|---|---|
| Dashboard và ứng dụng hiện hữu | Phù hợp khi câu truy vấn nằm trong tập lệnh được hỗ trợ | Cần cập nhật truy vấn và thường phải cập nhật cấu hình datasource/client |
| Công sức ban đầu | Thường thấp hơn nếu DBRP và quyền đã được chuẩn bị | Cao hơn vì phải chuyển đổi, kiểm tra lại kết quả |
| Khả năng xử lý | Bị giới hạn bởi tập InfluxQL mà compatibility API hỗ trợ | Có pipeline để lọc, nhóm, biến đổi, tổng hợp và ghi dữ liệu |
| Truy vấn ghi kết quả | **SELECT INTO** không được hỗ trợ trong InfluxQL compatibility API | Có thể dùng **to()** trong pipeline phù hợp; tác vụ định kỳ thường được triển khai bằng task |
| Mục tiêu dài hạn | Cầu nối để duy trì tương thích | Phù hợp khi chuẩn hóa ứng dụng theo API và mô hình truy vấn 2.x |

Có thể giữ InfluxQL nếu ứng dụng chủ yếu chạy **SELECT** đọc dữ liệu, dùng các hàm và mệnh đề được hỗ trợ, và cần giảm thay đổi trong lần nâng cấp đầu tiên. Hãy chuyển truy vấn khi chúng phụ thuộc vào **SELECT INTO**, lệnh quản trị database, cú pháp không được hỗ trợ hoặc cần pipeline xử lý mà Flux thể hiện rõ ràng hơn.

Không cần chuyển tất cả truy vấn trong cùng một lần. Có thể phân loại theo ứng dụng hoặc dashboard, giữ những truy vấn ổn định qua DBRP và chuyển từng nhóm truy vấn có yêu cầu mới. Dù chọn hướng nào, cần kiểm thử trên đúng phiên bản InfluxDB 2.x sẽ triển khai; tập lệnh hỗ trợ và hành vi tương thích có thể khác giữa các phiên bản nhỏ.

## 3. DBRP mapping hoạt động như thế nào?

Một DBRP mapping chứa các thông tin chính:

- **database**: tên database mà truy vấn InfluxQL cũ sử dụng.
- **retention policy**: tên RP trong database đó; đây là tên định danh, không phải giá trị thời hạn lưu.
- **bucket ID**: bucket thực tế nhận truy vấn hoặc ghi dữ liệu qua lớp tương thích.
- **default**: cho biết RP này có phải RP mặc định của database hay không.

Ví dụ, database **sensors** của InfluxDB 1.x có hai policy:

| DBRP cũ | Mục đích | Bucket đích đề xuất |
|---|---|---|
| **sensors.autogen** | Dữ liệu cảm biến gần thời gian thực | **sensors-raw-30d**, retention 30 ngày |
| **sensors.downsampled** | Dữ liệu đã tổng hợp để lưu lâu hơn | **sensors-summary-365d**, retention 365 ngày |

Nên tạo bucket riêng cho mỗi cặp DBRP có chính sách lưu trữ khác nhau. Nếu ánh xạ hai RP có thời hạn lưu khác nhau vào cùng một bucket, chúng sẽ dùng chung retention period của bucket và có thể làm thay đổi vòng đời dữ liệu. Tên bucket có thể được đặt theo quy ước của hệ thống; không bắt buộc phải giống tên database hoặc RP cũ.

Một cặp DBRP duy nhất chỉ có thể ánh xạ tới một bucket. Nếu tạo mapping mới cho đúng cặp database và retention policy đã được ánh xạ sang bucket khác, mapping cũ sẽ bị ghi đè. Vì vậy, hãy xuất danh sách mapping hiện tại và kiểm tra bucket ID trước khi thay đổi.

Nếu truy vấn không chỉ định RP, InfluxDB sử dụng RP được đánh dấu mặc định cho database đó. Khi tạo mapping, chỉ đặt **--default** cho policy mà ứng dụng cũ thực sự dùng làm mặc định. Với database có nhiều RP, các mapping còn lại không nên cùng được cấu hình như policy mặc định.

### Tạo và kiểm tra mapping bằng CLI

Trước khi tạo mapping, hãy tạo bucket với retention period phù hợp và lấy bucket ID. Các lệnh dưới đây giả định CLI **influx** đã được cấu hình host, organization và API token hợp lệ.

Ví dụ tạo bucket lưu dữ liệu thô trong 30 ngày:

~~~sh
influx bucket create \
  --name sensors-raw-30d \
  --org my-org \
  --retention 720h
~~~

Sau khi lấy ID của bucket, tạo mapping cho RP mặc định:

~~~sh
influx v1 dbrp create \
  --db sensors \
  --rp autogen \
  --bucket-id BUCKET_ID_RAW \
  --default
~~~

Tạo mapping cho RP tổng hợp:

~~~sh
influx v1 dbrp create \
  --db sensors \
  --rp downsampled \
  --bucket-id BUCKET_ID_SUMMARY
~~~

Thay các giá trị **BUCKET_ID_RAW** và **BUCKET_ID_SUMMARY** bằng ID bucket thực tế. Lặp lại cho mọi cặp DBRP cần tương thích. Sau đó liệt kê mapping:

~~~sh
influx v1 dbrp list
influx v1 dbrp list --db sensors
~~~

Đối chiếu database, RP, bucket ID và cờ mặc định với bảng kiểm kê ban đầu. Đừng chỉ dựa vào tên bucket: hai bucket có tên gần giống nhau vẫn có thể có retention period hoặc nội dung khác nhau.

### Tạo mapping bằng HTTP API

Có thể tạo mapping bằng endpoint **POST /api/v2/dbrps**. Ví dụ:

~~~sh
curl --request POST "http://localhost:8086/api/v2/dbrps" \
  --header "Authorization: Token INFLUX_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "bucketID": "BUCKET_ID_RAW",
    "database": "sensors",
    "retention_policy": "autogen",
    "orgID": "ORG_ID",
    "default": true
  }'
~~~

Liệt kê mapping bằng **GET /api/v2/dbrps?orgID=ORG_ID** và header xác thực tương tự. API token phải có quyền quản lý mapping và tài nguyên liên quan theo cấu hình máy chủ. Khi tự động hóa, hãy kiểm tra phản hồi HTTP và đọc lại mapping sau khi tạo; không xem một lệnh gửi thành công là bằng chứng bucket ID đã được ánh xạ đúng.

### Lưu ý về mapping tự động và phiên bản

Tài liệu InfluxDB OSS 2.10 mô tả virtual DBRP mapping cho bucket chưa có mapping tường minh và việc tự tạo mapping trong một số thao tác như ghi qua **/write** tương thích hoặc nâng cấp từ 1.x. Cách suy ra database/RP từ tên bucket cũng có quy tắc riêng: tên có dấu **/** có thể được tách thành database và RP; tên không có dấu **/** có thể dùng tên bucket làm database và **autogen** làm RP.

Đây là hành vi được tài liệu gắn với 2.10; không nên giả định mọi bản 2.x đều có cùng cơ chế tự động. Với quy trình nâng cấp cần kết quả xác định, hãy tạo mapping tường minh, liệt kê và xác minh chúng trên đúng phiên bản đích. Virtual mapping có tính chất chỉ đọc theo tài liệu 2.10; muốn thay thế bằng mapping riêng thì tạo mapping tường minh.

## 4. Tiếp tục chạy InfluxQL qua /query

InfluxDB 2.x cung cấp endpoint tương thích 1.x **GET /query** để thực thi InfluxQL. Request thường có:

- **db**: database cũ cần truy vấn.
- **rp**: retention policy cần dùng; có thể bỏ qua nếu database đã có RP mặc định đúng.
- **q**: câu InfluxQL đã URL-encode.
- Header **Authorization: Token ...** với API token hợp lệ.

Ví dụ truy vấn nhiệt độ trung bình của cảm biến trong một giờ gần nhất:

~~~sh
curl --get "http://localhost:8086/query" \
  --header "Authorization: Token INFLUX_API_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "rp=autogen" \
  --data-urlencode 'q=SELECT mean("temperature") FROM "environment" WHERE time > now() - 1h'
~~~

Endpoint mặc định trả kết quả JSON; có thể yêu cầu CSV bằng header **Accept: application/csv**. Dùng **--data-urlencode** để tránh lỗi do khoảng trắng, dấu nháy hoặc ký tự đặc biệt trong câu truy vấn.

Khi chuyển một client 1.x, kiểm tra ít nhất host/port, đường dẫn endpoint, database, RP, phương thức xác thực và quyền bucket. API tương thích có thể dùng API token với header **Authorization: Token ...**. Nếu client chỉ hỗ trợ username/password kiểu 1.x, cần tạo 1.x-compatible authorization phù hợp. Username/password dùng để đăng nhập giao diện InfluxDB 2.x không thay thế được thông tin xác thực của compatibility API.

Không nên để token trong URL, log hoặc mã nguồn. Ưu tiên secret store hoặc biến môi trường được quản lý; cấp quyền đọc cho dashboard chỉ cần đọc và quyền ghi cho agent chỉ cần ghi. Nếu một client cũ không hỗ trợ token scheme, kiểm tra khả năng dùng cơ chế xác thực tương thích 1.x và thử trên môi trường kiểm thử trước khi chuyển production.

## 5. Chuyển truy vấn InfluxQL sang Flux

Flux truy vấn bucket thay vì database/RP. Với dữ liệu InfluxDB, kết quả Flux thường có các cột hệ thống:

| Cột | Ý nghĩa |
|---|---|
| **_time** | Timestamp của điểm dữ liệu |
| **_measurement** | Tên measurement |
| **_field** | Tên field đang được trả về |
| **_value** | Giá trị của field |
| Các cột tag | Mỗi tag key trở thành một cột, ví dụ **host**, **site**, **device_id** |

Vì vậy, một field trong InfluxQL thường được biểu diễn bằng cặp **_field** và **_value** trong Flux. Tag vẫn là cột có tên tag. Khác biệt này ảnh hưởng đến cách lọc, nhóm, tổng hợp và định dạng kết quả.

### Ánh xạ các thao tác thường gặp

| InfluxQL | Flux thường dùng | Điểm cần kiểm tra |
|---|---|---|
| **FROM measurement** | **from(bucket: ...)** và lọc **_measurement** | Bucket thay cho DBRP đích |
| **WHERE time ...** | **range(start: ..., stop: ...)** | Chú ý biên thời gian; **range()** bao gồm **start** và loại trừ **stop** |
| **WHERE tag = value** | **filter(fn: (r) => r.tag == value)** | Tên cột là tag key |
| **WHERE field = value** | Lọc **_field** và **_value** | Phải xác định đúng kiểu field |
| **SELECT field** | Lọc **_field** | Giá trị nằm trong **_value** |
| **GROUP BY tag** | **group(columns: [...])** | Group key quyết định các bảng Flux |
| **GROUP BY time(5m)** | **aggregateWindow(every: 5m, fn: ...)** | Kiểm tra căn cửa sổ, offset và cách xử lý khoảng trống |
| **SHOW MEASUREMENTS** | **schema.measurements()** | Truy vấn schema theo bucket và phạm vi thời gian |
| **SHOW TAG KEYS / SHOW FIELD KEYS** | **schema.tagKeys() / schema.fieldKeys()** | Kết quả schema có thể phụ thuộc time range |

Ví dụ InfluxQL lấy nhiệt độ trung bình theo thiết bị, chia cửa sổ năm phút:

~~~sql
SELECT mean("temperature")
FROM "sensors"."autogen"."environment"
WHERE time > now() - 1h
  AND "site" = 'factory-a'
GROUP BY time(5m), "device_id"
~~~

Truy vấn Flux tương ứng trên bucket **sensors-raw-30d**:

~~~flux
from(bucket: "sensors-raw-30d")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature" and
        r.site == "factory-a")
    |> group(columns: ["device_id"])
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
~~~

Đọc pipeline theo thứ tự:

1. **from()** chọn bucket chứa dữ liệu.
2. **range()** giới hạn thời gian trước khi xử lý.
3. **filter()** giới hạn measurement, field và tag.
4. **group()** xác định nhóm dữ liệu theo thiết bị.
5. **aggregateWindow()** tính trung bình cho từng cửa sổ năm phút.

Ví dụ minh họa phép chuyển đổi về ý nghĩa. Trước khi thay thế truy vấn production, hãy so sánh kết quả thực tế vì cách chia cửa sổ, biên thời gian, group key và dữ liệu thiếu có thể làm kết quả khác nhau. **createEmpty: false** cũng không tương đương mọi cách dùng **fill()** trong InfluxQL.

### Khi cần đưa nhiều field thành các cột

InfluxQL thường trả mỗi field được chọn thành một cột. Flux ban đầu trả field trong **_field** và giá trị trong **_value**, thường thành các bảng riêng theo group key. Nếu ứng dụng cần dạng bảng rộng, có thể dùng **pivot()**:

~~~flux
from(bucket: "sensors-raw-30d")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Khi dùng **pivot()**, hãy kiểm tra tag columns còn nằm trong group key có phân biệt đúng thiết bị, vị trí và nguồn dữ liệu hay không. Hai điểm có cùng timestamp nhưng thuộc hai thiết bị khác nhau không được ghép thành một bản ghi logic. Nếu field không có điểm tại cùng timestamp, ô tương ứng có thể để trống; điều này cần được tính đến ở tầng biểu đồ hoặc ứng dụng.

### Truy vấn metadata bằng Flux

Các truy vấn liệt kê measurement, tag và field có thể được viết bằng package schema:

~~~flux
import "influxdata/influxdb/schema"

schema.measurements(bucket: "sensors-raw-30d")

schema.tagKeys(bucket: "sensors-raw-30d")

schema.fieldKeys(bucket: "sensors-raw-30d")

schema.tagValues(
    bucket: "sensors-raw-30d",
    tag: "device_id"
)
~~~

Một số hàm schema mặc định chỉ khảo sát một khoảng thời gian gần đây. Nếu cần tìm measurement hoặc tag chỉ xuất hiện trong dữ liệu lịch sử, hãy đặt phạm vi thời gian phù hợp theo chữ ký hàm của phiên bản Flux đang dùng.

### Thay thế SELECT INTO và Continuous Query

**SELECT INTO** không được hỗ trợ trong InfluxQL compatibility API của InfluxDB OSS 2.x. Với pipeline Flux phù hợp, **to()** có thể ghi kết quả sang bucket đích; dữ liệu đầu ra phải có các cột cần thiết như **_time**, **_measurement**, **_field** và **_value**, cùng các tag mong muốn.

Nếu câu lệnh cũ là Continuous Query chạy theo lịch, hãy chuyển nó thành Flux task. Task xác định lịch chạy, khoảng thời gian cần đọc, phép tổng hợp và bucket đích. Không nên thay **SELECT INTO** bằng một truy vấn đọc đơn lẻ rồi cho rằng lịch xử lý định kỳ đã được giữ nguyên; lịch chạy, cửa sổ xử lý và nguy cơ ghi trùng phải được thiết kế lại.

## 6. Những giới hạn InfluxQL cần rà soát

Tài liệu InfluxDB OSS 2.x hiện hành liệt kê một tập InfluxQL được hỗ trợ và các lệnh không hỗ trợ. Các nhóm đáng chú ý:

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Đọc dữ liệu | **SELECT** | Được hỗ trợ ở chế độ đọc; kiểm tra hàm và cú pháp cụ thể |
| Khám phá schema | **SHOW DATABASES**, **SHOW MEASUREMENTS**, **SHOW TAG KEYS**, **SHOW FIELD KEYS** | Đối chiếu kết quả trên phiên bản đích; cân nhắc schema functions của Flux |
| Xóa dữ liệu | **DELETE**, **DROP MEASUREMENT** | Có hỗ trợ nhưng có thể xóa dữ liệu; kiểm soát quyền và điều kiện thời gian |
| Ghi từ truy vấn | **SELECT INTO** | Không được hỗ trợ; chuyển sang Flux **to()** hoặc task phù hợp |
| Quản trị database | **CREATE**, **ALTER**, **GRANT**, **REVOKE**, **KILL** và nhiều lệnh **DROP** | Quản lý bằng API/CLI và mô hình organization, bucket, token của 2.x |
| Cardinality | **SHOW SERIES CARDINALITY** | Không được hỗ trợ; chọn truy vấn schema/cardinality tương ứng nếu phiên bản cung cấp |

Danh sách trên là định hướng rà soát theo tài liệu OSS 2.x hiện hành, không thay thế kiểm thử trên đúng minor version. Đặc biệt, **SELECT** được hỗ trợ theo chế độ đọc; đừng suy ra rằng mọi lệnh ghi hoặc quản trị của InfluxDB 1.x cũng hoạt động qua **/query**. **DELETE** và **DROP MEASUREMENT** có thể xóa dữ liệu nên phải được kiểm soát như thao tác thay đổi trạng thái.

## 7. Quy trình chuyển đổi có thể kiểm chứng

Thực hiện theo thứ tự để tránh tình trạng truy vấn chạy được nhưng trỏ nhầm dữ liệu:

1. **Kiểm kê ứng dụng và truy vấn.** Ghi nhận từng database, retention policy, policy mặc định, retention duration, measurement, dashboard, client library, truy vấn InfluxQL, Continuous Query và thông tin xác thực đang dùng.
2. **Phân loại truy vấn.** Đánh dấu truy vấn đọc đơn giản có thể giữ qua compatibility API; truy vấn dùng **SELECT INTO**, lệnh quản trị hoặc cú pháp không hỗ trợ cần viết lại.
3. **Thiết kế bucket.** Với mỗi cặp DBRP, xác định bucket đích, organization và retention period. Tách bucket nếu các RP cũ có vòng đời lưu trữ khác nhau.
4. **Tạo hoặc xác minh bucket.** Kiểm tra bucket tồn tại, retention period đúng và đã chứa dữ liệu sau bước chuyển dữ liệu. DBRP mapping không thay thế bước này.
5. **Tạo mapping tường minh.** Tạo từng cặp database/RP tới bucket ID; chỉ đánh dấu default cho RP mặc định thực tế.
6. **Liệt kê và đối chiếu mapping.** Dùng **influx v1 dbrp list** hoặc **GET /api/v2/dbrps**; kiểm tra không có cặp DBRP bị trỏ nhầm hoặc bị ghi đè.
7. **Thiết lập xác thực.** Tạo API token hoặc 1.x-compatible authorization với quyền bucket tối thiểu cần thiết. Cập nhật secret của client theo cách quản lý an toàn.
8. **Chạy kiểm thử song song.** Với cùng time range, measurement, tag filter và field, chạy truy vấn trên hệ thống cũ và mới; so sánh số điểm, timestamp, giá trị, group và kết quả tổng hợp.
9. **Chuyển client theo từng nhóm.** Cập nhật endpoint hoặc truy vấn Flux, theo dõi lỗi xác thực, truy vấn rỗng, độ trễ và tải máy chủ trước khi chuyển nhóm tiếp theo.
10. **Xác nhận vận hành và rollback.** Giữ bản sao lưu, mapping inventory và cấu hình cũ trong thời gian chuyển đổi. Chỉ ngắt hệ thống cũ sau khi dashboard, cảnh báo và tác vụ định kỳ đã được xác nhận.

Nếu dữ liệu cũng cần được chuyển thủ công, có thể xuất line protocol riêng cho từng DBRP bằng **influx_inspect export** của InfluxDB 1.x, sau đó ghi vào bucket tương ứng bằng **influx write**. Xuất từng DBRP riêng giúp giữ quan hệ giữa policy cũ và bucket mới, đồng thời giúp đối chiếu số liệu dễ hơn. Sau khi ghi, vẫn phải kiểm tra dữ liệu thực tế; việc tạo mapping không chứng minh dữ liệu đã được nhập.

## 8. Kiểm chứng kết quả và các lỗi thường gặp

### Bộ kiểm thử tối thiểu

- **Định tuyến:** truy vấn chỉ rõ **db** và **rp** phải đi đến bucket mong muốn; truy vấn bỏ **rp** phải dùng đúng policy mặc định.
- **Thời gian:** so sánh cùng khoảng UTC, độ chính xác timestamp, biên bắt đầu/kết thúc, cửa sổ tổng hợp và offset.
- **Schema:** xác nhận measurement, field key, tag key và tag value có mặt; không nhầm tag với field.
- **Giá trị:** so sánh số điểm, min/max, mean, count và một số timestamp mẫu. Với phép tổng hợp, so sánh cùng cửa sổ và cùng cách xử lý khoảng trống.
- **Retention:** kiểm tra retention period trên bucket, đặc biệt với các RP cũ có thời hạn khác nhau.
- **Quyền:** thử bằng token của đúng ứng dụng; token đọc không được dùng để ghi, token ghi không cần quyền quản trị ngoài phạm vi.
- **Vận hành:** xác nhận dashboard, alert, Telegraf/client ghi dữ liệu và task định kỳ vẫn chạy; theo dõi lỗi HTTP, thời gian phản hồi và tải truy vấn.

### Chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| **database not found** hoặc không tìm thấy dữ liệu | Thiếu DBRP mapping, sai tên DB/RP hoặc sai bucket ID | Liệt kê mapping, đối chiếu **db**, **rp** và bucket đích |
| Truy vấn có dữ liệu khi chỉ rõ RP nhưng rỗng khi bỏ RP | RP mặc định chưa được đặt đúng | Kiểm tra cờ **default** của các mapping trong database |
| Truy vấn trả dữ liệu của khoảng thời gian khác | Bucket đích chứa dữ liệu khác hoặc retention period không đúng | Kiểm tra bucket, timestamp và chính sách lưu |
| HTTP **401** hoặc **unauthorized** | Dùng username/password đăng nhập UI, token sai hoặc authorization không phù hợp | Dùng API token hoặc tạo 1.x-compatible authorization; xác nhận header |
| HTTP **403** hoặc lỗi quyền | Token thiếu quyền đọc bucket hoặc quyền quản lý DBRP | Kiểm tra phạm vi quyền của token và organization |
| **SELECT INTO** hoặc lệnh quản trị báo không hỗ trợ | Compatibility API chỉ hỗ trợ một tập InfluxQL giới hạn | Viết lại bằng Flux/API hoặc chuyển thành task |
| Mapping đột nhiên trỏ sang bucket khác | Mapping trùng cặp DBRP đã bị tạo lại | Đối chiếu lịch sử thay đổi, bucket ID và danh sách mapping |
| Flux trả nhiều bảng hoặc cấu trúc cột khác InfluxQL | Group key và mô hình **_field**/**_value** của Flux | Kiểm tra **group()** và dùng **pivot()** khi cần dạng bảng rộng |

Không sửa mapping để chữa một truy vấn sai trước khi xác nhận bucket đích. Thay mapping có thể làm mọi ứng dụng đang dùng cùng cặp DBRP đọc hoặc ghi sang bucket khác.

## 9. Gắn lựa chọn truy vấn với vận hành time-series

Với metrics máy chủ, cảm biến và sự kiện, chất lượng migration còn phụ thuộc cách tổ chức measurement, tag, field và timestamp:

- Dùng tag cho thuộc tính cần lọc hoặc nhóm thường xuyên như **host**, **device_id**, **site** hay **sensor_type**; dùng field cho giá trị đo như **temperature**, **pressure**, **cpu_usage** và payload số.
- Giữ nguyên ý nghĩa timestamp và precision khi xuất/nhập dữ liệu. Sai precision có thể làm điểm dữ liệu rơi vào thời điểm khác, khiến truy vấn so sánh sai.
- Đưa điều kiện thời gian vào **WHERE** của InfluxQL hoặc **range()** của Flux càng sớm càng tốt để giới hạn dữ liệu phải đọc.
- Giữ retention bucket phù hợp với nhu cầu dashboard và điều tra sự cố. Dữ liệu thô có thể lưu ngắn hơn dữ liệu đã downsample; mapping DBRP cần phản ánh đúng sự phân tách này.
- Kiểm thử các truy vấn dùng cho cảnh báo bằng cùng cửa sổ thời gian, hàm tổng hợp và ngưỡng. Một thay đổi nhỏ trong cách tạo cửa sổ hoặc xử lý giá trị rỗng có thể làm cảnh báo phát sớm, muộn hoặc không phát.

DBRP giúp ứng dụng cũ tiếp tục gọi dữ liệu theo tên database/RP quen thuộc. Flux giúp thể hiện rõ pipeline xử lý trên bucket. Dù chọn cách nào, bucket, retention, schema và quyền truy cập vẫn là các thành phần phải được thiết kế và xác minh riêng.

## Tài liệu tham khảo

- [InfluxDB 1.x compatibility API](https://docs.influxdata.com/influxdb/v2/api-guide/influxdb-1x/) — endpoint **/query**, xác thực và giới hạn InfluxQL.
- [Query data with InfluxQL](https://docs.influxdata.com/influxdb/v2/query-data/influxql/) — DBRP cần có trước khi truy vấn bucket bằng InfluxQL và cách gọi compatibility endpoint.
- [Manage DBRP mappings](https://docs.influxdata.com/influxdb/v2/query-data/influxql/dbrp/) — tạo, liệt kê, cập nhật, xóa mapping; default RP và hành vi mapping.
- [Manually upgrade from InfluxDB 1.x to 2.x](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/manual-upgrade/) — quy trình nâng cấp, bucket, DBRP, authorization và chuyển dữ liệu.
- [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — các mẫu filter, group và aggregate.
- [Query InfluxDB with Flux](https://docs.influxdata.com/flux/v0/query-data/influxdb/) — cấu trúc bảng kết quả với **_time**, **_measurement**, **_field**, **_value** và tag columns.
- [Migrate continuous queries to tasks](https://docs.influxdata.com/influxdb/v2/install/upgrade/v1-to-v2/migrate-cqs/) — chuyển Continuous Query sang Flux task.

> Phạm vi bài học là đường tương thích InfluxDB 1.x sang InfluxDB OSS 2.x. Các ví dụ dùng cú pháp CLI/API v2; hãy xác nhận tính năng và tập lệnh được hỗ trợ trên đúng minor version của máy chủ và CLI trước khi triển khai.
