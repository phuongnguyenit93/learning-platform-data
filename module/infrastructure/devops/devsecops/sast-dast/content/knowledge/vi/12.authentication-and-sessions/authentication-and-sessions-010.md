# Ngăn lộ token và mật khẩu trong cấu hình, log và báo cáo

Một hệ thống có thể dùng HTTPS, MFA và thư viện xác thực tốt nhưng vẫn bị chiếm quyền khi **mật khẩu, session cookie, access token hoặc API key bị ghi vào log, URL hoặc báo cáo kiểm thử**. Rủi ro không chỉ xảy ra tại màn hình đăng nhập: reverse proxy có thể lưu query string; Java application in request headers lúc debug; CI xuất environment; hoặc bản ghi ZAP/HAR chứa cookie được đính kèm vào ticket có nhiều người xem.

Bài thuộc chương **Đăng nhập và phiên** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là bảo vệ credential trong cấu hình, mã nguồn, hệ thống quan sát và artifacts của **Semgrep, CodeQL, OWASP ZAP**, rồi xác minh các biện pháp trong **CI/CD**. Phân tích tĩnh (SAST) có thể phát hiện đường truyền dữ liệu nhạy cảm đến logger, URL builder hay response; kiểm thử động (DAST) giúp kiểm tra hành vi HTTP và cách xuất báo cáo trên staging. Hai phương pháp bổ sung cho nhau nhưng không thay thế quy trình quản lý bí mật và ứng phó sự cố.

**Sau bài học, bạn có thể:**

- Phân biệt bí mật xác thực, dữ liệu nhận dạng và metadata có thể chia sẻ.
- Xác định nguồn bí mật (*source*) và điểm phát tán (*sink*) qua code, cấu hình, log, trace, báo cáo và CI artifacts.
- Thiết lập ứng dụng Spring tránh hardcoded credential, không log request chứa bí mật, cấu hình cookie/token hợp lý.
- Đọc và kiểm chứng cảnh báo Semgrep/CodeQL; phân biệt finding thật, cảnh báo heuristic và điểm mù của scanner.
- Kiểm tra bằng canary giả trên môi trường được cấp phép, sanitize kết quả ZAP/HAR/SARIF, xây quality gate và playbook thu hồi bí mật.

> **Nguyên tắc:** Không dùng token, mật khẩu hoặc tài khoản thật làm fixture để kiểm thử khả năng rò rỉ. Khi phát hiện credential thực đã lộ, cần giới hạn phát tán và kích hoạt quy trình thu hồi/luân chuyển, không sao chép giá trị để “thử” ở nơi khác.

## 1. Bí mật nào có thể gây chiếm quyền?

| Loại | Ví dụ | Rủi ro khi lộ | Kiểm soát tối thiểu |
|---|---|---|---|
| Password | Mật khẩu gửi qua form đăng nhập | Chiếm tài khoản, tái sử dụng ở dịch vụ khác | Không log; không lưu plaintext; password hashing chuyên dụng ở server |
| Access token | Bearer JWT hoặc opaque token | Gọi API trong phạm vi quyền của token | Không xuất ra URL/log; quyền tối thiểu, tuổi thọ phù hợp |
| Refresh token | Credential lấy access token mới | Duy trì truy cập lâu hơn | Bảo vệ mạnh, rotation/revocation theo thiết kế |
| Session cookie | Cookie phiên server hoặc token phiên | Chiếm phiên còn hiệu lực | `Secure`, `HttpOnly`, `SameSite` thích hợp; giới hạn lifetime |
| API key/client secret | Credential gọi đối tác, service-to-service | Lộ dữ liệu, phát sinh chi phí, giả mạo dịch vụ | Secret manager, scope tối thiểu, luân chuyển |
| Private/signing key | Khóa ký token, khóa TLS/mTLS | Giả mạo danh tính hoặc ảnh hưởng giao tiếp | Quản lý khóa tập trung, quyền hạn chặt |
| Recovery/reset token | Token dùng một lần để đặt lại mật khẩu | Đổi thông tin đăng nhập | Một lần dùng, hết hạn ngắn, tránh log URL |
| Anti-CSRF token/nonce | Token ngăn giả mạo request | Giảm hiệu quả cơ chế bảo vệ trong một số threat model | Không phát tán ngoài phạm vi sử dụng |
| User ID, email, tenant ID | Định danh/metadata | Rủi ro riêng tư hoặc suy luận thông tin | Tối thiểu hóa, phân quyền, retention phù hợp |

**Không phải mọi chuỗi có chữ “token” là bí mật**, nhưng cũng không phải bí mật nào có tên `password`. Một header nội bộ, cookie tự đặt tên hay một field `integrationCredential` vẫn có thể cấp quyền. Secret scanning theo từ khóa chỉ là một lớp phát hiện.

**JWT không mặc nhiên được mã hóa:** JWT dạng phổ biến chứa header/payload mã hóa Base64URL, có thể đọc được. Base64 và URL encoding chỉ thay đổi cách biểu diễn, không bảo vệ token. Nếu giá trị là bearer credential, chỉ cần nắm toàn chuỗi có thể đủ để sử dụng trong thời hạn hợp lệ, tùy ràng buộc token.

**Token đã hết hạn vẫn có thể chứa thông tin nhạy cảm**, nhưng đánh giá sự cố cần phân biệt còn hiệu lực hay đã thu hồi, phạm vi quyền, khả năng bị sao chép và đối tượng có thể xem nơi rò rỉ.

## 2. Vẽ đường rò rỉ: source → sink → người có thể đọc

Trong bài toán này, **source** là điểm chương trình nhận hoặc tạo ra dữ liệu bí mật; **sink** là nơi bí mật được ghi ra ngoài vùng cần thiết.

```mermaid
flowchart LR
    A["Secret manager / CI vault"] --> B["Ứng dụng / runner"]
    C["Login body / Authorization / Cookie"] --> B
    B --> D{"Mục đích sử dụng"}
    D -->|Cần thiết| E["Auth middleware / API client"]
    D -->|Không cần| F["Logger / trace / exception"]
    D -->|Không cần| G["URL / redirect / Referer"]
    D -->|Không cần| H["ZAP / HAR / SARIF / CI artifact"]
    F --> I["Log store / ticket / dashboard"]
    G --> I
    H --> I
```

**Ranh giới tin cậy cần ghi rõ:** client–server, app–logging backend, CI runner–artifact storage, scanner–report server, nhóm bảo mật–bên thứ ba, staging–production và bộ nhớ tiến trình–storage dài hạn.

Ví dụ chuỗi rò rỉ thường gặp:

1. Runner lấy `DAST_TEST_TOKEN` từ vault.
2. Một bước debug in header `Authorization` hoặc environment.
3. CI giữ log và đăng artifact ZAP/HAR, quyền xem rộng hơn người được cấp token.
4. Nội dung được copy vào ticket hoặc gửi qua chat.
5. Token vẫn còn hiệu lực sau khi job kết thúc.

Ở đây **secret manager giải quyết bước cấp phát**, không giải quyết các bản sao ở log, HAR hoặc ticket. Cần bảo vệ xuyên suốt vòng đời: cấp phát tối thiểu, không log, giảm quyền truy cập, hạn sử dụng, kiểm tra trước khi xuất và khả năng thu hồi.

### Lập inventory source/sink

| Source | Sink có nguy cơ | Cách xác minh |
|---|---|---|
| `LoginRequest.password` | Controller log, DTO `toString()`, exception | Xem code và log bằng canary giả |
| `request.getHeader("Authorization")` | Logging filter, APM, outbound URL | Review logger và quan sát trace test |
| `Cookie` / `Set-Cookie` | Reverse proxy/access log, ZAP history | Kiểm tra log format và report |
| Secret manager response | Startup config dump, exception | Kiểm tra việc in config và quyền đọc |
| Refresh token từ auth server | Browser trace, HAR, CI upload | Soát artifact được xuất |
| Hardcoded key trong source | Semgrep JSON, CodeQL SARIF snippet, ticket | Không copy giá trị vào báo cáo |
| Credential trong DB connection URL | JDBC/HTTP client debug log | Kiểm tra lệnh khởi tạo và thư viện |

## 3. Cấu hình an toàn: không commit credential

**Không nhúng password/API key/private key thật** vào mã, test fixture, Spring YAML, Dockerfile, Helm chart hoặc các file mẫu trong repository. Sử dụng secret manager, cơ chế cấp secret của môi trường hoặc workload identity/short-lived credentials khi hạ tầng hỗ trợ.

Ví dụ không nên làm:

```yaml
spring:
  datasource:
    username: app
    password: "HardcodedPasswordForDemo" # Không dùng trong dự án
thirdparty:
  api-key: "example-static-key"          # Không dùng trong dự án
```

Cấu hình Spring Boot dùng placeholder:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
thirdparty:
  api-key: ${THIRDPARTY_API_KEY}
```

Các placeholder này được thay bằng biến được cấp qua deployment/secret integration có kiểm soát. **Chỉ chuyển secret sang biến môi trường không tự làm nó an toàn**: giá trị vẫn có thể bị in khi debug, lộ qua process diagnostics/heap dump hoặc bị đọc bởi người có quyền vận hành tương ứng. Không đặt fallback chứa credential thật như `${DB_PASSWORD:hardcoded-password}`. Thiếu credential bắt buộc nên khiến startup thất bại an toàn hoặc chức năng tương ứng được vô hiệu hóa theo thiết kế.

| Kênh cấp phát | Giá trị | Rủi ro còn lại |
|---|---|---|
| Vault / secret manager | Cấp quyền đọc theo service và có audit | App/runner không được log giá trị; kiểm soát cache và rotation |
| Workload identity/OIDC | Tránh duy trì khóa tĩnh dài hạn | Ràng buộc audience, scope, trust policy, tuổi thọ |
| CI encrypted secrets | Cấp lúc job chạy | Code từ fork/PR không tin cậy, command echo, artifact rộng quyền |
| Kubernetes Secret | Cấp qua env hoặc mounted volume | Base64 **không phải encryption**; RBAC, encryption-at-rest và pod access |
| File secret được mount | Giảm nhu cầu literal trong CLI args | Quyền file, backup, lifecycle, xóa theo chính sách |
| Environment variable | Cách tích hợp đơn giản | Không phải vault; debug/diagnostics có thể làm lộ |

### Các chỗ thường bị bỏ quên

- `application-local.yml` hoặc `.env.example` có credential từng dùng thật.
- Docker Compose demo và CI workflow chứa URL dạng `postgres://user:password@host/db`.
- Test snapshot, HAR fixture, screenshot của DevTools và log test được commit.
- Key đã từng xuất hiện trong commit cũ; **xóa ở HEAD không xóa git history hoặc các bản clone**.
- Tập tin cấu hình Helm/Kubernetes đưa credential vào args hoặc annotation có thể bị người có quyền đọc manifest nhìn thấy.
- Debug endpoint, Spring Actuator, crash dump, backup và support bundle chứa thông tin cấu hình.

**Nếu secret thật đã vào git/history, phải đánh giá thu hồi hoặc luân chuyển**, kể cả khi mã mới đã thay nó bằng placeholder. Làm sạch lịch sử có thể cần thiết nhưng không thay thế rotation.

## 4. Token và cookie: bảo vệ đường truyền và nơi lưu

### Không đưa bearer token vào URL

```http
GET /api/profile?access_token=TEST_ONLY_TOKEN_PLACEHOLDER HTTP/1.1
Host: staging.example.test
```

Ví dụ này nguy hiểm về thiết kế: URL có thể được lưu trong access logs, browser history, bookmark, proxy, tracing, screenshot và `Referer` khi điều hướng theo chính sách trình duyệt. Không chuyển token từ query sang fragment rồi mặc nhiên tin là an toàn: JavaScript và browser state vẫn có thể vô tình phát tán.

Đối với API, nên dùng cơ chế được protocol hỗ trợ như **`Authorization: Bearer ...`** trên HTTPS hoặc cookie phiên được bảo vệ theo kiến trúc đã chọn:

```http
GET /api/profile HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
```

Header/cookie vẫn là credential và **không được log**. Chuyển từ query sang header nhưng bật “log tất cả headers” không giải quyết được rò rỉ.

**Trường hợp reset password:** Link reset thường chứa token một lần trong URL. Khi khó tránh, dùng token ngắn hạn/một lần, cấu hình `Referrer-Policy` hợp lý, tránh tài nguyên bên thứ ba không cần thiết trên trang xử lý token, không in URL đầy đủ ở proxy/app log và không cache response nhạy cảm không phù hợp. Việc bảo vệ phải xét toàn bộ đường redirect, không chỉ endpoint backend.

### Thuộc tính cookie không phải tính năng che log

- `Secure` yêu cầu cookie được gửi trên kết nối HTTPS phù hợp, không bảo vệ cookie nếu server log header.
- `HttpOnly` ngăn JavaScript thông thường đọc cookie qua `document.cookie`, nhưng browser vẫn gửi cookie và proxy có thể ghi lại.
- `SameSite=Strict/Lax/None` cần chọn theo flow và biện pháp chống CSRF; `SameSite=None` yêu cầu `Secure` trên các browser hiện đại.
- `Path`, `Domain`, expiry, session rotation và logout invalidation phải được đánh giá theo luồng ứng dụng.
- Cookie bị đưa vào HAR hoặc trace vẫn là bí mật dù có `HttpOnly`.

Đối với SPA, lưu access/refresh token dài hạn trong `localStorage` tạo thêm rủi ro nếu JavaScript trong origin bị chiếm quyền do XSS. Có thể cân nhắc **BFF/server-side session** cùng cookie được bảo vệ và CSRF defenses phù hợp thay vì để client giữ bí mật dài hạn.

## 5. Logging Java/Spring: không dump request và credential

Ví dụ không an toàn:

```java
// Không dùng trong ứng dụng thật.
log.info("login username={} password={}", username, password);
log.debug("Auth header={}", request.getHeader("Authorization"));
log.warn("login failed; body={}", requestBody);
log.info("user details={}", credentialsObject);
```

Ngay cả khi gọi `log.debug`, một lúc nào đó môi trường có thể bật DEBUG để xử lý incident. Cấu trúc object và `toString()` có thể để lộ password dù không truyền trực tiếp biến `password`. Các sink khác gồm request logging filter, exception message, MDC/trace baggage, HTTP client wire logger và ORM driver debug.

### Chỉ ghi các trường nằm trong allowlist

Một filter Spring Boot 3+ minh họa cách ghi method, status và ID do **server tự tạo**, không ghi URL/raw query, headers, cookies, body:

```java
import java.io.IOException;
import java.util.UUID;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class SafeRequestSummaryFilter extends OncePerRequestFilter {
    private static final Logger log =
        LoggerFactory.getLogger(SafeRequestSummaryFilter.class);

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        try {
            chain.doFilter(request, response);
        } finally {
            log.info("http_request method={} status={} request_id={}",
                request.getMethod(), response.getStatus(), requestId);
        }
    }
}
```

**Giới hạn:** Mẫu chỉ xử lý filter này, không tự tắt log ở reverse proxy, APM, HTTP client hay filter khác. Một route template kiểu `/api/orders/{id}` có thể hữu ích cho monitoring, nhưng không nên log `request.getRequestURI()` trực tiếp nếu path có token/ID nhạy cảm. Dữ liệu nhận dạng user và IP cũng cần được tối thiểu hóa theo chính sách riêng tư.

### Event xác thực có cấu trúc

```json
{
  "event": "authentication_failed",
  "outcome": "denied",
  "reason_code": "INVALID_CREDENTIALS",
  "request_id": "test-generated-request-id",
  "service": "auth-api"
}
```

Log trên không chứa raw password, password hash, bearer token, refresh token, session ID hay full HTTP message. ID sự kiện phải được tạo riêng; không dùng vài ký tự cuối của token làm “request ID” trừ khi đã có thiết kế và đánh giá rủi ro cụ thể.

**Structured logging giúp chống nhiều lỗi định dạng/log injection** nhưng không tự lọc secrets: nếu đưa token vào trường JSON, nó vẫn bị lộ. Thông điệp lỗi cũng cần tránh đưa đầu vào của user trực tiếp vào phần có thể chứa ký tự xuống dòng, header hoặc URL nhạy cảm.

## 6. Những tầng log và quan sát dễ bị quên

| Tầng | Có thể chứa gì? | Kiểm soát cần xác minh |
|---|---|---|
| Reverse proxy / web server | URL + query, client headers, identity | Log format an toàn, không log headers bí mật, hạn chế quyền đọc |
| API gateway / WAF | Request body/header, policy trace | Redaction, sampling, RBAC, retention |
| Java app / Spring filters | Password, token, DTO, exception | Field allowlist; không dump object/request |
| HTTP client | Outbound Authorization, inbound Set-Cookie, URL có key | Tắt/sanitize wire logging |
| JDBC/ORM | Connection string, query values, DSN | Không log credential/PII trong SQL debug |
| APM/distributed trace | Span attributes, baggage, exception, query | Scrubbing, sampling, không nhúng token vào tags |
| Container | stdout/stderr, debug environment | Giới hạn người xem log, không print env |
| CI runner | `set -x`, command arguments, test output | Không echo credential, token scope tối thiểu |
| Crash/heap dump | Token còn trong memory | Giới hạn tạo và quyền đọc, mã hóa, retention |
| Browser DevTools | HAR, screenshots, cookie, storage | Chỉ dùng test accounts và bảo vệ file xuất |

Đây là **các điểm cần rà soát**, không khẳng định mọi sản phẩm mặc định log toàn bộ trường trên. Hãy kiểm tra cấu hình thực tế và phiên bản đang chạy.

**Masking không phải biện pháp duy nhất.** Nhiều CI provider có thể che secret đã đăng ký trong text log, nhưng có thể bỏ sót token mới tạo lúc runtime, dữ liệu bị encode, cắt nhỏ, transform, hoặc bản sao trong screenshot/HAR. Một plugin cũng có thể gửi secret ra mạng trước khi log masking hoạt động. Không in token thật để “thử độ mạnh của masking”.

**Log level là một điều kiện cấu hình:** `INFO` hôm nay không bảo đảm `DEBUG` sẽ không được bật ngày mai. Review và test các nhánh debug/error chứa credential, không chỉ nhánh thông thường.

## 7. Báo cáo ZAP, HAR, SARIF cũng là dữ liệu nhạy cảm

### DAST / OWASP ZAP

ZAP cần quan sát HTTP messages nên **có khả năng nhìn thấy**:

- `Authorization`, `Cookie`, `Set-Cookie` và custom auth headers.
- Login body, OTP test, access/refresh token response.
- Reset-password URL, callback query, URL có API key.
- Nội dung response có thông tin riêng tư.
- Browser trace, screenshots, HAR và request history.

Một báo cáo passive scan có thể kèm request URL/evidence từ traffic đã quan sát; **passive** mô tả cách scanner phân tích, không đồng nghĩa raw history đã được che. Không mặc định mọi phiên bản hoặc plugin ZAP đều tự redact hết secrets.

Quy trình xử lý phù hợp:

1. Tạo tài khoản **staging test-only** với quyền tối thiểu, có thể thu hồi; không nhập production secret vào scanner.
2. Cấu hình ZAP context, authentication, users và scope được phê duyệt; giữ session của mỗi role tách biệt.
3. Chỉ quét host/API được phép; không gửi active scan tới IdP/đối tác ngoài scope.
4. Thu thập finding metadata, method + **route template**, CWE, severity, evidence đã được xem xét thay vì upload nguyên request/response.
5. Trước khi chia sẻ, kiểm tra **path, query, headers, cookies, body, evidence, screenshots**; redact đúng schema và ngữ cảnh.
6. Nếu cần raw HAR để điều tra, giữ tại kho hạn chế quyền, mã hóa và retention ngắn; không đính kèm ticket công khai.
7. Sau khi dùng xong, thu hồi token/test session theo policy, đặc biệt khi artifact được chia sẻ rộng.

### SAST / Semgrep / CodeQL

Report Semgrep JSON, CodeQL SARIF hoặc CI code-scanning dashboard có thể chứa:

- File path, line number, code snippet có API key hardcoded.
- Source/sink code flow gồm tên biến và literal nhạy cảm.
- Error message hoặc metadata nội bộ.
- Fixture và test values được commit nhầm.

**SARIF là định dạng báo cáo, không tự động xóa secret.** Nếu secret scanning tìm thấy API key, report nên ghi loại credential, rule ID, vị trí, trạng thái xác minh và tham chiếu có quyền truy cập, **không sao chép nguyên key** sang issue hoặc chat.

Ví dụ report tối thiểu:

```json
{
  "finding_id": "AUTH-LOG-001",
  "category": "credential-exposure",
  "location": "AuthLoggingFilter.java:42",
  "entry_point": "POST /api/login",
  "sensitive_field": "Authorization header",
  "evidence": "[REDACTED]",
  "environment": "staging",
  "status": "NEEDS_VERIFICATION"
}
```

Nếu cần lưu bản chứng cứ thô, sử dụng **reference được kiểm soát**, tránh in dữ liệu thật trong trường evidence. Báo cáo được công bố rộng nên chỉ chứa metadata đã được cho phép.

## 8. Che dữ liệu đúng cách: tránh giả an toàn

**Thứ tự ưu tiên:** (1) không thu thập → (2) chỉ ghi field được phép → (3) redact trong những field thật sự bắt buộc → (4) kiểm tra report → (5) lưu có quyền/retention.

Ví dụ pseudo-logic:

```text
raw_exchange = request/response dùng tạm trong vùng kiểm thử cách ly
safe_report = {
  finding_id: verifiedRuleId,
  method: approvedMethod,
  route_template: sanitizedRoute,
  status_code: responseStatus,
  severity: severity,
  evidence_reference: restrictedEvidenceId
}
verify_no_credentials(safe_report)
publish_only(safe_report)
```

| Kỹ thuật | Giúp được gì | Không được suy diễn |
|---|---|---|
| Allowlist fields | Tránh ghi secret từ đầu | Mọi giá trị trong field cho phép đều vô hại |
| Redact header/body theo schema | Loại credential ở vị trí đã biết | Bao phủ custom header, encoded token, secret ở path |
| Masking ở UI | Hạn chế nhìn thấy trong một màn hình | Bản gốc không tồn tại trong storage/export |
| Tokenization | Thay giá trị bằng ID khi kho ánh xạ được kiểm soát | ID thay thế luôn không thể truy ngược |
| Hash một chiều | Có ứng dụng kiểm tra tính toàn vẹn trong threat model rõ | Password/token entropy thấp trở thành dữ liệu công khai |
| Base64/URL encoding | Đổi cách biểu diễn | Có cơ chế mã hóa bí mật |
| Encryption at rest | Bảo vệ trước một số loại truy cập trái phép storage | Người có quyền đọc sẽ không bao giờ thấy secret |
| Retention ngắn | Giảm thời gian bản sao tồn tại | Credential đã bị sao chép không còn dùng được |

Không đủ nếu chỉ thay chuỗi `Bearer ` bằng `Bearer [REDACTED]`: token có thể nằm trong cookie, URL query, path, JSON body, XML, custom header hay phần evidence đã được định dạng khác. Đừng để redaction regex quá rộng xóa sạch bằng chứng khiến scanner đưa ra kết luận sai; cần xác minh bằng fixture có cả case nên che và case được phép lưu.

**Lưu ý riêng về ID:** Route template có thể làm lộ ít thông tin hơn URL đầy đủ. Tuy nhiên, cả path và query đều có thể chứa email, token hoặc ID riêng; phải xử lý cả hai. Đếm route và sự kiện thay vì sao chép nguyên URL nếu không thật sự cần.

## 9. Semgrep: phát hiện nơi logger nhận credential

Một rule Semgrep cho Java có thể dùng **heuristic theo tên biến** để tìm điểm cần review, ví dụ:

```yaml
rules:
  - id: java-credential-logging-review
    languages: [java]
    severity: WARNING
    message: Biến có tên gợi ý credential đang được truyền vào logger.
    metadata:
      category: security
      cwe: "CWE-532"
    patterns:
      - pattern: $LOG.$METHOD(..., $VALUE)
      - metavariable-regex:
          metavariable: $VALUE
          regex: "(?i).*(password|passwd|token|secret|api[_-]?key).*"
```

Nếu lưu rule vào `rules/credential-logging.yml`, có thể chạy:

```bash
semgrep scan --config rules/credential-logging.yml \
  --json --output semgrep-credential-results.json .
```

**Giới hạn của rule:**

- Nó đánh dấu **ứng viên**, không chứng minh dữ liệu là credential thật.
- Có thể bắt `log.info("{}", accessToken)`, nhưng bỏ sót `log.info("{}", credentials.toString())`, wrapper, request logging, exception hoặc biến chỉ tên `value`.
- Có thể cảnh báo `maskedToken` hoặc `tokenCount` dù dữ liệu thực sự không chứa secret; phải đọc implementation.
- Các phương thức logging/cấu trúc lời gọi khác nhau có thể cần pattern riêng; mọi kết quả phải được chạy thử trên phiên bản Semgrep thực dùng.
- Regex trên tên không thay cho taint flow xuyên hàm; với source-to-sink rule cần model request headers, config providers, helper và logger sink.

Test fixture:

```java
class CredentialLogExample {
    private static final org.slf4j.Logger log =
        org.slf4j.LoggerFactory.getLogger(CredentialLogExample.class);

    void bad(String accessToken) {
        // ruleid: java-credential-logging-review
        log.info("token={}", accessToken);
    }

    void good() {
        // ok: java-credential-logging-review
        log.info("authentication result=denied");
    }

    void needsReview(String maskedToken) {
        // Có thể match heuristic; cần xem giá trị có thực sự đã che không.
        log.info("masked={}", maskedToken);
    }
}
```

**Secret scanning khác SAST:** secret scanner tìm literal/key bị đưa vào repository hoặc artifact; taint rule tìm đường từ dữ liệu bí mật ở runtime đến sink; review tìm logic/wrapper mà model chưa hiểu. Một lượt secret scan sạch **không chứng minh** `Authorization` không bị log khi app chạy.

## 10. CodeQL: theo đường dữ liệu nhạy cảm đến log và telemetry

CodeQL có thể truy vết các đường dataflow ở Java/Spring nếu query và model hỗ trợ. Hãy mô tả API trước khi triển khai query hoặc model-as-data:

```text
SOURCE:
  request.getHeader("Authorization")
  request.getCookies()
  LoginRequest.password
  tokenProvider.getAccessToken()
  secretProvider.readSecret()

PROPAGATION:
  helper return value
  DTO field / builder / format string / exception message

SINK:
  Logger.info/debug/error(...)
  AuditEvent.rawPayload
  TelemetrySpan.setAttribute(...)
  URL/query builder
  HTTP response/redirect trả credential ngoài hợp đồng
```

Đây là **đặc tả khái niệm**, không phải QL có thể chạy nguyên văn. Cú pháp Query/DataFlow, signature của API và model extension phụ thuộc ngôn ngữ và phiên bản. Khi đánh giá alert:

1. Source có thực sự là raw credential? Một biến chỉ mang loại xác thực không phải secret.
2. Code flow có đi qua wrapper/DTO và đúng phiên bản artifact không?
3. Logger đang ghi giá trị hay chỉ ghi status/event ID?
4. Nhánh log có thể được bật ở debug/error/incident mode không?
5. Database CodeQL có bao phủ controller, filter và logging helper không?
6. Có tầng proxy/APM ngoài code còn ghi request/response không?

**False positive:** rule hiểu nhầm giá trị đã được thay bằng ID sự kiện. **False negative:** wrapper logger hoặc method thư viện không được model, source nằm trong body/session ngoài đường query quan sát. Không kết luận lỗi thật/sai chỉ dựa trên một scanner hay số finding.

## 11. Kiểm thử có kiểm soát bằng canary giả

Để xác nhận không có dữ liệu xác thực bị sao chép sang log/report, dùng một chuỗi **chỉ dành cho test**, không có quyền đăng nhập thật, chẳng hạn `TEST_ONLY_CREDENTIAL_CANARY_001`:

1. Dùng canary làm giá trị đầu vào trong một luồng xác thực mock/staging được cấp quyền.
2. Kích hoạt nhánh thành công, thất bại, exception và debug nếu an toàn.
3. Kiểm tra app logs, reverse proxy/APM logs thuộc phạm vi cho phép, CI job output và exported ZAP/HAR artifacts.
4. Xác nhận canary bị loại khỏi report được publish; ghi metadata finding, không in nguyên dòng nhạy cảm.
5. Kiểm tra các đường khác: `Authorization`, `Cookie`, body fields, query token, redirect và session refresh.

Ví dụ JUnit 5 + Spring Boot Test minh họa:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class AuthenticationLoggingTest {
    private static final String CANARY =
        "TEST_ONLY_CREDENTIAL_CANARY_001";

    @Test
    void doesNotPrintCredentials(CapturedOutput output) {
        TestAuthService service = new TestAuthService();
        service.rejectTestCredential(CANARY);
        assertThat(output.getAll()).doesNotContain(CANARY);
    }

    static class TestAuthService {
        void rejectTestCredential(String ignored) {
            org.slf4j.LoggerFactory.getLogger(getClass())
                .info("authentication result=denied");
        }
    }
}
```

**Giới hạn:** Mẫu trên chỉ kiểm tra test double; production cần integration test trên service/filter thật, thêm proxy và artifact exporter. Nếu assertion fail, framework test có thể in lại canary trong log lỗi, nên **không dùng secret thật**. Một test canary sạch chỉ chứng minh những đường đã kiểm tra, không chứng minh mọi plugin/branch/runtime đều không rò rỉ.

### Ma trận DAST và log kiểm chứng

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| `AUTH-SEC-01` | Login sai bằng password test | Log chỉ có outcome/error code; không có password/body |
| `AUTH-SEC-02` | Gọi API bằng bearer token test | Không có raw Authorization trong URL, response hoặc báo cáo xuất |
| `AUTH-SEC-03` | Server cấp cookie phiên | Cookie flags phù hợp; không in giá trị session |
| `AUTH-SEC-04` | Logout/refresh rotation | Token cũ bị thu hồi theo cơ chế ứng dụng |
| `AUTH-SEC-05` | Reset/login callback | Không phát tán token vào access log/referrer ngoài thiết kế |
| `AUTH-SEC-06` | Xuất ZAP/HAR đã sanitize | Không chứa cookie, bearer, OTP hoặc token trong evidence |
| `AUTH-SEC-07` | API lỗi 4xx/5xx với request có token giả | Exception/log/error response không làm lộ canary |
| `AUTH-SEC-08` | Staging bật debug có kiểm soát | Không dump token; hoặc mode debug này bị policy cấm |

**DAST không thể tự đọc mọi backend log**. Khi scanner không có quyền xem log/trace, phải ghi `NOT_VERIFIED` cho kênh đó, không tuyên bố an toàn. Chỉ mở quyền truy cập log cần thiết cho người/automation được cấp phép.

## 12. CI/CD: phòng ngừa, kiểm tra và phát hành báo cáo

```mermaid
flowchart LR
    A["Commit / PR"] --> B["Secret scan + Semgrep/CodeQL"]
    B --> C["Review code/config logging"]
    C --> D["Build & canary regression tests"]
    D --> E["Deploy staging + test accounts"]
    E --> F["ZAP / API tests có scope"]
    F --> G["Sanitize + scan output artifacts"]
    G --> H{"Quality gate đạt?"}
    H -->|Không| I["Sửa hoặc xử lý secret đã lộ"]
    I --> B
    H -->|Có| J["Publish report tối thiểu, có RBAC/retention"]
```

### Trước khi merge

- Chạy secret scanning cho commit mới và repo theo chính sách; phân biệt fixture với credential thật, không in nguyên giá trị secret phát hiện.
- SAST tìm logging raw token/password, URL query chứa credential, exception/DTO serialization nguy hiểm.
- Review cấu hình `logging.level`, HTTP client wire logs, gateway log format, tracing và reverse proxy.
- Không dùng PR comment, chatbot hoặc ticket công khai để chuyển secret thật phục vụ triage.

### Trong build và test

- Dùng tài khoản staging ít quyền, secret có thời hạn ngắn; không đưa production secrets vào runner thực thi code chưa tin cậy.
- Tránh `set -x`, `printenv`, debug dumps và in CLI args chứa credential.
- Ưu tiên workload identity/secret mounts khi tool hỗ trợ; secret trong process args có thể bị đọc qua diagnostics tùy môi trường.
- Không coi CI masking là bằng chứng đã an toàn; thử bằng canary vô hại.
- Nếu scanner lỗi hoặc không tạo được báo cáo, ghi rõ `SCAN_FAILED`/`REPORT_UNVERIFIED`, không coi là “0 vấn đề”.

### Sau khi chạy ZAP

- Chỉ xuất finding metadata, route template, mã CWE, severity, owner và bằng chứng đã redact; đừng upload nguyên HTTP history vô điều kiện.
- Với raw HAR/trace bắt buộc giữ cho điều tra, dùng storage có quyền hạn, mã hóa và retention riêng.
- Kiểm tra lại artifact sau sanitize; scanner output, screenshots và browser trace có thể chứa dữ liệu mà JSON report không chứa.
- Thu hồi token test khi kết thúc nếu điều kiện rủi ro yêu cầu; session của mỗi role phải được tách riêng.

| Kết quả | Hành động gợi ý |
|---|---|
| Credential thật trong commit hoặc artifact | Chặn publish, kích hoạt quy trình ứng phó và rotation |
| Code mới log raw Authorization/password | Yêu cầu sửa trước merge theo policy |
| Semgrep báo `maskedToken` nhưng output thực sự không nhạy cảm | Review, ghi bằng chứng, chỉnh rule/suppression hẹp |
| Canary xuất hiện trong report sau sanitize | Fail gate, xác định sink và khắc phục |
| Không kiểm chứng được log/report vì job lỗi | Report chưa hợp lệ; không đưa ra kết luận an toàn |
| SAST finding còn thật nhưng DAST không tái hiện | Tiếp tục triage code và nhánh runtime, không đóng vì thiếu alert |
| Đã sửa nguồn rò + rotate khi cần + test đạt | Đánh dấu khắc phục sau khi xác minh artifact được triển khai |

## 13. Quy trình ứng phó khi đã lộ credential

Nếu phát hiện password, token, signing key hoặc session cookie thật đã được đưa vào log/report:

1. **Ngăn phát tán thêm:** hạn chế quyền đọc artifact/ticket, ngừng job tiếp tục xuất dữ liệu nếu được phép, tránh gửi thêm bản sao.
2. **Đánh giá phạm vi:** loại credential, quyền, môi trường, thời gian còn hiệu lực, vị trí tồn tại và ai đã có thể truy cập. Không sao chép raw secret vào incident notes.
3. **Thu hồi/luân chuyển:** revoke phiên hoặc access/refresh tokens; đổi password/API key; thay signing secret theo kế hoạch hệ thống phù hợp. Việc rotate signing key có thể ảnh hưởng nhiều user, cần phối hợp vận hành.
4. **Rà soát dấu hiệu lạm dụng:** sử dụng audit logs và quan sát truy cập theo quyền, giữ bằng chứng đúng chính sách.
5. **Xử lý bản sao:** git history, CI logs, dashboards, HAR/SARIF, issue, chat/email, backup. Xóa bản sao không thay thế thu hồi.
6. **Sửa nguyên nhân gốc:** code logger, config, proxy/APM, script CI, exporter hoặc quyền truy cập báo cáo.
7. **Test hồi quy:** dùng canary giả để bảo đảm cùng đường rò không tiếp tục xuất hiện; kiểm tra nhánh lỗi và debug.
8. **Theo dõi và thông báo:** theo quy trình incident response, lưu owner và ngày hoàn thành từng hạng mục.

Token hết hạn hoặc artifact đã xóa **không tự chứng minh đã xử lý hết sự cố**. Nếu code vẫn log token mới hoặc một bản sao chưa được kiểm soát, nguy cơ tái diễn còn nguyên.

## 14. Bài thực hành: hệ thống đăng nhập Spring và báo cáo ZAP

**Bối cảnh:** API Spring có `POST /api/login`, `GET /api/profile`, filter ghi HTTP request, một pipeline CI dùng Semgrep/CodeQL và ZAP. Môi trường staging có tài khoản test riêng; không được phép dùng thông tin xác thực production.

### Nhiệm vụ 1 — Tìm source/sink

Lập bảng cho `LoginRequest.password`, `Authorization`, cookie phiên, `DB_PASSWORD` và OAuth refresh token. Xác định từng sink: application filter, proxy access log, APM, SARIF snippet, ZAP history và CI artifact. Mỗi nhận định phải có bằng chứng hoặc được ghi `NEEDS_VERIFICATION`.

### Nhiệm vụ 2 — Sửa cấu hình và code

Chuyển hardcoded secret khỏi Spring YAML. Đổi logger sang allowlist method, status, request ID do server tạo. Kiểm tra DTO `toString()` và exception handler. Review cookie flags, redirect, cache policy, HTTP wire logger và query token. Chỉ sửa đường cần thiết; không log nguyên request rồi chỉ che một trường.

### Nhiệm vụ 3 — Kiểm tra SAST

Áp dụng rule Semgrep heuristic, phân loại kết quả thật/sai bằng code review. Với CodeQL, mô tả source `getHeader("Authorization")` hoặc `password` và sink logger/telemetry/URL, cùng wrapper cần model. Viết ít nhất hai fixture dương tính và hai fixture âm tính, gồm trường hợp biến đã được che thật sự.

### Nhiệm vụ 4 — Kiểm tra staging và report

Dùng `TEST_ONLY_CREDENTIAL_CANARY_001` qua các đường login thành công/thất bại có kiểm soát. Quan sát log/test output và báo cáo ZAP/HAR được phép truy cập; không in raw body/header vào issue. Kiểm tra bản report chia sẻ rộng chỉ có metadata đã sanitize; raw evidence nếu cần phải ở kho riêng có phân quyền và retention.

### Nhiệm vụ 5 — Mô phỏng sự cố

Giả sử HAR đã được upload nhầm vào một ticket nhiều người xem. Lập runbook gồm giới hạn quyền, xác định loại credential mà **không trích lại giá trị**, thu hồi, điều tra dấu hiệu sử dụng, kiểm tra bản sao, sửa export pipeline và test lại. Không coi “đã sửa ticket” là đã giải quyết toàn bộ sự cố.

### Câu hỏi tự kiểm tra

1. **HTTPS có ngăn backend log password không?** Không. Nó bảo vệ truyền tải, không quyết định nội dung logger.
2. **Chuyển token từ URL sang `Authorization` đã đủ?** Chưa. Header vẫn có thể bị ghi hoặc đưa vào HAR.
3. **Kubernetes Secret được Base64-encode nghĩa là đã mã hóa?** Không. Base64 là encoding.
4. **ZAP passive scan có thể tạo báo cáo chứa cookie không?** Có thể, tùy dữ liệu và cách xuất report.
5. **Semgrep cảnh báo `maskedToken`, có chắc là lỗi?** Không. Cần xem implementation và dữ liệu thực.
6. **Có thể thay mọi secret bằng SHA-256 rồi log thoải mái?** Không. Hash ổn định có thể gây liên kết, và secret yếu vẫn có nguy cơ bị đoán. Cần threat model.
7. **Xóa password khỏi commit mới thì có cần rotation không?** Có nếu giá trị thật từng bị lộ hoặc có khả năng được đọc trong history/bản sao.
8. **Không thấy canary trong app log nghĩa là mọi nơi đều an toàn?** Không. Proxy, APM, ZAP history và CI artifact cần kiểm chứng riêng.
9. **Bật DEBUG ở staging có thể tăng nguy cơ?** Có. Một nhánh log chưa chạy trước đó có thể bắt đầu ghi credentials.
10. **Token đã hết hạn, có thể đóng finding log raw token không?** Không nếu nguồn rò vẫn tồn tại và sẽ làm lộ token mới.

## 15. Checklist trước khi chia sẻ kết quả kiểm thử

- [ ] Source và cấu hình không chứa credential thật; secret được cấp theo scope và vòng đời phù hợp.
- [ ] Password không được log; token không nằm trong URL/query nếu có thể tránh.
- [ ] `Authorization`, `Cookie`, `Set-Cookie` và custom auth headers không bị dump ở app/proxy/APM.
- [ ] Logging dùng allowlist, không in request/response/DTO hoặc toàn bộ environment.
- [ ] Nhánh debug, exception, async và startup đã được rà soát với canary vô hại.
- [ ] Cookie/session/refresh rotation, logout và CSRF protections được đánh giá theo kiến trúc.
- [ ] Secret scanning và SAST có phạm vi rõ; false positive có bằng chứng, không tắt rule hàng loạt.
- [ ] ZAP/HAR/SARIF/JSON, screenshot và trace được kiểm tra và sanitize trước khi publish.
- [ ] Tài khoản DAST là test-only, ít quyền, không sử dụng secret production.
- [ ] Raw artifacts được lưu riêng, có RBAC, mã hóa/retention phù hợp khi bắt buộc giữ.
- [ ] CI phân biệt scanner lỗi, report chưa kiểm chứng, finding thật và ngoại lệ có hạn.
- [ ] Có playbook revoke/rotate, rà soát bản sao và regression tests sau sự cố.
- [ ] Kết luận gắn đúng artifact, commit, môi trường, phạm vi và những phần chưa xác minh.

**Kết luận:** Bảo vệ token và mật khẩu không dừng lại ở secret manager. Credential phải được bảo vệ tại **mọi điểm nó đi qua**, nhất là logger, proxy, tracing, CI logs và artifacts SAST/DAST vốn thường được xem hoặc lưu lâu hơn phiên sử dụng thực tế. **Semgrep/CodeQL** tìm đường rò trong mã, **ZAP** quan sát hành vi HTTP, còn kiểm thử canary và kiểm soát report cung cấp bằng chứng cho CI/CD. Ưu tiên **không ghi bí mật**, giới hạn quyền xem, kiểm tra report trước khi chia sẻ và thu hồi nhanh khi xảy ra rò rỉ là nền tảng giảm nguy cơ chiếm phiên và tài khoản.
