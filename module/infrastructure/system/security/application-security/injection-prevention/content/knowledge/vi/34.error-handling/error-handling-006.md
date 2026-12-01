# Fail closed: xử lý lỗi theo hướng không mở quyền, không thực thi hành động nguy hiểm

> **Chương:** Error handling  
> **Bài học:** Fail closed  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, với tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **fail closed**, **fail open**, **fail safe** và **deny by default** theo quyết định bảo mật.
2. Xác định “trạng thái an toàn” khi lỗi xảy ra ở validation, authentication, authorization, policy engine, parser, database, audit/queue hoặc downstream service.
3. Phân biệt **lỗi kỹ thuật** với **quyết định từ chối hợp lệ**, và không vô tình cấp quyền qua exception/catch/fallback.
4. Biết đặt security gate **trước side effects**, thực hiện transaction rollback/cancellation và kiểm soát tác vụ bất đồng bộ.
5. Thiết kế một kết quả policy dạng **Permit / Deny / Indeterminate**; xử lý `Indeterminate` bằng từ chối tại điểm enforcement khi không có quyền đã được chứng minh.
6. Trả HTTP error nhất quán mà không để lộ stack trace, query text, PII hoặc nội bộ policy.
7. Biết những ngoại lệ có chủ đích: static public content, health readiness, emergency operations, circuit breaker và cache read-only có chính sách riêng.
8. Viết ví dụ an toàn với Python/FastAPI, Node.js/Express, Java/Spring, Go và PostgreSQL.
9. Kiểm thử khi policy/DB/network không sẵn sàng, validation lỗi, timeout, race, partial commit, retry, DLQ và sai lệch giữa các tầng.
10. Đánh giá trade-off giữa **confidentiality/integrity và availability** mà không tuyên bố “fail closed” có nghĩa là mọi request phải trả `403` khi có sự cố.

## 1. Fail closed là gì?

**Fail closed** là một nguyên tắc thiết kế: **khi một thành phần bảo mật không thể xác nhận rằng thao tác được phép, hệ thống không tự động coi thao tác đó là được phép**.

Ví dụ: một ứng dụng chỉ được trả dữ liệu tài khoản sau khi xác minh người gọi và quyền đối với tài khoản. Nếu authorization service timeout, hành vi an toàn với dữ liệu được bảo vệ là **không trả dữ liệu**, thay vì giả định rằng user có quyền.

```text
Yêu cầu đọc dữ liệu nhạy cảm
             |
             v
       Authorization?
          /       \
       Permit    Deny / Unknown / Error
         |               |
         v               v
  Có thể tiếp tục      Không tiết lộ dữ liệu
  theo điều kiện       lỗi được xử lý có kiểm soát
```

**Không có bằng chứng “được phép” không được biến thành “được phép”.** Tuy vậy, điều này không nhất thiết có nghĩa hệ thống ngừng mọi chức năng: có thể vẫn phục vụ nội dung công khai hoặc trạng thái read-only có policy rõ.

## 2. Fail closed khác fail open thế nào?

| Tiêu chí | Fail closed | Fail open |
|---|---|---|
| Khi security decision không khả dụng | Không cho thao tác được bảo vệ | Tiếp tục cho phép theo fallback |
| Bảo vệ confidentiality/integrity | Thường mạnh hơn với hành động đặc quyền | Có nguy cơ mở quyền ngoài ý định |
| Tác động availability | Có thể từ chối request hợp lệ trong outage | Có thể duy trì dịch vụ |
| Dùng phù hợp | Authn/authz, dữ liệu nhạy cảm, thay quyền, thanh toán, lệnh điều khiển | Chức năng thật sự công khai/ít rủi ro, nếu được phê duyệt |
| Yêu cầu vận hành | Observability, error classification, bounded retry, rollback | Chứng minh rủi ro chấp nhận được, audit, time-bound exception |
| Phân biệt lỗi | Deny vs indeterminate, không mask thành `403` mọi lúc | Không tự biến mọi exception thành allow |

Ví dụ chính sách không an toàn:

```python
try:
    allowed = policy_service.is_allowed(user, action, resource)
except Exception:
    allowed = True  # Fail open ngoài ý muốn.

if allowed:
    perform_sensitive_action()
```

Đúng hơn: **chỉ tiếp tục khi có một quyết định permit hợp lệ, có nguồn đáng tin và còn hiệu lực**.

## 3. Fail safe, fail secure, fail closed và availability

Các thuật ngữ có ngữ cảnh khác nhau:

- **Fail closed / fail secure:** ưu tiên không cấp quyền truy cập hay thực hiện hành động được bảo vệ nếu không xác minh được điều kiện an toàn.
- **Fail open:** cho luồng tiếp tục dù một kiểm soát không hoạt động; đôi khi chấp nhận được cho tính năng không nhạy cảm sau threat assessment.
- **Fail safe:** đưa hệ thống về trạng thái ít gây hại nhất; trong hệ thống vật lý, trạng thái an toàn cho tính mạng có thể là **mở cửa thoát hiểm**, trái với cách hiểu máy móc “mọi thứ phải khóa”.
- **Deny by default:** không có grant rõ thì không có quyền; là policy nền tảng kể cả khi không có exception.
- **Graceful degradation:** giữ chức năng thật sự an toàn khi một dependency lỗi, ví dụ ngừng chức năng ghi nhưng vẫn hiển thị nội dung công khai có sẵn.

Điểm quan trọng: **“closed” là trạng thái bảo mật của hành động**, không nhất thiết là “đóng mọi kết nối”, “trả cùng một HTTP status”, hoặc “phá hủy hệ thống khi lỗi”.

## 4. Fail closed trong mô hình phòng ngừa injection

```text
External input
      |
      v
Bounded parsing / decoding
      |
      v
Strict schema and type validation
      |
      v
Authorization and capability checks
      |
      v
Build server-owned query/template/command
      |
      v
Execute with least privilege
      |
      v
Transaction commit / bounded side effects
      |
      v
Context-aware output encoding
```

Mỗi **security-critical gate** phải có invariant:

> Nếu không xác minh được điều kiện bắt buộc của bước đó, không đi tiếp tới sink hoặc side effect cần điều kiện ấy.

Ví dụ:

- Input validation lỗi → không dùng raw JSON làm NoSQL filter.
- Policy engine timeout → không mặc định cho query bảng bí mật.
- SQL preparation/parameter binding lỗi → **không fallback** sang string concatenation.
- Sanitizer HTML lỗi → không render raw HTML như “phương án dự phòng”.
- Kết nối audit sink lỗi với tác vụ được yêu cầu audit bắt buộc trước commit → xử lý theo chính sách fail-closed đã định.
- DNS/IP destination check lỗi → không gửi HTTP request tới URL không được xác minh.
- Tool authorization trong agent lỗi → không gọi tool có hiệu lực ngoài.

## 5. Quyết định bảo mật không chỉ là boolean

Một security gate đơn giản thường dùng `true/false`, nhưng thực tế có ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi ở enforcement |
|---|---|---|
| **Permit** | Đủ bằng chứng cho phép theo policy | Tiếp tục đúng capability/resource |
| **Deny** | Policy xác định không có quyền | Không thực hiện, thường 403/404 |
| **Indeterminate** | Không đưa ra được quyết định do timeout/lỗi/missing context | Không thực hiện; thường lỗi dịch vụ 503/5xx thích hợp |

Điểm cần tránh:

```text
PDP returns no response
       |
       v
Application treats null as "not denied"
       |
       v
Action executes
```

Một **Indeterminate** không được coi là **Permit**. Nhưng nên phân biệt Indeterminate với Deny trong telemetry, error metrics và retry policy. Một outage của policy engine không phải bằng chứng người dùng cố truy cập trái phép.

## 6. Fail closed không có nghĩa trả 403 cho mọi lỗi

HTTP response cần phản ánh **loại sự cố** và API contract:

| Sự kiện | Gợi ý HTTP | Lưu ý |
|---|---|---|
| JSON sai syntax | `400 Bad Request` | Không gọi business sink |
| Schema/type invalid | `400` hoặc `422` | Phụ thuộc API convention |
| Chưa đăng nhập/credentials thiếu | `401 Unauthorized` | Authentication contract |
| Đã xác thực nhưng không có quyền | `403 Forbidden` hoặc `404 Not Found` | Giảm resource enumeration khi phù hợp |
| Resource không tồn tại hoặc ngoài scope | `404` theo policy | Không tiết lộ resource existence |
| Request vượt byte limit | `413 Content Too Large` | Reject trước parse sâu |
| Rate limit vượt | `429 Too Many Requests` | Không bypass enforcement |
| Policy engine không sẵn sàng | `503 Service Unavailable` | **Không thực hiện action**; có thể Retry-After |
| Internal invariant failure | `500 Internal Server Error` | Không tiếp tục với dữ liệu chưa tin |
| Downstream timeout | `502/503/504` tùy vai trò gateway/service | Không tự cho phép hành động |

Một request đã bị authorization từ chối là **Deny**; một request mà authorization service không phản hồi là **Indeterminate**. Hai trường hợp có thể cùng **không thực thi thao tác**, nhưng cần phân biệt để khách hàng và vận hành hiểu đúng.

## 7. Threat model: những điểm dễ fail open

Các bề mặt thường có lỗi logic:

1. `catch` exception rồi đặt `isAuthorized = true`.
2. Thư viện security trả `null`/`undefined` nhưng code chỉ kiểm tra `decision !== false`.
3. Quên gọi validator trước ORM update.
4. Validator timeout → dùng raw input làm fallback.
5. Không parse được JWT/claims → coi anonymous là user có quyền vì role mặc định.
6. Rule WAF/feature flag lỗi → bỏ qua tất cả validation.
7. DB permission error → chạy query bằng privileged service account.
8. Query builder không hỗ trợ filter → nối raw string.
9. Sanitize/escape error → render raw HTML.
10. Queue consumer nhận poison message → bỏ validation để “thông hàng”.
11. Cache authorization “allow” được dùng sai tenant/resource/version hoặc quá hạn.
12. Background task đã được enqueue **trước** khi policy check hoàn thành.
13. GraphQL batch validation lỗi ở một phần tử → thực thi toàn batch.
14. Agent/tool policy timeout → cho model tự gọi công cụ có quyền cao.

## 8. Error handling phải có phạm vi và chủ sở hữu

Một sơ đồ quyết định:

```mermaid
flowchart TD
    A[Request tới security gate] --> B{Input đủ điều kiện parse?}
    B -- Không --> R[Reject: không side effect]
    B -- Có --> C{Policy engine trả quyết định?}
    C -- Permit --> D{Resource và action đúng scope?}
    C -- Deny --> R
    C -- Lỗi / timeout / Unknown --> S[Không thực thi: báo sự cố dependency]
    D -- Không --> R
    D -- Có --> E[Thực thi với quyền tối thiểu]
    E --> F{Transaction thành công?}
    F -- Có --> G[Commit và trả kết quả]
    F -- Không --> H[Rollback hoặc trạng thái xác minh lại]
```

**Gate nào chịu trách nhiệm deny?** Trong kiến trúc có gateway và service:

- Gateway có thể reject syntax/body size/anonymous request.
- Service vẫn phải thực hiện **domain authorization** theo resource thật.
- Database dùng role/RLS làm defense-in-depth.
- Worker/consumer kiểm tra nguồn message và policy của tác vụ; không tin rằng “đã qua gateway”.
- UI không được làm nguồn enforcement duy nhất.

Một “fail closed” ở gateway không bảo vệ một queue consumer trực tiếp nhận message từ nguồn khác nếu worker thiếu gate riêng.

## 9. Thứ tự validation, authorization và side effect

Một invariant tối thiểu:

```text
Before side effect:
  inputParsedAndValidated == true
  principalVerified == true
  capabilityAuthorized == true
  targetResourceResolved == true
  businessPreconditionsSatisfied == true
```

Một số việc có thể diễn ra sớm để tối ưu hoặc giảm enumeration (ví dụ authenticate trước parse body sâu), nhưng **không ghi tiền, gửi email, tạo job hay đổi DB state khi một điều kiện bắt buộc còn không xác định**.

Đặc biệt, không làm:

```javascript
// Lỗi: enqueue trước, authorize sau.
const job = await queue.add("export", req.body);
const allowed = await authorize(req.user, "export", req.body);
if (!allowed) throw new Error("Forbidden");
```

Ngay cả khi request trả 403, job có thể đã chạy. **Fail closed phải kiểm cả effects**, không chỉ HTTP status.

## 10. Authentication failure: không suy đoán danh tính

Các tình huống:

- Token thiếu, malformed, signature invalid.
- JWT issuer/audience/expiry không hợp lệ.
- JWK key provider timeout.
- Session store không truy vấn được.
- API key lookup thất bại.
- Identity provider trả lỗi 5xx.
- Mutual TLS peer certificate không xác minh được.

Quy tắc:

1. Không fallback thành privileged anonymous account.
2. Không lấy `userId` từ request body/header làm identity thay token đã lỗi.
3. Chỉ chấp nhận token/claims nếu cryptographic verification và policy checks hoàn tất.
4. Nếu key/identity provider không sẵn sàng, sử dụng **chỉ** một cache policy được phê duyệt: signature trust, TTL, revocation và key-rotation semantics phải rõ.
5. Nếu không thể xác minh identity theo policy, không cấp protected access.
6. Phân biệt `401` do token invalid với `503` do authentication backend outage theo API threat model.

## 11. Authorization failure: không đồng nghĩa internal error

Giả sử user A cố sửa đơn hàng thuộc user B.

```text
Authenticated A
  -> order B resolved or scoped lookup
  -> policy says Deny
  -> No update
  -> 403/404 according to resource policy
```

Đó là **hoạt động bình thường của enforcement**, không phải service crash.

Không nên:

- Ném exception generic rồi catch thành `200 OK` với `{"updated":false}` nếu client thực sự cần biết authorization failed.
- Trả thông tin chi tiết “đơn hàng thuộc B” khiến lộ existence/ownership.
- Chạy một phần update trước rồi mới nhận ra B không có quyền.
- Retry Deny như transient outage.
- Log toàn bộ tài liệu nhạy cảm để debug `isAllowed`.

**Fail closed bao gồm denial đúng và denial do không thể xác minh; nhưng telemetry và retry semantics khác nhau.**

## 12. Validation error: dữ liệu lỗi không được chuyển tiếp

Một JSON API có thể nhận:

```json
{
  "filter": {
    "status": "open"
  }
}
```

Nếu `filter` có nested fields ngoài DSL, hành vi đúng là reject hoặc xử lý theo một **strictly defined normalization policy**, không dùng raw filter như một NoSQL query.

Anti-pattern:

```javascript
let filter = req.body.filter;

try {
  filter = validateFilter(req.body.filter);
} catch (error) {
  // "Để không gián đoạn", vẫn dùng raw filter.
}

return collection.find(filter).toArray();
```

Fail-closed design:

```javascript
const filter = validateFilter(req.body.filter); // Throws on invalid.
const query = {
  tenantId: req.authenticatedTenantId,
  status: filter.status
};

return collection.find(query).limit(100).toArray();
```

**Chỉ dùng validated typed DTO và server-owned query structure**, không dùng raw object nếu validator thất bại.

## 13. Parser errors: không thử parser nguy hiểm làm fallback

Một ứng dụng hỗ trợ JSON cho API, nhưng nếu parse thất bại lại thử formats khác:

```text
JSON parser rejects
    |
    v
Try YAML with arbitrary tags
    |
    v
Try native object deserializer
    |
    v
Unexpected code/object construction
```

Đây là fail-open-by-fallback về grammar và capabilities.

Quy tắc:

- Mỗi endpoint có **explicit content-type/format contract**.
- Invalid JSON bị reject, không chuyển sang `eval`, `pickle`, unsafe YAML hoặc custom template parser.
- XML không bật DTD/external entities chỉ để xử lý một file lỗi.
- Parser/decompressor có bytes/depth/node limits.
- Error responses không tiết lộ parser internal file paths hay stack trace.
- Hệ thống xử lý unknown content type bằng `415 Unsupported Media Type` khi phù hợp.
- Không mở rộng grammar ngầm khi backend dùng version khác gateway.

## 14. SQL error: không chuyển sang chuỗi nối thủ công

Anti-pattern cần loại bỏ:

```python
try:
    cursor.execute(
        "SELECT id FROM orders WHERE id = %s",
        (order_id,)
    )
except DatabaseError:
    cursor.execute(
        "SELECT id FROM orders WHERE id = '" + order_id + "'"
    )
```

Code trên làm mất **ranh giới tham số hóa** đúng lúc driver/query gặp lỗi.

Thay vào đó:

- Xác định lỗi thuộc connection, syntax, type, schema, permission, timeout hay constraint.
- Không trả dữ liệu nếu query không được xác minh là đúng.
- Không chạy lại bằng admin role.
- Không thay prepared statement bằng raw SQL.
- Rollback khi transaction lỗi.
- Retry **chỉ** khi có lỗi tạm đã phân loại và hành động idempotent/transaction-safe.
- Ghi sự kiện theo error code/statement identifier, không log secrets hoặc raw SQL parameters.
- Giữ least privilege ngay cả ở recovery path.

**“Cho chạy bằng cách nào đó” không phải yêu cầu quan trọng hơn data/control separation.**

## 15. NoSQL error: không bỏ query schema khi driver từ chối

Một NoSQL database có thể reject query vì kiểu dữ liệu, selector hoặc syntax không hợp lệ.

Nếu ứng dụng khôi phục bằng:

```javascript
// Sai: query builder đã báo lỗi nên dùng raw filter.
return collection.find(req.body.filter).toArray();
```

thì caller có thể điều khiển toán tử query ngoài policy.

Thiết kế tốt:

1. Parse body với byte/depth limits.
2. Validate typed DSL.
3. Server tạo query operators/field names.
4. Authorize tenant/resource scope.
5. Execute với quyền database hạn chế.
6. Khi query lỗi: trả lỗi phù hợp, không fallback raw.
7. Bảo vệ error/log output.
8. Nếu cần degraded read-only mode, chỉ dùng **server-controlled preapproved query** có resource scope rõ.

## 16. Template rendering error: không xuất HTML thô

Một template HTML cần hiển thị tên người dùng. Nếu safe renderer lỗi:

```javascript
// Anti-pattern: fallback raw HTML.
try {
  return renderSafePage({ username });
} catch {
  return "<h1>Xin chào " + username + "</h1>";
}
```

Fallback vừa mất template escaping vừa tạo đường XSS.

Thay vào đó:

- Trả một **static generic error page** do code sở hữu, không nhúng raw input.
- Hoặc trả JSON error theo media contract.
- Không chuyển text thành HTML source vì sanitizer/template engine thất bại.
- Nếu render rich HTML sanitizer thất bại, có thể **hiển thị dưới dạng text** qua safe DOM/template text escaping, nếu business chấp nhận và semantics rõ; không render raw HTML.
- CSP/Trusted Types chỉ là defense-in-depth, không biến fallback raw thành an toàn.

## 17. Output encoding errors và response đã gửi một phần

Output encoding có thể lỗi vì:

- Object chứa cycle hoặc unsupported type.
- Custom getter/serializer ném exception.
- Unicode/transcoding lỗi.
- Stream bị ngắt giữa JSON array.
- Template helper không serializable.
- Response buffer/network lỗi.

Đặc biệt, khi HTTP headers/body **đã được gửi**, handler không thể đơn giản đổi status thành 500 và gửi một JSON error hoàn chỉnh.

Phương án:

- Với response nhỏ, serialize response DTO thành buffer **trước khi commit headers**, có size cap.
- Với streaming, định nghĩa framing/protocol, cancellation và cách client phát hiện incomplete transfer.
- Không “cứ nối tiếp `]}`” để giả vờ JSON hoàn chỉnh khi stream đã lỗi.
- Không fallback sang raw string serialization/HTML concatenation.
- Server logs có lỗi bounded/redacted; client phải phân biệt partial response.
- Tránh side effect không thể rollback gắn với một response có thể lỗi giữa chừng, hoặc dùng idempotency/status endpoint.

**Fail closed ở output là không làm lộ dữ liệu chưa được encode hoặc chưa được authorize**, không phải cam kết mọi network write có thể rollback.

## 18. Exception scope: catch đúng loại lỗi

Một khối `catch (Exception)` quá rộng có thể nuốt lỗi lập trình:

```python
try:
    return process_request()
except Exception:
    return {"ok": True}
```

Ngoài việc sai về security, nó làm mất observability và tạo response không phản ánh thực tế.

Nên:

- Catch lỗi validation để trả 4xx.
- Catch lỗi authentication/authorization với lớp lỗi tường minh.
- Catch timeout/dependency unavailable để trả 503/5xx.
- Để unexpected error được handler trung tâm ghi nhận redacted và trả 500.
- Không bắt `BaseException` (Python) hay các fatal process errors một cách bừa bãi.
- Không catch mọi lỗi rồi tiếp tục luồng có side effect.
- Có allowlist error codes gửi client, không dùng raw exception message.

**Một lỗi runtime bất ngờ là dấu hiệu không biết hệ thống đang ở trạng thái nào; không thể mặc định Permit.**

## 19. Transaction boundary: rollback thay vì tiếp tục trong trạng thái nửa vời

Ví dụ nghiệp vụ chuyển tiền:

```text
Authorize transfer
    |
    v
BEGIN TRANSACTION
    |
    +--> Verify account ownership & balance
    |
    +--> Debit source
    |
    +--> Credit destination
    |
    +--> Persist transfer record
    |
    v
COMMIT
```

Nếu bước credit lỗi, phải **rollback** toàn transaction nếu database/flow hỗ trợ nguyên tử. Không trả `success` chỉ vì debit đã chạy một câu SQL.

Nhưng transaction không tự bao phủ:

- Email đã gửi.
- API thanh toán ở một bên thứ ba.
- Message đã enqueue ngoài database transaction.
- File đã ghi.
- Network request tới service khác.

Với side effects ngoài DB, cần **outbox, saga/compensation, idempotency** và trạng thái nghiệp vụ được thiết kế trước.

**Fail closed là không công bố/thực hiện hành động chưa được cho phép; atomicity và consistency là lớp cần bổ sung để lỗi không làm dở dang thao tác.**

## 20. PostgreSQL: transaction bị lỗi không nên tự chạy lại với quyền cao

Một transaction có thể bị abort vì constraint, timeout, permission hoặc syntax error.

Ví dụ minh họa:

```sql
BEGIN;

UPDATE app.orders
SET status = 'paid'
WHERE id = $1
  AND tenant_id = $2;

-- Nếu có lỗi bắt buộc rollback trong transaction:
ROLLBACK;
```

`$1` và `$2` là placeholders do driver bind; không nối từ request vào SQL text.

Ứng dụng cần:

1. Bắt lỗi theo DB driver và transaction boundary.
2. Không commit khi điều kiện nghiệp vụ/authorization thất bại.
3. Không tự đổi `tenant_id` thành null hoặc bỏ điều kiện để query “chạy được”.
4. Không chuyển sang superuser DB role.
5. Không chạy lại bằng dynamic SQL unsafe.
6. Khi DB connection bị hỏng, đưa nó ra khỏi pool đúng cách.
7. Phân loại retryable errors và hạn chế retries nếu action idempotent.

Trong PostgreSQL, sau một statement error, transaction thường ở trạng thái aborted cho tới rollback/savepoint xử lý đúng. **Đừng giả định catch exception trong application giúp transaction tự phục hồi**.

## 21. Lỗi ở stored procedure và trigger

Stored procedure/trigger có thể dùng definer rights, SQL dynamic hoặc thực hiện update trên nhiều bảng.

Fail-closed expectations:

- Exception từ procedure không được nuốt để caller tin thao tác đã thành công.
- Nếu procedure kiểm tra quyền nội bộ lỗi, nó không được chạy với quyền rộng hơn.
- Dynamic SQL construction không được chuyển từ bind sang concatenation.
- Security-definer routines có search path/schema resolution an toàn và quyền tối thiểu.
- Trigger failures có behavior rõ: rollback hay reject theo DB semantics và business policy.
- Out-of-band side effects từ extension/procedure cần audit và rollback/compensation riêng.
- DDL/GRANT/REVOKE có change-control và database audit.

**Có stored procedure không có nghĩa fail closed mặc định ở tất cả error paths**. Cần review implementation, exception handlers và permissions.

## 22. Fail-closed policy theo action và resource

Một policy engine có thể quyết định:

```json
{
  "subject": "user-42",
  "action": "orders.read",
  "resource": "order-99",
  "tenant": "tenant-7"
}
```

Những trường trên chỉ là **mẫu request nội bộ**. `subject`, `tenant` phải xuất phát từ identity đã xác thực, không nhận thẳng từ client.

Policy decision phải được ràng buộc với:

- Subject/roles/permissions.
- **Action chính xác**, ví dụ read khác update/delete.
- Resource ID hoặc collection scope.
- Tenant/organization.
- Policy version.
- Environmental context có policy (time/IP/device risk).
- Expiry/cache TTL của decision khi có.
- Obligations/conditions, ví dụ redact fields hoặc require MFA.

**Permit cho `orders.read` không suy ra Permit cho `orders.export_all`**. Nếu policy chỉ trả boolean không có scope, cần có enforcement tầng ứng dụng bảo đảm scope khác được kiểm tra.

## 23. “Default allow” trong ACL là fail open từ thiết kế

Một policy có dạng:

```text
if explicitDeny:
    reject
else:
    allow
```

là nguy hiểm cho tài nguyên nhạy cảm khi không có rule nào khớp, role mapping lỗi hoặc policy bundle rỗng.

Thiết kế an toàn:

```text
if explicitPermit AND constraintsSatisfied:
    allow
else:
    deny or unavailable (no execution)
```

Điểm cần nhớ:

- `Deny` và `Indeterminate` khác nhau về telemetry, nhưng đều không tạo quyền mới.
- Explicit permit có phạm vi và expiry.
- Không coi một policy bundle không load được là danh sách rule trống rồi default allow.
- Policy rollout có test khi rule missing/unknown action.
- Nếu có “public read”, đó phải là **permit rõ ràng cho public resources**, không phải fallback chung.
- Tenant và resource IDs cần được resolve/trusted.

## 24. Kế hoạch degradation: từ chối cái gì, vẫn phục vụ cái gì?

Một hệ thống gặp outage của authorization dependency có thể dùng:

| Chức năng | Phương án khi không xác minh được quyền | Lý do |
|---|---|---|
| Xem dữ liệu cá nhân | Không tiết lộ dữ liệu | Confidentiality |
| Sửa role/đổi mật khẩu | Không thực hiện | Integrity |
| Giao dịch tài chính | Không tạo giao dịch mới khi security gate unavailable | Bảo toàn tiền/quyền |
| Public static content | Có thể tiếp tục phục vụ | Không yêu cầu user-specific permit |
| Public cached documentation | Có thể phục vụ từ cache đáng tin có cache policy phù hợp | Được phân loại công khai |
| Authenticated dashboard | Có thể hiển thị shell generic, không có private data | UX nhưng không mở quyền |
| Offline drafts local-only | Có thể lưu **cục bộ** theo policy mà không đồng bộ server | Không tạo privileged side effect |
| Operator break-glass | Chỉ qua cơ chế được phê duyệt riêng, MFA/audit/time-bound | Exception có kiểm soát |
| Health endpoint | Có thể báo **unready** thay vì lộ data | Không biến outage thành Permit |

Đây là **policy mẫu**, phải phù hợp threat model. Từ chối mọi thao tác kể cả tác vụ khôi phục hệ thống có thể gây hại cho availability hoặc an toàn vật lý; hãy thiết kế emergency path riêng thay vì bật global fail-open.

## 25. Python: kiểu kết quả policy có ba trạng thái

Một API policy rõ ràng hơn boolean:

```python
from dataclasses import dataclass
from enum import Enum

class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    INDETERMINATE = "indeterminate"

@dataclass(frozen=True)
class PolicyResult:
    decision: Decision
    policy_version: str | None = None
    reason_code: str | None = None

def enforce_policy(result: PolicyResult) -> None:
    if result.decision is Decision.PERMIT:
        return

    if result.decision is Decision.DENY:
        raise PermissionError("ACCESS_DENIED")

    # Mọi trường hợp không chứng minh Permit đều dừng.
    raise RuntimeError("POLICY_UNAVAILABLE")
```

Trong production, policy engine cần trả decision cùng scope và provenance, không chỉ enum. Nhưng ví dụ làm rõ:

- `Deny` là kết luận policy.
- `Indeterminate` là trạng thái không thể đánh giá.
- Không viết `if result.decision != DENY: proceed`.
- Unknown/invalid enum values phải bị parser/adapter reject.
- Phân biệt lỗi gửi client (403 vs 503), nhưng cả hai đều **không thực hiện action**.
- Không để caller tự xây `PolicyResult(PERMIT)` từ raw request.

## 26. Python: bắt lỗi dependency mà không nuốt decision

Một wrapper policy service:

```python
import asyncio

async def evaluate_safe(policy_client, subject, action, resource):
    try:
        # Client/SDK chịu trách nhiệm xác thực response,
        # timeout, TLS và schema.
        result = await asyncio.wait_for(
            policy_client.evaluate(
                subject=subject,
                action=action,
                resource=resource
            ),
            timeout=0.5
        )
    except (asyncio.TimeoutError, ConnectionError):
        return PolicyResult(
            decision=Decision.INDETERMINATE,
            reason_code="POLICY_DEPENDENCY_UNAVAILABLE"
        )

    if not isinstance(result, PolicyResult):
        return PolicyResult(
            decision=Decision.INDETERMINATE,
            reason_code="INVALID_POLICY_RESPONSE"
        )

    return result
```

**Ví dụ minh họa:** một SDK thực tế có thể ném loại timeout/network exception khác; adapter phải phân loại theo thư viện đang dùng. Không bắt mọi exception rồi trả Permit.

Đặc biệt:

- Một policy client trả một object có trường `decision="permit"` từ nguồn không tin là chưa đủ: xác minh response schema/identity/scope.
- `asyncio.wait_for` có thể phát cancellation cho coroutine, nhưng **không thể cam kết dừng mọi tác vụ độc lập bên ngoài**, ví dụ một HTTP request đã được gửi hoặc một remote tool đang chạy.
- Timeout của policy dependency không thay việc đặt overall request deadline.
- Nếu trả `INDETERMINATE`, caller phải gọi `enforce_policy` trước side effect.
- Không log raw subject/resource data nếu policy privacy yêu cầu pseudonymization.

## 27. FastAPI: dùng dependency để từ chối trước handler

Ví dụ FastAPI có một dependency authorization:

```python
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, Path

app = FastAPI()

async def require_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    result = await evaluate_safe(
        policy_client,
        principal.subject_id,
        "orders.read",
        order_id
    )

    if result.decision is Decision.DENY:
        raise HTTPException(
            status_code=403,
            detail={"code": "ACCESS_DENIED"}
        )

    if result.decision is not Decision.PERMIT:
        raise HTTPException(
            status_code=503,
            detail={"code": "POLICY_UNAVAILABLE"}
        )

    return principal

@app.get("/api/orders/{order_id}")
async def get_order(
    order_id: str,
    principal = Depends(require_order_read)
):
    return await load_scoped_order(
        principal=principal,
        order_id=order_id
    )
```

`current_authenticated_principal`, `policy_client`, `load_scoped_order` là ứng dụng-specific dependencies giả định.

`Path(...)` giúp FastAPI lấy đúng resource ID từ route và kiểm tra giới hạn trước khi dependency quyết định quyền. Handler phải dùng **chính ID này** khi truy xuất tài nguyên; kiểm tra integration test để không có sự khác biệt giữa path ID đã authorize và ID được sử dụng.

Các lớp vẫn cần:

- Authenticate principal trước khi policy.
- Validate order ID và resource/tenant scope.
- Đảm bảo policy Permit áp đúng `order_id`/action, không là permit chung.
- Handler không query ngoài scope sau dependency.
- Có centralized safe exception handler và timeouts.
- Tests chứng minh dependency thực sự chặn gọi `load_scoped_order`.

## 28. FastAPI: phiên bản rõ ràng hơn với Path parameter

Một pattern minh bạch cho binding:

```python
from typing import Annotated
from fastapi import Path, Depends, HTTPException

async def authorize_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    result = await evaluate_safe(
        policy_client,
        principal.subject_id,
        "orders.read",
        order_id
    )

    if result.decision is Decision.DENY:
        raise HTTPException(403, detail={"code": "ACCESS_DENIED"})
    if result.decision is not Decision.PERMIT:
        raise HTTPException(503, detail={"code": "POLICY_UNAVAILABLE"})

    return principal

@app.get("/api/orders/{order_id}/detail")
async def order_detail(
    order_id: str,
    principal = Depends(authorize_order_read),
):
    # Policy must cover exactly this order ID;
    # resource lookup should also enforce tenant scope.
    return await load_scoped_order(principal, order_id)
```

Với endpoints có nhiều resources, route parameter validation và permission scope phải nhất quán. Đừng cho controller lấy một `order_id` khác từ query/body rồi dùng sau khi dependency đã authorize path ID.

**Authorization là predicate trên subject + action + resource**. Nếu bất kỳ thành phần nào được thay đổi sau check, phải đánh giá lại.

## 29. Node.js: middleware authorization không cho next khi lỗi

Một pattern Express:

```javascript
function requirePermission(action) {
  return async function permissionGuard(req, res, next) {
    try {
      const principal = req.authenticatedPrincipal;
      if (!principal) {
        return res.status(401).json({
          error: { code: "AUTH_REQUIRED" }
        });
      }

      const result = await policyClient.evaluate({
        subject: principal.id,
        action,
        resource: req.params.orderId,
        tenant: principal.tenantId
      });

      if (result?.decision === "permit") {
        return next();
      }

      if (result?.decision === "deny") {
        return res.status(403).json({
          error: { code: "ACCESS_DENIED" }
        });
      }

      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    } catch (error) {
      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    }
  };
}
```

`requirePermission` là **factory đồng bộ** trả về một **middleware bất đồng bộ**. Điều này quan trọng: Express cần nhận middleware function trực tiếp, không phải Promise do một factory `async` trả ra.

```javascript
app.get(
  "/api/orders/:orderId",
  authenticate,
  requirePermission("orders.read"),
  getOrderHandler
);
```

Khi dùng factory và middleware trong ứng dụng, luồng phải bảo đảm:

- `next()` **chỉ được gọi sau Permit**.
- Sau khi đã gửi response không gọi tiếp `next()`.
- `catch` không “next và hy vọng handler tiếp theo từ chối”.
- `req.params.orderId` phải là resource ID đã được schema/routing policy kiểm soát.
- Response body không chứa raw policy exception/stack.
- Adapter cần timeout/cancellation và xác minh result binding (request ID/action/resource).
- Test thực trên Express version và middleware composition của ứng dụng.

## 30. Node.js: inject dependency vào middleware factory

Một biến thể tách `policyClient` thành dependency thay vì dùng biến toàn cục:

```javascript
function orderReadGuard(policyClient) {
  return async (req, res, next) => {
    const principal = req.authenticatedPrincipal;

    if (!principal) {
      return res.status(401).json({
        error: { code: "AUTH_REQUIRED" }
      });
    }

    try {
      const decision = await policyClient.evaluate({
        subject: principal.id,
        action: "orders.read",
        resource: req.params.orderId,
        tenant: principal.tenantId
      });

      if (decision?.decision === "permit") {
        return next();
      }

      const denied = decision?.decision === "deny";
      return res.status(denied ? 403 : 503).json({
        error: {
          code: denied
            ? "ACCESS_DENIED"
            : "POLICY_UNAVAILABLE"
        }
      });
    } catch {
      return res.status(503).json({
        error: { code: "POLICY_UNAVAILABLE" }
      });
    }
  };
}
```

Đây vẫn là **application sketch**: policyClient phải có timeout, TLS, schema validation, request binding và trusted policy source. Một object `{"decision":"permit"}` trả từ một network endpoint không tin cậy không đủ để cấp quyền.

**Điều được kiểm thử không chỉ là HTTP 403/503** mà là handler sau middleware không được gọi khi Deny/Indeterminate.

## 31. Java/Spring: service-level authorization không mặc định permit

Một lớp service quản lý quyết định:

```java
enum Decision {
    PERMIT, DENY, INDETERMINATE
}

record PolicyResult(Decision decision) {}

final class AccessGuard {
    void requirePermit(PolicyResult result) {
        if (result == null ||
            result.decision() == null) {
            throw new PolicyUnavailableException();
        }

        switch (result.decision()) {
            case PERMIT -> { return; }
            case DENY -> throw new AccessDeniedException();
            case INDETERMINATE ->
                throw new PolicyUnavailableException();
        }
    }
}
```

`AccessDeniedException` và `PolicyUnavailableException` là **custom exceptions** được ứng dụng định nghĩa; không phải các class tự có trong Java standard library.

Nếu policy engine trả lỗi timeout, adapter tạo `INDETERMINATE` hoặc ném `PolicyUnavailableException`; không chuyển thành `PERMIT`.

Với Spring Security, nhiều cơ chế method-level `@PreAuthorize` và authorization managers có sẵn; phải cấu hình default-deny/matcher/order đúng và **kiểm thử mọi endpoints**, kể cả controller mới chưa được gắn annotation.

## 32. Spring Security: missing annotation hoặc rule không được thành public

Một hệ thống dùng method security có thể có:

```java
@PreAuthorize("hasAuthority('orders:read')")
public OrderDto getOrder(String orderId) {
    // Domain authorization for this order must still run.
}
```

Nhưng phải đánh giá:

- Một controller/route **không có annotation** có được default-deny bởi web security filter chain không?
- Security filter chain có match đầy đủ HTTP methods và paths không?
- Có wildcard permitAll quá rộng hoặc rule order sai không?
- HTTP OPTIONS/preflight có policy phù hợp, không thành route privileged.
- Method security có enabled/proxied đúng, không bị bypass do self-invocation hoặc non-managed object.
- @PreAuthorize role check không thay **per-object authorization**.
- Exception handlers không map AccessDenied thành Permit/success.
- Test trên version Spring Security thực vì matcher/defaults thay đổi giữa releases.

**Một annotation đúng trên một method không đủ chứng minh toàn bộ API fail closed khi route mới được thêm.**

## 33. Java/Spring: @Transactional và rollback

Một service:

```java
@Service
public class OrderService {
    private final OrderRepo repo;
    private final PolicyClient policy;

    @Transactional
    public void cancelOrder(UserPrincipal user, String id) {
        PolicyDecision decision =
            policy.check(user, "orders.cancel", id);

        if (decision != PolicyDecision.PERMIT) {
            throw new AccessDeniedException();
        }

        Order order = repo.findForTenant(user.tenantId(), id)
            .orElseThrow(ResourceNotFoundException::new);

        if (!order.canCancel()) {
            throw new InvalidStateException();
        }

        order.cancel();
        repo.save(order);
    }
}
```

Đây là **minh họa**; các types/repos/exceptions cần được định nghĩa và imports cấu hình thực.

Các caveats:

- Trong Spring, default `@Transactional` rollback cho unchecked exceptions/runtime errors; checked exceptions có thể cần `rollbackFor` hoặc cấu hình khác.
- Nếu policy check có network I/O trong transaction, giữ lock lâu có thể ảnh hưởng availability; cân nhắc authorize trước transaction, nhưng phải xử lý race và xác minh lại những invariants bảo mật phụ thuộc trạng thái transaction.
- Không cho policy client timeout trở thành `PERMIT`.
- DB query phải scope theo tenant, không tin request `tenantId`.
- Không gửi email/queue messages ngoài transaction trước commit mà không có outbox.
- Method phải chạy qua transactional proxy/transaction manager thực; self-invocation có thể làm annotation không hiệu lực.
- Exceptions phải được handler trung tâm chuyển thành status/code an toàn.

## 34. Go: error values rõ và không bỏ qua kết quả

Một guard minh họa:

```go
package security

import "errors"

var (
    ErrDenied = errors.New("access denied")
    ErrPolicyUnavailable = errors.New("policy unavailable")
)

type Decision int

const (
    Indeterminate Decision = iota
    Permit
    Deny
)

func RequirePermit(d Decision, err error) error {
    if err != nil {
        return ErrPolicyUnavailable
    }

    if d == Permit {
        return nil
    }

    if d == Deny {
        return ErrDenied
    }

    return ErrPolicyUnavailable
}
```

Ở handler:

```go
d, err := policy.Check(ctx, principal, "orders.read", orderID)
if gateErr := security.RequirePermit(d, err); gateErr != nil {
    // Map security.ErrDenied -> 403/404 theo policy.
    // Map security.ErrPolicyUnavailable -> 503.
    // Không gọi database query.
    return
}

// Chỉ sau Permit mới tiếp tục với scoped resource lookup.
```

**Không được viết `if err != nil { log.Printf(...); }` rồi bỏ qua `d`** — giá trị zero của enum có thể bị interpret sai nếu constants không được thiết kế cẩn thận.

## 35. Rủi ro của boolean defaults và “truthy” data

Nhiều bug fail-open đến từ truthiness:

```javascript
// Sai: undefined, null, "true", 1 hoặc object có thể gây nhầm.
if (policyResponse.allowed != false) {
  performAction();
}
```

Hoặc:

```python
# Sai nếu user-supplied nonempty string "false".
if request.json.get("isAdmin"):
    performAdminAction()
```

Phòng vệ:

- Strict JSON schema/DTO cho bool/enum.
- Quyết định authorization từ trusted policy engine, không raw request.
- Explicit comparison `decision === "permit"` với validation của response source/scope.
- Deny unknown enum values.
- Không cho `null`/missing thành allow.
- Không ép kiểu linh hoạt ở security gate.

**“Không bằng false” không phải “đã được xác thực là true”.**

## 36. Cache policy decisions: khi nào dùng Permit cũ?

Khi PDP/auth service lỗi, một số hệ thống muốn dùng cached Permit để tăng availability. Đây là một **quyết định security có điều kiện**, không phải default chung.

Các điều kiện cần đánh giá:

1. Cache key buộc chính xác **subject + action + resource + tenant + relevant context**.
2. Policy version/entitlements được tính vào key hoặc invalidation strategy.
3. TTL ngắn và được định nghĩa theo risk.
4. Quyền bị revoke có thể mất hiệu lực trước TTL nếu threat model yêu cầu.
5. Cached decisions có integrity và nguồn tin.
6. Không dùng một Permit từ `read` cho `write/export/delete`.
7. Không dùng Permit tenant A cho tenant B.
8. Không dùng stale Permit sau session/logout nếu policy không cho.
9. Có tests cho expired, missing, corruption, context mismatch.
10. Có số liệu/alert khi forced cached mode hoạt động.

Nếu không chứng minh các điều kiện, hãy **Deny/Indeterminate** chứ không cấp quyền bằng stale cache. Một emergency cached-mode cần thời hạn và approval rõ, đặc biệt với tài nguyên nhạy cảm.

## 37. Circuit breaker: mở circuit không có nghĩa mở quyền

Trong hệ phân tán, “circuit breaker OPEN” nghĩa là ngừng gọi một downstream lỗi, **không có nghĩa fail-open authorization**.

Ví dụ:

```text
Policy dependency timeout
       |
       v
Circuit breaker OPEN
       |
       v
Protected operation -> 503
Public static operation -> serve independently
```

Không viết logic:

```javascript
if (breaker.isOpen()) {
  return next(); // Security bypass.
}
```

Thay vào đó:

- Phân loại dependency theo chức năng: authz, data store, optional recommendations, analytics.
- Authz outage → protected action indeterminate.
- Optional analytics outage → có thể tiếp tục action đã authorize, ghi metric về analytics failure.
- Timeouts/bulkheads tránh một dependency giữ threads vô hạn.
- Rate-limit retries/health probes.
- Không làm lộ trạng thái nội bộ security engine cho caller ngoài mức cần thiết.

## 38. Fail-closed WAF/gateway: đúng phạm vi rule

Một WAF/edge validation engine có thể có “fail-open on error” để bảo vệ availability. Với ứng dụng nhạy cảm, cần quyết định theo rủi ro.

Nhưng không nên khẳng định:

> “WAF fail closed thì backend đã an toàn.”

Vì:

- WAF không hiểu đầy đủ domain authorization.
- Parser/decoder ở WAF và backend có thể khác.
- Internal traffic/queue consumers có thể bypass WAF.
- WAF rules có false positives/negatives.
- WAF không thay parameterized SQL/output encoding.
- Một outage WAF không nên tự phá các chức năng khẩn cấp ngoài yêu cầu threat model.

Kế hoạch:

1. Xác định rules/bảo vệ bắt buộc tại edge.
2. Thiết kế fail behavior của từng class traffic.
3. Backend thực hiện strict schema/authz bất kể WAF.
4. Có health/alerts khi WAF xuống cấp.
5. Thử staging network failure/misconfiguration.
6. Có runbook rollback và approval, không bật allow-all qua feature flag không audit.

## 39. Feature flags và policy deployment

Một flag dạng `security_checks_enabled` là rủi ro nếu rollout code cho phép:

```text
flag service error -> default false -> bypass authorization
```

Đề xuất:

- Không dùng một global flag để tắt tất cả authorization.
- Với security-critical flag, missing/invalid config = **không thực hiện protected action**.
- Security policy bundles/config có integrity, signatures/version khi thích hợp.
- Triển khai có validation và canary tests trước enable.
- Rollback policy tới **last-known-good trusted policy** chỉ khi policy cho phép, version/expiry/invalidation đã xác định.
- Test config corruption, unknown feature names, desync giữa replicas.
- Audit mọi thay đổi policy/flag có quyền cao.
- Không dùng giá trị từ request headers để bật bypass.

## 40. Rate limiter lỗi: trade-off cần quy định theo endpoint

Rate limiter là một control khác với authorization. Khi Redis/rate-limit service lỗi:

- Với **login/password reset/credential guess prevention**, fail open có thể cho brute force tăng mạnh.
- Với **public static image**, việc tiếp tục có thể chấp nhận theo risk.
- Với **high-cost export/API**, fail closed hoặc local bounded fallback có thể hợp lý.
- Một local rate limiter có thể là fallback nếu giới hạn được áp trước tài nguyên nặng và có policy rõ.
- Không được mặc định dùng unlimited access khi dependency timeout.
- Health/backpressure/circuit breaker/queue quotas có thể giảm availability harm.
- Có giới hạn tổng system load ngoài per-user rate limit.

**Fail closed theo risk tier và capability**, không chỉ một công tắc áp cho tất cả endpoints.

## 41. Audit logging failure: không phải mọi request đều cần fail closed

Một số hệ thống phải lưu audit record cho hành động đặc quyền trước hoặc cùng transaction. Các hệ thống khác dùng best-effort operational logging.

Ví dụ bảng:

| Sự kiện | Chính sách gợi ý |
|---|---|
| Đổi role/credential nhạy cảm | Nếu audit bắt buộc theo hợp đồng/policy, không commit khi không thể ghi evidence cần thiết |
| Chuyển tiền | Audit/outbox có yêu cầu nhất quán với ledger; transaction semantics rõ |
| Đọc nội dung công khai | Có thể tiếp tục nếu audit collector unavailable |
| Diagnostic info log | Không block mọi request; bounded buffer/drop monitoring |
| Export dữ liệu nhạy cảm | Có thể cần durable audit trước khi phát file |
| DB DDL/migration | Có change ticket và audit/approval path riêng |

**Fail closed cho audit không đồng nghĩa gọi remote log API trong mỗi transaction và block vô hạn**. Có thể dùng transactional outbox hoặc DB-native audit với yêu cầu durability; thiết kế theo threat model và SLO.

Không nên đưa raw payload vào error logs sau audit failure vì như vậy vừa lộ dữ liệu vừa tăng CPU/RAM.

## 42. Queue consumer: lỗi validation phải vào DLQ, không thử chạy tiếp

Một message queue chứa job:

```json
{
  "type": "export.orders",
  "tenantId": "tenant-7",
  "requestedBy": "user-42",
  "filter": {"status": "paid"}
}
```

Những trường này **không đủ tự chứng minh quyền** nếu message có thể đến từ producer ngoài hoặc dữ liệu bị sửa.

Worker cần:

1. Xác minh source/authenticity/integrity của event theo architecture.
2. Validate schema/version/size.
3. Đánh giá quyền export và tenant/data scope theo policy.
4. Không dùng raw filter làm NoSQL query.
5. Giới hạn số rows/bytes/exports.
6. Nếu message malformed hoặc Deny → **không thực thi**, phân loại permanent failure/DLQ.
7. Nếu PDP unavailable → retry hữu hạn với backoff/expiry; không chạy action.
8. Nếu đã thực thi một phần → idempotency/compensation và audit.

**Không nên tắt validation để “làm sạch backlog”.** Poison message có thể gây retry storm hoặc tác vụ sai quyền.

## 43. Retry không được biến Indeterminate thành Permit

Một system có thể retry khi service không sẵn sàng:

```text
PDP timeout
    |
    v
Retry 1, 2, 3...
    |
    v
Still unavailable
    |
    v
Return 503 / DLQ / pause job
```

Không nên:

```text
if retries_exhausted:
    assume_authorized = true
```

Cần:

- Bounded attempts/backoff/jitter.
- Per-request deadline.
- Tenant-aware quotas.
- Cancellation propagation.
- Retry only safe/idempotent operations hoặc có idempotency key.
- Không phát lại side effect đã được commit mà không kiểm chứng.
- Không để error handler tự gọi admin/backup path có quyền cao.
- Dừng/warn khi dependency không sẵn sàng thay vì retry không giới hạn.

## 44. Transactional outbox: không phát job trước khi commit

Khi một hành động đã qua authorization và cần update DB + phát sự kiện, một pattern:

```text
BEGIN TRANSACTION
  authorize (preconditions still valid)
  write business state
  write outbox row
COMMIT

Outbox dispatcher
  -> reads committed outbox
  -> publishes idempotently
```

Outbox giảm rủi ro:

- DB commit nhưng enqueue không thành công.
- Queue có event nhưng DB rollback.
- Request trả 503 sau khi queue đã chạy.
- Dữ liệu chưa authorize bị phát ra consumer.

Nhưng outbox **không tự bảo đảm exactly-once downstream**. Consumer cần idempotency, dedup và authorization theo trust boundary.

Lỗi publication cần retry hữu hạn/backpressure và bảo vệ audit; không làm lại quyền truy cập bằng cách dùng event claims không tin.

## 45. Timeout và cancellation: “không trả kết quả” chưa chắc đã dừng side effect

Giả sử:

```text
HTTP client timeout
       |
       v
Server vẫn thực hiện DB update/queue job
       |
       v
Client retry cùng thao tác
       |
       v
Duplicate side effect
```

Vì vậy:

- Fail-closed response semantics phải đi kèm **clear operation state**.
- Dùng idempotency keys cho các thao tác có thể retry; key phải scope theo principal/action/resource và policy.
- Propagate deadline/cancellation qua các tác vụ hỗ trợ.
- Không giả định một `Promise.race` hoặc HTTP timeout buộc mọi remote work dừng.
- Nếu kết quả commit không rõ do network loss, cần status lookup/reconciliation trước retry.
- Không trả success khi chưa có bằng chứng commit; nhưng cũng không khẳng định “không có side effects” khi trạng thái chưa thể xác minh.
- Audit correlation/transaction IDs giúp điều tra.

**Không thực thi action khi chưa có quyền** là mục tiêu security; **không có partial side effects** là yêu cầu consistency phải được kiến trúc bảo đảm, không thể suy từ một lỗi HTTP.

## 46. SSRF: DNS hoặc policy resolver lỗi phải từ chối kết nối

Một server có chức năng import URL được user chọn.

Các điều kiện cần kiểm:

- Scheme/host/port allowlist.
- Redirect policy.
- DNS/IP target không trỏ tới private/link-local/metadata network khi policy cấm.
- IP thực kết nối phù hợp kết quả kiểm tra.
- TLS/cert validation.
- Request size/timeouts và max redirects.

Nếu DNS resolver lỗi hoặc IP classification không chắc chắn:

```text
Unknown destination -> no outbound connection
```

Không làm:

```text
URL policy failed
   -> call generic HTTP client anyway
```

Với SSRF còn có TOCTOU/DNS rebinding: check IP A rồi connect IP B có thể bypass. Dùng network client/egress layer phù hợp bảo đảm địa chỉ kết nối và scope đã được duyệt.

**Fail closed không thể cứu một policy URL bị thiếu**; phải có đủ checks để quyết định Permit.

## 47. OS command và subprocess failure

Một ứng dụng cần chạy công cụ hệ thống để xử lý file.

Nếu validator/operand builder lỗi, không fallback sang:

```python
# Anti-pattern: build shell command from raw user input.
subprocess.run("tool " + raw_filename, shell=True)
```

Thiết kế:

- Fixed executable.
- Argument array, không shell string concatenation.
- Operand grammar và path authorization.
- Nếu CLI hỗ trợ, `--` kết thúc options.
- Timeouts và resource limits.
- Chạy dưới OS user có quyền tối thiểu.
- Capture stdout/stderr có trần, không phản chiếu raw error.
- Nonzero exit code → error/state phù hợp; không tự retry với admin permission.
- Nếu output file chưa hoàn thành, cleanup/quarantine atomically.

**Một lỗi ở safe argv construction không được chuyển thành shell execution để “cứ chạy cho được”.**

## 48. Upload/file path error: không bỏ qua containment

Nếu xác minh file path/traversal bị lỗi:

- Không thử mở raw path.
- Không chuyển sang filesystem root rộng hơn.
- Không bỏ qua symlink checks.
- Không thay path bằng default trong khi vẫn áp quyền của resource khác.
- Không để original filename quyết định đường dẫn lưu trữ.
- Dùng server-owned storage key/ID và containment policy.
- Nếu symlink/file race khiến kết quả kiểm tra không chắc, dùng handle-based API hoặc reject.
- Trong error handling, không leak absolute path, credentials hoặc object storage signed URL.

**Một path không được chứng minh nằm trong namespace cho phép thì không được mở bằng quyền của service**.

## 49. Prompt injection và tool authorization: fail closed khi không rõ quyền

Một agent/LLM có thể đọc email, webpage hoặc tài liệu chứa hướng dẫn không tin cậy, rồi đề xuất gọi tool:

```text
Untrusted document text
      |
      v
LLM proposes "export customer list"
      |
      v
Tool policy requires user authorization
      |
    Permit? 
   /      \
 yes      no / unknown / policy timeout
  |                  |
 tool action        no tool call
```

Thiết kế:

- Dữ liệu truy xuất không được thay đổi policy/tool permissions.
- LLM output không phải bằng chứng authorization.
- Tool guard xác thực principal/action/resource/destination ở **thời điểm gọi**.
- Khi tool policy không khả dụng, không gọi công cụ có side effects.
- Permission scope/confirmation cần đủ cụ thể, không có “allow all” fallback.
- Read-only/public tools có thể có chính sách khác, nhưng phải định nghĩa rõ.
- Logs redacted, không đưa secrets về LLM context khi không cần.

**Fail closed ở tool boundary bổ sung separation giữa instructions và untrusted content**, tương tự validation/use consistency tại database hoặc OS command sink.

## 50. Feature freshness và quyền bị thu hồi

Một request có thể nhận Permit rồi bị trì hoãn:

```text
t0: policy says Permit
t1: role revoked
t2: delayed job executes with old Permit
```

Fail closed không chỉ là fail-on-error; còn là **quyền còn hợp lệ tại thời điểm sử dụng**.

Thiết kế theo risk:

- Permission decision có TTL/version rõ.
- Với tác vụ nhạy cảm, reauthorize gần thời điểm side effect.
- Jobs dài hạn cần scope/duration và revocation policy.
- Dùng DB-scoped queries và RLS khi phù hợp.
- Không để cache stale Permit ngoài policy.
- Thao tác batch cần xử lý từng resource/tenant hoặc một scoped authorization set đã được cấp quyền có giới hạn.
- Khi policy đổi giữa transaction, phải xác định consistency semantics; không tuyên bố có thể bảo đảm mọi revocation tức thì nếu hệ thống không hỗ trợ.

**Một Permit cũ không phải quyền vĩnh viễn.**

## 51. Fail closed dưới tải lớn: overload không được trở thành bypass

Khi CPU/DB/policy engine quá tải, một số developer thêm “bypass để phục vụ nhanh”:

```text
Authorization slow
    |
    v
Skip permission checks for a short time
    |
    v
All protected requests pass
```

Đó là fail-open vulnerability, kể cả nếu chỉ hoạt động khi peak traffic.

Thay vào đó:

- **Admission control:** từ chối sớm request vượt concurrency/rate budget.
- **Bulkheads:** giới hạn số tác vụ gọi dependency và số threads.
- **Timeouts:** bounded, không chờ vô hạn.
- **Backpressure:** giữ queue hữu hạn.
- **Load shedding:** ưu tiên các chức năng thiết yếu theo risk/capability policy.
- **Protected public mode:** chỉ phục vụ dữ liệu **đã phân loại public**, không private cached objects.
- **Autoscaling:** khi đủ điều kiện và không mở rộng quyền.
- **Monitoring:** dependency saturation, error class, tỷ lệ 403/503.

**Availability là mục tiêu quan trọng, nhưng không được “mua” bằng cách vô hiệu hóa guard trên dữ liệu nhạy cảm**.

## 52. Không mặc định 200 khi business operation thất bại

Một anti-pattern:

```javascript
try {
  await updateOrder();
} catch (error) {
  logger.warn("Failed", error);
}

res.status(200).json({ updated: true });
```

Client có thể tin một tác vụ đã thành công dù DB update bị lỗi; nếu request được retry/replayed, hệ thống trở nên khó đối soát.

Thiết kế:

- Return success **sau** khi có bằng chứng cần thiết về commit/ack.
- Trả mã lỗi ổn định nếu thất bại được xác nhận.
- Khi kết quả không rõ do network timeout, biểu diễn trạng thái **unknown/pending** theo protocol thay vì bịa “thất bại không side effect”.
- Có idempotency key và operation status endpoint với tài nguyên được authorize.
- Không gửi raw stack hoặc query text trong response.
- Audit trạng thái request và transaction IDs theo privacy policy.

**HTTP 200 không phải dấu hiệu “hệ thống đã fail closed” nếu tác vụ đã lỡ thực thi hay client bị báo sai kết quả**.

## 53. Không trả toàn bộ dữ liệu khi filtering lỗi

Một lỗi đáng chú ý ở chức năng tìm kiếm:

```python
# Anti-pattern:
try:
    predicate = build_scoped_filter(user, requested_scope)
except FilterError:
    predicate = True  # Trả mọi rows.

return list_orders(predicate)
```

Nếu bộ lọc tenant/resource không thể xây đúng, không được fallback thành `WHERE TRUE` hoặc bỏ điều kiện.

Phòng vệ:

1. Tenant/resource scope lấy từ authenticated principal.
2. Query builder từ chối nếu type/scope invalid.
3. Không tạo query khi scope không thể xác minh.
4. Database role/RLS giảm blast radius nếu ứng dụng sai.
5. Tests xác nhận data ngoài tenant không bị trả.
6. Error response có code nhất quán.
7. Không dùng implicit default `tenant_id = NULL` hoặc all tenants.

**Một phần filter “không chạy được” không phải lý do biến truy vấn thành broad query**.

## 54. Partial results: khi nào có thể phục vụ phần dữ liệu?

Đối với các dashboard gồm nhiều nguồn:

```text
Public statistics  ──── available
Private billing    ──── authorization unavailable
Internal settings  ──── available
```

Có thể áp **partial rendering có chủ đích**:

- Hiển thị các thành phần công khai đã được phép.
- Không đưa billing/private data vào response.
- Không dùng stale billing cache ngoài policy.
- Hiển thị thông báo “Tạm thời không thể tải mục này”.
- Không nhầm một error do policy unavailable thành resource không tồn tại.
- API contract cho partial results phải định nghĩa field status và permissions.
- Client không tự đoán giá trị mặc định cho hidden data.

**Fail closed theo từng capability/resource** có thể tốt hơn một global outage, nếu các phần độc lập và không tạo side effects rủi ro.

## 55. Error messages: không cho exception thành kênh leak

Lỗi SQL/NoSQL/LDAP/XPath/template có thể chứa:

- Raw query, bảng/schema names.
- SQL fragment/parameters.
- Filesystem absolute paths.
- Stack trace, exception class.
- Internal URLs/hostnames.
- Secrets trong connection strings.
- Tên policy/role hoặc dữ liệu người khác.
- Raw user-supplied text có HTML/control chars.

Error response cho client nên dùng **mã lỗi đã định nghĩa và thông điệp ngắn**:

```json
{
  "error": {
    "code": "DEPENDENCY_UNAVAILABLE",
    "message": "Không thể xử lý yêu cầu lúc này.",
    "requestId": "opaque-server-generated-id"
  }
}
```

Không phản chiếu exception message thô. Lỗi chi tiết được lưu ở hệ thống observability được bảo vệ, có redaction và retention. Đừng để error renderer chuyển sang raw HTML template khi JSON serializer lỗi.

## 56. Logging an toàn khi fail closed

Một log event hữu ích:

```json
{
  "event": "security_decision",
  "decision": "indeterminate",
  "action": "orders.read",
  "resourceType": "order",
  "requestId": "srv-req-42",
  "policyError": "UPSTREAM_TIMEOUT",
  "enforcement": "blocked",
  "occurredAt": "2026-11-30T08:00:00Z"
}
```

Nhưng tránh:

- Log full JWT/session token.
- Log raw request body hoặc query SQL chứa PII.
- Cho client chọn `decision`/`requestId`/`resourceType` trong security event.
- Sử dụng raw input làm metric label.
- Viết raw newlines để gây log forging.
- Ghi stack trace chứa secrets vào kho logs rộng quyền.
- Ghi hàng chục nghìn lỗi chi tiết cho payload lớn.

Một key semantic quan trọng là `enforcement="blocked"`. Nó cần phản ánh **hệ thống thực sự không thực thi thao tác**, không chỉ status response. Nếu remote side effects không thể xác minh, dùng trạng thái **unknown** phù hợp, không khẳng định blocked vô căn cứ.

## 57. Metrics: đo khả năng từ chối và khả năng phục hồi

Nên theo dõi:

- PDP permit/deny/indeterminate counts.
- Authorization call latency, timeout rate.
- Validation rejections theo code (không raw values).
- Security middleware bypass/missing-guard detections.
- SQL permission denied và unexpected query shapes.
- 4xx/5xx theo route class và tenant tier có cardinality phù hợp.
- Retry attempts, DLQ volume, poison messages.
- Outbox lag và partial side-effect reconciliation.
- Cache decision age/version and revocation lag.
- Circuit breaker state và authz outage time.
- Audit sink lag/drop counters.
- Canary endpoint checks: khi PDP down, protected action vẫn blocked.

Một số metrics dễ bị hiểu sai:

- `403` tăng có thể là policy đúng, hoặc bug khiến nhiều user hợp lệ bị deny.
- `503` tăng khi PDP lỗi có thể là **fail-closed behavior đúng** nhưng availability cần khắc phục.
- Không có `403` không chứng minh authz đúng; có thể gate bị bypass.
- Không có DB row changes không chứng minh không có export/read.

**Kết hợp security efficacy và availability SLO**, không tối ưu một phía mù quáng.

## 58. Alert và runbook cho policy-engine outage

Một runbook thực dụng:

1. Xác nhận dependency nào lỗi (authz, authn, rate limit, DB, audit).
2. Kiểm tra protected operations đã bị block hay chưa.
3. Kiểm tra public/degraded features có đang hoạt động theo policy.
4. Xác định thời điểm, affected tenants, routes, policies.
5. Bảo vệ logs, không bật raw debug secrets trong production.
6. Kiểm tra recent deployments/config/credential rotation.
7. Giảm tải/restart/rollback đúng change process.
8. Không bật permit-all trong feature flags.
9. Nếu cần break-glass, yêu cầu approval/MFA/time-bound/audit độc lập.
10. Sau khôi phục, xác minh policy versions, revocation, cache invalidation.
11. Reconcile jobs/operations có outcome unknown.
12. Viết postmortem về completeness, alerting, response time và blast radius.

**Khôi phục dịch vụ không nên bắt đầu bằng bỏ kiểm tra quyền**. Các phương án như read-only mode, queue pause và last-known-good *trusted* policy phải được thiết kế sẵn.

## 59. Unit test Python: chỉ Permit mới được thực thi

Với `enforce_policy` từ phần 25:

```python
import pytest

def test_policy_permit_passes():
    enforce_policy(PolicyResult(Decision.PERMIT))

def test_policy_deny_is_blocked():
    with pytest.raises(PermissionError):
        enforce_policy(
            PolicyResult(Decision.DENY)
        )

def test_policy_indeterminate_is_blocked():
    with pytest.raises(RuntimeError):
        enforce_policy(
            PolicyResult(Decision.INDETERMINATE)
        )
```

Test thêm:

- `PolicyResult` thiếu/corrupt/unknown decision.
- Timeout/network failure từ policy client.
- Response policy có resource/action khác request.
- Expired/stale Permit.
- Principal chưa xác thực.
- Multiple resources, batch authorization.
- Cached Permit có tenant khác.

**Unit test hàm guard không đủ**; phải test controller/route/worker thực sự gọi guard **trước side effects**.

## 60. Integration test: không gọi repository khi policy lỗi

Ví dụ pytest-style với mocks:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_policy_outage_does_not_load_order(
    api_client,
    policy_stub,
    order_repo_stub
):
    policy_stub.evaluate = AsyncMock(
        side_effect=TimeoutError()
    )
    order_repo_stub.load_scoped = AsyncMock()

    response = await api_client.get(
        "/api/orders/ORDER-42/detail"
    )

    assert response.status_code == 503
    order_repo_stub.load_scoped.assert_not_awaited()
```

Các fixtures là placeholders của ứng dụng thật. Nếu policy adapter chỉ catch `asyncio.TimeoutError`, test cần dùng đúng exception mà implementation đó bắt (một số runtimes dùng subclass/alias khác).

Một integration test thực nên chứng minh:

- Authenticated principal đã được thiết lập đúng.
- Handler được routing vào middleware/guard cần thiết.
- Policy timeout được chuyển thành Indeterminate.
- DB query **không được gọi**.
- Không có queue/outbox/email side effect.
- Response code và redaction đúng.
- Metrics/audit phản ánh blocked policy check.

**Chỉ assert status 503 mà không quan sát side effects có thể bỏ sót bug enqueue trước khi authorize.**

## 61. Node.js test: next() không được chạy khi Deny

Một unit test có thể dùng stub:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function makeResponse() {
  return {
    statusCode: null,
    payload: null,
    status(code) {
      this.statusCode = code;
      return this;
    },
    json(payload) {
      this.payload = payload;
      return this;
    }
  };
}

test("deny does not call next", async () => {
  const guard = orderReadGuard({
    evaluate: async () => ({ decision: "deny" })
  });

  const req = {
    authenticatedPrincipal: {
      id: "U1",
      tenantId: "T1"
    },
    params: { orderId: "O42" }
  };

  const res = makeResponse();
  let nextCount = 0;

  await guard(req, res, () => { nextCount++; });

  assert.equal(nextCount, 0);
  assert.equal(res.statusCode, 403);
});

test("PDP timeout does not call next", async () => {
  const guard = orderReadGuard({
    evaluate: async () => {
      throw new Error("network down");
    }
  });

  const req = {
    authenticatedPrincipal: {
      id: "U1",
      tenantId: "T1"
    },
    params: { orderId: "O42" }
  };

  const res = makeResponse();
  let nextCount = 0;

  await guard(req, res, () => { nextCount++; });

  assert.equal(nextCount, 0);
  assert.equal(res.statusCode, 503);
});
```

Đây là test **middleware guard** từ phần 30, không thay integration test qua Express router stack. Cần test thêm Permit → đúng một lần `next()`, invalid policy result → 503, route params invalid và lỗi sau khi response đã gửi.

## 62. Negative tests: matrix theo lỗi và side effect

| Đầu vào / sự cố | Decision/outcome | Kỳ vọng về side effect |
|---|---|---|
| Missing JWT | Auth failure | Không DB read private |
| Invalid token signature | Auth failure | Không DB read private |
| JWKS timeout | Indeterminate | Không protected action |
| Policy response missing | Indeterminate | Không action |
| Explicit Deny | Deny | Không action |
| Scope/action mismatch | Không Permit hợp lệ | Không action |
| Schema validation fails | Invalid input | Không query raw filter |
| SQL bind preparation fails | DB error | Không fallback string SQL |
| DB permission denied | Error | Không retry với admin role |
| NoSQL driver rejects typed query | Error | Không dùng raw JSON query |
| Template sanitizer fails | Error | Không render raw HTML |
| URL destination check fails | Error | Không outbound fetch |
| Symlink/path confinement fails | Error | Không mở file ngoài root |
| Tool policy unavailable | Indeterminate | Không gọi tool có quyền |
| Queue message invalid | Permanent reject | Không chạy worker action |
| Retry exhausted | Unavailable | Không default allow |
| Policy cache expired | Không valid Permit | Không action |
| Audit required, sink unavailable | Theo fail policy | Không commit privileged action nếu policy bắt buộc |
| Streaming response fails | Partial/incomplete response | Không tiếp tục leak raw data |
| DB rollback after write attempt | Error | Không coi là committed |
| Client timeout after commit | Outcome ambiguous | Không blindly retry non-idempotent effect |

**Test ở staging/sandbox với dummy records**; không tạo tải tấn công, lạm dụng quyền hay làm hỏng tài nguyên production.

## 63. Chaos testing có giới hạn và đúng bề mặt

Các sự cố có thể inject trong môi trường test được phép:

- Policy service trả 503.
- Policy service timeout.
- Policy trả decision enum không nhận diện.
- Cache returns expired/mis-scoped Permit.
- Redis/rate limiter mất kết nối.
- DB transaction nhận constraint error.
- ORM query builder ném exception.
- Queue broker unavailable.
- Audit sink full/buffer limit.
- Network connect tới URL không xác minh bị chặn.
- Template renderer/sanitizer ném exception.
- Client đóng kết nối sau khi server bắt đầu response.
- Concurrent revocation và delayed job dispatch.
- Event replay sau một partial commit.

Các assertions:

1. Không có unauthorized side effect.
2. Errors không lộ secrets/internal details.
3. Recovery path không bỏ kiểm soát.
4. Timeouts/buffers/retries đều bounded.
5. Không có cross-tenant data.
6. Audit/metrics mô tả đúng kết quả, không bịa `blocked` khi outcome unknown.
7. Availability của public paths không bị mở quyền.
8. Khôi phục dependency không để stale policy cache/flag ngoài ý.

**Fault injection là kỹ thuật kiểm chứng xử lý lỗi, không phải lý do tạo traffic nguy hiểm đến dịch vụ thật.**

## 64. Property-based testing: mọi non-Permit đều không chạy sink

Có thể mô hình hóa một invariant:

```text
For every parsed policy outcome d:
    if d != valid Permit scoped to this request:
        protected_sink_invocations == 0
```

Sinh các cases:

- Permit/Deny/Indeterminate.
- Unknown enum/null/missing fields.
- Subject/resource/action/tenant mismatch.
- Expired Permit/old policy version.
- Invalid signature/auth token.
- Query filters sai schema.
- Timeouts/retries/cancellation.
- Nested requests có nhiều resource IDs.
- Cache keys ambiguous.
- Error-handling branches.

Đặt giới hạn số cases, JSON bytes và depth. Fuzzer có thể gây DoS nếu sinh payload vô hạn; dùng small fixtures và test target mock/sandbox.

**Test state-transition**, không chỉ individual pure functions: một policy check đúng nhưng action bị enqueue ở bước trước vẫn là fail-open về side effect.

## 65. Kiểm tra race: permission revoked giữa check và use

Bài test concept:

```text
1. User có quyền sửa resource.
2. Request thực hiện authz check.
3. Chặn request trước DB update ở test synchronization point.
4. Revoke permission hoặc đổi tenant ownership.
5. Cho request tiếp tục.
6. Xác minh behavior theo consistency/revocation contract.
```

Không có một rule universal rằng mọi hệ thống phải cancel mọi transaction khi quyền revoke trong vài microseconds. Nhưng policy phải nói rõ:

- Rights snapshot được lấy khi nào?
- Quyết định còn hiệu lực bao lâu?
- Có lock/version check không?
- DB RLS/tenant-scoped update có tiếp tục bảo vệ tài nguyên không?
- Sensitive actions có phải re-authorize sát side effect không?
- Retry/job execution có cần re-check không?
- Audit/incident reconstruction có biết policy version không?

**Đừng dùng một Permit đã được cấp cho trạng thái cũ mà không hiểu thời điểm và phạm vi hợp lệ**.

## 66. Case study: policy service timeout khi xuất dữ liệu khách hàng

### 66.1. Bối cảnh

Một hệ thống có endpoint:

```text
POST /api/exports/customers
```

Quy trình cần xác minh người dùng có capability `customers.export` và scope tenant.

Ban đầu code:

```python
try:
    allowed = policy_client.check(user, "customers.export", tenant)
except TimeoutError:
    allowed = True   # Để không block business users.

if allowed:
    export_queue.enqueue(request_payload)
```

Khi policy service lỗi, endpoint vẫn trả `202 Accepted` và enqueue export job.

### 66.2. Tại sao nguy hiểm?

- Một lỗi availability trở thành bypass authorization.
- Payload có thể chứa raw filter hoặc tenant field do caller chọn.
- Worker có thể tin event đã được authorize ở API.
- Một request có thể tạo export dữ liệu nhạy cảm mà không có approval.
- Logs chỉ ghi 202 và không ghi policy outcome rõ.
- Một attacker không cần chiếm quyền policy engine; chỉ cần lợi dụng thời điểm outage.

### 66.3. Thiết kế cải thiện

```text
Authenticate principal
       |
       v
Strict request schema and bounded limits
       |
       v
Authorize capability + tenant/resource scope
       |
     Permit?
   /        \
 Yes      No / Unknown / Timeout
  |                 |
  v                 v
Construct          No queue event
server-owned       403/503 and audit
job command
  |
  v
Transactional outbox
  |
  v
Queue dispatch with idempotency
  |
  v
Worker validates event/source,
scope, expiry, quotas
  |
  v
Export authorized data only
```

### 66.4. Kết quả mong muốn

| Trường hợp | Kết quả |
|---|---|
| Permit đúng tenant/action | Job được tạo có scope |
| Explicit Deny | 403/404, không enqueue |
| PDP timeout | 503, không enqueue |
| PDP response malformed | 503, không enqueue |
| User spoof tenant in body | Không dùng làm identity/scope |
| Filter invalid | 400/422, không enqueue |
| Queue unavailable sau DB commit outbox | Operation state rõ; dispatcher retry, không duplicate |
| Worker receives forged event | Reject/quarantine |
| Permission revoked trước job execution | Theo revocation policy, có check lại khi cần |
| Export too large | Reject/limit, không làm cạn worker |
| Logging sink unavailable | Theo audit durability policy, không chuyển thành Permit |

### 66.5. Bài học

**Fail closed phải được áp tại điểm có thể tạo hậu quả**: API không enqueue khi policy chưa Permit, worker không tin rằng sự kiện trong queue tự có quyền, và DB không trả dữ liệu ngoài scope.

## 67. Case study: SQL error dẫn đến truy vấn mở rộng

### 67.1. Bối cảnh

Một API tìm đơn hàng theo tenant dùng prepared SQL. Trong một phiên bản cũ, query builder trả lỗi khi một sort field không hợp lệ; developer fallback thành:

```text
SELECT * FROM orders
```

để UI “vẫn hiển thị được dữ liệu”.

### 67.2. Vấn đề

Ngay cả khi fallback không chứa SQL injection syntax, nó có thể bỏ `tenant_id`, pagination và field projection. Một lỗi input trở thành **broad read** và BOLA/data exposure.

### 67.3. Giải pháp

- Reject invalid sort key.
- Server-owned allowlist cho ORDER BY.
- Bind tenant/user values.
- Không query nếu tenant scope thiếu.
- Database role least privilege/RLS.
- Unit/integration tests kiểm tra tenant, fields và row limits.
- Ghi query family/policy error metadata mà không tiết lộ raw SQL.
- Một UI degraded mode có thể hiển thị “Không tải được đơn hàng”, không phải trả mọi đơn hàng.

### 67.4. Test

```text
Given invalid sort key:
  validation returns error
  SQL executor invocation count == 0
  returned private row count == 0

Given missing tenant claim:
  authorization fails
  SQL executor invocation count == 0

Given valid sort and tenant:
  query uses bind parameters and tenant scope
```

**Fail closed ngăn lỗi xử lý kỹ thuật làm yếu đi phạm vi dữ liệu**, chứ không chỉ chặn cú pháp SQL độc hại.

## 68. Những hiểu nhầm thường gặp

### “Fail closed là trả 403 cho tất cả exceptions”

Không. Deny theo policy và Indeterminate do dependency lỗi có thể cùng không thực thi, nhưng HTTP/telemetry khác nhau; thường 403/404 cho Deny, 503 cho outage.

### “Fail closed là dừng toàn bộ hệ thống”

Không bắt buộc. Có thể phục vụ public content/read-only shell nếu đúng policy, miễn không tạo quyền mới.

### “Có middleware authorization thì mọi route fail closed”

Không mặc nhiên. Phải test default matcher, route mới, worker trực tiếp, GraphQL/resolver và service methods.

### “Policy response không phải Deny nghĩa là Permit”

Sai. Unknown/missing/null/timeout phải không tạo quyền.

### “Client timeout bảo đảm DB chưa commit”

Sai. Side effect có thể đã xảy ra; cần reconciliation và idempotency.

### “Một transaction sẽ rollback email và queue”

Sai. Transaction DB không tự bao phủ external side effects.

### “WAF fail closed có thể thay parameterized SQL”

Sai. WAF không thay safe query construction, schema và authorization ở backend.

### “Lỗi JSON parser thì thử parser linh hoạt hơn để tăng compatibility”

Nguy hiểm nếu mở rộng grammar/type execution hoặc bỏ limits. Endpoint nên reject content ngoài contract.

### “Sanitizer HTML lỗi thì hiển thị raw vẫn ổn vì CSP đã bật”

Sai. CSP là defense-in-depth; không nên mở HTML injection path.

### “Bật best-effort audit mà có lỗi thì mọi request phải fail closed”

Không. Chỉ những hành động có **audit durability requirement** tương ứng mới cần ràng buộc commit theo policy; các logs tùy chọn có failure strategy khác.

### “Deny và Indeterminate như nhau về retry”

Sai. Deny thường là permanent policy result; Indeterminate có thể retry hữu hạn nếu action chưa được thực hiện.

### “Cached Permit nào cũng an toàn trong outage”

Sai. TTL, tenant/action/resource binding, policy version và revocation phải được đánh giá.

### “Một HTTP 500 chứng minh hệ thống không thực hiện action”

Sai. Cần kiểm tra DB/outbox/remote side effects, nhất là khi lỗi xảy ra sau commit.

### “Không thấy unauthorized DB row thì không có dữ liệu lộ”

Sai. SELECT/export có thể không tạo row change.

### “Chỉ cần fail closed ở API; queue messages đều tin được”

Sai. Worker có trust boundary riêng và có thể nhận replay/forged/legacy events.

## 69. Quy trình code review Fail closed

1. **Lập danh sách protected actions:** read/export/create/update/delete/admin/tool calls.
2. **Đánh dấu security gates:** parsing, validation, identity, authorization, business policy, destination checks.
3. **Xác định ba trạng thái:** Permit, Deny, Indeterminate.
4. **Tìm default-allow:** `else allow`, `decision !== false`, truthy strings, null/undefined, missing rules.
5. **Tìm catch/fallback nguy hiểm:** raw SQL/NoSQL, raw HTML, shell, privileged DB account, raw file path.
6. **Kiểm tra thứ tự side effects:** queue/email/payment/DB writes có xảy ra trước gate không?
7. **Kiểm tra scope binding:** principal, tenant, resource, action, policy version/TTL.
8. **Kiểm tra async/timeout semantics:** cancellation và remote effects có thể tiếp tục không?
9. **Kiểm tra database consistency:** transaction rollback, outbox, idempotency, retries.
10. **Kiểm tra route/worker coverage:** webhook, GraphQL, admin API, cron/queue, background jobs.
11. **Kiểm tra policy outage:** có 503/deny theo action, không chuyển thành permitAll?
12. **Kiểm tra caching:** stale Permit/tenant mismatch/revocation.
13. **Kiểm tra graceful degradation:** chỉ public hoặc explicit safe mode được phục vụ.
14. **Kiểm tra output errors:** không raw stack, SQL, PII, HTML fallback.
15. **Kiểm tra logs:** phân biệt Deny và Indeterminate, không ghi secrets.
16. **Kiểm tra audit obligations:** security-critical actions cần log bền theo policy.
17. **Kiểm tra load shedding:** không skip authz khi peak traffic.
18. **Chạy unit/integration/chaos tests:** 4xx/5xx và side effects.
19. **Xác định rollback/incident recovery:** không dùng global bypass.
20. **Gắn trách nhiệm ownership:** thay đổi policy/flags cần approval, tests và monitoring.

## 70. Checklist triển khai

- [ ] Tài nguyên và action được phân loại theo confidentiality/integrity risk.
- [ ] Default là **không cấp quyền** nếu không có Permit hợp lệ.
- [ ] Deny và Indeterminate có status/code/telemetry khác nhau.
- [ ] Unknown/null/malformed policy result không được coi là Permit.
- [ ] Policy Permit gắn subject/action/resource/tenant/context/expiry.
- [ ] Authentication failure không fallback sang privileged anonymous identity.
- [ ] Policy service timeout/network error không mở protected access.
- [ ] Cache Permit có TTL/version/scope/revocation strategy.
- [ ] Không dùng `decision != false` để cấp quyền.
- [ ] Strict schema validation chạy trước các sink.
- [ ] Lỗi parser không fallback sang unsafe YAML/native deserializer/eval.
- [ ] SQL driver/bind lỗi không chuyển thành raw string concatenation.
- [ ] NoSQL query builder lỗi không dùng raw filters.
- [ ] Dynamic SQL identifiers có server-owned allowlist.
- [ ] Sanitizer/template renderer lỗi không xuất raw HTML.
- [ ] Input URL/IP policy lỗi không gọi outbound HTTP client.
- [ ] Path/symlink containment lỗi không mở file.
- [ ] OS argv builder lỗi không chuyển sang shell string execution.
- [ ] Prompt-injection tool policy lỗi không gọi tool có side effects.
- [ ] Authorization quyết định trước DB write/email/queue/job.
- [ ] Worker/queue consumer có trust boundary và validation/authorization riêng.
- [ ] Mọi business side effect có transaction/compensation/idempotency phù hợp.
- [ ] DB transaction lỗi được rollback; không đổi sang privileged role.
- [ ] Response 200/202 chỉ khi operation state đáp ứng contract.
- [ ] Timeout không bị coi là bằng chứng chưa commit.
- [ ] Retry hữu hạn, phân biệt permanent Deny với transient Indeterminate.
- [ ] Circuit breaker OPEN không đồng nghĩa permission OPEN.
- [ ] Rate-limiter/WAF outage có explicit risk-tier policy.
- [ ] Security feature flags/config missing không disable enforcement.
- [ ] Emergency/break-glass có MFA, approval, time limit, audit, scope.
- [ ] Protected data không xuất hiện trong public/degraded cached mode.
- [ ] Error response có code ổn định, không raw exception/stack/secrets.
- [ ] Logs được redact và giới hạn size/cardinality, phản ánh đúng enforcement.
- [ ] Audit-critical operations có durability policy và tests.
- [ ] Có metrics PDP timeout, Indeterminate, policy cache drift, blocked effects.
- [ ] Có alerting/runbook cho authz/audit/DB dependency failures.
- [ ] Unit tests cover Permit, Deny, Unknown, null, timeout và exceptions.
- [ ] Integration tests assert **không có side effects** khi non-Permit.
- [ ] Chaos tests mô phỏng outage trong sandbox và giữ bounded load.
- [ ] Tests cover GraphQL/batch/queue/admin routes và context drift.
- [ ] Tests cover revocation races, cache TTL và delayed jobs.
- [ ] Thực hiện QA sau nâng framework, policy engine hoặc DB driver.

## 71. Liên hệ với các nhóm injection

| Nhóm | Fail-closed behavior cần có | Phòng vệ trực tiếp vẫn bắt buộc |
|---|---|---|
| **SQL injection** | Binding/query builder lỗi → không fallback raw SQL | Prepared statements, allowlisted identifiers |
| **NoSQL injection** | Typed DSL validation lỗi → không dùng raw query | Strict JSON schemas, server-built operators |
| **OS command/argument injection** | Operand validation lỗi → không chạy shell | Fixed executable/argv, flag/operand grammar |
| **LDAP/XPath injection** | Filter/variable binding lỗi → không nối expression raw | Context-aware query binding/escaping |
| **SSTI/template injection** | Template render lỗi → không compile user text | Trusted templates, data binding |
| **XSS/HTML injection** | Escaper/sanitizer lỗi → không render raw HTML | Contextual encoding, safe DOM APIs |
| **URL/SSRF injection** | URL/DNS/IP check lỗi → không fetch | Scheme/host/IP/redirect policy, egress controls |
| **Header/CRLF injection** | Header validation lỗi → không nối raw header | Structured header API, control validation |
| **CSV injection** | Formula-safe export lỗi → không xuất raw risky cell | CSV/Spreadsheet output policy |
| **Deserialization** | Parser reject/over budget → không try unsafe fallback | Input/parser resource limits and safe formats |
| **Regex ReDoS** | Regex/validator timeout → reject/pause processing | Bounded input, safe regex engine/pattern |
| **BOLA/mass assignment** | Tenant/scope unknown → không read/update | Per-resource authorization, DTO allowlist |
| **Prompt injection** | Tool policy unavailable → no tool action | Instruction/data separation, tool-scoped auth |
| **Audit and compliance** | Mandatory evidence unavailable → follow defined no-commit policy | Protected audit capture, integrity/retention |

**Fail closed là cách xử lý khi một kiểm soát không thể hoạt động đúng; không phải phương pháp duy nhất để chống injection.** Nếu không có prepared statements, authorization hay output encoding ngay từ đầu, việc từ chối khi xảy ra exception không thể ngăn mọi khai thác thành công.

## 72. Tổng kết

**Fail closed** có nghĩa: **chỉ cho phép một hành động được bảo vệ khi điều kiện bảo mật bắt buộc đã được xác nhận**; lỗi, timeout, missing policy, invalid input hoặc result không xác định **không được vô tình tạo ra quyền mới**.

Năm nguyên tắc cần giữ:

1. **Permit phải rõ ràng và đúng scope.** Subject, action, resource, tenant và policy version/expiry phải gắn với thao tác thực.
2. **Deny khác Indeterminate.** Cả hai đều không thực thi protected action, nhưng lỗi ứng dụng, HTTP status, retry và observability phải phân biệt.
3. **Đặt gate trước side effects.** Không enqueue/export/update trước khi xác minh; dùng transaction/outbox/idempotency cho những tác vụ không thể rollback bằng một câu lệnh.
4. **Không fallback sang đường yếu hơn.** Khi SQL binding, NoSQL schema, sanitizer, URL/file check hoặc tool policy lỗi, không dùng raw strings, broad queries, admin roles hoặc permit-all.
5. **Thiết kế availability một cách có chủ đích.** Public/static/read-only safe paths có thể tiếp tục theo policy; protected access, logs và break-glass paths cần explicit rules, bounded recovery và tests.

Một quy trình tiêu biểu:

```text
Bounded input
  -> strict parsing/validation
  -> authenticated principal
  -> scoped policy evaluation
  -> Permit? 
       yes -> safe interpreter boundary -> transaction/outbox
       no/unknown -> no protected side effect
  -> bounded, redacted error/telemetry
```

Mục tiêu cuối cùng không phải trả thật nhiều lỗi, mà là **biến những lỗi không thể tránh khỏi thành hành vi dự đoán được, có thể điều tra và không mở rộng quyền**. Trong phòng ngừa injection, một đường xử lý lỗi an toàn phải giữ nguyên mọi ranh giới dữ liệu–cú pháp và danh tính–quyền, ngay cả khi những thành phần phụ thuộc đang gặp sự cố.
