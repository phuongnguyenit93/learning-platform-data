# Đọc log có cấu trúc và mở chi tiết từng bản ghi

## 1. Mục tiêu bài học

Trong chương **Hiển thị log** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp người vận hành đọc logs từ Loki hoặc data source tương thích, đối chiếu với metrics từ Prometheus và traces từ Tempo. Khi một panel chứa hàng nghìn dòng log, người trực cần trả lời nhanh: **bản ghi nào phản ánh lỗi, nó thuộc service/môi trường nào, các trường dữ liệu nói gì, và có thể lần tiếp đến trace liên quan hay không?**

Log dạng văn bản tự do có thể đọc bằng mắt nhưng khó lọc chính xác. Log có cấu trúc (structured log) lưu sự kiện dưới dạng các trường có tên và kiểu dữ liệu rõ ràng, thường là JSON hoặc logfmt. Grafana Logs visualization có thể hiển thị dòng log, timestamp, mức độ nghiêm trọng, labels và các trường được phát hiện; người xem mở **Log details** để xem một bản ghi riêng, lọc theo field, thống kê giá trị và tiếp tục điều tra.

Sau bài học, người học có thể:

1. Phân biệt **log line**, **indexed labels**, **parsed fields** và **structured metadata** trong Loki.
2. Thiết kế log JSON/logfmt có timestamp, severity, service, event, message, duration và trace context.
3. Chọn label có cardinality thấp; tránh đưa trace ID, request ID hoặc user ID thành indexed labels.
4. Dùng LogQL stream selector, parser JSON/logfmt, field filters và formatter để tìm đúng bản ghi.
5. Cấu hình Logs visualization: timestamp, log level, wrap lines, prettify JSON, displayed fields, highlighting và log details.
6. Mở một log record, đọc raw line, labels, parsed fields, structured metadata, copy dữ liệu và dùng positive/negative filters.
7. Dùng thống kê field, Log Context và data links để mở rộng từ một dòng log sang nhóm log hoặc trace liên quan.
8. Chẩn đoán log thiếu field, parser error, timestamp sai, No data, nhầm môi trường và truy vấn quá rộng.

> **Phạm vi:** tên labels, JSON fields và truy vấn dưới đây là ví dụ. Chúng chỉ hoạt động nếu ứng dụng đã phát log theo schema tương ứng và Loki/Grafana được cấu hình phù hợp. Tên nút và cách bố trí Log Details có thể khác theo phiên bản Grafana và data source.

## 2. Một bản ghi log có cấu trúc gồm những gì?

Một log record mô tả **một sự kiện** xảy ra trong hệ thống. Với ứng dụng HTTP, một bản ghi có thể chứa:

- **Timestamp:** thời điểm sự kiện xảy ra, có timezone hoặc chuẩn hóa UTC.
- **Severity / level:** mức độ như debug, info, warn, error, fatal.
- **Service identity:** service, environment, namespace, version hoặc instance.
- **Event name:** tên sự kiện ổn định để nhóm và tìm kiếm.
- **Message:** câu mô tả ngắn, dễ đọc.
- **Attributes:** status code, route template, duration, retry count, dependency.
- **Trace context:** trace ID và span ID nếu sự kiện gắn với một distributed trace.
- **Error details:** loại lỗi và stack trace khi cần, với chính sách dữ liệu phù hợp.

### 2.1. Ví dụ một JSON log record

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "message": "Payment provider did not respond before deadline",
  "http": {
    "method": "POST",
    "route": "/checkout",
    "status_code": 503
  },
  "duration_ms": 840,
  "retry_count": 1,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "error": {
    "type": "UpstreamTimeout",
    "message": "authorization deadline exceeded"
  }
}
~~~

Đây là **dữ liệu minh họa**. Cấu trúc lồng nhau giúp phân biệt HTTP fields, duration và error details. Timestamp có hậu tố Z biểu thị UTC; duration có tên đơn vị trong field để tránh nhầm milliseconds với seconds.

Khi Grafana/Loki parse JSON, các trường lồng nhau có thể được flatten thành tên như `http_status_code`. Tên field hiển thị thực tế phụ thuộc parser và cấu trúc JSON; hãy xem **Log details** thay vì đoán.

### 2.2. Một event trên một dòng

Đối với log JSON gửi qua pipeline thông thường, nên giữ **mỗi sự kiện trên một dòng** (newline-delimited JSON). Ví dụ:

~~~text
{"timestamp":"2026-12-08T03:15:22.481Z","level":"error","service":"checkout","event":"payment_authorization_failed","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"provider timeout"}
{"timestamp":"2026-12-08T03:15:23.014Z","level":"info","service":"checkout","event":"retry_scheduled","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","message":"retry scheduled"}
~~~

JSON nhiều dòng hoặc stack trace nhiều dòng có thể bị tách thành các log entries riêng nếu collector không ghép multiline đúng cách. Hãy cấu hình pipeline để một event được lưu thành một record nhất quán, đồng thời kiểm tra timestamp và nội dung sau khi ingest.

## 3. Phân biệt labels, parsed fields và structured metadata

Đây là khác biệt quan trọng nhất khi dùng Loki. Một dòng log có thể có **ba lớp thông tin** với cách lưu trữ và truy vấn khác nhau.

| Thành phần | Đến từ đâu? | Có được index như stream labels? | Ví dụ |
|---|---|---|---|
| **Indexed labels** | Collector/agent gắn vào log stream khi ingest | Có; dùng để xác định stream và thu hẹp dữ liệu | service_name, environment, cluster |
| **Parsed fields** | Loki parse từ nội dung log khi query, ví dụ pipeline JSON | Không; được trích xuất ở query time | status_code, duration_ms, trace_id |
| **Structured metadata** | Collector/OTel pipeline gắn metadata riêng với log record | Không được index như stream labels; có thể lọc trong pipeline | pod, process_id, trace_id |

**Raw log line** vẫn là nội dung gốc của bản ghi. Parse hoặc format query có thể thay đổi cách hiển thị/kết quả trả về, nhưng không viết lại bản log đã lưu trong Loki.

### 3.1. Indexed labels: ít, ổn định và cardinality thấp

Labels thường dùng để chọn stream ngay từ đầu:

~~~text
{service_name="checkout", environment="prod", cluster="cluster-a"}
~~~

Loki index labels để tìm nhanh các log streams. Nên chọn labels có tập giá trị hữu hạn và ổn định:

- service hoặc app.
- environment.
- cluster, region, namespace khi phạm vi được kiểm soát.
- job hoặc component.
- một số mức log nếu collector gắn label và số giá trị thấp.

Không nên biến mọi field thành indexed label. Các giá trị thay đổi gần như mỗi request như trace ID, request ID, session ID, user ID hoặc URL có ID động tạo cardinality cao, làm index phình to và truy vấn tốn kém.

### 3.2. Parsed fields: lấy thuộc tính từ nội dung log

Ví dụ JSON line có field status_code và duration_ms. Khi chạy:

~~~logql
{service_name="checkout", environment="prod"}
| json
| status_code >= 500
| duration_ms > 500
~~~

Loki trước tiên chọn stream theo indexed labels, sau đó parser JSON trích xuất field ở query time rồi lọc các record phù hợp. Field parser không biến status_code thành indexed label lưu trữ lâu dài.

Đây là lựa chọn hữu ích khi cần lọc thuộc tính phong phú nhưng không muốn tăng cardinality của index. Tuy nhiên parser có chi phí; nên thu hẹp stream selector trước khi parse.

### 3.3. Structured metadata: metadata riêng không nằm trong log line

Structured metadata cho phép gắn các thuộc tính với record mà không đưa chúng vào indexed labels hoặc nội dung log. Đây là lựa chọn phù hợp với metadata có cardinality cao nhưng thường cần truy vấn, chẳng hạn pod name, process ID hoặc trace ID.

Điều kiện quan trọng của Loki hiện hành:

- Structured metadata cần **chunk format V4**, tương ứng **schema version từ 13 trở lên**.
- Cần **TSDB index type**; không được hỗ trợ với storage/index kiểu boltdb-shipper đã deprecated.
- Cấu hình Loki cần cho phép allow_structured_metadata; khi ingest OTLP, structured metadata là thành phần cần thiết.

Không tự bật tính năng này trên một cluster đang chạy mà chưa kiểm tra schema, index, phiên bản và kế hoạch migration. Nếu Loki chưa hỗ trợ, hãy dùng cách ingest/parser tương thích hoặc nâng cấp theo quy trình quản trị.

Khi structured metadata đã được ingest, có thể lọc trong pipeline:

~~~logql
{service_name="checkout"}
| trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Ở đây trace_id là structured metadata theo giả định của ví dụ, không phải indexed stream label. Nếu trace ID nằm trong JSON body thay vì structured metadata, cần parse JSON trước rồi lọc field tương ứng.

### 3.4. Chọn nơi lưu thông tin

| Thuộc tính | Vị trí thường phù hợp | Lý do |
|---|---|---|
| service, environment | Indexed labels | Giá trị ít thay đổi, cần lọc thường xuyên |
| namespace, cluster | Indexed label hoặc structured metadata tùy kiến trúc | Phụ thuộc số lượng và cách vận hành |
| pod, container ID | Structured metadata khi cardinality cao và cần truy vấn | Tránh tạo quá nhiều streams |
| trace_id, span_id | Structured metadata hoặc parsed field | Định danh gần như mỗi trace/span là duy nhất |
| status_code, duration_ms | Parsed fields hoặc structured metadata | Thuộc tính của từng event |
| message, error stack | Log line body | Nội dung chi tiết, không dùng làm label |
| user/session identifiers | Tránh index; chỉ lưu nếu có lý do và chính sách phù hợp | Cardinality và quyền riêng tư |

Không có một quy tắc duy nhất cho mọi hệ thống; lựa chọn phụ thuộc volume, cardinality, query patterns, Loki schema và pipeline ingest. Điều quan trọng là **không đánh đồng structured metadata với indexed labels**.

## 4. Thiết kế JSON và logfmt để dễ đọc

### 4.1. JSON: phù hợp khi có nhiều field lồng nhau

JSON phù hợp khi ứng dụng cần schema rõ, kiểu dữ liệu có thể parse và nhiều thuộc tính. Một số quy tắc:

1. Dùng tên field ổn định, không đổi theo từng release nếu không cần thiết.
2. Dùng timestamp chuẩn hóa có offset hoặc UTC; không ghi giờ địa phương mơ hồ.
3. Giữ level, service, event, message nhất quán.
4. Dùng số cho duration/status/count khi có thể, không stringify tùy tiện.
5. Dùng route template thay vì URL có ID động.
6. Ghi trace ID/span ID theo quy ước được tổ chức thống nhất.
7. Không ghi password, access token, secret, session cookie hoặc dữ liệu cá nhân không cần thiết.
8. Tránh stack trace quá lớn trong metadata; dùng field/error event có chính sách giới hạn kích thước.

### 4.2. Logfmt: dạng key=value dễ đọc

Một bản ghi logfmt:

~~~text
timestamp="2026-12-08T03:15:22.481Z" level=error service=checkout environment=prod event=payment_authorization_failed status_code=503 duration_ms=840 trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="provider timeout"
~~~

Logfmt có thể dễ đọc bằng mắt và thuận tiện cho parser logfmt. JSON thường phù hợp hơn nếu cần object lồng nhau; logfmt đơn giản hơn khi field phẳng. Chọn một định dạng nhất quán cho một pipeline, tránh trộn key naming và timestamp formats tùy ý.

### 4.3. Structured log không có nghĩa mọi giá trị đều thành label

Một JSON log có thể chứa 30 field, nhưng không nên tạo 30 indexed labels. Structured logging giúp **nội dung có thể phân tích**; Loki label strategy quyết định **cách index stream**. Hai khái niệm bổ sung cho nhau, không phải một.

### 4.4. Severity cần có quy ước rõ

Thống nhất các giá trị như debug, info, warn, error, fatal và tránh biến thể khó phân loại như ERR, Error, critical-error nếu không có mapping. Grafana có thể phát hiện mức log từ field/label hoặc nội dung, nhưng kết quả không phải lúc nào cũng đúng nếu ứng dụng ghi mức độ tùy ý.

Nên có field level tường minh và kiểm tra Log Details để xác nhận Grafana/Loki phát hiện đúng. Giá trị không nhận diện được có thể hiện unknown; không nên suy ra một record là info chỉ vì nó không có màu đỏ.

## 5. Ingest logs vào Loki: chuẩn hóa trước khi hiển thị

Một đường đi phổ biến:

~~~mermaid
flowchart LR
    A[Ứng dụng<br/>JSON / logfmt] --> B[Grafana Alloy / OTel Collector / Agent]
    B --> C[Parse timestamp và severity]
    C --> D[Chọn indexed labels có cardinality thấp]
    D --> E[Structured metadata nếu Loki hỗ trợ]
    E --> F[Loki]
    F --> G[Grafana Explore / Logs panel]
    G --> H[Log Details / filter / trace links]
~~~

Trước khi truy vấn, kiểm tra:

- Collector đang đọc đúng file/stdout/socket và không bỏ dòng.
- Timestamp được parse đúng; tránh dùng thời gian ingest thay thời gian sự kiện mà không ghi nhận.
- Multiline stack trace được ghép theo một record nếu cần.
- Labels ổn định, không chứa ID động.
- Structured metadata được gửi theo đúng cấu hình Loki.
- Retention, tenant và quyền truy vấn phù hợp.

**Grafana không sửa lỗi ingest.** Nếu timestamp đã bị parse sai ở collector, đổi timezone trong Logs panel chỉ đổi cách hiển thị hoặc không sửa được dữ liệu gốc. Cần sửa pipeline và xác minh bằng raw record.

## 6. LogQL: chọn stream rồi parse và lọc field

LogQL log query có hai phần:

~~~text
{stream selector} | log pipeline
~~~

**Stream selector** là bắt buộc và dùng labels đã index để giới hạn log streams. **Pipeline** tùy chọn, có thể parse, lọc, định dạng hoặc giữ/bỏ field.

### 6.1. Chọn stream bằng indexed labels

~~~logql
{service_name="checkout", environment="prod"}
~~~

Selector này phù hợp khi Loki có đúng labels service_name và environment. Nếu pipeline dùng tên khác như app hoặc deployment_environment, phải thay bằng tên thật.

Có thể dùng matcher regex:

~~~logql
{service_name=~"checkout|payments", environment="prod"}
~~~

Không bắt đầu bằng selector quá rộng như {} khi không có giới hạn thời gian/volume phù hợp; query có thể đọc lượng log rất lớn.

### 6.2. Parse JSON

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

Parser json không có tham số cố gắng trích xuất các thuộc tính JSON hợp lệ. Các thuộc tính lồng nhau có thể được flatten bằng dấu gạch dưới, ví dụ http.status_code thành http_status_code. Array có thể bị bỏ qua tùy parser behavior.

Nếu muốn đặt tên field tường minh:

~~~logql
{service_name="checkout"}
| json status="level", code="http.status_code", trace_id="trace_id"
| code >= 500
~~~

Kiểu dữ liệu và tên extracted field cần được kiểm tra với kết quả thực. Nếu parser không trích xuất được, filter tiếp theo có thể trả No data hoặc phát sinh parser error.

### 6.3. Parse logfmt

~~~logql
{service_name="checkout"}
| logfmt
| level="error"
| status_code >= 500
~~~

Dùng parser logfmt khi nội dung là chuỗi key=value. Không áp dụng parser JSON cho logfmt hoặc ngược lại; nếu pipeline có nhiều định dạng, cần chuẩn hóa ở collector hoặc phân tách query rõ ràng.

### 6.4. Lọc text trước hay parse trước?

Với stream đã giới hạn:

~~~logql
{service_name="checkout", environment="prod"}
|= "timeout"
| json
| status_code >= 500
~~~

Toán tử |= lọc chuỗi con trong log line trước khi parse. Cách này có thể giảm số record cần parse khi chuỗi tìm kiếm chọn lọc tốt. Tuy nhiên từ khóa timeout có thể xuất hiện trong message bình thường; kết hợp với field filters để xác định sự kiện chính xác.

### 6.5. Parser errors và field filters

Khi parser không xử lý được một dòng, Loki có thể gắn label lỗi parser __error__. Có thể loại record parse lỗi khi mục tiêu là dữ liệu đã parse:

~~~logql
{service_name="checkout"}
| json
| __error__=""
| status_code >= 500
~~~

Không loại parser errors một cách vô điều kiện nếu mục tiêu là **điều tra chính những dòng log lỗi định dạng**. Trong trường hợp đó, tạo query riêng để xem record không parse được và sửa producer/collector.

### 6.6. Format lại dòng log để đọc nhanh

~~~logql
{service_name="checkout"}
| json
| line_format "{{.level}} {{.event}} status={{.http_status_code}} duration={{.duration_ms}}ms: {{.message}}"
~~~

line_format thay đổi **nội dung dòng kết quả trả về**, không ghi lại raw log trong Loki. Giữ các trường cần điều tra trong Log Details hoặc query riêng; nếu formatter loại bỏ context quan trọng, người xem có thể mất dấu vết.

## 7. Mở Logs visualization trong Grafana

Có hai nơi thường dùng để đọc logs:

- **Explore:** truy vấn ad hoc, thử LogQL, thay đổi time range, xem kết quả và điều tra một sự cố.
- **Logs panel trong dashboard:** hiển thị logs của một phạm vi đã thiết kế, thường đi cùng metrics và variables để theo dõi một service.

### 7.1. Tạo panel Logs

1. Mở dashboard lab và chọn **Add visualization** hoặc thêm panel theo giao diện phiên bản.
2. Chọn Loki data source.
3. Viết LogQL stream selector giới hạn service_name, environment và time range.
4. Chọn visualization **Logs**.
5. Kiểm tra log order, timestamp, severity và số lượng dòng.
6. Lưu panel với title nói rõ service, môi trường và loại log.

Ví dụ query:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level=~"warn|error"
~~~

Query này chỉ phù hợp nếu JSON field level tồn tại và được parse đúng. Nếu level đã là indexed label thì có thể lọc trong selector; không lặp lại một filter field với ý nghĩa khác.

### 7.2. Chọn hiển thị timestamp

Logs visualization có tùy chọn **Show timestamps**. Trong một số giao diện, mặc định có thể tắt cột thời gian để tiết kiệm chỗ. Với điều tra sự cố, thường nên bật timestamp và chọn độ chính xác phù hợp:

- **Milliseconds** cho phần lớn ứng dụng web.
- **Nanoseconds** nếu nguồn thực sự cung cấp độ chính xác ấy và cần phân biệt các sự kiện rất gần nhau.

Không hiển thị nanoseconds nếu producer chỉ ghi đến milliseconds; thêm chữ số không tạo thêm độ chính xác thật.

### 7.3. Wrap lines và Prettify JSON

- **Wrap lines:** bật để dòng dài xuống dòng thay vì bị cắt ngang; hữu ích khi đọc message/error.
- **Prettify JSON:** định dạng lại JSON để dễ đọc, chỉ có tác dụng với JSON logs.
- **Font size:** chọn Default/Small theo mật độ và kích thước màn hình.
- **Logs highlighting:** tô màu cú pháp và một số thành phần để quét nhanh; có thể tắt nếu gây nhiễu.

Prettify JSON chỉ thay cách trình bày, không sửa nội dung đã ingest và không biến log text thường thành JSON hợp lệ.

### 7.4. Displayed fields và columns

Khi log JSON có nhiều field, không nên ép người xem đọc toàn bộ trong một dòng. Có thể chọn những **displayed fields** hữu ích và bật columns nếu data source/visualization hỗ trợ, ví dụ:

- service_name
- level
- event
- status_code
- duration_ms
- trace_id

Các cột giúp so sánh nhiều record nhanh hơn. Giữ raw message và Log Details để mở sâu; không hiển thị quá nhiều cột khiến panel không đọc được trên laptop.

## 8. Mở chi tiết một log record

Đây là thao tác trung tâm của bài. Trong Logs visualization hoặc Explore, người xem chọn **một dòng log cụ thể** để xem tất cả thông tin gắn với record đó.

### 8.1. Các bước mở Log Details

1. Chạy query đủ hẹp để tìm được nhóm log liên quan.
2. Xác nhận timestamp, service/environment và message của dòng cần điều tra.
3. **Nhấp vào log line** hoặc mở menu của dòng rồi chọn **Show log details** (tên có thể khác theo phiên bản).
4. Quan sát vùng **Log Details** mở rộng, có thể hiển thị inline dưới dòng hoặc trong sidebar.
5. Đọc raw log line, labels, parsed fields và structured metadata nếu nguồn trả các loại này.
6. Dùng ô tìm kiếm field/value trong Log Details để tìm thuộc tính quan trọng.
7. Đóng/thu gọn details để trở lại danh sách log.

### 8.2. Nội dung thường thấy trong Log Details

| Phần | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Log line** | Nội dung raw hoặc formatted của record | Message gốc nói gì? |
| **Indexed labels** | Nhãn xác định stream | Record thuộc service/environment/cluster nào? |
| **Parsed fields** | Field trích từ JSON/logfmt/pattern ở query time | Status, duration, route, error type là gì? |
| **Structured metadata** | Metadata được gắn riêng khi ingest | Pod, process, trace ID hoặc context nào gắn với record? |
| **Links** | Liên kết đã cấu hình cho record/field | Có thể mở trace, dashboard hoặc hệ thống khác không? |

Với Loki, giao diện có thể nhóm thông tin theo **Indexed Labels**, **Parsed fields** và **Structured Metadata**. Data source khác có thể chỉ trả một danh sách labels/fields tổng hợp. Không phải record nào cũng có đủ ba nhóm.

### 8.3. Sidebar và inline mode

Trong một số phiên bản, Log Details có thể hiển thị:

- **Inline:** phần chi tiết nằm dưới log line trong danh sách.
- **Sidebar:** phần chi tiết nằm bên cạnh danh sách, giúp giữ log list trong tầm nhìn khi đọc nhiều fields.

Có thể đổi chế độ qua control ở header của details, chẳng hạn **Anchor to the right** hoặc **Display inline**. Tên/biểu tượng phụ thuộc phiên bản. Chọn sidebar khi cần so sánh nhiều record; chọn inline khi muốn đọc tuần tự từng record trên màn hình hẹp.

### 8.4. Tìm trong fields và xem thống kê

Log Details có thể cung cấp:

- **Search field names and values:** thu hẹp danh sách field hiển thị.
- **Eye/show fields:** chọn một tập field để hiện trong danh sách logs.
- **Filter controls:** tạo điều kiện include/exclude theo field nếu data source hỗ trợ.
- **Stats icon:** xem thống kê liên quan đến field trong tập log đang hiển thị.

Thống kê field là thống kê trên **tập kết quả hiện tại** hoặc phạm vi được giao diện truy vấn, không mặc nhiên là toàn bộ lịch sử log của hệ thống. Khi đọc số liệu, luôn xem time range và query đang dùng.

## 9. Lọc theo một field từ Log Details

Khi tìm thấy một record lỗi, người vận hành thường muốn xem những log khác có cùng thuộc tính.

### 9.1. Positive filter — chỉ giữ giá trị được chọn

Ví dụ một record có:

~~~text
service_name = checkout
environment = prod
status_code = 503
error_type = UpstreamTimeout
~~~

Chọn field error_type và dùng thao tác **Include/Add to filter** (hoặc tên tương đương) để chỉ xem các record cùng loại lỗi, nếu data source hỗ trợ. Query tương ứng về ý nghĩa có thể là:

~~~logql
{service_name="checkout", environment="prod"}
| json
| error_type="UpstreamTimeout"
~~~

Nếu error_type là structured metadata, filter có thể dùng label filter stage mà không cần parser JSON. Hãy xác định field thuộc nhóm nào trước khi viết query.

### 9.2. Negative filter — loại trừ giá trị

Ví dụ loại các log health check khỏi tập kết quả:

~~~logql
{service_name="checkout", environment="prod"}
| json
| event!="health_check"
~~~

Negative filter hữu ích khi một giá trị nhiễu chiếm phần lớn logs. Nhưng hãy cẩn thận: loại một field có thể vô tình loại chính record cần điều tra nếu schema không đồng nhất hoặc field thiếu.

### 9.3. Filter thay đổi query khi data source hỗ trợ

Với Loki/Elasticsearch và các data source có hỗ trợ, Log Details có thể hiển thị field đã được đưa vào query, cho biết filter đang active. Người dùng có thể bật/tắt hoặc chuyển từ điều kiện positive sang negative. Một số data source chỉ lọc trong client hoặc không hỗ trợ cùng cách; cần xem query/Explore sau thao tác.

**Không nhầm field filter với filter theo indexed label.** Khi field là parsed field, query có thể cần parser stage trước filter. Khi field là structured metadata, có thể lọc trực tiếp trong pipeline. Khi field là indexed label, có thể đưa vào stream selector.

## 10. Field statistics và displayed fields

### 10.1. Dùng statistics để tìm pattern

Giả sử tập log checkout có field status_code. Stats có thể cho thấy số lượng/giá trị nổi bật trong tập kết quả. Từ đó người trực có thể nhận ra:

- 503 xuất hiện nhiều trong giai đoạn lỗi.
- Một error_type chỉ xuất hiện ở một route.
- Một pod có lượng lỗi khác thường.
- duration_ms có những giá trị cao bất thường.

Đây là **khả năng khám phá**, không thay thế phép tổng hợp có kiểm soát. Nếu cần tỷ lệ chính xác hoặc thống kê toàn bộ volume, nên tạo query đếm phù hợp hoặc dùng LogQL metric query/metrics backend.

### 10.2. Chọn field hiển thị trong log list

Một danh sách gọn có thể hiển thị:

| Time | Level | Service | Event | Status | Duration |
|---|---|---|---|---:|---:|
| 03:15:22.481 | error | checkout | payment_authorization_failed | 503 | 840 ms |
| 03:15:23.014 | info | checkout | retry_scheduled | — | — |

Bảng chỉ minh họa cách đọc. Grafana Logs panel có thể cho phép **Enable columns for displayed fields**; chọn fields và kiểm tra chúng đã được parser/data source trả về. Nếu field không tồn tại trong mọi record, có thể có ô trống.

### 10.3. Unique labels và common labels

Khi nhiều log lines có chung labels, cột **Unique labels** giúp hiển thị những labels khác nhau giữa các record thay vì lặp lại mọi giá trị. Có thể bật/tắt common/unique labels theo nhu cầu và khả năng UI. Điều này hữu ích khi so nhiều pod/service trong một tập log, nhưng cần tránh hiểu nhầm label bị ẩn là label không tồn tại.

## 11. Log Context: đọc những dòng xung quanh record

Một dòng lỗi hiếm khi kể hết câu chuyện. **Log Context** giúp xem các dòng trước/sau quanh một bản ghi phù hợp với query, tương tự tìm kiếm theo context window.

### 11.1. Khi nào cần Log Context?

Ví dụ dòng log:

~~~text
2026-12-08T03:15:22.481Z ERROR payment authorization timeout trace_id=...
~~~

Những dòng liền trước/sau có thể cho thấy request được nhận và bắt đầu xử lý, dependency được gọi và retry, timeout được ghi nhận, circuit breaker mở hoặc fallback được kích hoạt, rồi request trả response lỗi.

Log Context giúp đọc trình tự, nhưng **không tự chứng minh mọi dòng thuộc cùng một request**. Cần kiểm tra trace ID, request ID hoặc context fields nếu có.

### 11.2. Mở và điều chỉnh context

Trong trải nghiệm Explore/logs được hỗ trợ:

1. Mở menu của log line hoặc chọn thao tác **Show context**/Log Context.
2. Xem các dòng xung quanh record đang chọn.
3. Với Loki, mở **Log context query editor** nếu có để chỉnh query context; có thể bỏ bớt một số label filters để tìm thêm dòng lân cận.
4. Điều chỉnh **Context time window** nếu cần tìm rộng hơn quanh timestamp.
5. Nếu query ban đầu dùng parser, dùng các field filters được trích xuất khi phù hợp.
6. So sánh timestamp và trace/request context để xác định dòng nào thuộc cùng luồng xử lý.

Mở rộng context có thể trả về nhiều log hơn và tăng chi phí query. Hãy giữ time window hợp lý và không loại bỏ các label phân biệt tenant/environment khi mở rộng truy vấn.

## 12. Deduplication, order, scroll và download

Logs visualization có một số tùy chọn giúp đọc tập log lớn:

| Tùy chọn | Tác dụng | Lưu ý |
|---|---|---|
| **Order** | Newest first hoặc Oldest first | Chọn theo hướng điều tra; xác nhận chiều thời gian |
| **Deduplication: None** | Hiển thị mọi dòng trả về | Dùng khi cần kiểm tra số record và lặp |
| **Exact** | Gộp những dòng trùng chính xác theo quy tắc UI | Có thể bỏ qua khác biệt timestamp ISO |
| **Numbers** | Xem các dòng giống nhau dù khác các con số | Có thể che khác biệt latency/IP có ý nghĩa |
| **Signature** | Gộp các dòng liên tiếp có cùng cấu trúc dấu câu/khoảng trắng | Hữu ích với log lặp, nhưng không dùng để đếm sự kiện |
| **Infinite scrolling** | Cuộn xuống để yêu cầu thêm kết quả | Có thể phát sinh thêm truy vấn |
| **Show controls** | Hiện điều khiển nhảy đầu/cuối và lọc level | Hữu ích cho panel vận hành |
| **Download logs** | Tải logs dạng text/JSON/CSV tùy phiên bản | Tuân thủ quyền và chính sách dữ liệu |

**Deduplication chỉ thay đổi cách hiển thị danh sách**, không xóa record khỏi Loki. Khi cần đếm số lần xảy ra, hãy dùng query đếm phù hợp, không đếm số dòng sau dedup.

## 13. Kết nối một log record với trace và dashboard khác

Log có trace_id là điểm nối quan trọng giữa logs và traces. Khi record được mở, người dùng có thể theo trace để tìm span chậm hoặc lỗi downstream.

### 13.1. Trace context trong JSON

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "event": "payment_authorization_failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "provider timeout"
}
~~~

Tên field trace_id/span_id cần được thống nhất giữa ứng dụng, collector và Grafana. Một số pipeline OpenTelemetry sử dụng quy ước hoặc chuyển đổi tên khác; cần kiểm tra field thực tế sau ingest.

### 13.2. Data links và derived fields

Tùy data source và cấu hình Grafana, có thể tạo liên kết từ field trace ID:

- **Derived field** trong cấu hình Loki data source có thể trích xuất trace ID từ log line và tạo link tới Tempo.
- **Data link** có thể mở dashboard/Explore khác với giá trị field được truyền vào.
- **Correlations** có thể giúp nối dữ liệu khi đã cấu hình mapping và data source phù hợp.

Quy trình kiểm tra:

1. Mở một record có trace ID thực.
2. Xác nhận field xuất hiện trong Log Details hoặc được derived-field extractor nhận diện.
3. Bấm link, kiểm tra Tempo data source UID/tenant.
4. Xác nhận trace được mở đúng ID và đúng time range.
5. Nếu không có trace, kiểm tra sampling, retention, ingest và việc ứng dụng có truyền context hay không.

**Không có link không có nghĩa không có lỗi.** Có thể field không được parse, derived field chưa cấu hình, trace đã hết retention hoặc sampling đã loại trace. Không tạo URL từ trace ID chưa được encode/validate và không đưa credentials vào link.

### 13.3. Log record → context → trace

~~~mermaid
flowchart TD
    A[Logs panel / Explore] --> B[Chọn một log line]
    B --> C[Log Details:<br/>labels, fields, metadata]
    C --> D[Filter theo error_type / status]
    C --> E[Log Context:<br/>dòng trước và sau]
    C --> F{Có trace_id?}
    F -->|Có| G[Data link / Derived field → Tempo]
    F -->|Không| H[Search traces theo service/time<br/>nếu có hỗ trợ]
    G --> I[Đọc spans và dependency]
    H --> I
~~~

## 14. Lab: đọc JSON log và mở chi tiết một bản ghi

### 14.1. Điều kiện lab

Cần:

- Grafana có Loki data source hoặc một data source logs tương thích.
- Logs đã ingest; tốt nhất là JSON một dòng có timestamp, level, service, environment, event, message.
- Quyền Explore/query logs và xem details.
- Nếu muốn thử trace drilldown, Tempo phải có traces và log phải có trace ID hợp lệ.

Nếu chưa có log checkout, dùng service/lab data thực tế của môi trường. Không giả định truy vấn mẫu sẽ có dữ liệu.

### 14.2. Bước 1 — Tìm stream bằng labels

Trong **Explore → Loki**, chọn time range ngắn phù hợp và chạy:

~~~logql
{service_name="checkout", environment="prod"}
~~~

Kiểm tra có kết quả không, timestamp có hợp lý không, log line có phải JSON/logfmt hợp lệ không và service/environment có đúng phạm vi không. Nếu không có kết quả, xác minh labels thực trong Loki trước khi thêm parser hoặc mở rộng time range.

### 14.3. Bước 2 — Parse JSON và lọc lỗi

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

Nếu field lồng nhau được flatten thành http_status_code, sửa selector:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| http_status_code >= 500
~~~

Quan sát query editor, kết quả và parser errors. Nếu field không xuất hiện, mở một raw record để xem JSON schema thực tế; không tiếp tục đoán tên.

### 14.4. Bước 3 — Tạo Logs panel

1. Tạo dashboard lab, thêm panel với Loki query đã kiểm tra.
2. Chọn **Logs visualization**.
3. Bật **Show timestamps** và chọn millisecond precision nếu dữ liệu có độ chính xác đó.
4. Bật **Wrap lines** và **Prettify JSON** khi log là JSON.
5. Bật **Enable log details**; chọn inline hoặc sidebar tùy nhu cầu.
6. Chọn các displayed fields như level, event, status code, duration và trace ID nếu chúng được trả về.
7. Đặt title ví dụ **Checkout — error logs · prod**.

### 14.5. Bước 4 — Mở record và đọc details

1. Nhấp dòng log payment_authorization_failed (hoặc event lỗi tương ứng trong lab).
2. Mở **Log Details**.
3. Xác nhận raw line, timestamp, labels và các parsed fields.
4. Tìm field status_code và duration_ms.
5. Dùng Include filter theo error.type hoặc event nếu data source hỗ trợ.
6. Xem field statistics để nhận biết loại lỗi lặp lại trong tập kết quả.
7. Bật Log Context để đọc các dòng xung quanh.
8. Nếu có trace ID, mở link Tempo hoặc tìm trace bằng ID trong Explore.

**Kết quả mong đợi:** người học chỉ ra được **một record cụ thể**, giải thích các trường quan trọng, phạm vi labels, lý do filter tìm ra nó và bước tiếp theo để kiểm chứng.

### 14.6. Bước 5 — So sánh hiển thị và kiểm tra dữ liệu gốc

Thử tắt/bật Prettify JSON, Wrap lines, chuyển Log Details inline ↔ sidebar, chọn displayed fields khác nhau, đổi order Newest first ↔ Oldest first và bật Deduplication rồi so với None.

Ghi nhận tùy chọn nào chỉ thay **presentation** và tùy chọn nào làm thay đổi **query/filter**. Xác nhận Dedup không xóa dữ liệu nguồn và Prettify không sửa JSON đã ingest.

## 15. Chẩn đoán lỗi khi đọc log có cấu trúc

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
|---|---|---|
| Log line hiển thị nhưng không có parsed fields | Chưa chạy parser, log không phải JSON/logfmt hợp lệ | Xem raw line; thử json hoặc logfmt đúng định dạng |
| Field lồng nhau không có tên như dự đoán | Parser flatten key hoặc mapping khác | Mở Log Details, xem tên field thực |
| status_code >= 500 trả No data | Field là string, tên sai hoặc parser lỗi | Kiểm tra extracted field, kiểu dữ liệu và __error__ |
| Nhiều record có level unknown | Không có field level/giá trị không chuẩn | Chuẩn hóa severity tại producer/collector |
| Timestamp lệch múi giờ | Timestamp không có offset hoặc collector parse sai | Kiểm tra raw timestamp và ingest pipeline |
| Một event bị chia thành nhiều dòng | Multiline stack trace chưa được ghép | Cấu hình multiline ở collector, xác minh record sau ingest |
| Query chậm khi thêm json | Selector quá rộng hoặc parser xử lý quá nhiều dòng | Thu hẹp indexed labels/time range trước parser |
| Loki có quá nhiều streams | Dùng trace_id/request_id/raw URL làm indexed labels | Giảm label cardinality; dùng parsed fields/structured metadata |
| Không lọc được trace_id trực tiếp | Trace ID là JSON field nhưng chưa parse, hoặc chưa ingest metadata | Parse JSON hoặc kiểm tra structured metadata |
| Structured metadata không xuất hiện | Loki schema/index/config chưa hỗ trợ hoặc collector không gửi | Kiểm tra schema v13+, TSDB, chunk V4 và allow_structured_metadata |
| Log Details thiếu fields | Data source không trả field hoặc parser chưa chạy | Xem query response và parsed fields |
| Include filter không thay đổi query | Data source/field type không hỗ trợ filter đó | Kiểm tra query editor/Explore và loại field |
| Context không có dòng lân cận | Context window quá hẹp, retention hoặc labels quá chặt | Mở rộng window có kiểm soát, kiểm tra query context |
| Không có link sang Tempo | Chưa cấu hình derived field/data link hoặc không có trace | Xác minh trace ID, extractor, Tempo UID và retention |
| Dedup làm mất dòng cần đọc | Đang dùng Exact/Numbers/Signature | Tạm đặt None và kiểm tra raw result |
| Download logs thiếu field mong muốn | Chế độ hiển thị/format hoặc export khác nhau | So file export với query/Log Details; kiểm tra định dạng tải |

### 15.1. Trình tự điều tra một record bất thường

~~~mermaid
flowchart TD
    A[Không hiểu một log record] --> B[Kiểm tra timestamp và raw line]
    B --> C[Kiểm tra indexed labels]
    C --> D[Parse JSON/logfmt]
    D --> E[Đọc parsed fields và structured metadata]
    E --> F[Filter positive/negative + field stats]
    F --> G[Log Context và trace links]
    G --> H[Đối chiếu metrics/Explore/Tempo]
~~~

Không bắt đầu bằng việc thêm nhiều regex vào query. Xác định record gốc và cấu trúc trước, rồi mới parse và filter.

## 16. Bài tập tự kiểm tra

### Bài tập A — Label hay parsed field?

Một JSON log có service, environment, trace_id, duration_ms. Hãy đề xuất trường nào thường nên là indexed labels và trường nào nên là parsed field/structured metadata.

**Đáp án định hướng:** service và environment thường là indexed labels vì giá trị hữu hạn; duration_ms là parsed field hoặc structured metadata; trace_id thường là structured metadata hoặc parsed field, không nên là indexed label do cardinality rất cao.

### Bài tập B — Viết LogQL

Tìm log lỗi 5xx của checkout production, JSON có field status_code và level.

**Đáp án:**

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
| status_code >= 500
~~~

Nếu parser flatten field lồng nhau, thay bằng tên field đã xác minh trong Log Details.

### Bài tập C — Structured metadata

Log có trace_id được gửi như structured metadata. Có thể truy vấn nó như một indexed stream selector trong selector braces không?

**Đáp án:** không theo mô hình này. Structured metadata không phải indexed stream label; sau selector, lọc bằng pipeline label filter, ví dụ:

~~~logql
{service_name="checkout"} | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Cần Loki schema/index hỗ trợ.

### Bài tập D — Vì sao không parse trước khi giới hạn stream?

Query selector quá rộng rồi parse JSON và lọc status_code >= 500 bị chậm. Hãy đề xuất cách cải thiện.

**Đáp án định hướng:** thêm stream selector theo indexed labels có cardinality thấp như service/environment/cluster và time range hẹp trước parser; chỉ sau đó parse/filter field.

### Bài tập E — Một record nhưng nhiều dòng context

Log Context hiển thị 5 dòng trước và sau một dòng timeout. Có thể khẳng định cả 11 dòng thuộc cùng một request không?

**Đáp án:** không. Context chỉ cho thấy các dòng gần nhau theo thời gian/truy vấn; cần đối chiếu trace ID, request ID hoặc span context để xác định quan hệ.

### Bài tập F — Prettify JSON và raw record

Sau khi bật Prettify JSON, log hiển thị nhiều dòng đẹp hơn. Nội dung đã lưu trong Loki có bị thay đổi không?

**Đáp án:** không. Đây là định dạng hiển thị của Logs visualization; raw log source không bị ghi lại.

### Bài tập G — Deduplication và số lượng lỗi

Panel bật Deduplication: Numbers và chỉ còn 3 dòng, trong khi query trả 200 records. Có thể báo cáo “chỉ có 3 lỗi” không?

**Đáp án:** không. Dedup thay đổi danh sách hiển thị để nhận diện pattern; số record thực tế cần đo bằng query/metric phù hợp và dedup tắt khi cần kiểm tra.

### Bài tập H — Trace link không mở được

Log Details có trace_id nhưng bấm link không mở trace. Nêu ít nhất bốn điều cần xác minh.

**Đáp án định hướng:** trace ID được parse/derived đúng; Tempo có ingest trace; đúng data source UID/tenant; time range/URL encoding hợp lệ; retention/sampling; người xem có quyền truy cập.

### Checklist hoàn thành

- [ ] Phân biệt indexed labels, parsed fields, structured metadata và raw log line.
- [ ] Đọc được JSON/logfmt record và nhận diện timestamp, level, event, message, trace context.
- [ ] Dùng stream selector hẹp trước parser.
- [ ] Viết được LogQL json/logfmt và field filters.
- [ ] Hiểu điều kiện Loki hỗ trợ structured metadata.
- [ ] Cấu hình timestamp, wrap, prettify, displayed fields và log details.
- [ ] Mở một record và giải thích các phần trong Log Details.
- [ ] Dùng positive/negative filters và field statistics có kiểm soát.
- [ ] Mở Log Context và hiểu giới hạn của các dòng lân cận.
- [ ] Biết kiểm tra trace links, data source và quyền.
- [ ] Không dùng Dedup để đếm sự kiện và không coi No data là không có lỗi.

## 17. Tài liệu tham khảo chính thức

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/).
- [Grafana — View logs and Log Details](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/).
- [Grafana — Logs in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/).
- [Grafana — Labels and fields](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/labels-and-fields/).
- [Grafana — Get started with Logs Drilldown](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/get-started/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).

**Ghi nhớ:** một log có cấu trúc giúp người vận hành đọc **sự kiện và các thuộc tính của nó**; Log Details giúp mở rộng một dòng thành raw line, labels, parsed fields và structured metadata để kiểm chứng. Trong Loki, hãy giữ indexed labels **ít và cardinality thấp**, parse JSON/logfmt khi cần, và dùng structured metadata cho thuộc tính có cardinality cao khi schema hỗ trợ. Khi đã tìm được record quan trọng, dùng filters, field statistics, Log Context và trace links để mở rộng điều tra — luôn kiểm tra timestamp, environment, service, data source và quyền trước khi kết luận.
