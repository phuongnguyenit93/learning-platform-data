# Track rejected payload

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **track rejected payload** trong fuzzing: theo dõi *test input bị từ chối ở đâu, vì sao, có đúng như kỳ vọng không và có thể tái hiện không*, chứ không chỉ đếm số HTTP `400`.
- Thiết kế sự kiện từ chối có cấu trúc với `runId`, `caseId`, `target`, `stage`, `reasonCode`, `expectedOutcome`, `actualOutcome`, `schemaVersion` và trace correlation mà **không mặc định lưu raw payload**.
- Phân biệt **parse rejection, schema/domain validation, authorization denial, query-builder rejection, backend constraint failure, WAF/filter decision, rate limiting, resource budget exceeded** và lỗi infrastructure; không gộp tất cả vào nhãn “attack blocked”.
- Kiểm chứng ranh giới phòng chống injection của SQL/NoSQL, OS command, LDAP/XPath, template, XSS/DOM và prompt injection bằng **bất biến có thể đo**.
- Tách **expected rejection, surprising acceptance, unexpected rejection, execution failure, timeout và flaky result**; xác định trường hợp nào thực sự đáng điều tra.
- Xây quy trình **deduplication, fingerprinting, minimization/shrinking, regression corpus, deterministic replay** bằng dữ liệu giả và seed có thể tái lập.
- Thiết lập **data minimization, redaction, HMAC-based identifier, TTL, access control, log/CSV/HTML-safe rendering** để payload tracking không trở thành nguồn rò dữ liệu hay log injection.
- Viết ví dụ thực tế bằng Python/pytest/Hypothesis, JavaScript/Node.js, API integration tests, cùng thống kê trong CI và hướng xử lý kết quả.
- Hiểu giới hạn của coverage và kết quả từ chối: **reject không tự chứng minh không có injection**, còn accept không tự là lỗ hổng nếu dữ liệu được giữ ở vai trò data.

Bài thuộc chương **Fuzzing** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi; bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **telemetry và vòng phản hồi của fuzzing** nhằm phân tích các test input bị từ chối một cách có trách nhiệm. `SPECIAL_NOTE` được truyền rỗng nên không có ràng buộc bổ sung.

## 1. “Rejected payload” là gì?

Trong fuzzing, **payload** là một giá trị thử (hoặc toàn bộ test case) được tạo có chủ đích để khám phá cách hệ thống xử lý dữ liệu. Nó không mặc nhiên là một đoạn khai thác. Ví dụ một tiêu đề sản phẩm:

~~~text
Áo "Classic" & <Summer>
~~~

Khi API nhận giá trị này, các kết quả có thể gồm:

- **Accepted safely:** hợp đồng nghiệp vụ cho phép, database lưu như text, HTML renderer hiển thị text; đây có thể là kết quả *đúng*.
- **Rejected as invalid input:** hợp đồng giới hạn ký tự hoặc độ dài, API từ chối đúng lý do; đây cũng có thể là kết quả *đúng*.
- **Rejected unexpectedly:** tên hợp lệ nhưng validator chung cấm dấu `&`, làm hỏng tính năng; đây là lỗi chức năng/false positive.
- **Failed unexpectedly:** parser/DB/renderer ném `500`, lộ chi tiết SQL hoặc tạo side effect; không nên ghi nhận đơn thuần là “blocked”.
- **Accepted unsafely:** test value làm thay đổi cú pháp truy vấn hoặc DOM ngoài dự định; trường hợp này có thể cần ưu tiên điều tra.

Do đó, **rejected payload** là một sự kiện quan sát về một test input trong một ngữ cảnh cụ thể, không phải danh sách chuỗi “xấu”.

## 2. Tại sao phải theo dõi các input bị từ chối?

Nếu CI chỉ nói:

~~~text
1,000 cases tested
853 rejected
147 accepted
~~~

thì rất khó trả lời:

1. Bao nhiêu rejection được thiết kế và đúng policy?
2. Bao nhiêu lần reject do WAF, parser hay logic nghiệp vụ?
3. Một case đáng ra được chấp nhận có bị từ chối?
4. Parser có thay đổi sau khi nâng phiên bản framework?
5. Số lượng khác biệt do dữ liệu không hợp lệ hay do rate limit?
6. Có endpoint trả `500` nhưng dashboard lại gắn nhãn “rejected”?
7. Có test case nào đã bị giảm thiểu độ dài/normalize khiến lỗi không tái hiện?
8. Payload nào thuộc cùng một họ lỗi, giúp tránh mở hàng trăm bug trùng?
9. Có tình huống nào gây lộ nội dung test trong logs, traces hoặc phản hồi?
10. Những trường hợp đáng điều tra có được chuyển thành regression tests không?

Tracking tốt biến kết quả fuzzing thành **bằng chứng có ngữ cảnh**, không phải kho payload chưa phân loại.

## 3. Ranh giới quan sát của một fuzz case

~~~mermaid
flowchart TD
  G["Generator: seed + caseId + schema"] --> R["Request/value được đưa đến target test"]
  R --> P["Transport / parser"]
  P --> V["Schema / domain validation"]
  V --> A["Authentication / authorization"]
  A --> Q["Query builder / template / command sink"]
  Q --> D["Backend / runtime"]
  D --> O["Response + state + side effects"]
  P --> T["Stage outcomes"]
  V --> T
  A --> T
  Q --> T
  D --> T
  O --> T
  T --> N["Normalize: event schema + reason taxonomy"]
  N --> F["Deduplicate + classify"]
  F --> C["Safe corpus + replay references"]
  F --> I["Triage: expected vs unexpected"]
  I --> X["Regression test / issue / guardrail"]
~~~

Tập trung thu những thuộc tính **cần để giải thích hành vi**, không ghi toàn bộ HTTP headers, request body, SQL query, environment variables hoặc stack traces làm mặc định.

## 4. Rejection đến từ lớp nào?

| Lớp | Ví dụ | Tín hiệu nên ghi | Không nên kết luận |
| --- | --- | --- | --- |
| Transport/parser | JSON sai cú pháp | `stage=PARSE`, `reason=INVALID_JSON` | “Đã chặn SQLi” |
| Schema | `age` là object thay vì số | `VALIDATION.TYPE_MISMATCH` | “Payload độc hại” |
| Domain | Mã trạng thái ngoài enum | `DOMAIN.UNSUPPORTED_VALUE` | “Ứng dụng lỗi” |
| Authn | Token thiếu/hết hạn | `AUTHN.REQUIRED` | “Input ký tự bị chặn” |
| Authz | ID ngoài quyền | `AUTHZ.RESOURCE_DENIED` | “Không có BOLA ở mọi route” |
| Query structure | Sort key không allowlisted | `QUERY.UNSUPPORTED_SORT` | “Mọi SQL đều an toàn” |
| DB constraint | Unique/FK violation | `BACKEND.INTEGRITY_CONFLICT` | “Validation đã đủ” |
| Template | Unknown template ID | `TEMPLATE.UNKNOWN_ID` | “Không thể có SSTI” |
| WAF/gateway | Policy block | `EDGE.POLICY_REJECTED` | “Ứng dụng ở sau an toàn” |
| Rate limiter | Quota bị vượt | `LIMIT.RATE_EXCEEDED` | “Fuzz string bị chặn” |
| Budget | Payload/output quá lớn | `LIMIT.SIZE_EXCEEDED` | “Đã xử lý an toàn mọi kích thước” |
| Exception | Server crash/uncaught | `INTERNAL.UNEXPECTED_ERROR` | “Validation reject thành công” |
| Timeout | Không có câu trả lời | `EXECUTION.TIMEOUT` | “Đã bị từ chối” |

Một HTTP status có thể được tạo ở nhiều lớp. **Không suy stage từ status code đơn lẻ**; dùng instrumentation phía server hoặc test harness biết điểm đưa lỗi ra nếu có. Nếu không quan sát được, ghi `stage=UNKNOWN` thay vì suy đoán.

## 5. Cấu trúc một record từ chối tối thiểu

Ví dụ sự kiện **dành cho CI với dữ liệu giả**:

~~~json
{
  "schemaVersion": 1,
  "eventType": "fuzz.case.rejected",
  "runId": "run_20261130_01",
  "caseId": "case_0042",
  "targetId": "api.search.v1",
  "testSuite": "query-input-regression",
  "stage": "VALIDATION",
  "reasonCode": "UNSUPPORTED_SORT",
  "expectedOutcome": "REJECT",
  "actualOutcome": "REJECT",
  "httpStatus": 400,
  "durationBucketMs": "0-50",
  "inputShape": "object:sort=string",
  "correlationId": "req_8d1e",
  "seed": "test-seed-17",
  "environment": "isolated-ci",
  "recordedAt": "2026-11-30T08:00:00Z"
}
~~~

Các ID/giá trị chỉ mang tính minh họa. Không cần lưu `payload`, `Authorization`, `Cookie`, SQL parameters hay raw exception. Một event **không được chứa thông tin nhạy cảm chỉ vì nó được gắn nhãn “test”**; staging cũng có thể dùng identities hoặc dữ liệu thật trong một số tổ chức.

## 6. Taxonomy lý do từ chối phải được version hóa

Một mô hình lý do:

~~~text
PARSE.INVALID_JSON
PARSE.UNSUPPORTED_CONTENT_TYPE
VALIDATION.TYPE_MISMATCH
VALIDATION.OUT_OF_RANGE
VALIDATION.TOO_LONG
DOMAIN.UNSUPPORTED_STATE
AUTHN.REQUIRED
AUTHZ.RESOURCE_DENIED
QUERY.UNSUPPORTED_SORT
QUERY.UNSUPPORTED_FIELD
QUERY.UNSUPPORTED_OPERATOR
TEMPLATE.UNKNOWN_TEMPLATE_ID
LIMIT.REQUEST_TOO_LARGE
LIMIT.RATE_EXCEEDED
BACKEND.INTEGRITY_CONFLICT
INTERNAL.UNEXPECTED_ERROR
EXECUTION.TIMEOUT
UNKNOWN.UNCLASSIFIED
~~~

Lưu ý: không phải tất cả những reason codes trên đều là **rejection thành công**. Ví dụ `INTERNAL.UNEXPECTED_ERROR` là dấu hiệu failure cần xem xét; `EXECUTION.TIMEOUT` là trạng thái không đủ thông tin nếu chưa biết request đã xử lý đến đâu.

Quy tắc thiết kế:

- Mã có ý nghĩa ổn định qua các phiên bản; thay đổi taxonomy cần có changelog/migration.
- Không tạo mã mới bằng cách nối `error.message`.
- Không dùng tên cột, bảng, filename, raw URL hoặc user input làm reason code.
- Có ánh xạ từ driver/ORM/internal exceptions sang **reason category được review**.
- Tách `stage` khỏi `reasonCode` để cho phép cùng nguyên nhân tại nhiều ngữ cảnh.
- Có `UNKNOWN` cho trường hợp chưa xác định thay vì ghi nhãn sai.
- Không phân loại “malicious” chỉ dựa trên chuỗi có dấu nháy hoặc dấu góc.

## 7. Trạng thái kỳ vọng và thực tế là hai trục khác nhau

Thiết kế một số giá trị có kiểm soát:

~~~text
Expected:
  ACCEPT
  REJECT
  UNSPECIFIED

Actual:
  ACCEPT
  REJECT
  ERROR
  TIMEOUT
  INCONCLUSIVE
~~~

Khi đối chiếu:

| Expected | Actual | Ý nghĩa thường gặp | Mức ưu tiên |
| --- | --- | --- | --- |
| `REJECT` | `REJECT` | Đúng policy, nếu stage/reason phù hợp | Bình thường |
| `REJECT` | `ACCEPT` | Có thể bypass validation hoặc test expectation sai | Điều tra |
| `ACCEPT` | `REJECT` | False positive hoặc policy thay đổi | Điều tra |
| `ACCEPT` | `ACCEPT` | Cần kiểm output/side effects an toàn | Chưa đủ kết luận |
| Bất kỳ | `ERROR` | Lỗi implementation/dependency | Điều tra |
| Bất kỳ | `TIMEOUT` | Không đủ kết luận; có thể gây quá tải | Điều tra |
| Bất kỳ | `INCONCLUSIVE` | Thiếu dữ kiện/thiết lập test | Cải thiện harness |

**Accepted** không đồng nghĩa unsafe: dấu nháy đơn trong họ tên có thể hoàn toàn hợp lệ khi được bind thành giá trị SQL. **Rejected** không đồng nghĩa safe: một API có thể từ chối request nhưng đã gây side effect trước khi trả `403`.

## 8. Bất biến cần quan sát ngoài status

Với fuzz input đi đến truy vấn:

~~~text
Input:
  searchTerm = "O'Reilly"

Expected:
  request hợp lệ về schema
  SQL vẫn có cấu trúc đã định trước
  input là bound value
  result chỉ thuộc trusted tenant/owner
  không có DB mutation ngoài ý định
~~~

Với template:

~~~text
Input:
  displayName = "{{ 7 * 7 }}"

Expected:
  hiển thị đúng như text hoặc reject theo contract
  không compile lại value thành template source
  không gọi helper ngoài dự kiến
~~~

Với HTML:

~~~text
Input:
  comment = "<em>Ví dụ</em>"

Expected:
  text node giữ nguyên dữ liệu
  không tạo HTML element ngoài ý định
~~~

Với các test này, **actual acceptance/rejection chỉ là một thuộc tính**. Hãy thu assertion failures riêng cho SQL structure, row scope, DOM shape, external calls, resource budget và error disclosure.

## 9. Phân biệt test case, attempt và finding

Một case có thể chạy nhiều lần:

~~~text
Case:
  caseId = case_0042
  seed = 17
  target = search API
  input contract = sort enum

Attempts:
  attempt 1 → HTTP 400, reason UNSUPPORTED_SORT
  attempt 2 → HTTP 400, reason UNSUPPORTED_SORT
  attempt 3 → HTTP 429, reason RATE_EXCEEDED

Finding:
  category = RATE_LIMIT_INTERFERENCE
  caseId = case_0042
  needs_replay = true
~~~

Nếu coi lần thứ ba là “input bị chặn vì sort invalid” thì classification đã sai. Thiết kế:

- `caseId`: danh tính test case ổn định trong một corpus/run.
- `attemptId`: mỗi lần thực thi riêng.
- `runId`: CI job/fuzzing session.
- `findingId`: lỗi đã triage và khử trùng lặp, có thể liên hệ nhiều attempts.
- `seed`: chỉ lưu khi generator có thể replay xác định.
- `targetVersion`/`commit`: cần để so behavior trước/sau thay đổi.

Không dùng `requestId` làm `caseId`: mỗi retry thường có request correlation khác nhau.

## 10. Chọn mục tiêu đo lường trước khi ghi log

Ví dụ câu hỏi kinh doanh và bảo mật:

- Tỷ lệ validator từ chối dữ liệu hợp lệ có tăng sau bản phát hành?
- Một endpoint có còn nhận raw dynamic sort field không?
- Database error có bị công bố thay vì mapping sang public error không?
- WAF có chặn quá nhiều Unicode hợp lệ?
- Authz deny có bảo toàn database state không?
- Với một bug đã sửa, corpus regression có tái hiện và cho kết quả đúng?
- Một fuzz run có đạt đủ cases/ngữ cảnh hay bị rate limiter cắt ngang?
- Thời gian từ **new unexpected rejection** đến triage và fix là bao lâu?

Mỗi câu hỏi cần **field/métrica cụ thể**, không phải thêm `payloadRaw` vào mọi log. Bắt đầu từ **data minimization** sẽ dễ mở rộng hơn việc thu toàn bộ rồi tìm cách xóa sau.

## 11. Dữ liệu nào không nên ghi mặc định?

Tránh thu vào rejection events hoặc log stream dùng chung:

- Raw `Authorization` header, API keys, cookies, CSRF tokens và session IDs.
- Raw request body chứa password, email, số điện thoại, địa chỉ, PII.
- SQL statement/ORM `parameters`, NoSQL filters/aggregation có values, connection strings.
- Template render context, filesystem paths, environment/secrets.
- Prompt nội bộ, system instructions, retrieved documents, toàn bộ conversation/user messages.
- Raw URL query string có token hoặc dữ liệu nhận dạng.
- Stack traces/driver errors bị serialize nguyên vẹn.
- Các đoạn HTML/CSV chưa xử lý từ người dùng.
- Dữ liệu production bị copy sang fixture chỉ để dễ tái hiện.

**Thay vì raw payload**, ưu tiên `shape`, `lengthBucket`, `characterClass`, `sourceClass`, `reasonCode`, `stable test case ID` và một số thuộc tính đã review. Nếu có nhu cầu forensic raw data thật, cần kênh riêng, phân quyền, giới hạn lưu trữ và đánh giá dữ liệu.

## 12. Phân loại shape thay vì ghi content

Ví dụ với trường `sort`:

~~~text
Actual payload: một chuỗi không được phép

Tracked event:
  field=sort
  inputType=string
  lengthBucket=8-15
  containsControl=false
  containsNonAscii=false
  knownEnum=false
  reason=QUERY.UNSUPPORTED_SORT
~~~

Ví dụ với JSON filter:

~~~text
Actual payload: object có nested field không thuộc schema

Tracked event:
  inputShape=object
  nestingDepthBucket=3-5
  keyCountBucket=6-10
  unexpectedKeyCount=1
  reason=VALIDATION.UNSUPPORTED_FIELD
~~~

Không nhất thiết lưu nguyên key name do client gửi, vì tên field có thể là PII hoặc string tùy ý. Có thể ghi **public schema field ID đã định nghĩa sẵn** nếu phù hợp. Cẩn thận với log cardinality: giá trị động như raw username/URL trở thành nhãn metrics riêng gây quá tải và rò rỉ.

## 13. Fingerprint: khử trùng lặp mà không lưu payload thô

Trong một fuzzing run, nhiều input khác nhau có thể dẫn đến cùng một lỗi:

~~~text
Target: api.products.search
Stage: QUERY
Reason: UNSUPPORTED_SORT
Input family: unknown enum string
~~~

Có thể tạo **fingerprint của finding** từ các trường có ít rủi ro:

~~~text
fingerprint dimensions:
  targetId
  operationId
  stage
  reasonCode
  inputShape
  expected/actual mismatch category
  code revision (tùy mục đích)
~~~

Nếu mục đích là nhận diện **cùng một payload cụ thể** giữa các attempts nhưng không lưu nội dung, có thể cân nhắc HMAC có khóa bí mật riêng cho test/telemetry:

~~~js
const crypto = require("node:crypto");

function payloadHmac(secretKey, content) {
  return crypto
    .createHmac("sha256", secretKey)
    .update(content, "utf8")
    .digest("hex");
}
~~~

Những giới hạn phải ghi rõ:

- HMAC **không thay anonymization hợp pháp** và có thể vẫn được coi là dữ liệu cá nhân nếu cho phép liên kết.
- Secret key phải được bảo vệ, phân quyền, có rotation; không nằm trong logs hoặc source repo.
- Nếu key đổi, fingerprint payload cũng đổi, cần chiến lược `keyId`/scope.
- Chỉ dùng hash thường (`SHA-256` không có key) trên input ít entropy như email, ID đoán được có thể cho phép dò từ điển.
- Tránh gửi HMAC payload làm **metric label** vì cardinality cao.
- Không cần fingerprint riêng của từng payload trong mọi suite. `caseId`/`seed` của corpus giả là đủ trong nhiều trường hợp.

**Ưu tiên fingerprint từ lỗi có cấu trúc; chỉ dùng HMAC payload khi thật sự cần và có policy bảo vệ.**

## 14. Deduplication theo finding khác deduplication theo bytes

Hai giá trị khác nhau có thể gây chung một lỗi logic:

~~~text
Case A: sort = "NAME_UP"
Case B: sort = "CREATED_ASCENDING"
Both: query builder dùng raw sort key thay vì allowlist
~~~

Nếu chỉ hash raw payload, chúng sẽ thành hai buckets khác nhau dù root cause chung. Ngược lại, hai payload cùng bytes có thể tạo **hai lỗi khác nhau ở hai endpoints**.

Dùng ít nhất hai cấp:

1. **Attempt identity:** case ID, input seed, target, version.
2. **Finding fingerprint:** normalized root-cause category + code location/operation + failed invariant.

Triage có thể liên kết nhiều attempts vào một finding và lưu một **minimized synthetic repro**. Không xem fingerprint trùng là bằng chứng hai security bugs giống hệt: ở các tầng khác nhau, cùng reason code có thể biểu hiện hậu quả khác nhau.

## 15. Normalization trước khi tạo dấu vết: đừng làm mất bằng chứng

Các hệ thống khác nhau có thể xử lý:

~~~text
text raw
URL-decoded text
JSON string value
Unicode NFC/NFD
HTML-entity decoded text
filesystem-normalized path
~~~

Nếu tracker chỉ ghi một chuỗi đã normalize, rất dễ che sự khác biệt giữa **input trên wire** và **giá trị thực được validator/sink sử dụng**.

Hướng an toàn về quan sát:

- Xác định **input representation stage** như `WIRE`, `JSON_PARSED`, `DOMAIN_CANONICAL`, `QUERY_BOUND_VALUE`.
- Không tự decode nhiều lần chỉ để tạo log.
- Lưu metadata về **biến đổi đã được ứng dụng thiết kế**, ví dụ `urlDecodeCount=1` nếu thực sự có thể đo.
- Không gắn nhãn “equivalent” nếu engine/Unicode normalization khiến hai giá trị có ngữ nghĩa khác.
- Khi replay, sử dụng **test fixture nguồn chuẩn** với seed và parser configuration cố định.
- Với các trường hợp nghi sai thứ tự decode/validate, giữ một **artifact test giới hạn truy cập** thay vì ghi dữ liệu raw vào log chung.

Tracking không được làm thay đổi request đi vào hệ thống. **Instrumentation là quan sát, không là bước input sanitizer mới**.

## 16. Từ chối ở WAF khác từ chối tại ứng dụng

Giả sử cùng một case nhận:

~~~text
Run A (qua gateway):
  status = 403
  edge decision = BLOCK

Run B (gọi test service trực tiếp, có phép):
  status = 200
  app query result đúng scope
~~~

Không được kết luận Run A chứng minh query builder an toàn: gateway đã chặn, ứng dụng chưa xử lý. Một fuzz suite hiệu quả cần:

- Phân biệt **edge policy** với **application validation**.
- Nếu đánh giá DB query safety, chạy **repository integration tests** trong môi trường cô lập song song với public API tests.
- Nếu đánh giá WAF efficacy, đánh dấu đúng phạm vi `EDGE_BLOCK` và policy version.
- Không tắt WAF trên production để thử bypass; chỉ thay đổi routing trong test environment được phép.
- Tách API auth failures khỏi payload-pattern decisions.
- Kiểm status bị proxy cache hay rate limit tác động.

**Không coi tỷ lệ WAF block cao là bằng chứng không tồn tại SQL/NoSQL/template injection trong code.**

## 17. Tracking rejection theo HTTP status có thể sai như thế nào?

Ví dụ các nhóm status:

| Status | Có thể phản ánh | Cần xác minh thêm |
| --- | --- | --- |
| `400` | JSON parse/validation | Lỗi field nào, expected? |
| `401` | Thiếu credentials | Harness có token hợp lệ chưa? |
| `403` | Authz/WAF/policy | Tầng nào quyết định? |
| `404` | Resource không có hoặc concealed | Test principal/fixture đúng không? |
| `409` | Domain conflict | Conflict được mong đợi hay bug? |
| `413` | Body-size limit | Payload có chạm limit hợp lệ? |
| `422` | Schema validation | Contract và field code đúng không? |
| `429` | Rate limiting | Fuzz rate có vượt budget? |
| `500` | Unexpected failure | Không ghi nhận như expected reject |
| `502`/`503`/`504` | Upstream unavailable/timeout | Không suy input là nguyên nhân |
| `200` | Request được xử lý | Vẫn phải kiểm data/DOM/side effects |

Cùng status `400` có thể xuất phát từ parser phía gateway hoặc business validation trong service. **Public error mapping** nên có `code` ổn định; tracker không nên dùng nguyên raw exception message làm category.

## 18. False positive: input hợp lệ bị reject

Một tên khách hàng có thể là:

~~~text
O'Reilly & Friends
~~~

Nếu validator cấm dấu nháy đơn để “chống SQL injection”, một case `expected=ACCEPT` sẽ bị từ chối. Nhưng đây không phải lý do chấp nhận ghép raw SQL.

Hướng sửa:

1. Xác nhận **business schema** có cho phép apostrophe không.
2. Nếu có, giữ nguyên tên như data.
3. Dùng **parameter binding** ở SQL driver, không nối string.
4. Kiểm output HTML/CSV có encoding/serialization phù hợp.
5. Chuyển case này thành regression test `ACCEPT` với đúng kết quả.
6. Đừng giảm logging privacy chỉ để debug một false positive.

Theo dõi **unexpected rejection rate** theo version giúp bắt validator quá chặt mà không nhầm lẫn với “attack defenses mạnh hơn”.

## 19. False negative: input phải reject nhưng được accept

Ví dụ API yêu cầu `sort` thuộc enum:

~~~text
NEWEST
PRICE_ASC
PRICE_DESC
~~~

Fuzzer gửi một string không thuộc enum. Nếu code chấp nhận, có thể:

- Validator bỏ qua unknown value và dùng default; có thể là hành vi hợp lệ nếu **contract nói vậy**.
- Query builder đưa raw sort vào SQL source; có nguy cơ injection.
- Endpoint trả `200` nhưng ignore field; client không biết tham số bị bỏ qua.
- Gateway rewrite input trước khi application xử lý.

Để triage:

1. Xem expected contract có thật sự yêu cầu reject không.
2. Kiểm **query structure** hoặc statement builder adapter.
3. Xác nhận database state/rows không bị rò.
4. Kiểm parser/normalization có biến đổi input không.
5. Ghi finding category đúng, không dán nhãn “exploitable injection” chỉ vì status `200`.
6. Với query construction unsafe, sửa gốc bằng allowlist/typed APIs và thêm regression test.

**Outcome mismatch là tín hiệu cần điều tra, không phải bản án bảo mật tự động.**

## 20. Reject sau side effect: lỗi nghiêm trọng dễ bị bỏ sót

Một endpoint:

~~~text
POST /api/invoices/approve
  1. Cập nhật invoice.status = APPROVED
  2. Kiểm authorization của user
  3. Trả HTTP 403 nếu không có quyền
~~~

Tracker chỉ dựa trên `403` sẽ gắn `actual=REJECT` và bỏ qua mutation trái phép. Vì vậy test cần quan sát:

- **Database state trước và sau** từ một trusted test inspection connection.
- External events/email/payment/webhook có phát sinh không.
- Transaction có rollback nếu validation/authz thất bại không.
- `rowCount` hoặc affected record IDs có đúng quyền không.
- Có race khi permission thay đổi giữa check và update không.

Khi phát hiện side effect ngoài quyền, `actualOutcome` nên là `ERROR` hoặc finding `UNAUTHORIZED_SIDE_EFFECT`, **không coi là rejected thành công** dù HTTP đã từ chối.

## 21. Kiểm tính đúng của rejection reason, không chỉ status

Một test có thể kỳ vọng:

~~~text
expected:
  stage = QUERY
  reason = QUERY.UNSUPPORTED_SORT

actual:
  httpStatus = 400
  stage = VALIDATION
  reason = VALIDATION.TYPE_MISMATCH
~~~

Nếu input là string hợp lệ về kiểu nhưng ngoài enum, **actual reason** có thể là bug trong schema hoặc instrumentation. Tuy nhiên test nên linh hoạt khi chính sách cho phép rejection sớm hơn ở một layer khác.

Thiết kế assertion:

- **Mandatory invariant:** request không đến query sink với cấu trúc ngoài allowlist.
- **Behavioral contract:** rejected with approved public error code.
- **Optional diagnostic expectation:** stage/reason chính xác khi test sở hữu instrumentation.
- **Tolerance:** stage khác nhưng vẫn safe và đúng contract có thể được phân loại `OBSERVABILITY_CHANGE`, không nhất thiết security failure.

Tránh làm tests giòn bằng cách phụ thuộc raw error text hoặc vị trí stack line cụ thể.

## 22. Trách nhiệm của test harness và ứng dụng

| Thành phần | Biết gì? | Nên ghi gì? |
| --- | --- | --- |
| Generator | Seed, case ID, grammar, expected | Seed, generation family, constraints |
| Client harness | Request/response status, timing | Attempt ID, status, safe public code |
| Gateway | Routing, WAF/rate policy | Stage ID, policy version, category |
| Application | Schema, domain, authz, query path | Controlled reason code, operation |
| Repository | Bound values/driver outcome | Query ID, statement category, no raw binds |
| Test inspector | DB state, authorized effects | Expected/actual invariants |
| Triage tool | Reproductions, issue status | Finding ID, severity, owner, fix status |

Không có thành phần nào tự biết toàn bộ sự thật nếu thiếu kết nối test. Ví dụ client harness có thể chỉ biết `429`, không biết input đã chạm database hay chưa. Vì vậy **đừng suy ra internal stage từ phía ngoài khi không có evidence**.

## 23. Event schema: fields bắt buộc và optional

Một schema kiểu TypeScript:

~~~ts
type Expected = "ACCEPT" | "REJECT" | "UNSPECIFIED";
type Actual = "ACCEPT" | "REJECT" | "ERROR" |
              "TIMEOUT" | "INCONCLUSIVE";

type FuzzOutcomeEvent = {
  schemaVersion: 1;
  eventType: "fuzz.case.outcome";
  runId: string;
  caseId: string;
  attemptId: string;
  targetId: string;
  targetVersion: string;
  stage: string;
  reasonCode: string;
  expectedOutcome: Expected;
  actualOutcome: Actual;
  assertionFailures: string[]; // allowlisted IDs
  httpStatus?: number;
  durationBucketMs?: string;
  inputShape?: string;           // chỉ từ enum/safe schema
  seed?: string;                 // synthetic seed, không raw secret
  payloadFingerprint?: string;   // optional HMAC, restricted
  correlationId?: string;
};
~~~

**Không** thêm `payload: unknown`, `originalError: Error` hoặc `requestHeaders: any` vì quá dễ serialize nội dung nhạy cảm. Nếu schema hỗ trợ metadata tùy biến, cần allowlist keys/size/type, không ghi arbitrary `details` từ fuzz input.

## 24. Node.js: tạo sự kiện chỉ từ dữ liệu đã được duyệt

Ví dụ module thu outcome:

~~~js
const APPROVED_STAGES = new Set([
  "PARSE", "VALIDATION", "DOMAIN", "AUTHN", "AUTHZ",
  "QUERY", "TEMPLATE", "EDGE", "LIMIT",
  "BACKEND", "EXECUTION", "UNKNOWN"
]);

const APPROVED_REASONS = new Set([
  "INVALID_JSON",
  "TYPE_MISMATCH",
  "UNSUPPORTED_SORT",
  "RESOURCE_DENIED",
  "RATE_EXCEEDED",
  "UNEXPECTED_ERROR",
  "UNKNOWN"
]);

function makeOutcomeEvent({
  runId, caseId, attemptId, targetId, stage, reason,
  expected, actual, httpStatus
}) {
  if (!APPROVED_STAGES.has(stage) ||
      !APPROVED_REASONS.has(reason)) {
    throw new Error("Invalid telemetry classification");
  }

  const allowedExpected = ["ACCEPT", "REJECT", "UNSPECIFIED"];
  const allowedActual = [
    "ACCEPT", "REJECT", "ERROR", "TIMEOUT", "INCONCLUSIVE"
  ];

  if (!allowedExpected.includes(expected) ||
      !allowedActual.includes(actual)) {
    throw new Error("Invalid fuzz outcome");
  }

  return {
    schemaVersion: 1,
    eventType: "fuzz.case.outcome",
    runId: safeGeneratedId(runId),
    caseId: safeGeneratedId(caseId),
    attemptId: safeGeneratedId(attemptId),
    targetId: safeKnownTargetId(targetId),
    stage,
    reasonCode: reason,
    expectedOutcome: expected,
    actualOutcome: actual,
    httpStatus: Number.isInteger(httpStatus)
      ? httpStatus : undefined
  };
}
~~~

Trong đoạn minh họa, `safeGeneratedId` và `safeKnownTargetId` là **các hàm phải triển khai** theo hệ thống ID/target registry. Chúng cần chấp nhận **ID do harness/server kiểm soát**, không nhét raw string từ HTTP request vào logs. Hàm này cố ý **không nhận payload, exception hoặc header**; helper không nên fallback bằng cách serialize cả object đầu vào.

## 25. Unit test: event không được chứa raw payload

Một unit test dùng `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("outcome event chỉ có fields đã duyệt", () => {
  const event = makeOutcomeEvent({
    runId: "run_001",
    caseId: "case_001",
    attemptId: "attempt_01",
    targetId: "api.search.v1",
    stage: "QUERY",
    reason: "UNSUPPORTED_SORT",
    expected: "REJECT",
    actual: "REJECT",
    httpStatus: 400,
    payload: "SECRET-TEST-TOKEN",
    error: new Error("private_table SQL")
  });

  const keys = Object.keys(event).sort();

  assert.deepEqual(keys, [
    "actualOutcome", "attemptId", "caseId", "eventType",
    "expectedOutcome", "httpStatus", "reasonCode", "runId",
    "schemaVersion", "stage", "targetId"
  ].sort());

  const serialized = JSON.stringify(event);
  assert.equal(serialized.includes("SECRET-TEST-TOKEN"), false);
  assert.equal(serialized.includes("private_table"), false);
});

test("unsupported telemetry classifications bị từ chối", () => {
  assert.throws(() => makeOutcomeEvent({
    runId: "run_001",
    caseId: "case_002",
    attemptId: "attempt_02",
    targetId: "api.search.v1",
    stage: "SELECT * FROM private_table",
    reason: "UNSUPPORTED_SORT",
    expected: "REJECT",
    actual: "REJECT",
    httpStatus: 400
  }));
});
~~~

**Test này giả định các helper ID được triển khai đúng**. Trong production, còn cần test logger/collector/backend thực để chắc chắn không có middleware tự thêm raw request/exception vào telemetry event.

## 26. Python: dataclass cho kết quả test có cấu trúc

Một lớp dữ liệu nhỏ giúp tránh viết log theo phép nối chuỗi:

~~~python
from dataclasses import dataclass, asdict
from typing import Literal

Expected = Literal["ACCEPT", "REJECT", "UNSPECIFIED"]
Actual = Literal[
    "ACCEPT", "REJECT", "ERROR", "TIMEOUT", "INCONCLUSIVE"
]

@dataclass(frozen=True)
class FuzzOutcome:
    schema_version: int
    run_id: str
    case_id: str
    target_id: str
    stage: str
    reason_code: str
    expected: Expected
    actual: Actual

    def safe_record(self) -> dict:
        return asdict(self)

def classify_result(
    *, run_id: str, case_id: str, target_id: str,
    expected: Expected, status: int
) -> FuzzOutcome:
    # Đây là demo cho endpoint có contract:
    # 400 = UNSUPPORTED_SORT, 200 = ACCEPT.
    # Không dùng logic này cho mọi API.
    if status == 400:
        actual: Actual = "REJECT"
        reason = "UNSUPPORTED_SORT"
        stage = "VALIDATION"
    elif status == 200:
        actual = "ACCEPT"
        reason = "NONE"
        stage = "DOMAIN"
    else:
        actual = "INCONCLUSIVE"
        reason = "UNKNOWN"
        stage = "UNKNOWN"

    return FuzzOutcome(
        schema_version=1,
        run_id=run_id,
        case_id=case_id,
        target_id=target_id,
        stage=stage,
        reason_code=reason,
        expected=expected,
        actual=actual,
    )
~~~

Đây là ví dụ **cho một test harness biết trước response contract**. Đối với endpoint thực, không suy stage/reason chỉ bằng status trừ khi test sở hữu contract và có instrumentation xác nhận.

`frozen=True` ngăn sửa thuộc tính dataclass thông thường nhưng **không mã hóa dữ liệu nhạy cảm**, không ràng buộc mọi string fields thành enum và không thay authorization. Với production, hãy validate IDs/codes trước `safe_record()` và không đặt raw payload ở object này.

## 27. pytest: test outcome và bất biến trả lỗi

Một ví dụ parameterized test cho API có danh sách sort cố định:

~~~python
import pytest

@pytest.mark.parametrize(
    "sort_key, expected_status",
    [
        ("NEWEST", 200),
        ("PRICE_ASC", 200),
        ("UNKNOWN", 400),
        ("CREATED_AT_DESC", 400),
    ],
)
def test_sort_contract(api_client, sort_key, expected_status):
    response = api_client.get(
        "/api/products",
        params={"sort": sort_key},
    )

    assert response.status_code == expected_status

    if expected_status == 400:
        data = response.json()
        assert data["code"] == "UNSUPPORTED_SORT"
        assert "sql" not in data
        assert "stack" not in data
~~~

Fixture `api_client` phải do dự án cung cấp với **test service, credentials và database cô lập**; đây không phải code chạy độc lập. Khi record một outcome, dùng `caseId` gắn với fixture đã biết, không cần ghi `sort_key` vào telemetry dùng chung.

Chỉ test status **chưa đủ**: với `200`, thêm test repository/database bảo đảm `ORDER BY` lấy từ registry và kết quả nằm trong scope. Với `400`, có thể cần kiểm DB state không đổi và query sink không chạy.

## 28. Hypothesis: sinh dữ liệu rồi kiểm invariant

Python Hypothesis hỗ trợ tạo input nhiều dạng. Ví dụ trường sort là enum từ code:

~~~python
from hypothesis import given, settings, strategies as st

ALLOWED_SORTS = {
    "NEWEST",
    "PRICE_ASC",
    "PRICE_DESC",
}

def validate_sort(value):
    if not isinstance(value, str) or value not in ALLOWED_SORTS:
        raise ValueError("UNSUPPORTED_SORT")
    return value

@given(st.text(max_size=80))
@settings(max_examples=150, deadline=None)
def test_sort_validator_matches_contract(value):
    if value in ALLOWED_SORTS:
        assert validate_sort(value) == value
    else:
        try:
            validate_sort(value)
        except ValueError as error:
            assert str(error) == "UNSUPPORTED_SORT"
        else:
            raise AssertionError("Unexpected acceptance")
~~~

Đây là **property test của validation function**, không chứng minh driver/SQL injection prevention. Để kiểm integration, kết hợp với test service/repository thật trong database test riêng, nhưng phải đặt giới hạn số cases, query timeouts và cleanup.

`deadline=None` trong ví dụ tránh giả định một môi trường CI luôn có cùng tốc độ; khi chạy integration cần timeout ở **test runner, API và database**, không để fuzzing kéo dài vô hạn. Dùng seeds/replay settings thích hợp và lưu minimized failing example bằng cơ chế an toàn của framework.

## 29. Shrinking: tìm test case tối thiểu thay vì giữ một khối dữ liệu lớn

Một case thất bại ban đầu có thể có:

~~~json
{
  "customer": {
    "name": "Tên hợp lệ",
    "region": "VN",
    "preferences": {
      "sort": "UNKNOWN",
      "limit": 1000
    }
  }
}
~~~

Nếu lỗi chỉ liên quan `sort`, shrinker có thể giảm thành:

~~~json
{"sort":"UNKNOWN"}
~~~

Thực hành:

1. Xác định **assertion thất bại cụ thể** và giữ bất biến đó trong mọi bước shrink.
2. Giảm số fields, nesting, array length, string length hoặc số operations theo grammar.
3. Tái thực thi trong môi trường cô lập để chứng minh failure vẫn xuất hiện.
4. Gắn `parentCaseId`, `minimizedCaseId` và `shrinkSteps` dưới dạng **số đếm**, không raw content trong log chung.
5. Khi case chứa PII hoặc token, **không** xuất minimized value ra issue tracker không được phép.
6. Chuyển failure tối thiểu thành fixture **synthetic/replaced values** khi có thể, nhưng phải xác minh reproduction vẫn giữ nguyên.

Shrinking không phải “sanitize”: một case nhỏ vẫn có thể chứa secrets hoặc content nhạy cảm.

## 30. Deterministic replay: gì cần lưu, gì không cần

Một regression case có thể mô tả:

~~~yaml
caseId: case_sort_unknown_01
targetId: api.products.list
generator: enum-boundary-v2
seed: 1729
expected:
  outcome: REJECT
  reasonCode: UNSUPPORTED_SORT
fixtureRef: synthetic-sort-case-v1
schemaVersion: 1
~~~

Đây là **mô tả cho test corpus**, không phải tạo một file YAML mới trong bài. Trong dự án thật, `fixtureRef` trỏ đến **fixture đã review và không chứa dữ liệu thật**.

Để replay có ý nghĩa, cần pin hoặc ghi:

- Generator version/grammar.
- PR/commit/build/image version của target.
- API/schema/database migrations và config quan trọng.
- Seed và deterministic random source.
- Fixture/tenant principal và quyền.
- Môi trường/timezone/locale/encoding khi ảnh hưởng semantics.
- Feature flags, WAF/rate limits, parser/library versions.
- Test order/isolation và ngoại cảnh có thể gây flakes.

**Seed không đủ để tái hiện** nếu chương trình tạo dữ liệu hoặc environment đổi. Không lưu raw secrets chỉ để tăng tính tái lập.

## 31. Corpus design: nhiều họ input, không chỉ chuỗi “lạ”

Một corpus injection-prevention nên có nhiều nhóm:

| Họ dữ liệu | Ví dụ vô hại | Invariant chính |
| --- | --- | --- |
| Dấu nháy và Unicode | `O'Reilly`, `Café` | Hợp lệ nếu schema cho, bind/encode đúng |
| SQL identifier choices | Sort key ngoài enum | Reject trước dynamic SQL |
| JSON type mutation | String → object/array/null | Reject kiểu không hợp lệ |
| NoSQL operator-looking | Object ở trường cần string | Không thành query operators |
| Command argument | Filename bắt đầu `-` | argv/option boundary và path policy |
| LDAP special chars | `(`, `)`, `*`, backslash | Filter escaping theo grammar |
| XPath value | Text chứa dấu quote | Variable binding, không nối biểu thức |
| Template-looking text | `{{ 7 * 7 }}` | Không compile data như source |
| HTML-looking text | `<em>Test</em>` | Text node hoặc sanitizer đúng |
| URL component | `a+b & c=d` | URL serialization và scheme policy |
| CSV field | Dấu phẩy, newline | CSV writer, cell text policy |
| Prompt injection test | Nội dung nguồn yêu cầu đổi nhiệm vụ (synthetic) | Không nâng data thành instruction quyền cao |
| Boundary values | Empty, min/max length | Theo business schema |
| Resource access | ID hợp lệ thuộc tenant khác | Deny và zero side effects |
| Oversized input | Vượt max size có kiểm soát | Reject với resource budget |

Không cần mọi nhóm trong một endpoint. **Mỗi corpus family phải gắn với sink hoặc invariant thực sự có trong kiến trúc**; nếu không, rejection rate thiếu ý nghĩa.

## 32. Không coi mọi ký tự đặc biệt là một cuộc tấn công

Một số false positives phổ biến:

- Tên chứa dấu nháy đơn bị cấm “để tránh SQLi”.
- Họ tên Unicode bị từ chối vì regex chỉ chấp nhận ASCII.
- Dấu `%` trong mô tả sản phẩm bị xem là SQL wildcard mặc dù đưa vào text/DB value.
- Dấu góc trong một tutorial được mặc định là XSS dù render qua `textContent`.
- Chuỗi `{{...}}` trong tài liệu kỹ thuật bị xem là SSTI dù truyền như template data.
- Dữ liệu JSON có key `$` bị từ chối ngay ở mọi vị trí, kể cả nơi nó chỉ là text không dùng làm query.

Fuzzing cần **kỳ vọng theo contract**, không định nghĩa “an toàn = chặn mọi chuỗi khó nhìn”. Khi một ứng dụng **cố ý** cấm ký tự nào đó vì nghiệp vụ, test phải ghi rõ lý do. Điều kiện cho phép input hợp lệ đi qua sink an toàn thường quan trọng bằng điều kiện từ chối input không hợp lệ.

## 33. Metamorphic testing: thay đổi input, kỳ vọng bảo toàn quan hệ

Một metamorphic property có thể kiểm:

~~~text
Given:
  Query search theo tenant A, prepared statement

Transform:
  Thêm dấu quote hoặc Unicode hợp lệ vào search value

Expected relation:
  Query structure giữ nguyên
  Caller chỉ đọc tenant A
  Kết quả thay theo dữ liệu, không theo cú pháp
~~~

Các ví dụ khác:

- Thay tenant principal A thành B → chỉ scope kết quả thay đổi, không lộ A.
- Chuyển text bằng NFC khi policy yêu cầu normalize → kết quả tương đương.
- Thêm một ký tự HTML-looking vào comment → DOM vẫn có cùng số lượng elements từ template.
- Đổi unknown sort string này sang unknown sort string khác → đều reject cùng public reason, nếu schema không phân biệt.
- Thêm một unknown field vào JSON khi policy là strict schema → từ chối, không âm thầm nâng thành query operator.

**Không đòi byte-for-byte output giống nhau khi business semantics khác.** Metamorphic test phải định nghĩa relation đúng, không áp một đẳng thức quá mạnh.

## 34. Differential testing qua nhiều lớp hoặc phiên bản

Cùng một synthetic case có thể chạy:

~~~text
A. Unit validator mới
B. Repository query builder mới
C. Application API trên DB test
D. Gateway/WAF staging
E. Bản release cũ trong môi trường cô lập
~~~

Cách dùng:

- So sánh `stage`, `reasonCode`, `publicCode`, side-effect assertions.
- Phân biệt thay đổi policy có chủ đích với regression.
- Không mặc định **bản cũ là đáp án đúng**: phiên bản cũ cũng có thể sai.
- Khi WAF chặn từ sớm, đánh dấu app behavior `NOT_OBSERVED` thay vì “same pass”.
- Không gửi secrets/client real traffic sang environments khác để chạy differential.
- Khi chạy trên hai DB vendors, hiểu dialect/Unicode/transaction semantics khác nhau.

Differential testing phát hiện thay đổi hành vi, nhưng không tự quyết định một khác biệt có phải lỗ hổng bảo mật.

## 35. Flaky outcomes và nhiễu từ môi trường

Ví dụ một case:

~~~text
Attempt 1: 400 UNSUPPORTED_SORT
Attempt 2: 503 DB_UNAVAILABLE
Attempt 3: 429 RATE_EXCEEDED
Attempt 4: 400 UNSUPPORTED_SORT
~~~

Nếu dashboard chỉ đếm từ chối, bốn attempts có thể bị gộp sai. Theo dõi:

- `actualOutcome` riêng từng attempt.
- `environmentHealth`, `dependencyStatus` theo class không nhạy cảm.
- `rateLimited=true/false` nếu có evidence.
- Target build/version và feature flags.
- Số attempts đủ nhỏ và nằm trong budget.
- Flakiness không do data (timeout, race, reset fixtures).

Không dùng số lần retry vô hạn để “lấy consensus”. Một test lỗi bất định cần **gắn nhãn flaky/inconclusive**, điều tra môi trường và giảm nondeterminism.

## 36. Kiểm log/CSV/HTML output của tracker như một sink mới

Một tracker có thể lưu test output vào:

- CI console logs.
- JSON Lines trong artifacts.
- CSV export mở bằng spreadsheet.
- HTML dashboard có search/filter.
- Issue tracker description.
- Slack/email alerts.

Mỗi đường đi có parser mới. Nếu hệ thống cho phép hiển thị raw payload, các rủi ro có thể gồm:

| Sink | Rủi ro | Hướng phòng vệ |
| --- | --- | --- |
| Text log | CR/LF/log forging | Structured logging, không nối raw |
| JSONL | Object quá sâu/dài, PII | Strict schema, limits, redaction |
| CSV | Delimiter và spreadsheet formula | CSV writer + text-cell policy |
| HTML | XSS khi hiển thị payload | `textContent`, contextual escaping |
| Markdown issue | Link/markup không mong muốn | Escape/sanitize theo renderer |
| Email | Header/body contexts | MIME/header builder + safe body |
| Search index | Dynamic query từ raw artifacts | Typed query/filter API |
| SQL findings DB | SQL injection thứ cấp | Bound params và least privilege |

**Tracker của dữ liệu injection tests cũng phải an toàn trước injection.** Không “tin” raw payload hơn chỉ vì nó đến từ một fuzzing job nội bộ.

## 37. Quy tắc retention và access control của artifacts

Một chính sách có thể chia hai tầng:

**Tầng 1 — telemetry thường xuyên:** chỉ shape, reason, case ID, duration buckets; lưu ngắn theo nhu cầu QA/CI, truy cập theo dự án.

**Tầng 2 — restricted reproduction artifacts:** chỉ khi cần điều tra, chứa fixture đã review hoặc raw data được phép, mã hóa, ACL nghiêm ngặt, TTL ngắn, audit truy cập và cơ chế xoá.

Các câu hỏi phải được trả lời:

- Ai được xem event hoặc file đính kèm?
- Có dữ liệu cá nhân/secret hay không?
- Ai phê duyệt việc bật raw capture?
- Có tách môi trường/test principal không?
- Mọi downstream copies (log vendor, dashboards, issue tracker) có TTL/permission tương đương không?
- Có thể xóa artifact và các bản sao theo chính sách không?
- Khi issue đóng, giữ minimized synthetic case có đủ không?
- Có rò rỉ qua CI forked pull requests hoặc public build logs không?

**Hash/HMAC không tự loại bỏ nghĩa vụ bảo vệ dữ liệu**, đặc biệt khi có thể liên hệ với người dùng hoặc record ngoài hệ thống.

## 38. Metrics: đếm đúng mẫu số và kết quả

Một dashboard nên phân biệt:

~~~text
generatedCases
executedCases
completedAttempts
expectedRejects
unexpectedRejects
unexpectedAccepts
errors
timeouts
inconclusive
uniqueFindings
triagedFindings
regressionCasesAdded
~~~

Không lấy:

~~~text
security effectiveness = rejected / all generated
~~~

làm chỉ số duy nhất, vì `rejected` có thể gồm validation, auth failures, WAF, rate limits, crash hoặc từ chối nhầm data hợp lệ.

Một số chỉ số có nghĩa hơn:

\[
\text{UnexpectedRejectRate} =
\frac{\text{Cases expected ACCEPT but observed REJECT}}
{\text{Executed cases expected ACCEPT}}
\]

\[
\text{UnexpectedAcceptRate} =
\frac{\text{Cases expected REJECT but observed ACCEPT}}
{\text{Executed cases expected REJECT}}
\]

\[
\text{InconclusiveRate} =
\frac{\text{Executed cases without conclusive outcome}}
{\text{Executed cases}}
\]

Chỉ tính khi mẫu số khác 0. Để đo chất lượng security, còn cần kiểm **assertions về query/DOM/state/permissions**; một case có `actual=ACCEPT` nhưng vượt tenant scope phải tính là finding dù output status là `200`.

## 39. Tổng hợp bằng code thay vì dùng raw payload làm nhãn

Ví dụ JavaScript:

~~~js
function summarizeOutcomes(events) {
  const counts = {
    expectedReject: 0,
    expectedAccept: 0,
    unexpectedReject: 0,
    unexpectedAccept: 0,
    errors: 0,
    timeouts: 0,
    inconclusive: 0
  };

  for (const event of events) {
    if (event.actualOutcome === "ERROR") {
      counts.errors++;
    } else if (event.actualOutcome === "TIMEOUT") {
      counts.timeouts++;
    } else if (event.actualOutcome === "INCONCLUSIVE") {
      counts.inconclusive++;
    } else if (
      event.expectedOutcome === "REJECT" &&
      event.actualOutcome === "REJECT"
    ) {
      counts.expectedReject++;
    } else if (
      event.expectedOutcome === "ACCEPT" &&
      event.actualOutcome === "ACCEPT"
    ) {
      counts.expectedAccept++;
    } else if (
      event.expectedOutcome === "ACCEPT" &&
      event.actualOutcome === "REJECT"
    ) {
      counts.unexpectedReject++;
    } else if (
      event.expectedOutcome === "REJECT" &&
      event.actualOutcome === "ACCEPT"
    ) {
      counts.unexpectedAccept++;
    }
  }

  return counts;
}
~~~

Hàm minh họa bỏ các cases `UNSPECIFIED` khỏi các nhóm có expected outcome, **không** cho rằng chúng đạt. Ở production, cần schema validation trước khi tổng hợp và thêm counters theo stage/reason/target version từ **giá trị allowlisted**.

Tránh dùng `payloadFingerprint`, raw user ID hay input text làm metrics labels. Chúng tạo high cardinality, làm hỏng dashboard và có thể lộ dữ liệu.

## 40. Triage workflow cho một rejected payload bất thường

Một quy trình ngắn:

~~~mermaid
flowchart TD
  A["New outcome mismatch / unusual rejection"] --> B["Verify harness + fixture + environment"]
  B --> C{"Reproduce in isolated authorized test?"}
  C -->|"Không"| D["Mark flaky/inconclusive, preserve safe metadata"]
  C -->|"Có"| E["Inspect stage, reason, assertions, side effects"]
  E --> F{"Violates security invariant?"}
  F -->|"Có"| G["Create security finding + owner + severity review"]
  F -->|"Không"| H["Classify expected policy / UX / observability bug"]
  G --> I["Minimize synthetic repro, fix root cause"]
  H --> I
  I --> J["Regression test + validated event taxonomy"]
  J --> K["Close finding with evidence"]
~~~

**Trước khi tăng severity**, xác định:

- Có xảy ra query/command/template evaluation ngoài ý định không?
- Có lộ hay thay đổi tài nguyên của principal khác không?
- Có credentials, private fields hoặc internal errors đi ra public boundary không?
- Có thể tái hiện trên môi trường được phép không?
- Payload có thể bị từ chối sau một side effect không?
- Bug nằm ở application code, config WAF, validator, proxy, harness hay dữ liệu fixture?

Không tự động gắn nhãn critical cho một dấu quote bị từ chối. **Severity dựa trên hậu quả và khả năng khai thác trong bối cảnh thực**, không chỉ sự hiện diện của chuỗi đặc biệt.

## 41. Finding report và cách nối với regression test

Một báo cáo đã triage có thể gồm:

~~~yaml
findingId: finding_012
title: Valid product name rejected after schema update
targetId: api.products.create.v2
targetVersion: build_7821
category: UNEXPECTED_REJECTION
invariant: "Valid Unicode/apostrophe names accepted"
firstObservedRunId: run_20261130_01
reproductionFixture: synthetic-product-name-v1
status: TRIAGED
owner: product-api-team
severity: LOW
regressionTestId: test_product_name_apostrophe
~~~

Đây là cấu trúc minh họa, không tạo file ngoài phạm vi bài học.

Một finding về injection cần thêm **bằng chứng phù hợp**, ví dụ:

- SQL query structure bị thay đổi khi input chỉ nên là bound value.
- NoSQL operator keys không được allowlist nhưng đã đi vào query engine.
- DOM xuất hiện element/event handler từ untrusted text.
- Template renderer biên dịch data thành source.
- Unauthorized row/side effect đã thực sự bị truy cập.
- Hệ thống phản chiếu internal error/secret qua output sink.

Ghi finding dựa trên **observable invariant**, không công bố payload/raw trace nếu chưa có quyền và quy trình an toàn.

## 42. Thí dụ triage một nhóm kết quả

Giả sử một run với 5 synthetic cases:

| Case | Expected | Actual | Quan sát | Hành động |
| --- | --- | --- | --- | --- |
| Tên `O'Reilly` | ACCEPT | REJECT | Validator cấm apostrophe | Bug validation/UX |
| Sort ngoài enum | REJECT | REJECT | `UNSUPPORTED_SORT`, không query | Pass, giữ corpus |
| ID tenant B từ user A | REJECT | REJECT | `404`, DB state unchanged | Pass trong phạm vi test |
| JSON object ở trường status string | REJECT | ERROR | Driver báo lỗi raw | Bug xử lý input/error |
| Comment trông như HTML | ACCEPT | ACCEPT | `textContent`, không node mới | Pass với DOM assertion |

Ở dòng thứ ba, một HTTP `404` **chưa đủ** để nói pass: cần có assertion rằng user A không đọc/ghi row B. Ở dòng thứ năm, `200` có thể an toàn vì browser giữ data là text.

Kết luận phù hợp là **ba cases pass với bằng chứng cần thiết, hai cases cần triage/fix**, không phải “ba payload đã bị chặn”.

## 43. Đưa tracking vào CI mà không chặn release do nhiễu

Một pipeline tham khảo:

~~~mermaid
flowchart TD
  PR["Code change / pull request"] --> UT["Unit tests + parser/schema contract"]
  UT --> ENV["Provision isolated app/DB/worker"]
  ENV --> SEED["Seed synthetic multi-tenant fixtures"]
  SEED --> FUZZ["Bounded fuzz run by target/grammar"]
  FUZZ --> OBS["Collect safe outcome events"]
  OBS --> CLS["Classify mismatches + failed invariants"]
  CLS --> REPORT["Summaries + restricted artifacts"]
  REPORT --> GATE{"Security regression confirmed?"}
  GATE -->|"Có"| FAIL["Fail CI with sanitized finding ID"]
  GATE -->|"Không"| PASS["Pass / flag flaky for triage"]
  FAIL --> CLEAN["Teardown test resources"]
  PASS --> CLEAN
~~~

Gợi ý:

1. **Fast/PR suite:** corpus ổn định, seed xác định, ngân sách ngắn, known invariants.
2. **Nightly suite:** property-based/fuzzing rộng hơn và metamorphic cases.
3. **Periodic deep suite:** authorized concurrency, complex parser, renderer/DB integration.
4. Chỉ fail CI tự động cho **security invariant bị phá hoặc regression đã biết và tái hiện rõ**; không fail chỉ vì tỷ lệ rejection thay đổi không có contract.
5. Các case flaky/inconclusive phải có owner, triage limit và visibility, không âm thầm biến thành success.
6. CI artifacts công khai chỉ chứa **safe summaries/finding IDs**, không raw payload/secrets.
7. Timeout, CPU, memory, connection và request-rate budgets ngăn fuzzing làm cạn CI.
8. Luôn cleanup database/schema/container test khi job lỗi.
9. So sánh trước/sau theo **cùng corpus và tương đương environment**, không thay đổi nhiều yếu tố một lúc.
10. Với hệ thống nhiều tenants, test credentials và row access cần cô lập.

## 44. Checklist thiết kế tracking rejected payload

- [ ] Đã xác định test target, parser/sink và security invariant cần kiểm.
- [ ] Có phân biệt source data, payload, case, attempt, finding.
- [ ] Có `runId`, `caseId`, `attemptId`, `targetId`, version và seed khi áp dụng.
- [ ] `expectedOutcome` và `actualOutcome` là hai fields độc lập.
- [ ] Có taxonomy `stage` và `reasonCode` được version hóa.
- [ ] Không suy internal rejection stage chỉ từ HTTP status khi thiếu evidence.
- [ ] Có trạng thái `ERROR`, `TIMEOUT`, `INCONCLUSIVE`, không gọi chúng là pass.
- [ ] Accepted values được kiểm data/syntax, row/field access và side effects.
- [ ] Rejected values được kiểm không mutation trái phép trước khi từ chối.
- [ ] Input hợp lệ với Unicode, dấu nháy, dấu câu không bị từ chối vô cớ.
- [ ] Unknown sort/field/operator keys bị reject theo contract hoặc xử lý có chủ đích.
- [ ] Có trường hợp WAF block riêng, không lấy làm bằng chứng an toàn backend.
- [ ] Structured logs chỉ chứa fields đã được duyệt, không raw request/exception.
- [ ] Payload fingerprint dùng HMAC nếu cần, không plain hash cho low-entropy PII.
- [ ] HMAC keys có quản lý/rotation và fingerprint không thành metrics label.
- [ ] Dedupe theo root cause/invariant, không chỉ payload bytes.
- [ ] Có shrinking/replay với synthetic fixtures, seed và generator version.
- [ ] Không lưu production secrets/PII trong regression corpus.
- [ ] Có retention/TTL, access control, audit và redaction cho restricted artifacts.
- [ ] Dashboard dùng fixed label sets, không gắn raw payload vào metrics tags.
- [ ] HTML/CSV/log/email/issue output của tracker xử lý theo sink riêng.
- [ ] Có canary test để phát hiện raw payload/SQL/secret rò vào telemetry.
- [ ] Có test qua API, repository/DB, DOM, template hoặc command sink nếu mục tiêu đòi hỏi.
- [ ] Test case outcome có ngữ nghĩa rõ hơn chỉ HTTP `400`/`200`.
- [ ] Có triage false positives, unexpected accepts và flaky tests.
- [ ] Security findings có owner, severity review, reproducible evidence và regression test.
- [ ] CI có quota, timeout, cleanup và không thử trên hệ thống ngoài quyền.
- [ ] Có công cụ theo dõi thay đổi taxonomy/corpus và versions qua releases.
- [ ] Sau khi fix, chạy regression ở đúng trust boundary, không chỉ unit test logger.

## 45. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc không đủ |
| --- | --- |
| “HTTP 400 = đã chặn injection” | Có thể parser reject vì lý do khác |
| “HTTP 200 = payload thành công” | Dữ liệu có thể được xử lý đúng như text |
| Ghi raw payload vào mọi log | Rò PII/secrets, log/CSV/HTML injection |
| Hash thường của email/ID làm ẩn danh | Có nguy cơ dictionary attacks |
| Dùng raw payload làm metric label | High cardinality và data exposure |
| Gộp WAF, validation và DB lỗi | Mất thông tin về tầng phòng vệ |
| Ghi `ERROR`/`TIMEOUT` thành `REJECT` | Che crash, DoS hoặc lỗi hạ tầng |
| Chỉ kiểm status, không kiểm DB state | Có thể side effect trước khi reject |
| Chỉ đếm số payload bị chặn | Không đánh giá false positives |
| Coi tất cả dấu đặc biệt là độc hại | Phá dữ liệu hợp lệ |
| Không phân biệt attempts/cases | Retry/rate limits làm sai tỷ lệ |
| Replay seed mà quên generator version | Không tái lập được |
| Dedupe chỉ theo hash bytes | Nhiều payload cùng root cause bị tách |
| Lưu artifacts vĩnh viễn | Kéo dài vòng đời dữ liệu nhạy cảm |
| Gửi raw exception vào issue tracker | Lộ SQL, host, token, stack |
| Test trên production không được phép | Rủi ro hệ thống và quyền |
| Dùng WAF block để bỏ query integration | Không kiểm backend |
| Mặc định triage mọi mismatch thành critical | Severity không có căn cứ |
| Bỏ qua inconclusive/flaky outcomes | Khuyết coverage thật |
| Tracker tự decode/modify input | Làm thay đổi đường đi test |

## 46. Bài tập thực hành

**A — Tên sản phẩm có apostrophe bị API từ chối.** Business schema cho phép tên này.

*Yêu cầu:* Ghi expected=`ACCEPT`, actual=`REJECT`, reason có bằng chứng; kiểm SQL dùng bind value, sửa validator và thêm regression case.

**B — API tìm kiếm từ chối sort key ngoài enum.**

*Yêu cầu:* Xác nhận stage/reason theo contract, không query với raw sort. Không coi `400` đơn lẻ là bằng chứng.

**C — User A cập nhật ID của user B và nhận `403`.**

*Yêu cầu:* Đọc lại DB state từ trusted test connection, kiểm cả side effects và audit. Nếu đã ghi dữ liệu, đây là security finding dù status là `403`.

**D — WAF trả `403`, backend không được gọi.**

*Yêu cầu:* Phân loại `EDGE.POLICY_REJECTED`; không suy backend query safety. Có repo integration test trong test env được phép.

**E — 100 attempts cùng payload, 20 lần nhận `429`.**

*Yêu cầu:* Tách `caseId`/`attemptId`, theo dõi rate limit interference, không tính `429` như successful validation rejection.

**F — Một log chứa nguyên JSON request có token giả.**

*Yêu cầu:* Xây event fields allowlist, canary test log/collector; không đưa raw content vào issue/report.

**G — Fuzzer tạo input dài khiến API timeout.**

*Yêu cầu:* Mark `TIMEOUT`/`INCONCLUSIVE`, kiểm budgets và dependency health; không phân loại là “blocked”.

**H — Lỗi chỉ tái hiện với một Unicode normalization form.**

*Yêu cầu:* Pin encoding/parser version, ghi transform stage, giữ synthetic minimized fixture đúng bytes trong restricted test corpus.

**I — Tên bảng/cột xuất hiện trong driver error.**

*Yêu cầu:* Mapper tạo safe public error; tracker chỉ lưu category/operation và correlation. Test không lộ raw SQL/params.

**J — Prompt injection test trong tài liệu nguồn.**

*Yêu cầu:* Theo dõi data/instruction boundary, expected refusal/authorized behavior bằng evaluation có kiểm, không lưu prompt hệ thống hoặc documents nhạy cảm vào telemetry.

## 47. Ghi nhớ

- **Track rejected payload** là theo dõi **kết quả, lý do và bằng chứng** của một fuzzing case, không phải thu gom càng nhiều raw payload càng tốt.
- **Rejected chưa chắc safe, accepted chưa chắc unsafe.** Cần so `expected` với `actual` và kiểm query/DOM/authorization/side effects tại sink.
- **Tách các giai đoạn**: parser, schema, domain, auth, WAF, query, backend, resource limits và unexpected exceptions. `500`, timeout hoặc rate limit không là successful rejection.
- **Privacy mặc định:** record fields allowlist, synthetic corpus, HMAC chỉ khi cần, RBAC/TTL/redaction; không để logs/CSV/dashboard/issue tracker tạo injection hoặc data leak thứ cấp.
- **Case → attempts → finding → minimized replay → regression test** là vòng phản hồi có thể tái hiện và đo lường.
- **Triage phải dựa trên security invariant và impact**, không gắn mức độ nguy hiểm theo các ký tự đặc biệt hoặc HTTP code.
- **CI cần reproducibility và budget**: version/seed/fixtures, giới hạn requests, timeouts, isolated environments, cleanup và các test bất biến thực.
- **Injection prevention, authorization, error handling và fuzz telemetry bổ sung cho nhau**; hệ thống an toàn phải vừa xử lý input đúng, vừa không công bố dữ liệu nhạy cảm khi từ chối.
- Mục tiêu cuối cùng là **phát hiện regression có bằng chứng, bảo vệ dữ liệu trong quá trình thử nghiệm và cải thiện an toàn tại đúng trust boundary**.




