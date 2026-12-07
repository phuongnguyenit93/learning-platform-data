# Loại bỏ dữ liệu nhạy cảm khỏi bằng chứng và tệp báo cáo

Một kết quả kiểm thử bảo mật có thể chính xác về mặt kỹ thuật nhưng **báo cáo của công cụ bảo mật lại trở thành nguồn rò rỉ**. Ví dụ, OWASP ZAP lưu request có session cookie; một báo cáo HAR giữ toàn bộ header `Authorization`; Semgrep phát hiện API key bị hardcode rồi PR comment tự động sao chép cả giá trị key; CodeQL SARIF đính kèm code snippet có mật khẩu; hoặc ảnh chụp màn hình lỗi XSS vô tình chứa thông tin khách hàng. Đưa các tệp đó vào CI artifacts, ticket, email hay kho chia sẻ có thể mở rộng phạm vi tiếp xúc dữ liệu nhạy cảm.

Bài thuộc chương **Đọc kết quả** của module **DEVSECOPS_SAST_DAST**, gắn với mục tiêu phân biệt SAST/DAST, kiểm chứng finding và tích hợp các phép kiểm tra vào CI/CD. Trọng tâm là **tối thiểu hóa dữ liệu trong bằng chứng và tệp báo cáo**, mà vẫn giữ đủ thông tin để xác minh phát hiện, khắc phục lỗi và đánh giá cảnh báo sai.

**Sau bài này, bạn có thể:**

- Nhận diện bí mật và dữ liệu cá nhân trong HTTP exchanges, code snippets, SARIF, JSON, HTML/PDF, ảnh, video và CI logs.
- Phân biệt **không thu thập**, **loại bỏ**, **redaction**, **masking**, **pseudonymization** và **mã hóa lưu trữ**.
- Thiết kế mô hình **bằng chứng gốc hạn chế quyền** và **báo cáo dẫn xuất đã được làm sạch** theo nhu cầu người nhận.
- Xây dựng quy trình xử lý **allowlist, fail closed** và kiểm thử bằng canary giả trước khi phát hành báo cáo.
- Đọc những trường có rủi ro riêng trong đầu ra của **Semgrep, CodeQL/SARIF, ZAP/HAR**.
- Giữ độ tin cậy của kết luận SAST/DAST sau khi loại nội dung nhạy cảm, quản lý trạng thái `NEEDS_VERIFICATION`, `FALSE_POSITIVE` và `FIXED`.
- Thiết kế cổng xuất bản trong CI/CD và xử lý sự cố nếu báo cáo đã lộ dữ liệu thật.

> **Nguyên tắc thực hành:** Chỉ dùng báo cáo và tài khoản thử nghiệm được cấp phép. Ví dụ chứa các giá trị giả như `TEST_ONLY_EVIDENCE_CANARY_001`, không phải secret thực. Không sao chép token, cookie, khóa hoặc PII của hệ thống thật vào ticket, tài liệu học, prompt hoặc công cụ trực tuyến để “kiểm tra khả năng che”. Khi nghi ngờ credential thực đã bị chia sẻ, phải xử lý như một sự cố, không chỉ sửa hình thức báo cáo.

## 1. Bằng chứng vừa cần thiết vừa có thể nguy hiểm

Một finding chất lượng phải thể hiện **điều gì đã xảy ra, tại đâu, trong điều kiện nào và vì sao trái với chính sách bảo mật**. Nó không nhất thiết phải kèm toàn bộ bản ghi HTTP hoặc mọi dòng mã liên quan.

| Công cụ hoặc nguồn | Dữ liệu phục vụ triage | Dữ liệu không nên đưa vào report phổ biến |
|---|---|---|
| Semgrep | Rule ID, vị trí code, loại lỗi, commit, source/sink class | Literal secret, toàn bộ code block, message có dữ liệu từ source |
| CodeQL | Query ID, CWE, dataflow source → sink, build/version | Full snippets, biến có giá trị secret, đường dẫn nhạy cảm |
| ZAP | Alert/risk/confidence, method, route, status, điều kiện xác minh | HTTP History, bearer/cookie, request/response body, session database |
| HAR/browser trace | Trình tự operation, response status, content type | URL chứa token, headers, cookies, postData, response content |
| CI/test | Test ID, artifact digest, kết quả, environment | Secrets của runner, command arguments, debug dumps, assertion lộ dữ liệu |
| Screenshot/video | Vị trí hiển thị, DOM state, màn hình có lỗi | Email/địa chỉ thật, DevTools token, thông báo chứa thông tin riêng |
| HTML/PDF report | Finding summary, impact, owner, khuyến nghị | JSON nhúng, metadata, text layer, attachment có dữ liệu gốc |

**Ví dụ:** Để chứng minh lỗi BOLA, một nhóm có thể cần biết `buyer-B` truy cập object fixture của `buyer-A` và nhận response `200`, trong khi expected là DENY. Report không cần in nội dung đơn hàng, email của A hoặc token của B. Chi tiết thô chỉ nên được xem trong **kho chứng cứ hạn chế quyền** nếu có lý do chính đáng.

### Ba câu hỏi trước khi thu thập

1. **Mục đích chứng minh là gì?** Xác nhận SQL injection, cookie flag, lỗi quyền, code path hay regression?
2. **Ai cần đọc?** Developer trực tiếp, nhóm triage, vận hành, auditor, người quản lý hay đối tác bên ngoài?
3. **Dữ liệu cần tồn tại bao lâu?** Trong test run, đến lúc xác minh sửa, hay theo quy trình giữ chứng cứ được phê duyệt?

Nếu không có nhu cầu rõ, **đừng thu thập**. Thu thập ít ngay từ đầu an toàn hơn việc ghi toàn bộ rồi cố che sau.

## 2. Phân loại dữ liệu nhạy cảm trong bằng chứng

| Nhóm dữ liệu | Ví dụ | Nguy cơ | Cách xử lý mặc định |
|---|---|---|---|
| Credential | Mật khẩu, access/refresh token, API key, session cookie, private/signing key | Chiếm tài khoản/phiên hoặc giả mạo dịch vụ | **Không đưa giá trị vào report chia sẻ** |
| Token một lần / URL có chữ ký | Reset link, invitation, signed download URL, OAuth code | Lạm dụng quyền trong thời gian còn hiệu lực | Loại raw value; đánh giá thu hồi nếu đã lộ |
| PII | Họ tên, email, điện thoại, địa chỉ, tài khoản định danh | Vi phạm riêng tư, suy luận danh tính | Dùng fixture giả, bỏ hoặc pseudonymize có kiểm soát |
| Dữ liệu nghiệp vụ | Đơn hàng, số dư, hồ sơ, hợp đồng | Lộ tài sản thông tin | Chỉ giữ loại dữ liệu và kết quả kiểm chứng |
| Thông tin hạ tầng | IP nội bộ, DNS, bucket, filesystem path, connection string | Lộ topology, có thể chứa secret | Giới hạn theo nhóm nhận |
| Mã nguồn | Snippet nội bộ, giá trị config, data-flow trace | Lộ IP, bí mật hoặc thiết kế | Tham chiếu code/dòng đã review; hạn chế raw snippets |
| Metadata bảo mật | CWE, rule/query ID, category, severity, trạng thái | Thường cần cho báo cáo | Giữ theo chính sách người nhận |
| Evidence reference | ID tham chiếu tới kho chứng cứ | Có thể cho biết vị trí dữ liệu | ID không phải capability/link cấp quyền |

**Không dựa hoàn toàn vào tên field.** Credential có thể nằm trong custom header `X-Internal-Credential`, cookie tự đặt tên, query `ticket`, `sig`, một JWT hoặc chuỗi opaque không có từ khóa `password`. PII có thể nằm ngay trong URL path hoặc tên file.

**Base64, URL encoding và HTML escaping không làm bí mật biến mất.** Một response body Base64 trong HAR vẫn chứa dữ liệu; một PDF nhìn đã che có thể còn text layer.

### Dữ liệu “chỉ là metadata” cũng có thể nhạy cảm

Các trường như `tenantId`, `customerReference`, `Host`, `Referer`, `User-Agent`, source file path và timestamp có thể tạo khả năng liên kết đến một cá nhân, môi trường hoặc dự án mật. Phân loại theo **nội dung và ngữ cảnh**, không chỉ theo đuôi file hoặc tên trường.

## 3. Phân chia nguồn chứng cứ và kênh chia sẻ

Một quy trình tốt tách **bằng chứng gốc (raw evidence)** khỏi **báo cáo dẫn xuất (sanitized report)**. Không nên sử dụng một tệp raw HAR vừa để điều tra kỹ thuật, vừa để đăng lên ticket mà mọi thành viên dự án có thể tải xuống.

```mermaid
flowchart TD
    A["Scanner / API tests / browser trace"] --> B{"Cần giữ raw evidence?"}
    B -->|Không| C["Chỉ trích metadata cần thiết"]
    B -->|Có phê duyệt| D["Restricted evidence store"]
    D --> E["Transform bằng allowlist + policy version"]
    C --> E
    E --> F["Schema validation + canary + secret checks"]
    F --> G{"Publication gate?"}
    G -->|Fail / unknown| H["Quarantine và manual review"]
    G -->|Pass| I["Report dẫn xuất"]
    I --> J["Ticket / dashboard / báo cáo đối tác"]
    D -. "Chỉ người được cấp quyền" .-> K["Nhóm điều tra"]
```

### Vùng A — Restricted evidence

Chỉ giữ raw request, response, code snippet hoặc trace khi **cần thực sự** và được cho phép. Nếu phải giữ:

- Dùng staging và tài khoản test ít quyền ngay từ nguồn.
- Mã hóa storage, phân quyền theo vai trò/nhóm, audit access và thời hạn lưu.
- Hạn chế người có thể tải xuống và chia sẻ tiếp.
- Không đưa raw credentials vào filename, object tags, link truy cập hoặc logs.
- Tạo reference để nhân viên có quyền tra cứu, **không** dùng signed URL làm evidence ID trong report công khai.
- Có khả năng xóa theo retention, bảo toàn khi có yêu cầu điều tra riêng và tránh tạo nhiều bản sao.
- Nếu evidence chứa credential thực đã phát tán ngoài phạm vi, **thu hồi/luân chuyển** chứ không chỉ siết quyền đọc.

Giữ raw evidence không phải mặc định. Nếu một test canary và route/status metadata đủ chứng minh vấn đề, bỏ raw traffic thường tốt hơn.

### Vùng B — Report dẫn xuất

Chỉ giữ dữ liệu cần cho người nhận:

```json
{
  "finding_id": "SEC-017",
  "tool": "SAST_OR_DAST",
  "category": "broken-object-authorization",
  "method": "GET",
  "route_template": "/api/orders/{id}",
  "expected": "DENY for cross-owner access",
  "observed": "200 with unauthorized test-only field set",
  "environment": "staging",
  "artifact_ref": "approved-build-digest",
  "state": "NEEDS_VERIFICATION",
  "owner": "orders-team",
  "restricted_evidence_ref": "EV-RESTRICTED-017"
}
```

Ví dụ không đại diện cho một finding thực đã xác minh. Trường `restricted_evidence_ref` không được tự cấp quyền truy cập; người xem phải được cấp quyền độc lập ở kho A.

## 4. Các nguyên tắc làm sạch đúng

### 4.1. Data minimization trước redaction

Điều chỉnh scanner/test framework để **không ghi** request headers/body nếu không cần. Giảm verbose HTTP logging, tắt xuất trace/screenshot ngoài mục đích và dùng tài khoản test thay credential production. Sau đó mới áp dụng redaction ở bước xuất báo cáo.

Một sanitizer chạy **sau khi job đã in raw token lên stdout** không thể xóa token đó khỏi CI logs. Vì vậy cần bảo vệ cả **đường ghi dữ liệu trước khi có file báo cáo**.

### 4.2. Allowlist hơn passthrough + regex

Với một báo cáo công khai, chọn `finding_id`, `rule_id`, `route_template`, `severity` và `status`. Không copy tất cả JSON rồi xóa vài key có tên `password` hoặc `token`; những trường `extra`, `data`, `body` hoặc `properties` có thể chứa dữ liệu không lường trước.

### 4.3. Fail closed khi chưa hiểu

```text
if input_schema_unknown:
    mark REPORT_UNVERIFIED
    quarantine
    block publication
else:
    derive with approved allowlist
    validate output schema
    scan for canary and sensitive patterns
    if validation fails:
        mark SANITIZATION_FAILED
        block publication
    else:
        request approval / publish by policy
```

Không cho phép **fallback upload raw result** khi sanitizer lỗi hoặc chậm. Không coi report rỗng vì parse hỏng là “0 lỗ hổng”.

### 4.4. Không đổi ý nghĩa finding

Sanitize không được biến một finding `NEEDS_VERIFICATION` thành `CONFIRMED`, hoặc xóa bằng chứng quan trọng rồi vẫn giữ kết luận chắc chắn. Khi người đọc cần nhiều dữ liệu hơn để xác nhận, cấp quyền xem restricted evidence hoặc làm lại test với fixture giả; **không tái đưa secret vào report**.

### 4.5. Áp dụng trước mọi kênh phân phối

- CI artifact upload và PR comment.
- Issue/ticket/chat/email tự động.
- Dashboard, SIEM hoặc shared log store.
- HTML/PDF export, CSV, screenshot và video.
- Hệ thống phân tích ngoài và AI tools có thể nhận input báo cáo.

Việc phân phối tự động phải phụ thuộc **publication gate đã đạt**, không chỉ scanner exit code bằng 0.

## 5. Phân biệt các biện pháp loại bỏ và bảo vệ

| Biện pháp | Công dụng | Không được suy diễn |
|---|---|---|
| Omit / không thu thập | Không tạo bản sao credential | Có đủ bằng chứng cho mọi finding |
| Allowlists | Chỉ giữ trường cho phép | Mọi giá trị nằm trong field được phép đều vô hại |
| Redaction theo schema | Loại value ở vị trí đã biết | Che được token lạ, encoded hoặc nằm trong ảnh |
| UI masking | Không hiển thị raw value trên màn hình | File/source vẫn không chứa raw data |
| Pseudonymization | Thay người thật thành `actor-A` | Bảng ánh xạ không cần bảo vệ |
| HMAC có khóa được quản lý | Tạo fingerprint tương quan khi thật sự cần | Có thể xuất khóa hoặc dùng cùng fingerprint khắp hệ thống |
| Unsalted hash | Có ứng dụng cụ thể theo threat model | Biến password/email entropy thấp thành dữ liệu public |
| Encryption at rest | Bảo vệ một số tình huống mất storage | Người có quyền đọc không thấy secret |
| RBAC và audit | Hạn chế truy cập và ghi lịch sử xem | Không có nguy cơ tải xuống/chia sẻ tiếp |
| Retention | Giảm thời gian bản sao tồn tại | Thu hồi được credential đã bị sao chép |

**Hash trực tiếp token hoặc email không phải một kiểu redaction an toàn mặc định.** Token entropy thấp có thể bị dò; cùng một hash có thể liên kết user qua báo cáo. Nếu không cần tương quan, đừng xuất fingerprint.

**Blur/CSS che không phải xóa dữ liệu.** Một chuỗi không còn thấy trong UI vẫn có thể nằm trong HTML source, JSON embedded state, text layer của PDF hoặc raw screenshot.

## 6. Sanitization URL: query không phải chỗ chứa bí mật duy nhất

Một URL có thể chứa secret ở authority, path, query, signed redirect hoặc fragment được browser trace lưu:

```text
https://user:TEST_ONLY_PASS@api.staging.example.test/api/orders/ord-test-101
        ^^^^^^^^^^^^^^^^^^^    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        authority credentials   path có thể chứa ID/PII

?access_token=TEST_ONLY_TOKEN&email=test@example.invalid
 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
 query chứa token hoặc PII

#fragment_with_test_only_state
 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
 fragment có thể bị JS/trace ghi lại
```

**Bỏ mỗi query string là chưa đủ**: token reset/signed URL có thể nằm trong path; credentials có thể nằm trong authority; một URL không rõ route có thể chứa tên khách hàng hoặc khóa tùy cấu trúc.

### Dùng route template đáng tin

| Raw URL nằm trong vùng evidence | Metadata có thể chia sẻ |
|---|---|
| `/api/orders/ord-test-101?access_token=...` | `GET /api/orders/{id}` |
| `/api/users/u-test-19/profile` | `GET /api/users/{id}/profile` |
| `/api/reset/TEST_ONLY_TOKEN...` | `POST /api/reset/{token}` |
| `/api/search?q=...&tenant=...` | `GET /api/search` |
| Route không có mapping được duyệt | `UNMAPPED_ROUTE` + restricted reference |

Route template nên được quản lý từ **API contract/router inventory** và review, không phải đoán bằng regex rộng rồi giữ nguyên các path segment chưa biết. Nếu route chưa map, **không fallback sang raw path**.

### Tránh làm sai kết quả khi chuẩn hóa URL

Một finding liên quan path traversal, proxy normalization hoặc cache key có thể cần raw path bytes để chứng minh nguồn gốc. Trong báo cáo chia sẻ, mô tả khác biệt ở mức **ngữ nghĩa** (ví dụ proxy phân loại public, origin định tuyến private) và giữ bản raw ở kho hạn chế quyền khi cần. Sanitizer **không phải oracle kết luận lỗ hổng**.

### Không biến evidence thành hyperlink mang token

Không đưa URL chứa bearer/query token vào `href` của HTML, Markdown hay ticket. Nếu cần link đến report, dùng permalink với quyền truy cập riêng, không có credential trong URL. Một signed URL để tải file **chính nó có thể là credential**.

## 7. Headers, cookies và thông tin phiên

| Trường HTTP | Có thể chứa | Xử lý ở report phổ biến |
|---|---|---|
| `Authorization` / `Proxy-Authorization` | Bearer/Basic credential | Omit giá trị |
| `Cookie` | Session, CSRF, identifiers | Omit; chỉ giữ “cookie-based auth” nếu cần |
| `Set-Cookie` | Session hoặc refresh token | Omit giá trị; trích thuộc tính `Secure`/`HttpOnly`/`SameSite` nếu finding cần |
| `X-API-Key` / custom auth | Khóa dịch vụ | Omit, không dựa vào tên field cố định |
| `X-CSRF-Token` | Anti-CSRF token | Omit giá trị |
| `Referer` | URL có query/token/PII | Không xuất thô |
| `Location` | Redirect có auth code/signed URL | Dùng origin/route classification đã xét duyệt |
| `Forwarded` / `X-Forwarded-For` | IP và topology | Loại hoặc giảm mức chi tiết theo policy |
| `User-Agent` | Client metadata/identifier | Giữ dạng class nếu thật sự cần |
| `Content-Type` | Media type | Thường hữu ích, nhưng vẫn validate giá trị |

### Nếu finding liên quan cookie flags

Báo cáo không cần giá trị cookie:

```json
{
  "finding_id": "COOKIE-FLAGS-001",
  "cookie_role": "session",
  "observed": {
    "Secure": false,
    "HttpOnly": true,
    "SameSite": "Lax"
  },
  "cookie_value": "[OMITTED]",
  "status": "NEEDS_VERIFICATION"
}
```

Giá trị là ví dụ, không phải kết quả kiểm thử thật. Phải parse cookie đúng theo protocol và xác nhận từng flag; nếu cookie name cũng tiết lộ hệ thống nội bộ, thay bằng vai trò chức năng.

**Header name không luôn vô hại.** Một custom auth header có thể tiết lộ cấu trúc nội bộ; khi không cần công bố, mô tả “custom authentication header” thay vì giữ nguyên tên.

## 8. Request và response bodies: JSON, form, multipart, GraphQL

Một request login, API update, tệp tải lên hay error response có thể chứa dữ liệu nhạy cảm ở tầng sâu.

```json
{
  "username": "TEST_ONLY_USER",
  "password": "TEST_ONLY_PASSWORD",
  "profile": {
    "email": "test@example.invalid",
    "phone": "TEST_ONLY_PHONE"
  },
  "payment": {
    "account": "TEST_ONLY_ACCOUNT"
  }
}
```

Bản tóm tắt thường chỉ cần:

```json
{
  "operation": "POST /api/login",
  "request_schema": "LoginRequest",
  "response_status": 401,
  "sensitive_field_classes": ["credentials", "contact_details"],
  "request_body": "[OMITTED]",
  "response_body": "[OMITTED]"
}
```

**Không sao chép body rồi chỉ xóa các key ở cấp cao nhất.** Field `payload`, `data` hoặc `metadata` có thể chứa password lồng sâu. Nếu không có schema/policy đầy đủ, **omit toàn bộ body**.

Các định dạng khác cần lưu ý:

- `application/x-www-form-urlencoded` có password, OTP hoặc auth callback.
- `multipart/form-data` có filename chứa PII, file chứa khóa riêng hoặc tài liệu khách hàng.
- XML/SOAP có dữ liệu trong text, attributes và namespace-specific fields.
- GraphQL có `query`, `variables` và errors chứa dữ liệu cá nhân.
- CSV/Excel có cells, comments, metadata hoặc hidden sheets.
- Protobuf/binary/compressed bodies không thể được tuyên bố sạch chỉ vì regex text không match.
- Response có thể mã hóa Base64 trong HAR; **không decode rồi đưa text ra báo cáo phổ biến**.

Lấy “100 ký tự đầu/cuối” body vẫn có thể giữ trọn mật khẩu hoặc token. Không dùng truncation làm thay thế redaction.

## 9. Semgrep: source code snippets và thông điệp finding

SAST có thể tự nhân bản credential bị hardcode khi reporter chèn code match vào ticket.

```java
// Ví dụ chỉ chứa khóa giả, không dùng trong dự án thật.
class LegacyIntegration {
    private static final String API_KEY = "TEST_ONLY_DEMO_KEY";
}
```

Khi secret scanning phát hiện key thật, bản báo cáo chia sẻ nên giữ **loại credential, rule ID, commit và vị trí đã được review** thay vì literal value.

### Vị trí cần rà soát trong Semgrep JSON/report

- Rule/check ID, severity, message.
- File path và start/end positions.
- Extra metadata do rule hoặc integration thêm.
- Lines/snippets/code excerpts chứa credential.
- Taint/dataflow trace qua source và sink.
- Stdout/stderr của scanner và job wrapper.
- PR comments do integration tự động tạo từ finding.

Không copy nguyên `extra`/`metadata` sang report dẫn xuất. Thông điệp của rule có thể được dựng từ matcher và chứa literal từ source.

```json
{
  "finding_id": "SAST-001",
  "tool": "Semgrep",
  "rule_id": "java-hardcoded-credential-review",
  "category": "hardcoded-secret",
  "source_ref": "RESTRICTED_SOURCE_LOCATION_001",
  "evidence": "credential literal detected; value omitted",
  "status": "NEEDS_VERIFICATION",
  "owner": "service-team"
}
```

**Cách giữ tính xác minh:** lưu rule ID, commit/build digest và source reference được cấp quyền. Khi sửa, xác minh ở commit mới và đánh giá rotation nếu secret thật đã từng lộ trong git/history. Không chép giá trị vào unit test, code review comment hoặc issue để tái hiện.

## 10. CodeQL/SARIF: có nhiều chỗ nhúng dữ liệu thô

SARIF là một **định dạng kết quả phân tích**, không phải bộ lọc bí mật. Trường text, file locations và custom properties có thể lưu snippets hoặc thông tin nội bộ.

| Khu vực SARIF 2.1.0 | Dữ liệu có nguy cơ | Cách xử lý |
|---|---|---|
| `runs[].results[].message.text` | Message chứa token/input literal | Dùng mô tả theo rule đã review |
| `results[].locations[]` | File URI, region/context | Giữ location reference đã duyệt |
| `physicalLocation.region.snippet.text` | Source snippet có key | Omit snippet |
| `codeFlows[].threadFlows[].locations[]` | Đường source→sink và code excerpts | Tóm tắt flow, giữ raw restricted |
| `relatedLocations[]` | File path/đường đi phụ | Rà soát từng vị trí |
| `fixes[] / replacements` | Patch raw có thể chứa bí mật | Không đưa patch thô |
| `runs[].artifacts[]` | File URI, contents và metadata | Không copy nguyên |
| `invocations[]` | Command args, execution data | Bỏ args/env có secrets |
| `properties` | Extension fields tùy công cụ | Không passthrough nếu chưa review |
| `tool.driver.rules[]` | Rule help/message/metadata | Trích danh mục rule được duyệt |

Ví dụ dataflow dẫn xuất:

```text
Finding: credential exposure to logs
Source class: Authorization request header
Propagation: AuthLoggingHelper.format(...)
Sink: logger.debug(...) in authentication filter
Observed: raw credential may reach debug log under configured condition
Evidence reference: EV-RESTRICTED-017
Status: NEEDS_VERIFICATION
```

**Đây là bản diễn giải**, không phải bản sao SARIF. Nếu tạo report đã rút gọn, đừng gọi nó là **SARIF gốc**; nó có thể mất code-flow trace chi tiết hoặc không tương thích với code scanning importer. Giữ bản gốc restricted khi cần, còn bản chia sẻ dùng schema/version riêng.

## 11. ZAP và HAR: HTTP History không đồng nghĩa report an toàn

Một HAR thường có các vùng:

```text
log.entries[].request.url
log.entries[].request.headers[]
log.entries[].request.cookies[]
log.entries[].request.queryString[]
log.entries[].request.postData
log.entries[].response.headers[]
log.entries[].response.cookies[]
log.entries[].response.content.text
log.entries[].response.redirectURL
log.entries[].serverIPAddress
log.pages[] và extension fields
```

Một exporter có thể đặt response body trong `content.text` với `encoding=base64`. Các extension khác có thể chứa WebSocket frames hoặc browser diagnostics. **Không tự động copy mọi trường chưa hiểu**.

Tùy phiên bản và add-ons, ZAP còn lưu HTTP History, session database, script logs, authentication configuration, JSON/XML/HTML reports và evidence snippets. **Passive scan** chỉ mô tả cách phân tích traffic đã quan sát; nó không đảm bảo raw data trong session/report đã được che.

Một báo cáo dẫn xuất có thể giữ:

```json
{
  "finding_id": "DAST-017",
  "tool": "ZAP",
  "category": "session-cookie-policy",
  "method": "GET",
  "route_template": "/api/profile",
  "response_status": 200,
  "evidence": "required cookie flag absent from observed response",
  "raw_request": "[OMITTED]",
  "raw_response": "[OMITTED]",
  "restricted_evidence_ref": "EV-RESTRICTED-017",
  "status": "NEEDS_VERIFICATION"
}
```

Nếu một finding BOLA cần so hai response, dùng fixture actor-A/actor-B và **field categories hoặc count**, không chép dữ liệu khách hàng. Một finding SQLi dùng kết quả đếm bản ghi giả, không in toàn bộ rows. Một finding XSS có thể dùng DOM marker vô hại, không dùng chuỗi có khả năng trích xuất cookie.

## 12. HTML, PDF và ảnh có thể giữ dữ liệu ở lớp ẩn

Một báo cáo nhìn đã sạch chưa chắc file thật đã sạch. Sau khi sanitize JSON, report renderer có thể chèn lại raw evidence vào HTML hoặc PDF.

### HTML và embedded JavaScript

```html
<!-- Vùng hiển thị đã che nhưng dữ liệu bên trong trang chưa bị loại. -->
<div class="evidence">[REDACTED]</div>
<script type="application/json" id="report-state">
  {"raw_request":"TEST_ONLY_EVIDENCE_CANARY_001"}
</script>
```

Cần xem cả HTML source, `script`/inline JSON, hidden inputs, `data-*` attributes, comments, links `href`/`src`, JS source maps, attachment và metadata. **Không dùng CSS để giấu dữ liệu thô**; hãy tạo HTML trực tiếp từ báo cáo đã sanitize.

### PDF

Một hình chữ nhật đen phủ lên text có thể không xóa text bên dưới. PDF có thể giữ nội dung trong text layer, annotations, embedded files, metadata hoặc object streams.

Quy trình phát hành PDF:

1. Tạo từ dữ liệu đã sanitize nếu có thể.
2. Nếu redaction tài liệu có sẵn, dùng công cụ thực sự **loại bỏ nội dung**, không chỉ overlay.
3. Kiểm tra text có thể trích xuất, metadata và attachments.
4. Render lại để xem bố cục và tất cả vùng che.
5. Kiểm tra filename, title và bản PDF export cuối.

### Ảnh, video và browser traces

- Blur nhẹ chưa chắc đủ; ưu tiên che đặc hoặc chụp lại từ dữ liệu giả.
- Xem cả URL bar, DevTools, notifications, tab title và thumbnail.
- Một frame trong video vẫn có thể chứa token.
- EXIF/metadata có thể mang thông tin thiết bị, vị trí hoặc thời gian.
- Browser trace có thể lưu raw network dù screenshot đã che.
- Không đính kèm media khi mô tả expected/actual với test fixture đã đủ.

## 13. Thực hành: tạo báo cáo dẫn xuất từ HAR bằng allowlist

Ví dụ Python dưới đây chạy **offline** trên file HAR của môi trường staging, không gửi HTTP request. Nó chỉ xuất `entry_index`, `method`, `route_template`, `response_status` và đếm số request ngoài scope; không sao chép raw URL, query, headers, cookie, body hoặc extension fields.

### Route mapping được phép

| Path trong HAR | Route template được xuất |
|---|---|
| `/api/profile` | `/api/profile` |
| `/api/login` | `/api/login` |
| `/api/orders/ord-test-101` | `/api/orders/{id}` |
| Host ngoài scope | Không xuất entry; chỉ tăng count |
| Path không có mapping | `UNMAPPED_ROUTE` |

### Mã Python, chỉ dùng standard library

```python
# sanitize_har_summary.py
# Chỉ chạy trong vùng staging artifact được phê duyệt.

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

APPROVED_HOST = "api.staging.example.test"

ROUTES = [
    (re.compile(r"/api/profile"), "/api/profile"),
    (re.compile(r"/api/login"), "/api/login"),
    (
        re.compile(r"/api/orders/[A-Za-z0-9_-]{1,64}"),
        "/api/orders/{id}"
    ),
]
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}

def route_template(raw_url):
    if not isinstance(raw_url, str):
        return "INVALID_URL"
    try:
        parsed = urlsplit(raw_url)
        hostname = parsed.hostname
    except ValueError:
        return "INVALID_URL"

    if parsed.scheme not in {"https", "http"}:
        return "OUT_OF_SCOPE"
    if hostname != APPROVED_HOST:
        return "OUT_OF_SCOPE"

    # Không lấy query/fragment/authority credentials.
    for pattern, route in ROUTES:
        if pattern.fullmatch(parsed.path):
            return route
    # Không fallback sang raw path: có thể chứa PII hoặc secret.
    return "UNMAPPED_ROUTE"

def method_class(raw):
    if not isinstance(raw, str):
        return "OTHER"
    candidate = raw.upper()
    return candidate if candidate in METHODS else "OTHER"

def status_class(raw):
    if type(raw) is int and 100 <= raw <= 599:
        return raw
    return "UNAVAILABLE"

def derive_report(har):
    if not isinstance(har, dict):
        raise ValueError("Invalid HAR root")
    log = har.get("log")
    if not isinstance(log, dict):
        raise ValueError("Invalid HAR log")
    entries = log.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Invalid HAR entries")

    result_entries = []
    out_of_scope = 0

    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError("Invalid HAR entry")
        req = entry.get("request")
        res = entry.get("response")
        if not isinstance(req, dict) or not isinstance(res, dict):
            raise ValueError("Invalid HTTP exchange")

        route = route_template(req.get("url"))
        if route == "OUT_OF_SCOPE":
            out_of_scope += 1
            continue

        result_entries.append({
            "entry_index": index,
            "method": method_class(req.get("method")),
            "route_template": route,
            "response_status": status_class(res.get("status"))
        })

    return {
        "schema_version": "sanitized-har-summary-v1",
        "source_type": "HAR",
        "environment": "staging",
        "input_entry_count": len(entries),
        "out_of_scope_entry_count": out_of_scope,
        "entries": result_entries
    }

def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: sanitize_har_summary.py INPUT OUTPUT")

    source = Path(sys.argv[1])
    target = Path(sys.argv[2])
    # Không print raw HAR khi parse lỗi.
    data = json.loads(source.read_text(encoding="utf-8"))
    derived = derive_report(data)

    # Tạo file mới, không ghi đè. Windows cần ACL riêng;
    # 0o600 có ích khi tạo file trên POSIX.
    fd = os.open(
        target,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(derived, stream, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
```

Cách gọi minh họa trong dự án kiểm thử được phép:

```bash
python sanitize_har_summary.py \
  staging-test.har \
  staging-sanitized-summary.json
```

Output dự kiến cho một request đã biết:

```json
{
  "schema_version": "sanitized-har-summary-v1",
  "source_type": "HAR",
  "environment": "staging",
  "input_entry_count": 1,
  "out_of_scope_entry_count": 0,
  "entries": [
    {
      "entry_index": 0,
      "method": "GET",
      "route_template": "/api/orders/{id}",
      "response_status": 200
    }
  ]
}
```

### Những gì mã này làm và chưa làm

**Đã làm:** chỉ giữ trường allowlist; không xuất `request.url`, `headers`, `cookies`, `postData`, `response.content.text`, `log.pages` hoặc unknown extensions; route lạ thành label cố định.

**Chưa làm:** đây không phải sanitizer HAR tổng quát hay file HAR có thể import lại vào browser/ZAP. Để dùng trong pipeline thực cần validate schema/version exporter, quản lý mapping từ OpenAPI/router, kiểm tra input/output paths, ACL/retention, canary và secret scanning sau cùng. Một lỗi parse phải **chặn xuất bản**, không tự upload raw HAR. `UNMAPPED_ROUTE` là **coverage gap** cần người review, không phải pass.

`entry_index` có thể tiết lộ thứ tự duyệt API. Với report dành cho người nhận ít quyền hơn, cân nhắc chỉ giữ **số đếm aggregate** theo route.

## 14. Kiểm thử bằng sentinel vô hại

Một sanitizer nên được kiểm thử bằng **canary không có giá trị xác thực**, ví dụ `TEST_ONLY_EVIDENCE_CANARY_001`, chứ không dùng token thật.

### Fixture HAR thử nghiệm

```json
{
  "log": {
    "entries": [
      {
        "request": {
          "method": "GET",
          "url": "https://api.staging.example.test/api/orders/ord-test-101?access_token=TEST_ONLY_EVIDENCE_CANARY_001",
          "headers": [
            {
              "name": "Authorization",
              "value": "Bearer TEST_ONLY_EVIDENCE_CANARY_001"
            }
          ],
          "cookies": [
            {
              "name": "session",
              "value": "TEST_ONLY_EVIDENCE_CANARY_001"
            }
          ]
        },
        "response": {
          "status": 200,
          "content": {"text": "TEST_ONLY_EVIDENCE_CANARY_001"}
        }
      }
    ]
  }
}
```

### Unit tests cơ bản

```python
import json
import unittest

# Trong project thật, import derive_report từ module sanitizer.
class SanitizerTests(unittest.TestCase):
    def test_canary_does_not_appear_in_output(self):
        marker = "TEST_ONLY_EVIDENCE_CANARY_001"
        har = {
            "log": {"entries": [{
                "request": {
                    "method": "GET",
                    "url": (
                        "https://api.staging.example.test"
                        "/api/orders/ord-test-101?key=" + marker
                    ),
                    "headers": [{"name": "Authorization", "value": marker}],
                    "cookies": [{"name": "session", "value": marker}]
                },
                "response": {
                    "status": 200,
                    "content": {"text": marker}
                }
            }]}
        }
        result = derive_report(har)
        self.assertNotIn(marker, json.dumps(result))
        self.assertEqual(
            result["entries"][0]["route_template"],
            "/api/orders/{id}"
        )

    def test_unknown_route_is_not_echoed(self):
        marker = "TEST_ONLY_EVIDENCE_CANARY_001"
        har = {
            "log": {"entries": [{
                "request": {
                    "method": "GET",
                    "url": (
                        "https://api.staging.example.test"
                        "/unmapped/" + marker
                    )
                },
                "response": {"status": 404}
            }]}
        }
        output = derive_report(har)
        self.assertNotIn(marker, json.dumps(output))
        self.assertEqual(
            output["entries"][0]["route_template"],
            "UNMAPPED_ROUTE"
        )

    def test_invalid_schema_fails_closed(self):
        with self.assertRaises(ValueError):
            derive_report({"log": {"entries": "invalid"}})

if __name__ == "__main__":
    unittest.main()
```

**Ghi chú:** Mã test minh họa giả định `derive_report` đã được import/định nghĩa đúng; cần tổ chức file test cho phù hợp dự án thực. Nếu assertion fail, test runner có thể in canary vào log lỗi; vì vậy sentinel phải hoàn toàn vô hại.

Canary test sạch chưa chứng minh mọi secret được loại: khác định dạng, mã hóa, binary, ảnh, field mới, hoặc report renderer khác vẫn có thể làm lộ thông tin. Kết hợp **schema validation, secret scanning, review theo định dạng và cổng xuất bản**.

## 15. Giữ nguyên độ tin cậy của finding sau sanitization

Một báo cáo phải giữ các trường đủ để hiểu **điều gì đã được chứng minh**, thay vì chỉ giữ nhãn lỗi và severity.

### Ví dụ SQLi với fixture giả

```yaml
finding_id: SAST-DAST-SQLI-017
category: SQL_INJECTION
cwe: CWE-89
environment: staging
artifact_ref: approved-build
method: GET
route_template: /api/reports
source_class: HTTP_QUERY
sink_class: RAW_SQL_EXECUTION
expected: "one synthetic record"
observed: "three synthetic records before fix"
state: CONFIRMED
restricted_evidence_ref: EV-RESTRICTED-017
owner: reports-team
```

Đây là **báo cáo minh họa**, không phải kết quả kiểm thử thực. Nó có thể giữ so sánh số bản ghi giả mà không in query payload hoặc raw rows.

### Ví dụ BOLA theo actor/object

```text
Trên staging, buyer-B cùng role nhưng không phải owner gửi
GET /api/orders/{id} với ID fixture thuộc buyer-A.
Expected: DENY. Observed: HTTP 200 và các trường đã phân loại riêng tư.
Bằng chứng gốc: EV-RESTRICTED-018.
```

Không cần raw token của B hoặc toàn bộ đơn hàng A. Nếu cần tái hiện chi tiết, người được cấp quyền dùng evidence reference và fixture test.

### Các lỗi làm sai kết luận

- Bỏ role/tenant/feature flag làm mức rủi ro có vẻ khác thực tế.
- Ghi “confirmed SQLi” chỉ vì response `500` mà thiếu oracle kiểm chứng.
- Ghi “confirmed XSS” khi mới có bằng chứng HTML injection trong một text-only field.
- Biến `SCAN_FAILED` thành không có lỗ hổng.
- Xóa codeflow cần thiết nhưng không còn cách nào truy vết source/sink.
- Chỉnh sửa screenshot làm người xem tin một hành vi chưa xảy ra.
- Giữ report của commit cũ để chứng minh bản sửa mới.

Nếu redaction làm mất căn cứ, giữ `NEEDS_VERIFICATION` hoặc bổ sung phép thử trên dữ liệu giả, không tự nâng trạng thái.

## 16. Quản lý phiên bản, provenance và chain of custody

Mỗi báo cáo dẫn xuất nên có **policy version, sanitizer version, source artifact reference, environment và validation status**.

```yaml
report_id: SEC-REPORT-017
source_type: ZAP_HAR
sanitized_schema: sanitized-har-summary-v1
sanitizer_version: v1.0.0
policy_id: SEC-EVIDENCE-PUBLICATION-v2
environment: staging
artifact_ref: approved-build-digest
restricted_evidence_ref: EV-RESTRICTED-017
validation:
  schema: PASS
  canary: PASS
  secret_check: PASS
  manual_review: PENDING
publication: BLOCKED_UNTIL_APPROVED
owner: security-engineering
```

Bản này **chưa được phê duyệt**; không tự sửa `PENDING` thành `PASS`. Giữ audit xem ai duyệt việc phát hành và theo chính sách retention.

Digest có thể giúp xác minh file gốc **không bị sửa**, nhưng digest **không phải redaction**. Với nội dung dự đoán được, công bố hash có thể giúp đối chiếu; phải cân nhắc chia sẻ digest của bản gốc đến mức quyền nào. Không dùng digest như giấy phép giữ raw evidence vô thời hạn.

Khi xác nhận finding `FIXED`, kiểm tra lại trên **đúng artifact mới**, không dùng báo cáo cũ để suy ra code/config mới đã an toàn.

## 17. Phân quyền theo người nhận báo cáo

| Đối tượng | Nên nhận | Tránh nhận mặc định |
|---|---|---|
| Developer phụ trách | Rule ID, source reference, expected/actual, hướng sửa | Token, full HAR, dữ liệu người khác |
| Security triage | Technical summary, fixture/role, restricted reference | PII thật khi có thể dùng dữ liệu giả |
| DevOps/infra | Proxy/app version, route/header/cache behavior | Secrets, private key, env dump |
| Management | Risk, impact, owner, deadline, tiến độ | Raw HTTP evidence và source code không cần |
| Auditor | Quy trình, kết quả kiểm soát, bản chứng cứ được duyệt | Credential/PII ngoài phạm vi |
| Đối tác/khách hàng | Kết quả thuộc phạm vi hợp đồng | Internal hosts, cross-tenant data, source nhạy cảm |
| Issue/PR/chat bot | Finding ID, severity, link có RBAC | Snippet/token/request dump tự động |

**ACL không thay được tối thiểu hóa dữ liệu.** Người có quyền xem có thể tải, sao chép và chia sẻ tiếp. Nếu không cần raw data để ra quyết định, không đưa raw data tới kênh đó.

## 18. CI/CD: tách scan khỏi publish

```mermaid
flowchart LR
    A["SAST / DAST với test identity"] --> B["Restricted output nếu cần"]
    B --> C["Parser + field allowlist"]
    C --> D["Sanitized report + manifest"]
    D --> E["Schema / canary / secret checks"]
    E --> F{"Publication gate đạt?"}
    F -->|Không| G["Quarantine + review"]
    F -->|Có| H["Owner approval + RBAC"]
    H --> I["Ticket / dashboard / report"]
```

**Trước scanner:** dùng staging và test identities, hạn chế HTTP wire debug, không in `printenv`/`set -x`, không cấp secrets cho code PR không tin cậy và xác định các artifact được phép giữ.

**Sau scanner:** parse đúng schema và version, trích allowlist thay vì copy `extra/properties`; xóa URL/raw headers/bodies, tạo route template và evidence references; không log raw output khi sanitizer lỗi.

**Trước publish:** kiểm tra schema, canary, secret patterns, HTML source, PDF text layer và media/attachments; review expected/actual và quyền người nhận. Một bước phê duyệt thủ công có thể bắt buộc cho đối tác hoặc phát hiện nhạy cảm.

### Quality gate

| Tình trạng | Hành động |
|---|---|
| Report qua validation và được duyệt | `PUBLISH_APPROVED` |
| Còn bearer/cookie/credential trong derived file | `BLOCK`, xử lý nguyên nhân |
| Raw HAR upload public | `BLOCK + INCIDENT_REVIEW` |
| SARIF có hardcoded key trong snippet | `BLOCK`, dùng reference và xem xét rotation |
| PDF còn text extractable sau che | `BLOCK`, redaction lại |
| Sanitizer lỗi hoặc unknown schema | `REPORT_UNVERIFIED`, không fallback raw |
| Canaries sạch nhưng images/traces chưa review | `MANUAL_REVIEW_REQUIRED` |
| ZAP không tới endpoint vì auth fail | `SCAN_INCOMPLETE`, không coi là 0 finding |
| Output không còn đủ evidence để xác minh | `NEEDS_VERIFICATION` và review |
| Raw evidence không cần giữ | `DO_NOT_RETAIN_RAW` theo policy |

Theo dõi tỷ lệ sanitized reports, số lần gate chặn, tool format chưa hỗ trợ, số raw artifacts quá retention và mức độ tái hiện finding. Không lấy “regex masking chạy thành công” làm thước đo duy nhất.

## 19. Nếu báo cáo đã làm lộ secret thật

Một raw HAR chứa cookie phiên hoặc SARIF có API key đã gửi vào ticket chung phải được đánh giá như **sự cố**, không chỉ là lỗi trình bày.

1. **Ngăn phát tán:** dừng job publish, hạn chế quyền artifact/ticket/link theo thẩm quyền.
2. **Xác định loại và phạm vi:** môi trường, quyền, tuổi thọ credential, ai có thể truy cập; không chép giá trị vào incident notes.
3. **Thu hồi/luân chuyển:** revoke session/access/refresh token, đổi key/password; signing key cần kế hoạch chuyển tiếp phù hợp.
4. **Kiểm tra bản sao:** CI logs, issue history, chat/email, artifact store, SIEM, exports, backups và local downloads theo policy.
5. **Điều tra dấu hiệu sử dụng trái phép:** audit logs và bảo toàn chứng cứ khi cần.
6. **Sửa nguyên nhân:** reporter, logging, sanitizer, pipeline, RBAC và retention.
7. **Kiểm thử hồi quy:** dùng canary giả ở đường xuất từng bị lỗi.
8. **Đóng có bằng chứng:** owner xác nhận credential, bản sao và đường phát tán đã được xử lý.

Xóa phiên bản report mới **không thu hồi** bản đã bị tải. Token hết hạn có thể giảm một phần rủi ro nhưng pipeline có thể lặp lỗi với token mới.

## 20. Bài thực hành tổng hợp: xuất kết quả SAST/DAST an toàn

**Bối cảnh:** Pipeline staging quét một dịch vụ Spring. Semgrep cảnh báo logging `Authorization`, CodeQL thấy dataflow header → logger, ZAP thấy cookie flag thiếu theo policy và bộ API tests kiểm thử buyer B đọc order A. Mọi dữ liệu/tài khoản đều là **test-only**.

### Nhiệm vụ 1 — Lập inventory

| Artifact | Trường nguy hiểm |
|---|---|
| Semgrep | Snippet, message, source path, extra |
| CodeQL/SARIF | Message, location, snippet, codeFlow, fix, invocation |
| ZAP/HTML | Evidence, URL, HTTP messages, embedded state |
| HAR | URL, query, headers, cookies, postData, response content |
| CI logs | Environment, CLI args, assertion output |
| Media | URL bar, DevTools, PII, metadata |
| Issue payload | Description, attachments, signed links |

### Nhiệm vụ 2 — Gắn nhãn dữ liệu

Phân loại `PUBLIC_SUMMARY`, `INTERNAL_METADATA`, `RESTRICTED_EVIDENCE`, `DO_NOT_COLLECT`. Giải thích tại sao rule ID được phép giữ nhưng bearer token phải omit, và khi nào source snippet cần ở restricted store.

### Nhiệm vụ 3 — Viết schema report

```json
{
  "finding_id": "SEC-017",
  "tool": "SAST_OR_DAST",
  "category": "security-control",
  "cwe": "CWE-XXX",
  "route_template": "/api/orders/{id}",
  "environment": "staging",
  "artifact_ref": "approved-build",
  "expected": "DENY for cross-owner actor",
  "observed": "NEEDS_VERIFICATION",
  "state": "NEEDS_VERIFICATION",
  "restricted_evidence_ref": "EV-RESTRICTED-017",
  "owner": "service-team"
}
```

Đây là bản mẫu chưa kiểm chứng; không tự điền kết luận confirmed chỉ từ cảnh báo SAST.

### Nhiệm vụ 4 — Test HAR sanitizer

Đưa `TEST_ONLY_EVIDENCE_CANARY_001` vào query, headers, cookies và response body trong HAR giả. Chạy `derive_report`, xác minh canary không có trong output, chỉ còn route template/method/status. Thử path chưa map và schema sai để khẳng định fail closed.

### Nhiệm vụ 5 — Kiểm tra xuất bản

Tạo HTML từ summary; rà source/embedded JSON/links. Nếu chuyển PDF, kiểm tra text layer và metadata; nếu cần screenshot, dùng fixture giả. Thiết lập gate chặn raw HAR và file chưa qua validation.

### Nhiệm vụ 6 — Phiếu kết quả

| Trường | Nội dung |
|---|---|
| Finding ID, tool/rule | Truy vết phát hiện |
| Artifact, environment | Đúng phiên bản và nơi kiểm |
| Data classification | Các lớp thông tin đã loại |
| Policy/sanitizer version | Cách biến đổi |
| Expected/observed | Điều kiện và kết quả |
| Restricted reference | ID không tự cấp quyền |
| Validation | Schema, canary, secret checks |
| Publication | Approved / Blocked / Pending |
| Owner/retention | Người phụ trách và hạn lưu |

### Câu hỏi tự kiểm tra

1. **UI hiển thị `[REDACTED]` thì HTML chắc chắn không còn secret?** Không; raw state có thể nằm trong script/attribute.
2. **Xóa query là đủ cho URL?** Không; path/authority/signed URL còn rủi ro.
3. **SARIF tự lọc credential?** Không; snippets/codeFlows/messages có thể chứa dữ liệu thô.
4. **RBAC dashboard có thay data minimization?** Không; file vẫn có thể bị copy.
5. **Không có route map thì sao?** Dùng `UNMAPPED_ROUTE` và reference restricted, không raw path.
6. **Unsalted hash biến token thành dữ liệu public?** Không; còn nguy cơ dò/đối chiếu.
7. **Regex che Bearer đủ cho HAR?** Không; secrets có thể trong cookie, body, Base64 và extensions.
8. **Không in raw HTTP message có làm mất bằng chứng?** Không nhất thiết; giữ expected/observed, context và restricted reference.
9. **PDF có hình chữ nhật đen là redact?** Không chắc, text layer có thể còn.
10. **Canary sạch nghĩa là mọi token đã được loại?** Không, phải xét schema/format khác.
11. **Sanitizer lỗi có thể upload raw result?** Không; fail closed.
12. **Raw evidence có token thật nhưng ở restricted store thì hết rủi ro?** Không; vẫn cần quyền, retention và xử lý nếu phát tán.
13. **Report đã sửa sau khi lộ token thì sự cố kết thúc?** Chưa; phải xử lý credential và bản sao.
14. **Một finding đã được sửa ở commit cũ có thể đánh dấu fixed cho build mới?** Chỉ sau khi xác minh bản được deploy.

## 21. Checklist trước khi xuất bản báo cáo

- [ ] Biết người nhận và mục đích chứng cứ.
- [ ] Inventory đủ outputs Semgrep, CodeQL, ZAP/HAR, CI logs và media.
- [ ] Ưu tiên **không ghi** credential/PII khi không cần.
- [ ] Chỉ giữ raw evidence trong kho hạn chế quyền khi có lý do được phê duyệt.
- [ ] URL được chuyển thành route template; không có raw token ở query/path/authority.
- [ ] `Authorization`, `Cookie`, `Set-Cookie` và custom auth headers bị omit.
- [ ] HTTP body và binary/encoded contents được loại theo schema.
- [ ] SARIF snippets, flow, fixes, messages và extension properties đã được review.
- [ ] HTML/inline JS, PDF text layer, screenshot, video và metadata đã được xét.
- [ ] UI masking không bị nhầm với xóa dữ liệu.
- [ ] Unknown schema/route và lỗi sanitizer được **fail closed**.
- [ ] Có schema validation, canary tests và secret checks phù hợp.
- [ ] Finding vẫn giữ expected/observed, artifact, environment, owner và trạng thái trung thực.
- [ ] Reference không cho phép truy cập raw evidence nếu không có phân quyền.
- [ ] Có RBAC/audit/encryption/retention cho vùng raw evidence nếu tồn tại.
- [ ] CI phân biệt `SCAN_FAILED`, `REPORT_UNVERIFIED`, `MANUAL_REVIEW_REQUIRED` và `PUBLISH_APPROVED`.
- [ ] Có runbook thu hồi credential và rà soát bản sao khi xảy ra rò rỉ.

**Kết luận:** Một bằng chứng bảo mật tốt không phải bằng chứng **chứa càng nhiều dữ liệu thô càng tốt**, mà là **đúng dữ liệu cần cho kết luận và đúng người được phép xem**. Credential và PII có thể hiện diện trong URL, HTTP headers/bodies, Semgrep snippets, CodeQL SARIF, ZAP/HAR, CI logs và cả HTML/PDF/screenshot. Quy trình đáng tin phải **tối thiểu hóa thu thập, xuất dữ liệu bằng allowlist, lưu raw evidence hạn chế quyền khi thật sự cần, kiểm tra artifact trước khi publish và xử lý sự cố khi đã phát tán**. Nhờ đó, nhóm DevSecOps vừa giữ khả năng kiểm chứng findings bằng Semgrep, CodeQL và ZAP, vừa không biến chính hệ thống báo cáo thành một kênh rò rỉ mới.
