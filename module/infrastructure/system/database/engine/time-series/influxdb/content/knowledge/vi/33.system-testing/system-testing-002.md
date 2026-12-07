# Kiểm thử serialize Line Protocol, escape và chuyển đổi kiểu

## Mục tiêu và phạm vi

Line Protocol (LP) là định dạng văn bản mà InfluxDB dùng để nhận điểm dữ liệu. Một serializer đúng phải giữ nguyên ý nghĩa của metric khi chuyển measurement/table, tag, field, timestamp và kiểu dữ liệu thành từng dòng LP. Lỗi serialize thường không làm ứng dụng dừng ngay: request có thể bị từ chối, một phần batch bị loại, hoặc dữ liệu được ghi thành công nhưng mang tên hay kiểu khác dự kiến.

Bài học này xây dựng cách kiểm thử có thể lặp lại cho:

- Cấu trúc dòng và quy tắc phân tách bằng dấu phẩy, dấu bằng, khoảng trắng và newline.
- Escape ký tự đặc biệt trong measurement/table, tag key/value, field key và string field value.
- Chuyển kiểu số, Boolean, chuỗi, unsigned integer và giá trị thiếu.
- Timestamp, precision, batch serialization và tính ổn định của output.
- Khác biệt giữa InfluxDB 1.x, 2.x và 3.x khi kiểm tra schema, lỗi ghi và duplicate point.
- Kiểm thử unit, golden fixture, property/fuzz, tích hợp HTTP và pipeline Telegraf.

Phải ghi rõ phiên bản, edition và endpoint trong test report. InfluxDB OSS v1, OSS v2, Cloud TSM, InfluxDB 3 Core, Enterprise và Clustered không có cùng giới hạn schema hay hành vi ghi. Các ví dụ dùng database/bucket thử nghiệm, dữ liệu giả và token lấy từ secret store; không chạy bộ test ghi dữ liệu vào production.

## 1. Cấu trúc Line Protocol và cách parser đọc dữ liệu

Một dòng LP có dạng:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
~~~

Trong InfluxDB 3, từ “table” được dùng thay cho “measurement”; cấu trúc dòng vẫn gồm table, tag set, field set và timestamp.

Ví dụ:

~~~text
temperature,site=hcmc,device=sensor-01 value=29.5,active=true 1704074400000000000
~~~

| Thành phần | Vai trò | Quy tắc |
|---|---|---|
| Measurement/table | Tên loại điểm dữ liệu | Bắt buộc; một measurement/table trên mỗi dòng |
| Tag set | Thuộc tính định danh/phân loại | Không bắt buộc; key và value đều là chuỗi |
| Field set | Giá trị đo hoặc trạng thái | Bắt buộc; phải có ít nhất một field |
| Timestamp | Thời điểm quan sát | Không bắt buộc; nếu bỏ, server dùng thời gian UTC của host |

LP phân biệt các phần bằng **ký tự đầu tiên chưa escape**:

1. Dấu phẩy chưa escape tách measurement/table khỏi tag đầu tiên, và tách các cặp tag.
2. Dấu cách chưa escape đầu tiên tách measurement cùng tag set khỏi field set.
3. Dấu phẩy chưa escape trong field set tách các cặp field.
4. Dấu cách chưa escape thứ hai tách field set khỏi timestamp.
5. Newline (LF) phân cách các dòng, mỗi dòng là một điểm.

Khoảng trắng có ý nghĩa cú pháp. Không thêm dấu cách quanh dấu bằng hoặc dấu phẩy. Khoảng trắng bên trong string field value được phép vì giá trị chuỗi đã được đặt trong dấu nháy kép; khoảng trắng trong measurement, tag key/value và field key phải escape theo quy tắc tương ứng.

Một dòng hợp lệ cần có measurement/table và ít nhất một field. Tag set có thể rỗng. Trong InfluxDB 2.x và 3.x, tag value rỗng không được hỗ trợ; nếu không có giá trị tag, hãy bỏ tag đó khỏi dòng. Với v1, giữ test parser riêng theo phiên bản đích thay vì giả định mọi quy tắc tag rỗng giống v2/v3. Tag key, tag value, field key và string field value phân biệt chữ hoa/chữ thường.

Nguồn: [Line protocol reference v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [Line protocol v2](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [Line protocol v3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).

## 2. Kiểm thử escape theo đúng vị trí ký tự

Không có một quy tắc escape duy nhất áp dụng cho mọi thành phần. Serializer phải biết nó đang ghi measurement, tag key, tag value, field key hay string field value.

| Thành phần | Ký tự cần escape bằng dấu gạch chéo ngược | Ví dụ |
|---|---|---|
| Measurement (v1/v2) hoặc table (v3) | Dấu phẩy, khoảng trắng | sensor\ readings |
| Tag key | Dấu phẩy, dấu bằng, khoảng trắng | rack\ zone |
| Tag value | Dấu phẩy, dấu bằng, khoảng trắng | north\,west |
| Field key | Dấu phẩy, dấu bằng, khoảng trắng | note\,raw |
| String field value | Dấu nháy kép, dấu gạch chéo ngược | "fan \"A\"\\west" |

Không escape những ký tự không cần thiết. Dấu nháy kép hoặc đơn trong measurement/tag key/tag value/field key được hiểu là ký tự của tên hoặc giá trị, không phải cú pháp bao quanh tên. String field value thì phải đặt trong dấu nháy kép; dấu nháy đơn không thay thế được.

### 2.1. Ví dụ đầy đủ

Giả sử dữ liệu gốc có ý nghĩa như sau:

- Measurement: sensor readings
- Tag key rack zone, tag value north,west
- Tag key zone=code, tag value A
- Field key note,raw, string value fan "A"\west
- Field temperature là float, active là Boolean, count là integer
- Timestamp là nano giây

Dòng LP sau khi serialize:

~~~text
sensor\ readings,rack\ zone=north\,west,zone\=code=A note\,raw="fan \"A\"\\west",temperature=23.5,active=true,count=3i 1704074400000000000
~~~

Khi parse, kết quả phải khôi phục đúng tên measurement, hai tag, ba field, kiểu dữ liệu và timestamp. Nếu parser trả về rack zone thành tag value hoặc giữ nguyên dấu escape trong string, serializer hoặc parser đã làm sai.

### 2.2. Dấu gạch chéo ngược và chuỗi nhiều lớp

Dấu gạch chéo ngược vừa là ký tự dữ liệu vừa là ký tự escape. Khi serialize qua nhiều lớp, ví dụ JSON → object ứng dụng → LP → HTTP, mỗi lớp có quy tắc escape riêng.

Ví dụ một string field value có nội dung thực là:

~~~text
C:\logs\"device"
~~~

Trong LP, string cần được bao bởi dấu nháy kép và escape dấu nháy kép cùng dấu gạch chéo ngược. Nếu payload được đặt bên trong JSON hoặc literal của ngôn ngữ lập trình, cần escape thêm cho lớp bao ngoài. Hãy phân biệt:

- Giá trị chuỗi trong bộ nhớ.
- Chuỗi LP sau serialize.
- Byte payload sau khi encode UTF-8.
- Chuỗi JSON/log sau khi encode thêm một lần.

Không lấy một chuỗi đã escape cho JSON rồi gửi thẳng vào LP. Golden test nên so sánh byte payload sau cùng, còn round-trip test so sánh giá trị đã parse với object ban đầu.

Tài liệu v2/v3 mô tả cách diễn giải các nhóm dấu gạch chéo liên tiếp; đừng tự rút gọn chúng bằng replace thủ công. Dùng encoder của SDK hoặc một hàm escape riêng cho từng loại thành phần ([quy tắc escape v2](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [quy tắc escape v3](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)).

### 2.3. Newline, comment và ký tự Unicode

Newline là ranh giới giữa các điểm. LP không hỗ trợ ký tự newline thực bên trong tag value hoặc field value. Nếu dữ liệu nguồn có đoạn văn nhiều dòng, cần mã hóa thành dạng một dòng (ví dụ JSON-escaped text hoặc base64 theo hợp đồng ứng dụng) trước khi serialize. Không đưa newline thô vào giá trị rồi hy vọng parser giữ nguyên.

Dòng bắt đầu bằng dấu thăng (#) được coi là comment; parser bỏ qua nội dung còn lại của dòng đó. Nếu chuỗi dữ liệu cần bắt đầu bằng dấu thăng, hãy lưu nó trong string field value đã được quote, không đặt nó ở đầu dòng LP.

Tag value và string field value có thể chứa Unicode/emoji. Hãy kiểm thử các giá trị như Hồ Chí Minh, cảm biến áp suất hoặc 🚀; đồng thời kiểm tra byte length và UTF-8 round-trip. Đừng mặc định quy tắc đặt tên của table/key giống quy tắc của tag value: InfluxDB 3 có giới hạn tên table và column chặt hơn các phiên bản cũ.

### 2.4. Quy tắc đặt tên theo thế hệ

| Phiên bản | Ràng buộc đáng chú ý |
|---|---|
| InfluxDB 1.x | Không dùng `_field`, `_measurement` hoặc `time` làm tag/field key; các dấu nháy bao identifier được hiểu là một phần tên/key/value |
| InfluxDB 2.x | Measurement name, tag key và field key không được bắt đầu bằng dấu gạch dưới; namespace `_` dành cho hệ thống |
| InfluxDB 3 Core | Table name, tag key và field key phải bắt đầu bằng chữ cái hoặc chữ số ASCII; được dùng chữ/số, dấu gạch ngang và gạch dưới theo quy tắc tên của v3 |

Escape không biến một tên bị cấm thành tên hợp lệ. Ví dụ, nếu table name v3 không được chứa khoảng trắng theo quy tắc đặt tên của sản phẩm, việc viết my\ table không nên được coi là cách hợp lệ để né ràng buộc. Bộ test phải có kiểm tra tên theo đúng target version, không chỉ kiểm tra parser escape.

## 3. Chuyển đổi kiểu dữ liệu trong field set

Tag key và tag value luôn là chuỗi. Kiểu dữ liệu của field được biểu diễn trực tiếp trong cú pháp LP.

| Kiểu trong ứng dụng | LP | Ý nghĩa |
|---|---|---|
| Float | temperature=23.5 | Số thực IEEE-754 64-bit; numeric không có hậu tố mặc định là float |
| Float viết dạng số nguyên | temperature=23 | Vẫn được parse là float |
| Signed integer | count=23i | Số nguyên có dấu 64-bit |
| Unsigned integer | counter=23u | Số nguyên không dấu; hỗ trợ trong v2/v3 |
| Boolean | active=true | Boolean không đặt trong dấu nháy |
| String | status="running" | String field value luôn đặt trong dấu nháy kép |

Các giá trị Boolean khi ghi được hỗ trợ dưới dạng t, T, true, True, TRUE và tương tự cho false (f, F, false, False, FALSE). Serializer nên chuẩn hóa thành true hoặc false chữ thường để golden fixture dễ đọc và output nhất quán.

### 3.1. Phân biệt số nguyên-looking với integer

Hai dòng dưới đây không tạo cùng kiểu field:

~~~text
sensor count=23 1704074400000000000
sensor count=23i 1704074400000000000
~~~

Dòng thứ nhất tạo field float; dòng thứ hai tạo field integer. Nếu nghiệp vụ yêu cầu đếm gói, số lần lỗi hoặc số byte nguyên, hãy serialize đúng kiểu integer. Không tự động đổi mọi số thành chuỗi, và không dựa vào việc giá trị trông như số nguyên để đoán kiểu.

### 3.2. Signed, unsigned và giới hạn số

- Signed integer LP dùng hậu tố i và miền số nguyên có dấu 64-bit.
- Unsigned integer dùng hậu tố u trong các phiên bản hỗ trợ.
- Float là IEEE-754 64-bit; phép chuyển từ số nguyên rất lớn sang float có thể mất độ chính xác.
- Không serialize số vượt miền kiểu đích rồi hy vọng InfluxDB tự clamp hoặc tự chuyển đổi.
- Không biểu diễn số nguyên chính xác lớn dưới dạng floating-point nếu nghiệp vụ cần giữ từng bit.

InfluxDB v1 không có unsigned integer field type như v2/v3. Nếu cùng một producer gửi hậu tố u sang hệ v1, phải có chính sách chuyển đổi rõ ràng (ví dụ dùng signed integer khi giá trị nằm trong miền cho phép, hoặc string nếu cần giữ dạng văn bản). Không âm thầm ép unsigned lớn hơn giới hạn signed thành số âm.

### 3.3. String, Boolean, null và giá trị đặc biệt

- String field value phải được quote bằng dấu nháy kép; quote và backslash trong nội dung cần escape.
- Boolean không quote. active="true" là string, còn active=true là Boolean.
- LP không có literal null cho field. Nếu giá trị nguồn là null/missing, bỏ field đó khỏi field set hoặc áp dụng chính sách nghiệp vụ đã thống nhất.
- Nếu bỏ hết field, metric không tạo thành một điểm LP hợp lệ; serializer nên bỏ metric hoặc báo lỗi rõ ràng.
- Telegraf Influx serializer bỏ qua float NaN và Inf; đây là hành vi cần đưa vào integration test nếu Telegraf là producer.
- Không đổi một field có lúc là số, lúc là chuỗi theo từng bản tin. Dùng field khác hoặc chuẩn hóa kiểu tại ranh giới ingest.

Nguồn: [Line protocol v1 data types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [FAQ v2 về integer và unsigned integer](https://docs.influxdata.com/influxdb/v2/reference/faq/), [Telegraf Influx serializer](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/).

## 4. Khác biệt schema và kiểu dữ liệu giữa các thế hệ

Cú pháp LP gần giống nhau nhưng cách server kiểm tra schema và xử lý lỗi khác nhau.

| Chủ đề | InfluxDB 1.x | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Đơn vị chứa dữ liệu | Measurement trong database/RP | Measurement trong bucket | Table trong database |
| Field types | Float, signed integer, string, Boolean | Float, integer, unsigned integer, string, Boolean | Float, integer, unsigned integer, string, Boolean |
| Field type conflict | Field type không đổi trong cùng shard; có thể khác giữa shard | Schema/series conflict bị từ chối trong bucket | Schema conflict với dữ liệu hiện có; Enterprise có thể enforce explicit schema |
| Unsigned | Không có field type unsigned | Có | Có |
| Duplicate point | Field set được hợp nhất; field trùng thì giá trị ghi mới thắng | Field set được hợp nhất; field trùng thì giá trị ghi mới thắng | Duplicate identity có thể merge field set; giá trị overwrite cùng field không được bảo đảm xác định |
| Naming restrictions | Reserved tag/field keys `_field`, `_measurement`, `time` bị loại; kiểm tra identifier theo parser v1 | Measurement, tag key và field key không được bắt đầu bằng dấu gạch dưới | Tên table/column có giới hạn ký tự chặt hơn |
| Schema mode | Schema theo dữ liệu ghi, kèm quy tắc field type theo shard | Schema implicit theo bucket/series | Core dùng implicit; explicit là tính năng Enterprise |

### 4.1. InfluxDB 1.x: field type gắn với shard

Trong InfluxDB 1.x, field của một measurement không thể có kiểu khác nhau trong cùng shard, nhưng có thể khác kiểu giữa các shard. Điều này có thể khiến một lỗi producer chỉ xuất hiện sau khi dữ liệu vượt ranh giới shard hoặc khi query nhiều shard.

Ví dụ ghi float rồi ghi integer vào cùng field trong cùng shard có thể trả field type conflict. Khi kiểu khác nhau tồn tại ở các shard khác nhau, SELECT * có quy tắc chọn kiểu và có thể cần ép kiểu rõ ràng khi truy vấn.

Test hệ v1 nên tạo dữ liệu thử trong cùng shard để xác nhận conflict; không dùng timestamp xa nhau khiến hai điểm vô tình rơi vào shard khác rồi kết luận serializer đã hợp lệ. Không thay đổi retention/shard duration của môi trường production để làm test.

### 4.2. InfluxDB 2.x: kiểm tra rejected points

InfluxDB 2.x có thể từ chối điểm khi field của cùng series đổi kiểu. API write có các status quan trọng:

| HTTP status | Ý nghĩa |
|---|---|
| 204 | Toàn bộ request được ghi thành công |
| 400 | Dữ liệu sai cú pháp; toàn bộ request bị từ chối |
| 422 | Request có cấu trúc nhưng một phần hoặc toàn bộ điểm bị từ chối do lỗi ngữ nghĩa, chẳng hạn schema conflict hoặc retention |
| 503 | Server tạm thời không nhận write; xem Retry-After |

Khi gặp partial write hoặc thiếu dữ liệu, đọc message của response và kiểm tra measurement, field, kiểu nhận được, kiểu mong đợi. Trên InfluxDB Cloud TSM, có thể kiểm tra measurement rejected_points trong bucket _monitoring; không giả định cơ chế giám sát này có sẵn giống hệt trên mọi edition/OSS.

Nguồn: [Troubleshoot writes v2](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/), [Cloud TSM rejected points](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).

### 4.3. InfluxDB 3 Core và Enterprise

InfluxDB 3 Core dùng implicit schema mode: table và column được tạo từ dữ liệu ghi. InfluxDB 3 Enterprise hỗ trợ explicit schema mode; table/column phải được khai báo trước, và write sai kiểu hoặc ghi cột chưa khai báo sẽ bị từ chối. Schema mode được chọn khi tạo database và không thể chuyển qua lại sau đó. Không viết test explicit schema rồi chạy trên Core và mong nó hoạt động.

Trong Enterprise explicit schema:

- Column được khai báo là tag phải được gửi dưới dạng tag.
- Column được khai báo là field phải được gửi dưới dạng field.
- Ghi field sai kiểu trả lỗi kiểu cột không hợp lệ.
- Table hoặc column chưa khai báo bị từ chối.
- Các endpoint v1 /write, v2 /api/v2/write và v3 /api/v3/write_lp đều phải tuân thủ schema khai báo; cách xử lý phần còn lại của batch có thể khác theo endpoint.

Đặc biệt, InfluxDB 3 Core không bảo đảm lần ghi sau ghi đè ổn định giá trị field của duplicate point có cùng table, tag set và timestamp. Kết quả có thể giữ một trong các giá trị, phụ thuộc buffer, snapshot, compaction và node nhận dữ liệu. Không dùng test “ghi A rồi ghi B cùng timestamp, mong đọc lại B” làm assertion cho v3. Hãy dùng timestamp khác nhau hoặc mô hình append-only khi cần lịch sử thay đổi.

Nguồn: [Line protocol v3 Core và duplicate points](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/), [Enforce schema v3 Enterprise](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/), [Create database v3 Core](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).

## 5. Serializer Telegraf và các hành vi cần test

Telegraf dùng serializer để chuyển metric nội bộ thành định dạng đích. Output plugin quyết định nơi gửi; serializer quyết định cách định dạng. Với output tổng quát như outputs.file, outputs.http hoặc message queue, data_format = "influx" tạo LP. Output plugin dành riêng cho InfluxDB có thể dùng định dạng cố định và không cần data_format.

Ví dụ dùng file output để quan sát dòng LP trong môi trường test:

~~~toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
  influx_sort_fields = true
  influx_uint_support = false
  influx_omit_timestamp = false
~~~

Các tùy chọn cần lưu ý:

- influx_sort_fields: sắp xếp field theo thứ tự từ điển để output dễ so sánh; có chi phí hiệu năng và chủ yếu hữu ích khi debug.
- influx_uint_support: bật ghi unsigned integer dưới dạng 42u; mặc định false. Chỉ bật khi target hỗ trợ và schema hiện có chấp nhận kiểu unsigned.
- influx_omit_timestamp: nếu bật, Telegraf bỏ timestamp để server gán thời gian ingest. Điều này có thể làm mất thời điểm quan sát của metric; mặc định không nên bỏ timestamp nếu nghiệp vụ cần event time.
- Float NaN hoặc Inf bị bỏ qua; tag có key hoặc value rỗng cũng bị bỏ qua.

Trong test pipeline, kiểm tra số metric đầu vào so với số dòng output và ghi nhận metric nào bị bỏ. Nếu serializer bỏ một metric vì tag rỗng hoặc giá trị float đặc biệt, không nhầm đó là lỗi mạng hay InfluxDB từ chối write.

Nguồn: [Telegraf serialize outgoing data](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/serialize-data/), [Telegraf Influx output format](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/).

## 6. Thiết kế bộ kiểm thử serializer

Một bộ test tốt kiểm tra cả nội dung byte và ý nghĩa sau parse. Chỉ assert “không ném exception” là chưa đủ: serializer có thể tạo LP hợp cú pháp nhưng sai tên tag, sai kiểu field hoặc mất timestamp.

### 6.1. Chia test thành bốn lớp

1. **Unit test:** gọi serializer trực tiếp với một metric, kiểm tra line string, escaping, type marker và timestamp.
2. **Golden test:** so sánh output byte-for-byte với fixture đã review. Dùng canonical ordering để kết quả ổn định.
3. **Property/fuzz test:** sinh ngẫu nhiên ký tự hợp lệ và kiểm tra encode → parse khôi phục nguyên giá trị; sinh cả input không hợp lệ để bảo đảm serializer từ chối rõ ràng.
4. **Integration test:** gửi payload đến từng phiên bản InfluxDB trong môi trường cô lập, đọc lại dữ liệu và kiểm tra kiểu/giá trị/schema/response.

Tách test serializer khỏi test server. Nếu unit test thất bại, sửa encoder. Nếu unit test pass nhưng integration fail, kiểm tra endpoint, schema, quyền, phiên bản server và khác biệt API.

### 6.2. Golden fixtures nên bao phủ gì?

| Nhóm | Giá trị đầu vào | Điều cần xác nhận |
|---|---|---|
| Tên measurement/table | Chữ thường, chữ hoa, dấu gạch dưới, khoảng trắng | Quy tắc đặt tên target và escape đúng vị trí |
| Tag key/value | Dấu phẩy, dấu bằng, khoảng trắng | Parser không tách nhầm cặp tag |
| Field key | Dấu phẩy, dấu bằng, khoảng trắng | Parser nhận đúng field name |
| String field | Khoảng trắng, dấu nháy kép, backslash, Unicode, emoji | Nội dung sau parse giống hệt input |
| Float | Số nguyên-looking, số thập phân, số mũ | Không vô tình đổi thành integer hoặc string |
| Integer | Số dương, số âm, sát biên signed 64-bit | Có hậu tố i, không overflow |
| Unsigned | 0, số lớn hợp lệ | Có hậu tố u chỉ khi target hỗ trợ |
| Boolean | true/false | Không quote, parse thành Boolean |
| Timestamp | Không có timestamp, epoch ns, precision khác | Đơn vị và tham số write đồng nhất |
| Batch | Nhiều dòng, một dòng lỗi | Số dòng, thứ tự và hành vi reject đúng kỳ vọng |

Fixture phải có cả ví dụ hợp lệ và ví dụ phải bị từ chối. Đừng chỉ kiểm thử dữ liệu “đẹp” gồm chữ ASCII và số dương.

### 6.3. Test vectors mẫu

**Hợp lệ:**

~~~text
cpu,host=node-01 usage_idle=92.4,usage_user=4.2 1709572232000000000
device,enabled=true,count=12i,status="ready" 1709572232000000001
sensor,site=Hồ\ Chí\ Minh,zone=north\,west value=23.5 1709572232000000002
sensor note="fan \"A\"\\west" 1709572232000000003
~~~

**Không hợp lệ hoặc phải bị serializer loại theo policy:**

~~~text
cpu
cpu,host=node-01
cpu,host= value=1.0 1709572232000000000
cpu value="line one
line two" 1709572232000000000
cpu value=9223372036854775808i 1709572232000000000
~~~

Giải thích:

- cpu không có field set.
- cpu,host=node-01 cũng không có field set.
- Tag value rỗng không hợp lệ trên v2/v3; kiểm thử parser v1 theo đúng phiên bản target.
- Newline thực bên trong string field không được LP hỗ trợ.
- Giá trị cuối vượt miền signed 64-bit nếu serialize dưới dạng integer có dấu.

Một test harness nên assert loại lỗi mong đợi, không chỉ assert request thất bại. Với batch, ghi lại line index và response body nếu server cung cấp.

## 7. Kiểm thử round-trip và property-based

Round-trip test kiểm tra rằng object đầu vào được serialize thành LP rồi parse trở lại không đổi ý nghĩa.

Ví dụ contract:

~~~text
given: measurement="sensor readings"
       tags={"rack zone":"north,west"}
       fields={"note,raw": "fan \"A\"\\west", "count": 3}
       timestamp_ns=1704074400000000000

encode -> LP line
parse -> decoded point

assert decoded.measurement == original.measurement
assert decoded.tags == original.tags
assert decoded.fields == original.fields
assert decoded.field_types == original.field_types
assert decoded.timestamp_ns == original.timestamp_ns
~~~

Trong test thực, parser phải là parser LP độc lập hoặc parser của server/SDK, không gọi ngược cùng hàm serializer để “giải mã” chính output. Nếu encoder và decoder cùng chứa một lỗi, round-trip nội bộ có thể pass giả.

### 7.1. Các thuộc tính nên kiểm tra

- **Escape reversibility:** với mọi chuỗi hợp lệ, decode(encode(value)) trả lại đúng byte/Unicode ban đầu.
- **Delimiter safety:** ký tự comma/equals/space trong key/value không tạo thêm tag hoặc field ngoài dự kiến.
- **String safety:** quote và backslash không làm kết thúc string field sớm.
- **Type preservation:** float vẫn là float; integer vẫn là integer; Boolean không thành string; tag value vẫn là string.
- **Timestamp preservation:** epoch sau parse bằng epoch gốc theo precision request.
- **Deterministic serialization:** cùng object và cùng options tạo cùng byte output; thứ tự tag/field được canonicalize nếu ứng dụng cần golden test ổn định.
- **Invalid input rejection:** newline trong value, tên không hợp lệ, tag rỗng, số overflow hoặc field set rỗng phải được từ chối/loại theo policy.
- **UTF-8 preservation:** Unicode và emoji không bị đổi dấu, mất byte hoặc normalize ngoài ý muốn.

Fuzz generator nên tập trung vào dấu phẩy, dấu bằng, khoảng trắng, dấu nháy kép, backslash, ký tự Unicode, chuỗi rỗng, chuỗi rất dài, ký tự điều khiển và các tổ hợp backslash liên tiếp. Riêng newline trong tag/field value là input không hỗ trợ; test phải xác nhận serializer từ chối hoặc mã hóa theo policy ứng dụng trước khi tạo LP.

### 7.2. Kiểm tra output nhiều dòng

Khi serialize một batch, assert:

- Số dòng output bằng số metric hợp lệ được phát ra, sau khi áp dụng các rule loại bỏ.
- Mỗi dòng có tối đa hai delimiter whitespace chưa escape ở vị trí cấu trúc.
- Newline chỉ xuất hiện làm ranh giới giữa các điểm.
- Không có dòng trắng ngoài ý muốn.
- Timestamp có mặt nếu policy yêu cầu event time.
- Không có dấu phẩy hoặc dấu cách thừa làm thay đổi cách parse.
- Mọi dòng dùng cùng precision nếu gửi chung một write request.

Không dựa vào thứ tự field để xác định dữ liệu nếu server không yêu cầu. Nếu cần snapshot ổn định, sắp xếp tag/field trong serializer hoặc bật tùy chọn sort dành cho debug; test riêng việc sort để tránh làm tăng chi phí ở đường ghi production.

## 8. Kiểm thử chuyển đổi kiểu ở ranh giới ứng dụng

Serializer thường nhận dữ liệu từ JSON, struct, ORM, Telegraf metric hoặc message queue. Kiểu trong nguồn có thể khác kiểu LP.

| Kiểu nguồn | Quyết định serialize | Lỗi cần bắt |
|---|---|---|
| JSON number 25 | Float hay integer theo schema ứng dụng | Tự động đoán khiến cùng field đổi kiểu giữa các message |
| JSON string "25" | String field hoặc tag string | Parse chuỗi số thành numeric ngoài ý muốn |
| JSON boolean | Boolean field | Quote thành "true" |
| JSON null | Bỏ field hoặc policy rõ ràng | Serialize thành string "null" |
| Timestamp milliseconds | Chọn precision ms hoặc đổi sang ns một lần | Nhân/chia sai hệ số |
| Unsigned 64-bit | Dùng u nếu target hỗ trợ | Tràn signed hoặc gửi vào v1 |
| Float NaN/Inf | Reject, filter hoặc policy riêng | Telegraf bỏ giá trị mà không được test phát hiện |

Quyết định kiểu phải nằm ở một lớp mapping có thể kiểm thử. Ví dụ, temperature luôn là float; packet_count luôn là integer; online luôn là Boolean; device_id luôn là tag string. Không để một field lúc là 1, lúc là "1" tùy message hoặc ngôn ngữ runtime.

Nếu nghiệp vụ thật sự cần thay đổi kiểu, tạo field mới (ví dụ temperature_text) hoặc thực hiện schema migration có kế hoạch. Đừng dựa vào việc đổi kiểu ở shard mới của InfluxDB 1.x; query nhiều shard có thể trả kiểu tổng hợp khác mong đợi. Trong v2/v3, schema conflict có thể khiến điểm bị reject.

## 9. Integration test theo API và phiên bản

Chạy test trên instance tạm hoặc database/bucket riêng. Mỗi test run nên có ID duy nhất, measurement/table riêng hoặc tag nhận diện test, timestamp cố định và dữ liệu có thể xóa sau khi hoàn tất.

### 9.1. Ma trận kiểm thử

| Kiểm tra | v1.x | v2.x | v3 Core | v3 Enterprise |
|---|---|---|---|---|
| Parse escape và Unicode | Có | Có | Có | Có |
| Float/int/string/Boolean | Có | Có | Có | Có |
| Unsigned integer | Không | Có | Có | Có |
| Timestamp/precision API | /write | /api/v2/write | /api/v3/write_lp và compatibility | Native và compatibility |
| Field type conflict | Cùng shard | Bucket/series schema | Database/table schema | Implicit hoặc explicit schema |
| Undeclared column | Schema-on-write | Schema-on-write | Implicit schema | Explicit schema có thể reject |
| Duplicate overwrite | Field union, field trùng dùng giá trị ghi mới | Field union, field trùng dùng giá trị ghi mới | Không bảo đảm overwrite deterministic | Kiểm tra đúng engine/version |
| Error response | Parse/type errors | 400/422 và response body | 400/204, có thể partial theo API/options | Schema rejection và partial semantics theo endpoint |

Không chạy một assertion chung cho tất cả phiên bản. Ví dụ, unsigned integer không thể được mong đợi hoạt động trên v1; duplicate overwrite không được coi là deterministic trên v3 Core.

### 9.2. Luồng integration test

1. Tạo database/bucket test và token chỉ có quyền cần thiết.
2. Gửi một payload hợp lệ với measurement/table, tag, field string, numeric, Boolean và timestamp cố định.
3. Xác nhận HTTP response và body; lưu status, message, line index nếu có.
4. Query lại dữ liệu bằng ngôn ngữ tương ứng: InfluxQL cho v1, Flux/InfluxQL cho v2, SQL/InfluxQL cho v3.
5. So sánh tên, tag, field, kiểu, giá trị và timestamp với fixture.
6. Gửi payload lỗi có kiểm soát vào database test để xác nhận server từ chối đúng nguyên nhân.
7. Kiểm tra batch có nhiều dòng để xác định điểm nào được ghi và điểm nào bị reject theo semantics của endpoint.
8. Xóa dữ liệu/database test sau khi lưu artifact cần thiết.

Trong InfluxDB 2.x, ghi thành công thường trả 204; malformed LP trả 400; semantic rejection như field type conflict có thể trả 422 với thông tin partial write. Trong InfluxDB 3 Core, đọc message/danh sách line bị reject của response 400; không mặc định mọi endpoint có cùng partial-write semantics. Với Enterprise explicit schema, test riêng cột chưa khai báo và field gửi nhầm thành tag hoặc ngược lại.

### 9.3. Query readback phải kiểm tra kiểu, không chỉ giá trị

Nếu chỉ so sánh số hiển thị, 23, 23.0 và "23" có thể bị coi nhầm là giống nhau. Test phải xác nhận:

- Field type được lưu như dự kiến.
- Numeric không bị stringify.
- Boolean không bị quote.
- Timestamp có precision đúng.
- Tag vẫn là chuỗi và xuất hiện ở đúng cột.
- Field bị bỏ do null/NaN/Inf được ghi nhận trong test report.
- Duplicate point được đánh giá theo đúng semantics của target.

## 10. Kiểm thử duplicate point và tính lặp an toàn

InfluxDB xác định một điểm bằng measurement/table, tag set và timestamp. Hai lần ghi cùng identity có thể hợp nhất field set.

Trong InfluxDB 1.x/2.x, field set của điểm cũ và mới được union; nếu cùng field xuất hiện ở cả hai, giá trị của lần ghi mới được dùng. Đây là hành vi hữu ích nhưng có nghĩa một retry không đúng cách có thể thay đổi dữ liệu nếu payload mới khác payload ban đầu.

Trong InfluxDB 3 Core, không dựa vào thứ tự request để bảo đảm lần ghi cuối thắng khi hai point có cùng identity và field. Giá trị được giữ có thể không xác định. Thiết kế test cho v3 nên dùng timestamp khác nhau hoặc append-only event; không dùng duplicate overwrite để giả lập last-value wins.

Các test nên gồm:

- Ghi lại cùng identity và cùng field với giá trị giống nhau: xác nhận hành vi idempotent của pipeline theo phiên bản.
- Ghi cùng identity nhưng field set bổ sung: kiểm tra merge field set nếu target hỗ trợ.
- Ghi cùng identity với giá trị field xung đột: chỉ assert hành vi đã được tài liệu bảo đảm cho phiên bản; với v3 Core không assert giá trị cuối.
- Retry sau timeout: query xác nhận không nhân đôi theo identity, nhưng cũng không dựa vào overwrite để sửa sai dữ liệu.
- Nếu cần lịch sử trạng thái, dùng append-only record với timestamp mới hoặc trường change timestamp, không dùng một timestamp cố định để ghi đè trạng thái.

Nguồn: [FAQ duplicate points v1](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/), [FAQ v2](https://docs.influxdata.com/influxdb/v2/reference/faq/), [duplicate points v3 Core](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).

## 11. Chẩn đoán lỗi serializer và write API

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| unable to parse hoặc bad timestamp | Thiếu field set, sai whitespace, timestamp quote hoặc sai định dạng | Xem dòng LP đầu tiên bị lỗi và vị trí delimiter |
| Tag bị tách thành nhiều tag | Quên escape comma hoặc equals | Kiểm tra tag key/value sau serialize |
| Field string bị cắt hoặc parse lỗi | Quote/backslash không escape đúng | So sánh byte payload và string gốc |
| Dữ liệu có tên kèm dấu quote | Đã quote measurement/tag/key như cú pháp bao ngoài | Bỏ quote không cần thiết; escape đúng ký tự |
| field type conflict | Cùng field bị gửi nhiều kiểu | Kiểm tra mapping, suffix i/u, schema cũ |
| Một phần batch không có dữ liệu | Rejected points, NaN/Inf hoặc tag rỗng bị serializer bỏ | Đọc response body, rejected_points và log serializer |
| Unsigned bị thành integer có dấu | Telegraf influx_uint_support chưa bật hoặc target không hỗ trợ | Kiểm tra config và target version |
| Ghi thành công nhưng không query thấy điểm | Sai database/bucket, measurement/table, timestamp hoặc retention | Query metadata và time range rộng có giới hạn |
| Ghi lại cùng timestamp nhưng giá trị không đổi như mong đợi trên v3 | Duplicate overwrite không deterministic | Dùng timestamp mới hoặc append-only model |
| Telegraf output thiếu timestamp | influx_omit_timestamp bật | Kiểm tra serializer config |

### 11.1. Thu thập bằng chứng khi lỗi xảy ra

Lưu lại:

- Raw input metric đã loại secret.
- LP payload chính xác trước khi gửi.
- Byte encoding/line ending và số dòng.
- Endpoint, version, database/bucket và precision.
- HTTP status, response body, request ID và thời gian.
- Kết quả query readback và field types.
- Telegraf version, output plugin, serializer options và log.
- Schema mode, field/tag definitions và lịch sử thay đổi schema nếu target hỗ trợ.

Không chỉ lưu exception của ứng dụng. Một response 204 trên dịch vụ ghi bất đồng bộ không phải lúc nào cũng chứng minh mọi điểm cuối cùng đã được chấp nhận; cần query readback hoặc kiểm tra rejected-point telemetry tùy sản phẩm.

## 12. Quy trình đưa test vào CI

1. **Định nghĩa contract:** measurement/table, tag key/value, field name/type, timestamp unit và null policy.
2. **Tạo golden fixtures:** mỗi fixture có object đầu vào, LP byte mong đợi và expected parsed point.
3. **Chạy unit test:** kiểm tra escaping, type conversion, timestamp và invalid input.
4. **Chạy fuzz/property test:** random special characters, Unicode, backslash sequences, numeric boundaries và batch sizes.
5. **Chạy integration test:** matrix các phiên bản/edition được sản phẩm hỗ trợ; không gộp behavior khác nhau thành một assertion.
6. **Chạy Telegraf pipeline test:** xuất serializer ra stdout/file và so sánh với fixture.
7. **Lưu artifact:** LP payload, test report, response body đã sanitize, query readback và phiên bản server/client.
8. **Đặt regression gate:** mọi thay đổi SDK, Telegraf, schema hoặc InfluxDB version phải chạy lại bộ test tương ứng.

Golden test nên tập trung vào semantics và byte output. Nếu serializer được phép sắp xếp tag/field khác nhau mà server vẫn parse như nhau, có thể canonicalize trước khi so sánh. Nhưng không canonicalize bằng cách thay chuỗi tùy tiện; chỉ sắp xếp các cặp tag/field đã parse hoặc dùng serializer có option xác định.

## 13. Ví dụ thực hành: kiểm tra metric cảm biến

Một producer gửi metric sau:

- Measurement: sensor
- Tags: site=hcmc, device_id=thermo-01
- Fields: temperature float, sample_count integer, online Boolean, note string
- Timestamp: epoch nano giây cố định trong fixture

Payload mong đợi:

~~~text
sensor,device_id=thermo-01,site=hcmc temperature=29.5,sample_count=7i,online=true,note="calibrated \"A\"" 1704074400000000000
~~~

Test theo thứ tự:

1. Kiểm tra serializer sinh đúng dấu phẩy, dấu cách, dấu bằng và quote.
2. Parse lại payload, so sánh tag và field với object nguồn.
3. Xác nhận temperature là float, sample_count là integer, online là Boolean, note là string.
4. Gửi lên database test với endpoint đúng phiên bản và precision tường minh.
5. Query lại bằng API phù hợp và so sánh timestamp.
6. Gửi fixture có string chứa newline để xác nhận serializer reject hoặc áp dụng encoding policy trước LP.
7. Gửi fixture có sample_count đổi từ integer sang string để kiểm tra type conflict theo schema/edition.
8. Gửi hai điểm cùng timestamp với payload khác nhau: test v1/v2 merge theo tài liệu; test v3 Core không giả định lần ghi cuối thắng.
9. Ghi lại mọi điểm bị serializer bỏ, request bị reject và query readback.

Kết quả chỉ được đánh dấu PASS khi byte payload hợp lệ, kiểu dữ liệu đúng, server chấp nhận theo semantics dự kiến và dữ liệu đọc lại khớp fixture.

## 14. Checklist hoàn tất

- [ ] Cấu trúc LP đúng: measurement/table, tag set, field set, timestamp.
- [ ] Không thiếu field set; tag value rỗng bị loại trên v2/v3 và có test parser riêng cho v1.
- [ ] Escape đúng theo từng loại thành phần.
- [ ] Không có newline thô bên trong tag/field value.
- [ ] String field value có quote kép và escape quote/backslash.
- [ ] Boolean không bị quote; integer có hậu tố đúng; unsigned chỉ dùng ở target hỗ trợ.
- [ ] Null, NaN, Inf và metric không có field có policy rõ ràng.
- [ ] Timestamp và precision request khớp nhau.
- [ ] Tên measurement/table/key hợp lệ theo đúng version.
- [ ] Type conflict được kiểm tra với schema hiện có.
- [ ] Duplicate point được kiểm tra theo semantics từng thế hệ.
- [ ] Golden, round-trip, fuzz và integration test có kết quả lưu được.
- [ ] Telegraf serializer options được kiểm tra nếu pipeline sử dụng Telegraf.
- [ ] Không dùng credential production hoặc ghi test vào dữ liệu production.

## Tài liệu tham khảo chính thức

- [InfluxDB 1.x: Line protocol tutorial](https://docs.influxdata.com/influxdb/v1/write_protocols/line/)
- [InfluxDB 1.x: Line protocol reference và field types](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [InfluxDB 1.x: Frequently asked questions về field type và duplicate points](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/)
- [InfluxDB 2.x: Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 2.x: Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/)
- [InfluxDB 2.x: FAQ về integer, unsigned và duplicate points](https://docs.influxdata.com/influxdb/v2/reference/faq/)
- [InfluxDB 3 Core: Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core: Troubleshoot write data](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/)
- [InfluxDB 3 Core: Create database và schema mode](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
- [InfluxDB 3 Enterprise: Enforce explicit schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/)
- [Telegraf: Serialize outgoing data](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/serialize-data/)
- [Telegraf: InfluxDB line protocol output format](https://docs.influxdata.com/telegraf/v1/data_formats/output/influx/)

