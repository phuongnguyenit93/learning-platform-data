# Theo dõi parser error, response error và XSS signal

Ứng dụng nhận dữ liệu từ browser, API client, file upload, message queue và các service khác. Một phần dữ liệu bị lỗi do client vô tình gửi sai; một phần có thể là input thăm dò parser, tìm cách vượt validation hoặc kích hoạt XSS. Nếu chỉ theo dõi uptime và HTTP 5xx, đội vận hành có thể bỏ lỡ các tín hiệu quan trọng như parser rejection tăng đột biến, request bị WAF chặn, CSP violation hoặc sanitizer liên tục loại bỏ markup nguy hiểm.

**Theo dõi parser error, response error và XSS signal** là thiết kế telemetry để phát hiện bất thường ở các ranh giới parse, xử lý request và render nội dung. Hệ thống cần phân loại lỗi có cấu trúc, liên kết sự kiện qua request/correlation ID an toàn, đo xu hướng theo endpoint và phiên bản, rồi kết hợp nhiều tín hiệu trước khi cảnh báo hoặc điều tra.

Monitoring không thay thế validation, sanitization, output encoding, authorization hay CSP. Nó giúp phát hiện khi các kiểm soát bị sử dụng bất thường, cấu hình thay đổi ngoài ý muốn hoặc có lỗi mới xuất hiện. Telemetry cũng là dữ liệu cần bảo vệ: không ghi raw payload, token, cookie, password, HTML nguy hiểm hoặc thông tin cá nhân chỉ để có thêm ngữ cảnh.

## 1. Ba nhóm tín hiệu cần quan sát

| Nhóm | Nguồn tín hiệu | Câu hỏi vận hành |
|---|---|---|
| Parser error | HTTP parser, JSON/XML/form/multipart parser, schema validator, gateway/WAF | Request bị từ chối vì cú pháp, framing, encoding hay giới hạn nào? Có tăng bất thường theo route hoặc client không? |
| Response error | HTTP status, application error code, gateway/dependency response | Lỗi do request, quyền, conflict, rate limit hay sự cố server? Có endpoint nào đột ngột tăng lỗi? |
| XSS signal | CSP reports, Trusted Types violations, sanitizer events, security test telemetry, WAF patterns | Có markup, URL hoặc DOM sink bất thường? Có vi phạm policy lặp lại hoặc tập trung ở một route không? |

Không gộp cả ba thành một metric `security_error_total` duy nhất. Mỗi nhóm có nguyên nhân, mức độ nghiêm trọng và cách xử lý khác nhau. Dùng schema sự kiện chung để liên kết, nhưng giữ loại sự kiện và error code riêng.

### 1.1. Lỗi parser không đồng nghĩa tấn công

Một JSON malformed có thể do client lỗi phiên bản; một file upload vượt giới hạn có thể là người dùng chọn nhầm file; một XML bị từ chối vì DTD có thể là integration cũ. Cùng một loại lỗi cũng có thể xuất hiện trong hoạt động dò quét. Chỉ một event đơn lẻ hiếm khi đủ để kết luận có tấn công.

Theo dõi baseline theo endpoint, client version, deployment và thời gian. Tập trung vào thay đổi về tần suất, phân bố, nguồn và chuỗi sự kiện thay vì alert mọi lỗi validation như incident.

### 1.2. Response error cần được phân loại theo semantics

`400`, `401`, `403`, `404`, `413`, `415`, `422` và `429` thường phản ánh request hoặc policy; `500`, `502`, `503`, `504` thường cần chú ý tới server/gateway/dependency. Tuy nhiên, một đợt tăng `403` có thể là probing, cũng có thể do deploy sai role mapping. Một đợt tăng `500` có thể là bug parser hoặc dependency outage, không tự động là tấn công.

Giữ HTTP status, application error code, parser category và service dependency thành các chiều riêng để dashboard phân biệt được nguyên nhân.

## 2. Thiết kế event schema an toàn

Structured event giúp log pipeline phân tích mà không phải parse message tự do. Mỗi event nên có tên ổn định, timestamp, service/environment, request ID do hệ thống tạo, error category và các thuộc tính có giới hạn.

Ví dụ schema khái niệm:

| Field | Ví dụ | Quy tắc |
|---|---|---|
| `event_name` | `input.parser.rejected` | Tập tên cố định do ứng dụng định nghĩa |
| `timestamp` | Thời điểm UTC | Đồng bộ clock; không lấy timestamp từ payload làm thời điểm tin cậy |
| `service` / `environment` | `profile-api` / `prod` | Giá trị cấu hình, không lấy từ client |
| `request_id` | UUID nội bộ | Tạo ở trust boundary; không dùng raw header client |
| `route_id` | `profile.update` | Route template/ID cố định, không ghi raw URL có query |
| `parser` | `json`, `xml`, `multipart` | Enum có giới hạn |
| `error_code` | `DUPLICATE_KEY`, `BODY_TOO_LARGE` | Mã ổn định, không chứa exception message |
| `http_status` | `400`, `413`, `422` | Số nguyên và khớp response thực tế |
| `source` | `edge`, `application`, `upload-worker` | Tập giá trị cố định |
| `release` | Build/release ID | Metadata triển khai, không chứa secret |
| `duration_ms` | Thời gian xử lý | Số đo, có giới hạn hợp lý |

Không đưa raw request body, toàn bộ header, cookie, Authorization, token, password, file content hoặc HTML bị từ chối vào event. Nếu cần biết loại dữ liệu bị phát hiện, ghi category như `disallowed_element` hoặc `unsafe_url_scheme`, không ghi nguyên giá trị.

### 2.1. Dùng route template thay cho raw path

Không dùng URL đầy đủ làm metric label hoặc log field mặc định. Query string có thể chứa reset token, email, search term hoặc dữ liệu cá nhân; path có thể chứa account ID hoặc document ID. Dùng route template như `/users/:userId/profile` hoặc route ID `user.profile.update`.

Nếu điều tra cần biết resource cụ thể, dùng internal resource identifier đã được phân loại và bảo vệ theo policy, hoặc một keyed hash có rotation phù hợp. Không đưa ID duy nhất vào metric label vì sẽ tạo cardinality rất cao.

### 2.2. Không log exception message tùy tiện

Parser/library exception có thể chứa một đoạn input, filename, path nội bộ hoặc dữ liệu nhạy cảm. Thay vì ghi `error.message` nguyên văn, ánh xạ sang mã lỗi có giới hạn và lưu stack trace đã kiểm soát ở nơi có quyền truy cập phù hợp. Nếu cần diagnostic detail, dùng test fixture tái tạo trong môi trường an toàn.

## 3. Theo dõi parser error ở từng ranh giới

Một request có thể bị parse ở edge, application framework và business parser. Thu thập tín hiệu ở đúng ranh giới để biết thành phần nào từ chối và tránh đếm một request nhiều lần như nhiều sự cố độc lập.

### 3.1. HTTP parser và gateway

Theo dõi các category như:

- Request line hoặc request target malformed.
- Header name/value không hợp lệ, control character hoặc duplicate header mơ hồ.
- Content-Length/Transfer-Encoding conflict hoặc framing không nhất quán.
- Body truncated, body vượt giới hạn hoặc header section quá lớn.
- HTTP/2 pseudo-header sai, stream reset hoặc downgrade error.
- Authority/Host không khớp, forwarded header từ nguồn không tin cậy.
- Request bị từ chối bởi WAF rule hoặc ingress policy.

Ghi rõ component đã từ chối (`edge`, `gateway`, `origin`) và kết quả connection (`closed`, `reset`, `reused`) nếu cần điều tra desynchronization. Không ghi raw byte stream vào log production.

### 3.2. Structured data parser

Với JSON, XML, form và multipart, dùng error category ổn định:

| Parser | Category gợi ý | Thông tin an toàn để ghi |
|---|---|---|
| JSON | `MALFORMED_JSON`, `DUPLICATE_KEY`, `DEPTH_LIMIT`, `NUMBER_RANGE` | Byte count, schema ID/version, field path đã giới hạn nếu không nhạy cảm |
| XML | `MALFORMED_XML`, `DTD_BLOCKED`, `EXTERNAL_ENTITY_BLOCKED`, `DEPTH_LIMIT` | Parser mode, schema version, document size |
| Form | `INVALID_ENCODING`, `DUPLICATE_PARAMETER`, `FIELD_LIMIT` | Số field, tên field từ allowlist, tổng byte |
| Multipart | `INVALID_BOUNDARY`, `PART_LIMIT`, `FILE_TOO_LARGE`, `INVALID_PART_HEADER` | Số part, byte count, file category; không log file bytes hoặc raw filename |
| Schema validation | `UNKNOWN_FIELD`, `MISSING_REQUIRED`, `TYPE_MISMATCH`, `OUT_OF_RANGE` | Schema version, error code và field path đã lọc |

Nếu validator trả hàng trăm lỗi cho một payload, giới hạn số lỗi được ghi để tránh log amplification. Có thể ghi `error_count` tổng và một vài category đầu tiên, không lưu toàn bộ danh sách raw error.

### 3.3. Parser differential giữa edge và application

Nếu proxy và application không thống nhất framing, method, authority, path hoặc body length, đây là tín hiệu ưu tiên cao. Gắn cùng một internal request ID qua các hop và so sánh semantic summary đã redact. Một request bị edge từ chối nhưng vẫn xuất hiện ở application cần được điều tra ngay.

Đừng so sánh byte stream giữa các hop như invariant duy nhất nếu proxy có chuyển đổi hợp lệ, ví dụ HTTP/2 sang HTTP/1.1. So sánh request semantics sau transformation đã tài liệu hóa. Mọi request framing mơ hồ phải bị từ chối và connection xử lý theo policy an toàn.

## 4. Theo dõi response error

Response telemetry cần ghi cả status code và error code của ứng dụng. Một status có thể có nhiều nguyên nhân; error code giúp phân loại mà không phải đọc message tùy ý.

### 4.1. Metrics nền tảng

Các metric hữu ích:

| Metric | Ý nghĩa | Dimension có giới hạn |
|---|---|---|
| `http_responses_total` | Số response theo status | Service, route template, method, status class/code |
| `application_errors_total` | Lỗi theo error code | Service, route ID, error code |
| `parser_rejections_total` | Request bị parser/validator từ chối | Parser, error category, source component |
| `request_body_bytes` | Kích thước body nhận được | Route, content type category, size bucket |
| `request_parse_duration_seconds` | Thời gian parse/validate | Parser, route, outcome |
| `gateway_upstream_errors_total` | Lỗi giao tiếp upstream | Upstream service, error class |
| `rate_limit_rejections_total` | Request bị rate limit | Route, policy ID, client class đã phân loại |

Không dùng request ID, raw IP, raw URL, username, email hoặc file name làm metric label. Với IP, nếu cần điều tra, lưu trong security event có access control/retention riêng và áp dụng masking hoặc keyed hashing theo chính sách.

### 4.2. Phân tích theo tỷ lệ và baseline

Số lỗi tuyệt đối thường tăng khi traffic tăng. Theo dõi tỷ lệ error trên tổng request, phân vị latency, số client/source khác nhau và thay đổi so với baseline theo giờ/ngày. Ví dụ, `422` tăng nhẹ sau khi ra mắt field mới có thể là client cũ chưa tương thích; `400` tăng đột biến kèm nhiều malformed header từ nhiều nguồn có thể là scan hoặc parser mismatch.

Phân tích theo release/version giúp nhận diện regression. Nếu parser rejection tăng ngay sau deploy, kiểm tra schema, parser library, gateway configuration và client compatibility trước khi kết luận là tấn công.

### 4.3. Đừng coi mọi 4xx là security incident

`400`, `401`, `403`, `404`, `413`, `415`, `422` và `429` thường là kết quả hợp lệ của validation/auth/policy. Alert nên dựa vào pattern như tỷ lệ tăng bất thường, nhiều route bị ảnh hưởng, cùng nguồn gửi nhiều loại parser probe, hoặc request bị từ chối ở edge nhưng vẫn tới origin.

Ngược lại, 4xx có thể là tín hiệu bảo mật quan trọng nếu nó tạo chuỗi enumeration, credential stuffing, probing hoặc thử bypass. Kết hợp volume, distinct principal/source, endpoint sensitivity và lịch sử thay đổi.

## 5. XSS signal từ CSP và browser

Content Security Policy (CSP) có thể tạo báo cáo khi browser gặp hành vi vi phạm policy. Các báo cáo này hữu ích để phát hiện inline script, script source ngoài dự kiến, `eval` hoặc resource load không phù hợp. Tuy nhiên, CSP violation không tự chứng minh XSS đã thực thi thành công.

### 5.1. CSP violation report

Một CSP report có thể chứa các trường như document URL, blocked URI, violated directive, effective directive, source file, line/column và disposition. Những trường này do browser gửi tới report endpoint và phải được xem là input không tin cậy.

Endpoint nhận report cần:

- Chấp nhận đúng content type/report format đang cấu hình, ví dụ Reporting API hoặc legacy `application/csp-report` nếu còn hỗ trợ.
- Giới hạn body bytes, số report trong batch, nesting và độ dài từng field.
- Parse JSON bằng parser chuẩn; từ chối payload malformed hoặc quá lớn.
- Không fetch URL trong `blocked-uri`, `source-file` hoặc field khác.
- Không render report HTML hoặc nối raw field vào log.
- Redact query string, fragment và dữ liệu định danh trong URL trước khi lưu.
- Rate limit và chống spam vì report endpoint có thể nhận request từ bất kỳ client nào tùy cấu hình.

Không tin một report chỉ vì payload khai rằng `userAgent` là browser thật. Client không phải browser cũng có thể gửi JSON giả. CSP report là telemetry hỗ trợ điều tra, không phải bằng chứng mật mã về nguồn gửi.

### 5.2. Phân biệt violation với exploit thành công

Một CSP violation có thể do:

- Script hoặc resource hợp lệ bị policy chặn sau một thay đổi cấu hình.
- Extension hoặc phần mềm browser inject script.
- Ứng dụng có inline handler/unsafe eval cũ.
- Nội dung user-generated cố tải resource hoặc chạy script bị CSP chặn.
- Một nỗ lực XSS thực sự.

Vì vậy, dùng disposition (`enforce` hay `report-only`), directive, route, release, source category và tần suất để phân loại. Một violation đơn lẻ trong `report-only` có thể chỉ cho thấy policy chưa enforce; nó không đồng nghĩa browser đã chặn hành vi.

### 5.3. `securitypolicyviolation` event

Trang có thể lắng nghe sự kiện `securitypolicyviolation` để hỗ trợ debugging trong browser. Dữ liệu từ event vẫn có thể chứa URL/path và không nên gửi thẳng toàn bộ tới analytics. Nếu gửi telemetry, lọc field, giới hạn kích thước và áp dụng consent/privacy policy phù hợp.

Client-side event có thể bị giả mạo hoặc bị chặn trước khi gửi; server-side report endpoint và browser event không nên là nguồn duy nhất để xác định mức độ sự cố.

## 6. XSS signal từ sanitizer, Trusted Types và WAF

Ngoài CSP, các lớp bảo vệ khác có thể cung cấp tín hiệu:

| Nguồn | Tín hiệu | Cách diễn giải |
|---|---|---|
| HTML sanitizer | Element/attribute/URL bị loại bỏ | Có input không phù hợp policy; không nhất thiết là exploit |
| Trusted Types | Sink nhận string không được policy tin cậy | Có code path chưa dùng đúng sanitizer hoặc có nỗ lực injection |
| WAF | Rule XSS hoặc suspicious encoding match | Có request đáng chú ý; false positive có thể cao |
| Template/render layer | Unsafe raw HTML sink được gọi | Có thể là regression trong code hoặc policy |
| Browser test/DAST | Payload test kích hoạt alert hoặc DOM sink | Tín hiệu xác minh trong môi trường test, không phải production attack |

### 6.1. Ghi sanitizer event theo category

Sanitizer có thể phát telemetry khi loại phần tử, attribute hoặc URL không được phép. Chỉ ghi loại hành động và policy version, ví dụ:

```json
{
  "event_name": "content.sanitizer.filtered",
  "route_id": "article.comment.create",
  "policy_id": "comment-rich-text-v3",
  "removed_element_count": 1,
  "removed_attribute_count": 2,
  "unsafe_url_count": 1,
  "request_id": "internal-generated-id"
}
```

Không ghi HTML đầu vào, HTML đầu ra đầy đủ hoặc URL nguy hiểm nguyên văn. Một nội dung bình thường có thể chứa markup không được hỗ trợ và bị loại; chỉ tăng alert khi pattern, volume hoặc nguồn cho thấy hành vi bất thường.

### 6.2. Trusted Types violation

Trusted Types có thể làm lộ code path ghi string không trusted vào DOM sink như `innerHTML`. Trong giai đoạn rollout, có thể dùng report-only để tìm legacy sink; sau đó sửa code và enforce policy. Theo dõi theo release, route/component và policy name, nhưng không ghi raw DOM content hoặc toàn bộ stack context nếu có dữ liệu nhạy cảm.

### 6.3. WAF XSS signal

WAF có thể phát hiện payload chứa encoding hoặc pattern đáng ngờ. Không dùng số lượng rule match đơn lẻ làm chỉ số thành công của phòng thủ. Ghi rule ID, route template, action (`blocked`, `logged`, `challenged`) và source classification; không ghi toàn bộ payload. So sánh với sanitizer/CSP signals để tìm chuỗi cùng một request hoặc cùng một campaign.

## 7. Correlation giữa các nguồn tín hiệu

Một request có thể tạo nhiều event: edge parser rejection, WAF match, application validation error và CSP report sau đó. Nếu mỗi hệ thống dùng ID khác nhau hoặc không có timestamp đồng bộ, điều tra rất khó.

Thiết kế liên kết:

- Tạo request ID nội bộ tại ingress; không tin raw request ID do client gửi.
- Propagate ID qua proxy/service theo contract và ghi vào log/trace.
- Với browser CSP report đến sau request gốc, dùng report event ID riêng; không giả định luôn có request ID ban đầu.
- Dùng release/build ID, route ID và policy version để liên kết với thay đổi gần thời điểm xảy ra.
- Đồng bộ thời gian hệ thống và giữ timestamp nhận report tách biệt với timestamp client khai báo.
- Correlate bằng nhiều thuộc tính đã giới hạn, không dựa vào IP hoặc user-agent đơn lẻ.

Correlation ID không phải credential và không được chứa email, token hoặc dữ liệu cá nhân. Nếu không có cách liên kết chắc chắn, đánh dấu mối liên hệ là suy luận thay vì khẳng định hai event cùng một request.

## 8. Alerting: từ metric tới hành động

Alert hữu ích cần mô tả tín hiệu, ngưỡng, phạm vi và hành động đầu tiên. Tránh alert cho mọi parser rejection; tránh alert chỉ dựa trên một CSP report.

### 8.1. Ví dụ detection rule

| Tín hiệu | Điều kiện gợi ý | Mức ưu tiên ban đầu | Điều tra |
|---|---|---|---|
| Parser error tăng đột biến | Tỷ lệ `MALFORMED_*` cao hơn baseline trên một route hoặc nhiều route | Medium | Kiểm tra deploy, client version, source distribution và edge/origin parser |
| Framing mismatch | Edge reject nhưng application vẫn ghi nhận cùng case/request | High | Kiểm tra proxy chain, connection reuse và parser desynchronization |
| XSS/WAF signal tập trung | Nhiều rule match/unsafe URL trên cùng route hoặc nguồn trong thời gian ngắn | Medium/High | Kiểm tra raw data trong kho cách ly nếu được phép, policy và sanitizer outcome |
| CSP enforce violation mới | Directive `script-src`/`object-src` vi phạm tăng sau release | Medium | Phân biệt regression, extension noise và user input |
| CSP report-only noise | Violation report tăng nhưng policy chưa enforce | Low/Medium | Triage policy rollout; không coi là exploit thành công |
| 5xx parser-related | `500`/`502`/`503`/`504` tăng kèm parse/serialization exception | High | Kiểm tra dependency, parser version, memory/CPU và rollout |
| Validation spike từ một client class | `400`/`422` tăng sau API version change | Medium | Kiểm tra compatibility và client rollout trước khi chặn |

Ngưỡng số cụ thể phải lấy từ baseline traffic và SLO của hệ thống. Dùng cửa sổ thời gian, minimum sample count và rate ratio để tránh alert do một vài request trên endpoint ít traffic.

### 8.2. Giảm false positive và alert fatigue

- Nhóm theo error code, route, release và source class.
- Deduplicate event lặp lại trong cùng một request/report.
- Có suppression window cho known rollout hoặc test traffic được gắn nhãn.
- Tách `report-only` khỏi `enforce`.
- Dùng mức độ confidence; WAF match là signal, còn parser differential hoặc xác nhận unsafe sink có thể ưu tiên cao hơn.
- Đặt owner và runbook cho từng alert.

Không tắt toàn bộ detection vì false positive. Điều chỉnh rule, bổ sung context hoặc cải thiện schema event để alert có thể hành động.

## 9. Dashboard và metric cardinality

Dashboard nên giúp trả lời nhanh: lỗi nào tăng, ở route nào, từ release nào, ở component nào và có ảnh hưởng người dùng không.

Các panel hữu ích:

1. Request volume và tỷ lệ 4xx/5xx theo service/route.
2. Parser rejection theo parser/error category/source component.
3. Body/header size distribution và parse latency percentile.
4. WAF action và rule category theo route.
5. CSP violations theo directive/disposition/release.
6. Sanitizer filtering theo policy version và category.
7. Trusted Types violation theo release/component.
8. Gateway/upstream errors, timeout và connection reset.

Giữ metric label cardinality thấp. Không dùng raw URL, query, request ID, user ID, email, IP hoặc blocked URI làm label. Những giá trị có độ đa dạng cao nên nằm trong event/log có access control và retention riêng, hoặc được phân loại thành bucket.

## 10. Quy trình triage khi có tín hiệu XSS hoặc parser bất thường

Một quy trình phản ứng ban đầu có thể gồm:

1. **Xác định nguồn:** parser, WAF, CSP, sanitizer, Trusted Types hay response error.
2. **Kiểm tra phạm vi:** route, release, service, environment, thời điểm và số lượng request/report.
3. **Liên kết event:** dùng request ID nội bộ, trace ID, release ID và policy version khi có bằng chứng.
4. **Đánh giá false positive:** thay đổi frontend, browser extension, report-only rollout, client compatibility hoặc scanner nội bộ.
5. **Kiểm tra control:** parser config, schema, sanitizer policy, CSP, output sink, proxy normalization và authorization.
6. **Giảm thiểu:** tắt integration không cần thiết, rollback release, siết allowlist hoặc block pattern có confidence cao theo change process.
7. **Bảo toàn bằng chứng:** lưu event đã redact, cấu hình và version; không sao chép payload nhạy cảm vào ticket/chat công khai.
8. **Regression:** tái tạo trong lab bằng fixture tổng hợp, thêm test và theo dõi sau khi sửa.

Nếu phát hiện raw secret trong log/report, xử lý như disclosure: giới hạn quyền truy cập, xóa hoặc redact theo quy trình retention, rotate/revoke credential nếu cần và điều tra nơi dữ liệu đã được chuyển tiếp.

## 11. Bảo vệ CSP report endpoint

CSP report endpoint thường nhận POST từ browser và có thể bị spam. Vì vậy nó là public input surface và phải có kiểm soát tương tự endpoint API khác.

- Chỉ chấp nhận content type/report format được cấu hình.
- Giới hạn request body, số report trong batch và field length.
- Parse bằng JSON parser chuẩn; schema validation sau parse.
- Không dereference/fetch `blocked-uri`, `source-file` hoặc URL do report gửi.
- Redact query/path theo policy trước khi lưu hoặc hiển thị.
- Rate limit theo nhiều chiều có cardinality thấp; tránh phụ thuộc IP đơn lẻ.
- Không yêu cầu browser gửi cookie session; endpoint không cần quyền truy cập tài khoản.
- Không trả thông tin về report khác hoặc trạng thái hệ thống nội bộ.
- Có retention ngắn phù hợp và quyền truy cập riêng cho security/operations.

Report endpoint không nên phản chiếu report body vào response hoặc HTML dashboard. Khi xem report, render field như text đã encode; URL chỉ hiển thị sau khi lọc và escape đúng context.

## 12. Ví dụ structured event và metric

Một parser rejection có thể được ghi như sau:

```json
{
  "event_name": "input.parser.rejected",
  "timestamp": "2026-12-12T12:00:00Z",
  "service": "profile-api",
  "environment": "production",
  "request_id": "8b6c4a34-3e30-4a87-b9e8-4b4f0d5e3d11",
  "route_id": "profile.update",
  "source": "application",
  "parser": "json",
  "error_code": "DUPLICATE_KEY",
  "http_status": 400,
  "body_bytes": 812,
  "release": "2026.12.12.3"
}
```

Metric tương ứng có thể tăng counter với labels giới hạn:

```text
parser_rejections_total{
  service="profile-api",
  route="profile.update",
  parser="json",
  error_code="DUPLICATE_KEY",
  source="application"
}
```

Không đưa `request_id` vào metric label. Event JSON ở ví dụ chỉ chứa metadata tổng hợp; không chứa raw body hoặc giá trị field bị từ chối.

## 13. Kiểm thử monitoring và auditing

Không chỉ kiểm tra ứng dụng trả lỗi đúng. Cần chứng minh event được phát ra đúng schema, không rò rỉ input và alert hoạt động như mong đợi.

| Test case | Kết quả mong đợi |
|---|---|
| JSON malformed | Có parser event với error code ổn định; không log raw body |
| Body quá lớn | Có size-limit event/metric; không buffer toàn bộ trước khi từ chối |
| Unknown field | Ghi category/field path đã lọc; không lưu giá trị field |
| Duplicate header/framing mismatch | Edge và application event có thể liên kết; alert theo rule phù hợp |
| CSP enforce violation | Report endpoint parse/limit an toàn và event có disposition/directive |
| CSP report-only violation | Phân biệt rõ report-only, không đánh dấu là blocked exploit |
| Sanitizer loại URL/attribute | Ghi policy ID và category, không ghi raw HTML/URL |
| Trusted Types violation | Event gắn release/component; không ghi DOM content nhạy cảm |
| 4xx tăng do client rollout | Dashboard phân biệt validation/auth với server failure |
| 5xx tăng do dependency | Alert phân loại upstream/gateway và có owner/runbook |
| Log injection payload | Structured logger giữ record boundary; không tạo dòng giả |
| Cardinality test | Không phát sinh label theo request ID, raw path hoặc user ID |
| Report spam | Rate limit và body limit bảo vệ CSP endpoint |
| Retention/access | Event được lưu đúng thời hạn và chỉ role phù hợp truy cập |

### 13.1. Kiểm tra redaction tự động

Tạo fixture có token, cookie, email, password, query secret, CR/LF và HTML payload giả. Sau khi chạy qua parser, error handler, sanitizer và CSP report pipeline, quét output log/event để xác minh các giá trị nhạy cảm không xuất hiện. Dùng secret giả có marker riêng để test; không dùng credential thật.

### 13.2. Kiểm tra alert end-to-end

Trong staging, phát một chuỗi event tổng hợp để xác minh metric tăng, dashboard hiển thị đúng category, alert được nhóm/deduplicate và runbook chỉ tới owner phù hợp. Sau test, xóa hoặc expire dữ liệu thử theo retention của môi trường.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Log raw parser exception | Rò rỉ input, path hoặc dữ liệu nhạy cảm | Error code ổn định, diagnostic đã lọc |
| Gộp mọi 4xx thành security alert | Alert fatigue, bỏ lỡ tín hiệu thật | Phân loại theo code, route, baseline và source |
| Coi mọi CSP report là XSS thành công | False positive và triage sai | Phân biệt enforce/report-only, directive và context |
| Tin CSP report là browser-authenticated | Attacker có thể gửi report giả | Xem report là untrusted input, validate/rate limit |
| Ghi blocked URI/raw HTML | Lộ query, token hoặc nội dung người dùng | Redact và ghi category thay vì raw value |
| Dùng request ID làm metric label | Cardinality và chi phí tăng mạnh | ID chỉ ở event/log/trace |
| Chỉ theo dõi 5xx | Bỏ lỡ parser probing, XSS attempts và policy violations | Theo dõi parser, response và browser security signals |
| Không liên kết release/policy version | Khó xác định regression sau deploy | Gắn build ID, schema/sanitizer/CSP policy version |
| CSP report endpoint không giới hạn | Spam, resource exhaustion và log amplification | Body/count limits, rate limit và retention |
| Dashboard render report như HTML | Report payload có thể gây stored/reflected XSS trong dashboard | Render text, encode đúng context và kiểm tra URL |

## 15. Checklist triển khai

- [ ] Có event taxonomy riêng cho parser rejection, response error và XSS signal.
- [ ] Event schema có timestamp, service, environment, request ID nội bộ, route ID, source, error code và release.
- [ ] Không log raw body, cookie, Authorization, password, token, HTML hoặc file content.
- [ ] Parser error được phân loại theo HTTP framing, JSON/XML/form/multipart và schema validation.
- [ ] Response errors giữ status code và application error code riêng.
- [ ] Dashboard theo dõi tỷ lệ, baseline, latency và release change thay vì chỉ đếm tuyệt đối.
- [ ] CSP report endpoint có content-type/schema/body/count limits, rate limit và redaction.
- [ ] Phân biệt CSP enforce với report-only; không coi một report là bằng chứng exploit thành công.
- [ ] Sanitizer/Trusted Types/WAF signal được ghi theo category và policy version.
- [ ] Correlation ID được tạo ở trust boundary và không chứa PII/secret.
- [ ] Metric labels có cardinality thấp; không dùng raw URL, request ID hoặc user ID.
- [ ] Alert có threshold theo baseline, deduplication, owner và runbook.
- [ ] Log viewer/dashboard escape nội dung theo HTML/CSV/terminal context.
- [ ] Có test redaction, log injection, parser mismatch, CSP report spam và alert end-to-end.
- [ ] Access control, retention, audit và incident handling áp dụng cho telemetry.

Theo dõi parser error, response error và XSS signal giúp đội vận hành nhận ra request bất thường, regression của parser/schema, sai cấu hình CORS/CSP hoặc nguy cơ XSS trước khi chúng trở thành sự cố lớn. Thiết kế event có cấu trúc, phân loại theo semantics, liên kết bằng ID nội bộ an toàn và alert theo baseline. Coi mọi report/payload là input không tin cậy, giới hạn và redact trước khi lưu; telemetry chỉ có ích khi nó không trở thành một đường rò rỉ dữ liệu mới.
