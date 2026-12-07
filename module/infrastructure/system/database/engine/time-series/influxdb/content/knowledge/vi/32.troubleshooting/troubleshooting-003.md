# Sai Line Protocol, xung đột kiểu và batch bị từ chối một phần

> **Chương:** Xử lý sự cố  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chẩn đoán lỗi ghi do Line Protocol không hợp lệ, field type conflict và partial write trên InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core. Các ví dụ dùng API HTTP chính thức; luôn đối chiếu endpoint và phiên bản đang vận hành trước khi replay dữ liệu.

## 1. Nhận diện ba nhóm lỗi

Khi một batch Line Protocol bị từ chối, hãy trả lời ba câu hỏi:

1. **Dữ liệu có parse thành point không?** Nếu không, kiểm tra cú pháp, escaping, whitespace, timestamp và kiểu literal.
2. **Point có phù hợp schema hiện tại không?** Nếu không, kiểm tra field type conflict, column type, retention hoặc giới hạn schema.
3. **Server đã ghi những dòng nào trước khi trả lỗi?** Một response lỗi có thể đồng nghĩa toàn batch bị từ chối hoặc chỉ một phần bị từ chối.

| Nhóm | Ví dụ | Dấu hiệu | Hướng xử lý |
|---|---|---|---|
| Syntax error | Thiếu field, sai dấu phẩy, dấu cách đặt sai, string chưa đóng quote, timestamp sai định dạng | HTTP 400, parse error, bad timestamp | Sửa payload và kiểm tra lại |
| Field type conflict | Field temperature trước đây là float nhưng producer gửi string | field type conflict, invalid column type, 422 hoặc 400 tùy version/API | Chuẩn hóa kiểu hoặc tạo field mới |
| Partial batch rejection | Batch có dòng hợp lệ và dòng lỗi | partial write, dropped=n, rejected_points, original_line | Xác định dòng đã ghi và dòng bị từ chối trước khi replay |

Không dùng HTTP status code một mình để kết luận batch đã được ghi hay chưa. Cùng một status có thể mang nghĩa khác nhau giữa các thế hệ InfluxDB và giữa các endpoint của InfluxDB 3 Core.

## 2. Đọc đúng cấu trúc Line Protocol

### 2.1. Cú pháp cơ bản

Line Protocol là định dạng văn bản, mỗi dòng biểu diễn một point:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

Trong InfluxDB 3 Core, measurement được gọi là table; cấu trúc tag, field và timestamp vẫn tương tự.

Ví dụ hợp lệ:

~~~text
room,site=west,sensor_id=s-17 temperature=21.5,humidity=42.0,door_open=false 1733548800000000000
~~~

- room là measurement/table.
- site và sensor_id là tag key/value.
- temperature, humidity và door_open là field.
- Số cuối dòng là Unix timestamp nanosecond trong ví dụ.
- Dấu cách đầu tiên chưa escape phân cách measurement/tag set với field set.
- Dấu cách thứ hai chưa escape phân cách field set với timestamp.
- Dấu phẩy phân cách tag hoặc field trong cùng một vùng.

Một point phải có measurement/table và ít nhất một field. Tag set và timestamp có thể bỏ; nếu bỏ timestamp, server dùng thời điểm nhận theo đồng hồ UTC của host.

### 2.2. Tag và field không thể hoán đổi tùy ý

Tag key/value là chuỗi. Field value có kiểu dữ liệu. Chuyển một giá trị từ tag sang field hoặc ngược lại có thể thay đổi schema và ảnh hưởng truy vấn.

~~~text
temperature,site=west,sensor=s-17 value=21.5,quality="good" 1733548800000000000
~~~

Trong ví dụ, site và sensor là tag; value là float; quality là string field. Tag value rỗng không hợp lệ. Khi không có giá trị tag, bỏ tag đó thay vì gửi site=.

Quote quanh tag value không hoạt động như JSON. Nếu gửi site="west", dấu quote có thể trở thành một phần của giá trị. Để biểu diễn tag có dấu cách, dùng escaping:

~~~text
weather,site=west\ wing temperature=21.5
~~~

### 2.3. Dấu cách có ý nghĩa cú pháp

Line Protocol không phải CSV. Dấu cách phân chia các vùng; dấu phẩy phân chia tag hoặc field.

Sai:

~~~text
weather location=plant-2 temperature=82
~~~

Đúng:

~~~text
weather,location=plant-2 temperature=82
~~~

Sai:

~~~text
weather,location=plant-2 temperature=82 humidity=41
~~~

Đúng:

~~~text
weather,location=plant-2 temperature=82,humidity=41
~~~

Không chèn dấu cách quanh dấu bằng, dấu phẩy hoặc dấu phân cách tag/field. Dấu cách đặt sai có thể khiến parser hiểu một field thành timestamp và báo bad timestamp.

### 2.4. Escape ký tự đặc biệt

| Thành phần | Ký tự cần escape bằng dấu gạch chéo ngược |
|---|---|
| Measurement/table | Dấu phẩy và dấu cách |
| Tag key | Dấu phẩy, dấu bằng và dấu cách |
| Tag value | Dấu phẩy, dấu bằng và dấu cách |
| Field key | Dấu phẩy, dấu bằng và dấu cách |
| String field value | Dấu ngoặc kép và dấu gạch chéo ngược |

Ví dụ:

~~~text
weather\ station,site\ name=west\ wing temperature=21.5,note="sensor said \"warm\"" 1733548800000000000
~~~

Không tự parse bằng thao tác split theo dấu phẩy hoặc dấu cách nếu chưa xử lý escaping và quote. Giữ nguyên raw request body để tái hiện lỗi.

### 2.5. Quote và kiểu field

| Giá trị mong muốn | Cách viết | Kiểu |
|---|---|---|
| Số thực | temperature=21.5 | Float 64-bit |
| Số nguyên có dấu | sample_count=21i | Signed integer 64-bit |
| Số nguyên không dấu | bytes_total=21u | Unsigned integer 64-bit, nếu version hỗ trợ |
| Chuỗi | state="running" | String |
| Boolean | online=true | Boolean |

Lưu ý:

- temperature="21.5" là string, không phải float.
- sample_count=21 thường được parse là float; thêm hậu tố i nếu muốn integer.
- online="true" là string; bỏ quote nếu muốn Boolean.
- String field value phải dùng dấu nháy kép; escape dấu nháy kép bên trong.
- Không dùng dấu nháy đơn để bao string field value.

### 2.6. Timestamp và precision

Timestamp trong Line Protocol là Unix timestamp, không phải chuỗi RFC3339. Nếu không gửi timestamp, InfluxDB dùng thời điểm nhận. Nếu precision request không khớp giá trị timestamp, point có thể rơi vào thời gian rất xa quá khứ hoặc tương lai.

Ví dụ timestamp millisecond:

~~~text
weather temperature=21.5 1733548800000
~~~

Nếu server hiểu giá trị này là nanosecond, thời gian sẽ nằm gần năm 1970 thay vì năm 2024. Khai báo precision đúng:

- InfluxDB 1.x /write: n, u, ms, s, m hoặc h.
- InfluxDB OSS 2.x /api/v2/write: ns, us, ms, s, m hoặc h theo API/version.
- InfluxDB 3 Core /api/v3/write_lp: auto, nanosecond, microsecond, millisecond hoặc second.

Trong pipeline quan trọng, gửi precision tường minh. Không dựa vào auto khi timestamp có thể nằm gần ngưỡng suy luận.

## 3. Lỗi cú pháp thường gặp và cách sửa

| Payload lỗi | Nguyên nhân | Payload sửa |
|---|---|---|
| weather location=west temperature=21 | Dùng space thay dấu phẩy giữa measurement và tag | weather,location=west temperature=21 |
| weather,location=west temperature=21 humidity=40 | Dùng space giữa hai field | weather,location=west temperature=21,humidity=40 |
| weather,location=west | Thiếu field set | weather,location=west temperature=21 |
| weather temperature="warm | String chưa đóng quote | weather temperature="warm" |
| weather temperature=21 "2024-12-07T00:00:00Z" | Timestamp bị quote/RFC3339 | Dùng Unix integer và khai báo precision |
| weather temperature=21, | Dấu phẩy thừa cuối field set | weather temperature=21 |
| weather,site= temperature=21 | Tag value rỗng | Bỏ tag hoặc cung cấp giá trị hợp lệ |
| Timestamp millisecond nhưng precision=ns | Sai đơn vị timestamp | Dùng precision=ms hoặc chuyển sang ns |
| temperature=21i khi muốn float | Hậu tố i ép integer | Dùng temperature=21.0 hoặc 21 |

### 3.1. Quote không thay thế escaping

Ví dụ:

~~~text
weather,site="west wing" temperature=21.5
~~~

Không nên hiểu site="west wing" là tag value có dấu cách hợp lệ. Dùng:

~~~text
weather,site=west\ wing temperature=21.5
~~~

Không bọc measurement hoặc field key bằng dấu quote theo thói quen SQL. Hãy dùng đúng escaping của Line Protocol.

### 3.2. Comment, newline và tên dành riêng

Một dòng bắt đầu bằng # được xem là comment. Newline phân tách các point; không đưa newline thô vào tag value hoặc field value.

Namespace bắt đầu bằng dấu gạch dưới được dành cho InfluxDB trong các thế hệ TSM. Tránh tạo measurement, tag key hoặc field key mới bắt đầu bằng dấu gạch dưới nếu xung đột với tên hệ thống như _measurement, _field hoặc time.

## 4. Field type conflict: nguyên nhân và phạm vi

### 4.1. Vì sao một field không thể đổi kiểu tùy ý?

Field type là một phần của schema. Nếu field đã được ghi là float, lần ghi tiếp theo gửi string hoặc Boolean vào cùng phạm vi schema có thể bị từ chối.

Producer A:

~~~text
sensor,site=west temperature=21.5 1733548800000000000
~~~

Producer B:

~~~text
sensor,site=west temperature="offline" 1733548810000000000
~~~

Nếu temperature là phép đo số, offline không phải nhiệt độ. Không dùng một field cho cả giá trị đo và trạng thái.

Cách thiết kế đúng:

~~~text
sensor,site=west temperature=21.5,sensor_state="online" 1733548800000000000
sensor,site=west sensor_state="offline" 1733548810000000000
~~~

Trong thực tế nên giữ sensor_state thành field riêng và temperature chỉ chứa số. Khi sensor offline, bỏ field nhiệt độ khỏi point.

### 4.2. Kiểu số mặc định

Số không có hậu tố i thường được hiểu là float. Producer có thể gây conflict khi thay đổi cách serialize:

~~~text
counter,host=edge-1 value=100 1733548800000000000
counter,host=edge-1 value=101i 1733548810000000000
~~~

Dòng đầu là float; dòng sau là integer. Nếu field đang có kiểu float trong cùng phạm vi shard/schema, dòng thứ hai có thể bị từ chối.

Chọn kiểu thống nhất:

~~~text
counter,host=edge-1 value=100i 1733548800000000000
counter,host=edge-1 value=101i 1733548810000000000
~~~

Hoặc nếu cần float:

~~~text
counter,host=edge-1 value=100.0 1733548800000000000
counter,host=edge-1 value=101.0 1733548810000000000
~~~

Serializer phải phát ra đúng literal Line Protocol, không dựa vào việc số trong JSON hoặc ngôn ngữ lập trình nhìn giống nhau.

### 4.3. InfluxDB OSS 1.x

Trong InfluxDB 1.x, kiểu của một field trong measurement không được khác nhau trong cùng một shard; kiểu có thể khác giữa các shard.

- Field temperature là float trong shard hiện tại không thể nhận string hoặc integer khác kiểu trong cùng shard.
- Một kiểu khác có thể được chấp nhận nếu timestamp thuộc shard khác.
- Đây không phải chiến lược schema migration được khuyến nghị. Query qua nhiều shard có thể gặp type discrepancy và kết quả cast/hiển thị không như mong muốn.

Kiểm tra field type và shard:

~~~sql
SHOW FIELD KEYS FROM "sensor";
SHOW SHARDS;
~~~

Khi query shard có kiểu không đồng nhất, InfluxQL có thể cast một số kiểu số; SELECT * có thể không hiển thị tất cả giá trị như mong đợi. Không tận dụng ranh giới shard để đổi kiểu nếu chưa có kế hoạch query và migration.

Hướng xử lý:

1. Giữ kiểu field cũ và sửa producer.
2. Nếu ý nghĩa dữ liệu thay đổi, ghi vào field mới như temperature_text hoặc temperature_v2.
3. Nếu cần chuẩn hóa lịch sử, export/transform/import sang measurement hoặc database mới sau khi kiểm thử.
4. Chỉ cân nhắc shard boundary như phương án tương thích có kiểm soát.

### 4.4. InfluxDB OSS 2.x

InfluxDB OSS 2.x vẫn dùng TSM engine và bucket. Tài liệu troubleshooting mô tả schema conflict khi batch có một point cùng series nhưng field có kiểu khác, hoặc bucket đã có point cùng series với kiểu field khác.

~~~text
sensor,site=west temperature=21.5 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
~~~

Point đầu hợp lệ theo schema float; point sau bị từ chối do string. Semantic rejection thường trả 422 Unprocessable Entity; các point không bị từ chối vẫn được ingest và queryable.

Đọc rejected points trong response body. OSS 2.x cũng cung cấp measurement rejected_points trong bucket _monitoring khi monitoring data được ghi. Dùng dữ liệu đó để xác định field, measurement, lý do và số point bị từ chối.

### 4.5. InfluxDB 3 Core

InfluxDB 3 Core dùng table và column schema. Khi một cột đã có kiểu, ghi dữ liệu cùng tên cột với kiểu khác có thể bị từ chối. Response thường chỉ rõ tên column, kiểu được mong đợi và kiểu thực tế.

~~~text
invalid column type for column 'temperature',
expected iox::column_type::field::float,
got iox::column_type::field::string
~~~

Đây là lỗi schema, không phải lỗi network. Gửi lại nguyên dòng không thể sửa conflict.

Core có thể ghi một phần batch qua endpoint /api/v3/write_lp; hành vi được điều khiển bằng accept_partial.

### 4.6. Đổi tên field hay sửa dữ liệu nguồn?

| Tình huống | Hướng xử lý |
|---|---|
| Producer vô tình gửi "21.5" thay vì 21.5 | Sửa serializer để phát float |
| Bộ đếm đổi từ float sang integer do code mới | Chọn kiểu canonical hoặc ghi field version mới |
| Field số đôi lúc chứa "offline" | Tách field trạng thái khỏi field đo |
| Unit đổi từ Celsius sang Fahrenheit | Đổi tên field hoặc ghi unit rõ ràng |
| Dữ liệu lịch sử có nhiều kiểu do import | Chuẩn hóa qua pipeline staging rồi ghi sang schema đích sạch |
| Core explicit schema từ chối field chưa khai báo | Cập nhật schema theo API/configuration được hỗ trợ |

Không đổi field type chỉ để hết lỗi mà không kiểm tra semantics. Chuyển temperature từ float sang string có thể làm truy vấn mean() hoặc alert số học ngừng hoạt động.

## 5. Partial write: batch đã ghi được bao nhiêu?

Partial write xảy ra khi một request chứa nhiều point nhưng chỉ một phần point được chấp nhận. Server có thể ghi các dòng hợp lệ và từ chối các dòng lỗi, sau đó trả response có lỗi.

Ví dụ:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

Dòng thứ hai xung đột kiểu với temperature float trong cùng series. Dòng thứ nhất và thứ ba có thể được ghi; dòng thứ hai bị từ chối. Kết quả chính xác phụ thuộc phiên bản và endpoint.

**Quy tắc vận hành:** Khi nhận response lỗi, đọc body và xác định point đã ghi trước khi gửi lại. Retry toàn batch một cách mù quáng có thể ghi trùng hoặc ghi đè giá trị point đã thành công.

## 6. HTTP write response theo từng phiên bản

### 6.1. InfluxDB OSS 1.x — /write

Endpoint:

~~~text
POST /write?db=<database>&precision=<precision>
~~~

| Status | Ý nghĩa thực tế | Hành động |
|---|---|---|
| 204 No Content | Batch được ghi thành công | Ghi nhận thành công |
| 400 Bad Request | Syntax error hoặc field type conflict; có thể partial write | Đọc body, tìm partial write, field type conflict, dropped=n |
| 401 Unauthorized | Thiếu hoặc sai xác thực | Kiểm tra username/password hoặc auth config |
| 404 Not Found | Database không tồn tại | Kiểm tra db |
| 413 Request Entity Too Large | Payload quá lớn theo giới hạn server | Chia batch nhỏ hơn |
| 500 Internal Server Error | Lỗi server; ví dụ retention policy không tồn tại | Đọc log và kiểm tra RP |

Ở 1.x, 400 không tự động có nghĩa toàn batch chưa được ghi. Lỗi field type có thể trả thông báo:

~~~json
{
  "error": "partial write: field type conflict: input field \"temperature\" on measurement \"sensor\" is type string, already exists as type float dropped=1"
}
~~~

dropped=1 cho biết một point bị loại trong ví dụ. Đối chiếu số dòng gửi và dữ liệu query được để xác định phần đã ghi.

### 6.2. InfluxDB OSS 2.x — /api/v2/write

Endpoint:

~~~text
POST /api/v2/write?org=<org>&bucket=<bucket>&precision=<precision>
~~~

| Status | Ý nghĩa | Batch behavior |
|---|---|---|
| 204 No Content | Tất cả point được ghi và queryable | Toàn bộ thành công |
| 400 Bad Request | Line Protocol malformed; response chỉ ra dòng lỗi đầu tiên | Toàn bộ request data bị từ chối |
| 401 Unauthorized | Token thiếu/sai hoặc thiếu quyền write bucket | Không ghi |
| 404 Not Found | Organization hoặc bucket không tồn tại | Không ghi |
| 413 Request Entity Too Large | Payload bị từ chối | Không ghi |
| 422 Unprocessable Entity | Semantic error như field type conflict hoặc retention violation | Point hợp lệ được ghi; point bị từ chối được mô tả trong body |
| 503 Service Unavailable | Server tạm thời không nhận write | Đọc Retry-After và retry có kiểm soát |

Điểm cần nhớ:

- 400 do malformed Line Protocol: toàn bộ request data bị từ chối.
- 422 do semantic rejection: một phần hoặc toàn bộ point có thể bị từ chối; phần còn lại vẫn queryable.
- Response body có message giải thích lỗi và rejected points.
- Với OSS 2.x, write đồng bộ; khi response trả về, dữ liệu được chấp nhận đã queryable.

Ví dụ response 422:

~~~json
{
  "code": "unprocessable entity",
  "message": "failure writing points: partial write: field type conflict ... dropped=1"
}
~~~

Đây là ví dụ rút gọn. Response thật có thể chứa database, retention policy, point và timestamp liên quan. Giữ nguyên body đầy đủ trong incident log.

### 6.3. InfluxDB 3 Core — /api/v3/write_lp

Endpoint:

~~~text
POST /api/v3/write_lp?db=<database>&precision=<precision>&accept_partial=<boolean>
~~~

| Tham số | Mặc định | Hành vi |
|---|---|---|
| accept_partial=true | Có | Ghi các dòng hợp lệ, trả 400 cùng danh sách dòng bị từ chối |
| accept_partial=false | Không | Nếu có dòng lỗi, từ chối toàn bộ batch |
| precision=auto | Có | Suy luận precision theo độ lớn timestamp |
| no_sync=false | Có | Chỉ acknowledge sau khi WAL persistence hoàn tất |

Ví dụ response với accept_partial=true:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "sensor,site=west temperature=offline 1733548810000000000",
      "line_number": 2,
      "error_message": "invalid column type for column 'temperature', expected iox::column_type::field::float, got iox::column_type::field::string"
    }
  ]
}
~~~

Ý nghĩa:

- HTTP 400 không có nghĩa mọi dòng đều bị từ chối.
- Dòng 2 bị từ chối; các dòng hợp lệ khác được ghi.
- Response body là nguồn xác định rejected line.
- Với accept_partial=false, một dòng sai khiến toàn batch bị từ chối.

Endpoint tương thích /write và /api/v2/write trên Core không có cùng partial-write behavior với /api/v3/write_lp: nếu một dòng sai, toàn request bị từ chối; accept_partial bị bỏ qua trên các endpoint legacy này.

Core có thể trả 422 Unprocessable Entity khi write vượt giới hạn schema như số database, table, column, tag column hoặc field. Partial write có rejected lines do schema limit cũng có thể trả 422.

Các status khác:

| Status | Ý nghĩa |
|---|---|
| 204 | Toàn bộ batch được ingest |
| 400 | Một phần hoặc toàn bộ dòng bị từ chối; đọc body |
| 401 | Authorization thiếu/sai hoặc token không có quyền |
| 403 | Access bị từ chối |
| 404 | Database/resource không tồn tại |
| 413 | Request body quá lớn |
| 422 | Vượt schema limit |
| 503 | Server tạm thời không nhận write; đọc Retry-After |

Mặc định no_sync=false: write response chỉ trả về sau khi WAL persistence hoàn tất. no_sync=true acknowledge sớm hơn nhưng giảm durability guarantee; không bật tùy chọn này để che giấu lỗi schema hoặc lỗi storage.

### 6.4. Bảng so sánh nhanh

| Câu hỏi | OSS 1.x /write | OSS 2.x /api/v2/write | Core /api/v3/write_lp |
|---|---|---|---|
| Syntax error | 400 | 400, toàn batch không ghi | 400, theo accept_partial |
| Field type conflict | Thường 400, có thể partial | 422, valid points được ghi | 400, partial mặc định |
| Có thể từ chối toàn batch? | Có | Có | Có, đặt accept_partial=false |
| Cách nhận diện dòng lỗi | Error text và dropped=n | Response body/message/rejected points | original_line, line_number, error_message |
| Write response đồng bộ? | Có | Có trên OSS | Có; mặc định đợi WAL persistence |
| Precision | n/u/ms/s/m/h | ns/us/ms/s/m/h theo API | auto/ns/us/ms/s |
| Legacy endpoint có partial mode? | Không có cờ accept_partial | Không có cờ accept_partial | /write và /api/v2/write từ chối cả request nếu có dòng lỗi |

Không áp dụng hành vi của InfluxDB Cloud TSM cho InfluxDB OSS. Cloud có thể xử lý write bất đồng bộ và schema enforcement riêng.

## 7. Quy trình điều tra một batch bị từ chối

### Bước 1 — Giữ nguyên bằng chứng

Thu thập raw request body đúng byte đã gửi, HTTP method, endpoint, query parameters, timestamp precision, Content-Type, Content-Encoding, HTTP status, response body, version InfluxDB, phiên bản client/Telegraf, database/bucket, retention policy, source/producer và số dòng gửi.

Không log token, password hoặc secret. Có thể che header Authorization nhưng giữ nguyên body và response để phân tích.

### Bước 2 — Xác định endpoint/version

- InfluxDB 1.x: /write.
- InfluxDB 2.x: /api/v2/write.
- InfluxDB 3 Core: ưu tiên /api/v3/write_lp nếu muốn điều khiển partial acceptance.

Ghi lại precision, accept_partial, no_sync, database/bucket và org. Cùng một payload gửi tới endpoint khác nhau có thể có kết quả khác.

### Bước 3 — Đọc response body trước khi replay

| Từ khóa | Ý nghĩa |
|---|---|
| unable to parse, bad timestamp | Cú pháp, whitespace hoặc timestamp sai |
| field type conflict | Kiểu field khác kiểu đã có |
| invalid column type | Core nhận kiểu column không khớp schema |
| partial write | Có thể một phần batch đã được ghi |
| dropped=n | Có n point bị loại theo thông báo |
| original_line | Dòng Line Protocol gốc bị từ chối |
| line_number | Vị trí dòng trong request |
| retention policy | Point nằm ngoài retention window |
| schema limit | Vượt giới hạn database/table/column/tag/field |
| Retry-After | Thời điểm hoặc khoảng chờ trước khi thử lại |

Nếu body không cho biết rõ phần đã ghi, đừng đoán. Dùng query kiểm tra theo timestamp, tag set và field trước khi replay.

### Bước 4 — Tái hiện bằng batch nhỏ

1. Tạo bản sao payload để test; không sửa file gốc duy nhất.
2. Chia batch theo nguồn hoặc nhóm measurement/table.
3. Gửi một dòng đại diện.
4. Nếu thành công, thêm dần các dòng.
5. Nếu lỗi, cô lập dòng gây lỗi.
6. So sánh dòng lỗi với dòng thành công cùng measurement/series.
7. Ghi lại khác biệt về tag, field type, timestamp và precision.

Chia nhỏ giúp cô lập lỗi, nhưng không sửa được schema conflict nếu cùng một field vẫn được serialize sai.

### Bước 5 — Sửa nguồn dữ liệu

Sửa tại producer, Telegraf processor/serializer hoặc lớp transform:

- Chuẩn hóa kiểu số.
- Quote string đúng.
- Escape đúng ký tự.
- Bỏ tag rỗng.
- Giữ timestamp Unix và precision nhất quán.
- Không dùng cùng field cho cả measurement và status.
- Không đổi tag thành field hoặc ngược lại ngoài kế hoạch schema.
- Nếu ý nghĩa field thay đổi, tạo field mới thể hiện version/unit.

Đừng sửa từng dòng thủ công nếu lỗi bắt nguồn từ serializer. Producer sẽ tiếp tục phát payload lỗi ở batch tiếp theo.

### Bước 6 — Replay có kiểm soát

- Với OSS 2.x 422, phần hợp lệ có thể đã được ghi; chỉ replay rejected points sau khi sửa.
- Với Core /api/v3/write_lp?accept_partial=true, phần hợp lệ đã ghi; replay các dòng bị từ chối.
- Với Core accept_partial=false, toàn batch bị từ chối khi có dòng sai; có thể gửi lại toàn batch sau khi sửa nhưng vẫn cần kiểm tra.
- Với OSS 1.x 400, đọc body và xác minh dropped=n; không mặc định toàn batch thất bại.
- Với OSS 2.x 400 do malformed payload, toàn batch bị từ chối nên sửa payload rồi gửi lại.

Dùng timestamp gốc và tag set ổn định để giữ point identity. Không tự tạo timestamp mới cho các dòng replay chỉ để tránh conflict; làm vậy sẽ tạo point khác và có thể đếm trùng sự kiện.

## 8. Xử lý duplicate point khi retry

Trong InfluxDB TSM, point được nhận diện bởi measurement, tag set và timestamp. Khi ghi lại cùng identity:

- Field set mới được hợp nhất với field set cũ.
- Nếu cùng field key xuất hiện ở cả hai lần ghi, giá trị mới ghi đè giá trị cũ.
- Nếu lần retry bỏ sót một field, field cũ có thể vẫn còn do phép union.

Ví dụ lần đầu:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
~~~

Lần retry:

~~~text
sensor,site=west temperature=22.0 1733548800000000000
~~~

Kết quả có thể là point giữ humidity=40.0 và cập nhật temperature=22.0. Đây là hành vi hợp nhất field set, không phải thay thế toàn bộ point như một row trong SQL.

Vì vậy, giữ event timestamp gốc qua retry, giữ tag identity ổn định, không đổi timestamp theo thời điểm gửi lại và không replay batch khi chưa biết trạng thái đã ghi. Nếu cần ghi nhận mỗi lần retry như event riêng, dùng event ID hoặc timestamp riêng theo thiết kế dữ liệu.

InfluxDB 3 Core cũng cần được kiểm tra theo identity/table/tag/timestamp và semantics write của phiên bản đang chạy. Không giả định retry một request luôn thay thế toàn bộ dữ liệu.

## 9. Ví dụ thực hành theo từng phiên bản

### 9.1. Tạo batch có một dòng xung đột

Tạo file batch.lp:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west temperature="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

Giả định temperature đã là float cho series sensor,site=west. Dòng thứ hai cố ghi string vào field đó.

### 9.2. Gửi vào InfluxDB OSS 1.x

~~~bash
curl --include --request POST \
  "http://localhost:8086/write?db=telemetry&precision=ns" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
~~~

Đọc response 400. Nếu body báo partial write và dropped=1, hai dòng hợp lệ có thể đã được ghi; dòng thứ hai bị loại. Xác minh bằng query trước khi replay.

### 9.3. Gửi vào InfluxDB OSS 2.x

~~~bash
curl --include --request POST \
  "http://localhost:8086/api/v2/write?org=operations&bucket=telemetry&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Với OSS 2.x, semantic field type conflict thường trả 422 Unprocessable Entity. Response body cho biết partial write và point bị từ chối. Dòng 1 và 3 có thể đã queryable; sửa/replay dòng 2 theo schema.

### 9.4. Gửi vào InfluxDB 3 Core

~~~bash
curl --include --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=true" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Với accept_partial=true (mặc định), Core ghi các dòng hợp lệ và trả 400 với chi tiết rejected line.

Nếu cần đảm bảo không có dòng nào được ghi khi batch có bất kỳ lỗi nào:

~~~bash
curl --include --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=nanosecond&accept_partial=false" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
~~~

Một dòng lỗi khiến toàn batch bị từ chối. Dùng chế độ này khi ứng dụng yêu cầu batch atomic theo nghĩa “tất cả hoặc không ghi”; nó không phải transaction đa request.

### 9.5. Sửa batch

Nếu offline là trạng thái sensor, chuyển nó sang field riêng:

~~~text
sensor,site=west temperature=21.5,humidity=40.0 1733548800000000000
sensor,site=west sensor_state="offline" 1733548810000000000
sensor,site=east temperature=19.2,humidity=45.0 1733548820000000000
~~~

Nếu không có phép đo nhiệt độ tại thời điểm offline, không gửi field temperature cho point đó.

Nếu giá trị thực sự là string như mã lỗi, dùng field riêng:

~~~text
sensor,site=west temperature=21.5,error_code="E_TEMP_SENSOR" 1733548800000000000
~~~

Sau khi sửa, gửi lại các dòng cần thiết và xác minh query.

## 10. Kiểm tra dữ liệu sau khi sửa

### 10.1. InfluxDB 1.x — InfluxQL

Kiểm tra field type:

~~~sql
SHOW FIELD KEYS FROM "sensor";
SHOW SHARDS;
~~~

Query các point vừa gửi:

~~~sql
SELECT "temperature", "humidity", "sensor_state"
FROM "telemetry"."autogen"."sensor"
WHERE time >= '2024-12-07T00:00:00Z'
  AND time < '2024-12-07T00:10:00Z'
ORDER BY time ASC;
~~~

Thay database, retention policy và khoảng thời gian theo hệ thống thực tế. Nếu dữ liệu nằm ở nhiều retention policy, dùng fully-qualified measurement đúng.

### 10.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "telemetry")
    |> range(start: 2024-12-07T00:00:00Z, stop: 2024-12-07T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensor" and
        (r._field == "temperature" or
         r._field == "humidity" or
         r._field == "sensor_state")
    )
    |> filter(fn: (r) => r.site == "west" or r.site == "east")
    |> sort(columns: ["_time"])
~~~

Nếu write bị partial, đối chiếu từng tag set và timestamp với raw batch. Khi monitoring được bật, xem measurement rejected_points trong bucket _monitoring để điều tra lý do từ chối.

### 10.3. InfluxDB 3 Core — SQL

~~~sql
SELECT
    time,
    site,
    temperature,
    humidity,
    sensor_state
FROM sensor
WHERE time >= TIMESTAMP '2024-12-07 00:00:00'
  AND time < TIMESTAMP '2024-12-07 00:10:00'
ORDER BY time;
~~~

Kiểm tra table/schema theo API hoặc SQL metadata phù hợp với phiên bản Core đang chạy. Nếu response báo column type conflict, query không thể sửa kiểu dữ liệu đã lưu; cần sửa payload/schema và chỉ gửi lại point hợp lệ.

## 11. Phân biệt lỗi cú pháp, schema và lỗi vận hành

| Status/tín hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| 400 với bad timestamp | Sai cú pháp hoặc precision | Kiểm tra timestamp và delimiter |
| 400 với field type conflict trên 1.x | Kiểu field không khớp | Chuẩn hóa kiểu hoặc field mới |
| 400 với partial write trên Core v3 | Có rejected lines nhưng phần hợp lệ đã ghi | Đọc data, line_number, sửa và replay |
| 422 trên OSS 2.x | Semantic rejection, schema conflict, retention | Đọc message, rejected points |
| 422 trên Core | Schema limit | Kiểm tra giới hạn database/table/column/tag/field |
| 401 | Token/Authorization sai hoặc thiếu quyền | Kiểm tra token và scope |
| 403 trên Core | Access bị từ chối | Kiểm tra quyền database |
| 404 | Database, bucket hoặc organization sai | Xác minh resource |
| 413 | Payload quá lớn | Chia batch, tối ưu kích thước |
| 429 ở dịch vụ có rate limit hoặc Core WAL limit theo version | Quota/backpressure | Đọc response và retry policy |
| 503 | Server tạm thời không sẵn sàng | Đọc Retry-After, retry có backoff |
| Timeout không có response | Không rõ server đã ghi chưa | Query xác minh trước khi replay |

Đối với timeout, client không nhận được response không có nghĩa server chưa ghi. Request có thể đã được xử lý nhưng response bị mất trên đường về. Query theo timestamp/tag set trước khi gửi lại.

## 12. Runbook xử lý batch bị từ chối

### Bước 1 — Dừng nguồn gây lỗi có kiểm soát

Nếu producer đang gửi liên tục cùng payload sai, giảm tốc hoặc tạm dừng producer đó. Không dừng toàn bộ ingest nếu chỉ một nguồn bị lỗi.

### Bước 2 — Lưu payload và response

Lưu raw body, response, endpoint, precision, timestamp, version và producer identity. Che token/secret trước khi lưu log.

### Bước 3 — Phân loại lỗi

- Syntax: parse không được dòng.
- Type: field type conflict hoặc invalid column type.
- Partial: có dòng được ghi, dòng khác bị từ chối.
- Operational: auth, resource, payload size, rate limit, server unavailable.

### Bước 4 — Cô lập dòng lỗi

Chia batch, gửi từng nhóm nhỏ, giữ nguyên timestamp. Tìm dòng đầu tiên làm request lỗi và xác minh dòng đó phụ thuộc field/tag schema nào.

### Bước 5 — Sửa producer/schema

Chuẩn hóa số, string, Boolean, escape, timestamp precision và tag set. Nếu ý nghĩa field thay đổi, thêm field mới và cập nhật query/dashboard theo kế hoạch.

### Bước 6 — Xác minh phần đã ghi

Query theo measurement/table, tag set và timestamp. Với 2.x, đọc rejected points. Với Core, đọc data array của response. Với 1.x, kiểm tra dropped=n và query kết quả.

### Bước 7 — Replay đúng phần thiếu

- Chỉ replay dòng đã xác nhận chưa ghi.
- Giữ point identity nếu muốn cập nhật cùng point.
- Tránh gửi lại cả batch đã partial mà không hiểu duplicate semantics.
- Ghi log số dòng replay và kết quả.

### Bước 8 — Theo dõi sau khắc phục

Theo dõi tỷ lệ write error, rejected point, producer retry, buffer Telegraf, latency và khoảng trống dữ liệu. Chỉ đóng incident khi lỗi không tái diễn trong cửa sổ quan sát phù hợp.

## 13. Ngăn lỗi tái diễn ở producer và Telegraf

### 13.1. Chuẩn hóa schema ở producer

| Field | Kiểu canonical | Ví dụ | Không gửi |
|---|---|---|---|
| temperature | Float | 21.5 | "offline", 21i nếu schema float |
| humidity | Float | 40.0 | "40%" |
| sample_count | Integer | 21i | 21.0 nếu schema integer |
| online | Boolean | true | "true" |
| sensor_state | String | "offline" | Boolean nếu schema string |

Validate kiểu dữ liệu ngay trong producer trước khi serialize. Không để cùng một field thay đổi kiểu theo từng nhánh code hoặc theo trạng thái sensor.

### 13.2. Telegraf

Nếu Telegraf là nguồn ghi:

- Kiểm tra input data_format có parse JSON/CSV/Influx line protocol đúng kiểu không.
- Kiểm tra processor có convert field type hoặc đổi tên field không.
- Kiểm tra template/serializer có thêm quote quanh số hoặc Boolean không.
- Xác minh timestamp parser và precision.
- Đọc log output plugin, response body và số metric bị reject/drop.
- Test trên bucket/database staging trước khi rollout config mới.

Processor convert field type hữu ích khi nguồn có định dạng không nhất quán, nhưng phải xác định rõ field nào được convert và kết quả mong muốn. Không áp dụng chuyển đổi rộng cho mọi field chỉ để loại bỏ một lỗi.

### 13.3. Kiểm thử contract trước production

Tạo bộ payload test tối thiểu:

1. Một point có float, integer, string và Boolean.
2. Một point có tag value chứa dấu cách và dấu phẩy đã escape.
3. Một point có timestamp ở precision đã chọn.
4. Một batch có một dòng cố ý sai để xác minh partial-write behavior.
5. Một lần replay cùng point identity để kiểm tra duplicate semantics.

Lưu expected response và query result theo từng phiên bản InfluxDB. Khi nâng cấp server hoặc client, chạy lại contract test trước khi đổi endpoint.

## 14. Bài tập tình huống và lời giải

### Bài 1 — Space thay dấu phẩy

Payload weather location=west temperature=21 trả bad timestamp. Vì sao?

**Đáp án:** Tag set phải nằm cùng measurement và được phân cách bằng dấu phẩy. Dùng weather,location=west temperature=21.

### Bài 2 — Thiếu field set

Payload weather,location=west bị từ chối. Sửa thế nào?

**Đáp án:** Mỗi point cần ít nhất một field. Thêm field như temperature=21.0.

### Bài 3 — Số nguyên bị hiểu thành float

Producer gửi sample_count=100, nhưng schema mong integer. Sửa thế nào?

**Đáp án:** Gửi sample_count=100i. Không dựa vào việc giá trị nhìn giống số nguyên.

### Bài 4 — Boolean bị lưu thành string

Producer gửi online="true". Kết quả?

**Đáp án:** Giá trị được hiểu là string. Gửi online=true nếu field là Boolean.

### Bài 5 — Field số nhận trạng thái

temperature=21.5 đã tồn tại nhưng producer gửi temperature="offline". Cách thiết kế tốt hơn?

**Đáp án:** Giữ temperature là số và dùng field riêng sensor_state="offline". Khi sensor offline, có thể bỏ field nhiệt độ.

### Bài 6 — Timestamp rơi về năm 1970

Producer gửi millisecond nhưng request mặc định nanosecond. Vì sao?

**Đáp án:** Precision không khớp. Đặt precision=ms hoặc chuyển timestamp sang nanosecond.

### Bài 7 — InfluxDB 1.x trả 400

Body có partial write: field type conflict ... dropped=1. Có thể kết luận toàn batch chưa ghi không?

**Đáp án:** Không. dropped=1 cho biết một point bị loại; cần query xác minh các point còn lại.

### Bài 8 — InfluxDB OSS 2.x trả 400

Body chỉ rõ malformed line protocol. Các point khác trong request có được ghi không?

**Đáp án:** Với OSS 2.x, malformed line protocol trả 400 và toàn bộ request data bị từ chối.

### Bài 9 — InfluxDB OSS 2.x trả 422

Một field type conflict khiến server trả 422. Phần point hợp lệ có được ghi không?

**Đáp án:** Có thể. OSS 2.x ghi các point không bị từ chối và response body mô tả rejected points. Không replay mù toàn batch.

### Bài 10 — Core /api/v3/write_lp

Core trả 400 và partial write of line protocol occurred. Điều gì đã xảy ra?

**Đáp án:** Với accept_partial=true mặc định, các dòng hợp lệ đã được ghi và các dòng lỗi bị từ chối. Đọc line_number và original_line.

### Bài 11 — Core accept_partial=false

Một dòng sai trong batch có làm các dòng hợp lệ được ghi không?

**Đáp án:** Không. Endpoint /api/v3/write_lp từ chối toàn bộ batch khi accept_partial=false.

### Bài 12 — Dùng endpoint legacy trên Core

Đặt accept_partial=true trên /api/v2/write của Core nhưng một dòng sai vẫn khiến toàn batch thất bại. Vì sao?

**Đáp án:** Endpoint legacy /api/v2/write và /write không hỗ trợ partial-write behavior của /api/v3/write_lp; tham số bị bỏ qua.

### Bài 13 — Retry sau timeout

Client timeout và không nhận response. Có nên gửi lại ngay toàn bộ batch không?

**Đáp án:** Không. Server có thể đã ghi batch. Query theo timestamp/tag set trước, sau đó chỉ replay phần chưa ghi.

### Bài 14 — Duplicate point

Gửi lại cùng measurement/tag set/timestamp nhưng chỉ có field temperature. Field humidity cũ có biến mất không?

**Đáp án:** Không nhất thiết. Duplicate point trong TSM hợp nhất field set; field cũ có thể còn, field trùng tên được giá trị mới ghi đè.

### Bài 15 — Thay kiểu field ở InfluxDB 1.x

Field float trong shard hiện tại cần chuyển thành string. Có nên chỉ đổi producer rồi ghi tiếp không?

**Đáp án:** Không. Type khác trong cùng shard bị từ chối. Dùng field mới hoặc thiết kế migration; không dựa vào shard boundary như cách sửa schema mặc định.

### Bài 16 — Core column type mismatch

Response ghi expected field::float, got field::string. Có nên tăng số cột schema hoặc retry không?

**Đáp án:** Không. Cột đã tồn tại với kiểu khác. Sửa payload để đúng kiểu hoặc dùng column/field mới theo ý nghĩa dữ liệu.

### Bài 17 — Tag value có dấu cách

Tag site=west wing làm parser hiểu sai. Sửa thế nào?

**Đáp án:** Escape dấu cách: site=west\ wing.

### Bài 18 — String có dấu quote

Field string chứa "warm" bên trong. Cách ghi?

**Đáp án:** Escape dấu quote trong string field, ví dụ note="sensor said \"warm\"".

### Bài 19 — Retention rejection

Một point cũ hơn retention window bị từ chối. Có phải lỗi cú pháp không?

**Đáp án:** Không. Đây là semantic rejection do retention. Kiểm tra retention policy/bucket và quyết định có cần lưu dữ liệu lịch sử ở resource khác không.

### Bài 20 — Core schema limit

Core trả 422 vì vượt số lượng column. Cách xử lý?

**Đáp án:** Kiểm tra schema/table cardinality và giới hạn database/table/column/tag/field. Không retry nguyên batch; điều chỉnh schema hoặc giới hạn theo cấu hình/edition được hỗ trợ.

### Câu hỏi tự kiểm tra

1. **Line Protocol có bao nhiêu vùng chính?** Measurement, tag set, field set và timestamp tùy chọn.
2. **Dấu cách đầu tiên phân cách gì?** Measurement/tag set với field set.
3. **Dấu cách thứ hai phân cách gì?** Field set với timestamp.
4. **Một point cần tối thiểu gì?** Measurement/table và ít nhất một field.
5. **Tag value có kiểu gì?** String.
6. **Field value có những kiểu cơ bản nào?** Float, integer, unsigned integer, string và Boolean tùy phiên bản.
7. **Số không có hậu tố i thường là gì?** Float.
8. **Hậu tố i biểu thị gì?** Signed integer.
9. **Hậu tố u biểu thị gì?** Unsigned integer ở phiên bản hỗ trợ.
10. **String field value phải quote thế nào?** Dùng dấu nháy kép.
11. **Boolean true có được quote không?** Không.
12. **Measurement cần escape ký tự nào?** Dấu phẩy và dấu cách.
13. **Tag key/value cần escape ký tự nào?** Dấu phẩy, dấu bằng và dấu cách.
14. **Field key cần escape ký tự nào?** Dấu phẩy, dấu bằng và dấu cách.
15. **String field value cần escape ký tự nào?** Dấu quote kép và dấu gạch chéo ngược.
16. **Timestamp mặc định của TSM thường là gì?** Nanosecond.
17. **Vì sao cần khai báo precision?** Để server không diễn giải timestamp ở đơn vị sai.
18. **InfluxDB 3 Core có precision=auto không?** Có; suy luận theo độ lớn timestamp.
19. **Field type conflict là gì?** Field được gửi với kiểu không phù hợp kiểu đã tồn tại trong phạm vi schema.
20. **InfluxDB 1.x field type có thể khác giữa các shard không?** Có; trong cùng shard thì không.
21. **InfluxDB OSS 2.x semantic field conflict thường trả status nào?** 422.
22. **OSS 2.x malformed line protocol trả status nào?** 400 và toàn request data bị từ chối.
23. **InfluxDB 1.x partial write có thể trả status nào?** 400, kèm thông báo partial write/dropped.
24. **Core /api/v3/write_lp mặc định accept_partial là gì?** true.
25. **Core accept_partial=false làm gì?** Từ chối toàn batch nếu có dòng lỗi.
26. **Core /api/v2/write có partial-write mode không?** Không; nếu một dòng lỗi thì toàn request bị từ chối.
27. **Response line_number có ích gì?** Xác định vị trí dòng bị từ chối trong request.
28. **original_line có ích gì?** Giữ nguyên dòng Line Protocol bị từ chối.
29. **dropped=n có ý nghĩa gì?** Số point bị loại được nêu trong thông báo.
30. **rejected_points ở OSS 2.x nằm ở đâu?** Measurement trong bucket _monitoring khi monitoring data được ghi.
31. **Partial write có nghĩa các dòng hợp lệ chưa ghi không?** Không; các dòng hợp lệ có thể đã queryable.
32. **Có nên retry toàn batch sau partial write không?** Không trước khi xác minh phần đã ghi.
33. **Duplicate point trong TSM được nhận diện bằng gì?** Measurement, tag set và timestamp.
34. **Field set của duplicate point được xử lý thế nào?** Hợp nhất; field trùng tên lấy giá trị mới.
35. **Vì sao không đổi timestamp khi replay?** Vì sẽ tạo point identity mới và có thể gây duplicate dữ liệu nghiệp vụ.
36. **Field số có thể nhận trạng thái offline không?** Không; dùng field trạng thái riêng.
37. **Core invalid column type cho biết gì?** Kiểu cột mong đợi và kiểu thực tế khác nhau.
38. **503 có nên retry không?** Có thể, theo Retry-After và backoff.
39. **Timeout có chứng minh server chưa ghi không?** Không; cần query xác minh.
40. **Khi nào đóng incident partial write?** Khi rejected lines đã được xử lý, dữ liệu được đối soát và lỗi không tái diễn.

## 15. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — Error messages](https://docs.influxdata.com/influxdb/v1/troubleshooting/errors/).
- [InfluxDB OSS 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Write API](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Troubleshoot issues writing data](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [InfluxDB 3 Core — v3 write_lp API and partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
- [InfluxDB 3 Core — Troubleshoot rejected writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).

**Ghi nhớ:** Trước khi retry, hãy xác định dòng nào lỗi và dòng nào đã được ghi. Line Protocol phụ thuộc chặt vào dấu phẩy, dấu cách, quote, escaping và timestamp precision. Giữ một kiểu dữ liệu ổn định cho mỗi field; tách trạng thái khỏi phép đo số. InfluxDB 1.x, OSS 2.x và Core có status code/partial-write behavior khác nhau, vì vậy luôn đọc response body và dùng đúng endpoint theo phiên bản.
