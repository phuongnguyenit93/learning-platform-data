# Checklist library, policy owner, monitoring và audit

Kiểm soát input/output thường dựa vào nhiều thư viện và policy: HTTP/JSON/XML parser, schema validator, URL parser, canonicalizer, HTML sanitizer, output encoder, upload inspection, serializer và structured logger. Một thư viện tốt nhưng đã lỗi thời, cấu hình rộng hoặc được gọi sai context vẫn có thể tạo lỗ hổng. Một policy đúng nhưng không có owner, không được kiểm thử sau thay đổi hoặc không có telemetry cũng dễ bị suy giảm theo thời gian.

**Checklist library, policy owner, monitoring và audit** là cách quản lý các kiểm soát này như một phần có vòng đời của sản phẩm. Tổ chức cần biết đang dùng thư viện nào, policy nào áp dụng cho từng sink, ai chịu trách nhiệm phê duyệt, cách theo dõi hoạt động và bằng chứng nào chứng minh cấu hình đang được thực thi. Mục tiêu là giữ cho validation, canonicalization, sanitization và output encoding đúng ngữ cảnh từ lúc phát triển đến khi vận hành và nâng cấp.

Checklist không thay thế threat modeling, code review hay kiểm thử bảo mật. Nó giúp những quyết định đã được đưa ra có người sở hữu, có version, có tiêu chí chấp nhận và có khả năng kiểm tra lại.

## 1. Phạm vi kiểm soát cần quản lý

Trước tiên, lập danh mục những thành phần có thể diễn giải hoặc biến đổi dữ liệu không tin cậy. Danh mục nên bao gồm cả thư viện trực tiếp, dependency bắc cầu, middleware, gateway và dịch vụ bên ngoài.

| Nhóm | Ví dụ | Rủi ro cần quản lý |
|---|---|---|
| Protocol/request parser | HTTP server, reverse proxy, multipart parser | Parser differential, request smuggling, giới hạn header/body |
| Structured data parser | JSON, XML, YAML, CSV parser | Duplicate key, entity expansion, type confusion, resource exhaustion |
| Schema validator | JSON Schema, OpenAPI validator, DTO validator | Schema quá rộng, coercion ngầm, unknown field và nested object |
| Canonicalization/URL parser | URL API, path normalizer, Unicode normalization | Decode nhiều lần, host confusion, path traversal, kiểm tra trước/sau normalize không nhất quán |
| HTML sanitizer | DOM-based sanitizer, rich-text policy | XSS, namespace handling, policy quá rộng hoặc lỗi parser |
| Output encoder/template engine | HTML, attribute, JavaScript, CSS, URL context encoder | Encode sai context, raw HTML sink, template autoescape bị tắt |
| File/content inspection | MIME detector, image decoder, antivirus/content scanner | File polyglot, parser exploit, upload vượt giới hạn, nội dung active |
| Serializer/deserializer | JSON, Protobuf, Avro, XML binding | Native object deserialization, polymorphic type loading, schema mismatch |
| Logging/telemetry | Structured logger, redaction filter, CSP report collector | Log injection, secret leakage, report spam, metric cardinality |
| Egress/client library | HTTP client, URL fetcher, webhook dispatcher | SSRF, redirect policy, response parsing và output leakage |

Đừng chỉ lập danh sách package trong manifest. Một thư viện có thể được gọi trực tiếp ở nhiều nơi với cấu hình khác nhau; cần biết call site, context và policy thực tế.

## 2. Inventory thư viện và policy

Mỗi thư viện bảo mật quan trọng nên có một hồ sơ có thể tra cứu. Mục tiêu là trả lời được: thư viện nào được dùng, ở đâu, phiên bản nào, ai chịu trách nhiệm và khi có advisory thì xác định phạm vi ảnh hưởng nhanh ra sao.

### 2.1. Trường inventory tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| Library/package | Tên package chính xác và hệ sinh thái |
| Version | Phiên bản được pin hoặc phiên bản thực tế trong artifact |
| Dependency path | Direct hay transitive; package nào kéo vào |
| Purpose | Parse JSON, sanitize HTML, validate URL, encode output... |
| Call sites | Service, module, endpoint, worker hoặc frontend bundle sử dụng |
| Configuration | Policy ID, allowlist, parser options, resource limits |
| Maintainer/support | Upstream project, support status và kênh advisory |
| License | License và điều kiện phân phối/notice |
| Owner | Nhóm kỹ thuật và policy owner chịu trách nhiệm |
| Risk classification | Mức độ quan trọng, dữ liệu/context được xử lý |
| Last review | Ngày review gần nhất và ngày review tiếp theo |
| Evidence | SBOM, lockfile, test report, approval hoặc release record |

SBOM giúp nhận diện package và quan hệ dependency trong artifact; nó không chứng minh thư viện được cấu hình an toàn hoặc mọi call site đều dùng đúng. Kết hợp SBOM với source search, runtime inventory, build metadata và policy registry.

### 2.2. Ghi nhận cả dependency bắc cầu

Lỗ hổng có thể nằm trong parser hoặc utility được một thư viện khác kéo vào. Vì vậy, cần lưu dependency graph từ lockfile hoặc build artifact và biết phiên bản thực sự được deploy. Không chỉ kiểm tra `package.json`, `pom.xml` hay manifest khai báo trực tiếp; hãy kiểm tra dependency đã resolve và package đóng gói trong image/bundle.

Với frontend, kiểm tra dependency được bundle vào JavaScript và source map nếu có. Với container, kiểm tra package runtime trong image. Với serverless hoặc artifact được copy riêng, inventory phải phản ánh artifact thực tế, không chỉ workspace developer.

### 2.3. Không dùng tên thư viện như bằng chứng bảo mật

Một package có tên “sanitize”, “secure” hoặc “validator” không đảm bảo phù hợp với mọi context. HTML sanitizer không thay thế URL validation; JSON schema validator không thực hiện authorization; HTML encoder không encode an toàn JavaScript string hoặc CSS. Inventory phải ghi rõ mục đích và context được phép sử dụng.

## 3. Tiêu chí chọn và duy trì security library

Trước khi đưa thư viện vào hệ thống, đánh giá cả chất lượng kỹ thuật lẫn khả năng vận hành lâu dài.

### 3.1. Tiêu chí lựa chọn

- **Đúng bài toán:** thư viện xử lý đúng format và context cần bảo vệ; không dùng một bộ lọc tổng quát cho nhiều grammar khác nhau.
- **Được duy trì:** có release, issue handling, security advisory và quy trình vá lỗi rõ ràng.
- **Parser phù hợp:** tuân thủ grammar liên quan, có hành vi được tài liệu hóa với malformed input và edge cases.
- **Secure defaults:** không bật external entity, dynamic class loading, unsafe evaluation hoặc coercion rộng nếu không cần.
- **Resource limits:** hỗ trợ giới hạn byte, depth, element count, timeout hoặc streaming khi phù hợp.
- **Compatibility:** hỗ trợ runtime, browser, framework và phiên bản platform của sản phẩm.
- **Kiểm thử:** có test suite, regression cases, fuzzing hoặc bằng chứng kiểm thử phù hợp với mức rủi ro.
- **Supply chain:** có nguồn phát hành rõ, checksum/signature hoặc provenance nếu hệ sinh thái hỗ trợ; dependency graph có thể kiểm tra.
- **License và vận hành:** license phù hợp, tài liệu đủ, nhóm có khả năng nâng cấp và debug.

Không chọn thư viện chỉ vì benchmark nhanh hoặc phổ biến. Với HTML sanitizer, parser behavior và khả năng xử lý mutation XSS quan trọng hơn một microbenchmark đơn lẻ. Với XML parser, khả năng tắt DTD/external entity và giới hạn expansion là yêu cầu cần xác minh.

### 3.2. Các dấu hiệu cần đánh giá lại

- Upstream không còn phát hành hoặc không phản hồi security issue trong thời gian dài.
- Dependency có CVE/advisory ảnh hưởng đến version hoặc cách sử dụng hiện tại.
- Thư viện yêu cầu bật option nguy hiểm để đáp ứng use case.
- Không thể giới hạn tài nguyên hoặc parser có hành vi mơ hồ với input malformed.
- License thay đổi hoặc không còn phù hợp với phân phối sản phẩm.
- Không thể xác định package thực tế được deploy hoặc không tái tạo được build.
- Có API mới thay thế an toàn hơn và migration khả thi.

Không tự động loại bỏ mọi dependency có CVE mà không đánh giá khả năng khai thác và đường gọi; nhưng cũng không bỏ qua advisory chỉ vì chưa thấy exploit. Ghi nhận quyết định, phạm vi ảnh hưởng, biện pháp giảm thiểu và thời hạn xử lý.

## 4. Policy cần có owner và phạm vi rõ

Policy bảo mật không nên là một tập cấu hình không ai chịu trách nhiệm. Mỗi policy cần có owner chịu trách nhiệm về mục tiêu, thay đổi, kiểm thử và review định kỳ.

### 4.1. Vai trò gợi ý

| Vai trò | Trách nhiệm |
|---|---|
| Policy owner | Định nghĩa mục đích, phạm vi, allowlist, mức rủi ro và tiêu chí chấp nhận |
| Library maintainer/platform owner | Quản lý version, wrapper, cấu hình mặc định, upgrade và compatibility |
| Service owner | Tích hợp đúng API, bảo đảm mọi call site dùng policy đã phê duyệt |
| Security reviewer | Review threat model, ngoại lệ, thay đổi nhạy cảm và advisory ảnh hưởng cao |
| SRE/operations | Theo dõi metrics, alert, incident runbook và khả năng rollback |
| Product/data owner | Xác nhận nhu cầu nghiệp vụ, dữ liệu được phép xử lý và retention |
| Auditor/compliance | Kiểm tra evidence, approval, access log và thời hạn ngoại lệ |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng phải ghi rõ ai quyết định, ai thực thi và ai kiểm tra độc lập đối với thay đổi rủi ro cao.

### 4.2. Policy theo context, không theo tên field chung

Một policy cần mô tả chính xác dữ liệu nào được xử lý và ở đâu. Ví dụ:

- `comment-rich-text-v2`: HTML fragment cho nội dung bình luận; allowlist element/attribute và URL scheme cụ thể.
- `profile-url-v1`: URL dùng trong profile; scheme/host và redirect policy được xác định riêng.
- `api-create-profile-v3`: schema request cho thao tác tạo hồ sơ; field allowlist và unknown-field policy.
- `upload-image-v4`: file type, byte limit, dimension limit, decoder và nơi lưu.
- `audit-log-redaction-v2`: field được phép ghi, field phải redact và retention.

Không dùng một policy `sanitizeInput()` chung cho HTML, URL, SQL, shell và log. Mỗi parser/sink có grammar riêng. Policy cần có tên thể hiện context để reviewer biết nó bảo vệ điều gì.

### 4.3. Policy registry

Một registry có thể là cấu hình trong repository, service quản lý policy hoặc tài liệu có kiểm soát version. Dù chọn cách nào, mỗi policy nên có:

- Policy ID và version bất biến.
- Mục đích, input format và output context.
- Allowlist/denylist cùng quy tắc canonicalization.
- Library và version thực thi policy.
- Resource limits và failure behavior.
- Owner, reviewer và ngày phê duyệt.
- Test suite/corpus và kết quả gần nhất.
- Service/call site sử dụng.
- Ngày review, ngày hết hạn hoặc trigger review.
- Lịch sử thay đổi và ngoại lệ còn hiệu lực.

Ví dụ manifest minh họa:

```yaml
policyId: comment-rich-text
version: 2
context: html-fragment
purpose: Render nội dung bình luận có định dạng
implementation:
  library: dompurify
  version: "pinned-version-from-lockfile"
rules:
  allowedElements: [p, br, strong, em, ul, ol, li, blockquote, code, a]
  allowedAttributes: [href, title]
  allowedUrlSchemes: [https, mailto]
  allowStyle: false
limits:
  inputBytes: 65536
  outputBytes: 65536
ownership:
  policyOwner: content-platform
  serviceOwner: comments-api
review:
  approvedBy: security-review
  nextReview: "YYYY-MM-DD"
```

Đây là cấu trúc minh họa, không phải cấu hình dùng trực tiếp cho một thư viện cụ thể. Tên field và semantics phải được adapter kiểm tra; không giả định sanitizer tự hiểu mọi khóa trong manifest. Không ghi credential hoặc dữ liệu người dùng vào policy file.

## 5. Quy trình thay đổi policy

Thay đổi allowlist, parser option, URL scheme, upload limit hoặc output sink có thể làm thay đổi bề mặt tấn công. Hãy quản lý như một thay đổi bảo mật có review và regression test.

### 5.1. Trước khi thay đổi

1. Mô tả use case và lý do cần thay đổi.
2. Xác định input source, parser, canonicalization và output sink.
3. Xác định service, endpoint, tenant hoặc loại dữ liệu bị ảnh hưởng.
4. Đánh giá threat model và khả năng mở rộng quyền của input.
5. Xác định library/version và policy hiện tại.
6. Tạo test case cho input hợp lệ, malformed và adversarial.
7. Ghi owner, reviewer, rollout plan và rollback plan.

### 5.2. Khi review

- Kiểm tra thay đổi có nới allowlist hoặc tắt secure default không.
- Kiểm tra encode/sanitize đúng context và sink cuối.
- Kiểm tra unknown field, nested object và server-owned field nếu thay đổi schema.
- Kiểm tra URL parsing sau canonicalization, không dùng regex/substrings.
- Kiểm tra byte/depth/count/time limits và failure behavior.
- Kiểm tra dependency bắc cầu, license và advisory mới.
- Chạy regression corpus, unit/integration/browser test phù hợp.
- Xác minh telemetry đủ để phát hiện lỗi sau deploy.

### 5.3. Rollout và rollback

Với policy ảnh hưởng nội dung người dùng, có thể triển khai theo canary hoặc theo nhóm service. Theo dõi sanitizer removal rate, parser rejection, response error và user-visible regression. Nếu thay đổi tạo lỗi nghiêm trọng, rollback về policy version trước; không tắt toàn bộ sanitization/validation để khôi phục dịch vụ.

Nếu rollback policy làm nội dung cũ được render lại bằng quy tắc yếu hơn, đánh giá riêng rủi ro dữ liệu đã lưu. Có thể cần re-sanitize, invalidate cache hoặc chuyển sang safe text rendering trong thời gian xử lý.

## 6. Dependency lifecycle và supply-chain control

Security library cần được duy trì như dependency production, không chỉ cài một lần khi phát triển.

### 6.1. Pin và tái tạo build

- Dùng lockfile hoặc dependency management tương đương để ghi phiên bản resolve.
- Build trong môi trường có kiểm soát và tái tạo được.
- Không dùng version range không giới hạn cho dependency nhạy cảm trong release production.
- Lưu artifact metadata và SBOM gắn với release/build ID.
- Xác minh package đến từ registry/nguồn tin cậy; giới hạn quyền publish package nội bộ.
- Review script cài đặt và lifecycle hook nếu package có thể thực thi trong build.

Pin version không có nghĩa giữ mãi version cũ. Cần lịch update và quy trình vá khẩn cấp. Một lockfile cũ có thể giữ lại parser dễ bị khai thác.

### 6.2. Vulnerability monitoring

Quét dependency ở nhiều thời điểm:

- Pull request hoặc merge để phát hiện dependency mới và advisory đã biết.
- Build/release để kiểm tra artifact thực tế.
- Định kỳ sau deploy vì advisory có thể được công bố sau khi release.
- Khi có security advisory khẩn cấp hoặc phát hiện package bị compromise.

Đánh giá advisory theo version bị ảnh hưởng, component được deploy, call site, input exposure và khả năng khai thác. Ghi quyết định nâng cấp, workaround, mitigation hoặc chấp nhận rủi ro có thời hạn.

### 6.3. Nâng cấp parser/sanitizer cần regression

Parser version mới có thể thay đổi error recovery, canonicalization hoặc serialization. Sau nâng cấp:

- Chạy corpus malformed và adversarial đã lưu.
- So sánh output/DOM hoặc parse tree trước và sau.
- Kiểm tra duplicate key, namespace, URL scheme và malformed encoding.
- Chạy browser test cho sanitizer và output sink.
- Kiểm tra performance/resource limits với input lớn trong giới hạn lab.
- Kiểm tra backward compatibility và dữ liệu đã lưu.

Không tự động kết luận version mới an toàn hơn chỉ vì số version cao hơn. Đọc release note/advisory và xác minh cấu hình thực tế.

## 7. Kiểm soát tích hợp ở application

Thư viện chỉ có hiệu quả nếu được gọi đúng chỗ. Hãy dùng wrapper hoặc service API tập trung để tránh mỗi controller tự tạo cấu hình khác nhau.

### 7.1. Wrapper có mục đích rõ

Ví dụ API nội bộ:

```ts
sanitizeCommentHtml(untrustedHtml)
validateProfileUrl(rawUrl)
parseCreateProfileRequest(rawBody)
encodeHtmlText(value)
redactAuditFields(event)
```

Các hàm này thể hiện context và policy cụ thể. Tránh API tổng quát như `sanitize(value, mode)` nếu `mode` có thể bị chọn tùy ý hoặc không rõ output sink. Wrapper phải gọi thư viện được duy trì, có test và không cho caller tắt kiểm soát bằng một flag tùy tiện.

### 7.2. Không tạo bypass ngoài policy

Rà soát các đường như:

- `innerHTML`, `dangerouslySetInnerHTML`, template raw/safe.
- SQL string concatenation hoặc shell command construction.
- `new URL()`/redirect/fetch tới URL do user gửi.
- Deserialize native object hoặc polymorphic class từ payload.
- File upload lưu trực tiếp vào public web root.
- Logger ghi raw exception/body/header.

Tìm kiếm source code có thể phát hiện call site, nhưng cần review ngữ nghĩa vì tên hàm không nói hết data flow. Static analysis/SAST có thể hỗ trợ tìm sink và source; kết quả cần được xác minh theo context.

### 7.3. Failure behavior phải fail closed ở ranh giới quan trọng

Nếu sanitizer/parser/schema validator lỗi hoặc timeout, không âm thầm trả raw input cho renderer. Nếu URL policy không parse được, từ chối URL. Nếu file inspection không hoàn tất, giữ file ở quarantine hoặc từ chối theo workflow. Nếu logger redaction lỗi, không ghi payload nhạy cảm theo fallback. Mỗi failure mode cần được tài liệu hóa và có status/telemetry phù hợp.

Không áp dụng “fail closed” một cách mù quáng cho mọi chức năng phụ. Ví dụ, telemetry backend tạm unavailable có thể cần buffer có giới hạn hoặc drop theo policy; nhưng không được bỏ validation để hệ thống tiếp tục xử lý input nguy hiểm.

## 8. Monitoring cho library và policy

Theo dõi cả sức khỏe kỹ thuật lẫn hiệu quả của policy. Một thư viện có thể vẫn chạy nhưng policy bị nới rộng, call site mới bỏ qua wrapper hoặc lỗi parser tăng sau deploy.

### 8.1. Metrics nên có

| Metric/event | Ý nghĩa | Dimension có giới hạn |
|---|---|---|
| `input_validation_rejected_total` | Request bị schema/validation từ chối | Service, route, schema version, error category |
| `parser_errors_total` | Parser từ chối input | Parser type, error code, component |
| `sanitizer_filtered_total` | Sanitizer loại element/attribute/URL | Policy ID/version, category, service |
| `unsafe_sink_attempt_total` | Attempt đi vào sink không trusted hoặc Trusted Types violation | Component, sink category, release |
| `upload_inspection_rejected_total` | File bị từ chối/quarantine | File category, reason, service |
| `dependency_version_info` | Version thư viện thực tế | Service, package, version (tập hữu hạn theo release) |
| `policy_change_total` | Policy được thay đổi/triển khai | Policy ID, version, change type |
| `redaction_failure_total` | Redaction/serialization không đạt yêu cầu | Logger, service, error category |

Không đưa request ID, raw URL, username, email, filename hoặc payload vào metric label. Dùng event/log có access control cho chi tiết cần điều tra; metric label phải có tập giá trị giới hạn.

### 8.2. Baseline và alert

Đặt baseline theo service, route, client version và release. Ví dụ alert cần xem xét:

- Parser error tăng đột biến sau nâng cấp gateway hoặc parser.
- Sanitizer bắt đầu loại bỏ nhiều URL/attribute hơn sau thay đổi policy.
- Trusted Types violation xuất hiện ở component mới.
- Upload quarantine tăng bất thường theo loại file hoặc endpoint.
- Một service deploy library version ngoài danh mục đã phê duyệt.
- Policy thay đổi nhưng không có approval/audit record.
- Redaction hoặc structured logging lỗi khiến event bị drop hoặc có nguy cơ ghi raw data.

Ngưỡng phải dựa trên traffic và mức độ rủi ro. Một tỷ lệ sanitizer filtering cao có thể phản ánh người dùng tạo nội dung không hợp lệ, một editor mới hoặc một đợt probing; cần kết hợp route, source class, release và kết quả xử lý.

### 8.3. Health check và drift detection

Định kỳ so sánh runtime/configuration thực tế với policy registry:

- Library version đang chạy có khớp artifact/SBOM không?
- Policy ID/version tại service có nằm trong danh mục được phê duyệt không?
- Có call site nào dùng API raw thay vì wrapper không?
- Có response header/security config nào bị thiếu sau deploy không?
- Source map, debug file hoặc artifact nội bộ có bị đưa vào public deploy không?
- Có exception đã hết hạn nhưng vẫn còn hiệu lực không?

Drift detection cần tạo finding có owner, severity và thời hạn xử lý. Không chỉ gửi email tổng hợp rồi để không ai nhận trách nhiệm.

## 9. Audit trail và bằng chứng

Audit giúp trả lời ai đã thay đổi policy/library, thay đổi gì, vì sao, ai phê duyệt và release nào mang thay đổi đó tới production.

### 9.1. Sự kiện cần audit

- Thêm, xóa hoặc nâng cấp security library.
- Thay đổi allowlist, parser option, schema, sanitizer hoặc output encoding policy.
- Thay đổi CORS/CSP/referrer/header policy có ảnh hưởng tới browser boundary.
- Thay đổi upload limit, content inspection hoặc quarantine workflow.
- Tắt security control, tạo exception hoặc chuyển sang compatibility mode.
- Thay đổi quyền truy cập policy registry, artifact store, logs hoặc source maps.
- Xử lý security advisory, risk acceptance, incident và remediation.
- Chạy job re-sanitize hoặc migration dữ liệu đã lưu.

### 9.2. Nội dung audit record

Một record thay đổi nên có:

| Field | Mục đích |
|---|---|
| Actor | Người/service thực hiện thay đổi, từ identity đã xác thực |
| Action | Create/update/approve/revoke/exception/upgrade |
| Target | Policy ID, package, service hoặc environment |
| Before/after version | Xác định chính xác cấu hình cũ và mới |
| Reason/change ticket | Mục đích và liên kết tới review/issue |
| Approver | Người phê duyệt theo quy trình |
| Timestamp | Thời điểm UTC và nguồn thời gian tin cậy |
| Release/build ID | Artifact chứa thay đổi |
| Test evidence | Kết quả regression/security tests và compatibility checks |
| Exception/expiry | Phạm vi ngoại lệ, risk owner và ngày hết hạn nếu có |

Không ghi secret, raw input hoặc nội dung file vào audit record. Nếu cần chứng minh integrity, dùng storage có access control, append-only/WORM hoặc cơ chế tamper-evident phù hợp; đồng thời kiểm soát quyền xóa, retention và truy cập.

### 9.3. Tách audit khỏi debug log

Debug log có thể có volume lớn, retention ngắn và chứa diagnostic detail đã lọc. Audit record cần semantics ổn định, quyền ghi/đọc riêng và không bị mất khi log pipeline thông thường bị drop. Không dùng một file text chung cho cả hai mục đích.

Audit trail cũng không phải nơi lưu toàn bộ payload để “phòng khi cần”. Chỉ lưu metadata cần thiết cho accountability và điều tra; payload nhạy cảm cần quy trình evidence riêng, có phê duyệt và thời hạn.

## 10. Quản lý exception và risk acceptance

Có trường hợp legacy integration chưa thể nâng cấp parser hoặc cần giữ một format cũ. Ngoại lệ phải được kiểm soát để không trở thành bypass vĩnh viễn.

Mỗi exception cần:

- Mô tả control không thể đáp ứng và lý do nghiệp vụ.
- Phạm vi cụ thể: service, endpoint, data type, environment và traffic source.
- Threat/risk assessment và biện pháp bù trừ.
- Risk owner có thẩm quyền chấp nhận.
- Security reviewer và approval timestamp.
- Ngày hết hạn, milestone khắc phục và người chịu trách nhiệm.
- Monitoring riêng để phát hiện phạm vi sử dụng vượt giới hạn.
- Điều kiện thu hồi sớm nếu xuất hiện exploit/advisory hoặc thay đổi threat model.

Không cho phép exception vô thời hạn hoặc áp dụng wildcard cho toàn hệ thống nếu chỉ một endpoint legacy cần. Khi hết hạn, hệ thống phải cảnh báo và chuyển về trạng thái an toàn theo quy trình đã thống nhất.

## 11. Quy trình xử lý advisory hoặc incident của thư viện

Khi có CVE, security advisory hoặc dấu hiệu thư viện bị compromise:

1. Xác định package/version qua SBOM, lockfile và artifact đang chạy.
2. Tìm tất cả service, image, bundle, function và call site bị ảnh hưởng.
3. Đọc advisory để hiểu điều kiện khai thác, input source, parser mode và phiên bản bị ảnh hưởng.
4. Xác định dữ liệu không tin cậy có thể tới component đó hay không.
5. Đánh giá mức độ phơi nhiễm và biện pháp tạm thời như tắt feature, siết parser option, giới hạn input hoặc cô lập endpoint.
6. Nâng cấp lên bản đã vá hoặc thay thư viện qua quy trình build/review.
7. Chạy regression corpus, integration/browser test và kiểm tra performance.
8. Triển khai canary, theo dõi parser errors, response errors, sanitizer events và resource usage.
9. Cập nhật inventory, SBOM, policy registry và audit record.
10. Nếu có khả năng disclosure/compromise, rotate secret, thu hồi credential và xử lý dữ liệu theo incident plan.

Không chỉ nâng version mà bỏ qua kiểm tra configuration migration. Một bản mới có thể đổi default hoặc API; policy cần được xác minh lại sau upgrade.

## 12. Review định kỳ và bằng chứng audit

Lịch review phụ thuộc mức rủi ro, tốc độ thay đổi và mức độ exposed của component. Một lịch mẫu:

| Chu kỳ gợi ý | Hoạt động |
|---|---|
| Mỗi pull request | Review dependency diff, policy change, schema và security tests |
| Mỗi build/release | Generate SBOM, scan advisory, verify artifact và policy version |
| Hàng tuần hoặc theo advisory feed | Triage vulnerability mới và package bị ảnh hưởng |
| Hàng tháng | Review exception sắp hết hạn, drift và alert health |
| Hàng quý | Owner xác nhận inventory, policy scope, library support và access rights |
| Sau incident/major upgrade | Review lại threat model, regression corpus, runbook và policy owner |

Đây là lịch tham khảo. Hệ thống có rủi ro cao hoặc xử lý input công khai có thể cần chu kỳ ngắn hơn. Audit nên kiểm tra evidence thực tế từ release và runtime, không chỉ xác nhận tài liệu đã được điền.

## 13. Checklist triển khai theo giai đoạn

### 13.1. Trước khi phát triển

- [ ] Đã xác định input sources, parsers, transformations và output sinks.
- [ ] Đã chọn library theo đúng grammar/context và có upstream support.
- [ ] Đã kiểm tra license, dependency graph, advisory và nguồn phát hành.
- [ ] Đã xác định policy owner, service owner và security reviewer.
- [ ] Đã có policy ID/version, allowlist, resource limits và failure behavior.
- [ ] Đã phân biệt validation, canonicalization, sanitization, encoding và authorization.

### 13.2. Trong quá trình phát triển

- [ ] Code gọi wrapper/API có context rõ thay vì helper tổng quát không xác định sink.
- [ ] Request DTO/schema không bind trực tiếp vào entity hoặc server-owned fields.
- [ ] Parser không bật external entity, dynamic class loading hoặc unsafe deserialization không cần thiết.
- [ ] HTML sanitizer dùng parser-based allowlist; URL có policy riêng.
- [ ] Output encoding đúng context; raw HTML sink được giới hạn và review.
- [ ] File upload có byte/type/content inspection, quarantine và storage policy.
- [ ] Log/telemetry redaction được áp dụng trước khi ghi hoặc forward.
- [ ] Có test malformed input, boundary, regression và integration/browser phù hợp.

### 13.3. Trước release

- [ ] Lockfile, SBOM và artifact version đã được tạo và lưu.
- [ ] Dependency scan không còn finding chưa xử lý hoặc có risk acceptance còn hạn.
- [ ] Policy registry khớp version/configuration trong artifact.
- [ ] Review approval và audit metadata đầy đủ.
- [ ] Regression test cho parser/sanitizer/encoder pass.
- [ ] Monitoring, dashboard, alert và runbook đã được xác minh.
- [ ] Canary/rollback plan có owner và tiêu chí dừng.
- [ ] Public artifact không chứa source map/debug file/secret ngoài ý muốn.

### 13.4. Sau release và trong vận hành

- [ ] Theo dõi parser rejection, response error, sanitizer filtering và unsafe sink signals.
- [ ] Theo dõi dependency advisory và runtime version drift.
- [ ] Review exception, owner và expiry theo lịch.
- [ ] Audit policy change, library upgrade, access và incident response.
- [ ] Kiểm tra retention/redaction và quyền truy cập telemetry.
- [ ] Chạy regression sau parser/library upgrade hoặc policy change.
- [ ] Cập nhật inventory/SBOM/policy registry khi service hoặc call site thay đổi.

## 14. Các lỗi quản trị thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu danh sách package | Không biết call site, config hoặc owner | Inventory gắn library, policy, service và runtime |
| Dùng một sanitizer cho mọi context | Encode/sanitize sai grammar hoặc sink | Policy riêng theo HTML, URL, JSON, shell, log và file |
| Không có policy owner | Thay đổi allowlist không ai chịu trách nhiệm | Gán owner, reviewer và lịch review |
| Dùng version range rộng hoặc không có lockfile | Build khác nhau, khó xác định artifact bị ảnh hưởng | Pin/lock, SBOM và reproducible build |
| Bỏ qua dependency bắc cầu | CVE trong parser phụ không được phát hiện | Quét dependency graph và artifact thực tế |
| Upgrade không chạy regression | Parser behavior thay đổi, tạo bypass hoặc lỗi tương thích | Corpus và integration test sau upgrade |
| Exception không hết hạn | Bypass tạm thời trở thành vĩnh viễn | Approval, compensating control, expiry và alert |
| Chỉ có debug log | Thiếu bằng chứng ai thay đổi policy | Audit trail độc lập và tamper-evident |
| Log raw input để điều tra | Telemetry trở thành nơi rò rỉ dữ liệu | Category/error code, redaction và evidence workflow |
| Không theo dõi runtime drift | Production chạy config/version ngoài review | Drift detection và release attestation |
| Coi SBOM là chứng nhận an toàn | Không chứng minh cấu hình/call site đúng | Kết hợp SBOM, source review, tests và runtime monitoring |

## 15. Checklist audit cho reviewer

Reviewer hoặc auditor có thể chọn mẫu service/policy và xác minh:

1. Inventory khớp dependency thực tế trong artifact và runtime.
2. Mỗi parser/sanitizer/encoder quan trọng có purpose và context được tài liệu hóa.
3. Policy có owner, version, approval và ngày review.
4. Call site dùng wrapper/policy được phê duyệt; không có bypass ngoài danh mục.
5. Dependency advisory được triage và có bằng chứng xử lý hoặc exception còn hạn.
6. Regression test bao phủ malformed input, boundary và browser/parser behavior liên quan.
7. Metrics/alerts có owner, baseline, runbook và không chứa dữ liệu nhạy cảm.
8. Audit trail ghi được actor, action, before/after, approval và release.
9. Exception có phạm vi, risk owner, compensating controls và expiry.
10. Incident library/policy có quy trình xác định affected artifacts, vá, rollback và rotate secret khi cần.

Kết quả audit nên ghi finding, mức độ, evidence, owner và due date. Nếu không thể xác minh một control, đánh dấu là chưa có bằng chứng thay vì mặc định pass.

## 16. Kết luận vận hành

Library, policy, owner, monitoring và audit tạo thành một vòng đời liên tục. Inventory cho biết thành phần nào đang xử lý dữ liệu; policy registry nói rõ cách xử lý theo context; owner chịu trách nhiệm cho thay đổi; dependency lifecycle giữ thư viện được vá; monitoring phát hiện drift và tín hiệu bất thường; audit cung cấp bằng chứng về quyết định và thực thi.

Đừng xem một package đã cài, một checklist đã ký hoặc một dashboard đang xanh là bằng chứng duy nhất rằng input/output security đang an toàn. Hãy xác minh artifact và call site thực tế, giữ policy nhỏ và có version, kiểm thử sau mỗi thay đổi, giới hạn telemetry và yêu cầu mỗi ngoại lệ có owner cùng ngày hết hạn. Cách làm này giúp các kiểm soát dữ liệu không tin cậy tiếp tục đúng trong suốt vòng đời phát triển và vận hành.
