# Hiển thị thứ tự, mức độ và trường dữ liệu trong Logs panel

## 1. Tình huống: log có đủ nhưng người trực vẫn khó điều tra

Một dịch vụ `checkout` bắt đầu trả HTTP 504 sau khi triển khai phiên bản mới. Người trực mở Grafana Logs panel từ Loki và thấy hàng nghìn dòng. Nhưng các dòng mới nhất nằm dưới cùng; nhiều dòng `level="error"` lại có màu Unknown; JSON dài chiếm toàn chiều ngang; các trường `service`, `route`, `status` và `trace_id` chỉ nằm trong phần chi tiết.

Dữ liệu có thể đúng nhưng panel vẫn khó sử dụng nếu **thứ tự, mức độ và trường dữ liệu** chưa được tổ chức tốt. Người đọc cần biết dòng nào mới, dòng nào nghiêm trọng, field nào định danh đối tượng và khi nào phải mở chi tiết.

Bài thuộc chương **Hiển thị log** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; người học sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Chọn thứ tự **Newest first** hoặc **Oldest first** theo mục tiêu trực ca/điều tra lịch sử.
2. Hiểu timestamp, độ chính xác milliseconds/nanoseconds và giới hạn khi suy luận quan hệ nhân quả.
3. Giải thích cách Grafana nhận diện log level từ labels/fields và nội dung log.
4. Chuẩn hóa severity, xử lý Unknown level và hiểu màu sắc không phải bằng chứng về tác động.
5. Cấu hình timestamps, JSON prettify, line wrapping, highlighting, columns và log details.
6. Phân biệt **indexed labels**, **structured metadata** và **parsed fields** trong Loki.
7. Dùng LogQL parser để lọc/trích xuất fields mà không nhầm parser output với stream labels.
8. Hiểu unique labels, deduplication, controls, query limits và infinite scrolling.
9. Cấu hình derived fields để mở Tempo trace từ `trace_id`.
10. Kiểm tra quyền truy cập, thông tin nhạy cảm và độ bền của panel sau provisioning.

> **Nguyên tắc:** Logs panel hiển thị **những bản ghi mà query trả về**. Thứ tự và màu giúp định hướng; kết luận phải dựa vào timestamp, nội dung gốc, fields và nguồn dữ liệu. Ẩn dòng trùng hoặc đổi sort order không sửa dữ liệu đã ingest.

## 2. Logs panel hiển thị những thành phần nào?

Grafana Logs visualization trình bày log records từ data sources hỗ trợ logs như Loki, Elastic hoặc InfluxDB. Một dòng thường có:

- **Timestamp:** thời điểm của log entry do data source cung cấp.
- **Log level/status:** mức độ được Grafana nhận diện và biểu diễn bằng màu.
- **Log line/body:** nội dung chính.
- **Log details:** vùng mở rộng để xem labels, detected fields và liên kết.

Logs panel thường đặt cạnh Time series để đối chiếu logs với metrics cùng khoảng thời gian.

### 2.1. Format log ưu tiên

Grafana ưu tiên dạng log data có cấu trúc:

| Field | Kiểu/ý nghĩa |
| --- | --- |
| `timestamp` | Field kiểu thời gian, định vị log entry |
| `body` | Nội dung dòng log dạng string |
| `severity` | Mức độ nếu nguồn cung cấp |
| `id` | Định danh bản ghi nếu có |
| `labels` | Ngữ cảnh gắn với bản ghi |

Với data frames dạng log cũ, Grafana có thể dùng **field thời gian đầu tiên** làm timestamp/sort key; field thứ hai làm tiêu đề bản ghi; các field tiếp theo được thu gọn trong log record. Nếu message có `level` hoặc `lvl` phù hợp, visualization có thể dùng giá trị đó để tô màu.

Không giả định mọi data source trả cùng thứ tự cột. Khi panel hiển thị sai, kiểm tra Table view/Panel inspect và schema thực.

### 2.2. Timestamp trong message không nhất thiết là timestamp để sắp xếp

Một log line có thể chứa:

```text
2026-12-08T06:12:30Z level=error message="upstream timeout"
```

Nhưng timestamp dùng để sắp xếp có thể là field timestamp do agent/collector gửi riêng. Logs panel thường dựa trên **timestamp của log record**, không tự thay bằng chuỗi ngày giờ nằm trong body.

Nếu thứ tự có vẻ sai, kiểm tra pipeline thu thập, timezone và timestamp nguồn trước khi đổi Order.

## 3. Chọn thứ tự: Newest first hay Oldest first?

Logs visualization có tùy chọn **Order**:

- **Newest first:** log mới nhất ở trên; phù hợp dashboard trực ca và kiểm tra trạng thái hiện tại.
- **Oldest first:** log cũ nhất ở trên; phù hợp tái dựng trình tự sự cố trong time range đã chọn.

### 3.1. Newest first cho trực ca

Người vận hành thường cần thấy error vừa xuất hiện, deploy mới hoàn tất, retry gần nhất hoặc trạng thái hiện tại. Newest first đưa sự kiện mới lên đầu để giảm thao tác cuộn.

### 3.2. Oldest first cho incident review

Khi điều tra lịch sử, người đọc thường muốn bắt đầu từ mốc đầu tiên: request được tiếp nhận, service gọi dependency, timeout xảy ra, retry được thực hiện rồi request trả 504. Oldest first giúp đọc theo chiều thời gian tăng dần.

### 3.3. Infinite scrolling và hướng tải thêm

Khi **Enable infinite scrolling** bật, Logs panel có thể yêu cầu thêm kết quả khi cuộn tới cuối danh sách:

- Newest first: cuộn xuống để lấy các log **cũ hơn**.
- Oldest first: cuộn xuống để lấy các log **mới hơn**.

Infinite scrolling vẫn phụ thuộc query limit, data source và time range; nó không bảo đảm tải vô hạn mọi log đã lưu.

### 3.4. Thứ tự không chứng minh quan hệ nhân quả

Hai services có thể ghi log cùng timestamp do clock resolution; nhiều hosts có thể lệch clock. Một event ở service A hiển thị trước service B không tự chứng minh A gây ra B.

Khi cần tái dựng request, đối chiếu timestamp/timezone, `trace_id`/`span_id`, request/correlation ID, service/instance/route và trace trong Tempo.

## 4. Hiển thị timestamp và độ chính xác thời gian

Trong Logs options:

- **Show timestamps** bật/tắt cột thời gian; tài liệu Grafana hiện hành mô tả mặc định là off.
- **Timestamp resolution** chọn Milliseconds hoặc Nanoseconds.

Milliseconds thường đủ cho application logs. Nanoseconds hữu ích nếu nguồn thực sự cung cấp độ phân giải cao và các events xảy ra rất gần nhau. Đổi hiển thị sang nanoseconds **không tạo thêm độ chính xác** nếu collector chỉ ghi timestamp đến milliseconds.

Grafana dashboard có timezone preference. Cùng một timestamp có thể hiển thị theo timezone khác nhau. Incident report nên ghi UTC hoặc timezone kèm offset. Không so chuỗi local với UTC trong body mà không chuyển về cùng hệ quy chiếu.

## 5. Nhận diện mức độ log (log level)

Log level mô tả mức độ/loại thông điệp mà ứng dụng phát ra. Các mức thường gặp:

| Mức | Ý nghĩa thường dùng |
| --- | --- |
| `trace` | Chi tiết sâu phục vụ debug |
| `debug` | Thông tin chẩn đoán |
| `info` | Sự kiện thông thường |
| `warn` / `warning` | Dấu hiệu bất thường cần chú ý |
| `error` | Một thao tác/đường xử lý thất bại |
| `critical` / `fatal` | Sự cố nghiêm trọng theo quy ước ứng dụng |

Tên và mappings có thể khác theo logging framework, Grafana version và cách ứng dụng chuẩn hóa. Không coi màu đỏ là quy tắc SLO hay bằng chứng incident đã được xác nhận.

### 5.1. Grafana tìm level từ đâu?

Theo tài liệu Logs visualization hiện hành, Grafana tìm label đầu tiên khớp các tên:

- `level`
- `detected_level`
- `lvl`
- `loglevel`

Nếu không có label phù hợp, Grafana thử nhận diện mức độ từ **nội dung log line** theo những biểu thức được hỗ trợ. Nếu vẫn không nhận diện được, dòng hiển thị **Unknown log level**.

Vì vậy field JSON `severity_text` hoặc `severity` có thể cần được chuẩn hóa/đưa vào field Grafana nhận diện trong pipeline/data source. Không giả định mọi field tên “severity” tự động được xử lý giống nhau ở mọi version.

### 5.2. Display log level

**Display log level** bật/tắt phần hiển thị mức độ được phát hiện. Tùy chọn này thay đổi giao diện, không xóa field severity khỏi Loki.

Nếu nhiều dòng Unknown:

1. Mở log details, xem labels/detected fields.
2. Kiểm tra `level`/`detected_level`/`lvl`/`loglevel`.
3. Xác minh giá trị thực như `ERROR`, `err`, `warning` hoặc tên custom.
4. Chuẩn hóa level ở logger/collector/query pipeline.
5. Thử một dòng đã biết và xác nhận màu.

### 5.3. Chuẩn hóa severity ở nguồn

Ví dụ log JSON:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "severity_text": "ERROR",
  "message": "payment upstream timeout"
}
```

Nếu parser không đưa severity vào field Grafana nhận diện, màu có thể là Unknown. Một quy ước ổn định như `level="error"` giúp dịch vụ nhất quán hơn.

Không đổi mọi message chứa từ “failed” thành error nếu từ đó có thể xuất hiện trong nội dung thông thường. Severity nên phản ánh **mức độ do logger/application xác định**.

### 5.4. Màu không phải bằng chứng về tác động

Error có thể là một request bị từ chối dự kiến; warning có thể đáng kể nếu xuất hiện hàng loạt; info có thể chứa deploy quan trọng. Unknown không có nghĩa log không quan trọng. Dùng level để ưu tiên đọc, rồi đối chiếu metric, tần suất, trace và tác động người dùng.

## 6. Nội dung dòng log: Wrap lines và Prettify JSON

**Wrap lines** cho phép dòng dài tự xuống hàng. Bật khi message dài, JSON/stack trace khó đọc ngang hoặc người dùng xem dashboard trên màn hình hẹp. Tắt khi cần so sánh nhiều dòng ngắn và line dài chiếm quá nhiều chiều cao. Wrap lines không gom nhiều log records thành một; nếu stack trace được collector gửi thành nhiều entries, cần xử lý multiline ở pipeline ingest.

**Prettify JSON** định dạng lại các log lines là JSON; tùy chọn không làm đẹp logfmt, plaintext hoặc stack trace không phải JSON.

Raw JSON:

```json
{"level":"error","service":"checkout","status":504,"message":"upstream timeout","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736"}
```

Prettify giúp đọc fields nhưng record dài có thể chiếm nhiều diện tích. Khi so sánh nhiều dòng, cân nhắc tắt prettify hoặc dùng columns cho vài fields quan trọng.

**Enable logs highlighting** dùng grammar tô cú pháp có sẵn để làm nổi bật phần liên quan trong dòng log. Đây là hỗ trợ đọc, không phải parser hay validator. Màu được tô trong message không chứng minh field đã được trích xuất đúng.

## 7. Log details: xem labels và detected fields

**Enable log details** bật vùng mở rộng để xem thông tin của từng log line; tài liệu hiện hành mô tả mặc định bật. **Log Details panel mode** có hai lựa chọn:

- **Inline:** chi tiết nằm ngay dưới log line.
- **Sidebar:** chi tiết ở panel bên cạnh.

Inline tiện khi mở từng record theo trình tự, nhưng mở nhiều details làm danh sách dài. Sidebar tiện giữ danh sách và details cùng lúc, nhưng có thể làm danh sách quá hẹp trên màn hình nhỏ. Chọn theo kích thước dashboard và cách trực ca.

### 7.1. Thao tác với fields

Trong log details, người dùng có thể xem labels và detected fields. Tùy data source/UI, từng field có thể hỗ trợ:

- **Filter for value:** thêm điều kiện lọc theo giá trị.
- **Filter out value:** loại giá trị khỏi kết quả.
- **Show/hide field:** hiển thị field trong log list thay cho toàn bộ message hoặc ẩn field.
- **Ad-hoc statistics:** xem thống kê giá trị trong các logs đang hiển thị.
- **Copy:** sao chép giá trị.

Sau khi lọc, kiểm tra query để biết điều kiện được thêm vào stream selector hay pipeline.

### 7.2. Enable columns for displayed fields

**Enable columns for displayed fields** cho phép đưa các fields đã chọn thành cột. Điều này hữu ích để so sánh `service`, `status`, `route` hoặc `duration_ms` giữa nhiều rows mà không cần mở từng details.

Không phải field nào cũng nên thành column. Chọn vài trường có giá trị điều tra; giữ message làm phần đọc chính và details cho metadata ít dùng. Tùy chọn và cách chọn field phụ thuộc Grafana version/data format.

## 8. Ba loại metadata/fields trong Loki

Loki phân biệt **stream labels**, **structured metadata** và **parsed fields**:

| Loại | Nguồn | Vai trò | Ví dụ |
| --- | --- | --- | --- |
| **Indexed labels** | Gắn với log stream lúc ingest | Xác định stream, lọc hiệu quả | `service_name`, `environment`, `cluster` |
| **Structured metadata** | Gắn với từng entry, không tạo stream index label mới | Thuộc tính cardinality cao nhưng vẫn truy vấn được | `trace_id`, `span_id` |
| **Parsed fields** | Trích xuất khi query | Đọc/lọc field trong log body | `level`, `status`, `duration_ms` |

### 8.1. Indexed labels: giữ cardinality thấp

Loki index labels để tìm streams. Những labels phù hợp thường có tập giá trị nhỏ/ổn định như service, environment, namespace, cluster.

Không đưa `trace_id`, `request_id` hoặc user ID có hàng triệu giá trị thành stream labels một cách tùy tiện. Cardinality cao tạo nhiều streams và làm chi phí ingest/query tăng.

### 8.2. Structured metadata: giữ context có cardinality cao

`trace_id` và `span_id` thường phù hợp structured metadata hơn stream labels. Chúng gắn với từng entry và có thể truy vấn mà không tạo stream riêng cho từng giá trị.

Structured metadata không phải index miễn phí; tuân theo giới hạn/cấu hình Loki và cân nhắc bảo mật identifiers.

### 8.3. Parsed fields: tạo khi query

`| json` hoặc `| logfmt` có thể trích xuất fields để lọc/hiển thị. Những fields này không tự biến thành indexed stream labels đã tạo lúc ingest.

Do đó một field xuất hiện trong Log Details không nhất thiết xuất hiện trong phần stream labels.

## 9. Parse fields bằng LogQL

Loki LogQL hỗ trợ các parser:

- `json` — log JSON.
- `logfmt` — logfmt key=value.
- `pattern` — mẫu văn bản có cấu trúc.
- `regexp` — biểu thức chính quy.
- `unpack` — mở dữ liệu theo định dạng đóng gói tương ứng.

Ưu tiên parser chuyên biệt khi log format cho phép; không dùng regex phức tạp để phân tích JSON chuẩn.

### 9.1. JSON parser

Dòng log:

```json
{"level":"error","service":"checkout","status":504,"duration_ms":742,"message":"payment upstream timeout"}
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status=504
```

Parser trích xuất JSON properties để dùng trong pipeline. Với JSON lồng nhau, parser flatten keys và chuẩn hóa tên; key có dấu chấm có thể thành tên dùng dấu gạch dưới.

### 9.2. Logfmt parser

Dòng:

```text
level=warn service=checkout route=/payment duration_ms=742 status=504
```

Query:

```logql
{service_name="checkout", environment="prod"}
  | logfmt
  | level="warn"
  | status=504
```

### 9.3. Pattern parser

Khi log text có cấu trúc ổn định, `pattern` thường dễ viết và hiệu quả hơn regex phức tạp.

```logql
{service_name="checkout"}
  | pattern "<_> <level> <_> duration_ms=<duration_ms> <_>"
  | level="error"
```

Mẫu chỉ là ví dụ; placeholders phải khớp cấu trúc log thực.

### 9.4. Regexp parser và parser errors

Dùng regex khi định dạng không phù hợp parser chuyên biệt:

```logql
{service_name="checkout"}
  | regexp "level=(?P<level>\w+) status=(?P<status>\d+)"
  | level="error"
```

Regex nên có nhóm capture cụ thể, không bắt nhầm từ message. Nếu parse thất bại, Loki có thể thêm nhãn `__error__` thay vì loại dòng log khỏi kết quả. Tìm các dòng parse lỗi:

```logql
{service_name="checkout"}
  | json
  | __error__!=""
```

Để xem dòng parse thành công, có thể lọc `__error__=""` khi phù hợp. Đừng lọc bỏ parser errors trong dashboard debug nếu mục tiêu là tìm logs sai schema.

### 9.5. Parser key collision

Nếu field trích xuất trùng tên stream label ban đầu, Loki có thể thêm hậu tố `_extracted` để phân biệt. Nếu key xuất hiện nhiều lần trong dữ liệu parse, quy tắc parser có thể chỉ giữ giá trị đầu tiên. Kiểm tra output fields thay vì giả định parser luôn ghi đè label cũ.

## 10. Hiển thị fields thành columns: chọn theo câu hỏi

Một Logs panel không nên biến mọi field thành cột. Hãy chọn những fields có ích cho **so sánh nhiều log records**.

| Field | Gợi ý | Lý do |
| --- | --- | --- |
| Timestamp | Thường có | Xác định thứ tự và mốc |
| Level | Có nếu dùng severity | Ưu tiên đọc |
| Service/environment | Có nếu panel nhiều services | Phân biệt phạm vi |
| Status/route | Có cho HTTP logs | So sánh lỗi/endpoint |
| Duration | Có nếu numeric/unit nhất quán | Nhận diện latency |
| Trace ID | Tùy panel | Mở trace nhưng giá trị dài |
| Full stack trace | Không nên | Dài và khó quét |
| Request body/PII | Không mặc định | Rủi ro dữ liệu nhạy cảm |

Ví dụ bảng vận hành:

| Timestamp | Level | Service | Route | Status | Duration |
| --- | --- | --- | --- | ---: | ---: |
| 06:12:30.123 | error | checkout | /payment | 504 | 742 ms |
| 06:12:30.140 | warn | checkout | /cart | 429 | 18 ms |
| 06:12:31.005 | info | checkout | /health | 200 | 4 ms |

Nếu trace ID dài, để trong Log Details/derived field link thay vì chiếm chiều rộng cả danh sách.

Nếu tạo Table panel riêng, transformations có thể tổ chức fields, rename, filter hoặc sort. Nhưng phải giữ đúng grain: **mỗi row là một log event** nếu muốn đếm events và drilldown theo trace ID. Không Reduce/Group nhiều logs thành một row rồi gắn link trace ID như thể đó là ID duy nhất của cả nhóm.

## 11. Unique labels: chỉ hiện labels không chung

Tùy chọn **Unique labels** bật/tắt cột labels chỉ chứa những labels **không chung** giữa các log records đang hiển thị.

Ví dụ các logs cùng có `service_name=checkout`, `environment=prod` và `cluster=cluster-a`, nhưng mỗi dòng có `pod` khác nhau. Unique labels nhấn mạnh phần khác nhau như pod thay vì lặp service/environment trên mọi dòng.

Unique labels không thay thế Log Details. Nếu cần mọi labels/fields, mở chi tiết. Một label khác nhau có thể chỉ là pod ID, trong khi `trace_id` nằm trong structured metadata hoặc parsed field.

## 12. Deduplication: giảm dòng lặp khi đọc, không sửa dữ liệu gốc

Logs options có **Deduplication**:

| Mode | Quy tắc theo tài liệu Grafana | Rủi ro |
| --- | --- | --- |
| **None** | Không deduplicate | Có thể rất nhiều dòng giống nhau |
| **Exact** | So khớp toàn dòng, bỏ qua ISO datetimes | Occurrences khác thời gian có thể gộp trong hiển thị |
| **Numbers** | Bỏ qua khác biệt do số, như IP/latency | Có thể gộp requests có status/latency khác |
| **Signature** | Mạnh nhất; gom các dòng liên tiếp có punctuation và whitespace giống nhau | Có thể che khác biệt nội dung |

### 12.1. Exact

Dùng khi nhiều dòng chỉ khác timestamp ISO và nội dung còn lại giống nhau. Nhưng một lỗi lặp 100 lần có thể là **tần suất quan trọng**; khi dedup, người đọc có thể không thấy đầy đủ occurrences.

### 12.2. Numbers

Ví dụ:

```text
upstream timeout after 120 ms
upstream timeout after 940 ms
upstream timeout after 1200 ms
```

Dedup Numbers có thể coi những dòng khác nhau do số là tương tự. Trong điều tra latency, chính các con số này là bằng chứng, nên tránh dùng nếu numeric values là trọng tâm.

### 12.3. Signature

Signature có tính gom mạnh theo cấu trúc punctuation/whitespace của các dòng liên tiếp. Nó hữu ích để quét pattern spam nhưng có thể làm mất phân biệt cần thiết.

### 12.4. Deduplication không phải dedup ingest

Dedup trong Logs visualization chỉ thay cách **hiển thị kết quả**. Nó không xóa log records trong Loki, không sửa pipeline ingest và không bảo đảm query metrics/alerting cũng deduplicate.

Khi cần đếm occurrences, dùng raw data/query không dedup hoặc metric được tính với semantics rõ. Không báo cáo số dòng đang thấy khi dedup bật như tổng lỗi.

## 13. Controls, filter level và download

**Show controls** hiển thị điều khiển để nhảy tới log line đầu/cuối và lọc theo level. **Display download control** hiện điều khiển tải log lines khi Show controls được bật.

### 13.1. Filter level khác LogQL filter

Filter level trong panel giúp lọc kết quả đang hiển thị. Nó không thay cho stream selector/pipeline đã lọc ở Loki.

Ví dụ query chỉ yêu cầu Loki trả log error sau parser:

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
```

Nếu panel control cũng chọn Error, hãy kiểm tra query và UI control riêng biệt; đừng giả định filter control đã sửa LogQL query.

### 13.2. Download logs

Tải logs hữu ích cho phân tích ngoài Grafana, nhưng file có thể chứa PII, tokens hoặc dữ liệu khách hàng dù một số cột đang bị ẩn. Trước khi bật download cho dashboard chia sẻ, review quyền nguồn và nội dung raw logs.

## 14. Giới hạn số dòng: Max data points và data source limit

Logs panel không nhất thiết render mọi record của một time range dài. Grafana có **Max data points** trong Query options để giới hạn số dòng render; nếu không đặt, data source thường áp default limit riêng. Loki data source cũng có **Max lines** cấu hình được.

Nếu panel chỉ render tối đa 1000 dòng, không thể suy “có đúng 1000 lỗi trong khoảng” từ số dòng đang thấy. Query limit có thể cắt phần còn lại.

Infinite scrolling yêu cầu thêm kết quả khi cuộn; backend/query range/limit có thể khiến danh sách dừng dù time range còn dài.

### 14.1. Thu hẹp query trước khi tăng limit

1. Chọn indexed labels đúng service/environment.
2. Thu hẹp time range.
3. Dùng line filters để giảm nội dung cần xem.
4. Parse fields khi cần lọc chính xác.
5. Tăng Max lines có kiểm soát khi thật sự cần.

Đừng tăng limit lên hàng trăm nghìn dòng cho dashboard auto-refresh; browser và Loki có thể tốn tài nguyên.

## 15. Query LogQL: thứ tự lọc hợp lý

Một LogQL log query thường gồm stream selector, line filters, parser, label filters và các pipeline stages khác.

### 15.1. Stream selector

```logql
{service_name="checkout", environment="prod"}
```

Dùng labels có trong Loki index. Tránh selector quá rộng như `{}` trên time range lớn nếu không cần.

### 15.2. Lọc nội dung trước parser khi có thể

```logql
{service_name="checkout", environment="prod"}
  |= "timeout"
  | json
  | level="error"
```

Line filter `|= "timeout"` giảm những dòng không chứa keyword trước khi parse JSON, nếu câu hỏi thật sự là timeout. Các toán tử phổ biến:

- `|=`: chứa chuỗi.
- `!=`: không chứa chuỗi.
- `|~`: khớp regex.
- `!~`: không khớp regex.

Không dùng keyword filter nếu lỗi có thể được diễn đạt bằng nhiều cách và filter sẽ làm mất bằng chứng.

### 15.3. Parse và filter field

```logql
{service_name="checkout", environment="prod"}
  | json
  | level="error"
  | status >= 500
```

Chỉ dùng khi JSON có fields/kiểu tương ứng. Nếu key có dấu chấm hoặc parser sanitizes key, kiểm tra tên field thực trong Log Details.

## 16. Cấu trúc log thống nhất giữa các services

Nếu mỗi service dùng tên fields khác nhau, Logs panel khó tô màu và so sánh. Một schema JSON minh họa:

```json
{
  "timestamp": "2026-12-08T06:12:30.123Z",
  "level": "error",
  "service_name": "checkout",
  "environment": "prod",
  "route": "/payment",
  "status": 504,
  "duration_ms": 742,
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Schema này giúp timestamp, level, service/environment, status/duration, message và trace ID nhất quán. Đây là **mẫu thiết kế**, không phải schema bắt buộc của Grafana/Loki.

Nếu `duration_ms` là milliseconds, đừng so trực tiếp với `duration_seconds`. Nếu status ingest thành string, numeric filter có thể không hoạt động như mong đợi. Chuẩn hóa ở logger/collector và xác minh field type.

Không đưa `trace_id`, `request_id`, `user_id` có cardinality cao thành indexed labels tùy tiện; ưu tiên structured metadata/parsed fields theo kiến trúc Loki.

## 17. Tạo liên kết từ log fields sang Tempo trace

Một log line có trace ID có thể mở trace tương ứng trong Tempo. Cơ chế chính là **Loki data source Derived fields**; chiều từ Tempo span sang Loki logs được cấu hình qua **Trace to logs** ở Tempo data source.

### 17.1. Derived field trong Loki

Trong Connections → Data sources → Loki → Additional settings → Derived fields, thêm:

- **Name:** `TraceID`.
- **Type:** Regex in log line hoặc Label.
- **Regex:** một capture group chứa trace ID nếu chọn Regex in log line.
- **Internal link:** bật và chọn Tempo data source.
- **Query:** `${__value.raw}` để truyền giá trị trace ID thô.
- **Open in new tab:** tùy workflow.

### 17.2. Regex phải khớp định dạng thật

Ví dụ log text `trace_id=4bf92f...`:

```regex
trace_id=([0-9a-fA-F]{32})
```

Đây là mẫu cho W3C trace ID 32 ký tự hex. Nếu hệ thống dùng format khác, điều chỉnh regex. Dùng **Show example log message** để thử capture group.

Nếu chọn Type = Label, regex khớp **tên label key**, không phải giá trị label; ví dụ `trace[_]?id` có thể khớp key `trace_id` và `traceid`.

### 17.3. Cấu hình correlation hai chiều

Để từ Tempo span mở logs trong Loki, cấu hình Trace to logs trên Tempo data source: log datasource đích, time shifts, tags/custom query và filter theo trace ID/span ID khi phù hợp.

Để từ log mở Tempo trace, cấu hình Derived fields trên Loki data source. **Cả hai phía cần được cấu hình** nếu muốn correlation hai chiều.

Derived field chỉ xây link dựa trên giá trị trích xuất. Trace phải đã ingest và còn trong retention của Tempo. Nếu ID sai, regex lấy nhầm hoặc trace không tồn tại, link vẫn có thể mở Tempo nhưng không tìm được trace.

## 18. Tổ chức panel theo mục tiêu đọc log

Một dashboard không nên có một Logs panel khổng lồ cho mọi service và mọi level.

| Panel | Mục đích | Cấu hình gợi ý |
| --- | --- | --- |
| Error logs | Xem lỗi mới nhất | Newest first, level hiển thị, timestamp bật |
| Warning logs | Nhận biết cảnh báo | Newest first, lọc service rõ |
| Deployment events | Xem thay đổi | Query events riêng |
| Request detail | Điều tra một request | Columns service/status/duration, details mở |
| Trace correlation | Mở Tempo | Derived field trên trace ID |

**Trực ca:** Newest first, timestamps bật, controls để lọc level/nhảy đầu-cuối, columns cho fields quan trọng và query scope hẹp.

**Incident review:** time range tuyệt đối đã ghi nhận, Oldest first, dedup None nếu cần giữ mọi occurrences, timestamp/trace ID rõ và link tới Tempo/incident record.

**Màn hình hẹp:** dùng Font size Small nếu phù hợp; bật wrap khi message dài; chỉ chọn vài fields thành columns; chọn Inline/Sidebar theo chiều rộng. Không ép mọi metadata thành cột ngang.

## 19. An toàn dữ liệu khi hiển thị và tải logs

Logs có thể chứa email, access token, cookie, request body, user ID hoặc dữ liệu khách hàng. Ẩn field khỏi panel không đảm bảo nội dung không còn trong query result hoặc file tải xuống.

- Redact secrets/PII ở ingest hoặc pipeline trước khi tới Loki.
- Không dùng trace_id/request_id làm indexed labels tùy tiện.
- Cấp quyền data source theo organization/tenant.
- Kiểm tra dashboard sharing và quyền Logs/Explore.
- Chỉ bật download cho nhóm người dùng phù hợp.
- Không đưa toàn bộ raw request body vào columns.
- Review logs/screenshot/export trước khi chia sẻ.

Field filtering không thay authorization. Nếu field nhạy cảm vẫn nằm trong raw result, nó có thể xuất hiện trong details, inspector hoặc export tùy đường dữ liệu. Hãy xử lý ở nguồn và quyền truy cập.

## 20. Bài thực hành A — Sắp xếp log và xác minh timestamp

**Mục tiêu:** dùng Order và timestamp để đọc logs theo hai hướng.

1. Dùng Loki lab có logs checkout, ví dụ `{service_name="checkout", environment="staging"}`.
2. Tạo Logs panel, bật Show timestamps, chọn Milliseconds nếu nguồn có độ chính xác tương ứng.
3. Đặt Order = Newest first và ghi dòng đầu/cuối.
4. Đổi Oldest first, xác minh cùng event IDs đổi vị trí.
5. Bật infinite scrolling, cuộn tới cuối và quan sát hướng dữ liệu tải thêm.
6. Đối chiếu timestamp panel với timestamp gốc và timezone của log producer.

**Tiêu chí đạt:** giải thích được Newest/Oldest, infinite scrolling và giới hạn khi suy luận causal order.

## 21. Bài thực hành B — Chuẩn hóa log level và màu

**Mục tiêu:** làm các log levels được nhận diện nhất quán.

Dataset kiểm thử:

```json
{"level":"error","message":"payment timeout"}
{"detected_level":"warn","message":"retry threshold near"}
{"lvl":"info","message":"checkout completed"}
{"severity_text":"ERROR","message":"upstream failed"}
{"message":"unknown custom event"}
```

1. Tạo Logs panel, bật Display log level và Enable log details.
2. Ghi level/màu được nhận diện của từng dòng.
3. Kiểm tra vì sao `severity_text` hoặc custom value có thể Unknown.
4. Chuẩn hóa logger/collector về field `level` với các giá trị nhất quán.
5. Thử lại, xác minh màu và raw field.

**Tiêu chí đạt:** phân biệt label recognition với content fallback, không suy severity chỉ từ màu.

## 22. Bài thực hành C — Hiển thị fields thành columns

**Mục tiêu:** tạo danh sách logs có thể quét theo service/status/duration.

Query:

```logql
{service_name="checkout", environment="prod"}
  | json
  | status >= 400
```

1. Mở log details, xem indexed labels, parsed fields và structured metadata nếu có.
2. Chọn fields như service/status/route/duration để hiển thị.
3. Bật Enable columns for displayed fields nếu version hỗ trợ.
4. Thử panel rộng và hẹp; bỏ fields dài/nhạy cảm.
5. Chạy `| json | __error__!=""` để kiểm tra parse errors.

**Tiêu chí đạt:** giải thích được field nào đến từ label, metadata hay parser và vì sao không nên hiển thị mọi field thành cột.

## 23. Bài thực hành D — Deduplication và số lượng occurrences

**Mục tiêu:** thấy dedup thay đổi danh sách hiển thị ra sao.

Dataset:

```text
2026-12-08T06:12:00Z timeout after 120 ms
2026-12-08T06:12:01Z timeout after 120 ms
2026-12-08T06:12:02Z timeout after 940 ms
2026-12-08T06:12:03Z connection refused
```

1. Thử None, Exact, Numbers, Signature.
2. Ghi số dòng và nội dung còn lại.
3. Tắt dedup, so với raw query.
4. Nếu latency numbers quan trọng, tránh Numbers; nếu cần đếm occurrences, dùng raw query hoặc metric riêng.

**Tiêu chí đạt:** giải thích dedup là tùy chọn hiển thị, không phải xóa dữ liệu Loki.

## 24. Bài thực hành E — Trace ID từ Loki sang Tempo

**Mục tiêu:** mở đúng trace từ một log record.

Ví dụ log:

```text
level=error service_name=checkout trace_id=4bf92f3577b34da6a3ce929d0e0e4736 message="payment timeout"
```

1. Trong Loki datasource → Additional settings → Derived fields, thêm Name `TraceID`.
2. Type Regex in log line; regex `trace_id=([0-9a-fA-F]{32})` cho mẫu 32 hex.
3. Bật Internal link, chọn Tempo datasource; Query `${__value.raw}`.
4. Dùng Show example log message kiểm tra capture group.
5. Cấu hình Tempo Trace to logs để có chiều ngược lại.
6. Click log line, so raw ID và xác minh trace tồn tại.

**Tiêu chí đạt:** biết derived field chỉ tạo link, không tạo trace; biết cả hai datasource cần cấu hình cho correlation hai chiều.

## 25. Bài thực hành F — Trực ca và incident review

**Mục tiêu:** chọn hai cấu hình hiển thị cho hai nhiệm vụ.

| Tiêu chí | Trực ca | Incident review |
| --- | --- | --- |
| Sort | Newest first | Oldest first |
| Mục tiêu | Sự kiện mới nhất | Trình tự lịch sử |
| Dedup | None nếu tần suất quan trọng | None để kiểm chứng occurrences |
| Timestamp | Hiển thị | Hiển thị, timezone rõ |
| Details | Mở khi cần | Dùng thường xuyên |
| Links | Explore/Tempo | Incident/Tempo/runbook |

Tạo hai bản cấu hình lab, chọn time range phù hợp, thử đọc lỗi mới nhất và tái dựng diễn tiến, sau đó ghi query/filter để người khác tái hiện.

## 26. Bài thực hành G — Limit, infinite scroll và hiệu năng

**Mục tiêu:** hiểu vì sao không thấy mọi logs trong time range.

1. Dùng time range ngắn, ghi số dòng và thời gian tải.
2. Mở rộng time range, giữ query.
3. Kiểm tra Max data points trong Query options.
4. Kiểm tra Loki data source Max lines.
5. Bật infinite scrolling và quan sát request tiếp theo.
6. Thêm stream selector/line filter để giảm phạm vi.
7. So query latency và khả năng đọc trên browser.

Không tăng limit không giới hạn. Ghi rõ panel render tối đa bao nhiêu rows và có infinite scrolling hay không.

## 27. Troubleshooting: thứ tự, màu, fields và hiển thị

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Log mới nhất nằm cuối | Order đang Oldest first | Đổi Newest first nếu phục vụ trực ca |
| Timestamp trong message khác thứ tự panel | Field timestamp nguồn khác body | Kiểm tra timestamp entry/collector |
| Hai logs cùng timestamp nhưng thứ tự khác | Độ phân giải thấp hoặc nhiều streams | Dùng trace/span/request ID |
| Mọi log đều Unknown | Thiếu level label hoặc content không nhận diện | Kiểm tra level/detected_level/lvl/loglevel |
| Error được tô Info | Field mapping/normalization sai | Kiểm tra raw level và logger schema |
| JSON dài khó đọc | Prettify tắt hoặc wrapping | Bật Prettify JSON/Wrap lines |
| Plaintext bị định dạng lạ | Prettify JSON chỉ dành JSON | Tắt với non-JSON |
| Fields không xuất hiện thành columns | Chưa chọn displayed fields hoặc version không hỗ trợ | Mở details, kiểm tra Enable columns |
| Không thấy labels chung | Unique labels chỉ hiện labels không chung | Mở log details |
| Trace ID không có link | Derived field regex không match/internal link chưa bật | Dùng Show example log message |
| Tempo mở nhưng không có trace | Trace chưa ingest/hết retention/ID sai | So raw ID và datasource |
| Trace to logs không xuất hiện | Thiếu cấu hình một phía/tag không khớp | Kiểm tra Tempo và Loki settings |
| Dedup Exact vẫn nhiều dòng | Message khác ngoài ISO datetime | Kiểm tra Exact semantics |
| Dedup Numbers gộp latency | Mode bỏ khác biệt số | Tắt dedup khi numbers là bằng chứng |
| Signature làm mất khác biệt | Signature rất mạnh | Dùng None hoặc Exact |
| Đếm lỗi thấp sau dedup | Đếm rows đã deduplicate | Dùng raw query/metric count |
| Cuộn không tải thêm | Infinite scrolling tắt hoặc backend limit hết | Kiểm tra query/data source limits |
| Logs panel chậm | Time range rộng, selector rộng, nhiều lines/fields | Thu hẹp labels/time/filter |
| Filter level không đổi query | Control lọc kết quả hiển thị | Xem LogQL riêng |
| JSON parser lỗi | Dòng không hợp lệ/schema thay đổi | Lọc __error__ và kiểm tra raw log |
| Field đổi tên sau parse | Sanitization/collision | Inspect output, kiểm tra _extracted |
| Download không hiện | Show controls tắt | Bật Show controls nếu policy cho phép |
| Download lộ dữ liệu nhạy cảm | Raw field vẫn tồn tại | Redact ở ingest, review permissions |
| Sau provisioning mất option | JSON/source ghi đè UI | Cập nhật nguồn cấu hình và test reload |

## 28. Checklist trước khi phát hành Logs panel

1. Query scope có service/environment phù hợp?
2. Time range và timezone có rõ?
3. Order có đúng mục tiêu?
4. Timestamp có bật khi cần?
5. Precision có tương ứng nguồn?
6. Level có được nhận diện đúng?
7. Unknown có được kiểm tra raw fields?
8. Màu không thay thế đánh giá tác động?
9. Wrap lines có phù hợp message?
10. Prettify JSON chỉ dùng cho JSON?
11. Highlighting không bị hiểu là parser?
12. Columns chỉ chứa fields cần thiết?
13. Inline/Sidebar phù hợp kích thước panel?
14. Unique labels có được hiểu đúng?
15. Dedup có làm mất occurrences/numeric differences?
16. Infinite scroll có hướng tải đúng?
17. Max data points và Max lines đã kiểm tra?
18. LogQL selector/filter/parser đúng thứ tự?
19. Parser errors có thể được tìm thấy?
20. Labels không chứa trace_id/request_id cardinality cao tùy tiện?
21. Structured metadata được dùng phù hợp?
22. Derived field regex có capture group đúng?
23. Tempo và Loki đã cấu hình hai chiều nếu cần?
24. Logs/exports không lộ secrets/PII?
25. RBAC/data source permissions đúng?
26. Query range/line limits phù hợp hiệu năng?
27. Provisioning giữ được options và datasource settings?
28. Đã thử nhiều levels/services, parse fail và thiếu trace ID?

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Muốn log mới nhất nằm trên cùng, chọn gì?

*Đáp án:* **Order = Newest first**.

**Câu 2.** Timestamp resolution Nanoseconds có tạo độ chính xác mới không?

*Đáp án:* Không; chỉ thay cách hiển thị độ chính xác mà nguồn cung cấp.

**Câu 3.** Grafana ưu tiên tìm log level từ label names nào?

*Đáp án:* `level`, `detected_level`, `lvl`, `loglevel` theo thứ tự khớp đầu tiên; nếu không có, thử nhận diện nội dung.

**Câu 4.** Prettify JSON có tác dụng với plaintext stack trace không?

*Đáp án:* Không; dành cho JSON logs.

**Câu 5.** Indexed labels và parsed fields có giống nhau không?

*Đáp án:* Không; indexed labels xác định Loki streams, parsed fields được trích xuất khi query.

**Câu 6.** Vì sao không nên dùng trace_id làm indexed stream label?

*Đáp án:* Cardinality rất cao, có thể tạo nhiều streams; thường phù hợp structured metadata/parsed field hơn.

**Câu 7.** Dedup Numbers có rủi ro gì khi điều tra latency?

*Đáp án:* Bỏ qua khác biệt do số, có thể gộp các dòng có latency khác nhau.

**Câu 8.** Infinite scrolling có đảm bảo tải mọi logs không?

*Đáp án:* Không; phụ thuộc query range, data source limit và dữ liệu còn truy vấn được.

**Câu 9.** Vì sao log có trace ID nhưng chưa mở được Tempo trace?

*Đáp án:* Derived field chưa cấu hình/regex sai, hoặc trace chưa ingest/hết retention/quyền không cho phép.

**Câu 10.** Cần cấu hình ở đâu cho correlation Tempo ↔ Loki hai chiều?

*Đáp án:* Tempo data source cấu hình Trace to logs; Loki data source cấu hình Derived fields để log mở trace.

**Câu 11.** Unique labels có hiển thị mọi labels không?

*Đáp án:* Không; chỉ hiện labels không chung. Mở log details để xem đầy đủ.

**Câu 12.** Vì sao không lấy số rows đang thấy sau Dedup làm tổng lỗi?

*Đáp án:* Dedup chỉ thay cách hiển thị; nhiều records có thể được gom trong danh sách.

## 30. Tài liệu tham khảo chính thức và kiểm tra theo phiên bản

Giao diện Logs panel và các tùy chọn thay đổi theo Grafana release. Đối chiếu với phiên bản đang vận hành:

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/logs/): log format, level detection, timestamps, wrapping, JSON, columns, details, unique labels, deduplication, order, infinite scrolling.
- [Grafana — View logs](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/): thao tác fields, log details, filters và trace links.
- [Grafana — Configure Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/configure/): Max lines, Derived fields, regex/label match, internal links và `${__value.raw}`.
- [Grafana — Configure trace to logs correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-logs/): cấu hình hai chiều giữa Tempo và Loki.
- [Grafana Loki — Log queries](https://grafana.com/docs/loki/latest/query/log_queries/): stream selector, pipeline, parser JSON/logfmt/pattern/regexp/unpack và parser errors.
- [Grafana — Logs in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/logs-integration/): controls, sort direction, dedup và filter levels.

Tên menu/tùy chọn có thể không có ở bản cũ hoặc visualization/plugin khác. Các schema, services và trace IDs trong bài chỉ là ví dụ huấn luyện.

## 31. Tổng kết

Để **hiển thị thứ tự, mức độ và trường dữ liệu trong Logs panel**, cần làm rõ ba lớp:

- **Thứ tự:** Newest first phù hợp trực ca; Oldest first giúp tái dựng lịch sử. Timestamp, timezone và clock skew vẫn quyết định ý nghĩa trình tự.
- **Mức độ:** Grafana nhận diện từ `level`, `detected_level`, `lvl`, `loglevel` rồi mới thử nhận diện nội dung. Unknown cần được kiểm tra ở nguồn; màu không chứng minh mức độ tác động.
- **Trường dữ liệu:** Labels, structured metadata và parsed fields có vai trò khác nhau. Chọn fields quan trọng thành columns, mở log details để đọc phần còn lại và dùng derived fields để mở trace khi ID hợp lệ.

Các tùy chọn **Wrap lines, Prettify JSON, Enable columns, Unique labels, Deduplication, Show controls, Infinite scrolling và Max data points** thay đổi cách đọc/duyệt kết quả; chúng không sửa nội dung đã ingest hoặc thay thế truy vấn. Khi điều tra, kiểm tra raw log, query, time range và giới hạn nguồn. Khi chia sẻ dashboard, bảo vệ logs/exports khỏi lộ thông tin nhạy cảm.

Một Logs panel tốt giúp người trực nhìn thấy **dòng mới, severity, message và fields định danh đúng lúc**, rồi chuyển từ Loki sang Tempo hoặc đối chiếu Prometheus mà không đánh tráo timestamp, bỏ mất occurrences hay suy luận quá mức từ màu sắc.
