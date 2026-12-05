# Random Token Strings

> **Chapter:** Opaque Token Format  
> **Lesson:** Random Token Strings  
> **Context:** OAuth 2.0 using opaque access tokens; the Resource Server verifies via Token Introspection and enforces scope, audience, expiration, and authorization policies.  
> **Objective:** Understand why reference access tokens are usually random strings; how to generate them with a cryptographic random number generator, represent, and store them securely; and evaluate entropy, guessing/collision probabilities, leakage, revocation, and fault tolerance.

## 1. What is a random token string?

In OAuth 2.0, an **access token** is a credential that a client uses to access protected resources at a Resource Server (RS). The client receives a token issued by the Authorization Server (AS) and presents the token to the API. With an **opaque access token**, the client should not decode or infer permissions from the characters in the token: this value is treated as a secret with no public structure for the client.

A common implementation is a **reference token**: the AS generates a high-entropy random string, stores the corresponding metadata/state, and uses that string itself (or a lookup identifier securely derived from it) to find the record. The token string acts as a **secret handle**; it does not need to encode `sub`, `scope`, `aud`, or `exp` itself.

```text
Client nhận:
  access_token = "j9e3uQ...PqK6"      // chuỗi minh họa

AS quản lý trạng thái liên kết:
  client_id     = storefront-web
  subject       = customer-42
  audience      = https://api.example.com/orders
  scopes        = ["orders:read"]
  expires_at    = <thời điểm hết hạn>
  revoked_at    = null

Resource Server:
  Không tự đọc thông tin trên từ giá trị access_token;
  gọi AS /introspect để nhận trạng thái và metadata được phép.
```

Three ideas need to be separated:

- **Opaque** describes how the token is treated by the parties using it: without depending on content structure. Not every opaque token is required to be a reference handle stored in a database.
- **Random reference** describes how the token identifier is generated and bound to state at the AS: using hard-to-guess secret bytes as a handle.
- **Bearer** describes how the credential is presented: anyone possessing a bearer token can attempt to use it, unless other constraints are applied. Therefore, a random token must still be kept secret.

The token value may be long, look chaotic, and lack the dots of a JWT, but **appearance does not prove the token is valid or has sufficient permissions**. The RS's decision must be based on verification from a trusted source.

## 2. Properties a random token string needs to have

A useful opaque bearer access token should satisfy the following properties:

| Property | Security significance | How to achieve |
| --- | --- | --- |
| **Hard to predict** | An attacker cannot deduce the next token from observed tokens | Generate bytes using a CSPRNG, sufficient entropy, without relying on time or sequence numbers |
| **Extremely low collision probability** | Two different token issuances almost never receive the same value | Wide random space, unique index when storing, handling collision events |
| **Does not self-expose metadata** | Looking at the string does not reveal subject, scope, audience, or session | Use a random handle independent of identity/permissions |
| **Safe in transit** | The value can be carried in HTTP Authorization without causing character errors | Encode bytes using unpadded Base64URL or a suitable alphabet |
| **Independent lifecycle** | The AS can expire or revoke a token before expiration | Associate the handle with `exp`, `revoked_at`, grant, audience, and scope metadata |
| **Protected as a credential** | Prevent the token from being stolen and reused | TLS, log restriction, storage security, short lifetime, and sender binding when needed |

A high-entropy token **does not automatically prevent theft**. If a bearer token is leaked through logs, URLs, or a user's machine, an attacker does not need to guess: they already possess the exact value. Therefore, random generation must be combined with controls at every stage of the lifecycle.

## 3. Entropy: measuring unpredictability rather than just length

**Entropy** in the context of token generation expresses how hard it is to predict the secret value. If the AS selects a value uniformly from a space of `2^b` independent possibilities, the token has `b` bits of entropy. The probability of guessing a specific token in just **one random guess** is:

\[
P(\text{correct guess}) = \frac{1}{2^b}.
\]

If an attacker makes `q` independent guesses and `q` is much smaller than `2^b`, the success probability is approximately `q/2^b` for a fixed secret value. In a system with many active tokens, each guess can match **any** token; when estimating risk, one must also factor in the number of active tokens, rate limits, and endpoint scope.

You cannot take **string length** and infer entropy without knowing how it was generated. For example, `"customer-42-20300101"` can be long yet almost predictable. Similarly, applying SHA-256 to a timestamp does not create 256 bits of randomness; a hash function does not increase the entropy of a weak input.

### Byte size and Base64URL

Suppose the AS draws **uniformly random** bytes from a cryptographic random number generator and encodes them with unpadded Base64URL:

| Random bytes | Theoretical entropy | Unpadded Base64URL characters | Notes |
| ---: | ---: | ---: | --- |
| 8 bytes | 64 bits | 11 | Not suitable as a default choice for a large token-issuing system |
| 16 bytes | 128 bits | 22 | Large space if generated properly; evaluate against threat model |
| 24 bytes | 192 bits | 32 | Larger margin |
| **32 bytes** | **256 bits** | **43** | Practical choice with a wide safety margin for opaque reference tokens |
| 48 bytes | 384 bits | 64 | Longer, usually unnecessary without a specific design reason |

**32 cryptographically random bytes** is a useful implementation recommendation, not a mandatory length requirement for every access token under OAuth 2.0. A 43-character Base64URL token generated from 32 bytes has 256 bits of entropy, not `43 × 6 = 258` bits; the final character only carries a fraction of the remaining bits.

### Collision probability (birthday bound)

If `n` tokens are issued, each chosen independently and uniformly in a space of `2^b`, the probability of having **at least one duplicate pair** is approximately:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

when the collision probability is still very small. For example, issuing **one billion** (`10^9`) tokens by independently drawing 128 random bits gives an estimated duplicate pair probability of about `1.47 × 10^-21`. With 64 bits, the linear approximation yields about `2.7%` and a fuller formula is needed because the probability is no longer very small. This is why a sufficiently large random space should be chosen from the start.

**Unpredictability** and **uniqueness** are two related but distinct risks. In implementation, even though the probability is very small, the token store should still have a **unique constraint** on the lookup key and reissue on collision instead of overwriting the old record.

## 4. CSPRNG differs from ordinary random number generators

A **CSPRNG** (*cryptographically secure pseudorandom number generator*) is designed so that its output cannot be feasibly predicted from observed values, provided the entropy source and operating system function properly. Applications should use the runtime/OS cryptographic APIs, such as:

- Node.js: `crypto.randomBytes()` or `crypto.randomFillSync()`.
- Java: `java.security.SecureRandom` configured and used properly.
- Go: `crypto/rand.Reader` or equivalent security APIs.
- Python: `secrets.token_urlsafe()` or `secrets.token_bytes()`.

Avoid using `Math.random()`, random generators meant for simulation, timestamps, UUIDs with unverified entropy sources, hashes of `userId + time`, or incrementing database sequence numbers to create bearer access tokens.

### Node.js token generation example

```javascript
import { randomBytes } from "node:crypto";

// Sinh 32 byte (256 bit) bằng CSPRNG của runtime.
// .toString("base64url") tạo chuỗi URL-safe, bỏ dấu '=' padding.
function generateOpaqueAccessToken() {
  return randomBytes(32).toString("base64url");
}

const accessToken = generateOpaqueAccessToken();
console.log({
  length: accessToken.length, // 43 ký tự với 32 byte
  opaque: true
});

// Không console.log(accessToken) trong môi trường thật.
```

The snippet prints the **length**, not the secret. In production systems, do not log `accessToken`, even when "debugging login errors". You should verify whether your current runtime/library supports `base64url`; in environments that do not support it, use a standard, tested codec instead of cobbling together error-prone transformation functions.

### Java example

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newAccessToken() {
        byte[] random = new byte[32];   // 256 bit
        RNG.nextBytes(random);
        return Base64.getUrlEncoder()
                     .withoutPadding()
                     .encodeToString(random);
    }
}
```

In these examples, the CSPRNG is initialized and maintained by the OS/runtime; do not set a fixed seed like `42` for "reproducibility". If the secure random source is unavailable or the token generation API returns an error, you must **refuse to issue the token**, not automatically fall back to a weak generator.

## 5. Encoding is just a way to represent bytes

A CSPRNG generates **bytes**, whereas HTTP, JSON, and many infrastructure tools need strings with safe characters. A token can be represented using:

| Representation | Structural example | Notes |
| --- | --- | --- |
| Unpadded Base64URL | `[A-Za-z0-9_-]` | Compact, without `+`, `/`, and `=`; commonly chosen |
| Lowercase Hex | `[0-9a-f]` | Easy to inspect, but 32 bytes require 64 characters |
| Base32 | Restricted character set, longer encoded form | Occasionally convenient if humans must type the string, though access tokens usually do not need manual entry |

**Base64URL is not secret encryption or a digital signature.** It only converts bytes into a string; anyone receiving the token can decode it back to the original bytes. Security comes from sufficiently strong randomness, protecting the token, and verifying validity, not from the token "being Base64-encoded".

A variant with a **public prefix** can help operations identify the credential type, for example `at_`:

```text
at_<base64url-32-random-bytes>
```

A prefix is only a routing mark or identification aid; it **contributes no entropy** and must not be used as authentication proof. Nor should the RS be made to guess the token type solely from the prefix; the token type, issuer, and validation policy must come from trusted configuration.

### Should `sub`, `exp`, or `scope` be embedded in the string?

With a random reference token, **no**. The AS can keep metadata in the token store and provide it to the RS via introspection. Putting identity or policy information into the string makes the token easy to analyze, increases coupling to the format, and can leak data; this approach is only appropriate when it is **an explicitly designed, protected, and verified token format**. A structured JWT is another option, but you should not mix JWT claims halfway with a random handle without a clear goal.

## 6. Generating tokens and storing state at the Authorization Server

The Authorization Server is responsible for issuing tokens after verifying a valid client/grant and determining scope, audience, lifetime, and constraints. A random token is a **reference key to an authorization record**, not the entirety of the authorization result.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token Store

    C->>AS: Yêu cầu token theo OAuth grant
    AS->>AS: Xác minh client, grant, scope và resource
    AS->>AS: CSPRNG sinh 32 byte, encode Base64URL
    AS->>AS: Tạo khóa tra cứu bằng HMAC(token)
    AS->>S: Lưu metadata và trạng thái với unique key
    S-->>AS: Commit thành công
    AS-->>C: access_token, token_type, expires_in, scope
```

Example of logical metadata managed by the AS:

```json
{
  "token_lookup_key": "<HMAC-lookup-key>",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "audiences": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "issued_at": 1893492000,
  "expires_at": 1893492900,
  "revoked_at": null,
  "grant_id": "grant-773"
}
```

In the example, `issued_at` and `expires_at` are hypothetical Unix timestamps. **The token store is not required to have these exact columns**; the AS can store them in a database, key-value store, or distributed state service. Nor does OAuth require all opaque tokens to map 1-to-1 to a single data row.

### Why avoid storing raw bearer tokens?

If a database contains all raw tokens and is read without authorization, an attacker can take valid tokens and use them immediately. To reduce the impact, the AS can compute an **HMAC** over the token and store only the HMAC value as the lookup key:

```text
raw_token = Base64URL(CSPRNG(32))
lookup_key = HMAC-SHA256(secret_lookup_key, raw_token)

token_store[lookup_key] -> metadata/trạng thái
```

When receiving a token during introspection, the AS recomputes the HMAC and performs the lookup. The HMAC key is kept outside the database in an appropriate secrets management mechanism. A cryptographic hash of a sufficiently strong random token can also be used as the lookup key, but HMAC adds a layer of protection when the key is held only by the AS.

This method does not replace protecting metadata, backups, and secret keys. **Never return the lookup key to the client as an access token**, nor treat the lookup key as a secret that can independently expand permissions.

### Issuance pseudocode with unique constraint

```javascript
import { randomBytes, createHmac } from "node:crypto";

function tokenLookupKey(rawToken, secretKey) {
  return createHmac("sha256", secretKey)
    .update("oauth2-access-token:", "utf8") // domain separation minh họa
    .update(rawToken, "utf8")
    .digest("hex");
}

async function issueAccessToken({ client, grant, scopes, audience, store, secretKey }) {
  // assume: client/grant đã được xác thực, scopes/audience được phê duyệt.
  const now = Math.floor(Date.now() / 1000);
  const lifetimeSeconds = 900; // ví dụ 15 phút

  for (let attempt = 0; attempt < 3; attempt++) {
    const rawToken = randomBytes(32).toString("base64url");
    const lookupKey = tokenLookupKey(rawToken, secretKey);

    try {
      // insertUnique phải atomic và có unique constraint trên lookupKey.
      await store.insertUnique({
        lookupKey,
        clientId: client.id,
        grantId: grant.id,
        subjectId: grant.subjectId ?? null,
        audiences: [audience],
        scopes,
        issuedAt: now,
        expiresAt: now + lifetimeSeconds,
        revokedAt: null
      });

      // Chỉ trả token sau khi lưu thành công.
      return {
        access_token: rawToken,
        token_type: "Bearer",
        expires_in: lifetimeSeconds,
        scope: scopes.join(" ")
      };
    } catch (error) {
      if (!isUniqueConstraintViolation(error)) throw error;
    }
  }

  throw new Error("Could not generate a unique access token");
}
```

`insertUnique` and `isUniqueConstraintViolation` are hypothetical APIs; this is an **issuance flow model**, not including HTTP implementation, grant type handling, transactions, and client authentication. In production, do not ignore database errors or return the token before committing. If a unique violation occurs despite the tiny probability, generate a **new token value** and retry in a controlled manner; do not overwrite the old token.

With HMAC lookup, **key rotation** needs dedicated design. If `secretKey` is replaced immediately, older still-valid tokens may become unfindable. You can keep key versions during a transition period, include an internal lookup version identifier, or migrate data in a controlled manner; do not store the HMAC key in the same token table and do not bypass verification just to keep the service running.

## 7. How does the Resource Server use random strings?

The token string is placed by the client in `Authorization: Bearer` when calling the API. The RS does not parse its structure to extract scopes or the subject, but sends the token to the AS's trusted introspection endpoint.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant TS as Token Store

    C->>RS: GET /orders/123 + Bearer <opaque-token>
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>TS: HMAC(token) rồi tra cứu
    TS-->>AS: Trạng thái, scope, audience, expiry
    AS-->>RS: active=true + metadata cho phép
    RS->>RS: Kiểm audience, scope, expiry, quyền đơn hàng
    RS-->>C: 200 nếu đủ quyền; nếu không 401/403/404
```

HTTP request to the RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Introspection request sent by the **RS** (example; the specific endpoint is published by the AS and configured on the RS):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

`token_type_hint` is only an **optional hint**; the AS must process the token based on its true state. RFC 7662 requires protecting the introspection endpoint, authenticating the caller, limiting shared information, and using TLS. The RS must not send the token to an introspection address supplied by the client.

When the token is active and the RS is permitted to view metadata, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893492900
}
```

When a token is inactive, does not exist, or the RS does not have permission to know its state, the AS typically returns `{"active": false}` with HTTP `200` for a valid introspection request. **An introspection HTTP 200 does not mean the token is still valid.** `active` is the required field; other metadata is optional in RFC 7662, so the RS and AS must agree on a contract for required fields such as `aud`, `scope`, `exp`, and `iss` when needed by the application.

A string with 256 bits of entropy that the AS cannot find in the token store **grants no access**. Unpredictability is a condition to reduce forgery risk, not a replacement for validity verification.

## 8. Scope, audience, expiry: permissions live outside the token string

Reference tokens usually do not carry permissions in character form. The AS manages the linked metadata, and the RS checks that metadata when processing each request:

| Information | Example | RS check |
| --- | --- | --- |
| **Issuer** | `https://auth.example.com` | Trust only configured AS, verify the issuer matches the contract |
| **Audience** | `https://api.example.com/orders` | Accept only tokens intended for this API |
| **Scope** | `orders:read` | Read endpoints require read scope; write endpoints require corresponding granted scope |
| **Expiry** | `exp` Unix time | Do not use expired tokens, even if cache still holds an old record |
| **Client/subject** | `storefront-web`, `customer-42` | Apply appropriate principal/ownership policies |
| **Grant/revocation** | `revoked_at` or grant status | AS returns inactive when invalidated per policy |
| **Sender binding** (if any) | mTLS certificate data / DPoP key | RS verifies proof of possession of the key/certificate on the current request |

For example, a token may still have `active: true` and scope `orders:read`, yet `GET /payments/123` on the Payments API must be rejected because of the **wrong audience**. Similarly, `GET /orders/123` can be rejected despite matching audience and scope if the order belongs to a different customer.

Do not create a relationship where "longer/shorter token corresponds to larger/smaller permissions", or embed a tenant ID in a token suffix and authorize by slicing the string. All permissions must come from **verified metadata** and business policy, not from string shape.

## 9. Attack surface: token guessing, token collision, token theft

These three scenarios differ and require different measures.

### 9.1. Guessing a valid token

An attacker tries many `Authorization: Bearer ...` strings hoping to hit an active token. A CSPRNG plus a sufficiently large entropy space is the primary defense against prediction; the AS/RS should also rate-limit anomalous requests, monitor for token scanning, and configure abuse detection.

**Rate limits do not replace entropy.** A token generated from a timestamp and username can still be guessed when an attacker knows the inputs. Conversely, a sufficiently random 256-bit token can still leak via logs and require no guessing.

### 9.2. Two tokens accidentally collide

A 128–256-bit space makes collision probability tiny, yet the issuing system must still **prevent duplicates with a unique constraint**. If the same lookup key is generated for two issuances, do not overwrite the old metadata and do not return the second token when the record has not been safely saved. Reissue a new value after detecting a duplicate or fail according to policy.

### 9.3. Stolen token

For example, the token appears in:

- URL query strings, access logs, reverse proxies, or APM tracing.
- XSS-compromised JavaScript, malicious extensions, or memory dumps.
- Screenshots, bug reports, or `curl` commands saved in shell history.
- An exposed raw token store or backup.

When an attacker has the **entire bearer token**, entropy is virtually no longer a barrier. Therefore, HTTPS, limiting storage locations, log controls, minimal scope/audience, reasonable expiry, revocation capability, and considering **sender-constrained tokens** (mTLS or DPoP) when replay risk is high are all needed.

### 9.4. Response timing and side channels

Do not let the API reveal whether a token exists or whom it belongs to simply through detailed errors. Introspection typically returns `active: false` for invalid, expired, revoked, or undisclosed tokens. Minimize unnecessary response differences, rate-limit abuse, and do not return metadata when a token is inactive.

When comparing secret values directly in application code, a timing-leak-resistant comparison method may be needed; however, with the **HMAC lookup key + unique index query** model, what matters is protecting the data store, the lookup key, the introspection endpoint, and log pipelines. Do not treat "constant-time comparison" as a substitute for comprehensive security design.

## 10. Lifetime, revocation, and state freshness

An issued token string is immutable; the linked state at the AS can change. This makes reference tokens suitable for **revocation before expiration** policies, though latency depends on caching and infrastructure consistency.

```text
10:00:00  AS cấp token T (exp=10:30).
10:01:00  RS introspect T -> active=true, cache 20 giây.
10:01:06  AS đánh dấu T revoked.
10:01:10  RS có thể vẫn dùng cache active=true.
10:01:20  Cache hết hạn, RS introspect -> active=false.
10:30:00  T đã quá exp bất kể giá trị chuỗi có thay đổi hay không.
```

This is an example of a **revocation delay window**. If the product requirement is revocation within at most 5 seconds, a 20-second cache without reliable invalidation **does not satisfy it**. When designing, you must account for the token store, AS replicas, internal caches, RS/gateway caches, and event propagation mechanisms.

When the RS caches a valid introspection response with `exp`, the TTL can be bounded by:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Do not let the TTL exceed the remaining lifetime of the token; check `exp` on every request even on a cache hit. Do not cache network errors or HTTP `5xx` responses as `active: true`; do not use expired cache entries to "ride out" an outage unless policy permits it.

**A random string does not expire on its own.** Expiration is determined by the AS/RS from metadata and policy; the token remains the same string until discarded or no longer accepted.

## 11. Fault tolerance and dependencies of random tokens

With the reference token model, the RS usually needs the AS/introspection or a valid cache. If the AS or token store fails, a token seen for the first time cannot be verified. In that case, the safe behavior is **fail closed**: do not grant access without trusted evidence.

| Scenario | Appropriate behavior | Why |
| --- | --- | --- |
| Token does not exist or AS returns `active: false` | `401 invalid_token` at RS | Verified result shows the token is inactive |
| Token is active but wrong audience/expiry | RS rejects, typically `401 invalid_token` | Token is invalid for use at this API |
| Token is active, right audience, but missing scope | `403 insufficient_scope` | Token is valid but lacks permission |
| Token has right scope but wrong owner/tenant | `403` or `404` per policy | Resource-level authorization is a separate check |
| AS timeout / token store error | Usually `503` or an appropriate infrastructure error | Unknown whether the token is active or not |
| AS returns `401` due to invalid RS introspection credentials | RS fails closed, raises an appropriate operational error | Failure of the RS–AS connection, does not prove the client's token is bad |
| Cache is still valid and policy permits use | RS may use cache, still checking expiry/business permissions | Only within the designed window |

To operate well, set finite timeouts for introspection, limit retries, use circuit breakers, maintain redundant AS/token stores, monitor p95/p99 latency, and observe the actual time from revocation until the RS rejects the token. Redundancy levels must fit the API's load and SLA.

## 12. Principles for protecting tokens across system components

A random token is a secret throughout its entire lifecycle. Controls do not live solely inside the AS.

| Handling location | Risk | Measure |
| --- | --- | --- |
| **Authorization Server** | Issuing predictable tokens, logging tokens, plaintext storage | CSPRNG, complete metadata, store lookup hash/HMAC, protect logs/secrets |
| **Client backend/BFF** | Token leakage via logs, application errors, insecure persistent storage | Keep tokens only where needed, proper session management, mask logs |
| **SPA/mobile** | XSS, device compromise, storing tokens in unprotected areas | Environment-appropriate storage design, reduce scope and TTL, protect the app |
| **Gateway/Resource Server** | Tokens slipping into traces/header dumps, wrong cache key | Strip tokens from logs/metrics, controlled caching, verify audience/scope |
| **Introspection endpoint** | Probing tokens and user information | Authenticate RS, authorize queries, rate limit, return only necessary data |
| **Observability/backup** | Credential copies persisting long after token expiration | Redaction, encryption, retention, least-privilege access |

A very effective rule is **never expose the raw access token outside the moment it must be handed to an authorized client**. For tracking data, use a random request ID, internal token ID, or HMAC fingerprint that cannot be presented as a bearer credential.

Do not put tokens in query strings, because URLs routinely enter browser history, referrers, access logs, and analytics systems. Prefer passing them via the `Authorization: Bearer` header over HTTPS per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html).

## 13. Comparing random opaque tokens with JWTs

Both types can serve as OAuth 2.0 access tokens, but their ways of carrying information and being verified differ.

| Criterion | Random opaque reference token | Self-verifying JWT access token |
| --- | --- | --- |
| String received by client | Random secret handle, no readable claim structure | Header/payload/signature structure or another protected form |
| `sub`, `scope`, `aud`, `exp` info | Usually stored at AS and provided via introspection | Usually placed in claims signed by the AS |
| Validity check | RS introspects or uses a trusted lookup mechanism; cacheable | RS verifies signature and claims locally if it has trusted keys |
| Early revocation | AS changes state; delay depends on cache and sync | Requires a denylist/introspection or another mechanism if not waiting for `exp` |
| Metadata visible from string | Usually does not reveal identity/permissions | Standard signed JWT payload is readable; signing is not encryption |
| Operation during AS outage | Depends on cache/verification infrastructure | Can verify locally if keys are available and no extra state lookup is needed |
| Protection focus | Token secrecy, random generation, lookup, and state store | Signature/algorithm/keys, claims, issuer/audience/time, and revocation |

**JWTs can also be introspected or checked statefully; opaque tokens are not required to be stored as a database row.** "Opaque = stateful, JWT = stateless" is only a shorthand for common deployment models. A random token string works well as a handle when the system needs the AS to manage state centrally, while latency, multi-region, and revocation goals determine the backend architecture.

## 14. Design example: Orders API issuing one billion tokens

Suppose an e-commerce platform wants to use opaque access tokens for:

```text
Issuer:             https://auth.example.com
Resource audience:  https://api.example.com/orders
Default scope:      orders:read
Token TTL:          15 phút
Token type:         Bearer
Token format:       Base64URL(CSPRNG(32 bytes))
Lookup storage:     HMAC-SHA256(token) -> metadata
```

The AS performs:

1. Authenticate the client and appropriate grant, and determine scope/audience per policy.
2. Generate 32 random bytes with a CSPRNG, Base64URL-encode into a 43-character string; if there is a public prefix, account for the prefix length separately.
3. Compute the lookup key and **write atomically with a unique constraint**. Do not return the token to the client before the write succeeds.
4. Send `access_token`, `token_type: "Bearer"`, `expires_in: 900` to the client over HTTPS.
5. When the Orders API introspects, the AS looks up the key, checks that the token/grant is still active, and returns allowed metadata; the RS checks audience, scope, time, and order ownership.
6. When the token is revoked, the AS updates the state; caches are invalidated or expire per configured limits.
7. When the AS/token store fails, the RS rejects requests it cannot verify, or uses **still-valid** cached information only when policy permits.

**One billion issued tokens does not mean one billion simultaneously active tokens.** The risk of successfully guessing a token also depends on the number of currently accepted tokens, TTL, attempt count, and credential leaks from other sources; meanwhile, collision probability during generation depends on **the total number of tokens generated within the considered random space**. These two problems must be evaluated separately.

With 32 random bytes, the space is wide enough that collision and guessing probabilities are extremely small under a uniform selection model. Even so, the system still needs unique constraints, rate limits, monitoring, authorization checks, log protection, and revocation capability: high entropy does not automatically fix operational mistakes or authorization bugs.

## 15. Common implementation mistakes

### Using predictable values

```javascript
// Sai: Math.random không phải CSPRNG phù hợp để sinh bearer token.
const token = String(Math.random());

// Sai: timestamp + số thứ tự có thể bị suy luận.
const token2 = userId + "-" + Date.now() + "-" + nextSequence;

// Sai: băm nguồn yếu không tạo entropy mới.
const token3 = sha256(userId + ":" + Date.now());
```

### Truncating tokens for easier storage

If you use `randomBytes(32)` and truncate Base64URL down to 8 or 12 characters, **the actual entropy of the retained part drops sharply**. You cannot say the token still has 256 bits just because it was initially generated from 32 bytes. You need to store the full designed length and set compatible data limits in the API/store.

### Assuming Base64URL hides secret data

A Base64URL string can be decoded easily. If the input content is `userId:scope:timestamp`, Base64URL encoding does not turn it into a hard-to-guess opaque secret. The byte source must be randomly generated by a CSPRNG.

### Using tokens directly as log or metric keys

Logging raw tokens to debug introspection causes credentials to appear in many systems. When correlation is needed, use an internal token ID, request ID, or protected HMAC fingerprint; ensure they cannot be used as bearer tokens.

### Tying all logic to token prefixes

The `at_` prefix only aids identification. It does not verify issuer, subject, audience, scope, expiration, or revocation status; do not allow a request simply because the token has the right prefix.

### Rotating the lookup key without handling old tokens

If you switch to a new HMAC key without a transition plan, the AS cannot look up older still-valid tokens. A bounded key-version/dual-read strategy is needed, or proactive revocation with calculated notice/impact.

### Using high entropy to skip authorization

A random token can be very hard to guess and still be issued with the wrong `aud`, `scope`, an overly long TTL, or be accepted by an RS in the wrong tenant. Security requires **token generation, state management, and authorization** to all be right.

## 16. Implementation checklist for random opaque access tokens

### String generation

- [ ] Token is generated **at the AS** using a trusted CSPRNG, not `Math.random`, timestamps, or sequences.
- [ ] Entropy size is clearly documented in the design; e.g., 32 bytes/256 bits is a choice with large headroom.
- [ ] Represented with an HTTP-safe codec, usually unpadded Base64URL; length is calculated accurately.
- [ ] Do not truncate the string or add predictable data as a substitute for entropy.
- [ ] Stored with a unique constraint; on collision, do not overwrite the old record.

### Storage, transport, and lookup

- [ ] Only return the token after metadata/state has been successfully persisted.
- [ ] Consider lookup hash/HMAC; protect the HMAC key and rotation plan.
- [ ] Keep raw access/refresh tokens out of logs, URLs, telemetry, or unnecessary backups.
- [ ] Client presents the token via `Authorization: Bearer` over HTTPS to the intended Resource Server.
- [ ] Introspection endpoint authenticates the RS and returns only necessary metadata.

### Access control and lifecycle

- [ ] AS manages scope, audience, lifetime, and revocation status independently of token appearance.
- [ ] RS checks `active`, issuer/audience, expiry, scope, and business permissions for the request.
- [ ] Introspection cache has a finite TTL, never exceeding expiry; measure revocation latency limits.
- [ ] Network/AS errors do not become granted access; use valid cached entries only when policy permits.
- [ ] Token-scanning monitoring, rate limiting, credential-free auditing, and revocation test cases are in place.

## 17. Self-check questions

**Question 1.** Does a 64-character token generated by `SHA256(username + timestamp)` have 256 bits of entropy?

**Answer:** No. Hash length does not increase the entropy of predictable inputs. Values must be generated by a CSPRNG from a sufficiently strong entropy source.

**Question 2.** Why do 32 random bytes represented in unpadded Base64URL have 43 characters?

**Answer:** Base64 encodes 6 bits per character; 256 bits require `ceil(256/6)=43` characters. The final character only uses a portion of its bits, so entropy remains 256 bits.

**Question 3.** If the AS already uses 256 bits of entropy, is a unique constraint still needed when writing tokens?

**Answer:** Yes. Collision probability is tiny but not zero; a unique constraint prevents overwrites and makes handling clear when a duplicate event occurs.

**Question 4.** A token's content cannot be read and it has high entropy. If it gets printed into access logs, is it still safe?

**Answer:** No. An attacker who obtains the full bearer token can attempt to use it directly. Logs must be scrubbed/restricted, tokens revoked when needed, and replay protections added per threat model.

**Question 5.** Can a Resource Server allow a request simply because a token is exactly 43 characters long and has the `at_` prefix?

**Answer:** No. A trusted verification source, `active: true`, audience, scope, lifetime, sender binding if applicable, and business permissions are required.

**Question 6.** Why can abruptly changing the HMAC lookup secret cause introspection failures?

**Answer:** The AS computes a different lookup key than before and therefore cannot find valid token records. A rotation plan supporting old keys or safe data migration is needed.

**Question 7.** A token is revoked by the AS, but the RS still caches the `active: true` result for 30 seconds. Does using a random string guarantee immediate revocation?

**Answer:** No. State freshness depends on caching, infrastructure, and invalidation; a random token does not propagate revocation events on its own.

**Question 8.** Should a system issuing a very large number of tokens use only 8 random bytes to save space?

**Answer:** No. With 64 bits, collision probability rises quickly at large issuance volumes and the guessing space is also smaller. Use an entropy size evaluated for load/threat model, typically substantially larger.

## 18. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access tokens, Authorization Server, Resource Server, scopes, and token management.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token usage, credential protection, and error responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): how the RS queries the AS about token validity and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoking tokens before expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): restricting tokens to specific resources/audiences.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth security best practices.
- [RFC 4086 — Randomness Requirements for Security](https://www.rfc-editor.org/rfc/rfc4086.html): principles of entropy and randomness in cryptographic applications.
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final): concepts of random bit generators used in cryptography.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): reducing risk of stolen and replayed tokens via sender binding.

> **Key takeaway:** A random opaque access token string is **an unpredictable secret used as a handle to authorization state controlled by the AS**. A CSPRNG and sufficient entropy protect against token guessing/collision; Base64URL only provides safe representation; lookup hash/HMAC reduces risk if the token store is exposed. Actual usability is still determined by `active`, scope, audience, expiry, revocation, and Resource Server authorization.
