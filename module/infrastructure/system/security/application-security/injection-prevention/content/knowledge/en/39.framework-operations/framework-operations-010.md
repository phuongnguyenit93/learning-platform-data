# Secure configuration review: rà soát cấu hình framework để giảm nguy cơ injection

> **Chương:** Framework operations  
> **Bài học:** Secure configuration review  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **cấu hình an toàn** của framework, **mã ứng dụng an toàn** và **kiểm soát hạ tầng**, không coi bất kỳ lớp nào là biện pháp thay thế hoàn toàn cho các lớp còn lại.
2. Lập danh mục cấu hình ảnh hưởng tới đường đi của dữ liệu không tin cậy: reverse proxy → request parser → schema validator → authorization → interpreter → response.
3. Đọc **effective configuration** của môi trường chạy thực, xét thứ tự ưu tiên env variables, flags, config files, code defaults, gateway và chính sách triển khai.
4. Kiểm tra parser, decoding, content-type, body/depth limits, duplicate keys, URL canonicalization và forwarded headers.
5. Review cấu hình template/HTML, CSP, Trusted Types, cookies, sessions, CORS/CSRF, secure headers và quy tắc escaping phù hợp.
6. Kiểm tra SQL/ORM, NoSQL, LDAP/XPath, XML/XXE, deserialization, OS command, file upload và URL fetch theo đúng trust boundary.
7. Nhận diện sự khác biệt cấu hình giữa local, CI, staging, production và giữa nhiều replicas/regions.
8. Thiết kế **negative tests** chứng minh input không hợp lệ bị chặn **trước sink và side effect**, không chỉ nhìn HTTP 4xx/5xx.
9. Xây quy trình code/config review, policy-as-code, regression testing, rollout, monitoring và khôi phục có kiểm soát.
10. Viết finding và checklist có thể áp dụng cho các framework phổ biến mà không tin tưởng mù quáng vào một flag hoặc middleware.

## 1. Secure configuration review là gì?

**Secure configuration review** là việc đối chiếu cấu hình **thực sự có hiệu lực khi chạy** với threat model, nguyên tắc thiết kế và yêu cầu vận hành của ứng dụng.

Ví dụ câu hỏi:

- Framework nhận tối đa bao nhiêu bytes cho JSON request?
- Khi JSON có unknown/duplicate fields, parser và validator xử lý ra sao?
- API có tin header `X-Forwarded-For` từ mọi client không?
- Khi policy service timeout, action được từ chối hay vẫn chạy?
- Mẫu HTML có autoescape? Có callsite nào bypass bằng `safe`/raw HTML không?
- XML parser có cho phép đọc external entities và DTD không?
- DB role của service có quyền DDL/admin ngoài nhu cầu?
- Các biến môi trường debug, logging, stack trace có bật trong production không?
- Cấu hình running container có giống bản review trong Git không?
- Khi config sai hoặc thiếu, service **fail closed** hay fallback sang giá trị mở rộng quyền?

Điều được review không chỉ là file cấu hình: nó còn là **cách framework, middleware, thư viện và deployment kết hợp** để quyết định hành vi khi nhận dữ liệu ít tin cậy.

## 2. Cấu hình không thể thay mã nguồn an toàn

Một app có thể:

- Tắt debug mode.
- Bật security headers.
- Giới hạn body size.
- Chạy qua WAF và CDN.
- Bật ORM và CSP.

Nhưng vẫn có SQL injection nếu dùng:

```python
sql = "SELECT * FROM users WHERE name = '" + name + "'"
cursor.execute(sql)
```

Ngược lại, ứng dụng dùng SQL prepared statements nhưng bật XML external entity resolution hoặc ghi secrets vào logs cũng chưa an toàn.

**Các lớp bổ sung lẫn nhau**:

| Lớp | Công việc chính | Không tự bảo đảm |
|---|---|---|
| Framework configuration | Parser/limits/cookies/errors/middleware | Không tự parameterize mọi raw SQL |
| Application code | Schema, authz, safe query and output APIs | Không tự cô lập filesystem/network |
| Database/OS policy | Least privilege, resource quotas | Không ngăn mọi query được phép nhưng sai nghiệp vụ |
| Edge/proxy | TLS, routing, request limits, filtering | Không hiểu mọi dữ liệu/resource authorization |
| Test/operations | Phát hiện drift/regressions/incident | Không thay preventive controls |

Khi viết kết luận review, nên nói: **“Cấu hình X hỗ trợ bất biến Y; code/test Z chứng minh phần còn lại.”**

## 3. Mô hình nhiều lớp của cấu hình

```mermaid
flowchart TD
    A[Client and external systems] --> B[CDN / WAF / reverse proxy]
    B --> C[Framework router and request parser]
    C --> D[Validation and canonicalization]
    D --> E[Authentication and authorization]
    E --> F[Domain service and safe query builder]
    F --> G[DB / filesystem / OS / URL / LLM tool]
    F --> H[Serializer and template renderer]
    H --> I[Client browser or downstream consumer]
    J[Config sources and deployment policies] -. affects .-> B
    J -. affects .-> C
    J -. affects .-> E
    J -. affects .-> G
    J -. affects .-> H
```

Mỗi lớp có thể có **mặc định khác nhau, parser khác nhau và owner khác nhau**. Review cần xác định đâu là điểm đầu tiên áp giới hạn và đâu là điểm cuối cùng thật sự sử dụng dữ liệu.

Ví dụ gateway cap 1 MiB, nhưng service cho phép decompress thành 100 MiB; không thể kết luận hệ thống đã có **1 MiB decoded-body limit**.

## 4. Threat model trước khi xem setting

Đặt câu hỏi:

1. Ai gửi input? Anonymous, authenticated user, partner, internal service, worker, RAG document?
2. Input đi vào parser nào? HTTP, JSON, XML, multipart, Protobuf, GraphQL?
3. Input có thể thay đổi control flow, query structure hoặc tool arguments không?
4. Tài sản nào cần bảo vệ? Customer data, tenant isolation, credentials, files, outbound network?
5. Có những sink nào? SQL, NoSQL, LDAP, XPath, shell, template, browser, model/tool?
6. Mục tiêu bảo mật là reject input sai grammar, giữ dữ liệu là data hay giới hạn resource?
7. Khi lỗi xảy ra, hành vi an toàn là gì?
8. Có nhiều môi trường, replicas hoặc codepaths tương đương không?

Một setting **không được coi là an toàn** nếu chưa biết threat model. Ví dụ endpoint công khai hỗ trợ HTML rich text khác với endpoint chỉ chấp nhận plain username; vì vậy sanitizer/escaping policy cũng khác.

## 5. Bất biến bảo mật cần kiểm trước khi chọn cấu hình

Các bất biến phổ biến:

- Malformed/oversized requests bị reject trước business sinks.
- Không có raw untrusted data được dùng như SQL/NoSQL operator, XPath/template source hay shell code.
- Chỉ verified identity có thể quyết định principal/tenant.
- Chỉ có explicit Permit mới được thực hiện protected action.
- XML documents không truy cập file/network qua external entity/resolver nếu không cần.
- Không có raw request field trở thành HTML/JS source ngoài intended rich-text policy.
- Một URL fetch chỉ được kết nối đến destination/redirect được policy cho phép.
- Khi parser/authz/sanitizer lỗi, không fallback sang đường permissive.
- Logs/error pages không tiết lộ tokens, PII, query values hoặc stack traces.
- Tất cả replicas production có policy nhất quán hoặc versioned rollout rõ ràng.

Những bất biến này trở thành **test oracles** cho cấu hình, thay vì chỉ kiểm “flag đã bật”.

## 6. Lập danh mục effective configuration

Nên liệt kê:

| Nguồn | Ví dụ | Rủi ro |
|---|---|---|
| Code defaults | `app.set(...)` | Thay đổi khi upgrade |
| YAML/TOML/JSON files | `application.yml`, settings module | Secrets/drift |
| Environment variables | `DEBUG`, proxy trust, credentials | Override không được review |
| CLI arguments | `--port`, feature switches | Ưu tiên cao hơn config khác |
| Kubernetes manifests | ConfigMap, Secret, env refs | Drift giữa deployments |
| Reverse proxy | Nginx/Envoy/ingress config | Request normalization khác |
| Managed platform | TLS termination, headers, egress | Không thể suy từ app code |
| Database settings | Role grants, RLS, extensions | Quyền vượt phạm vi |
| Feature flags | Strict validation on/off | Mở bypass path |
| Runtime library versions | Parser/serializer defaults | Đổi behavior theo upgrade |

**Effective** nghĩa là cấu hình đang được áp dụng thật, không phải chỉ xuất hiện trong repository. Không cần xuất secrets để kiểm: có thể ghi boolean presence, source, checksum/version và policy result.

## 7. Config precedence: cùng một key có thể nhiều giá trị

Một framework thường kết hợp cấu hình từ nhiều nguồn, nhưng **thứ tự ưu tiên phụ thuộc framework và bootstrap code**.

```text
Code default
    ↑ override?
Config file
    ↑ override?
Environment variable
    ↑ override?
Command-line or deployment platform
```

Đừng giả định sơ đồ này luôn đúng. Reviewer phải:

1. Xác định thứ tự ưu tiên được framework/version hỗ trợ.
2. Xem app có tự load `.env` hoặc config library trước/sau framework init.
3. Kiểm profile/namespace của environment.
4. Xem secrets/config maps có override sai.
5. Kiểm feature flags ở thời điểm runtime.
6. Đảm bảo không có code đổi setting sau khi middleware/router khởi tạo.
7. Dùng tests hoặc config introspection **đã redacted** để chứng minh giá trị có hiệu lực.

**Một file nói `debug=false` nhưng process chạy với `debug=true` vẫn là môi trường debug**.

## 8. Secure-by-default và fail-closed

Khi một key cấu hình thiếu, app có thể:

- Chạy với default an toàn.
- Fail startup rõ ràng.
- Chạy với default mở quyền.
- Dùng legacy compatibility mode.
- Tắt middleware bảo mật.
- Bỏ một validator do dependency lỗi.

Security-critical settings nên có **safe defaults hoặc startup validation fail-fast**, tùy threat model.

Ví dụ pseudocode:

```text
if production and (missing AUTHZ_POLICY_ID or missing TRUSTED_PROXY_SET):
    startup fails
else:
    initialize verified policy and proxy settings

if authorization result != explicit Permit:
    do not execute protected action
```

Không đổi sang `allow_all` để ứng dụng “sống” khi policy server chưa sẵn sàng. Availability incident và authorization decision là hai vấn đề khác nhau.

## 9. Tách environment profiles nhưng không bỏ test

Một hệ thống có thể có:

- Local: dummy accounts và localhost ports.
- CI: in-memory/mock databases.
- Staging: gần giống production, dữ liệu giả.
- Production: public/private endpoints, secrets và thực quyền.

Những khác biệt chấp nhận được phải được **ghi rõ**. Những điều không nên khác vô cớ:

- Runtime input schema.
- Authorization deny-by-default.
- SQL parameterization path.
- XML external entity policy.
- Template autoescape.
- File/network egress constraints trên protected operations.
- Exception handling không lộ secrets.
- Output encoding và safe renderer APIs.

Nếu staging tắt policy để test nhanh, CI có thể pass nhưng production path chưa bao giờ được kiểm. Dùng **test policy provider** mô phỏng Permit/Deny/Indeterminate thay vì bypass guard.

## 10. Xác minh runtime, không chỉ grep config

Một cách làm chặt chẽ:

1. Đọc declaration của setting.
2. Tìm mọi override.
3. Xác minh framework version và semantic.
4. Xác minh setting được áp **trước request handling**.
5. Xác minh không bị middleware/route khác vượt qua.
6. Quan sát effective value theo API introspection an toàn.
7. Viết negative integration test cho tác động.
8. Xem deploy manifest và running instance metadata.
9. Kiểm các replicas và regions.
10. Ghi evidence trong review: version, env, setting source, test ID.

**Không in connection strings, tokens hoặc raw secret values chỉ để chứng minh setting đã được load.**

## 11. Configuration-as-code và auditability

Ưu tiên:

- Versioned configuration.
- Immutable artifact/image digest.
- Code review cho policy changes.
- Signed/approved deployment artifacts khi phù hợp.
- Secret references thay secret literals.
- Diff rõ giữa staged/production values.
- Change owner và rollback plan.
- Deployment markers trong monitoring.
- Machine-readable checks với bounded outputs.
- Không sửa tay một setting production rồi để Git source-of-truth cũ.

Nếu emergency change là cần thiết, phải có **audit, expiration và reconciliation** về config-as-code sau incident.

## 12. Secrets không chỉ là `password`

Secrets có thể gồm:

- Database DSN/credentials.
- JWT/private signing keys.
- API tokens, session signing keys.
- Encryption keys và webhook signing secrets.
- Cloud service account keys.
- Cookies/auth headers.
- URLs có embedded access tokens.
- Proxy credentials.
- Connection strings có username/password.

Review:

1. Dùng secret manager/keystore phù hợp.
2. Không commit secrets vào source/config files.
3. Tách identities theo environment.
4. Rotation/revocation và short-lived credentials khi khả thi.
5. Hạn chế secret hiển thị trong diagnostics, metrics và crash dumps.
6. Không log full config object.
7. Secret presence validation **không in giá trị**.
8. Khi secret thiếu/invalid, không fallback `guest/admin`.
9. Không trao secrets cho untrusted template/LLM/tool context.

**Một file settings “private” trong repository vẫn không phải nơi nên lưu secrets plaintext**.

## 13. Request body size và decode limits

Một reverse proxy có thể cap **wire body bytes**, nhưng app parser còn có:

- JSON nested objects.
- Multipart parts.
- XML entity expansion.
- Compressed-to-decompressed ratio.
- GraphQL depth/complexity.
- Protobuf repeated fields.
- Base64 decoded binaries.
- Image/document processing.
- Unicode text normalization cost.

Review cần định nghĩa:

- Max wire bytes.
- Max decompressed/decoded bytes.
- Max JSON/XML nesting/depth/element count.
- Max field count/key length/string length.
- Max multipart parts/file sizes.
- Max processing time/concurrency/queue depth.

**Giới hạn ban đầu không đủ nếu một decoder phía sau có thể mở rộng dữ liệu không giới hạn**.

## 14. Content-Type và parser dispatch

Ví dụ một API chỉ nhận JSON:

```text
POST /api/orders
Content-Type: application/json
```

Cần kiểm:

- Unsupported content type trả 415 hoặc contract-specific reject.
- Không tự parse request dưới một parser khác khi JSON lỗi.
- Charset policy và invalid UTF-8 rõ ràng.
- Content-Encoding được hỗ trợ có giới hạn giải nén.
- Không cho application/octet-stream trở thành deserialized object tùy tiện.
- Multipart/form-urlencoded chỉ bật ở routes thực sự cần.
- Body parser không được sử dụng hai lần dẫn tới ambiguous views.

Nhiều framework có routing/media type behavior khác nhau. **Review actual request path và middleware order**, không chỉ tên parser package.

## 15. JSON unknown fields, duplicate keys và prototype-like names

Một JSON object có thể hợp lệ cú pháp nhưng không hợp lệ về contract:

```json
{"role":"viewer","role":"admin"}
```

Hoặc:

```json
{"filter":{"unexpectedOperator":"value"}}
```

Review:

- Schema có reject unknown fields?
- Parser xử lý duplicate keys như thế nào?
- Schema sau `JSON.parse` có còn nhìn thấy duplicate keys không? **Thường không**, vì parser đã gộp.
- Nested objects có được xem là query/operator tree không?
- Có field nào được spread/merge nguyên bản vào ORM/NoSQL filter?
- Prototype-sensitive keys có được block khi merge vào objects thông thường không?
- Type coercion có bị dùng để chọn quyền hay resource?
- Error path có fallback raw parsed body không?

Nếu contract đòi reject duplicate keys, cần parser/streaming hook kiểm **trong lúc parse**, không chỉ post-schema validator.

## 16. Runtime schema phải được áp tại boundary

Trong TypeScript:

```typescript
interface SearchBody {
  status: string;
  sort: string;
}
const body = req.body as SearchBody;
```

Type assertion **không validate runtime JSON**. Một DTO runtime phải kiểm:

- Object shape đúng.
- Types chính xác.
- Unknown field policy.
- Length/range/nesting.
- Enum values.
- Null/empty behaviors.
- Array vs object.
- JSON number bounds.
- Contextual domain validation.

Sau validation, repository/worker phải dùng **approved DTO**, không quay lại `req.body`.

## 17. URL percent decoding và canonical resource ID

Lỗi điển hình:

```text
Gateway validates a raw or once-decoded path
               |
               v
Framework/router decodes again
               |
               v
Handler resolves a different resource
```

Review:

- Gateway/framework có chính sách encoded slash/dot segments không?
- Query `+` có ý nghĩa space ở form-urlencoded context không?
- Header, URL, HTML entity và JSON decoders có bị dùng lẫn không?
- Client-controlled tenant/resource ID được normalize ở đâu?
- Authorization và actual resource lookup sử dụng **cùng canonical ID**?
- Cache keys dùng cùng representation?
- Invalid percent/UTF-8 sequences bị reject thế nào?

**Canonicalization là domain/protocol rule, không phải một hàm “decode tất cả”**. Không decode lại sau authorization nếu điều đó thay resource semantics.

## 18. Reverse proxy: trust forwarded headers có phạm vi

Proxy thường thêm `X-Forwarded-For`, `X-Forwarded-Proto` hoặc chuẩn `Forwarded`. Nếu app tin chúng từ **mọi kết nối**:

- Client có thể giả IP nguồn.
- App hiểu sai request scheme/host.
- Secure redirect/cookie policy có thể lệch.
- Rate limit hoặc audit sử dụng nguồn không đáng tin.
- URL generation có thể sai host.
- Authentication challenge/callback URL có thể bị ảnh hưởng nếu không có allowlist.

Review:

1. Chỉ tin trusted proxy IPs/hops hoặc mTLS gateway có provenance.
2. Ingress strip/overwrite các forwarded headers do client gửi.
3. Framework trust proxy setting khớp topology.
4. Không tin `Host` tùy tiện cho password reset links.
5. Có allowed host/origin policy.
6. Test client giả header trong staging.
7. Không dùng client IP tự suy làm authorization identity.

`trust proxy=true` không luôn phù hợp khi app có đường kết nối trực tiếp hoặc proxy path không cố định.

## 19. Path normalization và routing

Kiểm:

- Multiple slash, dot segment, URL encoding.
- Upper/lower-case policy cho routes và resource IDs.
- Trailing slash và redirects.
- Dynamic route IDs và wildcard routes.
- Route order và catch-all handlers.
- Static files path confinement.
- API gateway rewrite/strip prefix behavior.
- Encoded separators trong path params.
- Normalization trước vs sau authorization.

Một route `/admin/{id}` được bảo vệ không có nghĩa mọi alias tới resource admin đều được bảo vệ nếu middleware gắn theo **raw prefix** còn router dùng canonical path khác.

## 20. HTTP headers: field-value phải được serialize có cấu trúc

Các fields thường chứa metadata do user nhập:

- Download filename trong `Content-Disposition`.
- Redirect `Location`.
- Custom tracing/request ID.
- Email header qua một mail gateway.
- Cookies.
- CORS/Cache-Control metadata.

Cần:

- Sử dụng framework header APIs thay raw concatenation.
- Reject CR/LF/control chars không hợp lệ.
- Hạn chế header counts/sizes.
- Không cho caller override auth-related headers.
- Chọn Content-Type/charset rõ.
- Không echo raw stack/error input qua headers.
- Test duplicate security-critical headers.

Header sanitization **không thay** URL validation cho `Location` hoặc filename/path policy cho download.

## 21. CORS: browser sharing policy, không phải server authorization

CORS kiểm trình duyệt có cho JavaScript ở origin khác đọc response không. CORS **không chặn mọi clients ngoài trình duyệt** gọi API và không thay authentication/authorization.

Review:

- Origin allowlist cụ thể, không phản chiếu arbitrary Origin.
- Credentials support có chủ ý và phù hợp allowlist.
- Allowed methods/headers tối thiểu cần thiết.
- Preflight và actual request behavior.
- `Vary: Origin` khi response thực sự phụ thuộc Origin và cache cần phân biệt.
- Không dùng CORS như lý do bỏ CSRF với cookie-auth endpoints.
- Không phản chiếu requested headers/methods không kiểm soát.
- CORS không làm dữ liệu an toàn trước SQL/HTML injection.

**Một CORS response nghiêm ngặt vẫn có thể chứa SQL injection hoặc BOLA ở backend**.

## 22. CSRF, cookies và session configuration

Với ứng dụng dùng cookie-based authentication, rà soát:

- CSRF protection cho các unsafe methods theo framework/threat model.
- Cookie `Secure` khi dùng HTTPS.
- `HttpOnly` cho session tokens khi không cần JS.
- `SameSite` phù hợp flows và domain structure.
- Session rotation/login/logout/revocation.
- Session signing/encryption secrets.
- Session fixation và privilege changes.
- Request origin/referer checks khi policy yêu cầu.
- Trusted proxy scheme detection cho secure cookies.
- Token-based APIs có thực sự không dựa vào ambient cookies không?

CSRF là vấn đề **cấp quyền hành động từ browser context**, không phải injection vào query grammar, nhưng cấu hình sai có thể tạo side effect dù các giá trị đã được parameterize.

## 23. Authorization: default-deny phải có hiệu lực ở mọi route

Framework thường cho cấu hình authentication ở router/middleware, nhưng authorization còn phải kiểm:

- Action/role.
- Tenant/resource ownership.
- Field-level permissions.
- Batch operations.
- Background tasks.
- Cache-hit path.
- Service-to-service calls.
- Exception paths và policy timeouts.

Review:

1. Tất cả routes mới có policy rõ ràng?
2. Endpoint public được cho phép **tường minh**, không bằng global allow?
3. Handler có thể chạy trước middleware bảo vệ do router order không?
4. Permit áp cho chính resolved resource, không chỉ route pattern?
5. Deny và Indeterminate có được phân biệt khi báo lỗi?
6. Nếu authz dependency lỗi, có fallback allow không?
7. Worker/tool có guard riêng gần nơi side effect không?

**Authentication middleware chỉ chứng minh danh tính, không phải quyền đọc mọi bản ghi hay gọi mọi công cụ.**

## 24. Policy timeout, caching và fail closed

Một policy service có thể timeout:

```text
Request
  → authenticate principal
  → query authorization service
       → Permit / Deny / Indeterminate
  → execute only on explicit Permit
```

Cấu hình cần review:

- Timeout/retry budgets.
- Cache TTL, policy version, revocation semantics.
- Default decision khi policy unavailable.
- Circuit breaker behavior.
- Privileged-action safeguards.
- Audit attribution của policy decision.
- Request deadline và cancellation.
- Last-known-good policy **chỉ nếu được thiết kế, ký xác thực, giới hạn thời gian và quyền phù hợp**.

Sai:

```javascript
if (decision !== "deny") {
  await performProtectedAction();
}
```

Đúng hướng:

```javascript
if (decision === "permit") {
  await performProtectedAction();
} else {
  throw new Error("NOT_AUTHORIZED_OR_POLICY_UNAVAILABLE");
}
```

Response có thể dùng 403 cho Deny, 503 cho unavailable; nhưng **cả hai không được thực thi protected action**.

## 25. Database role, permissions và network reachability

Review DB config:

- Mỗi service có DB role riêng?
- App role chỉ có SELECT/INSERT/UPDATE/DELETE trên objects cần?
- Có quyền tạo bảng, extension, function, role, superuser không cần thiết?
- Migration/admin credentials có tách khỏi runtime không?
- Có Row Level Security/tenant isolation nếu phù hợp?
- Session variables dùng cho RLS có do trusted service set đúng không?
- Connection pool có reset tenant-related session state giữa requests không?
- DB TLS và certificate verification có đáp ứng threat model không?
- Secrets được rotate, không log DSN?
- Query timeout, statement limits và result-size bounds?
- Network policy giới hạn DB access?

**Least privilege giảm blast radius của injection**, nhưng không làm câu truy vấn string-concatenated trở thành an toàn.

## 26. SQL parameterization là lựa chọn ở code/API

Một config `use_orm=true` không có nghĩa mọi SQL đều bind values.

An toàn với driver phù hợp:

```python
cursor.execute(
    "SELECT id, status FROM orders "
    "WHERE tenant_id = %s AND status = %s",
    (principal.tenant_id, status)
)
```

Không an toàn:

```python
cursor.execute(
    "SELECT id FROM orders WHERE status = '" + status + "'"
)
```

Dù framework có input validation, **value phải được bound tại sink**. Cần kiểm placeholder syntax theo driver thực.

Với identifiers như `ORDER BY`, dùng **server-owned mapping**; không giả định bind placeholders có thể đại diện tùy ý cho SQL keyword/tên cột.

## 27. ORM defaults không bảo vệ raw-query escapes

Các lối thoát ORM phổ biến:

- Raw SQL API.
- Native query/hql/jpql string interpolation.
- Dynamic sort fragments.
- Vendor-specific query expressions.
- Unsafe where fragments.
- Stored procedures có dynamic SQL nội bộ.
- Custom query builder nhận identifier từ request.

Một code review checklist:

1. Query API có bind values hay tự build source?
2. Dynamic field/table/order names có allowlist?
3. Tenant predicate có luôn được áp?
4. Entity mass-assignment có giới hạn fields?
5. ORM-generated query có thay đổi khi filter được gộp?
6. Library update có thay escape/parameter semantics?
7. Error handler có raw-query fallback không?
8. SQL logs có in bind values/secrets không?

**Framework configuration không thể cứu một repository chủ động dựng raw SQL từ input.**

## 28. NoSQL: typed filter thay raw object

Một ứng dụng có thể parse JSON rồi đưa nguyên:

```javascript
// Không an toàn nếu req.body.filter do client quyết định.
const results = await collection.find(req.body.filter).toArray();
```

Query operators/keys của NoSQL cũng là **cú pháp truy vấn**.

Đúng hướng:

```javascript
const dto = validateSearch(req.body); // Strict runtime schema.
const query = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
const results = await collection.find(query)
  .limit(100)
  .toArray();
```

Cần kiểm:

- Unknown fields/keys bị reject.
- Nested objects không được spread vào query.
- Status, range và sort operators do server tạo.
- Tenant từ verified principal.
- DB permissions/collection access có scope.
- Regex/fulltext query costs bị giới hạn.
- Error path không retry bằng raw filter.

**Tắt vài ký tự đặc biệt trong JSON không thay strict DSL hoặc query builder an toàn.**

## 29. XML parser: ngăn XXE và resource expansion

Một XML parser có thể xử lý:

- DOCTYPE/DTD.
- External general/parameter entities.
- External schema/resources.
- XInclude.
- XSLT imports hoặc extension functions.
- Entity expansion và document depth.

Nếu không cần những khả năng này, policy nên **disable/reject** và giới hạn bytes/nodes/depth/time.

Ví dụ cho Python khi nhận XML không tin cậy:

```python
from defusedxml import ElementTree as SafeET

def parse_partner_xml(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML bytes required")
    if len(xml_bytes) > 100_000:
        raise ValueError("XML exceeds size limit")

    return SafeET.fromstring(xml_bytes)
```

`defusedxml` cung cấp các lớp phòng vệ khi parse XML; cần kiểm đúng parser/phiên bản và khả năng mở rộng của toàn pipeline, nhất là XSLT/XInclude ở bước sau. Kích thước 100.000 bytes chỉ là minh họa.

**Ngăn XXE không tự ngăn XPath injection**, vì XPath expression construction là boundary khác.

## 30. LDAP và XPath: kiểm expression construction

Ví dụ lxml với XPath variable binding:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)

def lookup(root, principal, name):
    return FIND_USER(
        root,
        tenant=principal.tenant_id,
        name=name
    )
```

Khi review:

- Expression source có constant/allowlisted không?
- User text được bind dưới dạng string value?
- Dynamic attribute/path names có được map sang server-owned templates?
- Namespace resolution có cố định theo XML schema?
- Không cho unrestricted XPath/XQuery source chạy với quyền file/network?
- Error path không fallback broad search.
- LDAP filter values được escape/bind **đúng LDAP grammar** hoặc dùng safe builder; không dùng SQL/HTML escaping thay thế.
- Directory access cũng phải có authorization/resource scope.

**Parser flags bảo vệ document parsing; variable binding bảo vệ expression grammar.**

## 31. Template autoescape: mặc định tốt nhưng cần context

Các template engines khác nhau về:

- Autoescape mặc định và tùy file extension.
- SafeString/`mark_safe` helpers.
- Custom filters và raw blocks.
- Template include/import paths.
- Server-side template compilation từ strings.
- Markdown-to-HTML pipeline.
- HTML attributes, JavaScript, CSS và URL contexts.

Review:

1. Template source do server sở hữu?
2. User text có chỉ được truyền như data?
3. Autoescape có bật trong HTML templates?
4. Có raw output escape hatches cần audit?
5. URL attributes có thêm scheme/origin policy?
6. Template loader có giới hạn search paths?
7. Custom functions có quyền file/network/tool không?
8. Rendering error có fallback raw HTML không?
9. Browser-side DOM APIs có bypass server autoescape không?

**Autoescape HTML không tự an toàn cho inline JavaScript hoặc URL schemes**; thiết kế template tránh nhúng untrusted strings trực tiếp vào executable contexts.

## 32. Django: review settings quan trọng

Ví dụ production-oriented settings (giá trị phải khớp deployment):

```python
# settings.py — minh họa, không tự copy mà bỏ qua topology.
DEBUG = False

ALLOWED_HOSTS = ["app.example.test"]

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True

SECURE_HSTS_SECONDS = 3600  # Chỉ khi HTTPS end-to-end đã được kiểm.
SECURE_CONTENT_TYPE_NOSNIFF = True

# Chỉ cấu hình nếu reverse proxy đáng tin đã strip/overwrite
# header đầu vào của client và kết nối trực tiếp không được tin.
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

Những câu hỏi bổ sung:

- `ALLOWED_HOSTS` có tránh wildcard không cần thiết?
- `DEBUG=False` có thật sự có hiệu lực production?
- `CSRF_TRUSTED_ORIGINS` có giới hạn origin hợp lý?
- Django templates giữ autoescape và tránh `mark_safe` trên untrusted data?
- ORM querysets có dùng safe filters, không raw SQL từ caller?
- File uploads có limits ở proxy/app/storage?
- `SECURE_SSL_REDIRECT`/TLS termination có tránh redirect loop?
- `SECRET_KEY`/credentials lấy từ secret manager thay plaintext repository?
- Error templates/logging có che PII và query values?

`SECURE_HSTS_SECONDS` không nên tăng vô hạn khi chưa đánh giá domain/subdomain HTTPS readiness; HSTS là browser transport control, không sửa SQL injection.

## 33. Django ORM và raw SQL cần review riêng

Django ORM filter thông thường:

```python
orders = Order.objects.filter(
    tenant_id=principal.tenant_id,
    status=status
)
```

Query vẫn cần per-object authorization và business validation. Nguy hiểm xuất hiện khi dùng dynamic raw SQL hoặc chèn fragment:

```python
# Anti-pattern: untrusted sort thành SQL syntax.
sql = "SELECT id FROM orders ORDER BY " + sort_text
```

Django `order_by` cho phép field names như args; kiểm allowlist server-owned và không cho caller cung cấp arbitrary traversal/expressions nếu policy không cho.

Review Django templates và HTML paths riêng với ORM; một field lưu qua ORM vẫn có thể thành stored XSS ở consumer sử dụng `mark_safe` hoặc DOM `innerHTML`.

## 34. Node.js/Express: middleware và proxy config

Ví dụ cấu hình minh họa:

```javascript
const express = require("express");
const helmet = require("helmet");

const app = express();

app.disable("x-powered-by");

// Chỉ đúng nếu ứng dụng thực sự chỉ tin proxy ở loopback.
// Thay bằng trusted hops/subnets đã được xác minh khi triển khai.
app.set("trust proxy", "loopback");

app.use(helmet());

app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json"
}));

app.post("/api/orders/search",
  authenticate,
  validateSearchBody,
  authorizeSearch,
  searchHandler
);

// Handler lỗi phải ở sau routes.
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);
  // Log reason code một cách an toàn, không log req.body.
  res.status(500).json({ error: "INTERNAL_ERROR" });
});
```

Các hàm `authenticate`, `validateSearchBody`, `authorizeSearch` và `searchHandler` là application-specific, **không được cung cấp bởi Express**. Ví dụ chỉ minh họa thứ tự middleware.

Caveats quan trọng:

- `strict: true` chỉ yêu cầu JSON top-level array/object theo Express parser semantics thông thường; **không phải strict business schema**, không reject unknown/duplicate fields.
- `type` kiểm media type được parser áp dụng; unsupported content types cần route-level policy 415, không mặc nhiên được Express từ chối mọi trường hợp.
- Handler catch-all 500 ở đây đơn giản hóa; production cần phân loại parse errors 400, schema 422, authz 403 và dependency unavailable tương ứng.
- `helmet()` là defense-in-depth headers; CSP policy cần thiết kế theo assets/scripts của ứng dụng.
- `trust proxy` phải khớp topology, không blind `true` khi khách có đường connect trực tiếp.

## 35. Express: error handling không tự bỏ qua validate

Một lỗi thường gặp:

```javascript
app.use(express.json());
app.post("/api/search", async (req, res) => {
  const filter = req.body.filter;
  const rows = await collection.find(filter).toArray();
  res.json(rows);
});
```

Parser chỉ chuyển JSON bytes thành object. Nó **không xác nhận rằng `filter` là scalar/allowed structure**.

Sửa theo contract:

```javascript
function parseSearchBody(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body) ||
      Object.keys(body).some(k => k !== "status") ||
      !["open", "closed"].includes(body.status)) {
    throw new Error("INVALID_SEARCH_BODY");
  }
  return { status: body.status };
}

app.post("/api/search",
  authenticate,
  async (req, res, next) => {
    try {
      const dto = parseSearchBody(req.body);
      const query = {
        tenantId: req.auth.tenantId,
        status: dto.status
      };
      const rows = await collection.find(query)
        .limit(100)
        .toArray();
      res.json(rows);
    } catch (err) {
      next(err);
    }
  }
);
```

Ở production cần middleware phân loại `INVALID_SEARCH_BODY` thành 400/422 (không phải 500), kết nối database đã khai báo, cấu trúc auth context đáng tin, và tests chứng minh invalid body không gọi `collection.find`.

## 36. FastAPI/Pydantic: schema strict theo Pydantic v2

Ví dụ FastAPI dùng Pydantic v2:

```python
from typing import Literal
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["open", "closed"]
    sort: Literal["created_desc", "created_asc"]
    limit: int = Field(ge=1, le=100)

app = FastAPI()

@app.post("/api/orders/search")
async def search_orders(body: SearchRequest):
    # Ví dụ chỉ cho thấy typed input boundary.
    # Actual handler phải lấy verified principal qua dependency,
    # authorize resource rồi bind DB values/query identifiers.
    return {
        "status": body.status,
        "sort": body.sort,
        "limit": body.limit
    }
```

Lưu ý:

- `extra="forbid"` reject unknown fields theo schema này; `strict=True` hạn chế các phép ép kiểu runtime ngầm trong Pydantic v2. Cả hai không tự reject duplicate raw JSON keys đã bị parser gộp.
- `Literal`/`Field` xác nhận domain values nhưng không thay SQL parameterization.
- FastAPI tự có validation error response; không dùng generic 500 để che mọi input bug.
- Framework request body limits còn phụ thuộc ASGI server, proxy và middleware; đặt explicit cap ở ingress và kiểm cả decoded bytes.
- Route thực có protected data phải có authentication/authorization dependency và resource-scoped query. Code trên là demo parsing, không cung cấp protected endpoint production.
- Pydantic v1 có API config khác; ghi rõ version khi áp dụng.

## 37. FastAPI: dependency guard phải bind đúng resource

Một sketch về per-resource authorization:

```python
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, Path

app = FastAPI()

async def require_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    decision = await policy_client.evaluate(
        principal=principal,
        action="orders.read",
        resource_id=order_id
    )
    if decision != "permit":
        raise HTTPException(status_code=403)
    return principal

@app.get("/api/orders/{order_id}")
async def get_order(
    order_id: str,
    principal = Depends(require_order_read)
):
    return await order_repo.get_scoped(
        order_id, tenant_id=principal.tenant_id
    )
```

Các tên `current_authenticated_principal`, `policy_client` và `order_repo` là dependencies giả định. Handler phải dùng **chính `order_id` đã authorize**, và `get_scoped` phải cưỡng chế tenant/resource scope. Nếu policy unavailable, phải từ chối hoặc trả 503 theo contract, **không cho phép action**.

Việc dùng `Depends` không chứng minh guard an toàn nếu dependency thiếu resource hoặc có đường gọi handler khác bỏ guard.

## 38. Spring Security: cấu hình route authentication rõ

Ví dụ dạng Spring Security hiện đại:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated()
        )
        .build();
}
```

Đây là **ví dụ authentication policy ở URL layer**, chưa đủ để cho phép đọc từng order. Cần method/service-level authorization hoặc policy check trên resolved resource.

Review:

- Public endpoints allowlisted chính xác.
- Paths/methods/gateway rewrites không bypass filter chain.
- Nếu ứng dụng dùng cookie authentication, CSRF handling phù hợp (không vô cớ disable).
- CORS policy không thay auth.
- Security filter chains có order/routing scope đúng.
- Error handling không tạo Permit trên timeout.
- Async methods/events/worker paths có guard thích hợp.
- Session/authority mapping từ trusted identity.

## 39. Spring Boot/Jackson: unknown fields và mass assignment

Một API Java có thể dùng DTO, nhưng behavior unknown fields phụ thuộc Jackson configuration và annotations.

Ví dụ DTO:

```java
public record UpdateProfileRequest(
    String displayName,
    String timezone
) {}
```

Review:

- Deserializer có reject unknown properties khi contract yêu cầu?
- Code có map raw `Map<String,Object>`/`JsonNode` sang persistence entities không?
- Unknown fields có bị ignore âm thầm, làm API contract bị lệch không?
- Validation annotations (`@NotBlank`, `@Size`...) có được kích hoạt qua `@Valid`?
- DTO chỉ chứa writable fields?
- Field `role`, `tenantId`, `isAdmin` có bị mass-assigned không?
- Jackson type metadata/polymorphic deserialization có bị bật với untrusted types không?
- Duplicated JSON keys có parser policy? `FAIL_ON_UNKNOWN_PROPERTIES` không xử lý duplicate keys.
- Controller/service có per-resource authorization?
- Raw SQL/JPA native queries còn được review riêng?

Một cấu hình có thể là:

```properties
spring.jackson.deserialization.fail-on-unknown-properties=true
```

Kiểm property binding và hành vi theo version thực tế; setting này không thay runtime business validation, authz hoặc binding SQL.

## 40. ASP.NET Core: typed JSON contract và phiên bản

Với ASP.NET Core minimal APIs dùng .NET 8+:

```csharp
using System.Text.Json.Serialization;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.UnmappedMemberHandling =
        JsonUnmappedMemberHandling.Disallow;
});

var app = builder.Build();
app.MapGet("/health", () => Results.Ok("ok"));
app.Run();
```

Setting trên giúp reject JSON properties không khớp model ở **các API paths dùng options này**. Với MVC/controllers, JSON options có cấu hình riêng; cần test đúng pipeline.

Caveats:

- Không tự reject duplicate keys nếu parser vẫn chọn một giá trị.
- Không thay authorization/policy cho resources.
- Không thay safe query construction.
- Không nên bật broad polymorphic deserialization từ untrusted type names.
- Kestrel/reverse proxy limits và forwarded-header trust là cấu hình riêng.
- Cần tests cho các routes có custom model binders/converters.

## 41. CSP, Trusted Types và các điểm render HTML

**Content Security Policy (CSP)** và **Trusted Types** (nơi được browser hỗ trợ) có thể giảm khả năng thực thi XSS hoặc việc sử dụng DOM sinks nguy hiểm.

Review:

- CSP có đang ở enforce mode hay chỉ Report-Only?
- Có dựa vào `unsafe-inline` rộng rãi không?
- Nonce/hash generation có fresh và gắn đúng response không?
- Script origins có allowlist quá rộng hoặc wildcard không?
- Trusted Types policy nào được tạo, ai được phép dùng?
- Có custom bypass wrapper chuyển untrusted text thành TrustedHTML không?
- Violation reports có bị gửi raw sensitive URL/DOM data ra ngoài policy không?
- Có browser support và fallback controls nào?
- Framework templates có autoescape/JS embedding đúng context?

**CSP không thay output encoding**. Một DOM sink dùng `innerHTML` từ untrusted text vẫn là vấn đề source–sink phải sửa bằng safe DOM APIs hoặc sanitizer phù hợp.

## 42. Uploads và multipart: cấu hình parser lẫn storage

Một upload pipeline:

```text
HTTP multipart
    → parser
    → schema/media validation
    → authorization
    → server-owned storage key
    → post-processing / scanning
    → download response
```

Review:

- Body/part count/file size/memory vs disk limits.
- Allowed content type và content inspection.
- Filename chỉ là **metadata**, không phải storage path.
- Uploaded objects không có execute permission ngoài nhu cầu.
- Archive extraction kiểm path/size/entry count/symlink.
- Temporary files được cleanup khi lỗi.
- Object ACL/tenant scope ở upload và download.
- Background processing có quotas và least privilege.
- Content-Disposition filename được serialize an toàn.
- Không dùng user MIME type như bằng chứng file an toàn.

Một multipart parser chấp nhận filename có slash không tự là bug; bug xuất hiện khi **app dùng metadata làm filesystem path có quyền**.

## 43. OS processes: hạn chế shell, quyền và tài nguyên

Ví dụ Python:

```python
import subprocess

def inspect_file(approved_path: str):
    return subprocess.run(
        ["/usr/bin/file", "--", approved_path],
        shell=False,
        check=True,
        timeout=5,
        capture_output=True,
        text=True
    )
```

Caveats:

- `--` chỉ có tác dụng nếu executable hỗ trợ option terminator.
- `approved_path` phải đến từ server-owned storage mapping/allowed path policy.
- Command-line options có grammar riêng; argv array không tự chống **argument injection** nếu user kiểm soát flags.
- Chạy service account/OS sandbox với quyền tối thiểu.
- Có bounded stdout/stderr và max concurrency; `capture_output=True` trong ví dụ chưa có output-size limit và cần wrapper/runtime policy khi dùng production.
- Không log raw stderr nếu chứa secrets/path/customer data.
- Error path không fallback `shell=True`/elevated user.

**Giữ executable cố định và dùng argv arrays là biện pháp quan trọng nhưng chưa hoàn tất toàn bộ kiểm soát process execution.**

## 44. SSRF: URL fetch policy và network egress

Một framework HTTP client có thể:

- Tự follow redirects.
- Dùng system proxy.
- Resolve DNS ở nhiều thời điểm.
- Hỗ trợ schemes/ports khác mong đợi.
- Bật cookies/credentials mặc định theo client context.
- Xử lý response/decompression quá lớn.

Review:

1. Strict URL parse và scheme/origin/port allowlist.
2. DNS/IP classification cho actual connection target.
3. Chặn private/link-local/metadata endpoints theo policy.
4. Revalidate mỗi redirect hop hoặc tắt redirect.
5. Egress firewall/network policy phù hợp.
6. Không gửi credentials đến origin ngoài policy.
7. Timeout, max redirects, response byte cap.
8. Domain canonicalization và IDNA policy.
9. Tách trusted service URLs khỏi user-controlled URLs.
10. Không fallback generic fetcher khi secure client lỗi.

**Chỉ cấu hình allowed host không đủ nếu URL cuối cùng qua redirect/DNS/proxy có thể thoát phạm vi.**

## 45. Deserialization: framework convenience không miễn đánh giá type

Một số thư viện cho phép deserialize object với type metadata hoặc tạo objects phức tạp. Rủi ro tăng nếu:

- Untrusted input chọn class/type.
- Custom converters gọi code có side effects.
- Unsafe binary object serialization format.
- Polymorphic default typing có quyền rộng.
- Object hooks/magic methods chạy trong decode path.
- Payload quá sâu/lớn.
- Error fallback dùng `eval`/`pickle`/unsafe YAML loader.

Phòng vệ:

- Ưu tiên JSON/Protobuf với strict typed DTO.
- Chỉ cho allowed subtypes, không raw client class names.
- Không deserialize arbitrary objects nếu thiếu trust.
- Bounded bytes/depth/count.
- Không invoke untrusted hooks trước validation.
- Thư viện và version được pin/scan.
- Test malformed/unknown type không sinh file/network/DB side effects.
- Tách XML parser hardening khỏi XPath query construction.

**Một setting “reject unknown field” không tự ngăn unsafe polymorphic type construction**; phải review capability thực tế của serializer và converters.

## 46. Regex và parser resource budgets

Các validator dùng regex cũng có thể bị quá tải nếu pattern gây catastrophic backtracking.

Review:

- Regex engine, version và flags.
- Pattern có nested ambiguous quantifiers không?
- Input đã có max length trước regex?
- Có dùng possessive quantifier/atomic group hoặc non-backtracking engine khi phù hợp?
- Regex trên Unicode có semantics đúng policy?
- Timeout/cancellation hoạt động thật ở runtime?
- Một input lớn có thể chạy trên event loop đồng bộ và chặn tất cả requests không?
- Error path không fallback sang validator yếu hơn.

**Regex được compile thành công không chứng minh mọi chuỗi input chạy trong thời gian hữu hạn chấp nhận được**. Có performance test bounded và code review pattern độc lập.

## 47. GraphQL: depth, complexity, aliases và resolver authorization

Một GraphQL server có parser grammar riêng. Cấu hình có thể cần:

- Query depth/complexity budget.
- Alias/fragment/batching limits.
- Introspection policy theo threat model.
- Persisted/allowlisted operations nếu phù hợp.
- Per-field/per-object authorization.
- Variables type coercion và input constraints.
- Request body/decompression limits.
- Resolver timeout/retry controls.
- Error extensions redaction.
- Observability per logical operation.

Một response HTTP 200 có thể chứa field `errors` và partial `data`. Chỉ theo dõi 5xx có thể bỏ sót lỗi hoặc data exposure.

**GraphQL parser hợp lệ không bảo đảm mỗi resolver dùng parameterized SQL/NoSQL hoặc kiểm quyền tài nguyên**.

## 48. WebSocket và gRPC: cấu hình trạng thái, không chỉ handshake

Với WebSocket:

- Handshake origin/subprotocol policy.
- Message size và frame reassembly limits.
- Authentication state transitions.
- Authz ở **mỗi protected message**, không chỉ lúc connect.
- Logout/token expiry/revocation.
- Close/reset behavior.
- Rate limits per session/principal.
- JSON schema trên message payload.
- Streaming uploads/subscriptions có scope.

Với gRPC:

- Max received/decompressed message bytes.
- Deadlines/cancellation.
- Metadata/authn provenance.
- Protobuf unknown fields/enum semantics theo contract.
- Server interceptor order.
- Unary và streaming message-level guards.
- Retries/idempotency, nhất là writes.
- Per-resource authorization tại handler/worker.

Một connection established **không đồng nghĩa Permit cho mọi message/action**. Với gRPC, typed Protobuf values vẫn có thể trở thành SQL/CLI syntax khi app ghép chúng vào nguồn lệnh.

## 49. Prompt injection và cấu hình AI/tool execution

Hệ thống có LLM, RAG hoặc agent cần xem:

- Content từ user, webpage, email hoặc document có được đánh dấu là untrusted data?
- System/developer policy có bị đặt chung trong chuỗi có thể bị sửa bởi content ngoài?
- Tool schemas và allowlisted tool names/actions.
- Verified principal/action/resource/destination ở **tool gateway**.
- Permission check độc lập với nội dung model phát biểu.
- User confirmation cho actions nhạy cảm khi policy yêu cầu.
- Tool-call rate/budget/depth/timeout limits.
- Outbound URL restrictions cho browser/fetch tools.
- Secret handling và prompt/log retention.
- Khi policy unavailable có fail closed?
- Có kiểm tra retrieval poisoning và tool output provenance?

**Prompt template và guardrail cấu hình chỉ là một lớp**. Một model đề xuất gọi tool không tự mang quyền người dùng để thực thi tool; tools phải kiểm authorization bằng trusted context.

## 50. Các HTTP security headers cần phân biệt chức năng

| Header/policy | Hỗ trợ điều gì | Không thay thế |
|---|---|---|
| CSP | Hạn chế nguồn script và khả năng thực thi XSS | HTML context escaping/DOM safety |
| `X-Content-Type-Options: nosniff` | Giảm MIME-sniffing ở một số browser contexts | Safe upload and response serialization |
| HSTS | Yêu cầu browser dùng HTTPS cho host theo policy | SQL/NoSQL parameterization |
| `Referrer-Policy` | Giảm lộ thông tin qua referrer | URL allowlist/SSRF controls |
| `Permissions-Policy` | Hạn chế browser capabilities | Server authz |
| `Content-Security-Policy: frame-ancestors` | Hạn chế embedding/clickjacking | CSRF/transaction authorization |
| `Cache-Control` | Kiểm caching nhạy cảm | Tenant isolation nếu cache key sai |
| `Content-Disposition` | Quy định handling downloads | Filesystem filename safety |

Một security-header scan “đạt” **không chứng minh ứng dụng không có injection**. Review source, sink và route tương ứng.

## 51. Error handling configuration và information disclosure

Một lỗi parser/driver có thể mang:

- SQL text, bind values.
- Stack trace, file path.
- JWT/auth headers.
- Connection string.
- XML document fragments.
- LDAP/XPath expressions.
- Template source.
- Internal hostname/IP.
- Raw user input.

Production error responses nên có stable codes và message đủ dùng, nhưng không lộ dữ liệu nội bộ.

Review:

1. `DEBUG`/developer exception page có bị bật không?
2. Central exception mapping có rõ 400/401/403/404/422/429/5xx?
3. Raw error message có bị echo vào body không?
4. Logging có redaction + access control?
5. Unknown errors có tạo safe 500 và giữ audit correlation không?
6. Khi error handler lỗi, có alternate path lộ stack không?
7. DB syntax errors có bị coi nhầm là confirmed injection attack không?
8. 4xx rejection có được phân biệt khỏi server availability failure?

**Một error response generic không thay chứng minh query/worker không thực hiện unauthorized side effect**.

## 52. Logging configuration: hữu ích nhưng không thu thập mọi thứ

Nên log các fields server-owned:

```json
{
  "eventType": "request.validation.rejected",
  "routeId": "orders.search",
  "reasonCode": "INVALID_FILTER_TYPE",
  "source": "schema_validator",
  "result": "blocked",
  "requestId": "server-generated-opaque-id"
}
```

Không log mặc định:

- Full request body/response chứa PII.
- Raw Authorization headers/cookies.
- Raw SQL bind values.
- Complete XML/GraphQL/LLM context.
- Session tokens/API keys.
- Signed URLs hoặc query parameters chứa credentials.
- Exception text làm metric label.
- User-supplied CR/LF chưa encode.

Cấu hình logging phải xem **formatter/exporter/collector/dashboard cuối cùng**, không chỉ code `logger.info`. Structured log fields có thể vẫn chứa raw values nếu interceptor tự attach toàn bộ payload.

## 53. Metrics và audit: kiểm coverage nhưng tránh cardinality

Theo dõi riêng:

- 4xx validation rejects.
- 401/403 authn/authz.
- Indeterminate policy outcomes.
- 5xx/latency/saturation.
- SQL/NoSQL parser/query errors.
- WAF blocks ở edge.
- XML DTD rejects.
- Template compilation failures.
- Tool policy denials.
- DB role permission errors.
- Telemetry drops/exporter health.

Metrics labels nên là **bounded categories** (`routeId`, `errorClass`, `version`), không raw path, userId, token, SQL string.

Một fail-closed policy có thể làm 503 tăng khi policy engine outage; đó là **availability incident nhưng security enforcement đúng** nếu protected side effect không diễn ra.

## 54. Dependency versions, framework defaults và supply chain

Một cấu hình “an toàn” phụ thuộc:

- Framework version.
- Parser/security middleware version.
- Runtime/JVM/.NET/Python/Node behavior.
- Transitive libraries.
- Proxy and gateway versions.
- DB driver and ORM versions.
- Container/base image.
- Package manager lockfiles.

Review:

1. Chốt/pin dependencies phù hợp release process.
2. Quét vulnerability advisories và supported versions.
3. Có upgrade cadence/risk ownership.
4. Đọc migration notes về **changed defaults**.
5. Test unknown-field/duplicate-key/URL parser/cookie behaviors sau upgrade.
6. Kiểm deprecated options còn thực sự có hiệu lực không.
7. Không để một middleware bị removed silently trong dependency bump.
8. Kiểm artifact integrity và quyền download packages.
9. Có rollback plan và regression suite.

**Không chép nguyên một config snippet giữa major versions mà không xác minh API và semantic mới**.

## 55. Default drift: cùng tên option nhưng hành vi đổi

Khi nâng framework:

- Default JSON/body size limit có thể đổi.
- Parser có thể nhận/thải một encoding khác.
- Cookies/SameSite/scheme detection có behavior khác.
- HTML templates có autoescape khác khi chuyển engine.
- Security filter order/router matching có thay đổi.
- XML parser provider/JAXP feature support có khác.
- CORS default hoặc error mapping có thay đổi.
- Trust proxy handling có khác khi topology đổi.
- DB driver placeholder syntax hoặc raw-query wrappers có thay đổi.

Cần có **behavioral tests trên phiên bản mới**, không chỉ kiểm config key tồn tại. Test should fail nếu security-critical option bị ignore hoặc route chuyển sang permissive default.

## 56. Startup validation: phát hiện cấu hình nguy hiểm sớm

Một startup validator có thể kiểm:

```text
production requires:
  DEBUG=false
  explicit trusted proxy definition
  secret store connected
  explicit authz policy version
  no default admin credentials
  request limits present
  log redaction configured
  DB runtime account not superuser
  mandatory security middleware registered
```

Nhưng startup checks là **policy assertions** và có thể khác deployment. Ví dụ một service không đứng sau reverse proxy có thể đặt proxy trust disabled, không yêu cầu một subnet.

Khi không xác minh được security-critical setting, nên **fail startup** hoặc chặn protected capability theo thiết kế được duyệt; không âm thầm chuyển sang permissive default.

## 57. Policy-as-code cho cấu hình

Một repository có thể lưu policy mô tả:

- Production không bật debug page.
- Không chấp nhận origin wildcard với credentialed CORS.
- Không dùng wildcard trusted proxies trong topology nhạy cảm.
- Không cho container chạy privileged khi không cần.
- Không expose metrics/admin/debug routes public.
- Không cấp DB root account cho app.
- Không cho network egress không kiểm soát tới metadata/private endpoints.
- Không đưa secrets vào ConfigMaps/source.
- Không dùng arbitrary type deserialization.
- Không tắt authorization khi dependency lỗi.

Có thể thực thi bằng policy engine cho YAML/IaC/Kubernetes/manifests phù hợp. **Policy-as-code phải có tests chống false positives và bypass**, và kiểm running deployment chứ không chỉ static YAML.

## 58. Kiểm thử black-box: từ setting đến hành vi

Một bảng đơn giản:

| Cấu hình / contract | Test input | Oracle |
|---|---|---|
| Body cap | Body vượt limit | Reject trước query/worker |
| Unknown fields | JSON có field lạ | 400/422 theo contract |
| Duplicate keys | Duplicate security-critical JSON key | Reject trong parser nếu policy yêu cầu |
| Debug disabled | Trigger safe exception | Generic error, không stack |
| Authz default deny | Protected route không token | Không side effect |
| Policy outage | Stub returns Indeterminate | Không protected action |
| XML DTD disabled | Dummy DOCTYPE XML | Reject/no resolver calls |
| Template autoescape | Plain text chứa `<`/`>` | DOM text, không active markup |
| Upload path | Filename chứa separator | Server-owned storage key |
| URL egress | Redirect to unapproved test host | No connection to unapproved destination |
| DB role least privilege | Restricted test operation | Permission denied, không admin fallback |
| Proxy trust | Fake forwarded header from untrusted source | Không thay trusted scheme/IP/host |

**Test nên kiểm side effects** bằng spies/fake repositories/DB fixtures, không chỉ HTTP status code.

## 59. Ví dụ pytest: validation reject không chạm repository

Ví dụ FastAPI-style integration test với fixtures do ứng dụng tạo:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_unknown_field_rejected_before_repo(
    api_client, repo_stub
):
    repo_stub.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={
            "status": "open",
            "sort": "created_desc",
            "limit": 20,
            "rawQuery": "not allowed"
        }
    )

    assert response.status_code == 422
    repo_stub.search.assert_not_awaited()
```

Các fixtures `api_client`/`repo_stub` là application-specific. Trong hệ thật cần đảm bảo `repo_stub` được inject vào dependency được handler sử dụng, không phải mock một object khác. Test còn cần authn fixture hợp lệ nếu route protected.

**Reject unknown field được coi là bảo vệ thành công chỉ khi request không lọt qua một sink khác**.

## 60. Ví dụ Node.js: parser/schema failure có test side effect

Sketch với test runner:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function validatedSort(value) {
  const allowed = {
    created_desc: "created_at DESC",
    created_asc: "created_at ASC"
  };

  if (typeof value !== "string" ||
      !Object.prototype.hasOwnProperty.call(allowed, value)) {
    throw new Error("INVALID_SORT");
  }
  return allowed[value];
}

test("untrusted sort does not create SQL fragment", () => {
  for (const value of [
    "other", "created_at DESC", null, {}, ["created_desc"]
  ]) {
    assert.throws(() => validatedSort(value));
  }

  assert.equal(
    validatedSort("created_desc"),
    "created_at DESC"
  );
});
```

Đây là unit test allowlist; **chưa xác minh middleware order, query driver bindings, CORS/cookies/proxy hoặc authz**. Cần integration tests thực cho những phần đó.

## 61. Java/Spring tests: thứ tự security filters và DTO

Test với MockMvc hoặc integration test stack phù hợp:

```text
Given:
  unauthenticated user
When:
  POST protected resource route
Then:
  response is 401/403 per security contract
  controller/service/DB operation not invoked

Given:
  authenticated user but resource owned by another tenant
Then:
  no protected read/write, even if path valid

Given:
  JSON has unknown role or isAdmin field
Then:
  parser/DTO policy rejects or ignores by documented rule
  persistence entity does not gain unexpected privilege

Given:
  authz service timeout
Then:
  no protected side effect
```

Lưu ý trong nhiều framework, 401/403 có thể phụ thuộc exception translation/auth mechanism. **Điều không thể thay đổi là protected action không được thực hiện trái quyền**, không phải một status code cố định cho mọi deployment.

## 62. Property-based và metamorphic tests

Property hữu ích:

- Mọi string được validator chấp nhận chỉ là **DB bound value**.
- Mọi unknown sort field bị reject hoặc map theo server enum; không tạo new query identifier.
- Đổi thứ tự JSON object fields không thay meaning khi protocol định nghĩa object order irrelevant.
- Thay biểu diễn Unicode tương đương chỉ giữ identity nếu business canonicalization policy quy định.
- Đổi raw client `tenant` không thể đổi verified tenant của action.
- Đổi header `X-Forwarded-For` từ direct untrusted connection không thay principal.
- Cùng URL được parser/gateway canonicalize nhất quán hoặc reject.
- Policy Indeterminate không cho protected action.
- Body vượt limit không tạo DB/job/file side effect.
- HTTP errors không làm raw payload xuất hiện trong logs.

Từ **property** và **test oracle**, sinh bounded cases với Hypothesis/fast-check/fuzz harness nếu phù hợp. Không đưa random payload không giới hạn vào production.

## 63. Fuzz protocol/config boundaries trong sandbox

Các nhóm cần kiểm:

- HTTP header CR/LF, duplicate critical headers.
- Query percent encoding, plus/space và encoded delimiters.
- JSON duplicate keys, wrong types và nesting.
- XML malformed/DTD/depth.
- Multipart filenames/boundaries/truncation.
- WebSocket action trước auth.
- gRPC unknown/oversized fields.
- GraphQL complexity/aliases/field authorization.
- URL redirect/DNS classification tới **dummy local endpoints**.
- Unicode normalization khác nhau giữa layers.

Mục tiêu: thấy một parser/guard **diễn giải khác** với consumer hoặc một lỗi tạo bypass. Mismatch chưa tự chứng minh exploit; phải xác minh resource/action và side effects.

## 64. Configuration drift detection

Một production deployment có thể bị lệch so với Git vì:

- Manual hotfix.
- Env variable không versioned.
- Replica được deploy từ image cũ.
- Sidecar/proxy config chưa cập nhật.
- Platform default thay đổi.
- Feature flag bật theo user cohort.
- Database grants không được apply/rollback đồng bộ.
- Secret rotation cập nhật thiếu region.
- CSP/template setting khác giữa services.

Cần:

1. So source-of-truth với effective config **đã che secrets**.
2. Gắn deployment/config policy version vào telemetry.
3. Kiểm tất cả replicas/regions hoặc đại diện có căn cứ.
4. Báo khác biệt security-critical đúng owner.
5. Có rollback và exception expiry.
6. Không tự in/đồng bộ raw secrets vào logs.
7. Kiểm end-to-end behavior sau reconciliation.
8. Ghi audit thay đổi config.

**Một tệp YAML đúng chưa có nghĩa mọi process production đang thực thi tệp đó**.

## 65. Rollout: thay đổi cấu hình phải có canary và rollback

Một security setting mới có thể:

- Chặn client hợp lệ do API contract không tương thích.
- Làm 400/422 tăng vì strict parser.
- Làm 503 tăng do policy dependency.
- Chặn third-party scripts khi CSP thay đổi.
- Làm upload fail vì giảm giới hạn size.
- Làm redirect/callback fail vì proxy TLS scheme sai.
- Thay caching làm dữ liệu private bị xử lý khác.

Kế hoạch rollout:

1. Mô tả rủi ro và expected behavior.
2. Có automated tests trên staging tương đương production.
3. Canary trên nhóm traffic có đủ coverage, với dữ liệu an toàn.
4. Quan sát 4xx/5xx, latency, security rejections và data-safety signals.
5. Không dùng `permitAll` hoặc bỏ validation để hạ error rate.
6. Rollback về **last-known-good trusted configuration**, có approval/audit.
7. Kiểm policy/resource constraints sau rollback.
8. Theo dõi drift giữa replicas/config versions.
9. Có owner, thời hạn và điều kiện kết thúc rollout.

**Một rollback an toàn không đồng nghĩa quay về phiên bản cũ có lỗ hổng**; cần đánh giá xem last-known-good có còn đạt yêu cầu bảo mật hiện tại không.

## 66. Runbook khi cấu hình bảo mật gây incident

Khi hệ thống bất thường sau deploy config:

1. **Khoanh phạm vi:** môi trường, version, service, region, routes.
2. **Kiểm effective state:** runtime settings, proxy config, authz policy version.
3. **Kiểm telemetry health:** log exporter, metrics scrape, audit coverage.
4. **Phân loại:** syntax/parser rejects, authz denies, policy indeterminate, 5xx.
5. **Đo user impact:** affected actions/tenants, latency, backlog.
6. **Xác định security invariants:** tài nguyên nào vẫn được bảo vệ?
7. **Tìm change:** deploy, feature flag, secret rotation, policy migration.
8. **Không fail open:** không bật unsafe parser hay global allow.
9. **Khôi phục có kiểm soát:** fix/rollback trusted config với review.
10. **Kiểm side effects:** DB transactions, export jobs, queue retries.
11. **Bảo toàn evidence:** audit/version markers, không raw PII dump.
12. **Chạy regression:** valid/invalid input, wrong tenant, policy unavailable.
13. **Monitor recovery:** error ratios, no-data, security events.
14. **Postmortem:** tại sao CI/drift detector bỏ sót, owner và deadline sửa.

**Mục tiêu là khôi phục an toàn, không chỉ làm dashboard chuyển màu xanh.**

## 67. Case study 1: Express tin forwarded headers sai topology

### Bối cảnh

Một Express service nằm sau một reverse proxy, nhưng cũng có thể được truy cập trực tiếp trên một network path phụ. Team bật:

```javascript
app.set("trust proxy", true);
```

Với cấu hình này, app có thể tin forwarded headers mà client tự khai trong topology không được bảo vệ đúng. Một số thành phần sử dụng `req.ip`/`req.protocol` cho audit, redirect hoặc rate limit.

### Dataflow

```text
Untrusted client header
   → proxy forwarding
   → Express trust proxy evaluation
   → req.ip / req.protocol
   → logging, throttling, security decisions
```

### Review/fix

- Chặn đường trực tiếp tới app nếu kiến trúc yêu cầu.
- Edge strip/overwrite forwarded headers từ clients.
- Chọn trusted hops/subnet ranges phù hợp topology.
- Không dùng client IP làm identity/authorization.
- Có allowed hosts và trusted scheme policy.
- Test forged header từ cả trusted và untrusted paths.
- Kiểm secure cookies/HTTPS redirects và rate limiting.
- Không chỉ kiểm setting tồn tại; test `req.ip` thực nhận identity từ hop nào.

**Cấu hình `trust proxy` là một trust-boundary decision**, không phải mẹo sửa URL generation không cần review.

## 68. Case study 2: Django debug và raw template output

### Bối cảnh

Một Django app triển khai production với `DEBUG=True` do env override; đồng thời admin template sử dụng `mark_safe` trên trường mô tả do partner gửi.

### Hai rủi ro khác nhau

- **Debug exposure:** lỗi app có thể hiển thị thông tin kỹ thuật/stack và configuration context không phù hợp public response.
- **Output injection:** một text value được đánh dấu là safe HTML có thể trở thành active markup nếu không được sanitization/trust policy phù hợp.

### Review plan

1. Xác minh effective `DEBUG=False` trên running instances.
2. Kiểm `ALLOWED_HOSTS`/secret settings.
3. Audit `mark_safe`, `safe` và custom template filters.
4. Giữ autoescape cho HTML templates.
5. Nếu chỉ cần text, không đánh dấu raw HTML safe.
6. Nếu cần rich HTML, dùng content sanitizer được kiểm chứng theo policy.
7. Test HTML output/DOM trên fixture text an toàn có dấu đặc biệt.
8. Test generic error responses không lộ raw config/secrets.
9. Kiểm logs/monitoring không chứa same sensitive stack data.

**Tắt debug không tự sửa XSS; bật autoescape không tự ngăn thông tin lộ từ debug error pages**.

## 69. Case study 3: Spring/Jackson bỏ qua field đặc quyền

### Bối cảnh

Endpoint cập nhật profile nhận DTO với `displayName`/`timezone`. Một controller khác lại map JSON raw fields sang persistence entity, trong đó có `isAdmin` và `tenantId`.

Một team bật setting reject unknown properties và cho rằng đã chặn mass assignment.

### Chỗ cần review

- Cả hai endpoints có dùng cùng runtime DTO không?
- Custom ObjectMapper/`JsonNode`/Map route có bỏ setting không?
- Controller có lấy raw request fields rồi copy lên entity không?
- DTO chỉ chứa các fields được phép edit?
- Authorization cho target user/resource có đúng không?
- Persistence update có field-level allowlist?
- Unknown fields policy có được test với JSON arrays/nested objects?
- Duplicate JSON keys có bị parser gộp trước validation?
- Error handler có fallback raw mapping không?

### Tests

- Body thêm `isAdmin`/`tenantId` → reject/ignore theo contract, nhưng **không nâng quyền**.
- Different tenant profile ID → deny.
- Valid displayName update → success.
- Controller và direct service call có common authorization.
- Audit ghi actor từ verified principal.
- DB write spy xác nhận chỉ allowed columns thay đổi.

**Một JSON deserialization setting không cứu được code tự map raw object vào entity hoặc thiếu per-resource authorization.**

## 70. Case study 4: XML parser an toàn ở API nhưng worker dùng parser khác

### Bối cảnh

Một API import XML đã disable DTD/external entities. Tuy nhiên worker nhận cùng XML qua queue rồi dùng một XML library khác có cấu hình mặc định.

### Dataflow

```text
Untrusted partner XML
  → API hardened XML parser
  → raw bytes stored/queued
  → Worker XML parser with different settings
  → XPath / transform / storage
```

### Fix

- Có shared parser policy/approved library cho mọi ingestion paths.
- Chỉ lưu validated typed representation khi phù hợp, hoặc worker **re-parse an toàn** trước khi xử lý raw bytes.
- DTD/external resource access bị disable/reject ở mọi parser.
- Kiểm XML bytes/depth/entities limits.
- XPath dùng fixed expression/variables.
- XSLT/XInclude/URI resolvers được hạn chế riêng.
- Test worker trực tiếp với dummy DOCTYPE, không dùng network/file thật.
- Queue failure path không fallback permissive parser.
- Logs không chứa raw XML/partner credentials.

**Đã kiểm một parser không chứng minh tất cả consumers của cùng dữ liệu đã an toàn**.

## 71. Case study 5: ORM raw-query compatibility fallback

### Bối cảnh

Một phiên bản ORM mới thay đổi hành vi query builder. Một legacy mode để “giảm errors” tự dựng SQL khi prepared query ném exception.

```text
Prepared query fails
   |
   v
Compatibility fallback concatenates raw sort/filter
   |
   v
Raw SQL execution
```

### Review/fix

1. Xác định mọi raw-query call sites.
2. Không dùng string concatenation fallback.
3. Chọn server-owned sort/column mappings.
4. Bind tất cả scalar values qua driver.
5. Query lỗi trả generic 5xx/appropriate error và không mở rộng scope.
6. Xem DB role least privilege và tenant predicates.
7. Pin/upgrade ORM version sau regression tests.
8. Test prepared-query exception không tạo một query rộng khác.
9. Giám sát SQLSTATE, raw query family IDs, latency sau rollout.
10. Không hiển thị SQL/bind values cho client.

**Giảm tỷ lệ lỗi bằng việc bỏ parameterization là chuyển availability regression thành injection vulnerability.**

## 72. Case study 6: Tool policy mất tác dụng khi environment flag đổi

### Bối cảnh

Một agent hỗ trợ báo cáo sử dụng LLM + API tools. Ở staging, tool policy được bật, nhưng production có một feature flag `TOOL_AUTHZ_ENABLED=false` từ legacy config override.

Khi model đọc tài liệu bên ngoài, nó có thể đề xuất hành động không phù hợp. Nếu execution gateway cũng bypass authz, đây là **authority-flow failure**.

### Fix

- Tool authorization phải là bắt buộc cho protected actions.
- Startup validation reject production nếu mandatory guard bị disable.
- Verified user/action/resource/destination từ trusted context.
- Model arguments chỉ là proposed data, không là grant.
- Kết hợp confirmation policy nếu action nhạy cảm.
- Bounded tool call counts/side effects.
- Logs redact tool inputs/outputs có secrets.
- Tests: forged tool arguments và policy timeout không tạo action.
- Check effective flag trên mọi deployment và audit changes.

**Không dựa vào lời hứa của prompt hoặc config flag ở UI để thay guard tại tool executor**.

## 73. Case study 7: CSP thay đổi nhưng client vẫn dùng raw HTML

### Bối cảnh

Một web app triển khai CSP nghiêm ngặt, nhưng code cũ vẫn đưa user content vào `innerHTML`. Một số browsers/CSP modes có thể chặn vài kiểu execution, nhưng HTML markup vẫn bị diễn giải, và policy có thể bị nới cho compatibility.

### Review

- Dùng `textContent` hoặc safe framework text rendering khi nội dung là plain text.
- Rich HTML phải qua sanitizer chính sách cụ thể.
- Không dùng unsafe inline/Trusted Types bypass để “tắt lỗi”.
- CSP là defense-in-depth, không thay context encoding.
- URL-bearing attributes cần allowed schemes/origins.
- CSP reports có privacy/retention controls.
- Test DOM kết quả, không chỉ test header có mặt.
- Test downgrade/cross-browser fallback.

**Một CSP header tốt không chứng minh app đã loại bỏ DOM XSS sinks nguy hiểm**.

## 74. Worksheet: ghi nhận một cấu hình để review

| Trường | Ví dụ |
|---|---|
| Service/environment | `orders-api/production` |
| Framework/runtime | `FastAPI + Python, version pinned` |
| Setting | `Request body size / schema extra fields` |
| Source | `Ingress manifest / Pydantic model` |
| Effective value | `32 KiB wire; unknown fields forbidden` |
| Threat boundary | `Untrusted JSON → DTO → NoSQL query` |
| Expected invariant | `Unknown keys rejected; no DB call` |
| Verified by | `Integration test + runtime deployment review` |
| Change owner | `API/Security/SRE` |
| Rollback criteria | `Expected rejects and user impact monitored` |
| Remaining risk | `Duplicate raw JSON keys not yet checked` |
| Action | `Implement duplicate-key parser policy if required` |

Mục đích worksheet là **gắn một setting với một behavior có thể kiểm chứng**, thay vì liệt kê nhiều checkbox không có chứng cứ.

## 75. Mẫu nhận xét code/config review

Một nhận xét chưa đủ:

> “Cấu hình chưa bảo mật, bật strict mode.”

Nhận xét có ích:

> “Endpoint `/api/orders/search` dùng Express JSON parser nhưng chưa có runtime schema reject unknown fields; handler đưa `req.body.filter` trực tiếp vào NoSQL query. `strict:true` của body parser không chặn nested operator objects. Đề nghị tạo DTO allowlisted, build filter từ các scalar fields và tenant lấy từ verified principal. Thêm integration test unknown nested object → 422/400 và `collection.find` không được gọi.”

Một finding nên có:

- Config/framework/version.
- Nguồn input và sink.
- Setting có hiệu lực thực hoặc thiếu điều kiện.
- Security invariant bị vi phạm.
- Hậu quả có căn cứ và confidence.
- Fix ở đúng boundary.
- Test và rollout/rollback criteria.

**Không gọi “đã bị khai thác” khi chỉ tìm thấy một config gap chưa có chứng cứ outcome.**

## 76. Ma trận review theo framework

| Stack | Điểm kiểm chính | Điều không được giả định |
|---|---|---|
| Django | DEBUG, allowed hosts, proxy, CSRF, templates, ORM, uploads | ORM/autoescape luôn bao phủ mọi raw path |
| Flask/Jinja | JSON parsing, sessions, Jinja autoescape, routing, extensions | Tất cả template strings được trusted |
| FastAPI/Starlette | Pydantic schema, dependencies, ASGI/proxy limits | Type annotations = authz và body cap |
| Express/Node | Middleware order, trust proxy, JSON body, Helmet, sessions | `express.json` = strict domain validation |
| NestJS | Validation pipes, guards, interceptors, DTO transformation | Decorators bảo vệ mọi direct worker calls |
| Spring Boot | SecurityFilterChain, Jackson, controllers, JPA/native SQL | `authenticated()` = per-object permission |
| ASP.NET Core | Forwarded headers, JSON options, authz policies, MVC/minimal API | Một JsonOptions config áp cho mọi pipeline |
| Rails | Strong Parameters, escaping, sessions, CSRF, ActiveRecord raw SQL | Strong Parameters bảo vệ raw SQL/HTML |
| Go frameworks | HTTP parser, middleware, context deadlines, template, exec | Stdlib tự kiểm tenant/resource |
| GraphQL/gRPC | Operation/stream limits, schema/field authz | Transport validation thay resolver/tool guards |

Mỗi entry chỉ là **điểm bắt đầu**; phải xác minh actual version, custom plugins, deployment topology và side effects.

## 77. Ưu tiên remediation theo khả năng gây hại

Gợi ý:

**Ưu tiên cao trước** khi:

- Production protected routes chạy không authorization.
- App DB role có admin privileges không cần thiết và raw SQL path reachable.
- Tool executor nhận model output thành action không kiểm quyền.
- XML untrusted input có external file/network resolution capability.
- Untrusted URL fetch có thể reach internal/metadata destinations.
- Debug/error logging đang lộ credentials hoặc sensitive data.
- Multi-tenant cache/query scope bị cấu hình nhầm.

**Đồng thời xử lý**:

- Size/depth/time limits không rõ.
- CORS/CSRF/cookie policy sai theo auth model.
- Template autoescape/sanitizer bypass.
- Unknown-field/duplicate-key parsing contract chưa nhất quán.
- Log labels raw/high-cardinality hoặc thiếu audit provenance.
- Production config drift không được phát hiện.

Severity phải xét actual reachability, assets, quyền và test evidence; không đánh giá bằng số lượng flags “tắt” đơn thuần.

## 78. Hiểu nhầm thường gặp

### “Đã bật strict JSON nên không thể NoSQL injection”

Không. Strict JSON grammar không ngăn raw nested object được dùng làm NoSQL query operator tree.

### “Có ORM là đã có prepared statements cho mọi query”

Không. Raw/native queries và dynamic identifiers phải review riêng.

### “CSP tốt nghĩa là không thể XSS”

Không. Output/DOM sinks vẫn phải encode/sanitize đúng context.

### “Tắt debug là đủ để production an toàn”

Không. Secrets, authz, parser, SQL/NoSQL và network vẫn cần kiểm.

### “Chỉ cần đặt `trust proxy=true` khi sau load balancer”

Không. Phải khớp proxy hops/subnets và chặn direct untrusted paths.

### “CORS chính là authorization”

Không. CORS chủ yếu là browser sharing policy; API vẫn phải kiểm identity/resource quyền.

### “Bật CSRF chống SQL injection”

Không. CSRF và injection giải quyết hai ranh giới khác nhau.

### “Framework mặc định an toàn ở mọi version”

Không. Defaults có thể đổi hoặc bị custom middleware/plugins bypass.

### “Một YAML đúng chứng minh production đang dùng nó”

Không. Runtime overrides, feature flags, replicas và platform settings có thể khác.

### “Đã parameterize SQL nên kết quả luôn đúng tenant”

Không. BOLA/IDOR xảy ra nếu thiếu per-resource authorization.

### “403/500 chứng minh không có side effects”

Không. DB commit, queue enqueue hay network call có thể đã xảy ra trước response.

### “Logs càng chi tiết càng dễ phát hiện injection”

Không. Raw logs có thể làm lộ PII/secrets và tạo log forging/high-cardinality DoS.

### “Tắt XXE đồng nghĩa XPath expression an toàn”

Không. Parser và evaluator có ranh giới riêng.

### “Một security scanner PASS nghĩa là đã review xong”

Không. Tool chỉ thấy một phần config/source/sink; manual review và behavioral tests vẫn cần.

## 79. Checklist Secure configuration review

- [ ] Framework, runtime, parser, middleware và phiên bản được ghi rõ.
- [ ] Threat model cho ingress, parser, authz, interpreter, output và tool sink.
- [ ] Có danh mục source-of-truth và effective config.
- [ ] Đã xác minh thứ tự override giữa code/config/env/CLI/platform.
- [ ] Mọi environment có security-critical defaults hoặc fail-fast.
- [ ] Production debug/error detail được vô hiệu hóa an toàn.
- [ ] Không secrets plaintext trong source/config; secret store/rotation đúng.
- [ ] API ingress có request/header/body size limits.
- [ ] Compressed/decoded input và nested parsers có budget riêng.
- [ ] Content-Type/charset và unsupported-format behavior rõ.
- [ ] JSON runtime schema reject wrong type/unknown fields theo contract.
- [ ] Duplicate security-critical JSON keys có policy tại raw parsing boundary.
- [ ] Không spread raw JSON filter/object vào NoSQL/ORM.
- [ ] Dynamic SQL identifiers/sort fields dùng server-owned mapping.
- [ ] SQL scalar values được parameterize ở driver/query API.
- [ ] ORM raw/native queries có review riêng.
- [ ] DB runtime role có quyền tối thiểu, migration role tách riêng.
- [ ] DB connection pool/RLS tenant state không leak giữa requests.
- [ ] LDAP/XPath expressions dùng safe builder/variables đúng grammar.
- [ ] XML parser xử lý DTD/external entity/XInclude theo policy.
- [ ] Unsafe type metadata/deserialization bị giới hạn.
- [ ] Template source trusted; autoescape đúng context; không raw HTML bypass tùy ý.
- [ ] Browser DOM uses safe text APIs cho plain text.
- [ ] CSP/Trusted Types/headers là defense-in-depth, không thay escaping.
- [ ] Redirect/header/filename APIs structured; CR/LF control validation.
- [ ] URL fetch kiểm origin, scheme, IP, redirect và network egress.
- [ ] Uploaded filename không làm filesystem storage path.
- [ ] Archive extraction/path handling có containment và quotas.
- [ ] CLI executable/argv/operands có allowlist và least privilege.
- [ ] Regex input/pattern resource budgets đã được test.
- [ ] WebSocket/gRPC/GraphQL có state/message/complexity limits và authz.
- [ ] AI/LLM tool actions có verified principal/action/resource guard.
- [ ] CORS không được dùng thay authz; CSRF theo browser auth model.
- [ ] Cookies/sessions/TLS/proxy trust khớp deployment topology.
- [ ] Host/origin controls không tin header từ untrusted clients.
- [ ] URL path canonicalization giữa gateway/router/backend thống nhất.
- [ ] Cache-hit/private resource path có authz/tenant scoping.
- [ ] Policy errors/timeout trả no protected side effect, không fail-open.
- [ ] Exception path không fallback raw SQL/HTML/NoSQL/CLI.
- [ ] Logs, metrics, error responses không chứa raw secrets/PII.
- [ ] Audit events có provenance và bounded labels.
- [ ] Có telemetry health/ingest lag/drop alerts.
- [ ] Cấu hình running replicas/regions được so với source-of-truth.
- [ ] Parser/framework upgrades có review changed defaults.
- [ ] CI config lint/policy-as-code có test bypass và exception expiry.
- [ ] Có valid-request tests, negative-input tests và authz tests.
- [ ] Security tests kiểm DB/job/file/network side effects, không chỉ HTTP status.
- [ ] Có property/fuzz tests cho parser differences trong sandbox.
- [ ] Có canary/rollout/rollback strategy và deployment markers.
- [ ] Có incident runbook không mở rộng quyền để giảm error rate.
- [ ] Finding mô tả source→sink, setting, effective behavior và remediation.
- [ ] Không tuyên bố QA học thuật hoặc production validation khi mới hoàn thành bản thảo.

## 80. Tổng kết

**Secure configuration review** là việc bảo đảm những cài đặt đang thực thi trong **framework, middleware, thư viện, proxy, database và deployment** cùng thực hiện một chính sách xử lý dữ liệu và quyền rõ ràng.

Sáu nguyên tắc quan trọng nhất:

1. **Review effective config, không chỉ file.** Version, precedence, environment, flags và running replicas đều có thể đổi hành vi.
2. **Bắt đầu từ trust boundaries.** Raw bytes đi qua parsers/normalization/validators/authorization trước khi tới SQL, NoSQL, XML, CLI, template, browser hoặc tool.
3. **Không lẫn lộn controls.** Strict parser không thay SQL parameterization; autoescape không thay URL validation; authentication không thay per-resource authorization.
4. **Fail closed và least privilege.** Nếu không xác minh được policy/config cần thiết, đừng thực hiện protected action; giữ quyền DB/OS/network ở mức tối thiểu.
5. **Kiểm bằng hành vi và side effects.** Có positive/negative tests, kiểm canonical resource, DB/queue/file/tool calls, telemetry privacy và cross-environment drift.
6. **Quản lý vòng đời cấu hình.** Version, review, test, canary, rollout, monitoring, rollback và postmortem giúp chống regression hoặc cấu hình lệch ở production.

Một chu trình có thể áp dụng:

```text
Threat model and protected invariants
   → map actual framework/deployment config
   → resolve precedence and runtime effective state
   → review source/transform/sink boundaries
   → test normal, invalid, denied and outage paths
   → verify authorization and side effects
   → deploy with approval, canary and monitoring
   → detect drift and retain regression tests
```

Mục tiêu không phải bật càng nhiều security flags càng tốt, mà là **chứng minh cấu hình đang có hiệu lực thực sự giữ dữ liệu không tin cậy ở vai trò dữ liệu, không cấp quyền ngoài ý muốn, không mở rộng điểm thực thi và không tạo đường đi không an toàn trong lúc xảy ra lỗi**.

