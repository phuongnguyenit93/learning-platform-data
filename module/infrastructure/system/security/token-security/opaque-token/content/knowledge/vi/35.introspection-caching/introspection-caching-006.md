# Cache theo token hash: thiết kế khóa cache introspection an toàn cho opaque access token

## 1. Tình huống: vì sao không dùng raw access token làm cache key?

Một hệ thống `orders-api` là **OAuth 2.0 Resource Server (RS)** xây bằng Spring Boot / Spring Security. Client gửi **opaque access token**:

```http
GET /api/orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_T1
Accept: application/json
```

RS không thể tin cậy đọc quyền từ chuỗi opaque. Nó gọi **token introspection (RFC 7662)** tới Authorization Server (AS):

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_T1&token_type_hint=access_token
```

AS phản hồi:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "sub": "orders-sub-7c2",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Nếu cùng access token được gửi nhiều lần, việc gọi AS cho mỗi request tốn **network latency, connection pool, AS capacity**. RS có thể cache **kết quả xác minh hợp lệ** trong một thời gian ngắn. Nhưng cách ngây thơ:

```java
// Không khuyến nghị: raw bearer token được dùng làm cache key.
cache.put(rawAccessToken, introspectionMetadata);
```

biến cache key thành **bản sao bearer credential**. Cache debug dump, metrics, heap dump, log hoặc API quản trị cache có thể làm lộ token đang active.

Một cách an toàn hơn là tính một **fingerprint không thể dùng làm Bearer token trực tiếp**, chẳng hạn **HMAC-SHA-256** với khóa riêng của RS, rồi dùng fingerprint làm một phần của cache key. Cần nhấn mạnh: **hash key không làm kết quả introspection đúng hơn**, không tự revoke token và không giải quyết sai audience/scope. Nó chủ yếu giảm rủi ro **lưu/lộ raw token trong cấu trúc tra cứu**.

Bài **“Cache theo token hash”** thuộc chương **Introspection caching** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là chọn cách hash đúng, tách môi trường/issuer/audience, giới hạn **TTL, expiration, revocation, cache consistency, privacy**, và triển khai bằng Spring Security mà không vô tình **fail open** khi AS không sẵn sàng.

> **Nguyên tắc:** **Cache key là định danh tra cứu, không phải bằng chứng cấp quyền.** Chỉ cache metadata đã được AS xác minh và qua policy RS, theo **token và trust context**, trong **thời gian hữu hạn**. Khi không có bằng chứng hợp lệ, **không cấp quyền**.

## 2. Bốn đối tượng dễ bị gọi nhầm là “token hash”

| Đối tượng | Nơi thường dùng | Mục đích | Có nên giống nhau? |
| --- | --- | --- | --- |
| **Raw opaque access token** | Client, RS khi nhận request, AS khi tra token | Bearer credential có thể truy cập API | Không đưa vào log/cache key công khai |
| **AS token lookup digest** | Kho trạng thái token phía AS | So sánh/tra token do AS cấp | Có chính sách và khóa riêng; không mặc nhiên chia sẻ với RS |
| **RS introspection cache fingerprint** | Cache bên Resource Server | Tìm metadata đã xác minh cho token | Ưu tiên domain/key riêng với AS |
| **Telemetry correlation fingerprint** | Logs/audit được kiểm soát | Liên hệ sự kiện trong khoảng phù hợp | Nên dùng key/domain/retention khác cache |

Ví dụ:

```text
raw token:
  otk_example_T1                 # bearer credential, cực kỳ nhạy cảm

AS lookup key:
  HMAC(K_AS_lookup, raw_token)   # chỉ ví dụ mô hình lưu token ở AS

RS cache key:
  HMAC(K_RS_cache, context || raw_token)

Telemetry key:
  HMAC(K_telemetry, context || raw_token)
```

**Không tự suy rằng `hash(token)` ở AS và RS phải bằng nhau.** Hai thành phần có quyền, rủi ro và vòng đời key khác nhau. RS chỉ cần fingerprint ổn định để tra cache trong thời gian chính sách cho phép; AS có thể dùng digest/HMAC khác để quản lý token state.

**Không gửi RS cache HMAC key tới Client, không đưa nó vào AS introspection request**, và không sử dụng fingerprint như một access token thay thế.

## 3. Luồng cache theo hash trong Spring Security

```mermaid
flowchart TD
    C[Client: Authorization Bearer T1] --> F[Spring BearerTokenAuthenticationFilter]
    F --> I[Cached OpaqueTokenIntrospector decorator]
    I --> H[HMAC token với domain và trust context]
    H --> K{Cache hit còn TTL?}
    K -- Có --> V[Metadata snapshot đã xác minh]
    K -- Không --> A[Trusted AS RFC 7662 introspection]
    A --> P{active + issuer/aud/exp + policy hợp lệ?}
    P -- Không --> D[Reject / không cache positive]
    P -- Có --> T[Giới hạn TTL và cache metadata cần thiết]
    T --> V
    V --> Z[Spring Authentication / GrantedAuthority]
    Z --> B[Scope, sender binding, object authorization]
```

Các bước:

1. `BearerTokenResolver` lấy **đúng nguyên vẹn** token từ HTTP Authorization header.
2. Lớp cache tính **key dẫn xuất từ token** trước khi tra cache; không log token thô.
3. **Cache hit** chỉ được dùng nếu entry vẫn còn TTL và trust/policy epoch phù hợp.
4. **Cache miss** gọi AS qua `OpaqueTokenIntrospector` chuẩn; AS kiểm token và trả metadata.
5. Decorator/RS policy kiểm **active, issuer, audience, expiration, scope contract, token type và principal** theo hợp đồng.
6. RS lưu metadata tối thiểu, TTL không vượt giới hạn; cache key là **fingerprint**, không phải raw credential.
7. Mỗi request vẫn kiểm **route scope, tenant/object rights**, và **DPoP/mTLS proof nếu token sender-constrained**.

**Không được** coi một cache hit tự động cho phép bỏ bước 7. Quyền trên đơn hàng có thể thay đổi dù access token và `sub` không đổi.

## 4. Tại sao key là raw token tạo rủi ro?

Một cache bằng `Map<String, Principal>` có thể vô tình lưu credential ở nhiều nơi:

- **Heap dump, crash dump, support bundle** có thể chứa map keys.
- **Cache debug instrumentation** có thể ghi `key.toString()`.
- **Metrics** có thể gắn key vào tags/labels, tạo lượng nhãn khổng lồ và lộ token.
- **Distributed cache monitoring** có thể cho operator thấy toàn bộ key.
- **Error messages** từ cache client có thể bao gồm serialized key.
- **Backup/snapshot/replication** mang key sang nhiều node/region.
- **Incident ticket** paste cache entry có thể chứa access token chưa hết hạn.

Với Bearer token thông thường, **ai có raw token đang active có thể thử dùng nó** nếu không có sender-binding hoặc biện pháp khác. Vì thế log/cache key bị lộ không chỉ là vấn đề privacy, mà còn là **credential theft**.

Hash key làm giảm rủi ro **bên đọc key có thể replay ngay giá trị đó**. Tuy nhiên:

- Raw token **vẫn đi qua HTTP request và introspection POST**.
- Delegate/HTTP client có thể giữ raw token trong memory.
- Cache value có thể chứa **PII/claims**.
- Nếu attacker đọc cả **raw HTTP traffic** hoặc kiểm soát process, hash key **không bảo vệ được** token.
- Một hash fingerprint ổn định vẫn cho phép **link nhiều lần sử dụng token**.

**Token hash không phải cơ chế mã hóa toàn bộ đường xác thực.** Phải có TLS, secret management, access control, redaction, TTL và audit.

## 5. Yêu cầu cơ bản đối với một cache-key hash

Một hash/digest dùng làm key tra introspection cần:

1. **Deterministic:** Cùng raw token và cùng trust context tạo cùng key trong một khoảng phiên bản key.
2. **Khó đảo ngược:** Từ key không dễ phục hồi raw token khi token đủ entropy hoặc HMAC key còn kín.
3. **Collision resistant:** Hai token khác nhau rất khó ra cùng key.
4. **Không thay đổi bytes có ý nghĩa:** Không lowercase/trim/re-encode token tùy tiện.
5. **Phân tách domain:** RS cache key không bị nhầm với AS storage hash hoặc telemetry ID.
6. **Phân tách trust context:** Issuer/resource/caller/tenant/policy chi phối cách cache được tái sử dụng.
7. **Versioning:** Có thể rotate key HMAC mà không dùng nhầm entry cũ.
8. **Không chứa secret thô trong representation:** Cache key/log diagnostics không dump raw token.

**Hash tự nó không chứng minh token thuộc AS nào.** Với opaque token, issuer thường chỉ biết sau khi introspect. Các thông số trust context dùng trước introspection phải đến từ **cấu hình tin cậy hoặc routing đã được xác thực**, không lấy từ token string chưa xác minh.

## 6. SHA-256 thuần hay HMAC-SHA-256?

Hai lựa chọn thường được cân nhắc:

```text
SHA-256:
  key = SHA256(rawToken)

HMAC-SHA-256:
  key = HMAC(K_cache, domain || context || rawToken)
```

| Tiêu chí | SHA-256 không khóa | HMAC-SHA-256 có khóa |
| --- | --- | --- |
| Cùng input → cùng output | Có | Có khi cùng key |
| Cần quản trị secret key | Không | **Có** |
| Bảo vệ khi raw token có entropy cao | Thường đủ chống preimage thực tế | Có thêm lớp hạn chế tính fingerprint khi không có key |
| Chống offline guessing token yếu | **Không tốt** nếu token đoán được | Tốt hơn khi HMAC key không lộ |
| Cho bên thứ ba tự tính fingerprint | Có | Không nếu key giữ kín |
| Domain/environment separation | Phải encode context rõ | Encode context **và** có thể tách key |
| Rotate fingerprint namespace | Đổi domain/context hoặc thuật toán | Đổi key version/secret |
| Rủi ro nếu key bị lộ | Không có key để lộ | Bên có key có thể tính/correlate fingerprints |

Opaque token **nên là chuỗi ngẫu nhiên có entropy cao** do AS tạo bằng CSPRNG. Với token thật sự có entropy cao, SHA-256 thường đã làm việc khôi phục raw token từ digest bất khả thi trong thực tế. **HMAC không thay thế yêu cầu token phải khó đoán**, nhưng giúp giảm khả năng một bên có quyền đọc cache **tự tạo digest để kiểm thử danh sách token đoán được** hoặc correlation ngoài phạm vi.

Trong hệ thống có quản lý khóa tốt, lựa chọn thực dụng là **HMAC-SHA-256** cho RS introspection cache key, với **key riêng theo workload/trust domain**. Nếu chọn SHA-256 thuần, cần ghi nhận threat model và chứng minh token entropy đủ mạnh; không chỉ khẳng định “hash nên không thể bị lộ”.

## 7. Không dùng hash không phù hợp hoặc “mã hóa” tự chế

Các phương án cần tránh:

```text
key = rawToken.substring(0, 12)         # Mất entropy, leak prefix token
key = rawToken.toLowerCase()            # Làm thay đổi token có phân biệt case
key = Base64Encode(rawToken)            # Encoding đảo ngược được
key = MD5(rawToken)                     # Không phù hợp lựa chọn bảo mật mới
key = SHA1(rawToken)                    # Không phù hợp lựa chọn bảo mật mới
key = JavaString.hashCode(rawToken)     # 32-bit non-cryptographic hash
key = encryptionWithFixedIV(rawToken)   # Tự chế nguy hiểm và có thể đảo ngược
```

`String.hashCode()` có không gian nhỏ và collision dễ dàng, **không được dùng làm định danh bảo mật của token**. Một cache chỉ nhìn `hashCode` có thể trả sai metadata giữa hai token khác nhau: hậu quả là **cross-token authentication** nếu code không so sánh khóa đầy đủ.

**Không giải quyết bằng việc cắt SHA-256 xuống vài byte** chỉ để ngắn key. Với lượng token và lưu lượng lớn, xác suất collision tăng theo hiệu ứng birthday. Sử dụng **full 256-bit digest** hoặc một mức truncation được phân tích độc lập theo quy mô/tính nhạy cảm; với cache auth thông thường **không cần cắt**.

## 8. Threat model: hash bảo vệ được cái gì và không?

| Attacker có khả năng | Raw token key | SHA-256 key | HMAC key |
| --- | --- | --- | --- |
| Chỉ đọc **cache keys** | Có thể replay token | Không replay trực tiếp bằng digest | Không replay trực tiếp bằng digest |
| Chỉ đọc **cache keys**, biết vài token yếu có thể đoán | Truy cập token nếu key raw | Có thể offline-guess và so digest | Không tự so digest nếu không biết HMAC key |
| Đọc **cache values** có `sub`/scope | Rò metadata | Vẫn rò metadata | Vẫn rò metadata |
| Đọc **request/HTTP client logs** có raw token | Token bị lộ | Token bị lộ | Token bị lộ |
| Đọc **RS HMAC key** nhưng không có raw token | — | — | Có thể tính fingerprint đoán trước; không tự lấy raw token mạnh |
| Kiểm soát RS process/memory | Có thể lấy raw token đang xử lý | Có thể lấy raw token đang xử lý | Có thể lấy raw token và HMAC key |
| Ghi cache entry giả vào trusted cache | Có thể giả validation | Có thể giả validation | Có thể giả validation nếu không có integrity/access control |
| Xem metrics có key ổn định | Link request theo token | Có thể correlation | Có thể correlation |

**HMAC cache key không xác thực nội dung cache value** và không ngăn attacker có quyền ghi cache sửa `active:true`/authorities. Quyền **write/flush/replicate cache** phải được kiểm soát như một **security-critical dependency**, đặc biệt khi dùng Redis/distributed cache.

## 9. Domain separation: một fingerprint dành riêng cho RS cache

Không nên dùng cùng một HMAC input/key cho nhiều chức năng. Một thiết kế rõ:

```text
HMAC input:
  domain = "oauth2:opaque:introspection-cache:v1"
  trusted_issuer_id
  resource_server_id
  validation_policy_version
  raw_token_bytes

HMAC key:
  K_orders_cache_v3
```

**Domain separation** giảm nguy cơ một digest từ hệ thống khác bị diễn giải nhầm là cache token key của orders-api. Các **context fields** phải được encode không mơ hồ:

```text
Không an toàn nếu delimiter mơ hồ:
  "ab" + ":" + "c"  và  "a" + ":" + "bc"
  có thể bị hiểu sai nếu parser ghép/lược delimiter.

Ưu tiên:
  versioned, length-prefixed binary encoding,
  hoặc canonical structured encoding với schema cố định.
```

Một pattern có thể tách:

```text
cacheKey = (
  key_version,
  trusted_issuer_reference,
  rs_reference,
  tenant_trust_partition,
  policy_epoch,
  HMAC(K_cache, domain || context || rawToken)
)
```

Không phải mọi context đều cần nhúng vào **cả HMAC input và cache key tuple**. Nhưng phải xác định **tính duy nhất, trust isolation, invalidation và logging** trong thiết kế. Tránh tạo key quá dài chứa PII raw.

## 10. Chọn trust context khi issuer chưa nằm trong opaque token

Opaque token thường không chứa thông tin issuer đọc được. Nếu RS phải gọi nhiều AS, câu hỏi: **tính hash với issuer nào trước khi introspection?**

Các cách có thể chấp nhận khi thiết kế đúng:

- Mỗi **SecurityFilterChain/trusted ingress** đã được gắn **issuer/AS configuration** cụ thể.
- Một **authentication manager routing layer** dùng thông tin **request được xác thực/trusted gateway contract** để chọn trust domain.
- Một **AS broker** do tổ chức quản lý xử lý token lookup và trả issuer/audience sau xác minh.
- Cache tách hoàn toàn theo mỗi **introspector/AS client** nên không có lookup cross-issuer.

**Không lấy `iss` do Client khai trong query/header rồi ghép URL introspection**; dễ gây SSRF hoặc gửi raw token/RS secret tới endpoint không được phép.

Ví dụ:

```text
orders-api / issuer A:
  cache partition = "AS_A__ORDERS__policy3"
  token T1 => HMAC K_A(...)

billing-api / issuer A:
  cache partition = "AS_A__BILLING__policy2"
  token T1 => HMAC K_B(...)

orders-api / issuer B:
  cache partition = "AS_B__ORDERS__policy1"
  token T1 => HMAC K_C(...)
```

Nếu AS cấp token có cùng raw string rất hiếm (hoặc dữ liệu test cố ý trùng), cache vẫn không được **reuse metadata của issuer khác**. Tách trust context là hàng rào logic, không chỉ dựa vào “xác suất token ngẫu nhiên khó trùng”.

## 11. Hash cần giữ nguyên byte/value của opaque token

Bearer token value thường **case-sensitive**. Hashing phải nhất quán với giá trị được AS dùng để tra cứu:

```text
T1 = "Opaque_AbC"
T2 = "Opaque_aBc"

T1 != T2
HMAC(T1) != HMAC(T2)  # với xác suất áp đảo
```

Không:

- `toLowerCase()`, `toUpperCase()` hoặc Unicode normalize token không có trong contract.
- `trim()` raw token để “sửa” Client malformed rồi biến nó thành token khác.
- Hash toàn bộ `"Bearer otk_T1"` ở một layer nhưng chỉ `"otk_T1"` ở layer khác.
- Dùng default charset của platform; nên **UTF-8 rõ ràng** cho chuỗi token theo hợp đồng.
- Chuyển query token thành header fallback nếu không được phép.

Ví dụ về encoding:

```java
byte[] tokenBytes = rawToken.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

Với **OAuth Bearer syntax**, token có bảng ký tự được ràng buộc bởi RFC 6750; các Unicode edge cases thường thuộc **malformed credential** thay vì nội dung token hợp lệ. Dùng parser của Spring để trích token trước khi HMAC; không viết parser tùy ý trong cache layer.

**Lưu ý về memory:** Java `String` và byte[] tạm có thể tồn tại trong heap trước khi GC. `Arrays.fill(bytes,(byte)0)` có thể giảm retention của mảng riêng bạn tạo, nhưng không xóa được String gốc do Servlet/framework giữ. Vì vậy vẫn cần bảo vệ **heap dump và runtime access**.

## 12. Salt ngẫu nhiên mỗi lần không phù hợp cho lookup cache

Hash password thường sử dụng **salt ngẫu nhiên riêng cho từng password** vì nguy cơ password bị đoán. Nhưng cache token cần **cùng input → cùng key**:

```text
Request 1:
  salt=random_A
  key=SHA256(salt_A || T1)

Request 2:
  salt=random_B
  key=SHA256(salt_B || T1)

key1 != key2
=> cache miss liên tục nếu không lưu thêm một mapping.
```

Đối với token entropy cao, không cần dùng **bcrypt/scrypt/Argon2** để xây cache key như xử lý password. Những thuật toán cố ý chậm này có thể tạo **CPU DoS** nếu attacker gửi nhiều random Bearer tokens.

**HMAC-SHA-256 với secret key ổn định theo phiên bản** là phương án hợp lý cho lookup tốc độ cao. Key xoay theo lifecycle được kiểm soát; không sinh salt random mới cho mỗi request rồi kỳ vọng cache hit.

## 13. Key HMAC phải được quản trị như một secret riêng

Nếu chọn HMAC, **K_cache** là secret của workload RS:

| Kiểm soát | Quy tắc |
| --- | --- |
| Sinh khóa | Dùng CSPRNG từ secret manager, đủ entropy (ví dụ 256 bit) |
| Lưu khóa | Secret manager/Kubernetes Secret có RBAC/encryption phù hợp |
| Phân phối | Cấp cho đúng RS workload/region cần dùng |
| Phân tách | Không tái dùng khóa JWT signing, AS token lookup hoặc telemetry |
| Truy cập | Restrict app/admin/pod; audit đọc/rotate |
| Log | Không in raw key, Base64 key hoặc HMAC intermediate |
| Version | Gắn version identifier không nhạy cảm |
| Rotation | Xoay đồng bộ key và invalidate/rekey cache |
| Thu hồi | Đánh giá blast radius nếu key bị lộ |
| Môi trường | Dev/staging/prod dùng khóa khác |

Spring Boot config minh họa:

```yaml
app:
  oauth2:
    introspection-cache:
      hmac-key-version: "v3"
      hmac-key-base64: ${RS_CACHE_HMAC_KEY_B64}
      positive-max-ttl: 2s
      maximum-size: 100000
```

Nhóm `app.oauth2.introspection-cache.*` là **cấu hình do ứng dụng tự định nghĩa**, không phải Spring Boot tự áp dụng cho cache của `OpaqueTokenIntrospector`. Cần viết binding, validation và đưa giá trị vào bean đang xử lý request.

**Không ghi secret literal vào YAML, Dockerfile, command line hoặc log**. Environment variable là một kênh đưa secret vào process, **không phải kho bí mật bất khả đọc**; cân nhắc file mount/secret manager theo nền tảng.

## 14. Java: hàm HMAC-SHA-256 với encoding không mơ hồ

Ví dụ cho **Java 17**, dùng các API chuẩn `javax.crypto`. Class này chỉ sinh **cache fingerprint**, không xác minh OAuth token:

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class OpaqueTokenCacheFingerprint {
  private static final String DOMAIN =
      "oauth2:opaque:introspection-cache:v1";

  private final SecretKeySpec secretKey;

  public OpaqueTokenCacheFingerprint(byte[] secretKeyBytes) {
    if (secretKeyBytes == null || secretKeyBytes.length < 32) {
      throw new IllegalArgumentException(
          "HMAC key must contain at least 32 random bytes");
    }
    this.secretKey = new SecretKeySpec(
        secretKeyBytes.clone(), "HmacSHA256");
  }

  public String fingerprint(
      String trustedIssuerRef,
      String resourceServerRef,
      String policyVersion,
      String rawAccessToken) {
    if (rawAccessToken == null || rawAccessToken.isEmpty()) {
      throw new IllegalArgumentException("Missing opaque token");
    }
    if (trustedIssuerRef == null || resourceServerRef == null
        || policyVersion == null) {
      throw new IllegalArgumentException("Missing trusted key context");
    }

    byte[] encoded = encodeWithLengths(
        DOMAIN, trustedIssuerRef, resourceServerRef,
        policyVersion, rawAccessToken);
    try {
      // Mac KHÔNG thread-safe: tạo instance riêng cho mỗi phép tính.
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(secretKey);
      byte[] digest = mac.doFinal(encoded);
      return Base64.getUrlEncoder()
          .withoutPadding().encodeToString(digest);
    } catch (GeneralSecurityException failure) {
      // Không fallback sang hash yếu hoặc raw token key.
      throw new IllegalStateException("Cannot derive cache key", failure);
    } finally {
      java.util.Arrays.fill(encoded, (byte) 0);
    }
  }

  private static byte[] encodeWithLengths(String... parts) {
    try (ByteArrayOutputStream output = new ByteArrayOutputStream();
         DataOutputStream data = new DataOutputStream(output)) {
      for (String part : parts) {
        byte[] utf8 = part.getBytes(StandardCharsets.UTF_8);
        data.writeInt(utf8.length);
        data.write(utf8);
        java.util.Arrays.fill(utf8, (byte) 0);
      }
      data.flush();
      return output.toByteArray();
    } catch (IOException impossibleForMemoryStream) {
      throw new IllegalStateException(
          "Cannot encode cache-key context", impossibleForMemoryStream);
    }
  }
}
```

Ví dụ sử dụng:

```java
byte[] keyFromSecretManager = loadBase64DecodedCacheKey();
OpaqueTokenCacheFingerprint fingerprint =
    new OpaqueTokenCacheFingerprint(keyFromSecretManager);

String key = fingerprint.fingerprint(
    "trusted-as-primary",
    "orders-api",
    "orders-token-policy-v3",
    rawAccessToken);

// Truyền 'key' vào cache; KHÔNG ghi rawAccessToken.
```

`loadBase64DecodedCacheKey()` là **hàm giả định của application bootstrap**, không phải API Spring hoặc Java có sẵn. Phần quản trị key/secret manager phải được triển khai riêng. `Base64` ở đây chỉ là encoding **đưa khóa bí mật qua cấu hình**, không phải mã hóa bảo mật.

### Vì sao dùng length-prefix?

`DataOutputStream.writeInt(length)` trước từng chuỗi UTF-8 giúp tách rõ các thành phần. Cùng raw token nhưng `issuer/RS/policy` khác tạo thông điệp HMAC khác. Không thể mơ hồ khi một chuỗi chứa dấu `:` hoặc `|`.

### Những giới hạn quan trọng của ví dụ

- **HMAC không xác minh token** và không tạo `active:true`.
- Dùng **full 256-bit digest**, encode URL-safe chỉ để làm cache key.
- `Mac` được tạo **mỗi phép tính**, vì `Mac` không thread-safe.
- Một lượng request token rất dài vẫn tạo chi phí; **giới hạn HTTP header/token length ở edge/server**, không chỉ dùng cache hash.
- Xóa mảng tạm không xóa raw token `String` hoặc bản sao trong framework memory.
- Ví dụ không mã hóa cache value, không xử lý cache authorization/expiry/revocation.
- Việc cho HMAC input là raw String giả định token nhận theo **Bearer parser hợp lệ**; không tự parse HTTP header tại hàm này.

## 15. Cache key nên chứa trường nào?

Một cache key logic có thể có hình dạng:

```text
CacheKey {
  algorithm_version: v1
  key_version:       v3
  trusted_as:        primary
  resource_server:   orders-api
  trust_partition:   region-or-tenant-policy
  policy_epoch:      orders-policy-12
  token_fingerprint: HMAC(...)
}
```

| Trường | Vì sao có thể cần? | Cảnh báo |
| --- | --- | --- |
| Algorithm/key version | Rotate thuật toán/secret không nhầm keys | Không nhúng raw secret |
| Trusted AS | Không dùng metadata từ issuer khác | Xác định từ config/trust routing, không từ query chưa kiểm |
| RS/caller identity | AS có thể trả metadata khác nhau cho caller khác | Ràng buộc introspection registration |
| Audience/resource | Tránh cache cross-resource | Có thể trùng RS identity nhưng cần contract rõ |
| Tenant/trust partition | Ngăn cross-tenant metadata leakage | Tenant đầu vào chưa xác minh **không tạo trust** |
| Policy epoch | Khi validator/scope rules đổi, key mới miss | Version do deploy/control plane cấp |
| HMAC fingerprint | Phân biệt token trong partition | Không dùng raw token |

**Không nên dùng `sub` làm token-cache key**: hai token cùng user có thể khác **scope, expiration, audience, grant, Client, sender binding hoặc trạng thái revoke**.

**Không nên dùng `client_id` hoặc `scope` do Client tự đưa trong request để quyết định cache namespace**. Chúng chỉ đáng tin khi từ AS/token validation hoặc một cấu hình đã xác minh.

## 16. Cache value cần giữ gì, bỏ gì?

Ví dụ cache value phù hợp:

```json
{
  "issuer": "https://auth.example.test",
  "audience": ["https://orders-api.example.test"],
  "subject_ref": "orders-sub-7c2",
  "granted_scopes": ["orders.read"],
  "token_exp": 1893456000,
  "validated_policy_version": "orders-v3"
}
```

Tùy ứng dụng, có thể lưu **`OAuth2AuthenticatedPrincipal`** đã được introspector xác minh và decorator đã check. Nhưng không mặc định lưu:

- Raw access token hay refresh token.
- Credential `client_secret_basic` của RS.
- Full user profile/email/phone nếu không cần.
- Original HTTP request headers, DPoP proof hoặc private key.
- Mọi response metadata AS trả mà RS không có quyền sử dụng.
- Stack traces/HTTP client request/response chứa token.

Một value đã xác minh ở thời điểm `t0` chỉ là **snapshot**; nó không chứng minh mọi request sau này vẫn có quyền trên mọi object. Phải giữ **per-request business authorization**, và nếu dùng sender-constrained tokens thì phải **kiểm proof/certificate trong request hiện tại**.

Nếu cache lưu principal có cả token object hoặc credentials bên trong, phải kiểm class/serialization thực tế. Không giả định `OAuth2AuthenticatedPrincipal` tự loại mọi credential hoặc metadata nhạy cảm khi serialize.

## 17. TTL dương: giới hạn bởi exp, policy và ngân sách thu hồi

**TTL** quyết định **khoảng thời gian cache được phép dùng snapshot `active:true`** trước khi cần introspect lại. Công thức tư duy:

```text
remaining_lifetime = max(0, exp - now)

positive_ttl = min(
  configured_max_positive_ttl,
  remaining_lifetime,
  revocation_staleness_budget,
  trust_policy_limit
)
```

Ví dụ (số giả định):

| Tình huống | Max TTL | Token còn hạn | Revoke budget | TTL hợp lệ lớn nhất |
| --- | ---: | ---: | ---: | ---: |
| Token còn 10 phút | 5 s | 600 s | 5 s | **5 s** |
| Token còn 3 giây | 5 s | 3 s | 5 s | **≤3 s** |
| Endpoint nhạy cảm | 5 s | 600 s | 1 s | **1 s** |
| Token hết hạn | 5 s | 0 s | 5 s | **0 s / từ chối** |
| Không có `exp` nhưng contract yêu cầu | 5 s | Không xác định | 5 s | **Từ chối token theo contract** |

**`exp` là optional theo RFC 7662**, nên nếu hệ thống muốn giới hạn cache bằng expiry thì có hai lựa chọn hợp lệ về kiến trúc:

1. **Yêu cầu `exp` trong AS–RS contract** và từ chối metadata thiếu trường.
2. Chọn policy **TTL rất bảo thủ hoặc không cache** khi AS không trả `exp`, nếu ứng dụng vẫn có đủ bằng chứng khác để chấp nhận token.

Không lấy `expires_in` từ Client request hoặc suy expiry bằng cách decode chuỗi opaque. **Token đã hết hạn không được nhận** chỉ vì cache entry còn tồn tại.

## 18. Read timeout và TTL: không dùng stale-if-error vô thời hạn

Đường đi với cache:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache HMAC fingerprint
    participant A as Authorization Server
    C->>R: Bearer T1
    R->>K: key=HMAC(context,T1)
    alt Positive entry còn TTL
        K-->>R: Metadata đã xác minh
        R-->>C: Tiếp tục authorization
    else Cache miss hoặc expired
        R->>A: POST /introspect T1
        alt AS trả active=true hợp lệ
            A-->>R: Metadata
            R->>K: Cache dương bounded TTL
            R-->>C: Tiếp tục authorization
        else active=false
            A-->>R: active=false
            R-->>C: Invalid token
        else Timeout/5xx
            A--xR: Không có trạng thái mới đáng tin
            R-->>C: Verification unavailable, fail closed
        end
    end
```

**Read timeout không phải `active:false`**, cũng không phải `active:true`. Nếu cache đã hết hạn, **không kéo dài giá trị `active:true` trước đó** chỉ vì AS outage.

Nếu có yêu cầu “stale-while-revalidate” hoặc “stale-if-error” cho kết quả bảo mật, phải được **thẩm định threat model, revocation SLO và giới hạn cứng riêng**; không sao chép semantics cache HTTP cho tài liệu công khai sang authentication.

## 19. Revocation: hash key không tự xóa metadata đã cache

AS revoke access token T1 ở thời điểm `t_revoke`. RS đang giữ:

```text
CacheKey = HMAC(K, context || T1)
Value    = active:true, scope:orders.read
TTL      = còn 2 giây
```

HMAC **không hề thay đổi** khi token bị revoke. Nếu request mới đến trước khi cache hết TTL, RS **có thể dùng snapshot cũ** trong ngân sách đã chấp thuận, trừ khi có invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant A as AS state
    participant K as RS introspection cache
    participant R as RS request
    A->>A: Revoke T1
    R->>K: Lookup fingerprint T1
    alt Entry còn TTL
        K-->>R: Snapshot active=true cũ
        Note over R: Revocation staleness trong TTL policy
    else Entry expired / invalidated
        R->>A: Introspect T1
        A-->>R: active=false
        R->>R: Reject
    end
```

**Không tuyên bố “cache theo hash cho phép revoke tức thì”**. Nếu cần gần tức thời, cân nhắc:

- TTL dương rất ngắn hoặc **không cache** endpoint nhạy cảm.
- AS→RS **invalidation event** được xác thực và có recovery.
- Thêm **grant/session security epoch** vào validation/policy khi state có thẩm quyền.
- Stronger online checks đối với hành động tài chính/quyền cao.
- Đo **AS commit revoke → RS cuối cùng ngừng chấp nhận token** trên nhiều instances/regions.

Hash key chỉ giúp **tra metadata trong cache**; nó không làm RS biết AS token state đã đổi.

## 20. Negative caching: có nên cache `active:false`?

**Positive cache** giữ kết quả token còn hiệu lực. **Negative cache** giữ kết quả AS xác định token không hoạt động, thường để hạn chế traffic token guessing.

| Response/sự cố | Có thể cache? | Lưu ý |
| --- | --- | --- |
| `active:true` và metadata đạt RS policy | **Có**, TTL hữu hạn | Đo revocation staleness |
| `active:false` từ AS đáng tin | **Cân nhắc TTL âm rất ngắn** | Đề phòng issuance/replication lag, không trộn outage |
| Token sai issuer/audience theo RS policy | Có thể từ chối mà không cache | Nếu cache, scope đúng partition/policy version |
| AS timeout, TLS/DNS failure | **Không cache thành active/inactive** | Đó là dependency error |
| AS HTTP 401/403 do RS caller auth lỗi | **Không cache token negative** | Sửa RS secret/IAM |
| Malformed HTTP introspection response | **Không coi là active:false** | Contract violation |

**Negative cache không tự phải lưu `OAuth2AuthenticatedPrincipal`**. Có thể dùng một marker phân loại “AS confirmed inactive” trong TTL riêng, không dump token.

Một false negative có thể ảnh hưởng trải nghiệm/Client refresh. Một false positive **nguy hiểm hơn về bảo mật**, vì cho phép token đã revoke hoặc không hợp lệ. Bởi vậy positive caching cần kiểm soát chặt cả **nguồn dữ liệu, TTL và invalidation**.

## 21. Đặt thời hạn cache ở thời điểm nào?

Một chi tiết thường bị bỏ qua: AS mất 900 ms trả introspection result. RS tính TTL `5s` **từ khi bắt đầu call** hay **sau khi nhận response**?

Nếu AS đã đánh giá `active:true` ở thời điểm `t_as`, metadata có thể cũ trước khi RS nhận. Một lựa chọn bảo thủ:

```text
validated_at_rs = time_after_completed_introspection
allowed_ttl = min(
  max_ttl,
  exp - now,
  revocation_budget_adjusted_for_network_and_AS_lag
)
```

**Không thể biết chính xác AS evaluate state tại thời điểm nào nếu không có contract/timestamp phù hợp**. Vì vậy TTL quá dài có thể **cộng dồn** AS queue/replica lag với RS cache staleness.

Với nhu cầu nghiêm ngặt:

- AS cung cấp semantics rõ về replica consistency/snapshot.
- RS đo time spent in introspection và policy bảo thủ.
- Giảm TTL khi AS latency tăng hoặc chuyển sang non-cached validation cho endpoint nhạy cảm.
- Định nghĩa revocation SLO trên **request quan sát**, không chỉ theo timestamp insert cache.

**Không phải mọi token đều nên cache cùng TTL**. Có thể có policy theo resource/action risk level, miễn là **cache key/trust context và sự phân quyền vẫn chính xác**.

## 22. Cache stampede: token hash giống nhau không tự hạn chế concurrency

Giả sử 100 requests dùng cùng token T1 đến khi cache miss:

```text
100 requests
  -> đều tính ra một HMAC key
  -> đều thấy cache miss
  -> 100 lần gọi AS cùng token
```

Hash deterministic chỉ làm chúng **cùng key**, không tự đồng bộ. Để tránh stampede, cân nhắc **single-flight/per-key load**:

```mermaid
flowchart TD
    R[100 requests cùng token T1] --> H[Same HMAC cache key]
    H --> S{Single-flight load}
    S -->|Một loader| A[1 AS introspection call]
    S -->|Các caller còn lại| W[Wait for shared result with deadlines]
    A --> V{Result valid?}
    V -- Yes --> C[Cache metadata theo TTL]
    V -- No / error --> E[Reject/fail-closed, không tạo active giả]
    C --> W
```

**Caffeine `Cache.get(key, mappingFunction)`** có thể thực hiện computation nguyên tử cho cùng key trong một cache local; điều này hữu ích nếu mapping function gọi AS rồi tạo value. Nhưng cần lưu ý:

- Loader blocking có thể giữ thread và khóa per key; đặt **HTTP timeout và max in-flight requests**.
- Các instance khác nhau **không chia sẻ single-flight** nếu cache local.
- Exception khi AS timeout phải **propagate**, không convert thành positive cache entry.
- Nếu implementation chọn `getIfPresent` rồi `put` rời rạc, các request concurrent có thể **cùng đi AS**.
- Một attacker có thể gửi **hàng loạt token khác nhau** để phá single-flight per key: vẫn cần **global bulkhead/rate limit**.

**Lưu ý an ninh:** Nếu một entry bị invalidate do revoke trong khi loader cũ vẫn đang chạy, loader có thể **ghi lại snapshot stale**. Cần **generation/tombstone check hoặc thời hạn TTL đủ bảo thủ** khi thiết kế invalidation mạnh.

## 23. Mẫu Java: Caffeine cache decorator cho OpaqueTokenIntrospector

Với **Spring Boot 3.x / Spring Security 6.x, Java 17, Caffeine 3.x**, có thể bọc một `OpaqueTokenIntrospector` chuẩn. Ví dụ dưới đây:

- Dùng **HMAC fingerprint** từ `OpaqueTokenCacheFingerprint` ở mục 14.
- Tách **trusted issuer, RS, policy version và HMAC key version** trong key.
- Gọi delegate khi miss bằng **Caffeine `Cache.get(key, mappingFunction)`**.
- Chỉ cache principal khi `iss`, `aud`, `exp` đạt **contract minh họa**.
- Cài **per-entry TTL** không vượt `exp` hoặc max TTL.
- Không cache ngoại lệ do token invalid, timeout hoặc AS outage.

Dependency Maven/Gradle phải được quản lý bằng BOM/phiên bản tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("com.github.ben-manes.caffeine:caffeine")
}
```

### Lớp caching introspector (mẫu rút gọn nhưng có contract rõ)

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class HashedKeyCachingIntrospector implements OpaqueTokenIntrospector {

  private record CacheKey(
      String hmacKeyVersion,
      String trustedIssuerRef,
      String resourceRef,
      String policyVersion,
      String fingerprint) {}

  private record Cached(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiresAt,
      long ttlNanos) {}

  private final OpaqueTokenIntrospector delegate;
  private final OpaqueTokenCacheFingerprint fingerprints;
  private final Clock clock;
  private final Cache<CacheKey, Cached> cache;
  private final Duration maxPositiveTtl;
  private final String trustedIssuerRef;
  private final String expectedIssuer;
  private final String resourceRef;
  private final String expectedAudience;
  private final String policyVersion;
  private final String hmacKeyVersion;

  public HashedKeyCachingIntrospector(
      OpaqueTokenIntrospector delegate,
      OpaqueTokenCacheFingerprint fingerprints,
      Clock clock,
      Duration maxPositiveTtl,
      String trustedIssuerRef,
      String expectedIssuer,
      String resourceRef,
      String expectedAudience,
      String policyVersion,
      String hmacKeyVersion) {

    if (maxPositiveTtl.isZero() || maxPositiveTtl.isNegative()
        || maxPositiveTtl.compareTo(Duration.ofMinutes(1)) > 0) {
      throw new IllegalArgumentException("Unsupported cache TTL policy");
    }
    this.delegate = delegate;
    this.fingerprints = fingerprints;
    this.clock = clock;
    this.maxPositiveTtl = maxPositiveTtl;
    this.trustedIssuerRef = trustedIssuerRef;
    this.expectedIssuer = expectedIssuer;
    this.resourceRef = resourceRef;
    this.expectedAudience = expectedAudience;
    this.policyVersion = policyVersion;
    this.hmacKeyVersion = hmacKeyVersion;

    this.cache = Caffeine.newBuilder()
        .maximumSize(100_000)
        .expireAfter(new Expiry<CacheKey, Cached>() {
          @Override
          public long expireAfterCreate(
              CacheKey key, Cached value, long currentTime) {
            return value.ttlNanos();
          }

          @Override
          public long expireAfterUpdate(
              CacheKey key, Cached value, long currentTime,
              long currentDuration) {
            // Bảo thủ: không kéo dài entry cũ do update.
            return Math.min(value.ttlNanos(), currentDuration);
          }

          @Override
          public long expireAfterRead(
              CacheKey key, Cached value, long currentTime,
              long currentDuration) {
            // KHÔNG reset TTL theo mỗi lần đọc.
            return currentDuration;
          }
        })
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String digest = fingerprints.fingerprint(
        trustedIssuerRef, resourceRef, policyVersion, rawToken);
    CacheKey key = new CacheKey(
        hmacKeyVersion, trustedIssuerRef,
        resourceRef, policyVersion, digest);

    // Cache.get thực hiện compute cho cùng key trong một local cache.
    Cached found = cache.get(key, unused -> loadAndValidate(rawToken));

    // Wall-clock guard bổ sung: không nhận principal sau exp
    // dù cache backend/Ticker có sai khác.
    if (!found.expiresAt().isAfter(clock.instant())) {
      cache.invalidate(key);
      throw new BadOpaqueTokenException("Token expiration policy failed");
    }
    return found.principal();
  }

  private Cached loadAndValidate(String rawToken) {
    // Delegate phải kiểm trạng thái RFC 7662 'active', và fail nếu inactive.
    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);

    Object issuer = principal.getAttribute("iss");
    Object audience = principal.getAttribute("aud");
    Object rawExp = principal.getAttribute("exp");

    if (!expectedIssuer.equals(issuer) ||
        !audienceMatches(audience, expectedAudience)) {
      throw new BadOpaqueTokenException("Issuer or audience policy failed");
    }

    Instant exp = expiration(rawExp);
    Instant now = clock.instant();
    if (exp == null || !exp.isAfter(now)) {
      throw new BadOpaqueTokenException("Token expired or exp missing");
    }

    // Cap bởi exp và max policy, không đặt TTL kiểu expireAfterAccess.
    Duration remaining = Duration.between(now, exp);
    Duration ttl = remaining.compareTo(maxPositiveTtl) < 0
        ? remaining : maxPositiveTtl;
    if (ttl.isZero() || ttl.isNegative()) {
      throw new BadOpaqueTokenException("Token TTL policy failed");
    }
    return new Cached(principal, exp, ttl.toNanos());
  }

  private static boolean audienceMatches(Object value, String expected) {
    return (value instanceof String s && expected.equals(s))
        || (value instanceof Collection<?> c && c.contains(expected));
  }

  private static Instant expiration(Object value) {
    if (value instanceof Instant instant) {
      return instant;
    }
    if (value instanceof Number seconds) {
      return Instant.ofEpochSecond(seconds.longValue());
    }
    return null;
  }
}
```

**Giá trị một phút ở constructor chỉ là guardrail của ví dụ**, không phải tiêu chuẩn OAuth. Production cần chọn max TTL theo **rủi ro, `exp` và revocation SLO**, thường nhỏ hơn nhiều.

### Không coi code này là production-ready đầy đủ

- Mẫu **yêu cầu `exp` bắt buộc** dù RFC 7662 cho phép thiếu. Đây là contract của RS minh họa.
- Trong `expiration(Number)`, phép `longValue()` chỉ dùng cho profile **NumericDate nguyên giây**; nếu AS trả fractional seconds, cần parser chính xác/validation và giới hạn range.
- Ví dụ không có logic **`nbf`, token type, client binding, user/service principal**, cần thêm theo contract.
- `principal` có thể chứa mutable/nested attributes hoặc sensitive metadata; production nên **minimize và immutable-copy** trước khi cache.
- **Caffeine local-only**: single-flight và invalidation không tự áp dụng cho pod khác.
- Không có **revocation event tombstone/generation**; TTL ngắn chỉ giới hạn cửa sổ stale bình thường.
- Nếu AS có **replication lag**, tính toán TTL phải xét **AS consistency**.
- Thao tác hủy khi HTTP call timeout và **bulkhead/global rate limit** phải làm ở HTTP client/operation layer.
- **PolicyVersion** phải được triển khai đồng bộ trong rollout; không được lấy từ request chưa tin.
- Đừng dùng lại class này cho DPoP/mTLS để **bỏ sender proof per request**.

Mẫu minh họa cache được **metadata đã xác minh**, không xác nhận quyền đọc `order 42`. Route/method/object authorization vẫn phải chạy.

## 24. Kết nối cache decorator với Spring Security đúng cách

Một Spring configuration có thể tạo **delegate chuẩn** trước, sau đó bọc:

```java
import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OpaqueCacheConfiguration {

  @Bean
  OpaqueTokenIntrospector cachingIntrospector(
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
          String uri,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
          String clientId,
      @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
          String clientSecret,
      OpaqueTokenCacheFingerprint fingerprints) {

    OpaqueTokenIntrospector delegate =
        new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

    return new HashedKeyCachingIntrospector(
        delegate, fingerprints, Clock.systemUTC(), Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "orders-token-policy-v3", "cache-key-v3");
  }
}
```

**`OpaqueTokenCacheFingerprint` phải được tạo thành bean riêng từ secret manager** với key không xuất hiện trong source. Code ví dụ ở đây giả định bean đó đã được cấp. Nếu lớp HMAC key/metadata cache chưa được kiểm thử, **không deploy chỉ vì bean compile**.

Để tránh nhầm nhiều security chains, có thể đăng ký rõ:

```java
@Bean
SecurityFilterChain apiChain(
    HttpSecurity http,
    OpaqueTokenIntrospector cachingIntrospector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque
              .introspector(cachingIntrospector)))
      .build();
}
```

Đây là **đoạn code chỉ thể hiện wiring**, cần imports `HttpSecurity`, `SecurityFilterChain` và dependency Spring phù hợp; production còn phải cấu hình **route matching, CSRF theo loại ứng dụng, stateless session và chain fallback**.

**Không tự tạo `RestTemplate` có timeout rồi giả định decorator sử dụng nó.** Delegate HTTP introspector phải có **connect/read/total timeout, TLS/Client authentication, max in-flight** đã được cấu hình và kiểm trong integration test.

## 25. Caffeine expire-after-write, expire-after-access hay custom Expiry?

| Cơ chế | Tính chất | Đánh giá cho positive introspection cache |
| --- | --- | --- |
| `expireAfterWrite(TTL)` | Entry hết hạn một khoảng sau khi ghi | Đơn giản nếu TTL cố định và luôn ≤ token remaining lifetime |
| `expireAfterAccess(TTL)` | Mỗi cache read có thể gia hạn TTL | **Nguy hiểm** nếu cho token sống lâu hơn `exp`/revoke budget |
| `Expiry` riêng per entry | TTL tính từ `exp` và policy | Phù hợp khi token còn thời hạn khác nhau |
| `refreshAfterWrite` | Có thể refresh khi đọc theo policy | Cần cực kỳ thận trọng với **stale entry khi refresh failure** |
| Không cache | Mỗi request introspect | Phù hợp endpoint cần revocation gần tức thời hoặc policy không cho cache |

Nếu dùng `expireAfterWrite(5s)` cho token chỉ còn `2s`, RS phải có **guard `exp`** ở mỗi hit; không được dựa vào cache TTL 5s một mình. **Per-entry Expiry** giúp giảm lỗi nhưng vẫn cần kiểm contract và time.

**Không dùng `expireAfterAccess` như “tăng hit ratio không có tác dụng phụ”**. Một token được truy cập liên tục có thể được cache mãi nếu không có hard deadline; điều đó phá revocation guarantee.

**Cache eviction** do `maximumSize`, memory pressure hoặc node restart chỉ làm mất entry (thường gây cache miss), **không được tạo cache hit giả**.

## 26. Key rotation: đổi HMAC key có tác động gì?

Giả sử RS dùng `K_cache_v3`, muốn đổi sang `K_cache_v4`:

```text
Same raw token T1:
  HMAC(K_v3, context || T1) = digest_A
  HMAC(K_v4, context || T1) = digest_B

digest_A != digest_B
```

Các entry cũ dưới v3 **không được tự tìm thấy khi RS tính v4**, nên sẽ thành **cache miss**, làm tăng tải AS trong rollout. Một chiến lược đơn giản và bảo thủ:

1. AS/RS dự trù **QPS introspection** có thể tăng khi cache cold.
2. Secret manager cấp v4 cho đúng RS, không log raw key.
3. Rolling rollout RS tính cache keys v4; **không fallback sang raw token hoặc v3 vô thời hạn**.
4. Invalidate/flush cache cũ hoặc để nó hết TTL ngắn rồi xóa theo lifecycle.
5. Kiểm tất cả pods dùng key/version và policy đúng.
6. Thu hồi v3 khỏi nơi không cần; audit bản sao có thể còn trên node/dump.

Có thể hỗ trợ **dual-read có giới hạn** trong một số kiến trúc, nhưng nó làm tăng độ phức tạp, rủi ro chấp nhận entry dưới policy/key cũ và chi phí bảo vệ hai keys. **Không tự coi dual-read là cần thiết**; với TTL nhỏ, cold cache rollout thường đơn giản và ít rủi ro hơn.

Nếu HMAC key **bị lộ**, đổi key chưa đủ nếu attacker cũng có quyền **đọc/sửa cached principal** hoặc **đọc raw token HTTP logs**. Phải điều tra theo phạm vi compromise và ngăn cache poisoning.

## 27. Invalidation bằng token ID và vấn đề không biết raw token

Một sự kiện revoke có thể được AS công bố:

```json
{
  "event_type": "access_token_revoked",
  "issuer_ref": "as-primary",
  "token_reference": "random-publication-safe-ref-17",
  "state_version": 81
}
```

**Đây là schema minh họa của hệ thống nội bộ, không phải payload chuẩn bắt buộc của RFC 7009/7662.**

Nếu cache key là `HMAC(K_RS, rawToken)`, AS **thường không có K_RS và không thể tính fingerprint trực tiếp** từ sự kiện chỉ chứa token reference. Những cách triển khai đúng cần một **mapping/index** được thiết kế:

- Khi introspection thành công, AS trả một **stable non-secret token identifier** theo contract; RS giữ **secondary index tokenRef → danh sách cache keys** trong phân vùng phù hợp.
- AS phát invalidate theo **grant/session/security epoch**; RS kiểm epoch trước khi dùng entry (cần nguồn epoch có thẩm quyền).
- AS gửi một **invalidation key được thống nhất an toàn** giữa AS/RS; phải đánh giá quyền disclosure và không đưa raw token lên message bus.
- Nếu không có event/index tin cậy, dùng **TTL ngắn** là giới hạn thực tế của stale acceptance.

**Không gửi raw bearer token lên Kafka/event bus/log chỉ để mọi RS tự tính HMAC cache key**. Khi cần invalidation, hãy thiết kế **opaque reference không thể dùng để truy cập API**, RBAC trên event stream và idempotent consumer.

### Race quan trọng: invalidate trước khi loader cũ ghi cache

```text
t0: RS bắt đầu introspect T1
t1: AS trả active:true nhưng response đang trên đường về
t2: AS revoke T1 và gửi invalidation
t3: RS xóa cache entry (nếu có)
t4: Response t0 đến, loader ghi active:true vào cache
```

Để đạt revoke SLO nghiêm ngặt, **delete đơn thuần không đủ**. Cân nhắc **monotonic state version/generation, tombstone tới hết token expiry, idempotent event ordering hoặc state check khi publish**, và đo end-to-end. Nếu không có giao thức này, cần **TTL ngắn/không cache** theo ngân sách đã phê duyệt.

## 28. Cache local và distributed cache: chọn theo threat model

| Lựa chọn | Ưu điểm | Rủi ro/cần kiểm |
| --- | --- | --- |
| **Caffeine local mỗi pod** | Latency thấp, không có network cache dependency | Invalidation/eviction không đồng bộ giữa pods |
| **Redis/shared cache** | Shared hit ratio, central invalidation | Network outage, cache write poisoning, ACL/TLS, raw value serialization |
| **Two-level L1/L2** | Giảm QPS tới L2/AS | Hai tầng TTL/invalidation, stale propagation phức tạp |
| **Không cache** | Đơn giản revocation semantics nhất | AS latency/load, availability dependency |

Với distributed cache:

- Chỉ cấp **read/write permissions** đúng workload/trust domain; tách namespaces.
- **TLS/authentication**, network segmentation, encryption at rest/backup nếu cần.
- Giới hạn **entry size, total memory, eviction, TTL** tại backend, không dựa chỉ vào app timer.
- Bảo vệ **cache value integrity**: bên có quyền ghi có thể giả principal/authority.
- Dùng **structured context key** và policy version để không trộn AS/tenant.
- **Không giả định cross-region replication đồng bộ** hoặc event invalidate luôn đúng thứ tự.
- Có chiến lược **fail closed** nếu distributed cache lỗi và AS không thể xác minh.

**Cache là một security decision store tạm thời**. Nếu attacker chiếm quyền ghi Redis và cấy `SCOPE_admin` vào value, HMAC cache key không ngăn kết quả giả. HMAC fingerprint bảo vệ **khả năng phục hồi raw token từ key**, không phải **MAC chữ ký lên value**.

## 29. Multi-issuer, multi-RS và principal collision

Ví dụ hai issuers cùng trả `sub="user-42"`:

```text
Issuer A, token TA:
  sub=user-42, aud=orders-api, scope=orders.read

Issuer B, token TB:
  sub=user-42, aud=billing-api, scope=billing.read
```

Nếu cache key chỉ là `"user-42"`, request token TB có thể nhận nhầm principal/authorities của TA. Đây là **cross-token/cross-resource identity mix-up**.

Đúng hơn:

```text
CacheKey(TA) = (
  trusted_issuer_A, orders-api, policy_v3, HMAC(K_A, TA)
)

CacheKey(TB) = (
  trusted_issuer_B, billing-api, policy_v2, HMAC(K_B, TB)
)
```

**Token key phải dựa trên raw token**, và **identity namespace** phải được giữ trong metadata khi dùng để kiểm ownership. `getName()` có thể chỉ là `sub` thuận tiện trong Spring, nhưng business database vẫn cần **issuer + tenant + subject** theo hợp đồng.

Không cho Client tự chọn `trusted_issuer_A` bằng cách khai một `iss` ở query khi đó lại quyết định cache partition/trust. **Routing phải có nguồn có thẩm quyền trước khi cache lookup**; nếu chưa xác định được, không được dùng một cache chung để “thử xem key nào hit”.

## 30. Error handling: cache miss không được biến thành `active:true`

Cache fingerprint có thể tính thành công ngay cả khi token hoàn toàn không hợp lệ:

```text
Raw token = "guessed_random_input"
HMAC(raw token) = valid-looking 256-bit digest
Cache miss = true
```

**Đây không phải bằng chứng authentication.** Chỉ khi AS xác nhận token active và RS kiểm metadata thì mới có cache value dương.

| Kết quả AS/RS | Cache action | HTTP/API interpretation |
| --- | --- | --- |
| `active:true`, đúng iss/aud/exp | Có thể cache TTL ngắn | Tiếp tục authorization |
| `active:false` | Không cache positive; negative cache tùy policy | Invalid token, thường 401 |
| Wrong audience/issuer | Không tạo principal hợp lệ | Invalid token/policy failure |
| Thiếu `orders.read` | Có thể có authenticated token nhưng route denied | Thường 403 |
| Sai object owner/tenant | Không phải lỗi cache key | Business authorization denied |
| AS timeout/read error | Không cache active/inactive | Verification unavailable; fail closed |
| AS HTTP 401/403 do RS caller secret | Không coi user token revoked | Dependency/config incident |
| Distributed cache bị lỗi | Thử AS nếu được, vẫn bounded deadline | Không bỏ qua xác minh |
| HMAC key không đọc được/không hợp lệ | Không fallback raw token key | Fail startup hoặc fail secure |
| Cache serialization/deserialize lỗi | Không tin dữ liệu hỏng | Invalidate và re-validate nếu có thể |

Một lỗi rất nguy hiểm:

```java
// SAI: chỉ cần có fingerprint là cho request qua.
// if (!cache.containsKey(fingerprint)) {
//   cache.put(fingerprint, ALLOW_ALL_PRINCIPAL);
// }
```

Khi AS outage, HTTP response có thể được thiết kế thành **503** thay vì `401 invalid_token` để Client không refresh/logout sai. Nhưng **Spring không tự bảo đảm mọi timeout được map 503**; cần exception classification, handler và integration tests theo version.

**Không catch tất cả exception trong mapping function rồi trả một principal “guest/admin”**. Exception phải làm cache load thất bại và protected API không được phép vào Controller.

## 31. Performance: tính HMAC nhanh, nhưng cache miss vẫn có giá

Chi phí tính HMAC-SHA-256 của một token thông thường rất nhỏ so với **network introspection**. Nhưng hash không miễn phí:

- Phải encode token/context và tính MAC cho **mỗi request**.
- Token quá dài gây CPU/memory overhead; giới hạn input length.
- Cache local có eviction và **hash key allocation/GC**.
- Cache miss gây TLS/network AS calls; đây thường là bottleneck.
- Phân vùng theo policy/region quá chi tiết làm giảm hit ratio.
- Rotate HMAC key làm cache cold tạm thời.
- Single-flight giúp cùng token; **không giảm tải từ hàng nghìn token khác nhau**.

Ví dụ tải giả định:

```text
Ingress = 1.000 requests / second
Cache hit ratio = 80%
Estimated introspection miss calls = 200 / second

Sau HMAC key rotation:
  hit ratio tạm giảm còn 10%
  estimated introspection calls = 900 / second
```

Đây là **phép tính minh họa** với request rate ổn định; không bao gồm retries, in-flight retries, cache prefetch hay token cardinality. AS phải đủ sức chịu **cold-cache spike**, hoặc RS cần rolling rollout/concurrency limits.

### Little's Law và AS call concurrency

Với cache miss rate `200/s` và trung bình AS response `100 ms`:

```text
Average introspection in-flight ≈ 200/s * 0.1s = 20 calls.
```

Nếu AS chậm lên `800 ms`, in-flight gần `160 calls` với cùng miss rate. Cần pool/bulkhead giới hạn và total deadlines; **không tăng cache TTL vượt revocation budget** chỉ để làm load giảm.

**Caffeine maximumSize** là hard bound tương đối theo eviction policy, không phải cam kết mọi object size bằng nhau. Đo **heap footprint của cached principals**, không chỉ số entry.

## 32. Kiểm thử HMAC: determinism, domain separation, key rotation

Ví dụ JUnit 5 kiểm `OpaqueTokenCacheFingerprint` ở mục 14:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.SecureRandom;
import org.junit.jupiter.api.Test;

class OpaqueTokenCacheFingerprintTest {

  private static byte[] randomKey() {
    byte[] key = new byte[32];
    new SecureRandom().nextBytes(key);
    return key;
  }

  @Test
  void sameTokenAndContextProduceSameFingerprint() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    String a = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");
    String b = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");

    assertEquals(a, b);
    assertFalse(a.contains("opaque-T1"));
  }

  @Test
  void differentTokenOrTrustContextDoesNotReuseKey() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    String a = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T1");
    String b = fp.fingerprint("as-a", "orders-api", "p3", "opaque-T2");
    String c = fp.fingerprint("as-b", "orders-api", "p3", "opaque-T1");
    String d = fp.fingerprint("as-a", "billing-api", "p3", "opaque-T1");
    String e = fp.fingerprint("as-a", "orders-api", "p4", "opaque-T1");

    assertNotEquals(a, b);
    assertNotEquals(a, c);
    assertNotEquals(a, d);
    assertNotEquals(a, e);
  }

  @Test
  void differentHmacKeyVersionChangesFingerprint() {
    var oldFp = new OpaqueTokenCacheFingerprint(randomKey());
    var newFp = new OpaqueTokenCacheFingerprint(randomKey());

    assertNotEquals(
        oldFp.fingerprint("as-a", "orders-api", "p3", "opaque-T1"),
        newFp.fingerprint("as-a", "orders-api", "p3", "opaque-T1"));
  }

  @Test
  void tokenValueIsCaseSensitive() {
    var fp = new OpaqueTokenCacheFingerprint(randomKey());

    assertNotEquals(
        fp.fingerprint("as-a", "orders-api", "p3", "Opaque_AbC"),
        fp.fingerprint("as-a", "orders-api", "p3", "Opaque_aBc"));
  }
}
```

**Test trên không chứng minh không có collision về mặt toán học**. Nó kiểm một số invariants cơ bản của implementation. Không log/print key hoặc raw production tokens trong test. Với unit test, dùng **key được tạo trong runtime test**, không nhập secret thật.

### Test hash injection rủi ro gì?

Một attacker có thể gửi chuỗi rất dài qua Authorization header. HMAC phải xử lý toàn bộ input trước khi tra cache, tạo CPU/memory load. Đặt **max HTTP header/token length** theo AS contract ở edge và container, test không vượt cap. **Không hạn chế bằng việc hash 12 ký tự đầu** vì dễ trộn tokens.

## 33. Unit test decorator: hit/miss, inactive và expiry

Test logic cache không cần AS thật trong tất cả trường hợp. Fake delegate có thể trả principal đã được định nghĩa:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class HashedKeyCachingIntrospectorTest {
  @Test
  void cacheHitAvoidsSecondIntrospection() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector delegate = token -> {
      calls.incrementAndGet();
      return new DefaultOAuth2AuthenticatedPrincipal(
          "orders-sub-7c2",
          Map.of(
              "iss", "https://auth.example.test",
              "aud", List.of("https://orders-api.example.test"),
              "exp", Instant.now().plusSeconds(60),
              "sub", "orders-sub-7c2",
              "scope", "orders.read"),
          List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
    };

    byte[] secret = new byte[32];
    new SecureRandom().nextBytes(secret);

    var cached = new HashedKeyCachingIntrospector(
        delegate,
        new OpaqueTokenCacheFingerprint(secret),
        Clock.systemUTC(),
        Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "policy-v3", "cache-key-v3");

    OAuth2AuthenticatedPrincipal p1 = cached.introspect("opaque-T1");
    OAuth2AuthenticatedPrincipal p2 = cached.introspect("opaque-T1");

    assertEquals("orders-sub-7c2", p1.getName());
    assertEquals(p1.getName(), p2.getName());
    assertEquals(1, calls.get());
  }

  @Test
  void inactiveExceptionMustNotBecomePositiveCacheEntry() {
    AtomicInteger calls = new AtomicInteger();
    OpaqueTokenIntrospector inactive = token -> {
      calls.incrementAndGet();
      throw new BadOpaqueTokenException("Inactive test token");
    };

    byte[] secret = new byte[32];
    new SecureRandom().nextBytes(secret);
    var cached = new HashedKeyCachingIntrospector(
        inactive, new OpaqueTokenCacheFingerprint(secret),
        Clock.systemUTC(), Duration.ofSeconds(2),
        "as-primary", "https://auth.example.test",
        "orders-api", "https://orders-api.example.test",
        "policy-v3", "cache-key-v3");

    assertThrows(BadOpaqueTokenException.class,
        () -> cached.introspect("opaque-inactive"));
    assertThrows(BadOpaqueTokenException.class,
        () -> cached.introspect("opaque-inactive"));
    assertEquals(2, calls.get());
  }
}
```

**Test ví dụ dùng fake delegate**, nên không chứng minh AS thực nhận Basic credentials/HTTPS hay HTTP `active:false` được Spring delegate xử lý đúng. Nó kiểm decorator **không cache exception thành principal**, và token hit trong TTL không gọi delegate lần hai.

Để kiểm TTL chính xác, nên inject **test Clock và Caffeine Ticker có thể điều khiển**, không dùng `Thread.sleep(2000)` trong unit test khiến CI chậm/không ổn định. Test vừa hết `exp` phải chắc chắn từ chối ngay cả khi cache entry còn tồn tại do clock/ticker khác nhau.

### Phải có thêm negative unit tests

- Sai `iss`/`aud`, thiếu `exp`, expired token.
- Hai raw tokens khác nhau và cùng `sub` không được chia cache.
- Cùng token nhưng policy version khác thì miss.
- HMAC key version khác thì miss/evict.
- Cache entry bị sửa metadata ngoài ý muốn không được dùng sai.
- Concurrent calls một key có số delegate invocations kiểm soát.
- Một AS outage không tạo entry `active:true`.

## 34. Integration test: qua Spring filter và stub AS thật

**Spring Security Test `opaqueToken()`** có thể tạo principal giả để kiểm route authorization, nhưng **không chứng minh introspection HTTP hoặc HMAC cache key**. Test end-to-end phải gửi HTTP Bearer thật qua filter chain tới **test AS**.

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP test client
    participant F as Spring Bearer filter
    participant H as HMAC cache decorator
    participant C as Caffeine
    participant A as Stub AS introspection
    participant Z as Orders authorization
    T->>F: GET /api/orders/42 + Bearer test-T1
    F->>H: introspect(test-T1)
    H->>C: GET HMAC(context,test-T1)
    C-->>H: Miss
    H->>A: POST /introspect + RS caller credential
    A-->>H: active=true, iss, aud, scope, sub, exp
    H->>C: Store bounded validated principal
    H-->>F: Principal and authorities
    F->>Z: Evaluate scope + object policy
    Z-->>T: Allow only if ownership permitted
    T->>F: Repeat same Bearer within TTL
    F->>H: introspect(test-T1)
    H->>C: GET same HMAC key
    C-->>H: Hit
    H-->>F: Trusted cached principal
```

Kiểm:

1. HTTP request `Authorization: Bearer test-T1` thật, không chỉ `opaqueToken()` post-processor.
2. AS stub nhận `POST` form `token=test-T1`; RS credential đúng test profile.
3. AS trả `active:true`, `iss`, `aud`, `scope`, `sub`, `exp` hợp lệ.
4. Hai request cùng token trong TTL tạo **một AS call** (nếu serial và cache local).
5. Token `test-T2` khác raw value nhưng cùng `sub` tạo AS call khác.
6. Sau TTL, request cần introspect lại; nếu `active:false` phải bị chặn.
7. AS timeout lúc cache đã expired → **fail closed**, không tái dùng stale value.
8. Wrong audience/issuer/expired token không được positive cache.
9. Logs/traces/Redis key inspection không có raw bearer/RS secret.
10. Source có nhiều `SecurityFilterChain` phải xác nhận **đúng bean caching introspector** được sử dụng.

Khi AS trả `exp` dùng trong test, nên tạo **timestamp tương lai tại runtime test**, tránh timestamp cố định hết hạn khi năm thay đổi. Nếu test cần mô phỏng revoked state, dùng stub trả `active:false` sau khi expire/invalidated cache.

**Đừng chạy test cố tình flood AS production**; dùng WireMock/mock HTTP server hoặc môi trường test AS được quản lý.

## 35. Ma trận kiểm thử: hash key, TTL, quyền và fault tolerance

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| H01 | Cùng token/context/secret version | Cùng HMAC fingerprint |
| H02 | Token khác, cùng subject | Hai fingerprints và hai cache entries khác |
| H03 | Cùng token, issuer context khác | Không reuse metadata giữa issuers |
| H04 | Cùng token, RS/audience khác | Không dùng cached metadata của API khác |
| H05 | Policy epoch thay đổi | Key mới miss, policy mới được áp dụng |
| H06 | HMAC key version thay đổi | Key mới miss, không fallback raw token |
| H07 | Token thay đổi case | Không normalize/trộn token strings |
| H08 | Raw token dài quá policy | Bị giới hạn trước khi gây CPU/memory DoS |
| H09 | Hash key xuất hiện trong cache diagnostics | Không có raw access token |
| H10 | AS trả `active:true` đúng issuer/aud/exp | Có thể cache dương với TTL được giới hạn |
| H11 | AS trả `active:false` | Không tạo positive principal |
| H12 | AS trả HTTP 200 thiếu `active` | Contract violation, fail closed |
| H13 | AS HTTP 401 do RS caller secret | Không cache như user token inactive |
| H14 | AS timeout/HTTP 5xx | Không cache false active; fail closed |
| H15 | Token hết `exp` trước max TTL | Reject/hết cache đúng token expiration |
| H16 | `exp` thiếu nhưng RS contract bắt buộc | Reject, không suy từ raw token |
| H17 | Positive entry hết TTL và AS outage | Không tái sử dụng stale `active:true` |
| H18 | Positive entry bị cache eviction sớm | Gọi AS lại, không tự allow |
| H19 | Concurrent cùng token trên một pod | Single-flight / bounded AS load |
| H20 | Concurrent nhiều token khác nhau | Global rate/bulkhead không bị vượt |
| H21 | HMAC secret chưa load khi startup | Không chạy với raw key/default yếu |
| H22 | HMAC secret 16 bytes hoặc bị cắt | Reject secret không đạt policy |
| H23 | Key rotation trong rolling deployment | Không chấp nhận entries sai version; AS chịu được cache cold |
| H24 | Token revoked, cache còn TTL | Staleness trong ngân sách đã phê duyệt |
| H25 | Revoke event đến trong lúc cache load | Không ghi lại entry cũ khi contract yêu cầu strict invalidation |
| H26 | Revoke event mất hoặc sai thứ tự | Reconciliation/tombstone/TTL bảo vệ SLO |
| H27 | Redis bị đổi value trái quyền | Phát hiện/quản trị qua ACL/integrity, không cấp quyền bừa |
| H28 | Redis unavailable và AS available | Revalidate online theo budget |
| H29 | Redis unavailable và AS unavailable | Fail closed |
| H30 | Wrong issuer/aud nhưng `active:true` | Reject, không cache positive |
| H31 | Token có `orders.read` nhưng object owner khác | 403/404 theo policy nghiệp vụ |
| H32 | Token DPoP-bound nhưng request không có proof | Deny dù cache hit |
| H33 | Token mTLS-bound nhưng sai certificate | Deny dù cache hit |
| H34 | Hai tenants cùng `sub` | Không trộn identity hoặc business data |
| H35 | Actuator/APM/logging bật | Không lộ raw token/HMAC key/cache value dư thừa |
| H36 | Test Spring Security `opaqueToken()` post-processor | Không tính là bằng chứng cache/introspection HTTP thực |

**Bộ kiểm thử tối thiểu phải có**: H01–H06, H10–H17, H23–H25, H28–H32. Các test còn lại tùy architecture nhưng rất hữu ích khi có distributed cache, DPoP/mTLS hoặc nhiều issuer.

**HMAC deterministic không thể thay kiểm thử quyền**: dù H01–H09 đều PASS, cache vẫn có thể nguy hiểm nếu H24 (revoke), H30 (wrong audience) hoặc H31 (object owner) FAIL.

## 36. Privacy và observability: đừng biến fingerprint thành định danh theo dõi toàn cục

Hash key giúp tránh raw Bearer token trong cache key, nhưng một digest **ổn định, lặp lại** có thể trở thành **tracking identifier**:

```text
08:00 RS A sees fingerprint X
08:10 RS A sees fingerprint X
=> cùng token đã xuất hiện tại RS A trong phạm vi key/version.
```

Nếu mọi RS dùng **cùng HMAC key và domain/context**, một bên có quyền đọc nhiều logs/caches có thể correlate hoạt động của cùng token. Vì vậy nên:

- Tách **cache key** khỏi **telemetry identifier**, dùng HMAC key/domain riêng.
- Giữ **RS/resource-specific namespace**; không tự xuất một global fingerprint lên SIEM nếu không có mục đích.
- Hạn chế **log fingerprint**; thường chỉ cần cache hit/miss tổng hợp.
- Đặt **TTL/retention** và IAM cho metadata có `sub`, `client_id`, `scope`, `aud`.
- Không dùng fingerprint raw làm **Prometheus/Micrometer label** (cardinality và linkability).
- Giới hạn **debug cache inspection/Actuator endpoints**, heap dump và distributed cache admin UI.
- Đánh giá khả năng correlation qua **IP, Client, timestamps và object IDs** dù token đã pseudonymize.

Ví dụ metrics không chứa credential:

| Metric ứng dụng (minh họa) | Mục đích |
| --- | --- |
| `introspection_cache_hit_total` | Số cache hits theo RS/trust partition |
| `introspection_cache_miss_total` | Cache misses và QPS đến AS |
| `introspection_cache_evictions_total` | Đo memory pressure |
| `introspection_positive_entries` | Số entry dương trong giới hạn |
| `introspection_validation_failed_total` | Lỗi active/issuer/aud/exp theo reason class |
| `introspection_as_timeout_total` | Dependency outage, không coi token inactive |
| `introspection_concurrent_load_total` | Single-flight/bulkhead pressure |
| `introspection_cache_key_version` | Nhận diện rollout version (metadata không nhạy cảm) |
| `revocation_commit_to_enforced_ms` | Đo độ trễ chặn token sau revoke |

Các tên trên **không phải Spring/Micrometer built-in bắt buộc**. Bảo đảm metric tags có cardinality thấp như **RS, trusted issuer alias, region, policy version, outcome category**, không đưa raw token/`sub`/email/HMAC key vào labels.

### Phân biệt cache key và audit identity

Một fingerprint theo token **không phải `sub`**, **không phải principal name** và không thể thay identity mapping theo issuer/tenant. Nếu dùng cache fingerprint làm owner ID của order, user có token mới sẽ bị coi là người khác; nếu dùng principal name làm token cache key, hai token khác scope bị trộn. **Tách dữ liệu bảo mật theo đúng mục đích**.

## 37. Case study: orders-api từ raw token key sang HMAC cache key

Một nền tảng giả định:

- **Spring Boot 3.x / Spring Security 6.x** chạy 6 pods, 2 regions.
- `orders-api` dùng opaque access token từ AS `https://auth.example.test`.
- Mỗi request gọi `/introspect` nếu cache miss; AS xác thực RS caller riêng.
- API `GET /api/orders/{id}` cần `orders.read`, đúng audience/issuer và ownership.
- Token sống tối đa 10 phút; revocation staleness budget của orders-api là **5 giây**.
- Positive TTL dự kiến **2 giây**, dùng **Caffeine local mỗi pod**.
- HMAC key có **256 bit entropy**, riêng production orders-api, version v3.

### Giai đoạn A — cache thô hiện tại

```java
// Legacy, cần thay:
Map<String, OAuth2AuthenticatedPrincipal> cacheByRawToken;
```

Vấn đề: debug dump và heap diagnostics có thể thấy **raw bearer credentials**.

### Giai đoạn B — key HMAC theo context

```text
CacheKey {
  trustedIssuer: as-primary,
  rs: orders-api,
  policy: orders-v3,
  hmacKeyVersion: v3,
  fingerprint: HMAC(K_orders_cache_v3, context || rawToken)
}

CacheValue {
  validatedPrincipal: minimal claims,
  exp: token expiration,
  ttl: <= 2s
}
```

Hệ thống thêm `OpaqueTokenIntrospector` decorator:

1. Cache key được dẫn xuất bằng HMAC, không đưa raw token vào cache API.
2. Miss gọi AS; `active:false` không tạo principal.
3. `active:true` chỉ được cache sau khi kiểm **issuer, audience, exp**.
4. Route kiểm authority `SCOPE_orders.read`.
5. Service so owner/tenant với **subject identity theo issuer**, không dựa chỉ vào scope.
6. Cache value không chứa raw token, email hoặc refresh token.
7. Timeout sau TTL → fail closed, không giữ stale positive.

### Giai đoạn C — test revoke và outage

```text
t0: AS trả active:true cho T1.
t1: RS cache T1 với TTL <=2s.
t2: AS revoke T1.
t3: Có thể còn cache hit trước TTL hết, theo budget đã duyệt.
t4: Cache hết TTL -> AS trả active:false -> RS reject.
t5: Nếu AS timeout thay vì phản hồi -> RS vẫn reject.
```

**Không gọi HMAC “cơ chế thu hồi token”**. Cơ chế thu hồi là **AS state + introspection/invalidation + TTL policy**; HMAC chỉ đổi cách RS đặt tên cache entry.

### Giai đoạn D — xoay HMAC key v3→v4

Deployment mới tính fingerprint khác, dẫn tới cache cold. Đội cần:

- Theo dõi `introspection_cache_miss_total` và AS p99/5xx.
- Giới hạn concurrent introspections, không retry storm.
- Xác nhận mọi pods dùng key v4 từ secret manager.
- Không fallback raw token key, không vô hạn dual-read v3.
- Không làm chậm revoke vượt 5 giây chỉ để giữ hit ratio.

### Bài học từ case study

Hệ thống **bảo vệ cache key tốt hơn** nhưng vẫn phải bảo vệ **cache value, quyền ghi cache, đường HTTP introspection, HMAC key và business authorization**. Giảm rủi ro lộ raw Bearer token **không thay thế security architecture**.

## 38. Những sai lầm thường gặp

1. **“Token hash là token mới có thể gửi trong Authorization header.”** Không: hash chỉ là cache lookup identifier.
2. **“Dùng SHA-256/HMAC nghĩa không thể bị lộ bất cứ metadata nào.”** Không: cache value và logs vẫn có thể lộ.
3. **“HMAC cho phép tự xác minh token mà không cần AS.”** Không: AS/introspection mới có token state.
4. **“Hash token là bằng chứng `active:true`.”** Không: mọi raw token ngẫu nhiên đều hash được.
5. **“Dùng `String.hashCode()` thay SHA-256 cho nhanh.”** Sai: non-cryptographic, collision rủi ro.
6. **“Cắt 10 ký tự đầu token là fingerprint bảo mật.”** Sai: leak prefix/collision.
7. **“Base64 của token đã là hash.”** Không: Base64 có thể giải mã.
8. **“Token không phân biệt hoa thường.”** Sai: giá trị Bearer token phải giữ nguyên.
9. **“Đặt salt ngẫu nhiên mỗi request sẽ vẫn cache hit.”** Không: key sẽ thay đổi.
10. **“Cần Argon2/password hashing cho mỗi token cache request.”** Không nếu token high entropy; dễ thành CPU DoS.
11. **“SHA-256 không khóa luôn chống brute force token yếu.”** Không: token entropy là yêu cầu riêng.
12. **“HMAC key có thể dùng chung JWT signing key.”** Không nên: key/domain separation.
13. **“Đổi HMAC key sẽ revoke access token.”** Không: chỉ thay cache key.
14. **“Một fingerprint dùng chung cho mọi issuer/resource tốt hơn vì hit ratio cao.”** Nguy hiểm: cross-resource/tenant confusion.
15. **“Client gửi `iss` thì dùng để chọn AS/cache partition.”** Không được tin input trước xác minh.
16. **“Cache theo `sub` tiết kiệm key hơn.”** Sai: token có khác scope/aud/expiry.
17. **“`active:false` là lỗi network nên cần retry để thành true.”** Không: đó là state response.
18. **“AS timeout thì cache `active:false` lâu để giảm QPS.”** Sai: tạo negative state không có bằng chứng.
19. **“AS timeout thì kéo dài `active:true` vô hạn.”** Sai: fail-open và phá revoke.
20. **“`expireAfterAccess` thích hợp cho mọi auth cache.”** Không: reset TTL theo hit có thể kéo dài chấp nhận token.
21. **“TTL cache 10s an toàn với token còn hạn 2s.”** Không nếu không enforce exp cứng.
22. **“Hash key làm các pod tự đồng bộ revoke events.”** Không: cần invalidation/consistency riêng.
23. **“Xóa entry là đủ để chống mọi revoke race.”** Không: loader cũ có thể ghi lại stale metadata.
24. **“Có hash key thì Redis write access không quan trọng.”** Sai: attacker có thể giả cache values/authorities.
25. **“Một cache hit tự cho phép gọi order bất kỳ.”** Không: route/object authorization chạy mỗi request.
26. **“DPoP/mTLS proof request trước có thể tái dùng khi cache hit.”** Sai: sender proof request-specific.
27. **“Log digest HMAC của mọi token lên metrics là vô hại.”** Không: linkability/cardinality.
28. **“Xoay HMAC key không ảnh hưởng AS load.”** Không: cache cold spike.
29. **“Caffeine `getIfPresent` rồi `put` tự single-flight.”** Không: concurrent misses có thể gọi AS nhiều lần.
30. **“Spring mặc định cache opaque introspection như đoạn Java này.”** Không được giả định; cache là thành phần ứng dụng tự thiết kế.
31. **“MockMvc `opaqueToken()` đã test HMAC cache đầy đủ.”** Không: helper có thể bypass introspector.
32. **“Dùng hash key làm principal name sẽ ổn định qua refresh.”** Không: access tokens mới có digest khác.

## 39. Checklist production và runbook khi cache gặp sự cố

### 39.1. Checklist trước khi phát hành

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Token được sinh với entropy đủ mạnh? | AS token-generation policy và test |
| Không dùng raw bearer token làm cache key? | Code review, cache dump synthetic |
| Fingerprint dùng cryptographic hash/HMAC? | Implementation/algorithm tests |
| Không dùng `String.hashCode()` hay truncated prefix? | Static review, negative tests |
| HMAC key đủ entropy và khác secrets khác? | Secret manager policy/key inventory |
| Key per environment/RS được tách? | IAM/secret references, domain tests |
| HMAC input deterministic, length-prefixed? | Test cùng input và context delimiters |
| Raw token không bị lowercase/trim? | Token case-sensitivity tests |
| Key có issuer/resource/policy partition? | Cross-issuer/cross-RS tests |
| Trust context không lấy từ Client chưa xác minh? | Routing/security review |
| Cached value đã qua `active:true` + contract? | AS/RS integration tests |
| Required `iss`/`aud`/`exp` được check? | Wrong/missing metadata negatives |
| Authorities không được tự nâng quyền? | Scope downgrade/elevation tests |
| Token type/user/service được phân biệt? | Refresh-token confusion tests |
| Positive TTL ≤ exp, revoke budget? | Expiry/Ticker tests và runtime measurement |
| Không dùng indefinite stale-if-error? | AS outage tests |
| Negative cache không gộp timeout? | AS inactive vs timeout tests |
| Caffeine có max size, loader timeout, single-flight? | Concurrency tests |
| Bulkhead/rate limits ngăn random-token flood? | Load/fault injection |
| Revoke event có auth/ordering/tombstone nếu cần? | End-to-end revoke race test |
| Multi-pod invalidation/TTL có SLO đo được? | Region-wide tests |
| Shared cache có RBAC/TLS/integrity? | Infrastructure penetration/config review |
| HMAC key rotation không tạo AS overload? | Canary/cold-cache load test |
| Cache values được tối thiểu hóa và bảo vệ? | Data mapping/privacy review |
| Không log raw token/key và không metric label theo token? | SIEM/APM/Actuator trace inspection |
| DPoP/mTLS proof vẫn kiểm mỗi request? | Sender-binding negative tests |
| Route/method/object authorization vẫn chạy? | Cross-user/tenant tests |
| Có timeout và fail-closed khi AS unavailable? | Stub AS fault injection |
| Spring dùng đúng custom introspector bean? | Filter-chain HTTP integration |
| Có owner và rollback policy không mở quyền? | Architecture/runbook sign-off |

**Không đánh dấu PASS bằng nhận định “đã bật cache”**. Mỗi control cần bằng chứng về **threat model, thực thi và test**.

### 39.2. Runbook nếu cache key hoặc metadata bị lộ

**Tình huống A — chỉ lộ fingerprints, không lộ raw tokens:**

1. Xác nhận phạm vi **cache partition, thời điểm, retention, quyền người đọc**.
2. Kiểm attacker có thể tương quan traffic hoặc đoán token yếu hay không.
3. Nếu HMAC key còn bí mật và token entropy mạnh, **digest không trực tiếp là bearer credential**; vẫn xử lý privacy/linkability và metadata disclosure.
4. Đóng bề mặt log/dump, giảm retention, cập nhật IAM.
5. Cân nhắc rotate HMAC key theo threat model; **không tuyên bố mọi access token đã revoke** chỉ vì xoay key.

**Tình huống B — lộ HMAC key và/hoặc cache values:**

1. Thu hồi quyền truy cập leak source, xác định attacker có **read hay write** cache.
2. Nếu có write access, coi khả năng **cache poisoning/forged authorities** là rủi ro cao; cô lập/flush cache theo phương án an toàn.
3. Rotate key qua secret manager, invalidate namespace cũ, canary cold cache.
4. Rà soát **AS introspection QPS, TLS/RS caller credentials, token-state integrity**.
5. Điều tra metadata `sub`/scope/aud/tenant bị lộ và nghĩa vụ privacy.
6. Nếu **raw bearer token** cũng bị lộ, xử lý **token/grant revocation** riêng theo policy AS; hash key rotation **không đủ**.

**Tình huống C — cache bị stale sau khi token đã revoke:**

1. Đo **AS revoke commit timestamp** và request cuối RS chấp nhận token.
2. Kiểm **positive TTL, AS replica lag, event invalidation, tombstone/loader race**.
3. Nếu stale vượt SLO, giảm TTL/tắt cache ở route nhạy cảm và khắc phục consistency.
4. Không tăng TTL chỉ để tránh read timeout; phân biệt **token state** với **AS availability**.
5. Thực hiện regression tests nhiều pods/regions sau khi sửa.

### 39.3. Vận hành khi cache bị xóa bất ngờ

Một chiến dịch deploy/rotation có thể làm đồng loạt cache cold. Đây là vấn đề availability, **không phải lý do bỏ qua token verification**:

```text
On cache cold:
  -> admission/rate-limit incoming requests
  -> bounded AS introspection calls
  -> timeout + circuit breaker nếu AS quá tải
  -> reject protected request khi verification không có
  -> không tạo principal từ cache key duy nhất
```

Theo dõi cache hit ratio, AS p99, 429/5xx, pool acquire timeout và số request verification unavailable. Rollout theo vùng/pod khi có thể để tránh một đỉnh QPS quá lớn.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và tổng kết

### 40.1. Câu hỏi lý thuyết

1. Vì sao **raw opaque access token** không nên là cache key được debug/log trực tiếp?
2. **RS introspection cache fingerprint** khác **AS token lookup digest** ở đâu?
3. Một HMAC cache key có dùng được trong `Authorization: Bearer` không?
4. Những điều kiện nào giúp SHA-256 không khóa đủ chống preimage thực tế?
5. HMAC-SHA-256 thêm lớp bảo vệ nào khi kẻ tấn công chỉ đọc cache keys?
6. HMAC có ngăn cache value chứa PII bị lộ không? Vì sao?
7. Vì sao không dùng `Base64Encode(token)`, `String.hashCode()` hoặc cắt 12 ký tự đầu token?
8. Salt ngẫu nhiên per request phá cache determinism như thế nào?
9. Vì sao không cần `Argon2` trên mỗi request nếu raw token đã có entropy cao?
10. Vì sao cần **domain separation** giữa RS cache và telemetry fingerprints?
11. Khi encode HMAC input, length-prefix giải quyết vấn đề gì?
12. Cùng raw token ở hai issuer có nên dùng cùng cache value không?
13. Vì sao opaque token không cho phép RS tin cậy lấy issuer từ token string?
14. Nếu Client gửi một header tự khai tenant/issuer, RS có được dùng nó làm trust context không?
15. Vì sao cache key theo `sub` có thể gây nâng quyền giữa hai access tokens?
16. Cache value cần giữ các fields nào để kiểm issuer, audience, scope, expiration?
17. Những fields nào cần bỏ khỏi cache value để giảm disclosure?
18. Với max TTL 5 giây nhưng token còn hạn 2 giây, TTL hợp lệ lớn nhất là bao nhiêu?
19. Nếu RFC 7662 không trả `exp`, RS có những lựa chọn cache/contract nào?
20. Vì sao `expireAfterAccess` có thể nguy hiểm với token revoked?
21. Read timeout khi cache expired có được coi là `active:false` không?
22. Vì sao HMAC key rotation làm tăng cache misses và AS load?
23. Nếu HMAC key bị lộ nhưng raw token không lộ, hacker có tự dùng key như Bearer token không?
24. Khi AS phát revoke event chứa token reference, RS cần gì để tìm HMAC cache key?
25. Vì sao invalidate một entry có thể **không đủ** nếu loader của lần introspection cũ vẫn đang chạy?
26. Vì sao Redis write access có thể gây cache poisoning dù key đã được HMAC?
27. Caffeine single-flight trong một pod có giải quyết stampede giữa nhiều pods không?
28. Vì sao cần global bulkhead khi attacker gửi rất nhiều token khác nhau?
29. Khi một cached principal có scope đúng, RS còn cần kiểm điều gì đối với order cụ thể?
30. DPoP/mTLS sender-binding cần kiểm gì tại request dù cache hit?
31. `opaqueToken()` trong Spring Security Test có chứng minh HTTP introspection và cache hit không?
32. Làm sao test token vừa hết `exp` mà không dùng `Thread.sleep()` dài?
33. Vì sao một fingerprint ổn định có thể tạo tracking privacy risk dù không đảo được token?
34. Nếu không dùng HMAC mà dùng SHA-256, nhóm thiết kế phải tài liệu hóa threat model gì?
35. Nếu một RS chuyển từ opaque introspection sang JWT local validation, vai trò của cache introspection thay đổi ra sao?

### 40.2. Bài tập thiết kế

Cho hệ thống giả định:

```text
Authorization Server: https://auth.example.test
Resource Servers: orders-api và billing-api
Opaque token TTL: tối đa 10 phút
Orders revocation staleness budget: tối đa 5 giây
Orders positive cache TTL mong muốn: 2 giây
Peak traffic: 1.000 requests/second
Cache hit ratio trước rotation: 80%
Deployment: 2 vùng, 6 pods, Spring Boot 3.x
```

Hãy nộp:

1. Sơ đồ từ **HTTP Bearer token → HMAC fingerprint → cache → AS introspection → authorization**.
2. Một **cache key schema** chứa issuer/resource/tenant trust partition, policy version và key version nhưng không có raw token.
3. Bảng lựa chọn **SHA-256 vs HMAC** theo entropy/threat model và khả năng quản trị khóa.
4. Java implementation của fingerprint deterministic với **domain separation và length-prefix**.
5. Spring **`OpaqueTokenIntrospector` decorator** chỉ cache metadata active/validated và cap TTL bằng `exp` + revoke budget.
6. Test **same token hit, different token miss, cross-issuer isolation, key rotation, expired token, wrong audience**.
7. Cách ngăn **stampede** với một token và **flood** từ nhiều token ngẫu nhiên.
8. Invalidation protocol cho revoke events và cách chống **revoke-vs-load race**.
9. Bảng AS QPS trước/sau cold-cache rollout, kèm bounded retry/circuit breaker.
10. Kế hoạch bảo vệ **HMAC key, cache values, Redis ACL, logs, APM và privacy metadata**.
11. Integration test dùng Bearer HTTP request và test AS, **không chỉ mock principal**.
12. Đánh giá lựa chọn **local Caffeine, distributed Redis hoặc không cache** theo nhu cầu revoke.

**Tiêu chí đạt:** Không có raw token trong cache keys/logs; một token **chưa được AS xác minh** không thể tạo authenticated principal chỉ vì đã hash; mỗi entry bị ràng buộc bởi **trusted issuer/resource/metadata policy, `exp` và ngân sách thu hồi**; HMAC/key rotation không gây nhầm quyền; lỗi AS/cache **fail closed**; và mỗi request tiếp tục kiểm **scope, audience, sender-binding và quyền trên đối tượng**.

**Ghi nhớ:** **Cache theo token hash** nghĩa Resource Server dùng **digest/HMAC dẫn xuất từ opaque access token** làm **khóa tra metadata introspection đã xác minh**, thay vì lưu **raw bearer credential** vào key. Với token đủ entropy, SHA-256 có thể chống phục hồi raw token thực tế; **HMAC-SHA-256 với key riêng và domain/trust-context separation** bổ sung bảo vệ trước offline guessing/correlation không được phép. **Hash không xác thực token, không tự revoke token và không bảo vệ cache value khỏi bị giả**. Cache phải theo **từng token và issuer/resource/policy**, không theo `sub`, TTL dương **không vượt `exp` hoặc revocation budget**, cache miss/AS timeout **không được fail open**, và mọi invalidation/multi-node race phải có kiểm soát. **Scope, tenant/object authorization, DPoP/mTLS sender proof và privacy** vẫn phải được thực thi ở đúng tầng. **Mục đích của hash cache key là giảm bề mặt lộ credential trong khi vẫn giữ nguyên ranh giới xác thực của OAuth 2.0.**
