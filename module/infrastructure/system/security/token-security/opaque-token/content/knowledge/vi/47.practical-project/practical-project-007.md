# Dự án thực hành: thêm cơ chế revocation cho opaque access token

## 1. Bài toán dự án

Bạn được giao bổ sung khả năng thu hồi access token cho một hệ thống OAuth 2.0 đang cấp **opaque/reference access token**. Client đã đăng nhập và đang gọi API bình thường. Khi người dùng logout, quản trị viên vô hiệu hóa phiên, hoặc phát hiện token bị lộ, hệ thống phải làm cho Resource Server (RS) ngừng chấp nhận token theo một giới hạn thời gian đã thống nhất.

Hệ thống hiện có:

- Authorization Server (AS) cấp opaque access token.
- Resource Server orders-api bảo vệ API đơn hàng.
- Client gửi token qua Authorization: Bearer ...
- RS dùng RFC 7662 introspection để xác minh token.
- RS có thể cache positive introspection result để giảm latency và tải AS.

Hiện tại hệ thống chưa có luồng revoke hoàn chỉnh. Một token đã bị thu hồi có thể vẫn được chấp nhận do positive cache, replica lag hoặc gateway/sidecar giữ trạng thái cũ.

**Nhiệm vụ:** thiết kế và triển khai một luồng revocation end-to-end, từ yêu cầu revoke tại AS đến việc mọi RS instance từ chối request mới bằng token đó. Bài tập tập trung vào opaque token; phần JWT chỉ được dùng để so sánh giới hạn và lựa chọn kiến trúc.

## 2. Kết quả cần bàn giao

Khi hoàn tất, dự án phải có:

1. Token state model và database schema.
2. Revocation endpoint hoặc adapter dùng revocation endpoint của AS hiện có.
3. Introspection response phản ánh trạng thái revoked.
4. RS authentication path từ chối token inactive.
5. Cache policy có hard TTL và invalidation.
6. Cơ chế event/reconciliation để cập nhật nhiều pod/region.
7. Refresh-token/grant semantics được định nghĩa.
8. Metrics, logs và dashboard để đo revoke propagation.
9. Unit, integration, multi-instance và failure tests.
10. Runbook triển khai, rollback và xử lý incident.

**Không đánh dấu dự án hoàn tất chỉ vì revoke endpoint trả HTTP 200.** Bằng chứng hoàn tất là request xác thực mới bằng token đã revoke bị reject trong SLO trên mọi instance thuộc phạm vi.

## 3. Phạm vi và giả định của lab

Để bài thực hành có thể chạy độc lập, dùng topology giả định:

```text
Authorization Server:
  issuer: https://auth.lab.example
  revoke endpoint: POST /oauth2/revoke
  introspection endpoint: POST /oauth2/introspect
  token state: relational database

Resource Server:
  service: orders-api
  audience: https://orders.lab.example
  API: GET /api/orders/{id}
  API: POST /api/orders/{id}/cancel
  replicas: 3

Client:
  client_id: orders-web
  grant: authorization_code + PKCE

Revocation objective:
  normal operation: new authentication rejected within 5 seconds
  high-risk cancel operation: authorization checked again before commit
```

Đây là giá trị minh họa, không phải chuẩn OAuth. Nếu hệ thống thật dùng Spring Authorization Server hoặc một Identity Provider bên ngoài, ưu tiên endpoint và token store được nhà cung cấp hỗ trợ; không dựng một Authorization Server mới chỉ để làm bài tập.

## 4. Kiến trúc mục tiêu

```mermaid
flowchart LR
    C[Client] -->|Bearer token| RS[orders-api]
    C -->|Revoke request| AS[Authorization Server]
    RS -->|RFC 7662 introspection| AS
    AS --> DB[(Token / Grant Store)]
    AS --> OB[Transactional Outbox]
    OB --> MQ[Revocation Event Bus]
    MQ --> R1[RS pod 1]
    MQ --> R2[RS pod 2]
    MQ --> R3[RS pod 3]
    R1 --> K1[Local cache]
    R2 --> K2[Local cache]
    R3 --> K3[Local cache]
```

AS là nguồn trạng thái có thẩm quyền. RS hỏi AS khi cache miss; revoke event giúp invalidation nhanh hơn. Event không thay thế introspection contract và cũng không được phép biến lỗi event bus thành accept token vô thời hạn.

## 5. Phân biệt bốn thao tác

| Thao tác | Mục đích | Kết quả cần chứng minh |
| --- | --- | --- |
| Client logout | Xóa local session/credential và yêu cầu server revoke | Client không tiếp tục gửi token; AS nhận revoke request |
| Token revocation | Thu hồi một access token | Token đó không còn active |
| Grant/session revocation | Thu hồi authorization grant hoặc phiên | Các token thuộc phạm vi grant/session bị vô hiệu theo policy |
| Client/account disable | Ngăn Client hoặc user tiếp tục được cấp/được dùng token | Issuance và authorization mới bị chặn theo phạm vi |

Không gộp các thao tác này thành một boolean logged_out. Một user có thể có nhiều thiết bị, grant và token; revoke một token không nhất thiết phải logout tất cả thiết bị.

## 6. Định nghĩa acceptance criteria trước khi code

| ID | Điều kiện nghiệm thu | Bằng chứng |
| --- | --- | --- |
| AC01 | AS lưu được token state và trạng thái revoke | Repository/database test |
| AC02 | Revoke request hợp lệ cập nhật state idempotently | Endpoint integration test |
| AC03 | Revoke request không tiết lộ token có tồn tại hay không | Response contract test |
| AC04 | Introspection trả active=false cho token revoked | AS contract test |
| AC05 | RS từ chối token inactive | Bearer filter integration test |
| AC06 | Positive cache không vượt hard TTL hoặc token expiry | Fake-clock test |
| AC07 | Revoke event invalidate mọi RS instance trong 5 giây | Multi-pod probe |
| AC08 | Event duplicate/out-of-order không làm token sống lại | Event consumer test |
| AC09 | AS timeout không tạo principal mới | Failure injection test |
| AC10 | Token độc lập không bị ảnh hưởng | Isolation regression test |
| AC11 | Refresh token/grant family có behavior được định nghĩa | Token endpoint test |
| AC12 | Không có raw token trong log/metric/event | Security scan |
| AC13 | High-risk transaction có commit-time authorization guard | Integration test |
| AC14 | Rollback và incident runbook được ghi lại | Operational review |

## 7. Thiết kế token state

Token state tối thiểu cần biết:

- Token reference/hash.
- Token identifier nội bộ.
- Issuer và token type.
- Client đã xin token.
- Subject nếu có.
- Grant/session identifier.
- Audience/resource.
- Scope.
- Thời điểm phát và hết hạn.
- Thời điểm revoke (nếu có).
- Version để xử lý event ordering.

Không lưu raw access token ở dạng plaintext trong database nếu không cần thiết. Token là bearer credential; ai lấy được token có thể dùng nó. Tạo token có entropy cao, chỉ trả plaintext cho Client lúc phát hành, lưu một keyed digest để tra cứu.

## 8. Database schema tham khảo

Ví dụ bảng token state cho lab:

```sql
CREATE TABLE oauth_access_token (
    token_id          UUID PRIMARY KEY,
    token_hash        CHAR(64) NOT NULL UNIQUE,
    issuer            VARCHAR(300) NOT NULL,
    client_id         VARCHAR(200) NOT NULL,
    subject_id        VARCHAR(300),
    grant_id          UUID,
    audience          TEXT NOT NULL,
    scope             TEXT NOT NULL,
    issued_at         TIMESTAMPTZ NOT NULL,
    expires_at        TIMESTAMPTZ NOT NULL,
    revoked_at        TIMESTAMPTZ,
    state_version     BIGINT NOT NULL DEFAULT 1,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_access_token_grant
    ON oauth_access_token(grant_id);

CREATE INDEX idx_access_token_expiry
    ON oauth_access_token(expires_at);
```

Đây là schema minh họa cho PostgreSQL. grant_id cần index nếu revoke theo grant; có thể cần thêm bảng grant/session và foreign key. Dùng revoked_at IS NULL như trạng thái active chỉ là một phần của điều kiện: token cũng phải chưa hết hạn và grant/client/account còn được phép.

**Không tạo index trên raw token.** Tra cứu bằng token_hash hoặc digest keyed; hạn chế quyền đọc bảng và mã hóa backup theo policy.

## 9. Sinh token và lưu digest

Token opaque nên được tạo bằng CSPRNG, có entropy đủ lớn. Ví dụ lab:

```java
import java.security.SecureRandom;
import java.util.Base64;

final class OpaqueTokenGenerator {
  private final SecureRandom random = new SecureRandom();

  String generate() {
    byte[] bytes = new byte[32]; // 256 bits
    random.nextBytes(bytes);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);
  }
}
```

Khi lưu, dùng HMAC-SHA-256 với secret pepper được quản lý riêng:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

final class TokenDigester {
  private final byte[] pepper;

  TokenDigester(byte[] pepper) {
    this.pepper = pepper.clone();
  }

  String digest(String rawToken) {
    try {
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(new SecretKeySpec(pepper, "HmacSHA256"));
      byte[] result = mac.doFinal(
          rawToken.getBytes(StandardCharsets.US_ASCII));
      return HexFormat.of().formatHex(result);
    } catch (Exception ex) {
      throw new IllegalStateException("Cannot digest token", ex);
    }
  }
}
```

Đây là code lab. Trong production, dùng binary column phù hợp, quản lý pepper bằng secret manager/KMS, hỗ trợ rotation có kế hoạch và không ghi digest vào metric label. HMAC digest vẫn là một token reference có thể liên kết; áp dụng access control và retention.

## 10. Token active là một phép tính, không phải một cột duy nhất

Điều kiện khái niệm:

```text
active(token, now) =
    token exists
    AND token.revoked_at IS NULL
    AND token.expires_at > now
    AND grant is active
    AND client is allowed
    AND account/policy checks pass when required
```

Không phải hệ thống nào cũng lưu tất cả state trong cùng một bảng. Grant/account/client checks có thể nằm ở service hoặc state store riêng; khi đó cần xác định consistency và availability của từng dependency.

**Unknown, expired và revoked đều không active.** Không trả metadata nhạy cảm để Client có thể phân biệt token bị revoke với token chưa từng tồn tại.

## 11. Xây revocation service

Service cần nhận raw token từ endpoint đã authenticate Client, tính digest, tìm token record và cập nhật revoke state trong transaction.

Pseudocode:

```text
revoke(rawToken, authenticatedClient):
    digest = tokenDigester.digest(rawToken)

    begin transaction
      record = tokenRepository.findByHashForUpdate(digest)

      if record exists and record.client_id == authenticatedClient.id:
          if record.revoked_at is null:
              record.revoked_at = now()
              record.state_version += 1
              tokenRepository.save(record)
              outbox.append(TokenRevoked(record.token_id,
                                         record.state_version))
    commit transaction

    return success response
```

Đây là pseudocode. Việc kiểm tra token thuộc Client nào phải theo AS contract và grant model. Nếu token không tồn tại hoặc không thuộc Client, response công khai vẫn không nên tiết lộ khác biệt. Không cho một Client revoke token của Client khác chỉ bằng cách biết chuỗi token.

## 12. RFC 7009 revocation endpoint

Endpoint OAuth Token Revocation nhận token qua form-urlencoded request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.lab.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

Các yêu cầu triển khai:

- Xác thực Client theo loại Client và AS policy.
- Chỉ revoke token trong phạm vi Client được phép quản lý.
- Hỗ trợ token_type_hint như hint, không coi là bằng chứng.
- Xử lý token không tồn tại/đã revoke idempotently.
- Không trả lý do chi tiết làm lộ trạng thái token.
- Commit state trước khi báo thành công theo contract.
- Có rate limit và audit event không chứa raw token.

Trong production, nếu dùng Spring Authorization Server, ưu tiên built-in token revocation endpoint và OAuth2AuthorizationService/token persistence của framework. Không tự viết lại protocol endpoint nếu framework đã cung cấp và đáp ứng policy.

## 13. Semantics của HTTP response

RFC 7009 dùng response thành công để tránh cho Client biết token có tồn tại hay không. Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
```

Response này **không chứng minh** RS đã nhận invalidation, cache đã xóa hoặc mọi request đang chạy đã bị hủy. Nó phản ánh xử lý của revocation endpoint.

Nếu Client authentication sai hoặc endpoint request malformed, AS xử lý theo protocol/error contract. Không ghi raw token vào response body hoặc log để hỗ trợ debug.

## 14. Revoke một token hay cả grant?

Phải chọn đúng phạm vi:

| Scope | Ví dụ | Tác động |
| --- | --- | --- |
| Access token | Chỉ token T1 bị lộ | Các token khác cùng grant có thể còn active |
| Refresh token | Refresh credential bị lộ | Có thể kéo theo access token cùng grant |
| Grant/session | Logout một thiết bị | Mọi token gắn với grant/session đó bị vô hiệu theo policy |
| Client | Client credential compromise | Có thể ảnh hưởng nhiều grant |
| User/account | Tài khoản bị disable | Các grant/token thuộc user bị chặn theo policy |

Theo RFC 7009, khi revoke refresh token, AS SHOULD vô hiệu hóa các access token dựa trên cùng authorization grant nếu AS hỗ trợ việc đó; khi revoke access token, AS MAY revoke refresh token tương ứng. Hành vi phải được ghi trong contract và test, đặc biệt với token rotation và multi-device sessions.

**Không revoke toàn bộ user session khi chỉ muốn revoke một device** nếu grant/session model cho phép phạm vi nhỏ hơn.

## 15. Revoke phải idempotent và chống race

Hai request revoke cùng token có thể đến đồng thời. Chỉ một request cần chuyển trạng thái; request còn lại vẫn trả response tương thích contract.

SQL minh họa:

```sql
UPDATE oauth_access_token
SET revoked_at = COALESCE(revoked_at, now()),
    state_version = CASE
      WHEN revoked_at IS NULL THEN state_version + 1
      ELSE state_version
    END
WHERE token_hash = :token_hash
  AND client_id = :authenticated_client_id;
```

Đây là minh họa, cần kiểm tra semantics RETURNING, row count và transaction isolation theo database. Nếu grant state được lưu riêng, update grant và phát event phải nhất quán.

Không publish event trước khi database commit. Nếu publish trước rồi transaction rollback, RS có thể reject token vẫn active. Nếu commit trước rồi process crash trước khi publish, RS có thể giữ cache stale. Transactional outbox giải quyết khoảng trống này.

## 16. Transactional outbox cho revoke event

Trong cùng transaction:

1. Cập nhật revoked_at/version.
2. Thêm event vào bảng outbox.
3. Commit.

Worker đọc outbox và publish event tới broker; sau khi publish thành công, đánh dấu event đã gửi. Nếu worker crash, event được retry.

Schema minh họa:

```sql
CREATE TABLE oauth_event_outbox (
    event_id       UUID PRIMARY KEY,
    event_type     VARCHAR(100) NOT NULL,
    aggregate_id   UUID NOT NULL,
    aggregate_ver  BIGINT NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at   TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON oauth_event_outbox(created_at)
    WHERE published_at IS NULL;
```

Worker cần claim event an toàn khi chạy nhiều instance, retry có backoff, dead-letter alert và retention cleanup. Consumer phải idempotent vì delivery có thể at-least-once.

## 17. Event contract không chứa raw access token

Event ví dụ:

```json
{
  "event_id": "b63e5b4e-5d8d-4f3b-a6b0-42bbf12c62c0",
  "type": "access_token_revoked",
  "issuer": "https://auth.lab.example",
  "token_ref": "opaque-internal-reference",
  "grant_ref": "grant-82",
  "state_version": 2,
  "occurred_at": "2026-12-05T05:00:00Z"
}
```

token_ref là internal random identifier hoặc reference được bảo vệ, không phải raw token. Đây là event contract nội bộ, không phải message format bắt buộc của RFC 7009/7662. Event bus cần authentication, TLS, authorization theo topic và retention phù hợp.

Nếu RS cần map token_ref tới local cache entry, introspection response có thể cung cấp một extension field nội bộ. Không coi extension đó là field tiêu chuẩn bắt buộc của RFC 7662.

## 18. Introspection phải phản ánh revoke state

RFC 7662 request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.lab.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<url-encoded-token>
```

Khi token active, response có thể gồm:

```json
{
  "active": true,
  "iss": "https://auth.lab.example",
  "sub": "user-17",
  "client_id": "orders-web",
  "aud": ["https://orders.lab.example"],
  "scope": "orders.read orders.write",
  "iat": 1796446800,
  "exp": 1796447700,
  "token_ref": "opaque-internal-reference"
}
```

Sau revoke hoặc expiry:

```json
{
  "active": false
}
```

token_ref là extension nội bộ trong ví dụ. Các metadata còn lại chỉ trả khi AS có và được phép công bố theo policy. Introspection caller phải được authenticate; không cho Client cuối gọi endpoint để kiểm tra token của người khác.

## 19. Đọc token state nhất quán

Một lỗi phổ biến: primary đã commit revoke nhưng introspection đọc từ replica chưa đồng bộ. Khi đó AS có thể trả active=true dù database primary đã ghi revoked.

Các lựa chọn:

- Đọc từ primary cho revocation-sensitive introspection.
- Dùng read-your-writes/strong consistency hoặc version-aware read.
- Replicate revoke state qua kênh có lag được đo và bound.
- Đưa revoke marker vào state store có consistency phù hợp.

Nếu đọc replica, phải đo replication lag và đưa nó vào revocation SLO. **Không cộng TTL cache và replica lag như hai giả định độc lập nếu có overlap; đo end-to-end để tránh tính sai.**

## 20. Spring Security 6: cấu hình Resource Server opaque

Trong lab, orders-api dùng Spring Security 6 và introspection endpoint:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.lab.example/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

Secret được inject từ secret manager, không commit vào YAML repository. Production cần TLS verification, connect/read timeout, connection pool, credential rotation và metrics.

Filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersResourceServerSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(
            org.springframework.security.config.Customizer.withDefaults()))
        .build();
  }
}
```

Đây là cấu hình Servlet stateless Bearer API không dựa trên browser cookie/session; nếu API dùng cookie, không tắt CSRF theo mẫu này. Chain chỉ match /api/orders/**; ứng dụng phải có fallback chain bảo vệ URL khác.

Khi introspection trả active=false, Spring Resource Server phải reject Bearer authentication. Không tự tạo Authentication từ token string khi AS lỗi hoặc inactive.

## 21. Spring Authorization Server: ưu tiên endpoint revocation được hỗ trợ

Nếu lab dùng Spring Authorization Server, kiểm tra version và cấu hình endpoint revocation built-in cùng OAuth2AuthorizationService. Token persistence phải hỗ trợ tra cứu authorization/token và cập nhật trạng thái revoked theo semantics của framework.

Không copy một controller custom vào production chỉ để có đường dẫn /oauth2/revoke. Nếu buộc phải làm adapter:

- Bảo đảm Client authentication theo OAuth Client policy.
- Parse form request đúng content type.
- Xử lý access token/refresh token và token type hint.
- Giới hạn token theo Client/grant.
- Không tiết lộ token existence.
- Cập nhật state và outbox trong cùng transaction.
- Viết protocol conformance tests.

Phần code repository ở các mục sau mô tả **application service contract** cho lab; không thay thế implementation protocol hoàn chỉnh của Spring Authorization Server.

## 22. Application service: revoke token theo client ownership

Interface gợi ý:

```java
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

record AuthenticatedOAuthClient(String clientId) {}

record TokenRecord(
    UUID tokenId,
    String clientId,
    UUID grantId,
    Instant expiresAt,
    Instant revokedAt,
    long stateVersion) {}

interface AccessTokenRepository {
  Optional<TokenRecord> findByDigestForUpdate(String digest);
  void markRevoked(UUID tokenId, Instant revokedAt, long nextVersion);
}

interface RevocationOutbox {
  void appendTokenRevoked(UUID tokenId, UUID grantId, long stateVersion,
                          Instant occurredAt);
}
```

Service:

```java
final class AccessTokenRevocationService {
  private final TokenDigester digester;
  private final AccessTokenRepository tokens;
  private final RevocationOutbox outbox;
  private final TransactionRunner transactions;
  private final Clock clock;

  void revoke(String rawToken, AuthenticatedOAuthClient client) {
    String digest = digester.digest(rawToken);
    transactions.required(() -> {
      tokens.findByDigestForUpdate(digest).ifPresent(record -> {
        if (!record.clientId().equals(client.clientId())) {
          return;
        }
        if (record.revokedAt() == null) {
          Instant now = clock.instant();
          long nextVersion = record.stateVersion() + 1;
          tokens.markRevoked(record.tokenId(), now, nextVersion);
          outbox.appendTokenRevoked(
              record.tokenId(), record.grantId(), nextVersion, now);
        }
      });
    });
  }
}
```

TransactionRunner và repository là abstraction của lab. Implementation phải bảo đảm markRevoked và appendTokenRevoked dùng cùng database transaction. Controller trả response theo RFC 7009 contract, không trả boolean cho biết record có tồn tại.

## 23. Introspection service: active false cho revoked token

Pseudocode service:

```text
introspect(rawToken, authenticatedResourceServer):
    digest = tokenDigester.digest(rawToken)
    record = tokenRepository.findByDigest(digest)

    if record missing:
        return { active: false }

    if record.revoked_at is not null:
        return { active: false }

    if record.expires_at <= now:
        return { active: false }

    if grant/client/account policy is inactive:
        return { active: false }

    if resource server is not allowed to inspect this token:
        return inactive or reject caller according to AS policy

    return minimal active metadata for this resource
```

Chỉ trả claims cần thiết. Nếu token không dành cho resource/caller đó, không tiết lộ thêm thông tin về subject, scope hoặc grant. Phân biệt caller authentication failure với inactive token trong internal logs/metrics; response công khai vẫn theo protocol.

## 24. Positive cache tại Resource Server

Cache có thể giảm introspection latency, nhưng positive entry là snapshot tại một thời điểm. Đặt:

```text
positive_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      approved_revocation_staleness_budget)
```

Ví dụ SLO 5 giây không cho phép positive cache TTL 60 giây. Cần tính thêm replica lag, event delivery, invalidation processing và late-loader race. Đo revoke staleness end-to-end thay vì chỉ nhìn TTL.

Không dùng expire-after-access để kéo dài positive state mỗi khi token được dùng. Kiểm hard deadline và token expiry trên từng cache hit.

## 25. Cache key và token reference

Không cache theo sub hoặc client_id: cùng subject có thể có nhiều token với audience, scope, expiry và trạng thái khác nhau.

Trong lab:

- Cache lookup key: HMAC-SHA-256 của raw token bằng secret riêng của RS.
- Cache value: principal tối thiểu, token expiry, hard deadline, token_ref, state version.
- Invalidation event: token_ref + version; consumer dùng reverse index để tìm local cache key.
- Không ghi raw token hoặc HMAC secret vào logs/metrics.

Nếu dùng custom token_ref trong introspection response, đây là extension AS–RS nội bộ cần versioning. Không coi nó là field tiêu chuẩn bắt buộc của RFC 7662.

## 26. Invalidation và late-loader race

Race cần xử lý:

```mermaid
sequenceDiagram
    participant L as Cache loader
    participant A as AS
    participant E as Event consumer
    L->>A: Introspect T1
    Note over A: active=true read before revoke
    A-->>L: Delayed active=true
    E->>L: Revoke T1, write tombstone
    E->>L: Invalidate positive entry
    L->>L: Old response completes
    L->>L: Attempt cache write
    Note over L: Reject write if generation is stale
```

Chỉ cache.invalidate(key) chưa đủ nếu loader đang chạy có thể ghi lại entry sau invalidation. Dùng generation/fencing hoặc tombstone có precedence cao hơn positive entry.

Consumer phải:

- Xử lý event idempotently.
- So sánh state version; event cũ không ghi đè version mới.
- Ghi tombstone trước khi xóa positive entry.
- Ngăn loader có generation cũ ghi cache.
- Replay/reconcile sau broker outage.
- Có metric consumer lag và dead-letter count.

## 27. Multi-pod và multi-region propagation

Mỗi pod có local cache riêng. Invalidation phải đến tất cả pod có thể nhận request:

```text
AS commit revoke
  -> transactional outbox
  -> broker publish
  -> consumer pod-1 -> tombstone/cache invalidate
  -> consumer pod-2 -> tombstone/cache invalidate
  -> consumer pod-3 -> tombstone/cache invalidate
  -> regional consumer / gateway / sidecar
```

Trong lab, tạo endpoint nội bộ hoặc test harness để kiểm tra mỗi instance. Không chỉ gửi một request qua load balancer vì có thể luôn đi vào pod đã cập nhật.

Nếu event bus không khả dụng, positive cache chỉ được dùng trong hard TTL đã duyệt; sau TTL phải introspect lại hoặc fail closed. Có thể bổ sung reconciliation định kỳ với AS, nhưng reconciliation không được thay thế bounded freshness.

## 28. Refresh token và grant family

Khi access token T1 bị revoke, xác định refresh token R1 có còn được phép cấp token mới không.

Nếu mục tiêu là logout một phiên/device:

1. Xác định grant/session tương ứng.
2. Revoke refresh token hoặc token family theo policy.
3. Vô hiệu hóa access tokens liên quan.
4. Phát event cho các RS cần invalidation.
5. Ngăn refresh token đã rotate bị replay.
6. Test rằng refresh endpoint không phát token mới từ grant đã revoke.

Không xóa mọi grant của user khi chỉ logout một thiết bị. Ngược lại, khi refresh token bị compromise, revoke riêng access token hiện tại có thể chưa đủ.

## 29. Client logout flow

Client cần ngăn request mới dùng token cũ, gọi revoke endpoint theo policy và xử lý lỗi mạng:

```text
logout():
    stop issuing new API requests
    capture token/grant to revoke
    clear local access-token usage
    call AS revocation endpoint
    record server-side result without logging token
    clear local refresh/session state
    show completed or pending state according to product policy
```

Nếu revoke request thất bại do network, xóa token local không chứng minh token đã inactive tại AS. Với UX nhạy cảm, có thể hiển thị trạng thái pending và retry an toàn; không retry vô hạn hoặc log credential.

## 30. High-risk operation: kiểm tra lại tại điểm commit

Revocation chặn authentication mới sau propagation window. Request đã authenticate trước revoke có thể đang xử lý. Với refund/cancel/admin, thêm check grant/account authorization version tại điểm commit.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as orders-api
    participant A as Authorization state
    participant DB as Orders database
    C->>R: POST cancel with T1
    R->>A: Validate token/grant
    A-->>R: Active, authorized
    R->>DB: Begin transaction
    Note over A: T1 is revoked
    R->>A: Recheck grant version before commit
    A-->>R: Revoked / version changed
    R->>DB: Rollback transaction
    R-->>C: Reject operation
```

Không phải mọi API đều cần round-trip thứ hai. Chỉ áp dụng cho operation có risk cao và có consistency/latency budget phù hợp. Ghi rõ revoke SLO áp dụng cho request mới hay cả transaction đã bắt đầu.

## 31. Error semantics

| Tình huống | Kết quả authentication | HTTP behavior |
| --- | --- | --- |
| Token revoked | Inactive | 401 invalid_token |
| Token expired | Inactive | 401 invalid_token |
| Token unknown | Inactive | 401 invalid_token |
| Token active, thiếu scope | Authenticated nhưng thiếu quyền | 403 insufficient_scope |
| Sai audience | Không dành cho RS | 401 invalid_token |
| AS timeout, cache miss | Không thể xác minh | Fail closed; map dependency error theo API contract |
| AS caller credential sai | Hạ tầng/RS configuration error | Alert nội bộ; không giả thành inactive |
| Event consumer lag vượt SLO | Revocation degraded | Alert/incident; không báo revoke enforcement hoàn tất |

Không trả stack trace, token state detail, subject hoặc grant metadata cho Client. Phân biệt invalid credential với dependency failure trong logs/metrics nội bộ.

## 32. Observability và SLO

Metric gợi ý (tên do ứng dụng định nghĩa):

```text
oauth_as_revocation_requests_total{client_profile, result}
oauth_as_revocation_commits_total{issuer_profile}
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_introspection_latency_seconds{resource_server}
oauth_rs_revocation_events_total{resource_server, outcome}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_revocation_staleness_seconds{resource_server, region}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
oauth_rs_positive_cache_age_seconds{resource_server}
```

Không gắn raw token, subject, email, refresh token hoặc secret vào labels. Dùng profile labels hữu hạn.

Định nghĩa:

```text
revocation_staleness =
  last successful NEW authentication at any in-scope RS
  - authoritative revoke commit time
```

SLO ví dụ: p99 revoke staleness không quá 5 giây trong normal operation. Failure mode (AS outage, broker outage, region partition) cần SLO hoặc risk acceptance riêng.

## 33. Dashboard cần có gì?

| Panel | Câu hỏi |
| --- | --- |
| Revoke request/commit | AS đã nhận và commit bao nhiêu revoke? |
| Introspection latency/error | RS có hỏi AS thành công không? |
| Positive cache age/hit ratio | Snapshot active cũ nhất bao lâu? |
| Event publish/consumer lag | Pod/region nào chưa nhận revoke? |
| Tombstone/invalidation count | Token reference nào đã được invalidated (aggregate) |
| Accepted-after-revoke probe | Có RS nào vẫn accept sau revoke không? |
| 401 vs 403 vs dependency error | Token invalid hay thiếu quyền hay AS down? |
| Refresh failures | Client có thể lấy token mới từ grant hợp lệ không? |
| Telemetry freshness | Zero event có phải pipeline mất dữ liệu không? |

Không kết luận zero stale acceptance chỉ từ metric counter bằng zero nếu scrape pipeline đang down hoặc series không tồn tại. Có synthetic probe và alert telemetry missing riêng.

## 34. Test pyramid cho dự án

| Tầng | Nội dung | Ví dụ |
| --- | --- | --- |
| Unit | Digest, active predicate, state transition, TTL | Token revoked => inactive |
| Repository | Transaction, row lock, outbox atomicity | DB rollback không phát event |
| AS integration | RFC 7009/7662 semantics | Revoke rồi introspect false |
| RS integration | Spring Bearer filter | Request bằng revoked token trả 401 |
| Event integration | Duplicate/order/replay | Tombstone version tăng idempotently |
| Multi-instance | 3 pods/2 regions | Mọi pod reject trong 5 giây |
| Failure/chaos | AS timeout, broker down, replica lag | Fail closed sau hard TTL |
| Security | No raw token, client ownership, audience | Client A không revoke token Client B |

Không dùng @WithMockUser để thay thế Bearer filter test khi mục tiêu là kiểm tra introspection/revocation. Test phải gửi Authorization header qua filter chain thật.

## 35. Unit test cho state transition

Các case tối thiểu:

```text
unknown token:
  revoke -> public success
  introspect -> active=false

active token:
  revoke -> revoked_at set, version increments
  introspect -> active=false

already revoked token:
  revoke again -> idempotent success
  version does not increment again

expired token:
  introspect -> active=false

token belongs to another client:
  revoke request -> no state disclosure
  token state remains unchanged
```

Kiểm tra transaction: nếu insert outbox thất bại thì state revoke phải rollback hoặc có cơ chế durable tương đương. Không để state đã commit nhưng event mất mà không có reconciliation.

## 36. Integration test với MockMvc

Skeleton test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenRevocationFlowTest {
  @Autowired MockMvc mockMvc;
  @Autowired TestTokenFixture tokens;

  @Test
  void revokedTokenCannotAccessOrders() throws Exception {
    String token = tokens.issueActiveOrdersReadToken();

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isOk());

    tokens.revokeThroughAsEndpoint(token);
    tokens.awaitRevocationPropagation(token);

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized());
  }
}
```

TestTokenFixture là fixture của lab. Test phải gọi revoke endpoint thật của AS test profile và đi qua Resource Server filter thật. Không mock Authentication trực tiếp vì như vậy bỏ qua token validation path.

Thêm test token thiếu scope trả 403; token U độc lập vẫn trả 200; token revoked không chạm controller/business service.

## 37. Multi-pod test

Kịch bản:

1. Phát T1 active.
2. Gửi request qua từng pod để warm local positive cache.
3. Revoke T1 tại AS và ghi authoritative commit timestamp.
4. Phát event tới broker.
5. Probe từng pod, gateway và region bằng T1.
6. Ghi last successful authentication.
7. Tính staleness và so với SLO 5 giây.
8. Lặp lại khi một consumer bị restart hoặc event bus chậm.
9. Xác minh token U vẫn active.

Load balancer có thể route nhiều lần tới cùng pod. Dùng pod-targeted test endpoint được bảo vệ hoặc service discovery trong test environment để chứng minh tất cả instance.

## 38. Chaos test và failure injection

Thử các failure:

- AS introspection timeout/429/5xx.
- Read replica lag sau revoke.
- Broker outage ngay sau DB commit.
- Consumer restart và duplicate event.
- Event out-of-order.
- In-flight introspection response đến sau tombstone.
- Một pod không nhận event.
- Rolling deployment trong lúc revoke.
- Redis/Caffeine cache eviction.
- Region network partition.

Kỳ vọng:

- Không cấp principal khi không thể xác minh và không có positive snapshot còn trong budget.
- Positive cache không vượt hard TTL/exp.
- Event replay/reconciliation đưa mọi instance về state mới.
- Late loader không ghi đè tombstone/version.
- SLO breach tạo alert và incident; không được che bằng metric aggregation.

## 39. Rollout, rollback và runbook

### Rollout

1. Deploy schema/outbox và introspection semantics trước.
2. Bật revoke cho test Client/cohort.
3. Bật RS event consumer ở shadow/observe mode.
4. Chạy multi-pod probe và xác nhận event propagation.
5. Bật enforcement invalidation cho cohort nhỏ.
6. Mở rộng dần sau khi SLO/metrics đạt.
7. Thông báo Client về logout/revoke behavior.

### Rollback

- Không rollback bằng cách accept mọi token.
- Nếu event bus lỗi, giữ bounded cache TTL; sau hard TTL fail closed.
- Có thể tạm ngừng revoke rollout cho cohort, nhưng không bỏ revoke state đã commit.
- Giữ database state/outbox để replay; không xóa tombstone vội.
- Mọi exception phải có owner, scope và expiry.

### Incident: token revoked vẫn được chấp nhận

1. Xác định token reference và revoke commit time.
2. Probe mọi pod/region/gateway.
3. Kiểm replica lag, event lag, cache age và late-loader race.
4. Ghi last acceptance và xác định SLO breach.
5. Contain bằng tombstone/deny marker hoặc revoke grant theo incident policy.
6. Kiểm refresh-token family nếu attacker có thể lấy token mới.
7. Chạy lại probes và lưu evidence.
8. Thêm regression test và cập nhật runbook.

## 40. Definition of Done và ghi nhớ

### Definition of Done

- [ ] Token state lưu digest, expiry, grant/client/audience/scope và revoke metadata.
- [ ] Revocation endpoint authenticate Client và không tiết lộ token existence.
- [ ] Revoke operation idempotent và state commit nhất quán.
- [ ] Transactional outbox bảo đảm event không mất sau commit.
- [ ] Introspection trả active=false cho revoked/expired/unknown token.
- [ ] RS dùng trusted introspection và reject inactive token.
- [ ] Positive cache có hard TTL, exp guard và key tách token.
- [ ] Invalidation event có idempotency, version/fencing và tombstone.
- [ ] Mọi pod/region/gateway trong scope reject token trong SLO.
- [ ] Refresh-token/grant/session semantics được test.
- [ ] High-risk transaction có commit-time guard khi yêu cầu.
- [ ] AS/broker/replica failure được test; fail-closed behavior rõ.
- [ ] Metrics/dashboard không chứa raw token hoặc PII.
- [ ] Runbook rollout/rollback/incident có owner.

### Ghi nhớ

**Thêm revocation cho opaque access token là một luồng end-to-end, không chỉ là một endpoint.** AS phải xác thực Client, cập nhật token/grant state một cách idempotent và commit state trước khi báo thành công. RFC 7662 introspection phải phản ánh active=false cho token revoked; RS chỉ tạo principal từ kết quả xác minh đáng tin cậy. Positive cache phải có hard TTL không vượt token expiry và revocation budget; event invalidation cần transactional outbox, delivery/replay, versioning, tombstone và chống late-loader race. Kiểm thử phải đi qua Bearer filter thật và probe mọi pod/region. Revoke access token cần xem xét refresh-token family; operation rủi ro cao có thể cần kiểm authorization lại tại transaction commit. **Chỉ coi dự án hoàn tất khi đo được thời gian từ authoritative revoke commit tới lần cuối RS chấp nhận authentication mới và chứng minh nó nằm trong SLO đã duyệt.**
