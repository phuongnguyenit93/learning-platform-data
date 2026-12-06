# Lưu token an toàn

## 1. Bài toán của dự án

Access token là credential đại diện cho quyền truy cập API. Với **opaque access token**, chuỗi token không công khai claims để Resource Server tự đọc; Resource Server gửi token tới Authorization Server qua introspection để nhận trạng thái và metadata được phép sử dụng. Tính opaque không làm token bớt nhạy cảm: ai lấy được một Bearer token còn hiệu lực có thể sử dụng nó trong phạm vi mà token cho phép.

**Lưu token an toàn** là thiết kế toàn bộ vòng đời lưu trữ, truyền, sử dụng, hết hạn, thu hồi và xóa token ở từng thành phần. Cần phân biệt ít nhất ba nơi lưu:

1. **Authorization Server (AS):** lưu trạng thái token để introspection và revocation.
2. **Ứng dụng OAuth client/BFF:** lưu access token hoặc refresh token để gọi API thay mặt người dùng.
3. **Resource Server (RS):** thường chỉ nhận token trong request, xác minh qua introspection và có thể cache kết quả trong thời gian giới hạn.

Các nơi này có mục đích và mức tin cậy khác nhau. Không nên dùng một quy tắc lưu trữ duy nhất cho cả ba.

Dự án xây dựng một ứng dụng web kiểu Backend for Frontend (BFF) gọi Orders API bằng opaque token. Trình duyệt chỉ giữ session cookie; BFF giữ OAuth credentials ở phía server; AS lưu bản tra cứu token an toàn; RS nhận Bearer token qua HTTPS và introspect với AS.

### 1.1. Mục tiêu học tập

Sau dự án, người học có thể:

- Giải thích vì sao opaque token vẫn là bí mật có giá trị như Bearer credential.
- Chọn vị trí lưu token phù hợp cho browser, mobile, backend, AS và RS.
- Thiết kế token ngẫu nhiên đủ entropy và lưu lookup digest thay vì raw token tại AS.
- Bảo vệ token cần lưu ở BFF bằng encryption at rest và quản lý khóa.
- Dùng HttpOnly/Secure cookie cho session của BFF, đồng thời bảo vệ CSRF.
- Tránh đưa token vào URL, log, trace, analytics, crash report hoặc support ticket.
- Thiết kế expiry, refresh rotation, revocation, cache TTL và xử lý sự cố rò rỉ.
- Kiểm chứng rằng token không xuất hiện ở nơi lưu trữ hoặc telemetry không được phép.

### 1.2. Kết quả bàn giao của lab

Một bản triển khai thử nghiệm cần có:

| Thành phần | Kết quả mong đợi |
| --- | --- |
| Web browser | Chỉ giữ session cookie; JavaScript không đọc được cookie |
| BFF | Quản lý OAuth login và gọi Orders API ở server side |
| Session store | Lưu session theo cấu hình có kiểm soát; session ID được rotate sau đăng nhập |
| Authorized-client store | Token được mã hóa khi lưu bền vững; chỉ service cần thiết được giải mã |
| Authorization Server | Sinh token ngẫu nhiên; lưu digest và metadata để introspection |
| Resource Server | Nhận token qua Authorization header, introspect và enforce audience/scope |
| Telemetry | Không ghi raw token, refresh token, cookie hoặc Authorization header |
| Tests | Có positive, negative, expiry, revocation, CSRF và secret-leakage checks |

## 2. Threat model: token có thể bị lộ ở đâu?

Token là một bí mật có thể bị sao chép. Kẻ tấn công không cần giải mã opaque token hoặc biết cấu trúc bên trong; chỉ cần lấy được chuỗi token và gửi nó tới resource tương ứng khi token còn hiệu lực.

### 2.1. Tài sản cần bảo vệ

| Tài sản | Tác động khi bị lộ |
| --- | --- |
| Access token | Gọi API trái phép cho tới khi hết hạn, bị revoke hoặc bị sender constraint chặn |
| Refresh token | Có thể xin access token mới; ảnh hưởng thường kéo dài hơn access token |
| BFF session cookie | Chiếm session người dùng nếu cookie/session còn hiệu lực |
| Client secret/private key | Mạo danh OAuth client hoặc gọi endpoint đặc quyền |
| Encryption key/KMS permission | Giải mã hàng loạt token được lưu |
| Introspection response/cache | Làm sai quyết định authentication nếu bị sửa hoặc dùng stale |
| Backup/database dump | Lộ token, metadata, subject hoặc quan hệ client-user |

### 2.2. Các đường rò rỉ phổ biến

- XSS đọc token trong `localStorage`, `sessionStorage` hoặc JavaScript memory.
- Browser extension độc hại, developer console, source map hoặc debug output.
- URL query string bị lưu trong browser history, proxy log, analytics và Referer.
- Reverse proxy, API gateway, APM agent hoặc HTTP client log toàn bộ header.
- Exception message chứa request headers hoặc introspection form body.
- Database dump, snapshot, backup, cache dump hoặc crash dump.
- Container environment, process arguments, heap dump và CI artifact.
- Support ticket/chat chứa token thật được copy để tái hiện lỗi.
- Session fixation, cookie theft, CSRF hoặc thiết bị đầu cuối bị compromise.
- Quyền đọc secret store/KMS quá rộng hoặc khóa dùng chung giữa nhiều ứng dụng.

Không giả định rằng token khó đoán đồng nghĩa với lưu trữ an toàn. Entropy bảo vệ việc đoán token; nó không bảo vệ token đã bị đánh cắp.

### 2.3. Nguyên tắc bảo vệ

1. **Giảm số bản sao:** chỉ lưu token ở thành phần thực sự cần dùng nó.
2. **Giảm thời gian tồn tại:** access token ngắn hạn; refresh token có rotation và giới hạn inactivity.
3. **Giới hạn quyền:** scope, audience, client và tenant chỉ đủ cho use case.
4. **Bảo vệ lúc truyền:** HTTPS/TLS và không đưa token vào URL.
5. **Bảo vệ lúc lưu:** hash token tại AS; mã hóa token cần khôi phục ở BFF/client store.
6. **Giảm quyền truy cập:** service identity, database role, KMS permission và secret access theo least privilege.
7. **Không phát tán qua telemetry:** redact trước khi log, trace hoặc gửi analytics.
8. **Có khả năng thu hồi:** biết token/grant/session nào cần revoke và đo thời gian propagation.

## 3. Chọn cách lưu theo loại client

Không phải ứng dụng nào cũng cần giữ access token ở cùng một nơi.

| Loại ứng dụng | Cách lưu khuyến nghị | Điều cần tránh |
| --- | --- | --- |
| Browser có BFF | Token ở server side; browser giữ opaque session cookie HttpOnly/Secure | Đưa access/refresh token vào localStorage |
| SPA không có BFF | Ưu tiên token trong memory; Authorization Code + PKCE; giảm persistence | Lưu token lâu dài trong localStorage/sessionStorage |
| Native mobile | Keychain/Keystore hoặc secure storage được bảo vệ bởi hệ điều hành | SharedPreferences/plain file/database không mã hóa |
| Desktop native | OS credential vault/keychain | File cấu hình hoặc log chứa token |
| Backend service | Secret manager hoặc encrypted authorized-client store; ưu tiên workload identity khi phù hợp | Hard-code token/secret trong source hoặc image |
| Authorization Server | Lưu token lookup digest và metadata cần thiết | Lưu raw opaque token nếu chỉ cần lookup |
| Resource Server | Xử lý token trong memory trong thời gian request; cache metadata có TTL nếu cần | Persist raw token hoặc log Authorization header |

### 3.1. Browser: ưu tiên BFF

Trong mô hình BFF:

- Browser đăng nhập với BFF.
- BFF thực hiện OAuth Authorization Code flow và giữ access/refresh token ở server side.
- Browser chỉ nhận session cookie có thuộc tính bảo vệ.
- Browser gọi endpoint của BFF; BFF gọi Resource Server bằng access token.
- BFF không trả access token hoặc refresh token về JavaScript.

Session cookie là credential của session BFF, không phải OAuth access token. Nếu cookie bị đánh cắp, session vẫn có thể bị chiếm dụng, vì vậy cần TLS, cookie flags, session rotation, idle timeout, absolute timeout và CSRF defense.

### 3.2. SPA không có BFF

Nếu kiến trúc buộc SPA gọi resource trực tiếp:

- Dùng Authorization Code + PKCE và redirect URI chính xác.
- Giữ access token trong memory càng ngắn càng tốt.
- Không persist refresh token trong Web Storage nếu có lựa chọn an toàn hơn.
- Dùng refresh token rotation/sender-constraining và inactivity expiry theo khả năng của AS.
- Áp dụng Content Security Policy, output encoding, dependency hygiene và XSS controls.
- Không xem memory storage là miễn nhiễm XSS: script độc hại đang chạy trong origin vẫn có thể đọc token đang dùng.

### 3.3. Mobile và desktop

Dùng kho bí mật do hệ điều hành quản lý:

- iOS: Keychain với accessibility class phù hợp vòng đời thiết bị/app.
- Android: Android Keystore để bảo vệ khóa; lưu ciphertext/token reference trong app storage theo thiết kế.
- Desktop: Windows Credential Manager/DPAPI hoặc macOS Keychain/Linux secret service tùy nền tảng.

Cần kiểm tra backup, device migration, rooted/jailbroken device, app reinstall, screen lock và logout behavior. Không tự viết thuật toán mã hóa hoặc dùng một key tĩnh đóng gói trong app; key nằm trong binary có thể bị trích xuất.

## 4. Kiến trúc dự án: BFF + opaque token

### 4.1. Luồng tổng thể

```mermaid
flowchart LR
    B[Browser] -->|HTTPS + session cookie| F[BFF]
    F -->|OAuth access token over TLS| R[Orders Resource Server]
    R -->|RFC 7662 introspection over TLS| A[Authorization Server]
    A --> D[(Token digest + metadata)]
    F --> S[(Encrypted session / authorized-client store)]
    K[KMS / Secret Manager] --> F
    K --> A
```

Browser không nhìn thấy access token. BFF cần lấy token để gọi Orders API; AS cần tra cứu token để trả lời introspection. AS và BFF vì thế có hai cơ chế lưu khác nhau.

### 4.2. Vai trò và ranh giới tin cậy

| Thành phần | Trách nhiệm | Dữ liệu nhạy cảm được phép xử lý |
| --- | --- | --- |
| Browser | Hiển thị UI và giữ session cookie | Session cookie |
| BFF | OAuth client, session management, API proxy | Access/refresh token khi cần gọi API |
| AS | Cấp, introspect, revoke token | Raw token trong thời điểm cấp/nhận introspection; digest và metadata lưu lâu dài |
| RS | Enforce authentication/authorization | Bearer token trong request và principal metadata |
| KMS | Quản lý encryption keys | Key material theo policy; ứng dụng không nên export master key |
| Secret manager | Cấp credentials cho workload | Client secret, private key reference, certificate |

Mỗi service phải có identity riêng. RS caller credential dùng để authenticate BFF/RS với AS không phải access token của người dùng. Không dùng client secret của BFF làm user token.

### 4.3. Các quyết định thiết kế

- Logical audience của Orders API được cấu hình ở AS/client/RS; không suy ra từ hostname request.
- Token có scope tối thiểu, ví dụ `orders.read` và `orders.write`.
- Access token có expiry ngắn theo risk và khả năng vận hành.
- BFF lưu authorized-client token dưới dạng ciphertext, với key version để hỗ trợ rotation.
- AS lưu HMAC digest của token ngẫu nhiên để lookup.
- RS không lưu raw token; cache (nếu có) dùng keyed fingerprint và hard TTL.
- Logout thu hồi session BFF và thực hiện revoke grant/token theo policy.
- Khi AS không khả dụng và cache miss, RS không tạo authentication thành công.

## 5. Sinh opaque token và lưu ở Authorization Server

### 5.1. Token phải có entropy cao

Opaque token nên được sinh bằng cryptographically secure random number generator (CSPRNG). Một lựa chọn thông dụng là 32 byte ngẫu nhiên, tương đương 256 bit entropy, sau đó encode Base64 URL-safe không padding.

Ví dụ Java:

```java
private static final SecureRandom SECURE_RANDOM = new SecureRandom();

static String newOpaqueToken() {
    byte[] random = new byte[32];
    SECURE_RANDOM.nextBytes(random);
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
}
```

Chuỗi sinh ra là bearer credential. Chỉ trả nó qua kênh TLS tới client được phép nhận. Không dùng timestamp, UUID dạng đoán được, user ID, email, database sequence hoặc PRNG thông thường làm token.

### 5.2. Lưu digest thay vì raw token

AS cần tra cứu token khi RS gọi introspection. Với token ngẫu nhiên có entropy cao, AS có thể lưu SHA-256 digest hoặc HMAC-SHA-256 lookup value thay vì raw token.

Ví dụ minh họa HMAC lookup:

```java
byte[] lookupValue = hmacSha256(
        tokenLookupKey,
        token.getBytes(StandardCharsets.US_ASCII)
);
```

- `tokenLookupKey` là key bí mật được quản lý trong KMS/secret manager.
- DB lưu lookup value, key version và metadata.
- Khi introspection nhận raw token qua TLS, AS tính lại lookup value rồi tìm bản ghi.
- Không lưu raw token trong DB chỉ để có thể introspect.
- Không dùng HMAC key của token lookup cho mục đích encryption hoặc session signing.

Với token có entropy thấp, digest không cứu được thiết kế yếu; phải sửa nguồn entropy. Password hashing chậm như bcrypt/Argon2 thường không cần cho token ngẫu nhiên 256-bit và làm tăng chi phí lookup; token không phải password do người dùng tự chọn.

### 5.3. Metadata cần lưu

Schema minh họa:

| Field | Mục đích |
| --- | --- |
| `token_lookup_value` | Digest/HMAC dùng để tìm token |
| `lookup_key_version` | Phiên bản key HMAC để hỗ trợ rotation |
| `issuer_id` | Issuer sở hữu token |
| `subject_ref` | Tham chiếu subject, không nhất thiết là PII trực tiếp |
| `client_id` | OAuth client được cấp token |
| `audience` | Resource mà token dành cho |
| `scope` | Quyền được cấp |
| `issued_at`, `expires_at` | Thời điểm phát hành và hết hạn |
| `revoked_at` | Thời điểm revoke nếu có |
| `grant_ref` | Liên kết tới authorization grant/session |
| `status_version` | Version phục vụ cache invalidation/audit |

Không cần lưu mọi claim nếu AS có thể tạo introspection response từ metadata tối thiểu. Giới hạn PII; dùng subject reference nội bộ và kiểm soát quyền đọc bảng.

### 5.4. Index, lookup và key rotation

- Tạo unique index trên `token_lookup_value` trong phạm vi issuer/key version phù hợp.
- Không dùng raw token làm primary key hoặc đưa vào query log.
- Khi rotate HMAC key, lưu version của lookup value. Trong giai đoạn chuyển tiếp, AS có thể tính lookup theo các key version còn hiệu lực; không tự ý làm mất khả năng introspect token đang sống.
- Vì raw opaque token không nhất thiết công khai key version, AS cần cách chọn key có giới hạn: dùng version marker không bí mật trong token hoặc thử tập key version còn hiệu lực đã cấu hình. Marker chỉ chọn candidate key; HMAC lookup vẫn phải khớp trước khi token được công nhận.
- Giữ key cũ chỉ trong thời gian cần thiết để xử lý token đã phát hành; sau khi token hết hạn/revoke và migration hoàn tất, retire key cũ theo quy trình.
- Có thể re-index record bằng một migration có kiểm soát nếu AS có đủ thông tin để tính lại; nếu chỉ lưu digest thì không thể tính digest mới mà không có raw token. Vì vậy hãy thiết kế kế hoạch rotation trước khi phát hành.
- Không đưa key material vào DB cùng digest.

### 5.5. Introspection và revocation

Khi nhận introspection request, AS:

1. Xác thực caller RS theo client authentication/mTLS policy.
2. Kiểm tra request schema và token input.
3. Tính lookup digest theo key version.
4. Tìm token record và kiểm tra issuer, expiry, revocation, grant status.
5. Trả `active: true` cùng metadata được phép tiết lộ, hoặc `active: false`.
6. Ghi audit event không chứa raw token.

Khi revoke, AS cập nhật authoritative state. Cache của RS có thể còn positive entry cho tới hard TTL hoặc invalidation event; vì vậy expiry ngắn, cache TTL giới hạn và revocation propagation phải nằm trong security contract.

## 6. Lưu access token ở BFF

AS lưu digest để lookup; BFF cần token gốc để gửi trong Authorization header. Vì vậy BFF phải có khả năng khôi phục token, nhưng chỉ khi cần gọi resource.

### 6.1. Không lưu token plaintext trong database

Nếu BFF dùng database/session store bền vững, lưu ciphertext thay vì token plaintext. Một record authorized-client có thể chứa:

| Field | Nội dung |
| --- | --- |
| `principal_ref` | User/session reference |
| `registration_id` | OAuth client registration |
| `access_token_ciphertext` | Access token đã mã hóa |
| `access_token_nonce` | Nonce/IV theo thuật toán AEAD |
| `access_token_key_version` | Key version hoặc KMS key reference |
| `access_token_expires_at` | Expiry |
| `refresh_token_ciphertext` | Refresh token đã mã hóa, nếu được cấp |
| `refresh_token_nonce` | Nonce/IV riêng |
| `refresh_token_key_version` | Key version riêng |
| `updated_at` | Audit/rotation support |

Không reuse nonce với cùng key cho thuật toán yêu cầu nonce uniqueness. Dùng thư viện cryptography chuẩn và AEAD như AES-GCM hoặc ChaCha20-Poly1305 theo nền tảng/policy. Không tự thiết kế thuật toán.

### 6.2. Envelope encryption

Một mô hình thường dùng:

1. KMS quản lý key-encryption key (KEK).
2. Ứng dụng yêu cầu hoặc tạo data-encryption key (DEK).
3. DEK mã hóa token bằng AEAD.
4. KMS wrap DEK bằng KEK.
5. DB lưu ciphertext, nonce, wrapped DEK, key reference/version và metadata cần thiết.
6. Khi cần gọi API, BFF được cấp quyền unwrap DEK, giải mã trong memory và gửi request qua TLS.
7. Xóa plaintext khỏi scope sử dụng càng sớm càng tốt; không ghi ra file tạm hoặc log.

Mã hóa disk/database là lớp bảo vệ bổ sung, nhưng không thay field-level encryption khi threat model yêu cầu bảo vệ snapshot/dump hoặc giới hạn quyền DBA. Ứng dụng đang chạy vẫn phải được phép giải mã, nên compromise runtime hoặc KMS permission có thể làm lộ token.

### 6.3. Phân quyền giải mã

- Chỉ BFF workload identity được quyền decrypt token của BFF.
- RS không cần quyền đọc authorized-client store của BFF.
- Nhân viên vận hành không được đọc raw token qua dashboard hoặc SQL console.
- KMS key policy tách theo environment và service.
- Audit mọi lần decrypt bất thường; không log plaintext.
- Không dùng cùng key cho dev, staging và production.
- Backup ciphertext và wrapped key theo policy; kiểm thử restore mà không export key material.

### 6.4. Token chỉ tồn tại trong memory khi gọi API

Luồng xử lý:

```text
Load authorized-client record
  -> Check token expiry / refresh policy
  -> Decrypt token into process memory
  -> Send Authorization: Bearer <token> over TLS
  -> Discard request-local plaintext reference
```

Không truyền token qua query parameter, path, redirect URL hoặc custom header không được định nghĩa. Không trả token về browser trong JSON response. Không cache token plaintext trong singleton/global variable nếu không có lý do, giới hạn và cơ chế xóa rõ ràng.

## 7. Bảo vệ session cookie của BFF

Browser vẫn cần một credential để gắn request với session BFF. Cookie session phải được cấu hình như một bí mật.

### 7.1. Cookie flags

| Thuộc tính | Mục tiêu |
| --- | --- |
| `HttpOnly` | JavaScript không đọc cookie qua `document.cookie` |
| `Secure` | Chỉ gửi cookie qua HTTPS |
| `SameSite=Lax` hoặc `Strict` | Giảm CSRF cross-site; chọn theo login/redirect flow |
| Host-only cookie | Không đặt `Domain` rộng nếu không cần chia sẻ subdomain |
| `Path=/` | Chỉ dùng path phù hợp ứng dụng |
| Hạn dùng | Idle timeout và absolute timeout theo risk |

Không đặt access token hoặc refresh token trực tiếp trong cookie có thể đọc được bởi JavaScript. Session cookie nên chứa session identifier ngẫu nhiên; state và OAuth tokens ở server side.

### 7.2. CSRF và CORS

Cookie được browser tự động gửi kèm request, nên BFF cần CSRF protection cho state-changing operations.

- Giữ CSRF protection của Spring Security cho browser session.
- Dùng CSRF token pattern phù hợp UI (ví dụ synchronizer token hoặc cookie/header pattern được thiết kế đúng).
- Kiểm tra Origin/Referer như defense-in-depth, không thay CSRF token.
- Không bật wildcard CORS cùng credentials.
- Chỉ allowlist origins cần thiết.
- GET/HEAD không được thực hiện mutation.
- `SameSite` không phải biện pháp duy nhất; flow OAuth redirect có thể ảnh hưởng lựa chọn Lax/None.

### 7.3. Session lifecycle

- Rotate session ID sau khi đăng nhập và sau privilege elevation để chống session fixation.
- Logout phải invalidate server-side session và xóa cookie.
- Áp dụng idle timeout và absolute timeout.
- Giới hạn concurrent sessions nếu nghiệp vụ yêu cầu.
- Khi phát hiện compromise, revoke session và liên kết grant/refresh token theo policy.
- Không cho session ID xuất hiện trong URL hoặc access log.

## 8. Cấu hình Spring Boot cho BFF

Các ví dụ sau là skeleton cho Servlet application với Spring Security OAuth2 Client. Cần điều chỉnh endpoint, registration, redirect URI và API client theo AS thật.

### 8.1. Session cookie properties

```yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
        path: /
```

Trong production, phục vụ toàn bộ ứng dụng qua HTTPS và bật HSTS ở ingress/application theo kiến trúc. Nếu app chạy sau reverse proxy, chỉ tin forwarded headers từ proxy đã xác thực/cấu hình; không để client tự giả mạo scheme/host.

### 8.2. OAuth client registration

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-bff:
            provider: company-as
            client-id: orders-bff
            client-secret: ${ORDERS_BFF_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read
        provider:
          company-as:
            issuer-uri: https://auth.example.com
```

Đây là cấu hình minh họa. Chỉ yêu cầu scope thật sự cần. Secret lấy từ secret manager/environment injection của deployment; không commit secret thật. Với public client dùng PKCE và không có client secret; BFF confidential client phải authenticate theo AS registration.

### 8.3. SecurityFilterChain

```java
@Bean
SecurityFilterChain bffSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/assets/**", "/login/**",
                             "/oauth2/**").permitAll()
            .anyRequest().authenticated()
        )
        .oauth2Login(Customizer.withDefaults())
        .oauth2Client(Customizer.withDefaults())
        // Keep CSRF protection for browser-cookie authenticated requests.
        .csrf(Customizer.withDefaults())
        .build();
}
```

Không tắt CSRF chỉ để làm API test thuận tiện. Nếu một endpoint machine-to-machine không dùng cookie/session, tách security chain theo matcher và contract rõ thay vì vô hiệu hóa CSRF cho toàn ứng dụng.

### 8.4. Authorized-client persistence

Spring OAuth2 Client cần một `OAuth2AuthorizedClientRepository` hoặc `OAuth2AuthorizedClientService` để lưu authorized client. In-memory service phù hợp test/local đơn giản nhưng không phải persistence HA cho production.

Khi dùng JDBC/session store:

- Xác minh schema/version Spring Security đang dùng.
- Không giả định cột token được tự động field-encrypt.
- Dùng custom persistence adapter hoặc database encryption design để lưu ciphertext.
- Chỉ BFF có quyền đọc record và gọi KMS decrypt.
- Xử lý concurrent refresh để tránh hai request cùng rotate refresh token.
- Xóa authorized client khi logout/revoke.
- Đảm bảo token response và exception không bị log.

Không bật persistence plaintext rồi chỉ dựa vào việc database nằm trong private subnet.

### 8.5. BFF gọi Resource Server

BFF lấy authorized client theo authenticated principal, sau đó dùng access token trong memory cho request server-to-server. Pseudocode:

```java
OAuth2AuthorizeRequest authorizeRequest =
    OAuth2AuthorizeRequest
        .withClientRegistrationId("orders-bff")
        .principal(authentication)
        .build();

OAuth2AuthorizedClient client =
    authorizedClientManager.authorize(authorizeRequest);

if (client == null) {
    throw new IllegalStateException("OAuth authorization unavailable");
}

String accessToken = client.getAccessToken().getTokenValue();

return webClient.get()
    .uri(ordersApiBaseUrl + "/orders")
    .headers(headers ->
        headers.setBearerAuth(accessToken))
    .retrieve()
    .bodyToMono(OrderPage.class);
```

Đoạn code mô tả luồng, không phải persistence adapter hoàn chỉnh. `ordersApiBaseUrl` phải là cấu hình tin cậy; không lấy host từ input người dùng. Không log `accessToken`, request headers hoặc full client object. Với API call có mutation, bổ sung timeout, idempotency key và retry policy đúng semantics.

## 9. Resource Server nhận và xử lý token

RS nhận token từ header:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

RS nên:

- Chỉ chấp nhận HTTPS ở boundary tin cậy.
- Parse đúng Bearer scheme và reject header malformed/duplicate theo policy.
- Gọi introspection endpoint cố định đã cấu hình, authenticate RS caller riêng.
- Kiểm tra `active` là Boolean và enforce issuer, audience, expiry, scope, tenant/object ACL.
- Không decode opaque token như JWT.
- Không persist raw token vào database.
- Redact Authorization header ở reverse proxy, application log, trace và exception.
- Trả lỗi theo semantics: token invalid khác introspection dependency unavailable.

### 9.1. Cache introspection có giới hạn

Nếu cần cache để giảm tải AS:

- Dùng HMAC fingerprint của token làm cache key thay vì raw token.
- Phân biệt issuer/resource/RS caller/policy context khi response phụ thuộc các yếu tố đó.
- Positive TTL không vượt token expiry và phải đáp ứng revocation freshness SLO.
- Không dùng sliding TTL để kéo dài positive decision vô hạn.
- Có invalidation path hoặc chấp nhận rõ giới hạn revocation delay.
- Cache miss khi AS unavailable phải fail closed.
- Không chia sẻ positive entry giữa các RS khác resource/caller context.

### 9.2. Không log token

Một log an toàn có thể ghi:

```text
event=oauth_introspection
issuer=company-as
resource=orders-api
result=active
reason=none
request_id=...
latency_ms=...
token_fingerprint=HMAC-truncated-value
```

Fingerprint chỉ phục vụ correlation, không thay token. Dùng HMAC key riêng, hạn chế độ dài, kiểm soát quyền truy cập và retention. Không ghi subject/email nếu không cần. Không dùng fingerprint hoặc token ID làm metric label có cardinality cao.

## 10. Refresh, expiry, logout và revocation

### 10.1. Access token

- Access token có expiry phù hợp risk và khả năng chịu tải introspection.
- BFF kiểm tra expiry trước khi gọi resource và yêu cầu authorized-client manager refresh theo policy.
- Không tự kéo dài token bằng cách sửa expiry hoặc cache metadata.
- Nếu token hết hạn, AS phải cấp token mới theo grant hợp lệ.

### 10.2. Refresh token

Refresh token có giá trị cao hơn vì có thể cấp access token mới.

- Lưu refresh token trong secure storage/encrypted server-side store.
- Bật rotation nếu AS hỗ trợ; mỗi lần refresh dùng token mới.
- Phát hiện reuse của refresh token đã rotate và revoke token family/grant theo policy.
- Giới hạn absolute lifetime và inactivity.
- Gắn refresh token với client/session/consent phù hợp.
- Không gửi refresh token tới Resource Server.
- Không log request/response token endpoint.

### 10.3. Logout

Logout của BFF ít nhất cần:

1. Invalidate server-side session.
2. Xóa session cookie ở browser với cùng Path/Domain attributes.
3. Xóa hoặc revoke authorized client theo policy.
4. Gọi AS revocation endpoint cho refresh/access token khi flow và AS hỗ trợ.
5. Xử lý lỗi revoke theo policy: session local vẫn phải bị đóng; ghi audit trạng thái revoke pending nếu cần retry an toàn.

Xóa cookie ở browser nhưng giữ session server-side vẫn còn session bị đánh cắp có thể dùng được. Ngược lại, chỉ xóa DB record mà không invalidation distributed cache cũng có thể để session tồn tại ở node khác.

### 10.4. Khi token bị lộ

- Revoke token hoặc grant/session liên quan tại AS.
- Revoke refresh token family nếu có nguy cơ bị đánh cắp.
- Invalidate BFF session và cache positive ở RS/gateway theo khả năng.
- Xác định phạm vi: issuer, client, subject, audience, tenant, thời điểm và resource đã truy cập.
- Rotate client secret/private key nếu credential của workload bị lộ.
- Xóa token khỏi ticket/log/trace/artifact theo retention and incident policy; ghi nhận bằng chứng cần giữ mà không tiếp tục phát tán bí mật.
- Kiểm tra access log/audit để tìm hành vi sử dụng trái phép.
- Cấp lại token qua flow hợp lệ; không “unrevoke” token cũ.

## 11. Quản lý encryption key và secret

### 11.1. Tách loại key

| Key | Công dụng | Không dùng cho |
| --- | --- | --- |
| KMS KEK | Wrap/unwrap DEK | HMAC lookup hoặc signing tùy tiện |
| DEK | Mã hóa authorized-client token record | Dùng chung cho nhiều service không liên quan |
| HMAC lookup key | Tạo token lookup digest/fingerprint | Mã hóa token |
| Session signing key | Ký session/assertion nếu kiến trúc yêu cầu | HMAC lookup token |
| OAuth client private key | Client authentication như private_key_jwt/mTLS key | Mã hóa database token |

Key separation giảm blast radius khi một key bị lộ hoặc cần rotate.

### 11.2. Rotation

- Có key version trên ciphertext/lookup record.
- Quy định thời gian overlap và cách đọc dữ liệu được mã hóa bằng key cũ.
- Ưu tiên re-encrypt dữ liệu sang key mới bằng job có audit và rate limit.
- Không xóa key cũ trước khi ciphertext cần nó đã được migrate hoặc hết retention.
- Nếu token lookup dùng HMAC key, rotation phải tính đến token đang active; digest cũ không thể chuyển sang key mới nếu không có raw token.
- Test restore backup sau rotation.
- Alert khi ứng dụng dùng key version đã deprecated hoặc decrypt thất bại tăng bất thường.

### 11.3. Secret delivery

- Dùng workload identity để lấy secret/key permission khi nền tảng hỗ trợ.
- Không bake secret vào Docker image, source, Helm values public hoặc CI artifact.
- Hạn chế environment variables chứa long-lived secrets nếu runtime/platform hỗ trợ secret mount/agent; tránh in environment trong diagnostic.
- Không truyền secret qua command line argument.
- Rotate và audit client credentials; mỗi BFF/RS có registration riêng.
- Tách credentials giữa dev, test, staging và production.

## 12. Lab thực hành theo từng giai đoạn

Dùng AS staging/test realm, browser profile riêng, synthetic user và dữ liệu giả. Không dùng production access token, refresh token, cookie hoặc PII.

### Phase 0 — Chuẩn bị

1. Tạo BFF, AS test realm và Orders RS trong môi trường local/staging.
2. Đăng ký confidential OAuth client cho BFF.
3. Cấu hình Authorization Code flow và redirect URI chính xác.
4. Tạo scope `orders.read`; thêm `orders.write` chỉ cho test case mutation.
5. Tạo synthetic user và token có audience Orders.
6. Bật TLS cho các endpoint test nếu môi trường cho phép; không dùng trust-all TLS trong bài lab.

**Pass:** đăng nhập hoàn tất, BFF có authenticated principal, browser không nhận access token trong response body.

### Phase 1 — Bảo vệ browser session

1. Cấu hình cookie `HttpOnly`, `Secure`, `SameSite`.
2. Kiểm tra cookie có `Secure` khi truy cập HTTPS.
3. Xác nhận JavaScript không đọc được cookie qua `document.cookie`.
4. Kiểm tra session ID đổi sau login.
5. Gửi state-changing request thiếu CSRF token và xác nhận bị từ chối.
6. Thử request từ origin không được allowlist.
7. Logout và xác nhận session server-side bị invalidate.

**Pass:** browser chỉ giữ session cookie; không có OAuth token trong Web Storage, URL hoặc HTML/JS bootstrap payload.

### Phase 2 — Bảo vệ AS token store

1. Sinh opaque token từ CSPRNG.
2. Tính lookup digest/HMAC.
3. Lưu digest cùng issuer/client/subject/audience/scope/expiry.
4. Xác nhận raw token không xuất hiện trong DB record.
5. Gọi introspection bằng raw token qua TLS; AS trả active đúng.
6. Revoke token và xác nhận introspection trả inactive sau khi state được commit.
7. Thử token không tồn tại và token hết hạn.

**Pass:** AS lookup hoạt động mà không cần raw token trong persistent database.

### Phase 3 — Bảo vệ BFF authorized-client store

1. Cấu hình persistence cho authorized client.
2. Mã hóa access/refresh token trước khi lưu.
3. Lưu nonce, wrapped DEK và key version cần thiết.
4. Xác nhận DB query không trả plaintext token.
5. Chạy BFF gọi Orders API; token chỉ được giải mã trong luồng gọi API.
6. Kiểm tra KMS decrypt permission của workload BFF.
7. Thử truy cập record bằng identity của RS và xác nhận bị từ chối.
8. Thử rotate encryption key trong môi trường test và xác minh đọc/ghi record.

**Pass:** BFF hoạt động với ciphertext at rest; identity ngoài BFF không thể decrypt.

### Phase 4 — Kiểm tra log, trace và proxy

1. Gửi request thành công và request token invalid.
2. Kiểm tra BFF, RS, AS, gateway, reverse proxy, APM và trace collector.
3. Search synthetic token string trong log/test artifacts.
4. Search `Authorization: Bearer`, `access_token`, `refresh_token`, cookie value và token endpoint form body.
5. Kiểm tra exception path và timeout path.
6. Thêm redaction rule tại từng boundary, không chỉ ở application logger.

**Pass:** synthetic raw token và refresh token không xuất hiện trong telemetry, kể cả lỗi.

### Phase 5 — Expiry, refresh, logout và revocation

1. Dùng token lifetime ngắn trong test realm.
2. Xác minh BFF không tiếp tục dùng access token đã hết hạn.
3. Refresh theo đúng grant và rotation policy.
4. Dùng refresh token cũ lần nữa; xác minh reuse detection theo policy của AS.
5. Logout một session; xác minh session cookie không còn được chấp nhận.
6. Revoke grant/token; kiểm tra RS sau cache freshness boundary.
7. Thử AS outage khi cache miss; xác nhận RS không fail open.

**Pass:** không có đường đi nào làm token hết hạn/revoked trở thành active trở lại.

### Phase 6 — Backup và incident drill

1. Tạo backup test của token store và authorized-client store.
2. Xác nhận backup không chứa raw token.
3. Restore trong môi trường cô lập với key access đúng.
4. Mô phỏng KMS unavailable và xác minh BFF không gửi request với token không thể giải mã.
5. Mô phỏng token leak bằng synthetic token.
6. Revoke grant, invalidate session/cache và xác nhận token bị từ chối.
7. Ghi lại thời gian từ revoke commit tới lần đầu mọi RS liên quan từ chối token.

**Pass:** restore được theo quy trình; incident drill thu hồi được credential trong freshness SLO.

## 13. Ma trận kiểm thử bảo mật

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| ST01 | Token sinh bằng CSPRNG | Độ dài/entropy theo policy |
| ST02 | Token đoán sai | Introspection inactive |
| ST03 | DB dump AS | Chỉ có digest và metadata, không raw token |
| ST04 | BFF DB dump | Token là ciphertext, key không nằm cùng DB |
| ST05 | Unauthorized service đọc authorized client | Access denied |
| ST06 | Browser đọc `document.cookie` | Không đọc được HttpOnly session cookie |
| ST07 | HTTP request với Secure cookie | Cookie không được gửi qua HTTP |
| ST08 | CSRF request thiếu token | Bị reject |
| ST09 | XSS test fixture | Không có OAuth token trong Web Storage/DOM |
| ST10 | Token trong URL | Không có endpoint chấp nhận token qua query |
| ST11 | Raw token trong app log | Redaction test fail nếu tìm thấy |
| ST12 | Raw token trong proxy/APM log | Redaction test fail nếu tìm thấy |
| ST13 | Token hết hạn | RS từ chối |
| ST14 | Token bị revoke | RS từ chối sau freshness boundary |
| ST15 | Thiếu scope | 403/deny theo API contract |
| ST16 | Sai audience | RS từ chối |
| ST17 | AS outage + cache miss | Fail closed |
| ST18 | Cache positive TTL dài hơn expiry | Test fail |
| ST19 | Refresh token reuse | AS phát hiện và xử lý token family theo policy |
| ST20 | Logout | Session bị invalidate; cookie bị xóa |
| ST21 | KMS decrypt denied | BFF không gọi API bằng token không lấy được |
| ST22 | Key rotation | Ciphertext cũ được đọc trong overlap và re-encrypt |
| ST23 | Backup restore | Chỉ restore khi key access hợp lệ; không có plaintext token |
| ST24 | Token leak drill | Revoke, invalidate cache/session và audit hoàn tất |
| ST25 | Concurrent refresh | Không phát sinh refresh race làm mất token mới |
| ST26 | Duplicate Authorization header | Reject theo parser/proxy policy |
| ST27 | Redirect sang host khác | Không forward Bearer token |
| ST28 | Browser CORS credential wildcard | Cấu hình bị từ chối trong review/test |

## 14. Runbook khi nghi ngờ token bị lộ

### 14.1. Phân loại nhanh

| Dấu hiệu | Hành động đầu tiên |
| --- | --- |
| Access token trong log | Restrict log access, xác định phạm vi và revoke token liên quan |
| Refresh token trong ticket/chat | Revoke token family/grant; xử lý bản sao theo incident policy |
| Session cookie bị lộ | Invalidate session và kiểm tra session activity |
| Client secret/private key bị lộ | Rotate credential, kiểm tra token/client activity |
| KMS key permission bị mở rộng | Thu hẹp policy, audit decrypt events, đánh giá token records có thể bị giải mã |
| Backup bị truy cập trái phép | Xác định ciphertext/key exposure; rotate/revoke theo blast radius |
| Token vẫn active sau revoke | Kiểm tra AS commit, cache TTL, invalidation event, RS coverage và in-flight policy |

### 14.2. Trình tự xử lý

1. Freeze nơi đang phát tán bí mật (log sink, dashboard, ticket, artifact) và giới hạn quyền truy cập.
2. Không copy raw token sang chat hoặc incident notes.
3. Dùng audit/reference an toàn để xác định issuer, client, grant, subject, audience và khoảng thời gian.
4. Revoke token/grant/refresh family theo mức ảnh hưởng.
5. Invalidate BFF session và cache positive liên quan.
6. Rotate client credential hoặc encryption key nếu key/secret cũng bị lộ.
7. Kiểm tra request/audit history để xác định resource và hành động đã thực hiện.
8. Xác minh mọi RS liên quan từ chối token sau freshness boundary.
9. Cấp lại credential qua flow hợp lệ; yêu cầu reauthentication/reauthorization khi cần.
10. Ghi incident report bằng token reference đã HMAC, không ghi raw credential.

### 14.3. Bằng chứng đóng incident

- Token/grant/session bị ảnh hưởng đã revoke hoặc hết hạn.
- Refresh token family bị xử lý theo policy.
- Các RS/gateway/BFF session store đã cập nhật trạng thái.
- Không còn cache positive ngoài freshness contract.
- Client secrets/keys đã rotate nếu cần.
- Telemetry đã được scrub hoặc access restricted theo retention/legal hold.
- Không phát hiện tiếp tục sử dụng trái phép trong observation window.
- Có root cause, blast radius, owner và remediation deadline.

## 15. Tiêu chí nghiệm thu dự án

Dự án được xem là đạt khi có bằng chứng cho các nhóm sau:

| Nhóm | Điều kiện nghiệm thu |
| --- | --- |
| Token generation | Token ngẫu nhiên, entropy cao, không thể đoán từ identity |
| AS storage | Digest lookup, metadata tối thiểu, revocation/expiry đúng |
| BFF storage | Ciphertext at rest, key tách khỏi DB, decrypt permission giới hạn |
| Browser | Session cookie có flags đúng, không lộ OAuth token cho JavaScript |
| CSRF/session | CSRF active, session rotation và logout được kiểm tra |
| Transport | TLS, Bearer header, không có token trong URL |
| Resource Server | Introspection, audience/scope/expiry và fail-closed đúng |
| Cache | Key context đúng, hard TTL, revocation freshness đạt SLO |
| Telemetry | Không có raw token/cookie/secret trong logs/traces/metrics |
| Operations | Key rotation, backup/restore và leak response có runbook |
| Tests | Positive/negative controls chạy trong môi trường synthetic |

### 15.1. Mức độ trưởng thành

| Mức | Bằng chứng |
| --- | --- |
| Chưa đạt | Token lưu plaintext trong browser/server hoặc xuất hiện trong log |
| Cơ bản | Browser không giữ OAuth token; AS lưu digest; TLS và expiry được enforce |
| Khá | BFF mã hóa authorized-client store, KMS permission tách biệt, CSRF và revocation được test |
| Tốt | Key rotation, cache freshness, telemetry redaction, backup/restore và incident drill có bằng chứng |
| Sẵn sàng vận hành | Có owner, SLO, audit, alert, periodic access review và quy trình thu hồi đã diễn tập |

## 16. Những lỗi thiết kế cần tránh

- **Opaque không có nghĩa là không nhạy cảm:** token không đọc được claims vẫn có thể dùng như bearer credential.
- **Base64 không phải encryption:** encoding token không bảo vệ bí mật.
- **Hash token ở BFF không thay encryption:** BFF cần raw token để gọi resource; phải lưu ciphertext nếu cần persistence.
- **Encryption at rest không thay access control:** ứng dụng runtime vẫn có thể decrypt; giới hạn workload/KMS permission.
- **HttpOnly không chặn mọi XSS:** nó ngăn JavaScript đọc cookie, nhưng XSS vẫn có thể gửi request cùng session từ origin bị compromise.
- **SameSite không thay CSRF design:** cần kiểm tra flow và áp dụng CSRF protection phù hợp.
- **Short TTL không thay revocation:** refresh token/session vẫn có thể bị lạm dụng; cần revoke và propagation.
- **Cache hit không đồng nghĩa token vừa được AS xác minh:** hard TTL và freshness phải rõ.
- **Không log token để debug:** dùng synthetic fixture hoặc HMAC fingerprint.
- **Không dùng cùng key cho mọi mục đích:** tách lookup, encryption, signing và client authentication.
- **Không để token trong backup plaintext:** backup, dump và snapshot cũng là nơi lưu credential.
- **Không copy token sang issuer khác:** opaque token gắn với authoritative AS; migration cần contract riêng.

## 17. Câu hỏi tự đánh giá

1. Vì sao opaque token không thể decode nhưng vẫn phải được bảo vệ như password/session credential?
2. Vì sao AS có thể lưu digest trong khi BFF cần lưu ciphertext?
3. Với token 256-bit random, tại sao SHA-256/HMAC lookup thường phù hợp hơn password hashing chậm?
4. BFF session cookie khác OAuth access token ở điểm nào?
5. HttpOnly bảo vệ điều gì và không bảo vệ điều gì khi có XSS?
6. Vì sao browser localStorage làm tăng rủi ro token theft?
7. Khi nào mobile app nên dùng Keychain/Keystore?
8. Vì sao database encryption không bảo vệ token khi application runtime bị compromise?
9. Key rotation ảnh hưởng thế nào tới digest lookup của token đang active?
10. Vì sao không nên dùng một key cho token lookup và encryption?
11. Cache introspection cần giới hạn TTL theo expiry và revocation freshness như thế nào?
12. Khi refresh token bị reuse, AS nên xử lý token family theo policy nào?
13. Vì sao logout cần invalidate server-side session chứ không chỉ xóa cookie?
14. Nếu KMS unavailable, BFF nên xử lý request cần decrypt token thế nào?
15. Làm sao chứng minh token không xuất hiện trong proxy/APM logs?

## 18. Kết luận

Lưu token an toàn là kiểm soát nơi token tồn tại, ai có thể đọc hoặc giải mã, token được truyền tới đâu, tồn tại bao lâu và cách thu hồi khi có sự cố. Với opaque access token, AS có thể lưu digest để introspection; BFF cần lưu ciphertext nếu phải khôi phục token để gọi API; browser thường chỉ cần session cookie HttpOnly/Secure; RS chỉ nên xử lý token trong request và cache kết quả introspection có giới hạn.

Một triển khai tốt phải kiểm tra cả database, session store, browser, proxy, log, trace, backup, secret manager và KMS. Nếu chỉ mã hóa database nhưng token vẫn xuất hiện trong JavaScript, URL hoặc APM, hệ thống vẫn có thể bị đánh cắp credential.

Luồng thực hiện có thể kiểm chứng:

```text
Generate high-entropy opaque token
  -> Store lookup digest at Authorization Server
  -> Keep OAuth token server-side at BFF
  -> Encrypt authorized-client persistence with managed keys
  -> Give browser only a protected BFF session cookie
  -> Send Bearer token over TLS to the intended Resource Server
  -> Introspect, authorize and cache only within a hard freshness bound
  -> Revoke token/session and verify propagation when needed
  -> Audit without recording raw credentials
```

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, access tokens, refresh tokens and authorization grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and security requirements.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request, response and active state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and token revocation behavior.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations, refresh token protection and threat mitigation.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): authorization code interception mitigation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens and proof of possession.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session identifier protection, cookie attributes and lifecycle.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser storage risks and sensitive data handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, access control and rotation.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption at rest and key management.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): OAuth client and authorized-client management.
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF protection for browser applications.
- [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): server session cookie configuration.

