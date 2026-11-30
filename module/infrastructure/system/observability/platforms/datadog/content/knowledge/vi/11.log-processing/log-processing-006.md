# Chuẩn hóa service, status, message và trace ID

Các ứng dụng có thể gọi cùng một thông tin bằng những tên khác nhau: app_name hoặc component cho dịch vụ, level hoặc severity cho mức log, msg hoặc text cho nội dung. Nếu chỉ parse mà chưa chọn trường chính thức, dữ liệu vẫn có thể khó tìm và không liên kết được với APM.

Bài này hướng dẫn chuẩn hóa bốn trường service, status, message và trace ID trong Datadog. Mục tiêu là biến những schema khác nhau thành ngữ cảnh nhất quán, đồng thời giữ đúng ý nghĩa của sự kiện và ID được ứng dụng tạo ra.

## 1. Phân biệt thuộc tính nguồn với trường chính thức

| Thuộc tính nguồn có thể gặp | Trường chính thức cần đạt | Vai trò |
|---|---|---|
| app_name, app_component, Workload | service | Danh tính dịch vụ tạo log |
| severity_text, log_level, level | status | Mức độ nghiêm trọng |
| display_text, msg, summary_text | message | Nội dung chính của log |
| correlation.trace_id, dd.trace_id | trace_id | Liên kết log với trace tương ứng |

Một thuộc tính `app_component:checkout-api` tồn tại trong JSON không tự chứng minh official service là checkout-api. Tương tự, một trường có tên request_id không tự trở thành trace ID.

Datadog có các reserved attributes tham gia trải nghiệm Logs và kết nối tín hiệu. Chuẩn hóa là chọn đúng nguồn cho các trường đó, không chỉ đổi nhãn cột trên dashboard. [Attributes and Aliasing](https://docs.datadoghq.com/logs/log_configuration/attributes_naming_convention/).

Ba thao tác cần tách riêng:

1. **Parse:** đưa thông tin từ text hoặc JSON thành thuộc tính.
2. **Chuẩn hóa giá trị:** thống nhất tên dịch vụ, severity hoặc cấu trúc nội dung theo hợp đồng.
3. **Remap:** chọn thuộc tính làm trường chính thức.

Một parser có thể hoàn thành bước đầu nhưng chưa hoàn thành hai bước sau.

## 2. Ưu tiên hợp đồng tại ứng dụng và cấu hình triển khai

Nếu có thể sửa nguồn, hãy thống nhất service, env và version ở cấu hình triển khai, giữ severity có tập giá trị rõ và phát JSON có schema ổn định.

Ví dụ nguồn hiện đại có thể dùng message/status cùng các trường correlation được SDK hỗ trợ. Khi JSON preprocessing hoặc integration đã ánh xạ đúng, không cần thêm một bộ remapper trùng chức năng.

Pipeline chuẩn hóa hữu ích khi:

- Hỗ trợ ứng dụng cũ chưa thay formatter ngay.
- Tích hợp sản phẩm bên ngoài có tên field riêng.
- Chuyển đổi dần nhiều schema về một mô hình chung.
- Parse text log rồi chọn các field đã trích xuất.

Không dùng pipeline để sửa mọi xung đột bằng phỏng đoán. Nếu cùng một event chứa hai service khác nhau do cấu hình tracer và logger không thống nhất, cần xác định giá trị đúng từ kiến trúc ứng dụng.

## 3. Preprocessing chạy trước pipeline tùy chỉnh

JSON logs có khả năng được parse tự động, sau đó các reserved attributes có thể được xác định qua preprocessing. Các pipeline phù hợp tiếp tục chạy processor theo thứ tự.

```mermaid
flowchart LR
    A["Log từ ứng dụng"] --> B["Thu thập và ranh giới event"]
    B --> C["JSON preprocessing hoặc parsing phù hợp"]
    C --> D["Thuộc tính nguồn"]
    D --> E["Chuẩn hóa giá trị"]
    E --> F["Service / Status / Message / Trace remapper"]
    F --> G["Trường chính thức và truy vấn"]
```

Sơ đồ là mô hình để giải thích các bước; một integration có thể đã cung cấp nhiều phần xử lý bên trong pipeline của nó.

Vì preprocessing đi trước, việc thêm một processor cuối pipeline không có nghĩa mọi reserved value trước đó đều bị thay thế. Các processor có quy tắc xung đột riêng. [Log Pipelines](https://docs.datadoghq.com/logs/log_configuration/pipelines/).

Trước khi thêm remapper, mở một log mẫu và kiểm tra các trường chính thức hiện tại, JSON nguồn, pipeline khớp và processor đã có.

## 4. Ví dụ schema cũ cần chuẩn hóa

Giả sử Agent thu một JSON log như sau:

```json
{
  "message": "Legacy envelope: see display_text",
  "app_component": "checkout-api",
  "severity_text": "ERROR",
  "display_text": "Payment provider timed out while submitting checkout",
  "summary_text": "Checkout submission failed",
  "correlation": {
    "trace_id": "6a000000000000001234567890abcdef",
    "span_id": "1234567890abcdef"
  },
  "operation": "submit",
  "http": {
    "status_code": 504
  },
  "lab_run": "normalize-01",
  "record_id": "event-001"
}
```

Các ID trong mẫu chỉ minh họa cấu trúc. Khi kiểm chứng liên kết APM, dùng ID thực do SDK của request thử sinh ra; mẫu tĩnh không tạo ra một trace thật trên Datadog.

Giả sử nguồn đã có source checkout-custom và tag env:lab. Mục tiêu sau chuẩn hóa:

| Trường | Giá trị mong muốn |
|---|---|
| service | checkout-api |
| status | error |
| message | Payment provider timed out while submitting checkout |
| trace ID chính thức | ID tương ứng correlation.trace_id, được giữ nguyên |
| operation và http.status_code | Giữ làm thuộc tính nghiệp vụ |
| lab_run và record_id | Giữ để xác minh lô thử |

Không có nhu cầu biến mã HTTP 504 thành status 504. Nó vẫn ở http.status_code; severity của event đến từ severity_text theo hợp đồng mẫu.

## 5. Service Remapper: chọn danh tính dịch vụ

Với app_component đã mang giá trị chuẩn checkout-api:

```json
{
  "type": "service-remapper",
  "name": "Use application component as service",
  "is_enabled": true,
  "sources": ["app_component"]
}
```

Processor chọn thuộc tính làm official service. Nó không tự biết CheckoutAPI, checkout-api-prod và checkout_api có phải cùng một dịch vụ hay không. Nếu có các biến thể đó, chuẩn hóa giá trị bằng mapping rõ hoặc sửa nguồn trước khi remap.

Service cần tương ứng với danh tính trong APM khi cùng một ứng dụng. Dùng env để phân biệt lab/prod và version để phân biệt bản triển khai; tránh tạo một service mới cho mỗi host hoặc mỗi release mà không có chủ đích.

Service Remapper có quy tắc về processor đầu tiên được áp dụng, không phải cứ remapper đặt sau sẽ ghi đè. Kiểm tra thứ tự khi nhiều pipeline cùng khớp log. [Service Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/service_remapper/).

Nếu service đã được Agent hoặc Unified Service Tagging cung cấp đúng, hãy giữ một nguồn chịu trách nhiệm chính. Không tạo thêm giá trị cạnh tranh chỉ vì JSON có một tên gần giống.

## 6. Status Remapper: đưa severity về ngữ nghĩa chung

Với severity_text chứa các mức như INFO, WARN và ERROR:

```json
{
  "type": "status-remapper",
  "name": "Use application severity",
  "is_enabled": true,
  "sources": ["severity_text"]
}
```

Status Remapper áp dụng mapping severity được hỗ trợ. Ví dụ WARN có thể thành warning, ERROR thành error; các số nguyên 0–7 có ý nghĩa theo chuẩn Syslog. Một giá trị tùy ý không nhất thiết được diễn giải đúng mong muốn. [Log Status Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_status_remapper/).

Nếu framework dùng mức số như 10, 20, 30, 40, 50, cần một mapping theo framework trước khi chọn official status. Không đưa trực tiếp số 50 vào rồi giả định đó là error.

Đối với status suy từ HTTP:

| Dữ liệu | Ý nghĩa |
|---|---|
| http.status_code = 504 | Kết quả HTTP |
| severity_text = ERROR | Severity của bản ghi |
| status = error | Severity chính thức sau remap |

Khi tổ chức muốn suy severity từ HTTP code, dùng một quy tắc có tên, có phạm vi và có xử lý cho các nhóm mã. Không làm quy tắc đó vô tình áp dụng lên mọi log nghiệp vụ của service.

Một bản ghi info về retry dự kiến và một exception nghiêm trọng có thể cùng chứa HTTP 503 nhưng cần thông điệp và mức xử lý khác nhau. Chuẩn hóa phải giữ ý nghĩa vận hành.

## 7. Message Remapper: chọn nội dung chính

Với schema mẫu, display_text là thông điệp dễ đọc, còn summary_text là phương án dự phòng:

```json
{
  "type": "message-remapper",
  "name": "Use display text with summary fallback",
  "is_enabled": true,
  "sources": ["display_text", "summary_text"]
}
```

Danh sách sources biểu diễn thứ tự nguồn thay thế khi một thuộc tính không tồn tại. Nó không nối tất cả chuỗi thành một message.

Nếu cần ghép mã lỗi với nội dung, tạo một thuộc tính chuỗi theo thiết kế, chẳng hạn qua String Builder, rồi remap thuộc tính đó. Kiểm tra trường hợp thiếu từng phần thay vì để message trở thành một chuỗi khó hiểu. [Log Message Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_message_remapper/).

Đặt Message Remapper sau các parser còn cần đọc message gốc. Nếu thay message quá sớm, một Grok Parser phía sau có thể không còn thấy prefix, ID hoặc timestamp mà nó đang chờ.

Giữ các chi tiết có cấu trúc như error.code, operation hoặc http.status_code trong thuộc tính riêng. Không nhét toàn bộ chúng vào message rồi bỏ field, vì điều đó làm việc lọc và thống kê khó hơn.

Nếu cần giữ raw message để điều tra, xác định rõ nơi lưu và phạm vi cần giữ. Nhân đôi toàn bộ nội dung lớn cho mọi event có thể làm payload tăng mà không cần thiết.

## 8. Trace ID là danh tính trace, không phải ID tùy ý

Một trace có thể bao gồm nhiều span đi qua nhiều service. Trace ID nhận diện trace; span ID nhận diện một span trong trace đó. Request ID của ứng dụng, order ID và correlation ID tùy chỉnh không tự bằng trace ID của SDK.

Để liên kết log với trace, log phải chứa ID của context tracing đúng tại lúc phát log. Sau đó ID cần được parse và được Datadog nhận làm trường correlation chính thức.

```json
{
  "type": "trace-id-remapper",
  "name": "Use application trace correlation",
  "is_enabled": true,
  "sources": ["correlation.trace_id"]
}
```

Trace Remapper chọn thuộc tính nguồn làm trace ID gắn với log. Nếu SDK đã inject dd.trace_id và preprocessing/integration đã xử lý đúng, có thể không cần processor tùy chỉnh này. [Trace Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/trace_remapper/).

Không tạo một trace ID ngẫu nhiên ở pipeline để lấp ô trống. Giá trị đó không khớp trace ứng dụng đã gửi và có thể khiến việc điều tra khó hiểu hơn.

Log khởi động, log scheduler hoặc thao tác ngoài một span đang hoạt động có thể không có trace ID. Đó là trường hợp cần được định nghĩa trong schema, không phải lý do gán cùng một ID giả cho mọi log.

## 9. Giữ ID dạng chuỗi và giữ nguyên biểu diễn được hỗ trợ

Một trace ID có thể vượt khả năng biểu diễn chính xác của kiểu số phổ thông trong các công cụ trung gian. Nếu parse nó thành số thực, ID có thể bị làm tròn trước khi tới remapper.

Nguyên tắc:

- Serialize trace và span ID thành chuỗi.
- Với text log, dùng matcher giữ chuỗi thay vì matcher số.
- Giữ nguyên ID do SDK và cấu hình tương thích cung cấp.
- Không tự bỏ số 0 đầu, rút ngắn ID hoặc đổi hệ cơ số theo phỏng đoán.
- Kiểm tra cả đoạn đường từ formatter tới collector.

Datadog có hỗ trợ các dạng ID theo SDK và cơ chế tracing, bao gồm triển khai có 128-bit trace ID. Không áp dụng một quy tắc “mọi ID phải là số thập phân 64-bit” cho tất cả ứng dụng.

Một rule text minh họa:

```text
legacy_context service=%{notSpace:app_component} level=%{word:severity_text} trace_id=%{notSpace:correlation.trace_id} %{data:display_text}
```

Với log tương ứng:

```text
service=checkout-api level=ERROR trace_id=6a000000000000001234567890abcdef Payment provider timed out
```

Rule giữ ID dưới dạng chuỗi. Nó không xác nhận trace thật có tồn tại; bước đó thuộc kiểm chứng correlation.

Tài liệu xử lý log correlation nhấn mạnh parse trace/span ID thành chuỗi và remap đúng reserved attribute. [Correlated Logs Troubleshooting](https://docs.datadoghq.com/tracing/troubleshooting/correlated-logs-not-showing-up-in-the-trace-id-panel/).

## 10. Span ID bổ sung độ chính xác khi cần

Nếu có span_id thực, có thể dùng Span Remapper theo schema tương ứng:

```json
{
  "type": "span-id-remapper",
  "name": "Use application span correlation",
  "is_enabled": true,
  "sources": ["correlation.span_id"]
}
```

Span ID không thay cho trace ID. Một ID span đứng riêng cũng không thể hiện đầy đủ trace mà nó thuộc về.

Có thể chuẩn hóa trace ID trước để liên kết tổng thể, rồi thêm span correlation khi nguồn và SDK cung cấp đúng. Giữ cả hai ID là chuỗi và cùng context, không lấy trace ID của request này ghép với span ID của một tác vụ khác. [Span Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/span_remapper/).

Trong luồng bất đồng bộ, việc truyền context phải đúng trước lúc logger đọc ID. Pipeline không thể biết ID cũ bị rò từ thread pool là của request nào nếu dữ liệu nguồn đã sai.

## 11. SDK injection giải quyết nguồn context

Tùy ngôn ngữ và logger, Datadog SDK có khả năng inject trace/span ID cùng ngữ cảnh service. Cấu hình cụ thể phụ thuộc phiên bản và logger được hỗ trợ.

Với Java, chẳng hạn, cần kiểm tra tracer có chạy, log injection có hiệu lực và formatter có serialize các trường correlation đúng. Một giá trị trong MDC không tự xuất hiện nếu layout hoặc JSON encoder bỏ nó. [Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Khi thao tác ngoài một span hoạt động, API correlation có thể không cung cấp ID hợp lệ. Hãy giữ trường hợp không có context là không có context, thay vì ép nó thành một trace có thật.

Bộ tag env, service và version cần thống nhất giữa logs và APM để lọc đúng phạm vi. Chúng giúp liên kết ngữ cảnh, còn trace ID giúp xác định đúng trace cụ thể.

Sau khi correlation cấu hình đúng, log vẫn có thể trỏ tới trace không được ingest hoặc không được giữ vì logs và traces có cơ chế sampling/retention độc lập. Điều đó không tự chứng minh remapper sai. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/).

## 12. Cấu trúc pipeline mẫu

Với JSON schema cũ ở mục 4, một pipeline lab có thể có filter dựa trên ngữ cảnh đã tồn tại:

```text
source:checkout-custom env:lab
```

Trình tự mẫu:

| Bước | Vai trò |
|---|---|
| Parse JSON tự động hoặc Grok khi đầu vào là text | Có app_component, severity_text, display_text và correlation.trace_id |
| Mapping giá trị khi cần | Chuyển biến thể dịch vụ/severity về hợp đồng |
| Service Remapper | Chọn service |
| Status Remapper | Chọn severity chính thức |
| Trace/Span Remapper | Chọn correlation từ ID đã có |
| Message Remapper | Chọn thông điệp sau các parser còn cần raw message |

Các payload processor trong bài mô tả cấu hình, không phải lệnh đã được gửi vào tài khoản Datadog.

Không lọc pipeline theo một service chỉ được chính Service Remapper bên trong nó tạo ra nếu service đó chưa tồn tại lúc chọn pipeline. Dùng source, tag hoặc thuộc tính đã có, rồi kiểm chứng filter bằng log mẫu.

Kiểm tra các pipeline tích hợp trước và sau. Các remapper service/status/message/trace có quy tắc ưu tiên khác với các processor thông thường; không dùng giả định “pipeline cuối cùng sẽ sửa hết”.

## 13. Các tình huống xung đột cần có quyết định rõ

| Tình huống | Quyết định thiết kế |
|---|---|
| Agent service là checkout-api, app_component là checkout-worker | Xác định dịch vụ thật của nguồn, sửa cấu hình xung đột |
| severity_text là WARN nhưng message ghi ERROR | Theo hợp đồng severity, điều tra formatter nếu không nhất quán |
| display_text trống, summary_text có nội dung | Thử riêng hành vi trường trống và trường vắng, xác định fallback |
| Có dd.trace_id và correlation.trace_id khác nhau | Chọn nguồn context đáng tin, điều tra injection |
| Message Remapper làm parser sau đó No Match | Đổi thứ tự hoặc đổi source attribute của parser |
| ID có ở JSON nhưng không có liên kết | Kiểm tra parse, remap, định dạng, trace sẵn có và time range |
| Log không có span đang hoạt động | Cho phép thiếu correlation theo schema |
| Một integration đã chuẩn hóa đúng | Giữ luồng chuẩn, tránh remapper trùng |

Trong một log có hai ID khác nhau, không ưu tiên giá trị trông dài hơn chỉ vì nó có vẻ mới hơn. Lần theo context tracer và nguồn phát để biết ID nào đúng.

Một chuỗi tên dịch vụ chuẩn hóa cũng phải có ý nghĩa kiến trúc. Mapping mọi ứng dụng về cùng một service để dễ tìm sẽ làm mất khả năng phân biệt nguồn.

## 14. Kiểm chứng bằng một request thật

Dùng một ứng dụng lab đã instrument APM và có luồng thu thập logs đang hoạt động. Chọn một request có thể tạo log trong span đang hoạt động.

1. Phát request A có record_id riêng.
2. Ghi lại trace ID thực từ công cụ hoặc SDK tương ứng.
3. Tìm log bằng record_id hoặc thuộc tính lab.
4. Xác nhận official service, status và message.
5. Đi từ log tới trace hoặc từ trace tới các log correlation.
6. Phát request B, xác nhận ID khác và không kéo nhầm log của A.
7. Thử một log ngoài span để xem trường hợp thiếu ID được xử lý đúng.
8. Nếu có async work, kiểm tra context của tác vụ đó.

Ví dụ truy vấn bắt đầu:

```text
env:lab @lab_run:normalize-01 @record_id:event-001
```

Sau đó xác minh trường chính thức:

```text
service:checkout-api env:lab status:error @lab_run:normalize-01
```

Khi có trace ID thật, có thể tìm bằng reserved trace_id theo khả năng truy vấn của giao diện. Một field nguồn như correlation.trace_id có thể được tìm với @ nếu còn được giữ; nó không thay thế bằng chứng official correlation.

Trace/span ID có thể được trình bày đặc biệt hoặc không nằm trong danh sách thuộc tính thông thường tùy trải nghiệm giao diện. Dùng chức năng correlation và truy vấn đúng trường thay vì chỉ dựa vào việc nhìn thấy một cột.

## 15. Phân biệt log cùng host với log cùng trace

Trong trang trace, một số chế độ xem log có thể lọc theo host, container hoặc pod trong khoảng thời gian liên quan. Thấy log ở đó chưa tự chứng minh đã remap trace ID.

| Kiểu liên hệ | Ý nghĩa |
|---|---|
| Cùng host và thời gian | Có thể liên quan hạ tầng nhưng chưa chắc cùng request |
| Cùng container/pod | Cùng workload thực thi, vẫn có nhiều request |
| Cùng service | Cùng ứng dụng, phạm vi rộng |
| Cùng trace ID | Cùng trace theo ID được gắn |
| Cùng span ID tương ứng | Ngữ cảnh chi tiết hơn trong trace |

Khi kiểm chứng, chọn đúng chế độ theo trace ID và đối chiếu hai request độc lập. Điều này phát hiện trường hợp liên kết trông có vẻ thành công chỉ vì mọi log cùng chạy trên một host.

Nếu trace không còn tìm được, kiểm tra khoảng thời gian, site/organization, quyền truy cập và cách traces được ingest/retained trước khi sửa remapper.

## 16. Theo dõi kết quả sau thay đổi

Thay đổi pipeline ở intake tác động log mới. Phát một lô mới có lab_run khác, giữ mẫu trước/sau và kiểm tra các tài sản phụ thuộc:

- Saved view còn chọn đúng service không?
- Log monitor dùng status chính thức có nhận đúng tập sự kiện không?
- Message mới còn giữ thông tin phục vụ điều tra không?
- Truy vấn dựa vào field nguồn còn cần thiết hay nên chuyển sang chuẩn?
- Correlation có trỏ đúng trace thay vì một ID bị làm tròn hoặc cũ?

Không suy ra thiếu log chỉ từ việc số lượng trong một service giảm sau chuẩn hóa. Log có thể đã chuyển sang service đúng; cần đối chiếu tổng lô thử và scope trước/sau.

Khi kết quả bất thường, tách việc “thuộc tính không có”, “remapper chưa chạy”, “remapper khác đã chạy trước” và “trace đích không sẵn có”. Mỗi trường hợp cần bằng chứng khác nhau.

## 17. Bài thực hành và câu hỏi tự kiểm tra

Chuẩn bị ba mẫu lab: một event đủ bốn nhóm field, một event dùng message fallback và một event ngoài trace context. Nếu có nguồn text, parse field nguồn trước rồi áp dụng cùng hợp đồng chuẩn hóa.

Bảng hoàn thành:

| Mục | Bằng chứng |
|---|---|
| Service | Giá trị chính thức khớp APM và kiến trúc |
| Status | Severity nguồn được ánh xạ đúng |
| Message | Nội dung chính đúng, fallback được thử |
| Trace ID | Giữ chuỗi từ context thật, không bị đổi |
| Correlation | Request A và B trỏ tới đúng trace riêng |
| Không có context | Không tạo ID giả |
| Thứ tự pipeline | Không có remapper cạnh tranh ngoài dự kiến |
| Phạm vi thay đổi | Log mới và tài sản phụ thuộc đã được đối chiếu |

Tự kiểm tra:

- Vì sao app_component đã parse chưa chắc là official service?
- Chuẩn hóa giá trị khác chọn field nguồn như thế nào?
- Vì sao số HTTP 500 không nên được đưa trực tiếp vào Status Remapper như severity?
- Sources của Message Remapper là fallback hay phép nối chuỗi?
- Vì sao Message Remapper thường cần đặt sau parser còn đọc raw message?
- Request ID có tự trở thành trace ID khi đổi tên không?
- Vì sao parse ID bằng kiểu số có thể phá correlation?
- Log ngoài span có bắt buộc phải có trace ID không?
- Vì sao trace bị sampling không giữ được chưa chắc là lỗi pipeline?
- Thấy log ở chế độ cùng host có chứng minh correlation theo trace ID không?

Chuẩn hóa hoàn tất khi các trường chính thức phản ánh đúng nguồn, mức log, thông điệp và context tracing thực tế. Kết quả cần được chứng minh bằng log mới và request thật, không chỉ bằng tên field hoặc một preview có vẻ hợp lệ.