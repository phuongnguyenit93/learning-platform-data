# WAF signal: quan sát, phân tích và phản ứng trước dấu hiệu injection

## 1. WAF signal là gì và vì sao cần theo dõi?

**Web Application Firewall (WAF)** là một thành phần quan sát và/hoặc kiểm soát lưu lượng HTTP(S) đến ứng dụng. Tùy kiến trúc, WAF có thể hoạt động ở CDN/edge, reverse proxy, API gateway, service mesh hoặc một lớp tích hợp khác. Nó có thể áp **managed rules, custom rules, anomaly scoring, rate controls** và những chính sách khác để phát hiện request đáng ngờ, ghi log, challenge hoặc block.

**WAF signal** là thông tin mà WAF tạo ra khi phân tích lưu lượng: một **rule match**, số điểm rủi ro, nhãn loại tấn công, hành động đã chọn, request metadata, xu hướng tần suất hoặc trạng thái xử lý. Tín hiệu này giúp nhóm vận hành nhìn thấy những nỗ lực lạm dụng và ảnh hưởng của chính sách bảo vệ.

Trong chương **Monitoring** thuộc mô-đun **Injection Prevention**, WAF signal đóng vai trò **dữ liệu quan sát và hỗ trợ quyết định**. Mô-đun xem xét SQL/NoSQL injection, OS command, LDAP, XPath, template injection, XSS, prompt injection cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo context. WAF có thể phát hiện **một phần dấu hiệu HTTP** liên quan các dạng injection đó, nhưng **không thay thế** prepared statements, truy vấn có cấu trúc, phân quyền, safe DOM sinks hoặc cơ chế tách dữ liệu khỏi instruction.

### Những kết luận không được vội đưa ra

- **WAF rule matched** không chứng minh có một vụ khai thác thành công; đó là tín hiệu cần diễn giải.
- **WAF block** không chứng minh origin/app không chịu ảnh hưởng nếu có đường truy cập khác, cache, request trước đó hoặc sự cố policy.
- **Không có WAF alert** không chứng minh ứng dụng không có injection; một số luồng đi đường khác hoặc không khớp signature.
- **HTTP 403** không nhất thiết do WAF; app, API gateway, authorization hoặc policy khác cũng có thể trả 403.
- **WAF anomaly score** không phải xác suất đã hiệu chỉnh rằng request độc hại; semantics phụ thuộc engine, rule set và configuration.
- **Tăng số block** có thể phản ánh traffic xấu hơn, chính sách vừa thay đổi hoặc false positives tăng; cần đối chiếu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các thành phần cơ bản của một WAF event: rule, phase, score, action, request context, policy version.
2. Phân biệt detection signal, enforcement outcome và **kết quả thực tế của ứng dụng**.
3. Hiểu phạm vi phát hiện của WAF với các lớp injection và những vùng mù như parser mismatch, nội dung mã hóa, traffic không qua WAF.
4. Thiết kế event schema không rò body, token, cookie và dữ liệu cá nhân.
5. Tương quan WAF logs với reverse proxy, API, database và audit events.
6. Xây dựng metrics, dashboard, alert threshold và playbook điều tra hữu ích.
7. Giảm false positives/false negatives bằng rule tuning có quy trình và hồi quy có kiểm soát.
8. Kiểm thử bằng traffic lab an toàn, phân biệt hành vi đã block, đã log và đã chuyển đến origin.

## 2. WAF nằm ở đâu trên đường dữ liệu?

```mermaid
flowchart LR
    A["Browser / API client"] --> B["CDN / WAF / Edge"]
    B -->|"Allow / Log"| C["Reverse proxy / API gateway"]
    B -->|"Block / Challenge"| D["Response tại edge"]
    C --> E["Application: auth + validation"]
    E --> F["Parameterized DB / safe sinks"]
    B --> G["WAF telemetry"]
    C --> H["Gateway telemetry"]
    E --> I["Application traces / audit"]
    F --> J["Database metrics"]
    G --> K["Correlation / SIEM"]
    H --> K
    I --> K
    J --> K
```

WAF thường chỉ thấy những gì đường đi của traffic và cấu hình inspection cho phép. Nếu origin server có thể được gọi trực tiếp, một phần traffic có thể **không đi qua WAF**. Nếu TLS được terminate ở một lớp khác, WAF có thể không đọc được request body. Nếu một upstream biến đổi hoặc giải nén dữ liệu sau WAF, ứng dụng và WAF có thể xử lý **hai biểu diễn khác nhau**.

### Ranh giới cần vẽ trong sơ đồ thật

- WAF ở edge hay tại gateway nội bộ?
- Những domain, hostname, path, phương thức và API nào nằm trong scope?
- WAF thấy raw bytes, body đã decode, hay chỉ metadata/header?
- Có WebSocket, streaming, multipart, gRPC, HTTP/2, GraphQL, webhook hoặc upload nào cần chính sách riêng?
- WAF có giới hạn kích thước body inspection? Những phần vượt giới hạn bị xử lý thế nào?
- Origin có nhận traffic **chỉ** từ WAF/gateway được tin cậy hay không?
- Có luồng nội bộ, queue, batch và admin APIs **không qua WAF** không?

**Ghi rõ phạm vi quan sát trước khi dùng WAF signal để đưa ra khẳng định về toàn hệ thống.**

## 3. Một WAF event thể hiện những điều gì?

Không có một schema bắt buộc chung cho tất cả vendors. Các trường bên dưới là **mô hình tham chiếu**, không phải tên field chuẩn của một sản phẩm.

| Trường | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| `event_time` | Thời điểm WAF ghi nhận sự kiện | Đồng hồ, timezone, ingestion delay |
| `request_id` | Định danh event/request ở edge | Có thể khác app request ID |
| `trace_id` | Liên kết distributed tracing nếu có | Không tin raw client header không kiểm tra |
| `action` | Allow, log, challenge, block, rate limit… | Kiểm tra semantics của action |
| `rule_id` | Rule đã match | Có thể nhiều rule trên một request |
| `rule_version` / `policy_version` | Phiên bản rule/policy đang áp | Cần để giải thích thay đổi đột ngột |
| `category` | SQLi/XSS/path traversal/bot/other… | Heuristic label, không phải xác nhận |
| `score` / `threshold` | Điểm được quy đổi theo policy | Không phải xác suất universal |
| `host`, `route_template`, `method` | Phạm vi operation | Tránh raw path/query chứa PII |
| `source_network` | Thông tin client/IP/ASN nếu có | Forwarded headers có thể giả mạo |
| `response_status` | Status do WAF/origin quan sát | Phân biệt edge response với origin response |
| `inspection_limit` | Body không đủ/không thể inspect | Không tự coi là “an toàn” |
| `mitigation_state` | Challenge, skip, exception… | Có thể override rule match |
| `request_size_bytes` | Kích thước dữ liệu | Không thay byte/CPU quotas |

Một event có thể chứa **nhiều rule matches**, mỗi rule đóng góp điểm hoặc lý do khác nhau. Nếu pipeline ép chúng thành **một rule cuối cùng**, mất thông tin về nguyên nhân và thứ tự xử lý.

### Phân biệt event và request

- **Một HTTP request** có thể phát sinh nhiều rule-match events.
- **Một WAF event** có thể chỉ báo một rule, không phải toàn bộ request outcome.
- **Một challenge** có thể tạo các request tiếp theo trước khi user được truy cập.
- **Một action log-only** có thể cho request đi tới origin dù rule đã match.
- **Một rate-limit block** có thể không liên quan injection signature.

Khi tính tỷ lệ, dùng **distinct request ID** hoặc metric đã được chuẩn hóa; đừng đếm số rule matches như số requests độc lập.

## 4. Detection, scoring và enforcement không phải một

Một bộ luật có thể hoạt động theo hai cách rộng:

1. **Signature/condition match**: regex/pattern, protocol constraint, suspicious argument structures hoặc custom rule.
2. **Anomaly scoring**: nhiều rule matches cộng/đánh giá điểm; nếu vượt ngưỡng, chính sách có thể tạo hành động.

Khả năng áp dụng, điểm cộng, ngưỡng và thứ tự đánh giá khác nhau theo engine.

```text
Request A:
  rule R-101 matched, category=SQLi, score contribution=5
  rule R-205 matched, category=protocol anomaly, contribution=2
  aggregate score=7
  policy threshold=5
  configured action=block
  final action=block

Request B:
  rule R-101 matched
  aggregate score=5
  policy mode=monitor-only
  final action=allow + log
```

Hai request cùng match rule nhưng có **outcome khác**. Nếu dashboard chỉ hiển thị “5 điểm SQLi”, người vận hành dễ hiểu nhầm cả hai đều bị chặn.

### Những nhãn cần tách trong log

| Nhãn | Câu hỏi nó trả lời |
| --- | --- |
| `detection_result` | WAF có thấy dấu hiệu khớp rule không? |
| `policy_decision` | Chính sách chọn allow/log/challenge/block/rate-limit? |
| `final_edge_action` | WAF thực sự làm gì với request? |
| `origin_reached` | Request có được forward đến origin không? |
| `origin_status` | Origin trả gì, nếu có? |
| `business_outcome` | Mutation/query có thực sự diễn ra không? |

Không phải hệ thống nào cũng có đủ từng trường. Khi thiếu, ghi `unknown` hoặc không có trường, **không tự suy từ HTTP status**.

## 5. WAF phát hiện được những dạng injection nào?

WAF có thể hữu ích với **một số pattern phổ biến trong lưu lượng HTTP**, ví dụ dấu hiệu SQL injection, XSS, template syntax, path traversal, request anomalies hoặc một số dạng command injection. Tuy nhiên, khả năng phát hiện phụ thuộc **rule set, body parser, inspection scope, engine version và workload**.

| Nhóm injection | Tín hiệu WAF có thể quan sát | Vì sao chưa đủ? |
| --- | --- | --- |
| SQL injection | Chuỗi giống SQL operators/quotes, biểu thức bất thường trong parameter | Dữ liệu có thể là text hợp lệ; nhiều cấu trúc injection không match rule |
| NoSQL injection | JSON body chứa operator-like keys, kiểu dữ liệu bất ngờ | WAF không hiểu mọi MongoDB/ORM query builder; cần schema và typed predicates |
| OS command injection | Shell metacharacters/command-like fragments | Không thấy command thực được ứng dụng ghép; false positives với text/code |
| LDAP/XPath injection | Ký tự/biểu thức khác thường trong filter fields | WAF không biết grammar cuối của LDAP/XPath library |
| Template/SSTI | Template delimiters hoặc expression-like strings | Không biết dữ liệu đi vào **template source** hay text bình thường |
| XSS/HTML injection | Markup/script-like fragments trong input | XSS phụ thuộc output context; có thể là text hợp lệ |
| Path traversal | Encoded traversal patterns, path anomalies | Filesystem path được dựng ở backend có thể khác HTTP path |
| Prompt injection | Nội dung user có cấu trúc giống instruction | WAF truyền thống không có thẩm quyền nhận định trust boundary của LLM |

**WAF signal là dấu hiệu từ request/traffic**, không phải bằng chứng sink thực sự có lỗ hổng. App mới biết dữ liệu đi vào `PreparedStatement`, `innerHTML`, `exec`, query builder hay LLM tool chain.

### Ví dụ false positive

Một website hướng dẫn lập trình cho phép người dùng tìm:

```text
how to use SELECT in PostgreSQL
```

Request có từ `SELECT` không có nghĩa user đang khai thác SQL injection. Hãy quan sát **route**, form contract, content type, user journey và origin behavior.

### Ví dụ false negative

Một API hợp lệ về HTTP gửi một string ngắn nhưng backend nối trực tiếp vào SQL theo cách có vấn đề. Nếu request không match rule, WAF vẫn allow. Do đó prepared statements và authorization là **yêu cầu độc lập**.

## 6. Dấu hiệu HTTP bất thường không đồng nghĩa injection

WAF còn phát hiện những vấn đề về protocol và request construction:

- Header values khác format hoặc lặp bất thường.
- Body/content type không thống nhất với route.
- Method không nằm trong tập dự kiến.
- URL encoding hoặc normalization khó diễn giải.
- Multipart boundary hoặc file metadata lạ.
- Số parameter quá nhiều hoặc key lặp.
- Kích thước body vượt inspection limit.
- Tốc độ request lớn hoặc nhiều lỗi 4xx.
- Truy cập các path không tồn tại với tần suất cao.

Những dấu hiệu này **có thể liên quan** đến probing, automation, bug của client hoặc một cấu hình proxy mới. Phân loại cần context, tránh áp “bất thường = độc hại”.

### Ví dụ phân tích nguyên nhân thay đổi

| Sự kiện | Có thể do tấn công | Cũng có thể do |
| --- | --- | --- |
| Tăng 403 | Chính sách đang chặn probing | Rule update làm block người dùng thật |
| Tăng body inspection errors | Payload cố vượt giới hạn | Mobile client mới gửi request lớn |
| Nhiều 404 ở route lạ | Scanning | Bad frontend links hoặc crawler |
| Nhiều SQLi matches | Injection attempts | Người dùng gửi SQL examples trong search |
| Nhiều challenge failures | Bot hoặc automation | Accessibility problems/captcha integration |
| Tăng WAF timeouts | Resource pressure | Backend/network slowdown |

**Số lượng lớn không tự là severity cao.** Một rule severity thấp match hàng triệu lần do client lỗi khác với một nỗ lực có dấu hiệu vượt tenant boundary và DB query bất thường.

## 7. Parser mismatch, canonicalization và vùng mù của inspection

WAF và backend có thể dùng **parser khác nhau** đối với một request. Nếu WAF kiểm tra representation A còn backend sử dụng representation B, kết quả có thể lệch.

### Một số nguồn khác biệt

1. Percent decoding một hoặc nhiều lần.
2. Unicode normalization/case folding khác nhau.
3. Duplicate query parameters hoặc duplicate JSON keys được giữ giá trị đầu/cuối/array.
4. Trình tự giải nén và content-type sniffing.
5. HTTP framing ở reverse proxy và origin không đồng nhất.
6. Multipart fields/filenames được xử lý khác.
7. JSON nesting/number precision/escaped strings.
8. Body inspection chỉ đọc một số byte đầu.
9. URL path canonicalization khác nhau giữa router và server.
10. Traffic chạy qua đường mạng không có WAF.

### Nguyên tắc kiến trúc

```text
Untrusted bytes
  -> HTTP framing do proxy/server nhất quán
  -> strict decoder/parser
  -> schema & business validation
  -> parameterized/typed sink
  -> output encoding theo context

WAF:
  thêm tín hiệu quan sát và policy enforcement
  nhưng không thay parser và ranh giới ứng dụng.
```

Nếu phát hiện một lớp request **không được inspect**, cần đánh giá **bypass policy** thay vì coi request “đã sạch”. Một số hệ thống lựa chọn block, một số xử lý theo hạn mức, một số áp kiểm soát ở application; quyết định phải dựa vào risk model và SLA.

Không thử tìm “cách encode để qua WAF” trên hệ thống thật; regression tests nên chạy trong môi trường được phép với fixture vô hại, quan sát liệu WAF/backend có diễn giải dữ liệu **nhất quán**.

## 8. Trusted client identity: đừng tin mọi forwarded header

Để phát hiện nhiều request từ cùng nguồn, các công cụ thường dùng client IP hoặc một định danh tương tự. Nhưng IP có thể bị hiểu sai nếu:

- App/WAF đọc `X-Forwarded-For` do caller tự gửi mà không có trusted proxy policy.
- Có nhiều tầng proxy/CDN và thứ tự header không được xác minh.
- NAT/mobile networks khiến nhiều người dùng chia sẻ IP.
- IPv6/privacy addresses thay đổi theo thời gian.
- Bot phân tán nguồn IP, trong khi một user hợp lệ dùng nhiều IP.
- Source ở ingress khác với identity của user đã authenticate.

### Thiết kế tốt hơn

- Xác định một **trust chain**: edge/proxy nào được phép đặt client-IP metadata?
- Gateway chỉ chấp nhận forwarded headers từ **peers trusted**; các headers do caller tự gửi cần được bỏ qua/ghi đè theo policy.
- Khi cần correlation theo user, dùng **authenticated principal ID** do server xác thực, không lấy raw cookie/header làm identity.
- Không ghi PII vào metric label vô hạn; dùng aggregation/safe pseudonymization.
- Khi điều tra, phân biệt **network source**, **session**, **account** và **tenant**.

**Không chặn toàn bộ một IP đang chia sẻ** mà chưa cân nhắc ảnh hưởng tới người dùng hợp lệ, đặc biệt ở môi trường doanh nghiệp/mobile.

## 9. Event schema an toàn cho WAF telemetry

Một event mẫu đã tối giản:

```json
{
  "timestamp": "2026-11-30T07:10:00Z",
  "edgeRequestId": "edge_6c42",
  "service": "checkout-api",
  "environment": "production",
  "httpMethod": "POST",
  "routeTemplate": "/api/orders",
  "ruleId": "managed-rule-204",
  "ruleVersion": "2026-11",
  "ruleCategory": "sqli",
  "detection": "matched",
  "anomalyScore": 6,
  "threshold": 5,
  "policyMode": "enforce",
  "finalAction": "block",
  "originReached": false,
  "statusAtEdge": 403,
  "requestBodyBytes": 712,
  "inspectionComplete": true
}
```

Đây là **schema minh họa**, không là event từ một vendor. Các ID, rule, score và timestamp đều là dữ liệu giả để học tập. Vì event minh họa có `finalAction=block` và `originReached=false`, nó **không có appRequestId**; trường correlation phía ứng dụng chỉ xuất hiện khi có mapping đáng tin, không tự bịa một app span cho request bị chặn tại edge.

### Những trường không nên log thẳng

- Raw request body/JSON có password, payment, email hoặc token.
- `Authorization`, session cookie, API keys, CSRF tokens.
- Query strings chứa thông tin khách hàng, search text nhạy cảm hoặc mã bí mật.
- Header `Referer` có token trên URL.
- Path chứa customer/tenant identifiers nếu route không được chuẩn hóa.
- Raw matched substrings/attack payload nếu không có quyền và chính sách lưu trữ đặc biệt.
- Kết quả application query trả về dữ liệu nhạy cảm.
- Full IP/account data ở hệ thống không cần hoặc vượt privacy policy.

**Log match type và route template thường đủ cho dashboards.** Nếu điều tra thực sự cần payload sample, phải có luồng truy cập riêng, giới hạn thời gian, redaction, retention và audit.

## 10. Correlation giữa WAF, gateway, application và database

Một WAF alert có nhiều giá trị hơn khi biết liệu request **đã đến application**, người gọi là ai và downstream có dấu hiệu bất thường không.

### Correlation chain

```text
WAF:
  edgeRequestId=edge_6c42
  finalAction=allow
  ruleCategory=sqli

Gateway:
  edgeRequestId=edge_6c42
  appRequestId=req_73ef
  routeTemplate=/api/orders

Application:
  appRequestId=req_73ef
  principal/tenant: authenticated context
  input validation status=PASS
  authorization status=PASS
  operation=create_order

Database:
  trace/span ID or mapped operation ID
  query fingerprint=insert_order_v2
  outcome=COMMIT
```

**Không nhầm đồng thời với nhân quả.** Một DB error xảy ra cùng thời điểm một WAF match chưa chứng minh request đó đã gây lỗi; cần evidence từ trace/correlation.

### Thiết kế ID

- Edge gắn request ID theo định dạng do hệ thống tin cậy quản lý.
- Gateway tạo hoặc map `appRequestId`, không mù quáng copy mọi client-controlled ID.
- Propagate trace context qua trusted ingress, có validation về format, length và policy.
- Giữ mapping trong telemetry, tránh expose account/tenant hoặc secrets ở URL.
- Với request bị block ở WAF, thường **không có app span**; đó là điều bình thường, không phải log bị mất.

Khi WAF/challenge đã đáp ứng request, trường `originReached` cần được ghi theo nguồn tin cậy của edge, không tự suy từ một mã HTTP.

## 11. Metrics cơ bản và cách đặt mẫu số đúng

| Metric | Cách tính | Lưu ý |
| --- | --- | --- |
| `waf_observed_requests` | Số request WAF nhìn thấy | Phân biệt traffic toàn hệ thống |
| `waf_matched_requests` | Số request **distinct** có ít nhất một rule match | Không đếm rules như requests |
| `waf_blocked_requests` | Request có final action block | Tách challenge, JS challenge, rate limit |
| `waf_match_rate` | Matched / observed | Chỉ có ý nghĩa khi denominator ổn định |
| `waf_block_rate` | Blocked / observed | Không chứng minh severity |
| `waf_false_positive_rate` | False-positive cases / reviewed cases | Cần tập review có nhãn, dễ sampling bias |
| `app_4xx_rate` | Application 4xx / origin requests | Không đồng nhất với WAF 403 |
| `origin_error_rate` | 5xx / origin requests | Tăng có thể do backend, không do injection |
| `inspection_incomplete_rate` | Request không được inspect đủ / observed | Cần hiểu policy khi giới hạn body |
| `challenge_pass_rate` | Challenges passed / challenges issued | Không áp cho mọi WAF |
| `signal_to_triage_latency` | Thời gian từ event đến điều tra | Phụ thuộc ingestion lag |
| `rule_change_regression` | Ảnh hưởng trước/sau rule version | Cần control traffic segment |

### Cẩn trọng với traffic mix

Một đợt deploy đưa thêm API upload vào cùng WAF có thể làm match-rate hoặc inspection-limit-rate đổi mạnh. Một rule mới được bật có thể tăng số matches dù underlying attack traffic không đổi.

Phân tích tối thiểu theo:

- Host/service và **route template**.
- HTTP method/content type.
- Environment/region.
- Policy/rule version.
- Action (allow/log/challenge/block).
- Authenticated vs anonymous khi có context đáng tin.
- Time window và sample volume.

**Không dùng raw query, user IDs hoặc session tokens làm metric labels** vì gây high cardinality và rò dữ liệu.

## 12. Signal quality: precision, recall và giới hạn của ground truth

Một hệ phát hiện có thể sinh:

- **True positive (TP)**: tín hiệu cho một tình huống thực sự thuộc lớp cần phát hiện, sau triage hợp lệ.
- **False positive (FP)**: request hợp lệ nhưng bị gán nhãn đáng ngờ.
- **False negative (FN)**: request nguy hiểm đi qua mà WAF không phát hiện.
- **True negative (TN)**: request hợp lệ không bị đánh dấu.

Các khái niệm này chỉ có ý nghĩa nếu **nhãn kiểm chứng** phù hợp với một định nghĩa cụ thể, ví dụ “có chứa probe SQLi” khác “thực thi SQLi thành công”.

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)
```

Không thể tính recall đáng tin chỉ từ WAF logs vì **FN không có trong danh sách matches**. Cần bộ test được kiểm soát, dữ liệu ứng dụng, security testing và review toàn bộ các nguồn. Precision cũng dễ lệch nếu chỉ review những trường hợp đã bị block/được escalated.

### Ba câu hỏi trước khi công bố hiệu quả

1. Đang đo **request nghi vấn**, **attempt**, **exploit success** hay **security incident**?
2. Nhãn TP/FP được xác minh bằng evidence gì, ai xác minh?
3. Traffic, rule versions và application changes có tương đồng giữa hai kỳ so sánh?

**Tỷ lệ blocked requests cao không phải thành tích bảo mật tự thân** nếu đồng thời làm gián đoạn người dùng hợp lệ.

## 13. Dashboard: hiển thị thông tin nào để ra quyết định?

Một dashboard tốt không chỉ có biểu đồ “Top attack signatures”; nó cần giúp trả lời:

1. **Dịch vụ nào bị ảnh hưởng?** Host/route/region.
2. **Tín hiệu có mới không?** Baseline so với giờ/ngày/tuần cùng kiểu traffic.
3. **Chính sách có thay đổi không?** Rule ID và version, WAF mode.
4. **Có user impact không?** Chặn request hợp lệ, checkout failure, support tickets.
5. **Origin có nhận request không?** Edge action vs app logs.
6. **Có dấu hiệu exploit thực không?** Auth errors, query anomalies, data access, DB metrics.
7. **Độ tin cậy event thế nào?** Inspection completeness, sampling/ingestion lag.
8. **Cần ai xử lý?** Security operations, app owner, platform/network team.

### Một dashboard gợi ý

| Panel | Hiển thị | Điều nên đối chiếu |
| --- | --- | --- |
| WAF observed/matched/blocked | 5–15 phút và 24 giờ | Tổng requests ở edge |
| Top rule versions | Matches theo version | Timeline deploy/tuning |
| Action distribution | Allow/log/challenge/block | False-positive impact |
| Route hot spots | Route template + method | Endpoint risk và app 4xx/5xx |
| Inspection coverage | Body inspected/incomplete | Upload/GraphQL/JSON size |
| Authenticated user impact | Failed workflows | Customer support/product metrics |
| Correlated DB anomalies | Slow queries/errors/data access | Trace/operation evidence |
| Triage queue | Unresolved alerts, age | On-call capacity |

Không cho người dùng dashboard xem toàn bộ payload raw chỉ vì đang điều tra bảo mật. Access control và audit của observability platform là một phần của thiết kế.

## 14. Alert engineering: cảnh báo có ngữ cảnh, không spam mọi match

Cảnh báo từng request match một signature có thể gây alert fatigue. Thay bằng quy tắc có **ngưỡng, nhóm và bối cảnh**.

### Ví dụ các tín hiệu phù hợp để ưu tiên

- Tăng đột ngột số WAF matches ở một route nhạy cảm **và** app ghi nhận nhiều database/authorization errors.
- Rule mới bật block và checkout success rate giảm, cho thấy **khả năng false positive** có tác động nghiệp vụ.
- WAF thấy nhiều request bất thường với một identity đã xác thực, theo thời gian ngắn.
- Request bị label SQLi nhưng vẫn allow và app có dấu hiệu query behavior mới/khác thường.
- Tỷ lệ `inspectionComplete=false` tăng ở endpoint có dữ liệu phức tạp.
- WAF bypass/origin direct exposure được phát hiện bởi network telemetry.
- Một source gửi request tới nhiều route không công khai; cần kiểm tra scanner hay client lỗi.

### Mẫu alert định hướng điều tra

```yaml
# Ví dụ quy tắc phân tích, KHÔNG PHẢI cấu hình WAF vendor.
alert_name: waf_sql_injection_signal_with_origin_errors
window_minutes: 10
group_by:
  - environment
  - service
  - route_template
conditions:
  - unique_waf_requests_with_sqli_match >= 30
  - correlated_origin_5xx_rate > service_baseline
  - policy_mode in [monitor, enforce]
action:
  notify: security_on_call
  attach:
    - sanitized_request_ids
    - rule_versions
    - application_trace_links
    - inspection_coverage
```

Giá trị `30` và cửa sổ 10 phút chỉ mang tính minh họa; phải chọn từ baseline và alert budget thực tế. Không tự cho phép việc block tăng mạnh chỉ vì một bảng thống kê có ngưỡng tuyệt đối.

### Tránh tính trùng

Nếu một request match 5 rules, không tạo 5 incidents khi mục tiêu là điều tra một request/campaign. Có thể giữ rule matches trong details nhưng nhóm theo request identity và time window.

## 15. Tuning: từ monitor-only đến enforcement có kiểm soát

Khi bật bộ rule mới, quy trình an toàn thường gồm:

1. **Chụp baseline** ở phiên bản policy hiện tại.
2. **Monitor/log-only** trên phạm vi phù hợp nếu sản phẩm hỗ trợ.
3. Gắn nhãn và review samples từ endpoints quan trọng.
4. Kiểm tra traffic hợp lệ: login, checkout, search, upload, admin và API integrations.
5. Đánh giá false positives theo route/parameter/content type.
6. Điều chỉnh **targeted exclusions** hoặc threshold với lý do, owner và expiry.
7. Triển khai theo canary/region/service có rollback plan.
8. Kiểm tra app business metrics và WAF events sau rollout.
9. Mở dần enforcement khi evidence đủ.
10. Theo dõi lâu dài khi upstream/app payload format thay đổi.

### Tại sao exclusion rộng nguy hiểm?

Một false positive ở field `articleText` có thể khiến đội vận hành tắt **toàn bộ SQLi rules cho domain**. Điều đó có thể bỏ bảo vệ các endpoint nhạy cảm khác. Nếu thực sự cần exclusion, giới hạn theo **route, method, field, rule ID** và review định kỳ.

**Không coi allowlist vì IP hoặc User-Agent là giải pháp mặc định**: bot giả User-Agent dễ, còn IP có thể thay đổi/chia sẻ. API clients đã xác thực có thể có chính sách riêng, nhưng vẫn cần kiểm tra quy trình cấp và thu hồi.

## 16. False positives: bảo vệ trải nghiệm người dùng

Một WAF có thể block các giá trị hợp lệ như:

- Mã lập trình hoặc SQL snippets trong search/forum.
- Nội dung rich-text chứa HTML markup hợp lệ.
- JSON strings có dấu quote/brackets trong bài viết kỹ thuật.
- Filenames/path-like strings trong workflow upload.
- Biểu thức tìm kiếm dùng dấu `+`, `=` hoặc `[]`.
- API integrations gửi payload mới sau cập nhật schema.

### Quy trình triage một phản ánh người dùng

1. Xác minh request ID và thời gian từ **nguồn trusted**.
2. Tìm WAF action/rule/version tương ứng.
3. Xem origin có được gọi không; không cần raw body ngay.
4. Đối chiếu với API contract và một fixture giả lập có cùng shape.
5. Chạy regression test ở staging/test WAF policy.
6. Nếu false positive, tạo exclusion nhỏ nhất; đánh giá rủi ro trước deploy.
7. Ghi lý do, owner, review date và rollback condition.
8. Theo dõi sau khi sửa để bảo đảm rule vẫn phát hiện lớp nguy cơ mục tiêu.

**Không yêu cầu khách hàng chia sẻ password, token hay full payload chứa dữ liệu cá nhân** chỉ để xác minh false positive.

## 17. False negatives: khi WAF không phát hiện request nguy hiểm

False negative có thể xảy ra do:

- Rule coverage không đủ cho grammar/sink cụ thể.
- Request không đi qua WAF hoặc domain policy khác.
- Body không được inspect vì kích thước/mime/streaming.
- Input nằm trong cấu trúc mà WAF parser không hiểu.
- Canonicalization mismatch khiến WAF và backend hiểu khác.
- Custom DSL/template/LLM instruction không được rule set hỗ trợ.
- Signature không match trong khi injection khai thác logic API.
- Log ingestion lỗi/sampling làm event không xuất hiện.

### Cách giảm vùng mù

- Inventory entrypoints và đường đi tới origin.
- Dùng secure coding: SQL parameters, typed NoSQL predicates, process argument APIs, safe output sinks.
- Dùng input schema và authorization ở application.
- Bổ sung app-side security events và DB telemetry.
- Test staging với fixtures đại diện theo từng sink.
- Giám sát ingestion health và coverage/inspection limits.
- Dùng SAST/DAST/code review và kiểm thử nghiệp vụ bổ sung WAF.

Không xây chiến lược “thêm regex WAF đến khi hết false negatives”; những lỗ hổng theo business context khó được xác nhận chỉ từ HTTP bytes.

## 18. API, JSON và GraphQL: điều chỉnh signal theo request semantics

### JSON API

Một endpoint nhận JSON có schema hẹp có thể tạo các app signals hữu ích:

- Missing/unknown fields.
- Type mismatch trên field quan trọng.
- JSON nesting/array length ngoài quota.
- Duplicate keys/invalid UTF-8 bị strict parser từ chối.
- Authorization failure theo resource ID.
- Unexpected operator-like object khi contract yêu cầu string.

WAF có thể cung cấp network/request features, nhưng **app validator** có thể xác nhận input vi phạm schema với độ chính xác cao hơn do biết contract.

### GraphQL

GraphQL thường dùng một endpoint `/graphql` cho nhiều operations, nên chỉ nhóm theo path sẽ không cho thấy resolver nào chịu tải. Nếu thu được thông tin **operation name đã được parse/validate ở app**, hãy tương quan cùng WAF event mà không log raw query/variables.

Các tín hiệu ứng dụng đáng xem:

- Excessive query depth, field aliases, fragments, complexity/cost.
- Mutation không được phép hoặc field-level authorization failures.
- Batched operations/persisted query policy.
- Raw variables có kiểu sai (chỉ log error codes).
- Resolver DB timeouts và N+1 patterns.

**Không dùng operation name do client khai như bằng chứng an toàn**; actual parsed operation selection/validated document mới quyết định route thực thi.

### Multipart/upload

WAF có thể không inspect đầy đủ file content. Application cần byte limits, file format validation, path-safe storage, scan/quarantine khi phù hợp và quyền truy cập. WAF “allow” không chứng minh file sạch hay an toàn để parse.

## 19. Rate limiting, bot management và injection signals là các lớp khác nhau

Một đợt traffic automation có thể tạo nhiều alerts nhưng không chứa injection. Ngược lại, một request khai thác injection có thể hoàn thành rất nhanh và dưới ngưỡng rate.

| Kiểm soát | Mục tiêu | Không thay thế |
| --- | --- | --- |
| Injection detection rules | Dấu hiệu payload/syntax bất thường | App-side query binding và validation |
| Rate limiting | Chặn/giảm request vượt ngưỡng | Kiểm tra nội dung injection |
| Bot detection/challenge | Phát hiện automation theo tín hiệu riêng | Authorization và secure coding |
| DDoS controls | Giảm tải flood lớn | Lỗi injection trong request hợp lệ |
| API schema validation | Đảm bảo type/shape/limit | Quyền theo user/tenant |
| Behavioral detection | Nhận diện sequence hành vi bất thường | Bằng chứng exploit cụ thể |

Nếu nhiều cơ chế áp lên một request, log nên phân biệt **lý do và final action** để tránh kết luận “SQL injection bị block” trong khi thực tế WAF chỉ rate-limit một IP.

## 20. WAF logs cũng là untrusted data

Một số field WAF ghi lại **chính input của client**: path, query, User-Agent, header names, matched data hoặc snippets. Nếu pipeline đẩy chúng sang log viewer, database hoặc search index thiếu bảo vệ, có thể xảy ra **log injection, stored XSS hoặc query injection thứ cấp**.

### Thực hành đúng

- Ưu tiên **route template** thay raw path có IDs/PII.
- Giữ rule/category/action dưới dạng enum/controlled vocabulary.
- Truncate và redact user-controlled strings trước khi lưu.
- Dùng structured logs với output encoding ở viewer.
- Không nội suy raw field vào SQL/SIEM query source.
- Không render WAF matched-data bằng `innerHTML`.
- Bảo vệ log access, retention, encryption, export và deletion requests theo policy.
- Không đặt raw input trong alert title, notification subject hoặc chat mention nếu chưa xử lý theo platform.
- Tránh replay raw request vào production như “kiểm thử” không được phép.

**Hệ thống giám sát cũng có trust boundary của chính nó.** WAF làm việc với dữ liệu đáng ngờ nên output của nó không được tự gán nhãn là trusted.

## 21. Code mẫu: chuẩn hóa event trước khi đưa vào SIEM

Ví dụ TypeScript dưới dùng **định dạng đầu vào minh họa**, không phụ thuộc WAF vendor. Mục tiêu: từ một event thô chọn **trường hợp lệ, giảm cardinality và không copy raw payload**.

```ts
type Action = "allow" | "log" | "block" | "challenge";
type Category = "sqli" | "xss" | "protocol" | "other";

type WafSummary = {
  eventType: "waf_signal";
  requestId: string;
  action: Action;
  category: Category;
  routeTemplate: string;
  ruleId: string;
  policyVersion: string;
  inspected: boolean;
  score: number | null;
};

const ALLOWED_ACTIONS = new Set<Action>([
  "allow", "log", "block", "challenge"
]);
const ALLOWED_CATEGORIES = new Set<Category>([
  "sqli", "xss", "protocol", "other"
]);
const KNOWN_ROUTES = new Set([
  "/api/orders",
  "/api/search",
  "/graphql",
  "/_other"
]);

function shortString(input: unknown, max = 80): string | null {
  if (typeof input !== "string" ||
      input.length === 0 ||
      input.length > max) {
    return null;
  }
  // Không cho control characters vào structured identifier fields.
  for (const char of input) {
    const code = char.codePointAt(0) ?? 0;
    if (code < 0x20 || code === 0x7f) return null;
  }
  return input;
}

export function normalizeWafEvent(
  raw: Record<string, unknown>
): WafSummary | null {
  // Guard runtime: dữ liệu deserialized từ log/queue có thể null
  // dù khai báo TypeScript ở compile time nói là object.
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    return null;
  }

  const requestId = shortString(raw.requestId, 80);
  const ruleId = shortString(raw.ruleId, 80);
  const version = shortString(raw.policyVersion, 32);

  if (!requestId || !ruleId || !version) return null;

  const action = raw.action;
  const category = raw.category;
  if (typeof action !== "string" ||
      !ALLOWED_ACTIONS.has(action as Action) ||
      typeof category !== "string" ||
      !ALLOWED_CATEGORIES.has(category as Category)) {
    return null;
  }

  const route =
    typeof raw.routeTemplate === "string" &&
    KNOWN_ROUTES.has(raw.routeTemplate)
      ? raw.routeTemplate
      : "/_other";

  const score = raw.score;
  const normalizedScore =
    typeof score === "number" &&
    Number.isFinite(score) &&
    score >= 0 && score <= 100
      ? score
      : null;

  if (typeof raw.inspected !== "boolean") return null;

  return {
    eventType: "waf_signal",
    requestId,
    ruleId,
    policyVersion: version,
    action: action as Action,
    category: category as Category,
    routeTemplate: route,
    inspected: raw.inspected,
    score: normalizedScore
  };
}
```

### Những quyết định có chủ đích

1. Dùng allowlist cho `action` và `category` để tránh user/vendor data tùy ý trở thành metric labels.
2. Route lạ được gom về `/_other`, **không đẩy raw path** vào labels.
3. Không đưa raw body, query string, cookie, `matchedData` hoặc upstream error message vào event.
4. Giới hạn string lengths và control characters, tránh log/trace corruption ở đường xuất.
5. Kiểm tra score hữu hạn và khoảng hợp lý; **ngưỡng điểm cần tùy vendor/policy**, ví dụ 0–100 chỉ là hợp đồng telemetry mẫu.
6. Với event không đạt contract, pipeline có thể ghi một **counter lỗi ingest** và quarantine theo quyền riêng; không cần dump raw event vào log công khai.
7. `requestId` trong code được **kiểm tra hình thức**, chưa chứng minh nguồn tin cậy. Correlation đáng tin cần được xây tại trusted ingress với ID/trace mapping thật.

Code không tự bảo đảm privacy nếu hệ thống khác thêm raw payload vào một event khác. Đây là ví dụ chuẩn hóa một đường telemetry, không phải toàn bộ SIEM architecture.

## 22. SQL phân tích WAF metrics: không nhầm match với request

Giả sử một bảng phân tích đã chuẩn hóa gồm các cột:

```text
waf_events(
  event_time,
  edge_request_id,
  route_template,
  policy_version,
  rule_category,
  final_action,
  inspection_complete
)
```

Có thể đếm số requests distinct theo route/action trong một khung giờ bằng query **do code kiểm soát**:

```sql
-- SQL minh họa cho kho phân tích hỗ trợ COUNT(DISTINCT).
-- Khoảng thời gian được bind dưới dạng parameters.
SELECT
  route_template,
  final_action,
  COUNT(DISTINCT edge_request_id) AS request_count
FROM waf_events
WHERE event_time >= :start_time
  AND event_time < :end_time
GROUP BY route_template, final_action
ORDER BY request_count DESC;
```

`:start_time`/`:end_time` là placeholders **mang tính khái niệm**; cú pháp parameter binding phụ thuộc driver/engine phân tích. Không lấy raw filter hoặc sort SQL từ dashboard rồi ghép vào câu query.

### Tránh diễn giải sai

Nếu bảng lưu **chỉ events có rule match**, query này cho matched requests, **không phải toàn bộ observed requests**. Muốn tính match-rate, cần denominator từ HTTP request telemetry hoặc bảng request-level đầy đủ có cùng scope và dedup policy.

Nếu log được lấy mẫu, số counts có thể cần phương pháp ước lượng/weight đã document; không coi dữ liệu sampled là tổng tuyệt đối.

## 23. App-side correlation: tín hiệu validation và query anomalies

WAF quan sát HTTP patterns; application biết request đã qua schema và đang chạy operation nào. Một event phía app có thể có:

```json
{
  "event": "application_security_validation",
  "requestId": "req_73ef",
  "operation": "create_order",
  "schemaVersion": "v3",
  "outcome": "REJECTED",
  "reasonCode": "INVALID_FIELD_TYPE",
  "tenantScope": "authenticated",
  "sideEffect": "NONE"
}
```

**Không log raw `invalidFieldValue`**. Nếu cần chỉ rõ field, dùng schema-defined field ID với allowlist.

### Tương quan có ích

- WAF SQLi match + app validation reject → ranh giới schema đã chặn input sai; vẫn điều tra theo bối cảnh.
- WAF SQLi match + app allow + DB query error → cần xem code/query fingerprint để đánh giá có injection hay chỉ false positive; chưa đủ bằng chứng.
- WAF block + origin không có request span → phù hợp với quyết định block tại edge.
- WAF alert + app 403 authorization → có thể là dò tài nguyên hoặc false positive; phải xem scope.
- Không có WAF event + app phát hiện raw operator object → có thể do inspection gap hoặc traffic bypass; xác định nguyên nhân.

**Không đưa trực tiếp WAF score thành business authorization decision**. Phân quyền resource phải dựa trên authentication, role, ownership và policy đã kiểm chứng, không dựa một heuristic score.

## 24. Runbook: điều tra một đợt SQLi signal tăng

### Ví dụ bối cảnh

Dashboard báo số WAF matches gắn nhãn `sqli` tăng ở `POST /api/search` trong 10 phút. Nhiều request vẫn có action `allow`.

**Các bước điều tra an toàn:**

1. Xác nhận **source của metric**, sampling, request dedup và policy version.
2. So với baseline traffic theo method/route/region; WAF rule có vừa thay đổi không?
3. Chọn một số request IDs từ log đã redacted; xem final action, inspection completeness và origin reachability.
4. Tương quan với app validation errors, request IDs, SQL query fingerprint, DB error/timeouts.
5. Xác minh endpoint thật sự dùng parameterized queries và allowlist sort/filter.
6. Kiểm tra authorization theo tenant/resource trong code/tests.
7. Review false positives: endpoint search có chủ đích nhận text về SQL/technical content không?
8. Nếu có evidence exploit, kích hoạt incident response; hạn chế route/identity bằng policy có rollback và theo dõi user impact.
9. Tạo regression test trên môi trường lab; không replay payload người dùng chứa PII vào production.
10. Ghi lại outcome: confirmed attack attempt, benign request, policy regression hay inconclusive.

### Điều không nên làm

- Kết luận breach chỉ vì rule match.
- Tắt toàn bộ WAF SQLi protection vì một false positive.
- Echo raw matched payload vào ticket/chat rộng quyền.
- Tự thực thi SQL hoặc command lấy từ alert để “xem nó làm gì”.
- Thay query parameterization bằng việc tăng ngưỡng block của WAF.

## 25. Runbook: XSS signal tăng và trang quản trị

Một WAF rule báo `xss` trên request comment. App vẫn chấp nhận content có `<` vì đây là sản phẩm hỗ trợ soạn bài kỹ thuật.

### Câu hỏi đúng

1. Data field này là **plain text**, rich HTML hay markup language được phép?
2. Frontend render bằng `textContent`/framework interpolation hay `innerHTML`?
3. Nếu rich HTML, sanitizer có allowlist và URL policy không?
4. Có server-side HTML email, PDF generator hoặc admin log viewer dùng cùng field không?
5. WAF rule match do markup hợp lệ hay pattern thực sự có đường tới executable context?
6. User/admin impact của việc block là gì?
7. Có stored-XSS regression tests qua nhiều viewers không?

### Quyết định dựa trên context

Nếu field là **plain text** và app dùng safe text sink, block mọi dấu `<` có thể là false positive đáng kể. Nếu field là raw HTML được đưa vào `innerHTML` mà không sanitize, **lỗi cần sửa ở app**, dù WAF đang block một số request.

WAF không thể biết chắc **output context** chỉ từ HTTP request body. Cần application owner xác nhận sink thực.

## 26. Kiểm thử WAF signal trong môi trường được phép

### 26.1. Ma trận kiểm thử

| Case | Mục tiêu | Kỳ vọng |
| --- | --- | --- |
| Request bình thường | Baseline | Allow, không match ngoài dự kiến |
| Input text có từ SQL | False-positive control | Không block nếu nghiệp vụ cho phép |
| Markup-looking text | Text context | Safe rendering, WAF rule outcome được review |
| JSON sai kiểu | API contract | App reject hoặc WAF policy rõ |
| Duplicate JSON keys | Parser consistency | Strict parser reject nếu contract |
| Payload vượt body inspection limit | Coverage | `inspectionComplete=false`/policy rõ |
| Route ngoài WAF scope | Coverage gap | Inventory phát hiện và khắc phục |
| Rule mới monitor-only | Chạy canary | Có signal, không chặn người dùng |
| Rule bật enforcement | Chính sách | Final action và origin reachability đúng |
| Challenge | Decision chain | Challenge outcome không đếm như block SQLi |
| Rate limit | Phân biệt controls | Không gán nhầm thành injection |
| Nhiều rule trên một request | Dedup | Một distinct request, nhiều matches |
| Header từ client tự khai | Trusted identity | Không override client identity trusted |
| API request có token | Privacy | Không log token/body |
| Raw path chứa PII | Cardinality/privacy | Chuyển sang route template |
| Long User-Agent | Bounded telemetry | Không tạo labels/log không giới hạn |
| Match nhưng origin 200 | Outcome | Không tự kết luận khai thác thành công |
| App 403 mà WAF allow | Authorization | Trạng thái được phân biệt |
| DB timeout sau request | Correlation | Chỉ gắn khi trace/request ID trùng |
| WAF log ingest delay | Alert accuracy | Không suy sai vì late arrival |
| Vendor rule upgrade | Regression | Baseline/canary/rollback test |
| Failure của log exporter | Observability | Health alert, không ngụy tạo “zero attacks” |
| Stored WAF payload trong dashboard | Second-order XSS | Safe text output |
| Synthetic injection-like fixture | Rule detection | Dùng lab đã được phép, không chạy trên live user |
| Blocked origin request | E2E | Origin không thực thi command |
| False-positive rollback | Safety | Chỉ disable scope cần thiết |
| Multi-tenant analysis | Privacy | Không lộ tenant/customer data qua dashboard |

### 26.2. Thử nghiệm theo request lifecycle

1. Tạo môi trường WAF staging có policy/version rõ.
2. Chuẩn bị các fixture hợp lệ và nghi vấn **không chứa dữ liệu thật**.
3. Chạy traffic với tần suất giới hạn, có quyền và có telemetry.
4. Kiểm tra WAF event/score/action.
5. Kiểm tra gateway/app logs để biết request được forward hay block.
6. Nếu app đã nhận, xác minh schema, auth và DB query binding.
7. Kiểm tra origin/database **không có side effects** với request bị reject/block.
8. So số matched requests với actual requests bằng cùng trace/request ID.
9. Xác minh WAF payload fields được redact trong log và UI.
10. Rút ra false-positive cases, policy gaps và test fixtures có thể lặp lại.

Không chạy scan hoặc replay payload thật vào production khi chưa được phép; WAF testing phải tuân thủ scope an toàn và ngân sách của môi trường.

## 27. Unit test telemetry normalizer bằng Vitest

Giả định `normalizeWafEvent` từ mục 21 được export ở `./waf-normalizer.js` sau khi biên dịch TypeScript.

```js
import { describe, expect, it } from "vitest";
import { normalizeWafEvent } from "./waf-normalizer.js";

const base = {
  requestId: "edge_6c42",
  ruleId: "managed-rule-204",
  policyVersion: "v3",
  action: "block",
  category: "sqli",
  routeTemplate: "/api/orders",
  inspected: true,
  score: 6,
};

describe("normalizeWafEvent", () => {
  it("chỉ xuất các trường đã duyệt", () => {
    const event = normalizeWafEvent({
      ...base,
      body: "private request body",
      authorization: "Bearer secret",
      matchedData: "sensitive input",
    });

    expect(event?.action).toBe("block");
    expect(event?.routeTemplate).toBe("/api/orders");
    expect(JSON.stringify(event)).not.toContain("private");
    expect(JSON.stringify(event)).not.toContain("Bearer");
    expect(JSON.stringify(event)).not.toContain("sensitive");
  });

  it("gom route lạ và từ chối action không hợp lệ", () => {
    const event = normalizeWafEvent({
      ...base,
      routeTemplate: "/api/private/account/123",
    });
    expect(event?.routeTemplate).toBe("/_other");

    expect(normalizeWafEvent({
      ...base, action: "execute-command",
    })).toBeNull();
  });

  it("không tin score không hữu hạn hoặc control chars", () => {
    const event = normalizeWafEvent({
      ...base, score: Number.POSITIVE_INFINITY,
    });
    expect(event?.score).toBeNull();

    expect(normalizeWafEvent({
      ...base, requestId: "edge_1\nanother",
    })).toBeNull();
  });
});
```

Đây là **unit test schema telemetry**, không chứng minh WAF thật đã block một request. Cần E2E testing với vendor policy, event transport, app request mapping và ingestion pipeline trên môi trường được phép.

## 28. Điều tra sự cố và hành động phản ứng

Khi xác định có evidence đáng tin về một cuộc tấn công hoặc abuse, quy trình phối hợp nên rõ:

1. **Đánh giá mức độ:** attack attempt, suspected exploit, confirmed access, data exposure hoặc DoS.
2. **Xác định phạm vi:** service, route, principal/tenant, time window, regions, hệ thống downstream.
3. **Bảo toàn evidence:** event IDs, rule versions, traces, audit records; hạn chế raw payload/secret.
4. **Containment:** thay đổi WAF policy, rate limits, tạm khóa identity hoặc cô lập origin theo approval/quy trình.
5. **Sửa root cause:** injection ở code, unsafe sink, thiếu auth, parser mismatch, exposure của origin.
6. **Xác minh:** regression tests trên code và WAF; kiểm tra false positives trước rollout.
7. **Giám sát sau fix:** origin errors, WAF signals, business success và retry patterns.
8. **Thông báo và hậu kiểm:** theo incident policy, ghi lại lessons learned và ownership.

**Không block một địa chỉ hoặc route nhạy cảm chỉ vì một event không đầy đủ mà không kiểm tra tác động**, trừ khi runbook/automation đã có điều kiện khẩn cấp được phê duyệt. Mọi thay đổi enforcement nên có rollback, TTL/review và audit.

## 29. Những hiểu lầm thường gặp

- **“WAF match = exploit thành công.”** Match chỉ là tín hiệu, không phải kết luận.
- **“WAF block = ứng dụng không cần vá injection.”** Vẫn phải sửa query/DOM/authorization.
- **“Không có WAF event = không có tấn công.”** Có thể là false negative, bypass hoặc ingestion failure.
- **“HTTP 403 là WAF block.”** Có thể do app/auth/gateway.
- **“Anomaly score 8 nghĩa xác suất tấn công 80%.”** Không có ý nghĩa xác suất universal.
- **“Mỗi rule match là một request riêng.”** Một request có thể match nhiều rules.
- **“Tăng số block chứng minh an toàn hơn.”** Có thể là false positives hoặc policy update.
- **“Một rule phổ biến phát hiện được mọi SQLi/XSS.”** Grammar và sink context rất đa dạng.
- **“WAF hiểu mọi JSON/GraphQL body.”** Inspection scope/parser/version/size có giới hạn.
- **“WAF tự kiểm tra quyền tenant.”** Authorization vẫn phải ở service/data layer.
- **“WAF thay rate limit và bot controls.”** Các controls có mục tiêu khác nhau.
- **“IP trong X-Forwarded-For luôn đáng tin.”** Phải có proxy trust chain.
- **“Rule tuning nên tắt cả domain nếu có false positive.”** Exclusion cần thu hẹp và review.
- **“Chỉ cần nhìn logs có rule ID là đủ điều tra.”** Cần action, origin reachability và app evidence.
- **“Matched payload trong WAF log là dữ liệu an toàn.”** Nó có thể chứa token/PII hoặc gây stored XSS.
- **“WAF logs được sampled vẫn là tổng số requests.”** Cần hiểu sampling/denominator.
- **“SQLi rate cao đồng nghĩa DB đang bị compromise.”** Cần trace/audit evidence.
- **“Chỉ số precision có thể tính từ blocked logs.”** Nhãn TP/FP và sampling gây bias.
- **“False negative có thể biết hết từ WAF events.”** Những request không match không thể tự xuất hiện trong matched events.
- **“Rule mới chỉ ảnh hưởng bảo mật.”** Có thể gây regression lớn trong UX và business.
- **“Prompt injection có thể được chặn bằng WAF regex chung.”** LLM trust boundary nằm ngoài khả năng hiểu ngữ nghĩa của WAF truyền thống.
- **“WAF chỉ ở edge là đủ cho internal APIs và queue.”** Không phải mọi luồng đều đi qua edge.
- **“Cứ thu toàn bộ body để điều tra.”** Có nguy cơ lộ dữ liệu và vi phạm privacy.
- **“Tăng ngưỡng timeout hoặc block rate là root-cause fix.”** Phải sửa application và kiến trúc khi có lỗi.

## 30. Checklist triển khai và code review: WAF signal

1. Có sơ đồ xác định WAF nằm ở đâu trong đường request và origin có thể bị truy cập trực tiếp không?
2. Có inventory đầy đủ host/route/API/upload/GraphQL/streaming/WebSocket không?
3. WAF inspection scope, body size limit, decoding, compression và bypass policy có được document không?
4. Event schema có request ID, action, rule ID/version, category, score, threshold và inspection completeness khi có thể không?
5. Logs có phân biệt rule match, anomaly score, policy decision và final edge action không?
6. Có biết request đã được forward đến origin hay chưa, thay vì suy từ HTTP status không?
7. Có dedup theo distinct request trước khi tính matched/block rate không?
8. Dashboard có denominator đúng với scope/traffic sampling không?
9. Metrics có phân tích theo route template/method/environment/rule version, không dùng raw query labels không?
10. Có monitor ingestion lag/exporter health để tránh nhận sai “zero alerts” không?
11. Client IP/identity có lấy qua trusted proxy chain và authenticated context không?
12. WAF fields chứa raw input có được giới hạn/redact trước khi đưa vào SIEM, ticket, chat hoặc dashboard không?
13. Có access control, retention và audit đối với payload samples nhạy cảm không?
14. WAF event ID có được map với app request/trace ID bằng nguồn trusted không?
15. Có telemetry ứng dụng về schema rejection, authorization failure, DB query anomalies, timeout và side effects không?
16. Khi alert SQLi/XSS, có phân biệt attempt với actual exploit và có procedure xác minh bằng app owner không?
17. Có đánh giá false positives trên text search, technical content, rich HTML, upload và API clients hợp lệ không?
18. Rule tuning có monitor-only/canary/targeted exclusions, ownership, review date và rollback không?
19. Có tránh disable toàn domain/rule group chỉ vì một endpoint false positive không?
20. False negatives có được tìm qua app security testing, parser consistency tests, coverage monitoring và secure coding review không?
21. Có giữ SQL/NoSQL parameter binding, OS argument APIs, output encoding và authorization bất kể WAF action không?
22. WAF/rate limit/bot controls có được phân biệt trong alert categories và final action không?
23. Có alert có ngữ cảnh (route, rule version, app metrics, baseline), không chỉ một match là paging không?
24. Incident playbooks có evidence collection, containment, fix root cause, verification, rollback và postmortem không?
25. Staging tests có fixtures an toàn, policy version rõ, không replay raw production payload không?
26. Tests có kiểm tra WAF decision, origin reachability, app response và DB side effects không?
27. Có kiểm thử exporter/normalizer không làm lộ token, body, PII hoặc high-cardinality strings không?
28. Dashboard/admin log viewer có dùng safe output sinks để tránh second-order XSS từ WAF payload không?
29. GraphQL/API-specific operation/schema information có được xác minh ở app trước khi correlation không?
30. Khi thay WAF vendor/rule set/version, có regression tests và so sánh false-positive impact không?

**Nguyên tắc cốt lõi:** **WAF signal là dữ liệu quan sát giúp phát hiện và ưu tiên điều tra, không phải bằng chứng tự thân rằng một payload độc hại đã khai thác thành công hoặc rằng mọi request được cho qua đều an toàn**. Hãy gắn WAF rules với hành động thực tế, phạm vi inspection và phiên bản policy; tương quan với gateway, application, authorization và database; bảo vệ chính dữ liệu telemetry khỏi rò rỉ hoặc injection thứ cấp. Đồng thời duy trì **phòng vệ tại sink** — parameterized SQL/NoSQL, API argument separation, output encoding, input validation và least privilege — để ứng dụng vẫn vững khi WAF phát hiện thiếu hoặc được cấu hình sai.
