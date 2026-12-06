# Che hoặc loại dữ liệu nhạy cảm trước khi xuất

OpenTelemetry Collector có thể lọc, xóa hoặc biến đổi telemetry trước khi gửi đến backend. Đây là lớp bảo vệ quan trọng vì traces, metrics và logs có thể chứa access token, cookie, thông tin cá nhân, dữ liệu thanh toán, câu lệnh SQL hoặc nội dung request/response. Nếu dữ liệu nhạy cảm được xuất nguyên vẹn, nó có thể xuất hiện trong nhiều hệ thống lưu trữ, dashboard, bản sao lưu và công cụ phân tích.

Chính sách an toàn nên bắt đầu từ ứng dụng: chỉ tạo những trường thực sự cần cho chẩn đoán và loại secret trước khi telemetry rời tiến trình. Collector bổ sung lớp kiểm soát tập trung để xử lý dữ liệu đến từ nhiều ứng dụng, chuẩn hóa schema và phòng trường hợp nguồn phát bỏ sót. Không nên xem redaction tại Collector là lý do để gửi toàn bộ dữ liệu thô qua mạng.

## 1. Xác định dữ liệu nhạy cảm trước khi cấu hình

Trước khi viết processor, cần biết dữ liệu nào không được xuất, dữ liệu nào chỉ được giữ sau khi biến đổi và dữ liệu nào có thể ghi bình thường. Một chính sách thực tế thường phân loại:

| Nhóm dữ liệu | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Bí mật xác thực | `Authorization`, bearer token, API key, cookie phiên, mật khẩu | Xóa hoàn toàn; không hash để thay thế secret |
| Dữ liệu thanh toán | Số thẻ, mã bảo mật, thông tin tài khoản | Loại bỏ; chỉ giữ mã trạng thái hoặc loại phương thức đã được phép |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, định danh cá nhân | Không ghi nếu không cần; nếu cần liên kết thì dùng mã giả danh theo chính sách |
| Dữ liệu request/response | Body, query string, header tùy chỉnh | Chỉ giữ trường allowlist và giới hạn kích thước |
| Dữ liệu database | SQL bind values, connection string, credential | Loại bind values và credential; chỉ giữ operation/database metadata cần thiết |
| Dữ liệu hạ tầng nhạy cảm | Command line đầy đủ, đường dẫn nội bộ, hostname đặc thù | Đánh giá theo mô hình đe dọa; rút gọn hoặc loại khi không cần |
| Metadata quan sát | Trace ID, span ID, service name, route template | Thường giữ để điều tra, nhưng vẫn áp dụng chính sách truy cập và retention |

Không có một danh sách áp dụng cho mọi tổ chức. Chủ sở hữu dữ liệu cần xác định mức độ nhạy cảm, mục đích sử dụng, quyền truy cập và thời gian lưu trước khi quyết định trường nào được phép đi vào telemetry.

## 2. Xác định dữ liệu nằm ở đâu trong telemetry

Một trường nhạy cảm có thể nằm ở nhiều vị trí khác nhau. Chỉ xóa một attribute quen thuộc chưa đủ nếu cùng dữ liệu còn nằm trong body, event hoặc exception message.

| Signal | Vị trí cần kiểm tra | Ví dụ |
|---|---|---|
| Traces | Span attributes, span events, Resource attributes, exception attributes, baggage đã được inject | URL query, header capture, SQL statement, user email |
| Metrics | Data point attributes, Resource attributes, metric exemplars nếu có | User ID, tenant ID, request ID |
| Logs | Log body, LogRecord attributes, Resource attributes, exception/stack trace | Request body, bearer token, cookie, email |

Resource attributes có thể được gắn vào rất nhiều record nên một trường sai ở Resource có thể lan rộng. Baggage có thể được truyền qua nhiều dịch vụ; nếu đưa dữ liệu nhạy cảm vào baggage, dữ liệu có thể tiếp tục xuất hiện ở downstream dù log hoặc span ban đầu đã được làm sạch.

Hãy kiểm tra cả dữ liệu do Java agent tự động thu thập và dữ liệu được thêm thủ công trong mã ứng dụng. Ví dụ, HTTP instrumentation có thể capture headers theo cấu hình; JDBC instrumentation có thể ghi statement; mã nghiệp vụ có thể thêm toàn bộ request object vào span hoặc log.

## 3. Áp dụng data minimization ngay trong ứng dụng

Lớp bảo vệ hiệu quả nhất là không tạo telemetry chứa dữ liệu không cần thiết. Thay vì serialize toàn bộ object, hãy chọn một số trường có ý nghĩa chẩn đoán.

Ví dụ log an toàn hơn:

```java
logger.atWarn()
        .addKeyValue("payment.provider", providerName)
        .addKeyValue("payment.operation", "authorize")
        .addKeyValue("payment.result", "declined")
        .addKeyValue("error.type", "ProviderDeclined")
        .log("Payment authorization did not complete");
```

Ví dụ này ghi loại thao tác và kết quả, không ghi request body, số thẻ hoặc token. API logging cụ thể có thể khác theo SLF4J/Logback/Log4j đang dùng; nguyên tắc là chỉ đưa trường được phép vào record.

Với span thủ công, chỉ thêm thuộc tính có cardinality và độ nhạy phù hợp:

```java
span.setAttribute("payment.provider", providerName);
span.setAttribute("payment.operation", "authorize");
span.setAttribute("payment.result", "declined");
```

Không thêm `Authorization`, cookie, password hoặc raw payment payload vào span. Không dùng `Span.isRecording()` như một điều kiện để bỏ qua bước làm sạch; dữ liệu cần được bảo vệ bất kể sampler có giữ span hay không.

Với Java agent, chỉ bật capture headers, query parameters hoặc SQL text khi có nhu cầu được đánh giá. Tắt capture không cần thiết và kiểm tra tên instrumentation property của đúng phiên bản agent. Cấu hình cụ thể có thể khác giữa các phiên bản.

## 4. Các processor thường dùng để làm sạch

Collector có nhiều component có thể tham gia chính sách dữ liệu. Chọn processor dựa trên loại dữ liệu cần xử lý và component có trong binary đang triển khai.

| Processor | Vai trò | Trường hợp dùng |
|---|---|---|
| `attributes` | Insert, update, hash hoặc delete span/log attributes và các attributes được hỗ trợ | Xóa header, bỏ user identifier hoặc thay giá trị attribute |
| `transform` | Dùng OTTL để sửa, xóa, thay thế hoặc chuẩn hóa dữ liệu trong context được hỗ trợ | Xử lý LogRecord body, span attributes, event hoặc data point attributes |
| `filter` | Loại bỏ toàn bộ telemetry record/mẫu phù hợp điều kiện | Bỏ health-check spans hoặc log debug không cần xuất |
| `redaction` | Áp dụng allowlist/blocklist hoặc che dữ liệu theo khả năng component | Chính sách redaction tập trung khi distribution có component phù hợp |

Tên, cấu hình và signal hỗ trợ của từng processor phụ thuộc phiên bản Collector và distribution. `attributes`, `transform` và `filter` có trong các bản phân phối phổ biến nhưng vẫn cần kiểm tra binary thực tế. Redaction processor có thể thuộc Contrib hoặc một distribution cụ thể; không giả định mọi binary đều có.

Không nhầm thao tác xóa attribute với xóa cả record. `attributes` hoặc `transform` có thể loại một trường nhưng giữ span/log; `filter` có thể loại toàn bộ record nếu điều kiện khớp. Chọn hành vi theo yêu cầu điều tra và chính sách dữ liệu.

## 5. Xóa hoặc hash attributes bằng attributes processor

Attributes processor có thể thực hiện các action như `delete`, `hash`, `insert`, `update` hoặc `upsert` tùy phiên bản. Ví dụ dưới đây xóa những trường không được phép và hash một định danh nội bộ được chính sách cho phép dùng dạng giả danh:

```yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: db.connection_string
        action: delete
      - key: customer.reference
        action: hash
```

Sau đó gắn processor vào từng pipeline cần bảo vệ:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, batch]
      exporters: [otlp]
```

Ví dụ giả định các key trên thực sự tồn tại trong dữ liệu đầu vào và component hỗ trợ các signal đang dùng. Tên attribute phải khớp chính xác với schema thực tế; hãy xem OTLP output trước khi triển khai để tránh xóa nhầm hoặc bỏ sót do khác cách viết.

Hash không đồng nghĩa với ẩn danh tuyệt đối. Hash không khóa có thể bị dò ngược với dữ liệu có miền giá trị nhỏ như email hoặc số điện thoại. Chỉ hash khi có mục đích liên kết rõ ràng, được phép và có đánh giá rủi ro; với credential, cách đúng thường là xóa hoàn toàn.

## 6. Biến đổi body và cấu trúc lồng nhau bằng transform processor

Attributes processor tập trung vào attributes. Dữ liệu nhạy cảm có thể nằm trong LogRecord body hoặc các cấu trúc lồng nhau; khi đó transform processor với OTTL có thể phù hợp hơn.

Ví dụ minh họa xóa attributes và thay token trong body dạng chuỗi:

```yaml
processors:
  transform/log-sanitize:
    error_mode: ignore
    log_statements:
      - context: log
        statements:
          - delete_key(attributes, "http.request.header.authorization")
          - delete_key(attributes, "http.request.header.cookie")
          - replace_pattern(body, "Bearer [A-Za-z0-9._-]+", "Bearer [REDACTED]")
```

`replace_pattern` ở đây minh họa trường hợp body là chuỗi. Nếu body là map/object có cấu trúc, cần thao tác vào key cụ thể theo OTTL type và context tương ứng; không áp dụng một biểu thức chuỗi lên mọi kiểu body. `error_mode: ignore` cũng cần được cân nhắc: nếu câu lệnh biến đổi lỗi, record có thể tiếp tục đi qua mà chưa được làm sạch. Với dữ liệu nhạy cảm, cần chọn error policy an toàn và kiểm thử trường hợp malformed/missing fields.

Có thể dùng `trace_statements` để xử lý span attributes hoặc `metric_statements` để xử lý data point attributes nếu processor version hỗ trợ các context tương ứng. Kiểm tra OTTL functions và context trong tài liệu đúng release. Không giả định một câu lệnh viết cho log body có thể dùng nguyên trạng cho span event hoặc metric datapoint.

## 7. Dùng filter khi cần loại cả record

Có trường hợp record không nên được xuất dưới bất kỳ hình thức nào, ví dụ log chứa nội dung debug không được phép lưu hoặc span của một endpoint kiểm tra nội bộ không cần đưa vào backend. Filter processor có thể loại record theo điều kiện trên attributes, severity hoặc trường được hỗ trợ.

Ví dụ chính sách có thể là:

- Loại log debug từ một namespace cụ thể.
- Loại span health check nếu tổ chức không cần lưu chúng.
- Loại metric có tên thử nghiệm không được phép đi vào pipeline production.

Khi dùng filter, cần hiểu điều kiện là “match thì drop” hay cách biểu diễn tương ứng của phiên bản processor đang triển khai. Một biểu thức đảo điều kiện có thể loại nhầm toàn bộ dữ liệu. Viết test với record khớp và không khớp, sau đó xác nhận số lượng đầu ra.

Không dùng filter thay cho redaction khi chỉ cần loại một trường. Xóa một attribute thường giữ được giá trị chẩn đoán của record; drop cả record có thể làm mất bằng chứng về lỗi hoặc sự kiện quan trọng.

## 8. Redaction processor và allowlist

Một số distribution cung cấp redaction processor với khả năng cho phép một tập key, chặn key theo pattern hoặc làm sạch giá trị. Đây là lựa chọn hữu ích khi tổ chức muốn có policy tập trung, nhưng tên component, cấu hình và maturity phụ thuộc bản build.

Hai hướng chính:

- **Blocklist:** xác định trường hoặc pattern phải xóa/che. Cách này dễ bắt đầu nhưng có thể bỏ sót key mới hoặc cách viết khác.
- **Allowlist:** chỉ giữ những trường được phép. Cách này an toàn hơn cho dữ liệu có cấu trúc rõ và yêu cầu bảo mật cao, nhưng cần cập nhật khi schema thay đổi.

Với dữ liệu có mức nhạy cảm cao, allowlist thường dễ kiểm soát hơn việc cố nhận diện mọi secret có thể xuất hiện. Dù dùng processor nào, cần kiểm tra nó xử lý được body, attributes, events và nested values nào; không giả định một redaction policy áp dụng đệ quy cho mọi cấu trúc.

Trước khi sử dụng, xác nhận component có trong binary bằng lệnh `otelcol components`, kiểm tra cấu hình theo đúng version và validate bằng binary triển khai. Nếu component không có, dùng các processor hiện có hoặc build distribution phù hợp.

## 9. Thứ tự processor trong pipeline

Redaction phải xảy ra trước khi dữ liệu được xuất. Một pipeline thường đặt memory limiter ở đầu, sau đó thực hiện xóa/biến đổi/lọc, rồi batch và exporter:

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Memory limiter]
    B --> C[Sanitize / Redact]
    C --> D[Filter nếu cần]
    D --> E[Batch]
    E --> F[Exporter]
    F --> G[Backend]
```

Ví dụ:

```yaml
service:
  pipelines:
    logs:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, transform/log-sanitize, batch]
      exporters: [otlp]
```

Nếu batch được đặt trước redaction, dữ liệu thô đã nằm trong batch processor trước khi được làm sạch. Dù batch không phải backend lưu trữ dài hạn, vẫn nên đặt policy bảo vệ sớm trong pipeline để giảm số thành phần có thể nhìn thấy dữ liệu nhạy cảm.

## 10. Mọi nhánh fan-out đều phải được bảo vệ

Một receiver có thể đưa cùng telemetry vào nhiều pipeline. Nếu chỉ một nhánh có redaction, nhánh còn lại vẫn có thể xuất dữ liệu thô.

```mermaid
flowchart TD
    A[OTLP receiver] --> B[Pipeline primary]
    A --> C[Pipeline archive]
    B --> D[Redaction primary]
    C --> E[Redaction archive]
    D --> F[Backend primary]
    E --> G[Archive backend]
```

Với nhiều pipeline, hãy xác định rõ:

- Receiver nào fan-out đến pipeline nào.
- Pipeline nào có quyền nhận dữ liệu nhạy cảm.
- Mỗi nhánh áp dụng redaction/filter nào trước exporter.
- Có exporter hoặc connector nào chuyển dữ liệu sang một pipeline khác chưa được làm sạch không.
- Debug exporter hoặc diagnostic logs có vô tình in payload thô không.

Không dựa vào việc một nhánh đã xóa trường để cho rằng bản sao ở nhánh khác cũng được làm sạch. Mỗi đường xuất cần có policy độc lập hoặc một điểm làm sạch chung được bảo đảm xảy ra trước khi fan-out.

## 11. Kiểm soát Resource attributes và baggage

Resource attributes thường được gắn vào nhiều telemetry records từ cùng một nguồn. Chỉ giữ các thông tin định danh dịch vụ cần thiết như `service.name`, `service.version`, `deployment.environment.name` và runtime metadata được phép. Không đặt token, email, user ID hoặc thông tin từng request vào Resource.

Baggage có thể được inject vào request downstream. Không dùng baggage làm kho chứa thông tin cá nhân hoặc credential. Nếu baggage không cần cho chẩn đoán, không bật propagation của baggage hoặc lọc key tại biên tin cậy. Việc xóa baggage khỏi span attributes sau khi nhận không nhất thiết loại được header baggage đã được gửi đến dịch vụ khác.

## 12. Bảo vệ metrics và tránh cardinality nhạy cảm

Metric attributes có thể trở thành dimensions của time series. Những key như `user.email`, `session.id`, `request.id` hoặc `payment.card.number` vừa nhạy cảm vừa tạo cardinality rất cao.

Không đưa định danh cá nhân vào metrics để truy vết từng người dùng. Nếu cần đo lường, hãy dùng nhóm có tập giá trị nhỏ như `payment.provider`, `payment.result`, `http.request.method` hoặc `error.type`. Nếu cần điều tra một request cụ thể, dùng trace/log correlation với ID được phép và kiểm soát quyền truy cập.

Khi làm sạch metrics trong Collector, kiểm tra đúng context data point attributes. Xóa một Resource attribute và xóa một datapoint attribute là hai thao tác ở hai phạm vi khác nhau; cần giữ `service.name` để phân biệt nguồn phát nếu policy yêu cầu.

## 13. Dữ liệu exception và stack trace

Exception message và stack trace có thể chứa giá trị từ input, SQL, URL hoặc response downstream. Ví dụ một exception có message `Failed to authorize token=...` có thể làm lộ secret dù attributes riêng đã được xóa.

Nên:

- Không ghi nguyên exception message nếu message có thể chứa dữ liệu đầu vào nhạy cảm.
- Giữ exception type và thông tin lỗi đã làm sạch nếu đủ cho chẩn đoán.
- Giới hạn stack trace theo chính sách và loại bỏ các đoạn chứa payload.
- Kiểm tra span events và log records được tạo từ cùng exception; làm sạch một nơi không đảm bảo nơi còn lại sạch.
- Không đưa credential vào exception text rồi trông chờ Collector nhận diện bằng regex.

## 14. Kiểm thử redaction trước khi production

Một policy redaction cần kiểm thử bằng dữ liệu đại diện, gồm cả trường hợp bình thường và trường hợp xấu:

1. Tạo traces, metrics và logs chứa giá trị giả lập như bearer token, cookie, email, SQL bind value và dữ liệu thanh toán thử.
2. Gửi qua đúng receiver và pipeline dự kiến.
3. Kiểm tra output sau từng processor hoặc dùng exporter kiểm thử để xác nhận trường đã bị xóa/che.
4. Kiểm tra dữ liệu trong Body, nested map, span events, exception attributes, Resource và datapoint attributes.
5. Kiểm tra key có chữ hoa/thường khác nhau, tên alias và pattern gần giống.
6. Kiểm tra giá trị thiếu, null, sai kiểu hoặc payload malformed.
7. Kiểm tra error mode khi transform không thể thực hiện redaction.
8. Kiểm tra từng pipeline khi receiver fan-out và từng exporter/connector.
9. Xác nhận debug logs, retry queues và backend không nhận dữ liệu thô ngoài dự kiến.

Chỉ dùng dữ liệu giả lập trong test; không dùng token, thông tin thanh toán hoặc dữ liệu cá nhân production. Một test chỉ xác nhận processor config hợp lệ không chứng minh policy đã loại được mọi vị trí chứa secret.

## 15. Vận hành và xử lý khi phát hiện rò rỉ

Redaction cần được quản lý như một chính sách bảo mật có thay đổi theo schema và phiên bản ứng dụng:

- Lưu policy cùng cấu hình Collector trong source control.
- Review thay đổi schema log/span attributes khi thêm trường mới.
- Theo dõi số record bị drop hoặc số trường bị loại nếu component cung cấp telemetry nội bộ phù hợp.
- Giới hạn quyền truy cập Collector debug endpoints và diagnostic logs.
- Bảo vệ exporter queues, persistent queues và file buffers vì chúng có thể lưu payload trước khi export.
- Đặt retention và quyền truy cập backend theo mức độ nhạy cảm còn lại của telemetry.
- Khi phát hiện secret đã được xuất, revoke/rotate credential và xử lý bản sao theo quy trình incident response; chỉ xóa ở backend cuối là chưa đủ.

Không bật debug exporter với verbosity cao trong production nếu chưa đánh giá nội dung có thể được in ra. Diagnostic logging của Collector cũng phải tuân thủ chính sách bảo vệ dữ liệu.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ xóa `authorization` attribute | Token có thể còn trong body, event hoặc header khác | Kiểm tra toàn bộ record và schema thực tế |
| Chỉ redaction ở Collector | Secret đã rời ứng dụng trước khi bị xóa | Minimize và sanitize tại nguồn trước khi export |
| Chỉ cấu hình một pipeline | Nhánh fan-out khác có thể xuất dữ liệu thô | Áp dụng policy trên mọi nhánh hoặc làm sạch trước fan-out |
| Hash email/token rồi coi là an toàn | Có thể dò ngược hoặc tái nhận diện | Xóa secret; chỉ pseudonymize khi có policy và đánh giá rủi ro |
| Dùng filter để xóa một trường | Mất toàn bộ record cần điều tra | Dùng attributes/transform để xóa trường |
| Dùng regex cho mọi kiểu body | Không xử lý được map/nested AnyValue hoặc có thể lỗi | Xử lý theo kiểu dữ liệu và OTTL context |
| `error_mode: ignore` nhưng không theo dõi lỗi transform | Record chưa được làm sạch vẫn có thể đi tiếp | Chọn error policy an toàn và test malformed input |
| Redaction processor không có trong binary | Collector không khởi động hoặc không nhận component | Kiểm tra components; dùng distribution/custom build phù hợp |
| Không kiểm tra exception và stack trace | Dữ liệu nhạy cảm còn trong error telemetry | Làm sạch exception source và kiểm tra cả logs lẫn spans |
| Dùng Resource cho user/request data | Dữ liệu lan ra nhiều record và tăng cardinality | Giữ Resource ổn định, đưa dữ liệu sự kiện vào đúng phạm vi hoặc loại bỏ |

## Checklist triển khai

- [ ] Phân loại trường nhạy cảm và xác định dữ liệu được phép xuất.
- [ ] Minimize dữ liệu ngay trong ứng dụng Java/Spring Boot.
- [ ] Kiểm tra auto-instrumentation có capture headers, URL, SQL hoặc message metadata không.
- [ ] Làm sạch span attributes, events, logs body, Resource và metric datapoints theo từng signal.
- [ ] Dùng `attributes` để xóa/thay đổi attribute; dùng `transform` cho body/nested values khi phù hợp.
- [ ] Dùng `filter` chỉ khi cần loại toàn bộ record.
- [ ] Xác nhận redaction processor có trong binary trước khi dùng.
- [ ] Đặt sanitizer trước batch và exporter.
- [ ] Bảo vệ mọi nhánh fan-out và mọi đường connector/export.
- [ ] Không đưa secret vào baggage hoặc Resource attributes.
- [ ] Kiểm thử token giả, PII giả, body, exception, nested values và malformed data.
- [ ] Kiểm soát debug logs, queues, backend access, encryption và retention.
- [ ] Có quy trình rotate/revoke credential nếu dữ liệu nhạy cảm đã bị xuất.

Che hoặc loại dữ liệu nhạy cảm cần được thực hiện từ nguồn phát và kiểm tra lại tại Collector trước khi export. Attributes processor phù hợp để xóa hoặc biến đổi attributes; transform xử lý các cấu trúc và body được hỗ trợ; filter loại cả record; redaction processor có thể cung cấp policy tập trung khi binary có component tương ứng. Khi kiểm tra mọi signal, mọi nhánh fan-out và cả dữ liệu exception, ứng dụng Java/Spring Boot có thể giữ đủ ngữ cảnh chẩn đoán mà không phát tán bí mật sang các hệ thống observability.
