# Lưu token dạng plaintext: vì sao nguy hiểm và cách thiết kế lưu trữ opaque access token an toàn

**Chương:** Anti-pattern token  
**Bài học:** Lưu token dạng plaintext  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Opaque access token thường là một chuỗi ngẫu nhiên, không chứa claims có thể đọc trực tiếp. Nhưng **opaque không có nghĩa là đã được mã hóa, vô hại hoặc không phải secret**. Với Bearer token, bất kỳ ai sở hữu chuỗi token hợp lệ đều có thể sử dụng nó trong phạm vi quyền được cấp, cho tới khi token hết hạn hoặc bị thu hồi. Vì vậy, lưu nguyên giá trị token ở dạng plaintext trong database, Redis, file, browser storage, log, backup hoặc message queue là một anti-pattern có thể biến một sự cố đọc dữ liệu thành sự cố chiếm quyền truy cập.

**Plaintext token storage** là việc lưu hoặc truyền token ở dạng có thể khôi phục trực tiếp từ nơi lưu trữ mà không cần một secret riêng để giải mã. Ví dụ: cột **access_token** trong database, Redis value, JSON config, file **.env**, log line, support ticket hoặc browser **localStorage** chứa nguyên chuỗi Bearer token. Mã hóa ổ đĩa hoặc TLS có thể bảo vệ một số ranh giới, nhưng không tự làm cho token trong ứng dụng/log/database query trở thành vô hại.

Bài học thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, tập trung cơ chế opaque access token trong OAuth 2.0, cách Resource Server (RS) xác minh hiệu lực qua introspection và quản lý scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi. Bài viết phân biệt rõ **lưu token để Authorization Server (AS) xác minh** với **lưu token phía client để sử dụng lại** và **cache metadata introspection ở RS**. Mỗi trường hợp có mục tiêu và biện pháp khác nhau.

> **Nguyên tắc:** Nếu hệ thống chỉ cần biết token có hợp lệ hay không, hãy lưu một verifier không thể đảo ngược (ví dụ keyed HMAC digest) thay vì raw token. Nếu một integration thực sự phải lấy lại token để gọi dịch vụ bên ngoài, hãy dùng secret vault/envelope encryption, kiểm soát truy cập và vòng đời chặt chẽ. Không lưu token nguyên văn vào logs, metrics, URL hoặc artifacts.

**Bối cảnh minh họa:** AS tại auth.example.test phát hành opaque tokens cho Orders, Billing và Reports. Các token, client, schema, secret references, endpoint, TTL và code là ví dụ tổng hợp, không phải cấu hình mặc định. SPECIAL_NOTE của bài này rỗng; không có ràng buộc bổ sung.

## Mục tiêu học tập

1. Giải thích tại sao opaque access token vẫn là bearer credential dù không thể decode thành claims.
2. Nhận diện plaintext token storage trong database, Redis, browser/mobile, env/config, logs, backups, queues và telemetry.
3. Phân biệt plaintext, mã hóa at rest, TLS in transit, hashing và keyed HMAC.
4. Thiết kế token verifier storage phía AS mà không cần lưu raw access token.
5. Biết khi nào cần lưu token có thể giải mã và dùng KMS/secret manager/envelope encryption.
6. Tránh dùng password hashing chậm cho token entropy cao mà không có lý do; chọn HMAC/digest phù hợp threat model.
7. Thiết kế key versioning/rotation, token lookup và revocation mà không làm token cũ sống lại.
8. Bảo vệ token ở browser, BFF, native mobile, server-to-server và Redis cache.
9. Phân biệt introspection metadata cache với raw token cache ở RS.
10. Di trú khỏi plaintext storage, xử lý incident và kiểm chứng bằng tests.

---

## 1. Plaintext token storage là gì?

Một opaque token thường trông giống một chuỗi ngẫu nhiên, không mang ý nghĩa:

```text
ot_v1.q2R4mX7pL9...<SYNTHETIC_RANDOM_VALUE>
```

Chuỗi này không nhất thiết chứa **sub**, **scope** hay **exp** để người dùng đọc. Nhưng nếu AS chấp nhận nó như Bearer token, nó là **credential**. Người lấy được token có thể trình nó tới RS; RS có thể introspect và cấp quyền theo trạng thái, audience, scope, expiry và các policy khác.

### 1.1. Ví dụ plaintext storage

```sql
CREATE TABLE oauth_access_tokens (
    id BIGINT PRIMARY KEY,
    access_token TEXT NOT NULL,
    subject_id VARCHAR(128),
    scope TEXT,
    expires_at TIMESTAMP
);
```

Cột **access_token** cho phép người có quyền SELECT hoặc bản backup chứa dữ liệu này lấy trực tiếp bearer credential. Nếu DB export bị gửi vào ticket, analyst copy bảng vào laptop hoặc SQL debug log in parameter, token có thể bị replay.

### 1.2. Các ví dụ khác

```json
{
  "access_token": "SYNTHETIC_OPAQUE_BEARER_TOKEN",
  "token_type": "Bearer",
  "expires_in": 3600
}
```

```text
REDIS key: oauth:token:SYNTHETIC_TOKEN
REDIS value: {"access_token":"SYNTHETIC_TOKEN","active":true}

application.log:
Authorization: Bearer SYNTHETIC_TOKEN

.env:
OAUTH_ACCESS_TOKEN=SYNTHETIC_TOKEN
```

Tất cả ví dụ đều cố ý dùng marker synthetic. Trong production, không ghi raw token vào Redis key/value log, application log, config file hay environment dump.

### 1.3. Plaintext không chỉ là “không mã hóa ổ đĩa”

Phân biệt các lớp:

- **Plaintext trong ứng dụng:** process có thể đọc nguyên token trong memory/string.
- **Plaintext trong database row:** người có quyền đọc row nhận được token nguyên văn.
- **Encrypted at rest:** storage layer hoặc application mã hóa dữ liệu khi lưu; ai có quyền giải mã vẫn có thể lấy token.
- **TLS in transit:** bảo vệ bytes trên đường truyền giữa hai peer; không bảo vệ log/debug ở hai đầu.
- **Hash/HMAC verifier:** lưu giá trị kiểm tra không thể dùng trực tiếp như Bearer token và không thể khôi phục token từ digest trong thực tế.
- **Secret vault:** lưu secret để authorized workload lấy lại khi cần; cần kiểm soát ai có thể retrieve/decrypt.

Mã hóa database/volume là một lớp phòng vệ quan trọng, nhưng không thay thế data minimization. Nếu ứng dụng và DBA role đều có thể query raw token, sự cố compromise những quyền đó vẫn làm lộ credential.

## 2. Vì sao lưu raw opaque token nguy hiểm?

### 2.1. Bearer semantics

Bearer token có nghĩa người sở hữu có thể dùng token. Không cần chứng minh họ là user ban đầu nếu token profile không ràng buộc sender. Một raw token bị sao chép có thể được replay tới resource server trong phạm vi:
- issuer/token state còn active;
- audience phù hợp;
- scope đủ;
- token chưa hết hạn;
- sender constraints (nếu có) được thỏa mãn;
- các policy bổ sung cho phép.

Vì thế, “không đọc được nội dung token” không làm giảm giá trị credential.

### 2.2. Một lần đọc database có thể thành một lần chiếm quyền API

Giả sử database export chứa 50.000 raw access tokens. Một actor lấy được file có thể thử dùng các token cho đến khi:
- token hết hạn;
- AS/RS nhận revoke;
- token binding ngăn replay;
- hoặc quyền của token không đủ cho hành động họ muốn.

Tổn thất phụ thuộc scope/audience/subject và TTL, không chỉ số lượng token. Nếu token có payments:approve hoặc admin:write, blast radius lớn hơn token chỉ đọc public catalog.

### 2.3. Bản sao thường nhiều hơn nguồn chính

Raw token có thể lan tới:
- read replicas;
- automated snapshots;
- point-in-time recovery logs;
- CSV/SQL exports;
- local developer database;
- CI test reports;
- support tickets;
- APM/trace captures;
- message queues/dead-letter queues;
- analytics data lake;
- backups của laptop hoặc container volumes.

Xóa một row không xóa mọi bản sao. Data lifecycle phải tính cả retention, replication, backup expiration và quyền truy cập.

### 2.4. Token có thể sống lâu hơn nơi bị lộ

Một file backup có thể được giữ nhiều tháng, trong khi token có TTL vài phút/giờ. Nhưng nếu refresh token, long-lived token hoặc client credential bị lưu plaintext, file cũ có thể còn giá trị lâu. Không dùng “backup cũ rồi” làm lý do bỏ qua exposure assessment.

### 2.5. Token spraying và correlation

Nếu token bị log hoặc analytics thu thập, actor có thể correlate cùng token qua services, environments và thời gian. Dùng SHA-256/HMAC fingerprint làm log field cũng tạo stable identifier và có thể làm lộ correlation/privacy. Mặc định dùng request ID độc lập, không dùng token-derived identifier trong general logs/metrics.

## 3. Những nơi thường vô tình lưu token dạng plaintext

| Bề mặt | Anti-pattern | Hệ quả |
| --- | --- | --- |
| AS database | Cột access_token raw | DB read/backup leak |
| AS audit table | Ghi raw token vào history | Exposure tồn tại lâu |
| Redis | Key hoặc value chứa raw token | MONITOR/dump/backup leak |
| RS cache | Cache raw token để debug | Tăng blast radius |
| Browser | localStorage/sessionStorage token | JavaScript/XSS đọc được |
| Cookie | Token cookie không có flags phù hợp | Script/network exposure |
| Mobile | SharedPreferences/plain file | Backup/rooted device exposure |
| Server config | .env, YAML, source code | Repo/config dump leak |
| Environment | Token trong process environment | Debug/process inspection leak |
| Logs | Authorization header/body | SIEM/APM/support exposure |
| URL | Query/path parameter | Browser/proxy/referrer/access log exposure |
| Message queue | Raw token trong event payload | Consumer/DLQ/retention leak |
| Trace/metrics | Token/claims trong attributes/labels | Telemetry backend exposure |
| Crash dump | Memory snapshot có token | Forensic artifact leak |
| CI artifacts | Test output/HTTP journal | Broad developer access |
| Backup/export | Snapshot/CSV | Retention và replica copies |
| Analytics | Token column hoặc stable hash | Long-term correlation |

### 3.1. Log redaction không đủ nếu source vẫn lưu raw token

Redaction có thể chặn một số output, nhưng logger mới, debug interceptor hoặc vendor agent có thể bypass. Hạn chế dữ liệu ngay từ nguồn: không đưa token vào message, exception, metric label hay request URL.

### 3.2. Redis key cũng là dữ liệu nhạy cảm

```text
# Anti-pattern
SET "oauth:access-token:<RAW_TOKEN>" "<RAW_TOKEN>"

# Better direction
SET "oauth:verifier:v3:<HMAC_DIGEST>" "<MINIMAL_VERIFIED_METADATA>"
```

HMAC digest không phải token có thể replay trực tiếp, nhưng vẫn là stable pseudonymous identifier; giới hạn quyền truy cập và không log digest.

## 4. Phân biệt các loại lưu trữ và cơ chế bảo vệ

| Cơ chế | Có khôi phục raw token? | Dùng khi nào? | Giới hạn |
| --- | --- | --- | --- |
| Plaintext | Có, trực tiếp | Tránh cho token production | Ai đọc được là có credential |
| Reversible encryption | Có, nếu có key | Workload buộc phải retrieve token | Key access/compromise vẫn làm lộ |
| Database/volume encryption | Có, qua ứng dụng/DB | Defense in depth | Không bảo vệ khỏi app/DB role đã được phép đọc |
| One-way digest | Không thực tế | AS chỉ cần verify lookup | Cần entropy cao và lookup design |
| Keyed HMAC digest | Không thực tế nếu key an toàn | AS token verifier/index | Bảo vệ HMAC key và versioning |
| Secret manager/vault | Có qua authorized retrieval | Client/workload cần dùng secret | IAM, audit, availability, rotation |
| Browser HttpOnly cookie | Browser gửi tự động; JS không đọc value | BFF/session architecture | Không chống CSRF/XSS request abuse tự động |
| Native Keychain/Keystore | App được cấp quyền có thể retrieve | Native mobile token storage | Device compromise/root/jailbreak vẫn là risk |

### 4.1. Hash khác mã hóa

Hash/digest một chiều dùng để kiểm tra giá trị đầu vào có khớp hay không; không có decrypt operation. Encryption hai chiều dùng key để khôi phục plaintext. Không gọi ciphertext là “hashed token” hoặc ngược lại.

### 4.2. Vì sao không dùng password KDF mặc định cho opaque token?

Password thường có entropy thấp và do người dùng chọn; password hashing chậm (Argon2id, scrypt, bcrypt) làm tăng chi phí brute force. Opaque token được tạo từ CSPRNG với entropy cao nên offline guessing đã không thực tế nếu token generator tốt. AS thường có thể dùng **keyed HMAC-SHA-256 hoặc cryptographic digest** làm verifier/index, miễn token có đủ entropy và HMAC key được bảo vệ. Dùng KDF chậm cho hàng triệu introspection lookups có thể tạo CPU bottleneck/DoS mà không tăng nhiều security. Quyết định phải theo threat model và implementation.

### 4.3. HMAC có phải mã hóa không?

Không. HMAC tạo message authentication code từ input và secret key. Không thể dùng HMAC output để khôi phục token. Kẻ chỉ có database dump nhưng không có HMAC key khó kiểm tra candidate/token offline theo cùng cách như plain unsalted digest, đặc biệt khi token high-entropy. Tuy nhiên, HMAC digest vẫn có thể là stable reference và phải được bảo vệ.

### 4.4. Encryption at rest vẫn cần

Dù lưu verifier thay raw token, database/backup vẫn chứa subject IDs, grants, scopes, expiry, token status và HMAC digests. Mã hóa storage, access control, audit và retention vẫn quan trọng. Hash/HMAC không thay thế bảo vệ dữ liệu metadata.

## 5. Chọn mô hình lưu trữ theo vai trò

| Vai trò | Dữ liệu cần | Thiết kế ưu tiên |
| --- | --- | --- |
| Authorization Server | Xác định token có active/revoked không | Lưu keyed verifier + minimal token metadata |
| Resource Server | Quyết định token có được chấp nhận không | Gọi introspection, cache minimal metadata theo TTL |
| Browser SPA | Duy trì phiên đăng nhập | Ưu tiên BFF + HttpOnly Secure cookie/session |
| Native mobile | Gọi API/refresh | OS secure storage + short-lived access token |
| Backend integration | Gọi downstream API | Workload identity/secret manager, encrypted retrieval nếu cần |
| Developer/CI | Kiểm thử flow | Synthetic tokens và isolated test secret store |
| Audit/analytics | Điều tra hành vi | Event metadata, không raw token/fingerprint |

### 5.1. Authorization Server: thường không cần lưu raw access token

AS phát token cho client một lần. Khi RS gửi token tới introspection, AS tính verifier từ token nhận được, lookup record và trả metadata. AS không cần lấy lại raw token để xác minh. Vì vậy, lưu raw token trong DB chỉ để WHERE access_token = ? là không cần thiết nếu có thể dùng HMAC digest.

### 5.2. Resource Server: thường không cần lưu raw token lâu

RS cần introspection result: active, issuer, audience, expiry, scopes, subject/client identity và cnf nếu token bound. Cache metadata đó theo policy, không lưu raw token trong principal, session, Redis hoặc log. Nếu cache key cần token-specific lookup, dùng HMAC key theo namespace; vẫn không xuất digest ra observability.

### 5.3. Client: có trường hợp phải giữ token để sử dụng

Client cần gửi token trong Authorization: Bearer cho resource server. Token có thể tồn tại tạm trong memory hoặc secure storage. Mục tiêu là **giảm thời gian, bản sao và quyền truy cập**, không thể tuyên bố client không bao giờ giữ token. Browser/native/backend cần pattern phù hợp.

## 6. Token generation: entropy cao từ CSPRNG

Một token verifier chỉ hữu ích nếu raw token khó đoán. Token nên được tạo bằng cryptographically secure random generator, không dùng timestamp, user ID, UUID không được cấu hình an toàn, Math.random() hay sequential database ID làm credential.

### 6.1. Ví dụ Java 17 tạo opaque token

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int TOKEN_BYTES = 32; // 256 bits

    private OpaqueTokenGenerator() {}

    public static String generate() {
        byte[] bytes = new byte[TOKEN_BYTES];
        RANDOM.nextBytes(bytes);

        String randomPart = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);

        // Prefix/version là metadata định tuyến, không phải secret.
        return "ot_v1." + randomPart;
    }
}
```

32 random bytes tương đương 256 bits entropy trước encoding. Đây là ví dụ thiết kế, không phải độ dài bắt buộc của OAuth. Prefix có thể giúp chọn verifier-key version hoặc token family; không được chứa PII, scope, role hoặc thông tin có thể tin cậy mà chưa xác minh.

### 6.2. Không dùng giá trị dễ đoán

```java
// SAI: không dùng cho credential.
String token = userId + "-" + System.currentTimeMillis();

// SAI: PRNG không dành cho secret.
String token = Long.toHexString(new java.util.Random().nextLong());

// SAI: ID tuần tự không có entropy bí mật.
String token = "access-" + databaseSequence.nextValue();
```

Một chuỗi dài không đồng nghĩa entropy cao. Entropy đến từ random source, không phải số lượng ký tự trang trí.

### 6.3. Token không cần encode claims

Opaque token nên là reference ngẫu nhiên. Đừng encode JSON claims rồi Base64 để “trông opaque”; Base64 không phải encryption. Nếu cần self-contained claims, đó là một token format khác với threat model khác. Với opaque token, AS giữ metadata authoritative và RS lấy qua introspection.

## 7. Lưu token verifier bằng keyed HMAC

Mô hình phổ biến:

```mermaid
flowchart TD
    A["CSPRNG creates raw opaque token T"] --> B["Return T once to OAuth client"]
    A --> C["AS computes HMAC(key_version, T)"]
    C --> D["Store verifier + minimal metadata"]
    E["RS sends T to introspection"] --> F["AS selects verifier key version"]
    F --> G["Compute HMAC over received T"]
    G --> H["Indexed lookup of verifier"]
    H --> I["Check status, expiry, audience, scope"]
    I --> J["Return active + allowed metadata"]
```

### 7.1. Database schema minh họa

```sql
CREATE TABLE oauth_token_verifiers (
    token_id UUID PRIMARY KEY,
    key_version VARCHAR(32) NOT NULL,
    token_verifier BYTEA NOT NULL,
    issuer_id VARCHAR(128) NOT NULL,
    client_id VARCHAR(128) NOT NULL,
    subject_id VARCHAR(128),
    audience JSONB NOT NULL,
    scope TEXT,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    grant_id UUID,
    status VARCHAR(24) NOT NULL
);

CREATE UNIQUE INDEX ux_token_verifier
    ON oauth_token_verifiers(key_version, token_verifier);
```

Không có cột raw access_token. token_verifier là HMAC digest; key_version chọn HMAC key. Metadata như subject/scope/audience cũng phải được bảo vệ và chỉ truy cập theo policy.

### 7.2. Java HMAC-SHA-256 verifier

```java
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;

public final class TokenVerifier {
    private static final String ALGORITHM = "HmacSHA256";

    private TokenVerifier() {}

    public static byte[] digest(
            String rawToken,
            SecretKey hmacKey) {

        // This example token format is ASCII Base64URL plus a version prefix.
        // Reject invalid characters; US_ASCII must not silently replace them.
        // The 4096-character bound is illustrative; align it with the AS contract.
        if (rawToken == null || rawToken.length() > 4096 ||
                !rawToken.matches("[A-Za-z0-9._~-]+")) {
            throw new IllegalArgumentException("invalid_token_format");
        }

        try {
            Mac mac = Mac.getInstance(ALGORITHM);
            mac.init(hmacKey);

            return mac.doFinal(
                rawToken.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception ex) {
            // Không log rawToken hoặc secret key.
            throw new IllegalStateException(
                "token_verifier_unavailable");
        }
    }
}
```

Token generator ở ví dụ tạo Base64URL ASCII nên US-ASCII là encoding nhất quán. Nếu token format khác, định nghĩa canonical encoding và reject malformed characters trước HMAC; không âm thầm normalize/case-fold token.

### 7.3. HMAC key phải nằm ngoài database

- Đặt key trong KMS/HSM/secret manager phù hợp.
- Chỉ AS service identity được dùng HMAC operation hoặc retrieve key.
- Không hardcode key trong source, Docker image, Helm values hoặc shared .env.
- Không dùng cùng key cho token verifier, encryption và log pseudonymization nếu không có key separation design.
- Audit việc access/rotate/disable key.
- Có key version và kế hoạch overlap/migration.

### 7.4. Lookup theo key version

Nếu token format có prefix ot_v1., AS có thể chọn key version từ prefix đã được kiểm cú pháp, rồi HMAC toàn bộ raw token. Prefix không phải bằng chứng token active. AS vẫn phải lookup record và kiểm trạng thái.

Nếu version không được mã hóa trong token, AS có thể thử một tập key version đang active, nhưng điều đó tăng lookup cost. Không thử vô hạn mọi key lịch sử; đặt bounded active key set và migration plan.

### 7.5. Constant-time comparison và database lookup

Khi lấy một digest record rồi so sánh trong process, dùng constant-time equality primitive thích hợp cho byte arrays, không dùng Arrays.equals nếu threat model yêu cầu chống timing observation. Với indexed DB lookup, query equality thường được thực hiện bởi database engine; network/query timing vẫn có thể tồn tại, nhưng token entropy cao và caller rate limits là lớp quan trọng. Không tự viết crypto compare.

### 7.6. Token entropy và digest

Với 256-bit random token, offline brute force không thực tế. HMAC bổ sung secret key để database dump đơn lẻ không đủ xác minh candidate một cách dễ dàng. Không dùng MD5/SHA-1 hoặc custom concatenation SHA256(secret + token) thay HMAC; dùng primitive chuẩn và key separation.

### 7.7. HMAC rotation

Khi đổi HMAC key:
1. Tạo key version mới trong KMS.
2. Issuer bắt đầu phát token mới với version mới.
3. AS giữ key cũ trong thời gian các token cũ còn cần xác minh.
4. Khi introspection nhận token cũ, chọn đúng key version và lookup.
5. Khi hết lifetime/refresh/revoke của token cũ, migrate hoặc retire version cũ theo policy.
6. Verify không thể tạo verifier mới từ raw token nếu raw token không còn được lưu.
7. Nếu key cũ compromise, cần revoke/expire token thuộc version đó hoặc dùng migration/reissue strategy.

**Không thể re-HMAC toàn bộ database từ digest cũ** vì HMAC digest không thể đảo ngược về raw token. Đây là tradeoff của one-way verifier storage: key rotation phải tính từ lúc thiết kế, không thể giả định có thể chuyển digest offline tùy ý.

## 8. Khi nào cần lưu token có thể khôi phục?

Một số ứng dụng phải gửi lại token tới downstream API sau khi service restart hoặc job được resume. Trong trường hợp đó, one-way HMAC verifier không đủ vì hệ thống không thể khôi phục token từ digest. **Không nên ép một mô hình one-way vào use case cần retrieval**; thay vào đó, lưu token trong secret vault hoặc encrypted credential store với access policy chặt.

### 8.1. Các câu hỏi trước khi lưu reversible secret

1. Workload có thể dùng workload identity/client credentials để lấy token mới khi cần không?
2. Có thể dùng token ngắn hạn và lấy lại bằng refresh/exchange flow không?
3. Có thể giữ token chỉ trong memory trong thời gian request/job không?
4. Token có thực sự phải sống qua restart không?
5. Có thể lưu server-side session reference thay vì access token không?
6. Ai cần decrypt/retrieve, trong môi trường nào và theo approval nào?
7. Rotation/revocation/backup retention được thực hiện thế nào?

Nếu có thể phát hành token mới bằng client identity an toàn, lưu raw access token dài hạn thường không cần thiết.

### 8.2. Envelope encryption

Mô hình minh họa:

```mermaid
flowchart TD
    A["Raw token from trusted AS"] --> B["Generate per-record data encryption key"]
    B --> C["Encrypt token with authenticated encryption"]
    B --> D["Wrap data key with KMS key"]
    C --> E["Store ciphertext + wrapped key + key version"]
    D --> E
    E --> F["Authorized workload requests retrieval"]
    F --> G["IAM checks + audit + unwrap via KMS"]
    G --> H["Decrypt only in memory for immediate use"]
    H --> I["Call downstream API over TLS"]
```

- Mỗi record có thể có data encryption key (DEK) riêng.
- DEK được wrap bởi key trong KMS/HSM.
- Dùng authenticated encryption (ví dụ AES-GCM) với nonce unique theo key và authenticated associated data (AAD) gắn record/context.
- Lưu ciphertext, wrapped DEK, key version và metadata cần thiết; không lưu plaintext token.
- Workload chỉ decrypt khi thực sự cần, trong memory, trong phạm vi thời gian ngắn.
- Audit retrieval/decrypt theo identity và purpose.
- Có rotation/re-encryption plan, backup protection và incident procedure.

Đây là pattern kiến trúc, không phải code hoàn chỉnh. Không tự triển khai crypto format bằng cách ghép AES, IV và HMAC thủ công; dùng thư viện/KMS được kiểm chứng và reviewed.

### 8.3. Encryption at rest không đủ nếu quyền decrypt quá rộng

Nếu mọi service role đều có quyền gọi KMS decrypt, compromise một service có thể lấy mọi token. Dùng per-service identity, per-secret access policy, resource-level scope, audit, quotas và short-lived credentials. KMS key policy cần tách workload roles và administrators.

### 8.4. Không log plaintext sau khi decrypt

Decrypt chỉ chuyển ciphertext thành secret trong memory. Không log token, không serialize vào exception, không đưa vào tracing attributes, không tạo debug dump. Sau khi sử dụng, giảm lifetime references và tránh copy nhiều lần; Java String bất biến không thể xóa an toàn theo cách đơn giản, nên thiết kế giảm exposure trước khi chuyển thành String.

## 9. Resource Server: cache introspection metadata, không cache raw token tùy tiện

RS nhận Bearer token và có thể gọi RFC 7662 introspection. Kết quả AS có thể chứa:
- active;
- issuer/audience;
- expiry/not-before;
- scope;
- subject/client identity;
- token type;
- confirmation metadata như cnf nếu token sender-constrained.

RS thường cần cache **metadata đã xác minh**, không cần lưu nguyên token trong principal hoặc debug store.

### 9.1. Tách cache key và cache value

- Cache key có thể là HMAC digest của token, namespaced theo issuer/caller/audience/profile/policy version.
- Cache value chỉ giữ metadata cần cho authorization.
- Cache deadline bị chặn bởi expiry và revocation freshness policy.
- Không log key digest, raw token hoặc full introspection response.
- Không cache AS timeout/503 như active hoặc inactive.
- Với DPoP/mTLS-bound token, sender proof phải được kiểm trên từng request; cache token status không phải cache proof verification.

### 9.2. Ví dụ cache value tối thiểu

```json
{
  "active": true,
  "issuer_alias": "auth-primary",
  "audience": ["orders-api"],
  "scope": ["orders:read"],
  "expires_at": "2030-01-01T01:00:00Z",
  "policy_version": 7
}
```

Đây là metadata synthetic. Không chứa raw access token, token fingerprint hoặc toàn bộ user profile. Thời hạn cache phải là absolute deadline, không reset TTL mỗi lần hit.

### 9.3. Redis key và HMAC namespace

Một cache key minh họa có thể được tính từ HMAC key riêng cho RS cache:

```text
oauth:introspection:v7:orders-rs:<HMAC_CACHE_KEY>
```

Không dùng cùng HMAC key với AS token verifier nếu không có key separation design. Cache HMAC key không thay thế Redis TLS, ACL, encryption at rest, network segmentation hoặc integrity validation.

### 9.4. Cache eviction không phải revoke

Redis eviction, flush hoặc restart có thể xóa cache entry, nhưng không làm AS token inactive. Ngược lại, AS revoke mà cache không invalidated có thể để positive evidence tồn tại tới deadline. Hai thao tác cần được vận hành và đo riêng.

## 10. Browser: ưu tiên BFF thay vì lưu Bearer token trong JavaScript storage

Browser là môi trường khó bảo vệ token vì JavaScript chạy trong page context. Nếu access token được lưu trong localStorage/sessionStorage, một XSS có thể đọc và exfiltrate token.

### 10.1. BFF/session cookie pattern

Một Backend-for-Frontend (BFF) có thể:
1. Thực hiện OAuth Authorization Code flow ở backend.
2. Giữ access/refresh tokens ở server-side token store hoặc vault.
3. Trả cho browser một session cookie opaque riêng của BFF.
4. Đặt cookie với HttpOnly, Secure và SameSite phù hợp.
5. Browser gửi cookie tự động; BFF xác minh session và gọi downstream API bằng access token server-side.

Cookie session ID cũng là bearer-like secret; nên random high entropy, không lưu raw session ID nếu server-side lookup có thể dùng verifier, đặt expiry/rotation và bảo vệ CSRF.

### 10.2. HttpOnly không phải bảo vệ toàn diện khỏi XSS

HttpOnly ngăn JavaScript đọc cookie value, nhưng XSS vẫn có thể thực hiện request trong browser context, đọc dữ liệu DOM và thao tác UI. Dùng CSP, output encoding, dependency hygiene, input validation, CSRF protections và re-authentication/step-up cho hành động nhạy cảm.

### 10.3. Nếu SPA buộc phải giữ token

Ưu tiên giữ access token trong memory, TTL ngắn, refresh-token rotation/reuse detection, CSP và XSS prevention. Không coi localStorage là secret vault. Đánh giá browser refresh token architecture theo OAuth security best current practice; tránh implicit grant và tránh để refresh token dài hạn trong JavaScript-accessible storage.

### 10.4. Cookie settings cần theo ứng dụng

- Secure: chỉ gửi qua HTTPS.
- HttpOnly: JavaScript không đọc cookie.
- SameSite: giảm cross-site cookie sending, chọn Lax/Strict/None theo flow.
- Path/Domain: phạm vi nhỏ nhất phù hợp.
- Max-Age/Expires: session lifetime rõ.
- CSRF token/origin checks: bảo vệ state-changing requests khi cookie tự gửi.

Không copy cookie config từ ví dụ mà không kiểm cross-site login/redirect flow và deployment domains.

## 11. Native mobile và desktop client

### 11.1. Native secure storage

- iOS: Keychain với access control phù hợp; xem xét device passcode/biometric binding.
- Android: Android Keystore để bảo vệ key material, kết hợp encrypted storage cho token data.
- Không lưu token trong SharedPreferences/plain SQLite/file/log.
- Không hardcode token trong app resources hoặc build config.
- Kiểm backup/restore, device migration, rooted/jailbroken risk và app sandbox.
- Token access ngắn hạn; refresh-token rotation/reuse detection và remote revoke.

### 11.2. Keystore không phải token database tự động

Android Keystore bảo vệ key material và hỗ trợ crypto operation; app vẫn có thể nhận plaintext sau khi decrypt nếu cần gửi Bearer token. iOS Keychain cũng có access groups/accessibility classes cần cấu hình. Secure storage giảm exposure, không bảo đảm thiết bị không compromise.

### 11.3. Device loss

Khi thiết bị bị mất:
- revoke refresh-token family/session theo device record;
- revoke access tokens hoặc grants theo AS policy;
- invalidate RS caches;
- kiểm device sessions và push notification channel;
- không phụ thuộc remote wipe như biện pháp duy nhất;
- buộc re-authenticate khi thiết bị được thay thế.

## 12. Backend integration và service-to-service

Backend có thể cần access token để gọi downstream API. Lựa chọn ưu tiên:
1. workload identity hoặc mTLS client authentication;
2. client credentials flow với token ngắn hạn;
3. token exchange/on-behalf-of khi cần delegation;
4. secret manager cho client credentials, không lưu access token dài hạn;
5. encrypted token vault chỉ khi có use case retrieval hợp lệ.

### 12.1. Không hardcode token trong source/config

Tránh:
- literal token trong Java/Kotlin/Go source;
- .env được commit;
- Helm values/ConfigMap chứa secret;
- Terraform state không được bảo vệ;
- Docker image layers;
- CI variables in plaintext output;
- shell command line/history.

Dùng secret manager, workload identity và secret injection có audit. Environment variable vẫn có thể xuất hiện trong process diagnostics; không coi nó tự động an toàn.

### 12.2. Không dùng shared token cho nhiều services

Một token dùng chung Orders/Billing/Reports làm mất isolation. Cấp token riêng theo client/audience/scope và workload identity; giới hạn blast radius, rotation và audit. Không chuyển token từ một service sang service khác chỉ vì cache tiện.

### 12.3. Token exchange thay vì chuyển tiếp token tùy tiện

Nếu service A cần gọi service B thay mặt user, cân nhắc token exchange/on-behalf-of để tạo token có audience/scope phù hợp. Không forward token audience cho A tới B nếu B không phải resource intended. Tránh lưu token trong message bus để worker khác dùng lại; dùng workload identity hoặc exchange tại execution time.

## 13. Spring Security: luồng introspection và storage boundary

Một RS dùng opaque token có thể cấu hình introspection endpoint, caller credentials và policy. Spring Security cung cấp **OpaqueTokenIntrospector**; application cần đảm bảo credentials, HTTP client, cache và logs được bảo vệ.

### 13.1. Cấu hình Resource Server minh họa

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${INTROSPECTION_CLIENT_ID}
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

Đây là ví dụ cấu hình. Dùng secret manager/config injection và đảm bảo actuator/env endpoints, config dumps và startup logs không expose credentials. Không đặt raw user access token trong application config.

### 13.2. Custom introspector không nên giữ raw token trong principal

Một custom introspector có thể gọi delegate, kiểm metadata và tạo principal tối thiểu. Không thêm raw token vào attributes, authorities, toString(), MDC hoặc session.

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class SafeOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public SafeOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Token chỉ được dùng làm input cho delegate.
        // Không log, persist hoặc thêm token vào principal.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(token);

        // Có thể áp audience/scope/profile validation tại đây
        // hoặc ở lớp policy chuyên biệt theo kiến trúc.
        return verified;
    }
}
```

Ví dụ này minh họa storage/logging boundary, **không** phải custom validator hoàn chỉnh. Cần xác minh audience, issuer, expiry, scope và sender constraints theo contract. Không override thành principal mặc định khi delegate throw.

### 13.3. Không ghi token trong exception

Tránh:

```java
// Anti-pattern
logger.warn("Introspection failed for token {}", token);
```

Dùng safe telemetry:

```java
logger.warn(
    "oauth_introspection_failed reason={} requestId={}",
    "as_unavailable",
    requestId
);
```

Request ID phải được tạo/validate độc lập với token. Không đưa token hash/HMAC digest vào log để correlate.

### 13.4. HTTP client logging

Tắt raw request/response body/header logging cho introspection. Kiểm tra:
- RestTemplate interceptors;
- WebClient ExchangeFilterFunction;
- Feign FULL logger;
- Apache HttpClient wire logging;
- Reactor Netty wiretap;
- APM agents;
- exception handlers.

Một unit test logger không chứng minh gateway/vendor logs an toàn; kiểm từng sink.

## 14. AS database: thiết kế token verifier record

Một record verifier nên đủ để:
- xác định token có tồn tại;
- kiểm trạng thái active/revoked;
- kiểm expiry và not-before;
- kiểm issuer/client/subject;
- kiểm audience và scopes;
- liên kết grant/family để revoke đúng phạm vi;
- hỗ trợ audit mà không cần raw token.

### 14.1. Schema tối thiểu và indexes

Các cột như subject, client, audience, scope và grant cũng là dữ liệu nhạy cảm. Dùng encryption at rest, DB role least privilege, tenant isolation và query audit. Index verifier phải unique trong key version namespace; tránh index raw token.

### 14.2. Luồng issuance

1. AS tạo raw token bằng CSPRNG.
2. Chọn HMAC key version đang active.
3. Tính verifier từ raw token.
4. Lưu verifier và metadata token/grant.
5. Commit transaction.
6. Chỉ sau khi record được commit, trả raw token một lần cho OAuth client.
7. Không ghi token vào issuance audit, response debug log hoặc tracing span.

Nếu database write thất bại, không trả token mà AS không thể xác minh. Nếu response gửi cho client thất bại sau commit, AS có thể giữ orphan token record tới expiry/reconciliation; không cần lưu raw token để resend. Client thực hiện grant flow lại theo policy.

### 14.3. Pseudocode issuance service

```java
public IssuedToken issue(TokenRequest request) {
    String raw = OpaqueTokenGenerator.generate();
    String keyVersion = verifierKeys.currentVersion();
    SecretKey key = verifierKeys.keyFor(keyVersion);

    byte[] verifier = TokenVerifier.digest(raw, key);

    TokenRecord record = new TokenRecord(
        UUID.randomUUID(),
        keyVersion,
        verifier,
        request.clientId(),
        request.subjectId(),
        request.audience(),
        request.scopes(),
        clock.instant(),
        clock.instant().plus(request.ttl()),
        request.grantId(),
        TokenStatus.ACTIVE
    );

    tokenRepository.saveAndFlush(record);

    // Raw token chỉ được trả cho client qua TLS.
    // Không log record/token/response body.
    return new IssuedToken(raw, request.ttl());
}
```

Đây là pseudocode minh họa, không phải class biên dịch độc lập. Cần kiểm transaction boundary, clock, key lifecycle, database unique constraint và lỗi response delivery trong AS implementation.

### 14.4. Introspection lookup

Khi nhận form token:
1. Kiểm kích thước/cú pháp input trước xử lý.
2. Xác định verifier key version theo token format hoặc bounded active key set.
3. Tính HMAC digest.
4. Tìm record bằng (key_version, verifier).
5. Kiểm status, expiry, not-before, grant/client state.
6. Áp caller authorization và visibility policy.
7. Trả RFC 7662 response đúng schema, không trả raw token.

Không dùng token prefix như verdict. Không tạo principal chỉ vì verifier row tồn tại; status và time/grant conditions phải được kiểm.

### 14.5. Revoke lookup

AS có thể tính cùng verifier để tìm record rồi update revoked_at/status. Revocation audit chỉ ghi record ID/incident ID/reason theo policy; không log raw token. Nếu có grant/family, update theo transaction hoặc workflow có version/outbox để đảm bảo downstream invalidation không bị bỏ sót.

## 15. Database/Redis security và backup hygiene

### 15.1. Database roles

- Issuance service được insert verifier và metadata cần thiết.
- Introspection service được select đúng columns/rows, không cần raw token.
- Revocation service được update status/revoked_at và grant/family state.
- Analytics role chỉ đọc projection đã minimize/pseudonymize.
- DBA/break-glass role có approval/audit và time-bound access.
- Không dùng shared DB credential giữa services.

### 15.2. Redis

Nếu Redis lưu introspection metadata:
- dùng TLS và ACL;
- tách namespace per environment/service/audience;
- TTL absolute;
- không raw token trong key/value;
- HMAC cache key bằng key riêng nếu cần;
- metadata minimal;
- không log MONITOR/slowlog raw command;
- bảo vệ RDB/AOF snapshots và replicas;
- kiểm eviction/restart không làm stale entry resurrect.

### 15.3. Backup và replica

Database encryption at rest phải bao gồm snapshots/replicas/exports theo provider capabilities. Backup access phải có RBAC, encryption, audit và retention. Khi plaintext token từng được lưu, migration không tự xóa bản sao cũ; phải đánh giá point-in-time recovery logs, snapshots, data warehouse và legal retention.

### 15.4. Dump và support bundles

Không cho phép support bundle mặc định dump toàn bộ OAuth tables, Redis values, process env hoặc request headers. Nếu cần forensic evidence, dùng secure collection path, redaction và access-limited artifacts; ghi rõ retention/owner.

### 15.5. Không lưu token trong event payload

Thay vì event chứa raw token, event nên chứa loại hành động, AS alias, grant/version reference đã được kiểm soát, event ID và timestamp. Consumer cần tra state tại authoritative source hoặc nhận deny version. Internal references vẫn phải được coi là sensitive nếu có thể correlate identity.

## 16. Di trú khỏi plaintext token storage

Di trú cần bảo toàn tính đúng đắn và chặn token bị lộ. Không thực hiện migration bằng một script chạy trong production mà in toàn bộ row.

### 16.1. Preflight: inventory và quyết định revoke hay migrate

Xác định:
- bảng/cột/file/cache nào chứa raw access/refresh tokens;
- token type, issuer, client, audience, expiry và grant/family;
- ai có quyền đọc hiện tại;
- có evidence data export/log/backup đã bị truy cập trái phép không;
- token còn active bao lâu;
- AS có thể revoke hàng loạt theo grant/client không;
- các service version nào đọc/ghi schema hiện tại;
- replica, backup, analytics và CI artifacts.

Nếu có dấu hiệu exfiltration hoặc quyền đọc không kiểm soát, **ưu tiên containment/revoke/rotate** theo incident policy. Hash lại token plaintext hiện có chỉ ngăn exposure trong tương lai; nó không vô hiệu hóa bản sao đã bị đánh cắp.

### 16.2. Chiến lược migration khi chưa có bằng chứng compromise

Một rollout an toàn có thể theo thứ tự:

1. Tạo cột verifier/key_version mới và index, chưa xóa cột cũ.
2. Triển khai code đọc verifier trước; tạm thời hỗ trợ legacy read có giới hạn và audit.
3. Ngừng tạo raw token mới trong DB; issuance chỉ ghi verifier.
4. Backfill từng batch từ raw token còn trong DB sang HMAC verifier bằng KMS key.
5. So sánh counts/checksums theo metadata, không log token.
6. Chuyển mọi reads sang verifier path; theo dõi lookup failures.
7. Xác nhận tất cả app versions đã ngừng đọc cột plaintext.
8. Drop raw token column và xóa/rotate legacy exports theo retention/legal policy.
9. Xử lý replicas, snapshots, PITR logs, data lake, local copies và support bundles.
10. Thu hồi legacy DB roles/credentials, audit access.
11. Chạy tests verify AS vẫn introspect/revoke token cũ đúng.
12. Gỡ legacy code path sau compatibility window.

**Chỉ thực hiện backfill khi threat assessment cho phép.** Nếu token có thể đã bị đọc trái phép, cấp lại/revoke token thường an toàn hơn giữ token cũ chỉ vì muốn tránh re-authentication.

### 16.3. Migration pseudocode

```sql
-- Schema preparation only; adapt types/indexes to database.
ALTER TABLE oauth_access_tokens
    ADD COLUMN token_verifier BYTEA,
    ADD COLUMN verifier_key_version VARCHAR(32);

CREATE UNIQUE INDEX CONCURRENTLY ux_token_verifier_new
    ON oauth_access_tokens(verifier_key_version, token_verifier)
    WHERE token_verifier IS NOT NULL;
```

Với PostgreSQL, CREATE INDEX CONCURRENTLY không chạy bên trong transaction block; điều chỉnh migration tool/DDL sequence theo database thực tế. Backfill phải chạy trong ứng dụng/migration worker có quyền KMS và batch/transaction controls. Không đưa raw token vào SQL script literal, shell history, DB query logs hoặc migration report.

### 16.4. Không dual-write plaintext lâu dài

Một giai đoạn dual-read/write có thể cần cho rollout, nhưng phải có:
- deadline rõ;
- owner;
- metric số rows legacy;
- alert nếu raw writes còn xảy ra;
- feature flag có thể rollback về verifier path;
- kế hoạch drop cột raw.

Rollback không được khôi phục plaintext write path vô thời hạn.

### 16.5. Migration Redis

- Ngừng ghi raw token key/value.
- Tạo namespace mới với HMAC cache key và minimal metadata.
- Đọc old namespace chỉ trong thời gian ngắn nếu threat model cho phép.
- Không copy raw token từ namespace cũ sang namespace mới trong logs.
- Xóa old entries và kiểm RDB/AOF/replicas.
- Rotate Redis credentials/ACL nếu có exposure.
- Theo dõi hit/miss và stale entry.

### 16.6. Logs/CI/artifacts

- Tắt raw Authorization/request-body logging trước.
- Purge/expire affected logs/artifacts theo incident/legal policy.
- Kiểm SIEM, APM, traces, DLQ, CI job output và vendor exports.
- Nếu token đã lộ, revoke/rotate trước khi xóa evidence theo quy trình incident.
- Thêm leak scanner và synthetic canary regression.
- Không copy raw log lines vào ticket/postmortem.

### 16.7. Backup retention và deletion

Một row đã drop có thể còn trong immutable backup. Lập inventory:
- backup snapshots và retention;
- point-in-time logs/WAL;
- read replicas;
- exported CSV/warehouse;
- laptop/dev copies;
- vendor support bundles.

Nếu không thể xóa ngay theo retention model, revoke affected tokens, hạn chế backup access và ghi ngày hết hạn cuối cùng. Không tuyên bố dữ liệu đã bị xóa khỏi mọi bản sao nếu không có bằng chứng.

## 17. Incident response khi plaintext token đã bị lộ

Coi đây là **credential exposure**, không chỉ là lỗi dữ liệu.

### 17.1. Các bước containment

1. Mở incident và xác định token type/issuer/client/audience/scope.
2. Xác định source và thời gian exposure.
3. Hạn chế quyền truy cập nơi lưu token (DB, Redis, logs, backup, CI).
4. Revoke access/refresh tokens, family/grant hoặc disable client theo blast radius.
5. Rotate client/RS credentials nếu có khả năng bị lộ.
6. Verify AS state/introspection và invalidate RS L1/L2/gateway caches.
7. Probe mọi resource/region để chứng minh deny.
8. Kiểm token issuance/reuse/access logs sau thời điểm exposure.
9. Giữ forensic evidence an toàn, không nhân bản raw token.
10. Purge/expire copies theo policy.
11. Sửa source code/schema/logging và chạy regression tests.
12. Postmortem với owner/deadline.

### 17.2. Phân biệt token bị lộ và database bị đọc

Nếu raw token xuất hiện trong một file, đó là bằng chứng exposure ở file. Nếu chỉ biết DB account bị compromise nhưng chưa rõ query, đánh giá khả năng đọc token tables, backups và export. Không giả định “chưa thấy replay” đồng nghĩa “không bị lấy”.

### 17.3. Khi nào phải revoke toàn bộ family/grant?

Cân nhắc khi:
- refresh token bị lộ;
- refresh-token reuse detected;
- token family lineage không thể xác định chính xác;
- client secret có thể mint tokens cho nhiều grants;
- user account/session bị compromise;
- token storage leak có thể chứa hàng loạt active tokens;
- không thể chứng minh phạm vi exposure hẹp.

Quyết định theo severity, risk, service impact và AS capabilities; ghi approval.

### 17.4. Không để incident evidence tạo leak thứ hai

Không paste token vào Slack, email, ticket, source control, ChatGPT, shell command line hoặc dashboard. Dùng incident ID, AS alias, protected record reference và safe result codes. Nếu forensic workflow bắt buộc raw evidence, dùng restricted vault với audit/retention và không xuất sang operational logs.

## 18. Anti-patterns thường gặp khi lưu token

| Anti-pattern | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Lưu raw access token trong DB | DB read/backup leak trở thành bearer replay | Keyed verifier + minimal metadata |
| Lưu raw refresh token trong DB | Credential có thể mint access tokens lâu dài | Hash/HMAC verifier, family state |
| Lưu token trong Redis key | MONITOR/dump/metrics có thể lộ | HMAC cache key riêng |
| Lưu raw token trong Redis value | Redis reader có thể replay | Chỉ cache introspection metadata |
| Dùng Base64 để “mã hóa” token | Base64 đảo ngược trực tiếp | HMAC/encryption đúng use case |
| Chỉ bật disk encryption rồi lưu raw token | App/DB reader vẫn lấy plaintext | Data minimization + verifier |
| Dùng SHA-256(token) làm public log ID | Stable correlation/offline candidate testing | Request ID độc lập |
| Dùng MD5/SHA-1 | Primitive yếu/legacy | HMAC-SHA-256 hoặc digest hiện đại |
| Dùng SHA256(secret + token) | Custom MAC dễ sai | HMAC chuẩn |
| Dùng bcrypt cho mọi introspection lookup | CPU/latency DoS không cần thiết | Token entropy cao + HMAC verifier |
| Lưu HMAC key cùng DB | DB dump lấy cả verifier key | KMS/HSM/secret manager |
| Không có key version | Rotation/migration khó | Versioned verifier scheme |
| Re-HMAC digest cũ không có raw token | Không thể đảo ngược để tạo digest mới | Giữ key cũ trong lifetime hoặc reissue |
| Log Authorization header | Token lộ vào SIEM/APM | Allowlist fields |
| Gửi token trong query string | URL history/referrer/access logs | Authorization header/form POST theo protocol |
| Dump exception với raw token | Secret lan vào logs | Safe reason/request ID |
| Principal chứa raw token | SecurityContext/session serialization leak | Minimal principal |
| Store token trong localStorage mặc định | XSS đọc và exfiltrate | BFF/HttpOnly cookie hoặc memory pattern |
| Coi HttpOnly chống mọi XSS | XSS vẫn có thể thao tác browser | CSP/CSRF/output encoding |
| Cookie thiếu Secure | Token gửi qua HTTP | HTTPS + Secure |
| Cookie không kiểm SameSite/CSRF | Cross-site request abuse | SameSite + CSRF/origin controls |
| Native token trong SharedPreferences | File/backup/debug exposure | Keychain/Keystore |
| Hardcode token trong source | Repo/build image leak | Workload identity/secret manager |
| Dùng env var như vault | Process diagnostics có thể lộ | Secret manager + access policy |
| Lưu token trong queue event | DLQ/replay/consumer leak | Workload identity/token exchange |
| Ghi token trong OTel attributes | Vendor backend exposure | Safe telemetry schema |
| Cache raw token ở RS | Tăng số bản sao | Metadata-only cache |
| Không có TTL/revoke cache policy | Stale authorization | Absolute TTL + invalidation |
| Dùng chung token giữa services | Cross-service blast radius | Per-client/audience/scope token |
| Copy token qua support ticket | Credential exposure | Secure incident reference |
| Backup không có access controls | Long-lived copies | Encryption/RBAC/retention |
| Xóa row nhưng bỏ PITR/WAL | Plaintext còn tồn tại | Backup/replica inventory |
| Migrate sang HMAC nhưng không revoke token đã exfiltrate | Attacker vẫn dùng bản copy | Incident revoke/rotate |
| Dual-write plaintext không deadline | Anti-pattern tồn tại mãi | Time-box, metric, drop column |
| Rollback khôi phục raw write path | Regression bảo mật | Rollback chỉ verifier path |
| Token có claims encoded nhưng gọi opaque | Base64 không ẩn metadata | Reference random token hoặc token profile đúng |
| Token generator dùng timestamp/Random | Dễ đoán | CSPRNG entropy cao |
| Reuse token qua nhiều audiences | Confused deputy/cross-resource | Audience-specific issuance |
| Không revoke refresh family | Attacker mint token mới | Family/grant containment |
| Không kiểm sender proof khi cache hit | DPoP/mTLS downgrade | Proof per request |
| Log HMAC digest trong metric label | Cardinality/correlation | Low-cardinality enums |

### 18.1. Mô hình suy nghĩ khi review

Hỏi bốn câu:
1. **Ai có thể đọc giá trị này?** DB reader, DBA, developer, support, CI, vendor, backup operator?
2. **Giá trị đọc được có thể dùng trực tiếp không?** Nếu có, nó là credential.
3. **Có cần khôi phục raw token không?** Nếu không, dùng verifier; nếu có, vault/envelope encryption và retrieval controls.
4. **Có bản sao ở đâu?** Logs, replicas, queues, backups, traces, crash dumps, local devices?

## 19. Test strategy cho plaintext token storage

Không chỉ test một repository method. Cần chứng minh raw token không được persist/log, HMAC verifier vẫn lookup đúng, revoke hoạt động và client storage phù hợp.

### 19.1. Unit tests

- CSPRNG token generation trả đủ entropy bytes/format.
- HMAC digest deterministic với cùng key/token.
- Key version chọn đúng.
- Token verifier không thể dùng như raw Bearer credential.
- Invalid token character/encoding bị reject.
- Repository lưu verifier, không có raw token property/column.
- HMAC key không xuất hiện trong entity/config/log.
- Revocation update status và grant/family liên quan.
- Cache key namespaced và không chứa raw token.
- Token expiry/TTL không vượt policy.

### 19.2. Integration tests

- Issue token: response trả raw token qua test client, DB chỉ lưu verifier.
- Introspection cùng token trả active true khi record active.
- Introspection token sai/unknown trả active false theo AS contract.
- Revoke token rồi introspect trả active false.
- Refresh-token revoke xử lý family/grant theo AS capability.
- Redis chỉ lưu minimal metadata, không raw token/key.
- Spring Security Bearer request đi qua AS HTTP stub thật.
- Logs/trace/metrics không chứa synthetic token marker.
- DB export/backup test fixtures không có raw token columns.

### 19.3. Browser/mobile tests

- Browser session cookie có Secure/HttpOnly/SameSite policy.
- XSS fixture không đọc được cookie value (nhưng test request abuse riêng).
- CSRF protections hoạt động cho state-changing requests.
- Mobile token storage dùng platform secure APIs.
- App backup/debug/log không chứa raw token.
- Device revoke invalidates session/family.
- Token refresh rotation/reuse detection behavior.

### 19.4. Migration tests

- Backfill đủ rows và unique verifier constraints.
- Old/new code compatibility trong rollout window.
- No new plaintext writes sau feature flag.
- Legacy read path metric về zero trước drop column.
- Replica/backup/export retention được kiểm.
- Rollback không bật raw token write.
- Revoked tokens không bị active trở lại sau cache restore.
- Incident mode có thể revoke/rotate affected records.

### 19.5. Security tests

- Database dump chỉ có HMAC verifier, không raw token.
- HMAC key không nằm cùng DB dump.
- Token random đủ entropy.
- Timing/lookup errors không leak token existence ngoài contract.
- Rate limiting chống token guessing/spraying.
- Browser XSS/CSRF threat model.
- Secrets manager IAM least privilege.
- No token in URL/logs/traces/metrics/CI artifacts.
- mTLS/DPoP proof vẫn kiểm từng request.
- AS outage không tạo default authenticated principal.

## 20. Ma trận 80 tình huống kiểm thử lưu token dạng plaintext

Bảng này là **test requirements**, không phải tuyên bố 80 automated tests đã chạy. Mỗi hàng cần fixture synthetic, layer, expected outcome, owner và execution evidence.

| # | Tình huống kiểm thử | Assertion bắt buộc |
| ---: | --- | --- |
| 1 | Issue opaque access token | Raw token chỉ trả cho client một lần qua TLS |
| 2 | Token generator uses CSPRNG | Không dùng timestamp/Math.random/sequence |
| 3 | Entropy length boundary | Đạt token entropy policy đã phê duyệt |
| 4 | Token format prefix version | Prefix không được xem là proof active |
| 5 | Token string có ký tự không hợp lệ | Reject trước canonicalization/HMAC |
| 6 | HMAC-SHA-256 cùng input/key | Digest deterministic |
| 7 | HMAC key lấy từ KMS | Không hardcode trong source/config |
| 8 | HMAC key version cũ | Token cũ lookup đúng key version |
| 9 | HMAC key version mới | Token mới dùng verifier key mới |
| 10 | Unknown key version | Fail closed, không thử key vô hạn |
| 11 | DB schema issuance | Không có raw access_token column |
| 12 | DB row after issuance | Chỉ có verifier và minimal metadata |
| 13 | DB query log | Không có raw token/parameter |
| 14 | DB backup snapshot | Không chứa raw token sau migration |
| 15 | DB replica | Không nhận plaintext write |
| 16 | Database export | Export role không thể lấy raw token |
| 17 | HMAC key và DB dump | Key không nằm cùng dump |
| 18 | Duplicate verifier insert | Unique constraint ngăn collision/duplicate |
| 19 | Token lookup active | HMAC lookup tìm đúng record |
| 20 | Token lookup unknown | Inactive theo AS contract |
| 21 | Revoked token lookup | active false sau state transition |
| 22 | Expired token lookup | active false |
| 23 | Wrong issuer namespace | Không cross-issuer match |
| 24 | Wrong audience | RS reject theo resource policy |
| 25 | Scope near-match | Không cấp quyền bằng substring |
| 26 | Refresh token verifier | Raw refresh token không persist |
| 27 | Refresh family revoke | Members không mint token mới |
| 28 | Grant revoke | Related tokens xử lý theo AS policy |
| 29 | HMAC key compromise | Affected version/token response plan rõ |
| 30 | Key rotation | Không yêu cầu re-HMAC digest không thể đảo ngược |
| 31 | Redis cache key | Không chứa raw token |
| 32 | Redis cache value | Không chứa raw token |
| 33 | Redis MONITOR/slowlog | Không dump raw command/token |
| 34 | Redis RDB/AOF snapshot | No raw token values |
| 35 | Redis ACL | Chỉ service role cần thiết đọc metadata |
| 36 | Redis HMAC cache key | Dùng key riêng, không log digest |
| 37 | Redis cache TTL | Absolute deadline, không sliding refresh |
| 38 | Cache restore | Không resurrect revoked positive entry |
| 39 | RS principal | Không có raw token attribute |
| 40 | SecurityContext serialization | Không serialize Bearer credential |
| 41 | Spring introspector exception | Không echo token trong exception |
| 42 | RestTemplate interceptor | Không log Authorization/body |
| 43 | WebClient filter | Không log form token |
| 44 | Feign FULL logger | Disabled/redacted cho auth calls |
| 45 | Reactor Netty wiretap | Không dump token/header/body |
| 46 | Logback MDC | Không có token/token digest |
| 47 | Structured JSON logger | Field allowlist reject credential |
| 48 | Exception stacktrace | Không chứa request/token raw |
| 49 | Nginx access log | Không có token query/path/header |
| 50 | Envoy/API gateway | Không log Authorization value |
| 51 | OpenTelemetry span | Không có Authorization/url token/body |
| 52 | Prometheus labels | Không token/hash/sub/jti |
| 53 | APM agent | Không capture sensitive headers/body |
| 54 | Crash dump | Restricted; token exposure policy tested |
| 55 | CI test report | Synthetic token marker không xuất hiện |
| 56 | WireMock journal | Không upload raw request body artifacts |
| 57 | Support ticket template | Không yêu cầu dán bearer token |
| 58 | Browser localStorage | Architecture test cấm token production mặc định |
| 59 | Browser sessionStorage | Không lưu refresh token dài hạn |
| 60 | BFF cookie | Secure/HttpOnly/SameSite flags |
| 61 | BFF server session | Session reference/verifier design |
| 62 | CSRF attack | State-changing request được bảo vệ |
| 63 | XSS request abuse | HttpOnly không được xem là XSS mitigation đủ |
| 64 | Browser CSP | Script execution restrictions có hiệu lực |
| 65 | Native iOS | Keychain access control đúng |
| 66 | Native Android | Keystore/encrypted storage đúng |
| 67 | Mobile SharedPreferences | Không lưu raw token |
| 68 | Mobile backup/restore | Token không leak qua backup policy |
| 69 | Device lost | Refresh family/session revoke |
| 70 | Backend integration | Không hardcode token trong image/repo |
| 71 | Workload identity | Client credentials không lưu raw static token |
| 72 | Token exchange | Audience/scope được giới hạn theo target |
| 73 | Queue payload | Không chứa raw access/refresh token |
| 74 | Dead-letter queue | Không giữ raw token trong retention |
| 75 | Secret manager retrieval | IAM least privilege + audit |
| 76 | Envelope encryption | AEAD/AAD/nonce/key wrapping được kiểm |
| 77 | KMS decrypt role | Chỉ workload được phép decrypt |
| 78 | Plaintext migration backfill | Verifier đầy đủ, no new raw writes |
| 79 | Legacy column drop/backup | Không còn accessible plaintext copies theo policy |
| 80 | Incident revoke after leak | Token/family/client revoke, cache invalidation và all-RS deny |

### 20.1. Test matrix theo layer

- **Unit:** generator, HMAC verifier, key-version selector, cache namespace, safe principal mapper.
- **Integration:** AS DB, Redis, RFC 7662, RFC 7009, Spring Security filter chain.
- **Browser/mobile:** cookie, BFF, XSS/CSRF, Keychain/Keystore, backup behavior.
- **Infrastructure:** gateway, logs, traces, metrics, backups, CI artifacts, KMS.
- **Migration:** backfill, dual-read window, drop column, replicas, restore.
- **Chaos/incident:** AS outage, KMS unavailable, Redis outage, refresh reuse, stale cache, secret compromise.

### 20.2. Điều kiện PASS

Một test chỉ PASS khi:
- dùng synthetic credential;
- kiểm đúng sink/storage layer;
- raw marker không xuất hiện nơi bị cấm;
- AS/RS decision đúng;
- no protected side effect khi revoked/invalid;
- execution evidence được lưu mà không chứa token;
- version/owner/expected policy được ghi.

## 21. Gherkin: không lưu raw token và không rò credential

```gherkin
Feature: Ngăn plaintext storage của opaque access token

  Scenario: AS phát hành token nhưng chỉ lưu verifier
    Given AS dùng CSPRNG tạo synthetic opaque token T
    When AS ghi token record vào database
    Then database lưu HMAC verifier và key version
    And database không có raw access token
    And raw token chỉ được trả cho OAuth client qua TLS

  Scenario: Introspection dùng verifier
    Given database có verifier cho token T
    When RS gọi RFC 7662 introspection với T
    Then AS tính verifier và lookup record
    And AS trả active true cùng metadata được phép
    And log không chứa T

  Scenario: Token bị revoke
    Given token T đang active
    When AS xử lý RFC 7009 revoke
    Then verifier record được đánh dấu revoked
    And introspection trả active false
    And RS cache được invalidated theo policy

  Scenario: Database dump bị truy cập
    Given token table đã dùng keyed verifier storage
    When operator kiểm database export synthetic
    Then export không chứa raw bearer token
    And HMAC key không nằm trong cùng export

  Scenario: HMAC key không có trong DB
    Given AS dùng key version v3 từ KMS
    When database backup được tạo
    Then backup chỉ chứa verifier và key version
    And KMS key material không xuất hiện trong backup

  Scenario: HMAC key version không xác định
    Given request token có prefix version không được hỗ trợ
    When AS xử lý introspection
    Then AS fail closed
    And không thử vô hạn mọi key lịch sử
    And log chỉ ghi safe reason

  Scenario: Token malformed
    Given client gửi token chứa ký tự không hợp lệ
    When AS kiểm token input
    Then AS reject trước canonical HMAC
    And không normalize token thành một giá trị khác

  Scenario: RS cache chỉ chứa metadata
    Given AS trả active true và scope orders:read
    When RS cache introspection result
    Then cache value chỉ chứa metadata tối thiểu
    And raw token không xuất hiện trong Redis key/value/log

  Scenario: Redis key dùng HMAC riêng
    Given RS cache cần lookup theo token
    When cache key được tạo
    Then key dùng HMAC key riêng theo namespace
    And digest không được log hoặc xuất thành metric label

  Scenario: BFF dùng HttpOnly cookie
    Given browser hoàn thành Authorization Code flow qua BFF
    When BFF tạo browser session
    Then browser nhận cookie Secure HttpOnly SameSite phù hợp
    And access token được giữ server-side
    And CSRF protection được kiểm cho state-changing request

  Scenario: XSS không đọc cookie nhưng vẫn bị kiểm
    Given cookie session có HttpOnly
    And page có synthetic XSS fixture trong test
    When script chạy trong browser context
    Then script không đọc được cookie value
    And security test vẫn kiểm request abuse/XSS controls riêng

  Scenario: Native mobile secure storage
    Given mobile app nhận synthetic refresh token
    When app lưu credential
    Then token dùng Keychain hoặc Keystore policy phù hợp
    And token không nằm trong SharedPreferences/plain file/log

  Scenario: Backend workload dùng identity
    Given Reports worker cần gọi downstream API
    When workload identity cấp token ngắn hạn
    Then token không hardcode trong source/config/image
    And scope/audience được giới hạn cho Reports

  Scenario: Envelope encryption retrieval
    Given integration cần retrieve synthetic token qua restart
    When authorized workload yêu cầu token
    Then KMS/IAM kiểm quyền và audit retrieval
    And plaintext chỉ xuất hiện trong memory cần thiết
    And ciphertext/DEK wrapping được bảo vệ

  Scenario: Migration backfill
    Given legacy table có synthetic raw tokens
    When migration worker tạo HMAC verifier theo batch
    Then mọi row hợp lệ có verifier và key version
    And không log raw token
    And no new plaintext writes occur

  Scenario: Plaintext exposure incident
    Given raw token marker xuất hiện trong backup export
    When security incident được mở
    Then affected tokens/grants được đánh giá revoke/rotate
    And cache invalidation và RS deny được xác minh
    And backup copies được xử lý theo retention policy

  Scenario: Token không lọt vào logs
    Given request có synthetic Bearer token marker
    When app, gateway, OTel và APM xử lý request
    Then không sink nào được kiểm chứa raw marker
    And telemetry vẫn có request id và safe outcome

  Scenario: Cache restore không hồi sinh token
    Given token T đã bị revoke và tombstone được ghi
    When Redis snapshot cũ được restore
    Then tombstone/version có precedence
    And RS không chấp nhận T trở lại
```

Gherkin là **đặc tả hành vi**; cần step definitions, AS test instance, browser/mobile harness, Redis/KMS mocks và synthetic fixtures để thành executable tests.

## 22. Metrics và telemetry an toàn

Theo dõi storage hygiene mà không tạo thêm nơi lưu credential.

| Metric gợi ý | Labels an toàn | Mục đích |
| --- | --- | --- |
| oauth_token_verifier_issued_total | issuer alias, key version | Số verifier mới |
| oauth_token_verifier_lookup_total | result enum, issuer alias | Lookup success/miss |
| oauth_token_plaintext_write_attempts_total | service, environment | Phát hiện legacy write |
| oauth_token_legacy_rows_remaining | table alias, environment | Migration progress |
| oauth_token_legacy_read_total | service version | Theo dõi dual-read |
| oauth_hmac_key_usage_total | key version, operation | Key usage/rotation |
| oauth_hmac_key_errors_total | reason enum | KMS/key failures |
| oauth_cache_raw_token_scan_findings_total | sink, environment | Scanner findings |
| oauth_sensitive_field_redactions_total | sink, field class | Redaction telemetry |
| oauth_revocation_propagation_seconds | RS, region | Revoke enforcement |
| oauth_secret_retrieval_total | workload, secret class | Vault access |
| oauth_secret_retrieval_denied_total | workload, reason | IAM failures |

Không dùng raw token, SHA/HMAC digest, subject, email, jti hoặc client-supplied labels làm metric dimensions. Metric name có thể mô tả token storage class, nhưng không được chứa giá trị token.

### 22.1. Scanner positive control

CI leak scanner phải có synthetic marker test-only để chứng minh scanner phát hiện được leak. Khi fail, report chỉ nêu sink/field/line reference đã sanitize, không in marker/raw line. Không disable scanner chỉ vì false positive; điều tra fixture và scanner behavior.

### 22.2. Audit vault retrieval

Secret manager cần metrics/audit cho workload identity, secret class, result, time và approval reference. Không ghi decrypted value hoặc raw token. Alert unusual retrieval rate, denied access, region/role drift và after-hours break-glass.

## 23. Checklist thiết kế lưu token an toàn

### Authorization Server

- [ ] Token được tạo bằng CSPRNG entropy cao.
- [ ] Raw access token chỉ trả cho client một lần qua TLS.
- [ ] DB lưu keyed verifier/digest thay raw token khi chỉ cần xác minh.
- [ ] HMAC key nằm trong KMS/HSM/secret manager, không cùng DB.
- [ ] Verifier có key version và bounded rotation policy.
- [ ] Token lookup kiểm status, expiry, not-before, grant, client.
- [ ] Introspection kiểm caller authorization và trả metadata tối thiểu.
- [ ] Revocation update token/family/grant theo contract.
- [ ] Audit không lưu raw token.
- [ ] DB roles/backup/replica/export có least privilege.

### Resource Server và cache

- [ ] RS dùng trusted introspection endpoint và caller credentials.
- [ ] Principal không chứa raw token.
- [ ] Cache value chỉ giữ verified metadata tối thiểu.
- [ ] Cache key không chứa raw token.
- [ ] HMAC cache key dùng key riêng nếu cần.
- [ ] TTL absolute và bị chặn bởi exp/revocation policy.
- [ ] AS outage không tạo active/inactive verdict giả.
- [ ] DPoP/mTLS proof được kiểm từng request.
- [ ] Redis TLS/ACL/encryption/backup controls đúng.
- [ ] Logs/traces/metrics không có token hoặc fingerprint.

### Browser/mobile/backend

- [ ] Browser ưu tiên BFF/server-side token handling.
- [ ] Cookie có Secure/HttpOnly/SameSite và CSRF controls.
- [ ] Không coi HttpOnly là biện pháp chống mọi XSS.
- [ ] SPA token storage có threat model, TTL và rotation rõ.
- [ ] Native app dùng Keychain/Keystore, kiểm backup/debug.
- [ ] Backend dùng workload identity/short-lived tokens khi có thể.
- [ ] Client credentials nằm trong secret manager.
- [ ] Không hardcode token trong source, image, env/config hoặc CI output.
- [ ] Không đưa token vào queue, URL, support ticket hoặc analytics.

### Encryption/vault

- [ ] Chỉ dùng reversible encryption khi workload cần retrieve token.
- [ ] AEAD, nonce uniqueness, AAD và key wrapping được review.
- [ ] KMS decrypt permissions per workload/secret.
- [ ] Retrieval được audit và rate-limit.
- [ ] Plaintext chỉ xuất hiện trong memory trong thời gian ngắn.
- [ ] Rotation/re-encryption/backup retention được xác định.

### Migration và incident

- [ ] Inventory mọi raw token stores/copies.
- [ ] Freeze raw writes trước backfill.
- [ ] Verifier backfill có batch/checkpoint/unique constraints.
- [ ] Legacy read path có deadline và metric.
- [ ] Drop raw columns sau compatibility checks.
- [ ] Replicas/PITR/backups/exports/CI artifacts được đánh giá.
- [ ] Nếu có exposure, revoke/rotate theo blast radius.
- [ ] Cache invalidation và all-RS deny được xác minh.
- [ ] Rollback không khôi phục plaintext write path.
- [ ] Postmortem có root cause, owner và due date.

## 24. Câu hỏi tự kiểm tra

1. Vì sao opaque token vẫn là secret dù không decode được?
2. Bearer token có semantics gì?
3. Plaintext token storage gồm những bề mặt nào?
4. Database encryption at rest có ngăn app role đọc raw token không?
5. TLS bảo vệ bytes ở đâu và không bảo vệ điều gì?
6. Hash khác encryption như thế nào?
7. HMAC có phải cơ chế mã hóa không?
8. Vì sao HMAC digest vẫn có thể là stable correlation handle?
9. Vì sao token entropy cao có thể dùng HMAC/digest thay password KDF chậm?
10. Vì sao không dùng Math.random hoặc timestamp tạo token?
11. 256-bit random token có nghĩa gì?
12. Token prefix/version có được coi là bằng chứng active không?
13. AS có cần lưu raw token để introspect không?
14. Verifier record cần những metadata nào?
15. Vì sao HMAC key không được lưu cùng database?
16. Vì sao cần key version?
17. Có thể re-HMAC digest cũ khi không còn raw token không?
18. Khi key cũ compromise, cần xử lý tokens thuộc version đó ra sao?
19. Vì sao không dùng SHA256(secret + token) thay HMAC?
20. Khi nào constant-time comparison có ý nghĩa?
21. Khi nào one-way verifier không phù hợp?
22. Envelope encryption giải quyết use case nào?
23. AEAD/AAD/nonce có vai trò gì?
24. Encryption at rest có đủ nếu mọi service đều có decrypt permission không?
25. RS nên cache raw token hay introspection metadata?
26. Vì sao cache HMAC key nên tách khỏi AS verifier key?
27. Cache eviction có revoke token ở AS không?
28. Vì sao cache TTL phải absolute?
29. DPoP/mTLS proof có thể cache chung giữa requests không?
30. Browser localStorage có rủi ro gì?
31. BFF giúp giảm exposure token ở browser ra sao?
32. HttpOnly cookie có ngăn XSS gửi request thay user không?
33. SameSite và CSRF controls có vai trò gì?
34. iOS Keychain và Android Keystore giúp bảo vệ điều gì?
35. Mobile secure storage có loại bỏ device compromise không?
36. Vì sao backend nên ưu tiên workload identity?
37. Token exchange giúp giới hạn audience/scope thế nào?
38. Vì sao không nên đưa token vào message queue?
39. Spring OpaqueTokenIntrospector có nên thêm raw token vào principal không?
40. Những HTTP client loggers nào cần kiểm tra?
41. Migration từ plaintext sang HMAC nên bắt đầu bằng bước nào?
42. Khi nào nên revoke/rotate thay vì chỉ backfill verifier?
43. Vì sao xóa DB row không xóa backup/PITR?
44. Dual-write plaintext có thể trở thành anti-pattern lâu dài thế nào?
45. Làm sao chứng minh không còn legacy reads/writes?
46. Khi nào cần secret manager thay vì DB?
47. Audit vault retrieval nên ghi gì và không ghi gì?
48. Vì sao không log token hash/HMAC để correlate?
49. Những tests nào chứng minh token không bị persist/log?
50. Điều kiện nào cho phép tuyên bố migration hoàn thành?

## 25. Ghi nhớ

**Lưu opaque token dạng plaintext biến nơi lưu trữ thành kho bearer credentials.** Người đọc được raw token có thể sử dụng nó trong phạm vi audience/scope và thời gian hiệu lực cho tới khi revoke hoặc sender binding ngăn replay. “Opaque” chỉ nói về khả năng diễn giải nội dung; nó không làm token mất tính nhạy cảm.

Các nguyên tắc cần giữ:

- AS chỉ cần xác minh token nên ưu tiên lưu keyed verifier, không lưu raw token.
- Token phải có entropy cao từ CSPRNG; HMAC key được bảo vệ ngoài DB và có versioning.
- HMAC/digest không thể đảo ngược; key rotation phải tính từ đầu.
- Nếu cần retrieve token, dùng secret vault/envelope encryption và IAM least privilege.
- RS cache verified introspection metadata tối thiểu; không persist raw token trong principal/log.
- Browser ưu tiên BFF; native mobile dùng Keychain/Keystore; backend dùng workload identity và short-lived credentials.
- TLS, disk encryption, redaction và vault là các lớp khác nhau, không thay thế data minimization.
- Backup, replica, logs, traces, queues, crash dumps và CI artifacts đều nằm trong data lifecycle.
- Nếu token có thể đã bị exfiltrate, backfill HMAC không thu hồi bản sao; đánh giá revoke/rotate theo incident policy.
- Migration chỉ hoàn tất khi raw writes/reads đã dừng, legacy copies được xử lý theo retention và tests chứng minh không có plaintext exposure.

```text
Issue:
  CSPRNG -> raw token returned once
           -> HMAC verifier stored in AS

Introspect:
  RS sends token -> AS computes verifier
                 -> status/expiry/audience/scope checks
                 -> active + minimal metadata

Store for later retrieval only when required:
  secret manager/KMS -> envelope encryption
                     -> least-privilege decrypt
                     -> plaintext only in memory

Never:
  raw token in logs, URLs, metrics, tickets, backups,
  source code, shared Redis values or queue payloads
```

**Hãy lưu bằng chứng để xác minh token, không lưu bản sao có thể dùng lại của credential nếu hệ thống không cần nó.**

### Tài liệu chuẩn và tham khảo

**OAuth và token security:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, clients và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling và token disclosure risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke token và grant-related behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state và metadata response.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security guidance.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession và replay protection.
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819): historical threat model; đọc cùng RFC 9700.

**Secrets, cryptography và platform storage:**

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, rotation và access controls.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption/storage design.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session ID protection/lifecycle.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser storage và localStorage risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM authenticated encryption.
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain_services): iOS/macOS credential storage.
- [Android Keystore System](https://developer.android.com/privacy-and-security/keystore): Android key protection.
- [OWASP Mobile Application Security](https://mas.owasp.org/): mobile storage and app security.

**Framework và observability:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal/SecurityContext handling.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration sources and secret handling considerations.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): avoid sensitive attributes in telemetry.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization and token misuse risks.

*Các token, keys, schemas, JSON, endpoints và code snippets là ví dụ synthetic. Cần đối chiếu Java/Spring/DB/KMS versions, AS token format, HMAC key lifecycle và browser/mobile architecture thực tế. Bài STEP 4 chỉ soạn học liệu; không khẳng định đã chạy tests, migration hoặc Content QA chuyên môn ở STEP 6.*

