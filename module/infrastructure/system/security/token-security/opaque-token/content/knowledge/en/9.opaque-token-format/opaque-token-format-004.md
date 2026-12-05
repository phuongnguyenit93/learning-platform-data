# Character Set

In the **Opaque Token Format** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains the **character set** of opaque access tokens in OAuth 2.0: which characters a token string may contain, why many systems choose **Base64url**, how to represent tokens consistently across HTTP headers, JSON, and URL-encoded forms, and the pitfalls when parsers or storage systems alter the token string.

The lesson focuses on an often-confused point: **an opaque token has no mandatory claim structure for the client or Resource Server to read, yet the string used as a bearer token must still obey the syntax rules of how it is carried over HTTP**. Character set, length, and encoding affect interoperability; **entropy, secret protection, validity verification, and authorization** determine most of the security.

After this lesson, you will be able to:

- Distinguish "opaque" from "arbitrary character string".
- Recognize the `b64token` syntax per RFC 6750 and the Base64url character set.
- Generate tokens with a CSPRNG and encode them into safe ASCII while preserving entropy.
- Transmit and receive tokens via `Authorization: Bearer` or introspection forms without altering the token value.
- Design tests for case-sensitivity, padding, URL encoding, Unicode, and improper normalization bugs.

## 1. What does "character set" mean in the context of opaque tokens?

**Character set** is the set of characters permitted to appear in the **wire string form** of an access token. It is not identical to the random binary data used to generate the token.

For example, the Authorization Server (AS) may start from 32 cryptographically random bytes. The AS then encodes those bytes into a Base64url string consisting of Latin letters, digits, `-`, and `_`. The OAuth client receives the string, and when calling the API places that exact string in the Bearer header.

```text
32 byte bí mật do CSPRNG sinh ra
          |
          v
Mã hóa Base64url không padding
          |
          v
Chuỗi ASCII có thể vận chuyển trong HTTP
          |
          v
OAuth client lưu và gửi nguyên giá trị
          |
          v
Resource Server chuyển token đến AS để introspect
```

Opaque indicates that **the semantics and internal structure of a token are not a contract for the client or RS to interpret on their own**. It does not imply that a token must be a binary string, a fixed format, or a character sequence of a single standardized length.

An opaque token may carry a prefix for the AS to recognize a version/store, yet that prefix is not proof of identity or access rights. The secret portion still needs to be generated with sufficiently strong randomness.

### Four distinct concepts

| Concept | Question answered | Example |
| --- | --- | --- |
| **Entropy** | How hard is the token to guess? | 32 CSPRNG bytes correspond to 256 bits of entropy |
| **Encoding** | How are bytes turned into a string? | Base64url, hexadecimal |
| **Character set / syntax** | Which characters may appear in the string in transit? | ASCII following Bearer syntax |
| **Token semantics** | Who is the token for, what scopes does it have, and is it valid? | AS verifies and returns metadata via introspection |

**A long token made entirely of valid characters can still be very weak** if created from sequence numbers, timestamps, or an insecure random generator. Conversely, a high-entropy token whose encoding is mangled by an application may be rejected or mis-looked-up by the RS.

## 2. Does OAuth 2.0 mandate a single alphabet for opaque tokens?

**There is no single mandatory "opaque token" alphabet for every usage.** RFC 6749 describes an access token as a credential issued to a client and does not require the client to know its internal structure. However, when an access token is used under **OAuth 2.0 Bearer Token Usage**, RFC 6750 defines the token syntax for use in the HTTP Authorization header.

According to **RFC 6750, Section 2.1**, a bearer token value uses the ABNF syntax:

```abnf
b64token = 1*( ALPHA / DIGIT /
               "-" / "." / "_" / "~" / "+" / "/" ) *"="
credentials = "Bearer" 1*SP b64token
```

Meaning:

- `ALPHA` consists of ASCII letters `A–Z` and `a–z`; `DIGIT` consists of `0–9`.
- Additional characters allowed in the body are `-`, `.`, `_`, `~`, `+`, and `/`.
- If `=` signs are present, they may only appear **at the end** per the `*"="` part of the grammar.
- Preceding the token is the authentication scheme `Bearer` and at least one space.
- The HTTP authentication scheme name is **case-insensitive**; **the token value is case-sensitive** and must be preserved intact.

**The name `b64token` does not mean the RS must Base64-decode the token content.** It is a *syntax* rule for a credential in the bearer scheme. The AS can issue an opaque token containing `.` or `~` characters even if that string is not standard Base64 data. The RS should not infer format solely from the grammar name.

Some examples **checking syntax only**, not valid tokens issued by an AS:

| Token value | Matches character portion of `b64token`? | Notes |
| --- | --- | --- |
| `aBc123_-` | Yes | Letters, digits, and URL-safe characters |
| `Ab+1/_==` | Yes | `+`, `/`, and trailing `=` signs are allowed |
| `a.b.c` | Yes | Dots are valid; one cannot conclude from them that the token is a JWT |
| `a~b-9` | Yes | `~` is valid |
| `a=b` | No | `=` appears in the middle of the string |
| `ab cd` | No | Space inside the token |
| `café` | No | Character `é` does not belong to this Bearer alphabet |
| `ab%2Fcd` | No | `%` is a URL-encoding character, not part of `b64token` |

Valid syntax **does not prove** the AS issued that token. Only the AS or a trusted verification mechanism can confirm validity status.

## 3. Why is unpadded Base64url usually preferred?

A common issuance approach is generating **random bytes** and encoding them into **unpadded Base64url**. The Base64url alphabet is:

```text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
abcdefghijklmnopqrstuvwxyz
0123456789-_
```

It uses exactly 64 characters: uppercase/lowercase Latin letters, digits, `-`, and `_`. Compared with traditional Base64:

| Characteristic | Traditional Base64 | Base64url |
| --- | --- | --- |
| Character for value 62 | `+` | `-` |
| Character for value 63 | `/` | `_` |
| Padding | Usually has trailing `=` | Allowed, though tokens usually omit padding |
| Fits RFC 6750 bearer form | Yes, if the string satisfies the grammar | Yes |
| Use in `application/x-www-form-urlencoded` | `+` must be percent-encoded to avoid being parsed as a space | Fewer characters needing escaping |
| Use in URL paths | `/` can be interpreted as a path separator | Less friction with path syntax, though **bearer tokens should not be sent in URLs** |

Base64url **is not a security encryption algorithm or encryption**. Anyone holding the string can Base64url-decode it back into the original bytes. Secrecy comes from **the unpredictability of the token**, TLS, and credential protection practices.

### Example encoding bytes into a string

```text
Dữ liệu đầu vào: 32 byte CSPRNG
Encoding:        Base64url không padding
Kết quả:         43 ký tự ASCII
Entropy:         vẫn là 256 bit nếu 32 byte ban đầu ngẫu nhiên đều
```

Illustrative example of a 43-character Base64url string:

```text
8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA
```

This is an **illustrative string**, not for use as a real token. From 32 random bytes, unpadded Base64url produces 43 characters; the last character carries only the remaining bits of the byte group, so you must not mechanically compute `43 × 6 = 258 bit` to conclude the token has 258 bits of entropy.

### Comparing representations of 32 random bytes

| Encoding | Typical character count | Characteristics |
| --- | ---: | --- |
| Unpadded Base64url | 43 | Short, alphabet friendly to HTTP and many processing layers |
| Traditional Base64 with padding | 44 | Uses `+`, `/`, and `=`; must be properly escaped when sent as a form |
| Hexadecimal | 64 | Easy to inspect, uses only `0–9a–f`, but longer |

For the same 32 random bytes, **encoding neither increases nor decreases the original entropy** if encoded properly without information loss. The choice is usually based on length, compatibility, and avoiding string-handling errors.

## 4. String length and security level are not the same thing

Suppose the AS generates a token like this:

```text
token = "user-" + client_id + "-" + current_timestamp
```

This token may be long and contain only valid characters, yet an outsider can **predict** most or all of it. This is an insecure choice for a bearer token.

An AS should use a **cryptographically secure pseudorandom number generator (CSPRNG)** to generate secret data. For instance, 16 bytes (128 bits) and 32 bytes (256 bits) can both produce valid strings; 32 bytes is a strong, easy-to-implement choice commonly used for new tokens.

| Token source | Unpadded Base64url encoded length | Entropy when source is uniformly random |
| --- | ---: | ---: |
| 16 CSPRNG bytes | 22 characters | 128 bits |
| 24 CSPRNG bytes | 32 characters | 192 bits |
| 32 CSPRNG bytes | 43 characters | 256 bits |

**There is no fixed 43-character length mandated by OAuth.** That is a consequence of designing with 32 CSPRNG bytes + unpadded Base64url. Another AS may use a different length, prefix, or custom reference format.

Some notes:

1. Avoid `Math.random()`, ordinary pseudorandom number generators, or predictable algorithms.
2. Do not use sequential IDs, timestamps, or emails/email hashes as the primary secret part.
3. If selecting random characters manually from an alphabet, avoid modulo operations that cause **skewed distribution** when the source size is not divisible by the alphabet size. Generating CSPRNG bytes and using Base64url is simpler and less error-prone.
4. Do not arbitrarily truncate the string after encoding; truncation reduces usable security bits.
5. If there is a prefix such as `ot_` or `v2_`, use it solely as an internal routing/version hint; the secret portion behind it must still have sufficient entropy. The RS must not trust a prefix as proof of a valid token.

## 5. Example generating an opaque token with a CSPRNG

TypeScript example on Node.js, using the standard crypto library to create a token and a one-way lookup key.

```typescript
import { randomBytes, createHmac } from "node:crypto";

type IssuedSecret = {
  rawToken: string;
  lookupId: string;
};

// lookupKey là khóa bí mật lấy từ hệ thống quản lý secret.
// Việc cấp quyền, lưu DB và gửi response được thực hiện ở lớp khác.
function generateOpaqueToken(lookupKey: Buffer): IssuedSecret {
  if (lookupKey.length < 32) {
    throw new Error("HMAC lookup key không đủ độ dài");
  }

  const rawToken = randomBytes(32).toString("base64url");
  const lookupId = createHmac("sha256", lookupKey)
    .update(rawToken, "ascii")
    .digest("hex");

  return { rawToken, lookupId };
}
```

In a full implementation, the AS can:

1. Authenticate the OAuth grant and client per policy, and determine scope/audience/lifetime.
2. Generate `rawToken` with a CSPRNG and compute `lookupId`.
3. Write `lookupId` along with metadata such as `client_id`, `scope`, `audience`, `expires_at`, and revocation status to the token store.
4. Return `rawToken` to the OAuth client via a secure token response only **after the record is verifiable** per the system's consistency contract.
5. When the RS calls introspection, the AS recomputes `lookupId` from the received token string and looks up the record.

**HMAC is not an OAuth requirement**; it is a way to limit storing raw bearer tokens in the store. The HMAC key must be protected, synchronized across AS instances needing to perform lookups, and have a rotation plan. Returning `rawToken` from the function **does not mean** raw tokens may be written to console or logs.

### Stability of token comparison

Because a token acts as a secret credential, the system must never automatically:

- Convert the token to lowercase or uppercase.
- Strip arbitrary whitespace inside the token.
- Unicode-normalize the token and use the transformed string for lookup.
- Arbitrarily replace `+` with a space or `/` with `_`.
- Strip trailing `=` if it is part of the actual token issued by the AS, unless the AS explicitly defines a canonical form from the outset.

For example, `AbC123` and `abc123` are **two different values**, even though HTTP's `Bearer` authentication scheme is case-insensitive. Transforming the string before lookup can cause false rejections or create unintended equivalent values.

## 6. Passing tokens in the HTTP Authorization header

The client sends the access token to the Resource Server (RS):

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer 8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA
Accept: application/json
```

The RS must distinguish:

- The **scheme** part is `Bearer`: HTTP authentication schemes may be written with varying case, e.g., `bearer`.
- The **credential value** part is the opaque token: must be preserved character-for-character, case-sensitively.
- The space between scheme and credential is **header syntax**, not part of the token.
- The token itself contains no spaces, tabs, newlines, or control characters under the `b64token` grammar.

### Do not add quotes or auto-URL-decode tokens in headers

Two different cases:

```http
# Ví dụ hợp lệ về cấu trúc
Authorization: Bearer Ab+1/_==

# Ví dụ không đúng cú pháp bearer token theo RFC 6750
Authorization: Bearer "Ab+1/_=="
```

Double quotes **do not belong to the `b64token` character set**. Similarly, the RS must not automatically convert a string like `Ab%2B1%2F_%3D%3D` in the Authorization header into another value. The `%` character is not permitted in `b64token`; URL encoding only makes sense in another **transport context** that has percent-decoding rules.

### Unicode and invisible characters

The following examples do not conform to bearer token header syntax:

```text
Bearer café               # chữ é không thuộc ALPHA ASCII
Bearer abc def            # dấu cách trong token
Bearer abc<TAB>def        # tab nằm giữa token
Bearer abc<NEWLINE>def    # newline, nguy cơ header injection
Bearer abc\u200Bdef       # zero-width space trong token
```

The last line illustrates a string containing the Unicode character U+200B; **do not treat the six-character sequence `\u200B` in HTTP as an escape sequence to auto-decode**.

Software should **reject syntactically invalid tokens**, rather than trying to "fix" tokens by trimming arbitrarily, stripping invisible characters, or normalizing Unicode.

## 7. Bearer parser: checking syntax without guessing content

A parser can check credential form before passing it to introspection. TypeScript example:

```typescript
const bearerCredentialPattern =
  /^[Bb][Ee][Aa][Rr][Ee][Rr] +([A-Za-z0-9._~+\/-]+={0,})$/;

function parseBearerAuthorization(
  authorization: string | undefined
): string | null {
  if (authorization === undefined) return null;

  const match = bearerCredentialPattern.exec(authorization);
  if (!match) return null;

  // Giữ nguyên chính xác giá trị đã nhận; không lower-case,
  // Base64-decode, URL-decode hay Unicode-normalize token.
  return match[1];
}
```

The expression above checks the character set corresponding to `b64token`. The `[Bb][Ee][Aa][Rr][Ee][Rr]` part allows case variation in the `Bearer` scheme, while the token part is checked against ASCII and **left untransformed**.

This is a **local parser example**, not handling all HTTP security cases:

- **Duplicate or conflicting Authorization headers** must be rejected at the web server/framework layer before they are merged into an ambiguous string.
- Header/token sizes must be bounded, HTTP whitespace handled per infrastructure contract, and multiple simultaneous bearer transport methods disallowed.
- A token being **syntactically valid** does not prove `active: true`. The RS must still introspect with a trusted AS.
- The AS and RS should agree on the issued token profile. If the AS intentionally uses a narrower character set than unpadded Base64url, the RS can enforce the matching policy when certain of the contract, yet **must never transform a token to "coerce" it into that narrower form**.

### Do not use dots to guess a JWT

A `part1.part2.part3` string with dots can match Bearer syntax. Dots **do not guarantee** it is a JWT, and an opaque token can look like a JWT without containing trusted claims.

The RS must apply the **configured verification mechanism**. If the AS issues opaque tokens, the RS introspects; it does not split three segments and read their content like a JWT. If the API accepts JWT access tokens under a separate profile, the RS must verify signatures and claims per contract, including issuer, audience, expiry, and algorithm.

## 8. Character set in JSON token responses

When the AS issues tokens via the OAuth token endpoint, the response is usually JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Here, the access token is a **JSON string value**. Base64url uses ASCII characters needing no special JSON escaping, reducing serialization or deserialization errors.

The client must use the value after the JSON parser decodes the string **exactly once**, without altering case or turning the token into a URL. If the AS selects another valid token format in JSON that is incompatible with what the RS expects in the HTTP Bearer header, the entire integration can fail. Therefore, **issuance format and transport method must be designed together**.

Do not confuse:

- `scope` is metadata granted by the AS per permissions; not something the client is allowed to insert into an opaque token.
- `expires_in` is token lifetime; it has no syntactic meaning inside the token string.
- `token_type=Bearer` specifies how the credential is used; it does not require the token to be a JWT or contain claims.

If the response includes a refresh token, that is a **different credential**, with its own protection rules and lifecycle. Do not assume every refresh token shares the exact same character set/internal profile as the access token.

## 9. Passing tokens via `application/x-www-form-urlencoded` during introspection

Unlike the Authorization header, **RFC 7662 token introspection** accepts the `token` parameter in an `application/x-www-form-urlencoded` request body. Here, **percent-encoding** rules matter.

For example, suppose the issued original token is:

```text
Ab+1/_==
```

The token above only illustrates **characters** and has very low entropy; never use it as a real credential.

When the RS sends the token to the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token
```

In the form body:

- The `+` character must be represented as `%2B` to preserve the plus sign; if sent as a bare `+`, a form parser can interpret it as a space.
- The `/` character can be percent-encoded as `%2F`.
- The `=` signs belonging to the **token value** are encoded as `%3D` to prevent delimiter-handling bugs in applications.
- The AS uses a standard form decoder to recover the **exact** string `Ab+1/_==`, and only then looks up the token.

TypeScript example:

```typescript
const opaqueToken = "Ab+1/_=="; // Chỉ minh họa cú pháp

const body = new URLSearchParams({
  token: opaqueToken,
  token_type_hint: "access_token",
});

const encoded = body.toString();
// "token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token"
```

**Do not manually concatenate `"token=" + token`** if a token could contain `+`, `&`, or other form-data special characters. Use a standard form-encoding library. In the RFC 6750 example, `&` is not part of bearer token syntax, yet the rule against manually concatenating data into forms remains valuable in general.

When the AS receives the introspection request, the form parser has already decoded the parameters. If the application runs `decodeURIComponent` again or turns `+` into a space a second time, the token can be altered. **Decode exactly once per send/receive context.**

### Why is Base64url convenient here?

Unpadded Base64url contains only letters, digits, `-`, and `_`, so it generally avoids confusing `+` with a space. However, it **must still go through a standard form encoder**; choosing a convenient alphabet does not replace handling data according to Content-Type.

## 10. Matching the "original token" across multiple system layers

The same token may pass through:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant C as OAuth Client
    participant GW as API Gateway
    participant RS as Resource Server
    participant I as AS Introspection Endpoint

    AS-->>C: access_token trong JSON response
    C->>GW: Authorization: Bearer <token gốc>
    GW->>RS: Chuyển đúng credential sau kiểm tra gateway
    RS->>RS: Parse Bearer, không sửa token
    RS->>I: Form-encode token để introspect
    I->>I: Form-decode một lần, tra trạng thái token
    I-->>RS: active + metadata được phép
    RS->>RS: Kiểm tra audience, scope, quyền tài nguyên
```

Layers such as reverse proxies, API gateways, service meshes, HTTP clients, and token stores must agree on the **exact token being compared**. Unintended transformations often cause hard-to-trace failures:

| Processing layer | Common mistake | Consequence |
| --- | --- | --- |
| Client | Lowercasing or trimming the token | Token no longer matches the value issued by AS |
| Reverse proxy | Merging/combining Authorization headers | RS receives an ambiguous or wrong credential |
| Framework | Stripping quotes or decoding in the wrong context | Wrong token, sometimes creating discrepancies across layers |
| Form encoder | Sending `+` as a raw character | AS may receive a space |
| Introspection handler | Percent-decoding twice | Token gets altered or causes parser errors |
| Database | Comparing with a case-insensitive collation | Fails to guarantee exact credential matching |
| Cache | Using raw token as a visible key | Credential may leak in logs/metrics/monitoring |
| Monitoring | Logging the entire Authorization header | Token gets copied and reused |

### Storing tokens in a database: byte-exact matching

If the AS directly stores token strings, an appropriate comparison must be used to maintain an **exact match**, avoiding case-insensitive collations or automatic whitespace trimming.

Another approach is computing an **HMAC of the original token** and storing the lookup key as bytes or hex, under a design with key management. This controls matching behavior and reduces the risk of raw tokens leaking upon store access.

The RS can also use `HMAC(cache_secret, token)` to generate cache keys for introspection results, rather than placing bearer tokens directly into Redis keys or metrics. The cache key should additionally bind issuer/AS, Resource Server, and appropriate policy context.

## 11. Character set and security: distinguishing properly

### 11.1. A safe alphabet does not guarantee a safe token

Two tokens:

```text
A: 0000000000000000000000000000000000000000000
B: <43 ký tự Base64url từ 32 byte CSPRNG>
```

Both may satisfy Base64url syntax and have the same length; token A is immediately predictable, while token B is hard to guess if the CSPRNG and issuance process are implemented properly.

Do not use criteria like "token is longer than 32 characters", "has special characters", or "looks like a JWT" as substitutes for checking entropy or token generation source.

### 11.2. Base64url does not hide content

If the AS places readable information in a string and merely Base64url-encodes it:

```text
"sub=user123;scope=admin"
          |
          v
Base64url encode
```

then any recipient can decode the content. **Encoding is neither encryption nor a signature.** If using a self-contained string, appropriate cryptographic protections for the token format must be applied (e.g., a JWT with a verified signature).

A randomly generated reference opaque token typically has no need to carry scope, subject, or audience directly. That metadata stays at the AS and is provided to the RS via a verification mechanism such as introspection.

### 11.3. A bearer token is still a sensitive credential

Even if a token uses only "URL-safe" characters, it remains a **bearer credential**. If leaked via logs, URLs, screenshots, clipboards, or browser extensions, an attacker can attempt to use the token within its validity window.

Therefore:

- Do not pass bearer tokens in query parameters simply because Base64url "needs no escaping".
- Use HTTPS and enforce trust boundaries between client, gateway, RS, and AS.
- Set minimal TTL, scope, and audience based on risk.
- Protect caches/backups and restrict log access.
- Consider sender-constrained tokens like mTLS-bound access tokens or DPoP if the AS, client, and RS support them consistently.
- Have a revocation mechanism and observe the time it takes for a token to become invalid at the RS.

**Character set reduces transmission errors; it does not replace the security layers listed above.**

## 12. When does the Resource Server need to reject a token?

The RS must **separate syntax checks from validity and permission checks**.

### 12.1. Syntax check

The RS verifies that the request uses a supported bearer method, headers do not conflict, and the token falls within the contracted character set/input limits without control characters.

If a token is malformed, the RS can reject early without sending invalid requests to the AS. This reduces load and prevents data-handling errors. Invalid tokens should not be logged in raw form.

### 12.2. Validity check via introspection

A token with valid syntax that was not issued by the AS is still **invalid**. The RS sends the token verbatim to the AS via introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<form-encoded-opaque-token>&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Or for a revoked, expired, or nonexistent token:

```json
{"active": false}
```

HTTP `200` with `active: false` means the introspection request was processed successfully, **yet the token is inactive**. The RS must not treat this result as "token valid because HTTP 200 was received".

Network errors, timeouts, HTTP `5xx`, or the RS failing its own authentication at the introspection endpoint mean **unable to verify**, not `active: true`. Without a valid cached result, the RS should **fail closed** and return a temporary error per the API contract.

### 12.3. Checking audience, scope, and resources

Even when `active: true`, the RS must still check:

1. `aud` matches the API being protected.
2. `scope` contains the permission the endpoint requires, matched per individual scope rather than substring search.
3. The subject or OAuth client is authorized to access the specific record, tenant, and operation.
4. Additional constraints such as lifetime or sender constraints per contract.

**A token with a flawless character set has no authority beyond audience/scope.** The RS must treat the token as a credential requiring verification, not as "a valid-looking string is enough".

## 13. Caching: keeping the exact string and right context

The RS often caches introspection responses to reduce latency. In caching, character set handling mistakes can cause two kinds of incidents:

- **Key collision/mismatch:** clients have case-sensitive tokens, yet the cache or database uses case-insensitive matching.
- **Key exposure:** raw bearer tokens appear in Redis keys, cache hit/miss logs, or tracing.

An illustrative cache key:

```text
introspection_cache_key =
    issuer_id
    + ":" + resource_server_id
    + ":" + policy_version
    + ":" + hex(HMAC_SHA256(cache_key_secret, raw_token))
```

HMAC ensures the derived cache key is stable from the original string and unlikely to expose the credential from viewing the key alone, provided the cache secret is protected. Cached metadata still needs restricted access permissions and a TTL.

For tokens with `exp` in introspection, the positive result TTL must not exceed the token's remaining lifetime or the configured TTL cap. If a token is revoked while cached as active, the RS **may continue using the stale result** until TTL expires or invalidation arrives. Choose short TTLs for sensitive endpoints, define revocation latency limits, and monitor this behavior.

**Never turn an introspection failure into an active cache entry.** Performance caching must never become a way to allow access when the AS loses connectivity.

## 14. Checklist for testing character sets end-to-end across the system

The cases below are **syntax test data**, not real credentials. Testing should run from client to RS and from RS to AS, especially through proxies, frameworks, form encoders, and token stores.

| Scenario | Expectation |
| --- | --- |
| Unpadded Base64url token issued by AS | String passes intact; RS introspects and enforces permissions |
| Traditional Base64 token with `+`, `/`, trailing `=` | Bearer header is parsed properly; introspection form is percent-encoded |
| Token containing `.` or `~` | Does not falsely infer JWT or error if contract accepts that Bearer syntax |
| Token `AbC123` vs `abc123` | Two distinct tokens; not lowercased |
| Token with `=` in the middle of the string | Fails `b64token` syntax |
| Token with spaces/tabs/newlines in the middle | Rejected, not "fixed" |
| Token with non-ASCII Unicode characters | Rejected per current Bearer syntax |
| Header `Bearer "abc"` containing quotes | Rejected per `b64token` syntax |
| Header containing percent-encoded token `ab%2Fcd` | Does not auto-URL-decode header; rejected if invalid syntax |
| Form sends unencoded `+` sign | Mismatch detected: AS receives space; fix encoder |
| Form sends standard `%2B` | AS recovers exact `+` sign after one decode |
| Parser percent-decodes twice | Test detects and removes duplicate decoding |
| Duplicate/conflicting Authorization headers | Rejected before business processing |
| Character-valid token unknown to AS | Introspection `active: false`; RS rejects |
| Active token, wrong API audience | RS rejects |
| Active token, right scope but wrong tenant | RS rejects per object-level policy |
| AS timeout, no valid cache | RS blocks request; returns temporary error |
| Token revoked while RS has active cache | Respects designed TTL/invalidation window |
| 32 CSPRNG bytes Base64url-encoded | 43-character unpadded string, parses/looks up successfully |

### Example property test for the token generator

For a function issuing unpadded Base64url tokens from 32 random bytes, **structural properties** can be checked:

```typescript
import { randomBytes } from "node:crypto";

function createToken(): string {
  return randomBytes(32).toString("base64url");
}

const token = createToken();

if (token.length !== 43) throw new Error("Sai độ dài");
if (!/^[A-Za-z0-9_-]+$/.test(token)) {
  throw new Error("Không đúng Base64url không padding");
}
if (Buffer.from(token, "base64url").length !== 32) {
  throw new Error("Sai dữ liệu đầu vào sau giải mã");
}
```

This is a **structural and round-trip check**, **not proof from a single sample that the CSPRNG is secure enough**. Use the platform's standard cryptography library rather than building a custom random generator. Testing that "one million tokens are all distinct" can catch gross bugs, yet does not replace reviewing the entropy source and threat model.

### Example test comparing header with introspection

```text
AS cấp raw_token = Ab+1/_==                (ví dụ cú pháp)
Client gửi header = Bearer Ab+1/_==
RS parse raw_token = Ab+1/_==
RS form-encode = token=Ab%2B1%2F_%3D%3D
AS form-decode = Ab+1/_==
AS so khớp lookup ID trên giá trị gốc, không tự đổi case/padding
```

If any step returns a different value, fix the corresponding encoding layer. Do not apply a "quick fix" by having the AS try multiple token variants, as that blurs credential identity boundaries.

## 15. Design decisions that should be specified in the AS–RS contract

A good integration contract should specify:

1. **Issued token format:** e.g., opaque reference token, unpadded Base64url from 32 random bytes; whether a prefix exists.
2. **Transport method:** `Authorization: Bearer` at the RS, `application/x-www-form-urlencoded` to the introspection endpoint.
3. **Case sensitivity:** the token is an exact string, never normalized; the authentication scheme may be compared case-insensitively.
4. **Length limits:** reasonable limits aligned across AS, proxy, and RS; do not hard-assume every token is 43 characters if the AS can use other formats.
5. **Error definitions:** malformed tokens are rejected at the RS; inactive tokens receive `active: false`; introspection failures are handled separately.
6. **Storage and caching:** lookup keys, HMAC/secret rotation, exact matching, TTL, and invalidation.
7. **Authorization:** audience, scope, subject, tenant, and object-level policy; never infer permissions from characters inside the token.
8. **Observability:** log only appropriate audit IDs/fingerprints, never raw access tokens.
9. **Version changes:** when the AS changes alphabet/length, coordinate compatibility testing across clients, RSs, and gateways before rollout.

In particular, **token length should not be hardcoded in the RS** if the RS needs to support multiple issuers or multiple token versions. Format checking at the RS only helps filter bad requests; the AS remains the source of validity verification.

## 16. Practical scenario: plus-sign bug causing tokens to stop working

A system has Inventory Worker as the OAuth client, Reports API as the Resource Server, and the AS issues an opaque access token:

```text
Token được cấp:  Ab+1/_==
Token trong API header:  Ab+1/_==
```

The RS receives the token intact. However, a developer builds the introspection body via string concatenation:

```typescript
// Sai nếu token chứa dấu cộng hoặc ký tự điều khiển cú pháp form:
const body = "token=" + rawToken + "&token_type_hint=access_token";
```

The resulting body is:

```text
token=Ab+1/_==&token_type_hint=access_token
```

When the AS parses `application/x-www-form-urlencoded`, `+` can turn into a space. The AS looks up the wrong key and returns `active: false`. The RS assumes the newly issued token is no longer active.

**Fix:** use URLSearchParams or a standard form encoder:

```typescript
const body = new URLSearchParams({
  token: rawToken,
  token_type_hint: "access_token",
}).toString();
```

Result:

```text
token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token
```

The AS decodes once to the exact original token. For new systems, specifying that issued opaque tokens always use **unpadded Base64url** reduces `+` bugs, yet **form encoding must still be done properly**.

### Lessons from the incident

- Character set of the **issued form** and encoding of the **transport context** must be designed together.
- Do not modify tokens when parsing, comparing, or caching.
- Do not lump "syntactically invalid token" and "revoked token" into one internal error while ignoring the root cause.
- Never allow requests just because introspection failed; find and fix the transport/lookup bug.
- Keep audience, scope, and resource permission checks in place even after introspection works properly.

## 17. Key takeaway

The **character set of an opaque token** is how the credential is represented so systems can transmit and receive it consistently. When using bearer tokens over HTTP, **RFC 6750** specifies the `b64token` syntax with ASCII letters, digits, and certain special characters; **unpadded Base64url** is a common issuance choice because it is short, transport-friendly, and avoids many issues with `+`, `/`, and `=`.

**Do not infer security from string appearance.** Generate bytes with a CSPRNG, encode without losing entropy, do not normalize tokens after issuance, percent-encode properly when putting them in forms, and protect credentials from logs/URLs. The Resource Server still needs **introspection** to verify opaque token validity, and then checks **scope, audience, lifetime, revocation**, and **resource permissions**. Cache with explicit TTLs and handle AS failures on the principle of never granting access without valid verification proof.

### Reference standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, token responses, and OAuth grants.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `b64token` syntax and bearer token transport.
- [RFC 4648 — The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64, Base64url, padding, and byte representation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): sending tokens in forms and verifying metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding tokens to audiences/resources.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): recommendations for securing access tokens and OAuth flows.
