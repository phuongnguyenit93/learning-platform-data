# Storing Tokens in Plaintext

**Chapter:** Token Anti-Patterns  
**Lesson:** Storing Tokens in Plaintext  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** English

An opaque access token is typically a random string that does not contain directly readable claims. However, **opaque does not mean encrypted, harmless, or non-secret**. With a Bearer token, anyone who possesses a valid token string can use it within the scope of granted permissions until the token expires or is revoked. Therefore, storing the raw token value in plaintext in a database, Redis, file, browser storage, log, backup, or message queue is an anti-pattern that can turn a data read incident into an unauthorized access takeover incident.

**Plaintext token storage** is storing or transmitting a token in a form that can be directly recovered from storage without requiring a separate secret to decrypt. Examples: an **access_token** column in a database, a Redis value, JSON config, a **.env** file, a log line, a support ticket, or browser **localStorage** containing the raw Bearer token string. Disk encryption or TLS can protect certain boundaries, but they do not automatically make tokens inside application code, logs, or database queries harmless.

This lesson belongs to the module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, focusing on opaque access token mechanisms in OAuth 2.0, how a Resource Server (RS) verifies validity via introspection, and managing scopes, audiences, lifetimes, revocation, caching, and fault tolerance. The article clearly distinguishes **storing tokens for the Authorization Server (AS) to verify** from **storing tokens on the client side for reuse** and **caching introspection metadata on the RS**. Each case has different goals and controls.

> **Principle:** If the system only needs to know whether a token is valid, store an irreversible verifier (such as a keyed HMAC digest) instead of the raw token. If an integration genuinely must retrieve the token to call an external service, use a secret vault/envelope encryption, strict access controls, and lifecycle management. Never store raw tokens in logs, metrics, URLs, or artifacts.

**Illustrative context:** The AS at auth.example.test issues opaque tokens for Orders, Billing, and Reports. Tokens, clients, schemas, secret references, endpoints, TTLs, and code are synthetic examples, not default configurations. The SPECIAL_NOTE for this lesson is empty; there are no additional constraints.

## Learning Objectives

1. Explain why an opaque access token is still a bearer credential even though it cannot be decoded into claims.
2. Identify plaintext token storage in databases, Redis, browsers/mobile, env/config, logs, backups, queues, and telemetry.
3. Distinguish plaintext, encryption at rest, TLS in transit, hashing, and keyed HMAC.
4. Design token verifier storage on the AS side without storing raw access tokens.
5. Know when decryptable token storage is needed and use KMS/secret manager/envelope encryption.
6. Avoid using slow password hashing for high-entropy tokens without reason; choose HMAC/digest suited to the threat model.
7. Design key versioning/rotation, token lookup, and revocation without resurrecting old tokens.
8. Protect tokens in browsers, BFFs, native mobile, server-to-server, and Redis caches.
9. Distinguish introspection metadata caches from raw token caches on the RS.
10. Migrate away from plaintext storage, handle incidents, and verify with tests.

---

## 1. What is plaintext token storage?

An opaque token typically looks like a random, meaningless string:

```text
ot_v1.q2R4mX7pL9...<SYNTHETIC_RANDOM_VALUE>
```

This string does not necessarily contain **sub**, **scope**, or **exp** for human reading. But if the AS accepts it as a Bearer token, it is a **credential**. Whoever obtains the token can present it to the RS; the RS can introspect it and grant access based on status, audience, scope, expiry, and other policies.

### 1.1. Plaintext storage example

```sql
CREATE TABLE oauth_access_tokens (
    id BIGINT PRIMARY KEY,
    access_token TEXT NOT NULL,
    subject_id VARCHAR(128),
    scope TEXT,
    expires_at TIMESTAMP
);
```

The **access_token** column allows anyone with SELECT permission or a backup containing this data to directly obtain the bearer credential. If a DB export is attached to a ticket, an analyst copies the table to a laptop, or a SQL debug log prints parameters, the token can be replayed.

### 1.2. Other examples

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

All examples intentionally use synthetic markers. In production, do not write raw tokens into Redis key/value logs, application logs, config files, or environment dumps.

### 1.3. Plaintext is not just "unencrypted disk"

Distinguish the layers:

- **Plaintext in the application:** the process can read the raw token in memory/string.
- **Plaintext in a database row:** anyone with permission to read the row receives the raw token verbatim.
- **Encrypted at rest:** the storage layer or application encrypts data when stored; anyone authorized to decrypt can still obtain the token.
- **TLS in transit:** protects bytes on the wire between two peers; does not protect logs/debug output at either end.
- **Hash/HMAC verifier:** stores a verification value that cannot be used directly as a Bearer token and from which the token cannot practically be recovered from the digest.
- **Secret vault:** stores secrets for authorized workloads to retrieve when needed; requires controlling who can retrieve/decrypt.

Database/volume encryption is an important defense layer, but it does not replace data minimization. If both the application and DBA role can query the raw token, compromising those permissions still exposes the credential.

## 2. Why is storing raw opaque tokens dangerous?

### 2.1. Bearer semantics

A Bearer token means the possessor can use the token. They do not need to prove they are the original user if the token profile does not bind the sender. A copied raw token can be replayed to the resource server as long as:
- issuer/token state is still active;
- audience matches;
- scope is sufficient;
- token has not expired;
- sender constraints (if any) are satisfied;
- additional policies permit it.

Therefore, "not being able to read the token's contents" does not reduce the value of the credential.

### 2.2. A single database read can become an API takeover

Suppose a database export contains 50,000 raw access tokens. An actor who obtains the file can try using those tokens until:
- the token expires;
- the AS/RS recognizes revocation;
- token binding prevents replay;
- or the token's permissions are insufficient for the action they want.

Damage depends on scope/audience/subject and TTL, not just token count. If a token has payments:approve or admin:write, the blast radius is larger than a token that only reads a public catalog.

### 2.3. Copies are often more numerous than the primary source

Raw tokens can spread to:
- read replicas;
- automated snapshots;
- point-in-time recovery logs;
- CSV/SQL exports;
- local developer databases;
- CI test reports;
- support tickets;
- APM/trace captures;
- message queues/dead-letter queues;
- analytics data lakes;
- laptop or container volume backups.

Deleting a row does not delete every copy. The data lifecycle must account for retention, replication, backup expiration, and access permissions.

### 2.4. Tokens can outlive or remain exposed beyond where they leaked

A backup file may be retained for months while a token has a TTL of minutes or hours. But if refresh tokens, long-lived tokens, or client credentials are stored in plaintext, an old file can remain valuable for a long time. Do not use "the backup is old" as an excuse to skip an exposure assessment.

### 2.5. Token spraying and correlation

If tokens are logged or collected by analytics, an actor can correlate the same token across services, environments, and time. Using a SHA-256/HMAC fingerprint as a log field also creates a stable identifier and can expose correlation/privacy. By default, use an independent request ID, not a token-derived identifier in general logs/metrics.

## 3. Places where tokens are often accidentally stored in plaintext

| Surface | Anti-pattern | Consequence |
| --- | --- | --- |
| AS database | Raw access_token column | DB read/backup leak |
| AS audit table | Recording raw token in history | Long-lived exposure |
| Redis | Key or value contains raw token | MONITOR/dump/backup leak |
| RS cache | Caching raw token for debugging | Increases blast radius |
| Browser | localStorage/sessionStorage token | Readable by JavaScript/XSS |
| Cookie | Token cookie without proper flags | Script/network exposure |
| Mobile | SharedPreferences/plain file | Backup/rooted device exposure |
| Server config | .env, YAML, source code | Repo/config dump leak |
| Environment | Token in process environment | Debug/process inspection leak |
| Logs | Authorization header/body | SIEM/APM/support exposure |
| URL | Query/path parameter | Browser/proxy/referrer/access log exposure |
| Message queue | Raw token in event payload | Consumer/DLQ/retention leak |
| Trace/metrics | Token/claims in attributes/labels | Telemetry backend exposure |
| Crash dump | Memory snapshot containing token | Forensic artifact leak |
| CI artifacts | Test output/HTTP journal | Broad developer access |
| Backup/export | Snapshot/CSV | Retention and replica copies |
| Analytics | Token column or stable hash | Long-term correlation |

### 3.1. Log redaction is insufficient if the source still stores raw tokens

Redaction can block some outputs, but new loggers, debug interceptors, or vendor agents can bypass it. Minimize data right at the source: do not put tokens into messages, exceptions, metric labels, or request URLs.

### 3.2. Redis keys are also sensitive data

```text
# Anti-pattern
SET "oauth:access-token:<RAW_TOKEN>" "<RAW_TOKEN>"

# Better direction
SET "oauth:verifier:v3:<HMAC_DIGEST>" "<MINIMAL_VERIFIED_METADATA>"
```

An HMAC digest is not a token that can be replayed directly, but it is still a stable pseudonymous identifier; restrict access permissions and do not log the digest.

## 4. Distinguishing storage types and protection mechanisms

| Mechanism | Recovers raw token? | When to use? | Limitations |
| --- | --- | --- | --- |
| Plaintext | Yes, directly | Avoid for production tokens | Anyone who can read it has the credential |
| Reversible encryption | Yes, if key is available | Workload must retrieve the token | Key access/compromise still exposes it |
| Database/volume encryption | Yes, via application/DB | Defense in depth | Does not protect against app/DB roles already authorized to read |
| One-way digest | Impractical | AS only needs verify lookup | Requires high entropy and lookup design |
| Keyed HMAC digest | Impractical if key is secure | AS token verifier/index | Protect HMAC key and versioning |
| Secret manager/vault | Yes, via authorized retrieval | Client/workload needs to use secret | IAM, audit, availability, rotation |
| Browser HttpOnly cookie | Browser sends automatically; JS cannot read value | BFF/session architecture | Does not automatically prevent CSRF/XSS request abuse |
| Native Keychain/Keystore | Authorized app can retrieve | Native mobile token storage | Device compromise/root/jailbreak remains a risk |

### 4.1. Hash differs from encryption

A one-way hash/digest is used to check whether an input value matches; there is no decrypt operation. Two-way encryption uses a key to recover plaintext. Do not call ciphertext a "hashed token" or vice versa.

### 4.2. Why not use a password KDF by default for opaque tokens?

Passwords typically have low entropy and are user-chosen; slow password hashing (Argon2id, scrypt, bcrypt) increases the cost of brute force. Opaque tokens are generated from a CSPRNG with high entropy, so offline guessing is already impractical if the token generator is good. The AS can usually use a **keyed HMAC-SHA-256 or cryptographic digest** as a verifier/index, provided the token has sufficient entropy and the HMAC key is protected. Using a slow KDF for millions of introspection lookups can create a CPU bottleneck/DoS without significantly increasing security. The decision must follow the threat model and implementation.

### 4.3. Is HMAC encryption?

No. HMAC computes a message authentication code from an input and a secret key. You cannot use the HMAC output to recover the token. An attacker who only has a database dump without the HMAC key cannot easily test candidate tokens offline in the same way as a plain unsalted digest, especially when the token is high-entropy. However, the HMAC digest can still serve as a stable reference and must be protected.

### 4.4. Encryption at rest is still necessary

Even when storing a verifier instead of the raw token, the database/backup still contains subject IDs, grants, scopes, expiry, token status, and HMAC digests. Storage encryption, access control, auditing, and retention remain important. Hash/HMAC does not replace metadata protection.

## 5. Choosing a storage model by role

| Role | Data needed | Preferred design |
| --- | --- | --- |
| Authorization Server | Determine whether token is active/revoked | Store keyed verifier + minimal token metadata |
| Resource Server | Decide whether token is accepted | Call introspection, cache minimal metadata by TTL |
| Browser SPA | Maintain login session | Prefer BFF + HttpOnly Secure cookie/session |
| Native mobile | Call API/refresh | OS secure storage + short-lived access token |
| Backend integration | Call downstream API | Workload identity/secret manager, encrypted retrieval if needed |
| Developer/CI | Test flows | Synthetic tokens and isolated test secret store |
| Audit/analytics | Investigate behavior | Event metadata, no raw token/fingerprint |

### 5.1. Authorization Server: usually does not need to store the raw access token

The AS issues the token to the client once. When the RS sends the token to introspection, the AS computes the verifier from the received token, looks up the record, and returns metadata. The AS does not need to retrieve the raw token to verify it. Therefore, storing the raw token in the DB just to run `WHERE access_token = ?` is unnecessary if an HMAC digest can be used.

### 5.2. Resource Server: usually does not need to store the raw token long-term

The RS needs the introspection result: active, issuer, audience, expiry, scopes, subject/client identity, and cnf if the token is bound. Cache that metadata per policy; do not store the raw token in the principal, session, Redis, or logs. If the cache key needs a token-specific lookup, use a namespaced HMAC key; still do not emit the digest to observability.

### 5.3. Client: there are cases where the token must be held for use

The client needs to send the token in `Authorization: Bearer` to the resource server. The token may exist temporarily in memory or secure storage. The goal is to **reduce lifetime, copies, and access permissions**, rather than claiming the client never holds a token. Browser/native/backend each need the appropriate pattern.

## 6. Token generation: high entropy from a CSPRNG

A token verifier is only useful if the raw token is hard to guess. Tokens should be generated with a cryptographically secure random generator, not timestamps, user IDs, insecurely configured UUIDs, `Math.random()`, or sequential database IDs as credentials.

### 6.1. Java 17 example generating an opaque token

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

32 random bytes correspond to 256 bits of entropy before encoding. This is a design example, not a mandatory OAuth length. A prefix can help select the verifier-key version or token family; it must not contain PII, scope, role, or information trusted without verification.

### 6.2. Do not use predictable values

```java
// SAI: không dùng cho credential.
String token = userId + "-" + System.currentTimeMillis();

// SAI: PRNG không dành cho secret.
String token = Long.toHexString(new java.util.Random().nextLong());

// SAI: ID tuần tự không có entropy bí mật.
String token = "access-" + databaseSequence.nextValue();
```

A long string does not mean high entropy. Entropy comes from the random source, not the number of decorative characters.

### 6.3. Tokens do not need to encode claims

An opaque token should be a random reference. Do not encode JSON claims with Base64 just to "look opaque"; Base64 is not encryption. If self-contained claims are needed, that is a different token format with a different threat model. With opaque tokens, the AS holds the authoritative metadata and the RS fetches it via introspection.

## 7. Storing token verifiers with keyed HMAC

Common pattern:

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

### 7.1. Illustrative database schema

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

There is no raw `access_token` column. `token_verifier` is the HMAC digest; `key_version` selects the HMAC key. Metadata such as subject/scope/audience must also be protected and accessed only according to policy.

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

The token generator in the example produces ASCII Base64URL, so US-ASCII is a consistent encoding. If the token format differs, define a canonical encoding and reject malformed characters before HMAC; do not silently normalize/case-fold tokens.

### 7.3. The HMAC key must live outside the database

- Place the key in a suitable KMS/HSM/secret manager.
- Only the AS service identity is allowed to perform HMAC operations or retrieve the key.
- Do not hardcode the key in source, Docker images, Helm values, or shared `.env`.
- Do not reuse the same key for token verifier, encryption, and log pseudonymization without a key separation design.
- Audit key access/rotation/disabling.
- Have key versions and an overlap/migration plan.

### 7.4. Lookup by key version

If the token format has a prefix `ot_v1.`, the AS can select the key version from the syntax-validated prefix, then compute HMAC over the entire raw token. The prefix is not proof that the token is active. The AS must still look up the record and check its status.

If the version is not encoded in the token, the AS can try a set of currently active key versions, but that increases lookup cost. Do not try all historical keys indefinitely; set a bounded active key set and a migration plan.

### 7.5. Constant-time comparison and database lookup

When retrieving a digest record and comparing in-process, use an appropriate constant-time equality primitive for byte arrays, not `Arrays.equals` if the threat model requires protection against timing observation. With an indexed DB lookup, query equality is typically performed by the database engine; network/query timing may still exist, but high token entropy and caller rate limits are important layers. Do not hand-roll crypto comparison.

### 7.6. Token entropy and digest

With a 256-bit random token, offline brute force is impractical. HMAC adds a secret key so that a database dump alone is not enough to easily verify candidates. Do not use MD5/SHA-1 or custom concatenation `SHA256(secret + token)` instead of HMAC; use standard primitives and key separation.

### 7.7. HMAC rotation

When rotating the HMAC key:
1. Create a new key version in KMS.
2. The issuer starts issuing new tokens with the new version.
3. The AS keeps the old key for as long as old tokens still need verification.
4. When introspection receives an old token, select the matching key version and look it up.
5. When old tokens reach end of lifetime/refresh/revocation, migrate or retire the old version per policy.
6. Verify that new verifiers cannot be created from raw tokens if raw tokens are no longer stored.
7. If an old key is compromised, revoke/expire tokens belonging to that version or use a migration/reissue strategy.

**You cannot re-HMAC the entire database from old digests** because an HMAC digest cannot be reversed back to the raw token. This is a tradeoff of one-way verifier storage: key rotation must be planned at design time, rather than assuming digests can be converted offline arbitrarily.

## 8. When is recoverable token storage needed?

Some applications must resend a token to a downstream API after a service restart or when a job resumes. In that case, a one-way HMAC verifier is insufficient because the system cannot recover the token from the digest. **Do not force a one-way model onto a use case that requires retrieval**; instead, store the token in a secret vault or encrypted credential store with strict access policies.

### 8.1. Questions before storing a reversible secret

1. Can the workload use workload identity/client credentials to obtain a new token when needed?
2. Can short-lived tokens be used and re-acquired via refresh/exchange flow?
3. Can the token be kept only in memory for the duration of the request/job?
4. Does the token truly need to survive a restart?
5. Can a server-side session reference be stored instead of the access token?
6. Who needs to decrypt/retrieve it, in which environment, and under what approval?
7. How are rotation/revocation/backup retention performed?

If a new token can be issued using a secure client identity, storing long-lived raw access tokens is usually unnecessary.

### 8.2. Envelope encryption

Illustrative model:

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

- Each record can have its own data encryption key (DEK).
- The DEK is wrapped by a key in KMS/HSM.
- Use authenticated encryption (such as AES-GCM) with a unique nonce per key and authenticated associated data (AAD) bound to the record/context.
- Store ciphertext, wrapped DEK, key version, and necessary metadata; do not store the plaintext token.
- Workloads only decrypt when actually needed, in memory, for a short duration.
- Audit retrieval/decrypt by identity and purpose.
- Have a rotation/re-encryption plan, backup protection, and incident procedure.

This is an architectural pattern, not complete code. Do not implement a custom crypto format by manually combining AES, IV, and HMAC; use audited and reviewed libraries/KMS.

### 8.3. Encryption at rest is insufficient if decrypt permissions are too broad

If every service role has permission to call KMS decrypt, compromising one service can retrieve every token. Use per-service identity, per-secret access policies, resource-level scopes, auditing, quotas, and short-lived credentials. KMS key policies must separate workload roles and administrators.

### 8.4. Do not log plaintext after decrypting

Decryption only turns ciphertext into a secret in memory. Do not log the token, serialize it into exceptions, put it into tracing attributes, or create debug dumps. After use, minimize reference lifetimes and avoid multiple copies; Java `String` is immutable and cannot be erased safely in a simple way, so design to minimize exposure before converting to `String`.

## 9. Resource Server: cache introspection metadata, do not arbitrarily cache raw tokens

The RS receives a Bearer token and can call RFC 7662 introspection. The AS result may contain:
- active;
- issuer/audience;
- expiry/not-before;
- scope;
- subject/client identity;
- token type;
- confirmation metadata such as `cnf` if the token is sender-constrained.

The RS typically needs to cache **verified metadata**, without needing to store the raw token in the principal or debug store.

### 9.1. Separate cache key and cache value

- The cache key can be an HMAC digest of the token, namespaced by issuer/caller/audience/profile/policy version.
- The cache value only holds metadata needed for authorization.
- Cache deadlines are capped by expiry and revocation freshness policy.
- Do not log key digests, raw tokens, or full introspection responses.
- Do not cache AS timeouts/503s as active or inactive.
- For DPoP/mTLS-bound tokens, the sender proof must be checked on every request; caching token status is not caching proof verification.

### 9.2. Minimal cache value example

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

This is synthetic metadata. It does not contain the raw access token, token fingerprint, or full user profile. Cache expiration must be an absolute deadline, not resetting TTL on every hit.

### 9.3. Redis key and HMAC namespace

An illustrative cache key can be computed from a dedicated HMAC key for the RS cache:

```text
oauth:introspection:v7:orders-rs:<HMAC_CACHE_KEY>
```

Do not reuse the same HMAC key as the AS token verifier without a key separation design. A cache HMAC key does not replace Redis TLS, ACLs, encryption at rest, network segmentation, or integrity validation.

### 9.4. Cache eviction is not revocation

Redis eviction, flush, or restart can delete a cache entry, but it does not make the AS token inactive. Conversely, AS revocation without cache invalidation can let positive evidence persist until the deadline. Both operations must be operated and measured separately.

## 10. Browser: prefer BFF instead of storing Bearer tokens in JavaScript storage

The browser is a difficult environment to protect tokens because JavaScript runs in page context. If an access token is stored in localStorage/sessionStorage, an XSS vulnerability can read and exfiltrate the token.

### 10.1. BFF/session cookie pattern

A Backend-for-Frontend (BFF) can:
1. Perform the OAuth Authorization Code flow on the backend.
2. Keep access/refresh tokens in a server-side token store or vault.
3. Return a dedicated opaque BFF session cookie to the browser.
4. Set the cookie with appropriate `HttpOnly`, `Secure`, and `SameSite`.
5. The browser sends the cookie automatically; the BFF verifies the session and calls downstream APIs using the access token server-side.

A cookie session ID is also a bearer-like secret; it should be high-entropy random, avoid storing the raw session ID if server-side lookup can use a verifier, set expiry/rotation, and protect against CSRF.

### 10.2. HttpOnly is not complete protection against XSS

`HttpOnly` prevents JavaScript from reading the cookie value, but XSS can still issue requests in browser context, read DOM data, and manipulate the UI. Use CSP, output encoding, dependency hygiene, input validation, CSRF protections, and re-authentication/step-up for sensitive actions.

### 10.3. If an SPA must hold tokens

Prefer holding the access token in memory, short TTL, refresh-token rotation/reuse detection, CSP, and XSS prevention. Do not treat `localStorage` as a secret vault. Evaluate browser refresh token architecture per OAuth security best current practice; avoid implicit grant and avoid keeping long-lived refresh tokens in JavaScript-accessible storage.

### 10.4. Cookie settings must match the application

- `Secure`: sent only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie.
- `SameSite`: reduces cross-site cookie sending, choosing `Lax`/`Strict`/`None` per flow.
- `Path`/`Domain`: smallest appropriate scope.
- `Max-Age`/`Expires`: clear session lifetime.
- CSRF token/origin checks: protect state-changing requests when cookies are sent automatically.

Do not copy cookie configs from examples without checking cross-site login/redirect flows and deployment domains.

## 11. Native mobile and desktop clients

### 11.1. Native secure storage

- iOS: Keychain with appropriate access control; consider device passcode/biometric binding.
- Android: Android Keystore to protect key material, combined with encrypted storage for token data.
- Do not store tokens in SharedPreferences/plain SQLite/files/logs.
- Do not hardcode tokens in app resources or build configs.
- Check backup/restore, device migration, rooted/jailbroken risk, and app sandbox.
- Short-lived access tokens; refresh-token rotation/reuse detection and remote revoke.

### 11.2. Keystore is not an automatic token database

Android Keystore protects key material and supports crypto operations; the app can still receive plaintext after decryption if it needs to send a Bearer token. iOS Keychain also has access groups/accessibility classes that must be configured. Secure storage reduces exposure; it does not guarantee a device cannot be compromised.

### 11.3. Device loss

When a device is lost:
- revoke the refresh-token family/session by device record;
- revoke access tokens or grants per AS policy;
- invalidate RS caches;
- check device sessions and push notification channels;
- do not rely on remote wipe as the sole control;
- force re-authentication when the device is replaced.

## 12. Backend integration and service-to-service

A backend may need an access token to call downstream APIs. Preferred options:
1. workload identity or mTLS client authentication;
2. client credentials flow with short-lived tokens;
3. token exchange/on-behalf-of when delegation is needed;
4. secret manager for client credentials, not storing long-lived access tokens;
5. encrypted token vault only when a valid retrieval use case exists.

### 12.1. Do not hardcode tokens in source/config

Avoid:
- literal tokens in Java/Kotlin/Go source;
- committed `.env` files;
- Helm values/ConfigMaps containing secrets;
- unprotected Terraform state;
- Docker image layers;
- CI variables in plaintext output;
- shell command line/history.

Use a secret manager, workload identity, and audited secret injection. Environment variables can still appear in process diagnostics; do not treat them as automatically safe.

### 12.2. Do not use a shared token across multiple services

A single token shared by Orders/Billing/Reports breaks isolation. Issue separate tokens per client/audience/scope and workload identity; limit blast radius, rotation, and auditing. Do not pass a token from one service to another just for caching convenience.

### 12.3. Token exchange instead of arbitrary token forwarding

If service A needs to call service B on behalf of a user, consider token exchange/on-behalf-of to create a token with the appropriate audience/scope. Do not forward a token with audience A to B if B is not the intended resource. Avoid storing tokens in a message bus for another worker to reuse; use workload identity or exchange at execution time.

## 13. Spring Security: introspection flow and storage boundary

An RS using opaque tokens can configure an introspection endpoint, caller credentials, and policy. Spring Security provides `OpaqueTokenIntrospector`; the application must ensure credentials, HTTP client, cache, and logs are protected.

### 13.1. Illustrative Resource Server configuration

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

This is a configuration example. Use secret manager/config injection and ensure actuator/env endpoints, config dumps, and startup logs do not expose credentials. Do not put raw user access tokens in application config.

### 13.2. Custom introspector should not keep raw tokens in the principal

A custom introspector can call a delegate, validate metadata, and construct a minimal principal. Do not add raw tokens to attributes, authorities, `toString()`, MDC, or session.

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

This example illustrates a storage/logging boundary, **not** a complete custom validator. Audience, issuer, expiry, scope, and sender constraints must be verified per contract. Do not override with a default principal when the delegate throws.

### 13.3. Do not record tokens in exceptions

Avoid:

```java
// Anti-pattern
logger.warn("Introspection failed for token {}", token);
```

Use safe telemetry:

```java
logger.warn(
    "oauth_introspection_failed reason={} requestId={}",
    "as_unavailable",
    requestId
);
```

Request ID must be generated/validated independently of the token. Do not put a token hash/HMAC digest into logs to correlate.

### 13.4. HTTP client logging

Disable raw request/response body/header logging for introspection. Check:
- RestTemplate interceptors;
- WebClient `ExchangeFilterFunction`;
- Feign FULL logger;
- Apache HttpClient wire logging;
- Reactor Netty wiretap;
- APM agents;
- exception handlers.

A logger unit test does not prove gateway/vendor logs are safe; check every sink.

## 14. AS database: designing the token verifier record

A verifier record should be sufficient to:
- determine whether the token exists;
- check active/revoked status;
- check expiry and not-before;
- check issuer/client/subject;
- check audience and scopes;
- link grant/family to revoke with the right scope;
- support auditing without needing the raw token.

### 14.1. Minimal schema and indexes

Columns such as subject, client, audience, scope, and grant are also sensitive data. Use encryption at rest, least-privilege DB roles, tenant isolation, and query auditing. The verifier index must be unique within the key version namespace; avoid indexing raw tokens.

### 14.2. Issuance flow

1. The AS generates a raw token via CSPRNG.
2. Select the currently active HMAC key version.
3. Compute the verifier from the raw token.
4. Store the verifier and token/grant metadata.
5. Commit the transaction.
6. Only after the record is committed, return the raw token once to the OAuth client.
7. Do not write the token into issuance audits, response debug logs, or tracing spans.

If the database write fails, do not return a token that the AS cannot verify. If sending the response to the client fails after commit, the AS can keep the orphan token record until expiry/reconciliation; there is no need to store the raw token to resend it. The client retries the grant flow per policy.

### 14.3. Issuance service pseudocode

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

This is illustrative pseudocode, not a standalone compilable class. Check transaction boundaries, clock, key lifecycle, database unique constraints, and response delivery errors in the AS implementation.

### 14.4. Introspection lookup

When receiving the form token:
1. Validate input size/syntax before processing.
2. Determine the verifier key version from the token format or bounded active key set.
3. Compute the HMAC digest.
4. Find the record by `(key_version, verifier)`.
5. Check status, expiry, not-before, and grant/client state.
6. Apply caller authorization and visibility policy.
7. Return an RFC 7662 response matching the schema; do not return the raw token.

Do not treat the token prefix as a verdict. Do not create a principal just because a verifier row exists; status and time/grant conditions must be checked.

### 14.5. Revoke lookup

The AS can compute the same verifier to locate the record and then update `revoked_at`/`status`. Revocation audit logs only record the record ID/incident ID/reason per policy; do not log the raw token. If there is a grant/family, update within a transaction or workflow with versioning/outbox to ensure downstream invalidation is not missed.

## 15. Database/Redis security and backup hygiene

### 15.1. Database roles

- The issuance service can insert verifiers and required metadata.
- The introspection service can select exact columns/rows, without needing raw tokens.
- The revocation service can update `status`/`revoked_at` and grant/family state.
- Analytics roles only read minimized/pseudonymized projections.
- DBA/break-glass roles require approval/audit and time-bound access.
- Do not use shared DB credentials across services.

### 15.2. Redis

If Redis stores introspection metadata:
- use TLS and ACLs;
- separate namespaces per environment/service/audience;
- absolute TTL;
- no raw token in keys/values;
- HMAC cache keys with a separate key if needed;
- minimal metadata;
- do not log raw MONITOR/slowlog commands;
- protect RDB/AOF snapshots and replicas;
- verify eviction/restart does not resurrect stale entries.

### 15.3. Backups and replicas

Database encryption at rest must cover snapshots/replicas/exports per provider capabilities. Backup access must have RBAC, encryption, auditing, and retention. When plaintext tokens were previously stored, migration does not automatically delete old copies; point-in-time recovery logs, snapshots, data warehouses, and legal retention must be evaluated.

### 15.4. Dumps and support bundles

Do not allow default support bundles to dump entire OAuth tables, Redis values, process env, or request headers. If forensic evidence is required, use a secure collection path, redaction, and access-limited artifacts; document retention/owner.

### 15.5. Do not store tokens in event payloads

Instead of an event containing a raw token, the event should contain the action type, AS alias, controlled grant/version reference, event ID, and timestamp. Consumers should query state at the authoritative source or receive a deny version. Internal references must still be treated as sensitive if they can correlate identity.

## 16. Migrating away from plaintext token storage

Migration must preserve correctness and stop token leakage. Do not perform a migration using a production script that prints entire rows.

### 16.1. Preflight: inventory and deciding to revoke or migrate

Identify:
- which tables/columns/files/caches contain raw access/refresh tokens;
- token type, issuer, client, audience, expiry, and grant/family;
- who currently has read access;
- whether there is evidence of unauthorized access to data exports/logs/backups;
- how long the tokens remain active;
- whether the AS can revoke in bulk by grant/client;
- which service versions read/write the current schema;
- replicas, backups, analytics, and CI artifacts.

If there are signs of exfiltration or uncontrolled read access, **prioritize containment/revocation/rotation** per incident policy. Rehashing existing plaintext tokens only prevents future exposure; it does not invalidate copies already stolen.

### 16.2. Migration strategy when there is no evidence of compromise

A safe rollout can follow this order:

1. Add new verifier/key_version columns and index without dropping the old column yet.
2. Deploy code that reads the verifier first; temporarily support bounded and audited legacy reads.
3. Stop creating new raw tokens in the DB; issuance only writes the verifier.
4. Backfill in batches from raw tokens remaining in the DB to HMAC verifiers using the KMS key.
5. Compare counts/checksums by metadata without logging tokens.
6. Switch all reads to the verifier path; monitor lookup failures.
7. Confirm all app versions have stopped reading the plaintext column.
8. Drop the raw token column and delete/rotate legacy exports per retention/legal policy.
9. Handle replicas, snapshots, PITR logs, data lakes, local copies, and support bundles.
10. Revoke legacy DB roles/credentials and audit access.
11. Run tests verifying the AS still introspects/revokes old tokens properly.
12. Remove the legacy code path after the compatibility window.

**Only perform backfill when the threat assessment permits it.** If tokens may have been read without authorization, reissuing/revoking tokens is usually safer than keeping old tokens just to avoid re-authentication.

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

With PostgreSQL, `CREATE INDEX CONCURRENTLY` does not run inside a transaction block; adjust the migration tool/DDL sequence for the actual database. Backfill must run in an application/migration worker with KMS permissions and batch/transaction controls. Do not put raw tokens into literal SQL scripts, shell history, DB query logs, or migration reports.

### 16.4. Do not dual-write plaintext long-term

A dual-read/write phase may be needed for rollout, but it must have:
- a clear deadline;
- an owner;
- a metric for legacy row counts;
- an alert if raw writes still occur;
- a feature flag that can roll back to the verifier path;
- a plan to drop the raw column.

Rollback must never restore the plaintext write path indefinitely.

### 16.5. Redis migration

- Stop writing raw token keys/values.
- Create a new namespace with HMAC cache keys and minimal metadata.
- Read from the old namespace only briefly if the threat model permits.
- Do not copy raw tokens from the old namespace to the new namespace in logs.
- Delete old entries and check RDB/AOF/replicas.
- Rotate Redis credentials/ACLs if exposure occurred.
- Monitor hit/miss and stale entries.

### 16.6. Logs/CI/artifacts

- Turn off raw Authorization/request-body logging first.
- Purge/expire affected logs/artifacts per incident/legal policy.
- Check SIEM, APM, traces, DLQs, CI job output, and vendor exports.
- If tokens leaked, revoke/rotate before deleting evidence per incident procedures.
- Add leak scanners and synthetic canary regressions.
- Do not copy raw log lines into tickets/postmortems.

### 16.7. Backup retention and deletion

A dropped row may still exist in immutable backups. Build an inventory of:
- backup snapshots and retention;
- point-in-time logs/WAL;
- read replicas;
- exported CSVs/warehouses;
- laptop/dev copies;
- vendor support bundles.

If immediate deletion is impossible under the retention model, revoke affected tokens, restrict backup access, and record the final expiration date. Do not claim data has been deleted from all copies without evidence.

## 17. Incident response when plaintext tokens have been exposed

Treat this as a **credential exposure**, not merely a data bug.

### 17.1. Containment steps

1. Open an incident and identify token type/issuer/client/audience/scope.
2. Identify the source and exposure timeframe.
3. Restrict access where tokens were stored (DB, Redis, logs, backups, CI).
4. Revoke access/refresh tokens, family/grant, or disable client according to blast radius.
5. Rotate client/RS credentials if potentially exposed.
6. Verify AS state/introspection and invalidate RS L1/L2/gateway caches.
7. Probe every resource/region to prove denial.
8. Check token issuance/reuse/access logs after the exposure point.
9. Preserve forensic evidence securely without duplicating raw tokens.
10. Purge/expire copies per policy.
11. Fix source code/schema/logging and run regression tests.
12. Postmortem with owner/deadline.

### 17.2. Distinguish exposed tokens from a read database

If a raw token appears in a file, that is evidence of exposure in that file. If only a DB account is known to be compromised without knowing the exact queries, assess the possibility that token tables, backups, and exports were read. Do not assume "no replay observed" means "not taken".

### 17.3. When must the entire family/grant be revoked?

Consider when:
- a refresh token is exposed;
- refresh-token reuse is detected;
- token family lineage cannot be determined accurately;
- a client secret can mint tokens for multiple grants;
- a user account/session is compromised;
- a token storage leak may contain a large batch of active tokens;
- a narrow exposure scope cannot be proven.

Decide based on severity, risk, service impact, and AS capabilities; record approval.

### 17.4. Do not let incident evidence create a second leak

Do not paste tokens into Slack, email, tickets, source control, ChatGPT, shell command lines, or dashboards. Use an incident ID, AS alias, protected record reference, and safe result codes. If a forensic workflow mandates raw evidence, use a restricted vault with audit/retention and do not emit to operational logs.

## 18. Common anti-patterns when storing tokens

| Anti-pattern | Risk | Remediation |
| --- | --- | --- |
| Storing raw access token in DB | DB read/backup leak becomes bearer replay | Keyed verifier + minimal metadata |
| Storing raw refresh token in DB | Credential can mint long-lived access tokens | Hash/HMAC verifier, family state |
| Storing token in Redis key | MONITOR/dump/metrics can leak it | Separate HMAC cache key |
| Storing raw token in Redis value | Redis reader can replay it | Cache only introspection metadata |
| Using Base64 to "encrypt" tokens | Base64 is directly reversible | HMAC/encryption suited to use case |
| Enabling disk encryption only while storing raw tokens | App/DB readers still obtain plaintext | Data minimization + verifier |
| Using SHA-256(token) as public log ID | Stable correlation/offline candidate testing | Independent request ID |
| Using MD5/SHA-1 | Weak/legacy primitive | HMAC-SHA-256 or modern digest |
| Using SHA256(secret + token) | Custom MAC is error-prone | Standard HMAC |
| Using bcrypt for every introspection lookup | Unnecessary CPU/latency DoS | High token entropy + HMAC verifier |
| Storing HMAC key alongside DB | DB dump takes the verifier key too | KMS/HSM/secret manager |
| No key version | Difficult rotation/migration | Versioned verifier scheme |
| Re-HMACing old digests without raw tokens | Cannot reverse to create new digest | Keep old key for lifetime or reissue |
| Logging Authorization header | Token leaks into SIEM/APM | Allowlist fields |
| Sending token in query string | URL history/referrer/access logs | Authorization header/form POST per protocol |
| Dumping exceptions with raw token | Secret spreads into logs | Safe reason/request ID |
| Principal contains raw token | SecurityContext/session serialization leak | Minimal principal |
| Storing token in localStorage by default | XSS reads and exfiltrates it | BFF/HttpOnly cookie or memory pattern |
| Treating HttpOnly as preventing all XSS | XSS can still manipulate the browser | CSP/CSRF/output encoding |
| Cookie missing Secure flag | Token sent over HTTP | HTTPS + Secure |
| Cookie without SameSite/CSRF checks | Cross-site request abuse | SameSite + CSRF/origin controls |
| Native token in SharedPreferences | File/backup/debug exposure | Keychain/Keystore |
| Hardcoding token in source | Repo/build image leak | Workload identity/secret manager |
| Using env var as a vault | Process diagnostics can expose it | Secret manager + access policy |
| Storing token in queue event | DLQ/replay/consumer leak | Workload identity/token exchange |
| Writing token in OTel attributes | Vendor backend exposure | Safe telemetry schema |
| Caching raw token at RS | Increases number of copies | Metadata-only cache |
| No TTL/revoke cache policy | Stale authorization | Absolute TTL + invalidation |
| Sharing a token across services | Cross-service blast radius | Per-client/audience/scope token |
| Copying token via support ticket | Credential exposure | Secure incident reference |
| Backups without access controls | Long-lived copies | Encryption/RBAC/retention |
| Deleting row while ignoring PITR/WAL | Plaintext still persists | Backup/replica inventory |
| Migrating to HMAC without revoking exfiltrated tokens | Attacker still uses copied token | Incident revoke/rotate |
| Dual-writing plaintext without deadline | Anti-pattern persists forever | Time-box, metric, drop column |
| Rollback restores raw write path | Security regression | Roll back only verifier path |
| Token with encoded claims called opaque | Base64 does not hide metadata | Reference random token or proper token profile |
| Token generator uses timestamp/Random | Predictable | High-entropy CSPRNG |
| Reusing token across multiple audiences | Confused deputy/cross-resource | Audience-specific issuance |
| Not revoking refresh family | Attacker mints new tokens | Family/grant containment |
| Not checking sender proof on cache hit | DPoP/mTLS downgrade | Proof per request |
| Logging HMAC digest in metric labels | Cardinality/correlation | Low-cardinality enums |

### 18.1. Mental model during review

Ask four questions:
1. **Who can read this value?** DB reader, DBA, developer, support, CI, vendor, backup operator?
2. **Can the read value be used directly?** If yes, it is a credential.
3. **Is recovering the raw token necessary?** If not, use a verifier; if yes, use a vault/envelope encryption and retrieval controls.
4. **Where do copies exist?** Logs, replicas, queues, backups, traces, crash dumps, local devices?

## 19. Test strategy for plaintext token storage

Do not test only a single repository method. You must prove raw tokens are not persisted/logged, HMAC verifiers still look up accurately, revocation works, and client storage is appropriate.

### 19.1. Unit tests

- CSPRNG token generation returns sufficient entropy bytes/format.
- HMAC digest is deterministic with the same key/token.
- Key version is selected accurately.
- Token verifier cannot be used as a raw Bearer credential.
- Invalid token characters/encodings are rejected.
- Repository stores verifier, with no raw token property/column.
- HMAC key does not appear in entity/config/logs.
- Revocation updates status and related grant/family.
- Cache key is namespaced and does not contain raw token.
- Token expiry/TTL does not exceed policy.

### 19.2. Integration tests

- Issue token: response returns raw token to test client, DB stores only verifier.
- Introspection of same token returns active true when record is active.
- Introspection of wrong/unknown token returns active false per AS contract.
- Revoke token then introspect returns active false.
- Refresh-token revoke handles family/grant per AS capability.
- Redis stores only minimal metadata, no raw token/key.
- Spring Security Bearer request goes through a real AS HTTP stub.
- Logs/traces/metrics contain no synthetic token marker.
- DB export/backup test fixtures have no raw token columns.

### 19.3. Browser/mobile tests

- Browser session cookie has Secure/HttpOnly/SameSite policy.
- XSS fixture cannot read cookie value (while testing request abuse separately).
- CSRF protections work for state-changing requests.
- Mobile token storage uses platform secure APIs.
- App backups/debug/logs contain no raw tokens.
- Device revoke invalidates session/family.
- Token refresh rotation/reuse detection behavior.

### 19.4. Migration tests

- Backfill covers all rows and unique verifier constraints.
- Old/new code compatibility during the rollout window.
- No new plaintext writes after feature flag.
- Legacy read path metric drops to zero before dropping the column.
- Replica/backup/export retention is verified.
- Rollback does not enable raw token writes.
- Revoked tokens do not become active again after cache restore.
- Incident mode can revoke/rotate affected records.

### 19.5. Security tests

- Database dump has only HMAC verifiers, no raw tokens.
- HMAC key is not present in the same DB dump.
- Random tokens have sufficient entropy.
- Timing/lookup errors do not leak token existence outside contract.
- Rate limiting protects against token guessing/spraying.
- Browser XSS/CSRF threat model.
- Secrets manager IAM least privilege.
- No token in URLs/logs/traces/metrics/CI artifacts.
- mTLS/DPoP proofs are still checked on every request.
- AS outage does not create a default authenticated principal.

## 20. Matrix of 80 test scenarios for storing tokens in plaintext

This table represents **test requirements**, not a claim that 80 automated tests have already been run. Each row needs a synthetic fixture, layer, expected outcome, owner, and execution evidence.

| # | Test scenario | Mandatory assertion |
| ---: | --- | --- |
| 1 | Issue opaque access token | Raw token returned to client only once over TLS |
| 2 | Token generator uses CSPRNG | Does not use timestamp/Math.random/sequence |
| 3 | Entropy length boundary | Meets approved token entropy policy |
| 4 | Token format prefix version | Prefix is not treated as proof of active status |
| 5 | Token string has invalid characters | Rejected before canonicalization/HMAC |
| 6 | HMAC-SHA-256 with same input/key | Deterministic digest |
| 7 | HMAC key retrieved from KMS | Not hardcoded in source/config |
| 8 | Old HMAC key version | Old token looks up with correct key version |
| 9 | New HMAC key version | New token uses new verifier key |
| 10 | Unknown key version | Fails closed, does not try keys indefinitely |
| 11 | DB schema issuance | No raw access_token column |
| 12 | DB row after issuance | Only verifier and minimal metadata |
| 13 | DB query log | No raw token/parameter |
| 14 | DB backup snapshot | Contains no raw token after migration |
| 15 | DB replica | Receives no plaintext writes |
| 16 | Database export | Export role cannot obtain raw token |
| 17 | HMAC key and DB dump | Key is not in the same dump |
| 18 | Duplicate verifier insert | Unique constraint prevents collision/duplicate |
| 19 | Active token lookup | HMAC lookup finds the right record |
| 20 | Unknown token lookup | Inactive per AS contract |
| 21 | Revoked token lookup | active false after state transition |
| 22 | Expired token lookup | active false |
| 23 | Wrong issuer namespace | No cross-issuer match |
| 24 | Wrong audience | RS rejects per resource policy |
| 25 | Scope near-match | Does not grant permission via substring |
| 26 | Refresh token verifier | Raw refresh token is not persisted |
| 27 | Refresh family revoke | Members cannot mint new tokens |
| 28 | Grant revoke | Related tokens handled per AS policy |
| 29 | HMAC key compromise | Affected version/token response plan is clear |
| 30 | Key rotation | Does not require re-HMACing irreversible digests |
| 31 | Redis cache key | Contains no raw token |
| 32 | Redis cache value | Contains no raw token |
| 33 | Redis MONITOR/slowlog | Does not dump raw commands/tokens |
| 34 | Redis RDB/AOF snapshot | No raw token values |
| 35 | Redis ACL | Only necessary service roles read metadata |
| 36 | Redis HMAC cache key | Uses separate key, does not log digest |
| 37 | Redis cache TTL | Absolute deadline, no sliding refresh |
| 38 | Cache restore | Does not resurrect revoked positive entry |
| 39 | RS principal | No raw token attribute |
| 40 | SecurityContext serialization | Does not serialize Bearer credential |
| 41 | Spring introspector exception | Does not echo token in exception |
| 42 | RestTemplate interceptor | Does not log Authorization/body |
| 43 | WebClient filter | Does not log form token |
| 44 | Feign FULL logger | Disabled/redacted for auth calls |
| 45 | Reactor Netty wiretap | Does not dump token/header/body |
| 46 | Logback MDC | No token/token digest |
| 47 | Structured JSON logger | Field allowlist rejects credential |
| 48 | Exception stacktrace | Contains no raw request/token |
| 49 | Nginx access log | No token query/path/header |
| 50 | Envoy/API gateway | Does not log Authorization value |
| 51 | OpenTelemetry span | No Authorization/url token/body |
| 52 | Prometheus labels | No token/hash/sub/jti |
| 53 | APM agent | Does not capture sensitive headers/body |
| 54 | Crash dump | Restricted; token exposure policy tested |
| 55 | CI test report | Synthetic token marker does not appear |
| 56 | WireMock journal | Does not upload raw request body artifacts |
| 57 | Support ticket template | Does not ask to paste bearer token |
| 58 | Browser localStorage | Architecture test forbids production tokens by default |
| 59 | Browser sessionStorage | Does not store long-lived refresh tokens |
| 60 | BFF cookie | Secure/HttpOnly/SameSite flags |
| 61 | BFF server session | Session reference/verifier design |
| 62 | CSRF attack | State-changing request is protected |
| 63 | XSS request abuse | HttpOnly is not treated as sufficient XSS mitigation |
| 64 | Browser CSP | Script execution restrictions are enforced |
| 65 | Native iOS | Proper Keychain access control |
| 66 | Native Android | Proper Keystore/encrypted storage |
| 67 | Mobile SharedPreferences | Does not store raw token |
| 68 | Mobile backup/restore | Token does not leak via backup policy |
| 69 | Device lost | Refresh family/session revoke |
| 70 | Backend integration | No hardcoded token in image/repo |
| 71 | Workload identity | Client credentials do not store raw static tokens |
| 72 | Token exchange | Audience/scope restricted to target |
| 73 | Queue payload | Contains no raw access/refresh token |
| 74 | Dead-letter queue | Does not retain raw token during retention |
| 75 | Secret manager retrieval | IAM least privilege + audit |
| 76 | Envelope encryption | AEAD/AAD/nonce/key wrapping verified |
| 77 | KMS decrypt role | Only authorized workloads can decrypt |
| 78 | Plaintext migration backfill | Complete verifiers, no new raw writes |
| 79 | Legacy column drop/backup | No remaining accessible plaintext copies per policy |
| 80 | Incident revoke after leak | Token/family/client revoke, cache invalidation, and all-RS deny |

### 20.1. Test matrix by layer

- **Unit:** generator, HMAC verifier, key-version selector, cache namespace, safe principal mapper.
- **Integration:** AS DB, Redis, RFC 7662, RFC 7009, Spring Security filter chain.
- **Browser/mobile:** cookie, BFF, XSS/CSRF, Keychain/Keystore, backup behavior.
- **Infrastructure:** gateway, logs, traces, metrics, backups, CI artifacts, KMS.
- **Migration:** backfill, dual-read window, drop column, replicas, restore.
- **Chaos/incident:** AS outage, KMS unavailable, Redis outage, refresh reuse, stale cache, secret compromise.

### 20.2. PASS criteria

A test only PASSes when:
- using a synthetic credential;
- checking the right sink/storage layer;
- the raw marker does not appear where forbidden;
- AS/RS decision is correct;
- no protected side effect when revoked/invalid;
- execution evidence is saved without containing the token;
- version/owner/expected policy are recorded.

## 21. Gherkin: not storing raw tokens and not leaking credentials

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

Gherkin is a **behavioral specification**; it requires step definitions, an AS test instance, browser/mobile harnesses, Redis/KMS mocks, and synthetic fixtures to become executable tests.

## 22. Safe metrics and telemetry

Monitor storage hygiene without creating another credential store.

| Suggested metric | Safe labels | Purpose |
| --- | --- | --- |
| oauth_token_verifier_issued_total | issuer alias, key version | Count of new verifiers |
| oauth_token_verifier_lookup_total | result enum, issuer alias | Lookup success/miss |
| oauth_token_plaintext_write_attempts_total | service, environment | Detect legacy writes |
| oauth_token_legacy_rows_remaining | table alias, environment | Migration progress |
| oauth_token_legacy_read_total | service version | Track dual-read |
| oauth_hmac_key_usage_total | key version, operation | Key usage/rotation |
| oauth_hmac_key_errors_total | reason enum | KMS/key failures |
| oauth_cache_raw_token_scan_findings_total | sink, environment | Scanner findings |
| oauth_sensitive_field_redactions_total | sink, field class | Redaction telemetry |
| oauth_revocation_propagation_seconds | RS, region | Revoke enforcement |
| oauth_secret_retrieval_total | workload, secret class | Vault access |
| oauth_secret_retrieval_denied_total | workload, reason | IAM failures |

Do not use raw tokens, SHA/HMAC digests, subject, email, jti, or client-supplied labels as metric dimensions. Metric names can describe the token storage class, but must not contain token values.

### 22.1. Scanner positive control

The CI leak scanner must have a test-only synthetic marker to prove the scanner can detect leaks. On failure, the report only states sanitized sink/field/line references, without printing the marker/raw line. Do not disable the scanner just because of a false positive; investigate the fixture and scanner behavior.

### 22.2. Audit vault retrieval

The secret manager needs metrics/audits for workload identity, secret class, result, time, and approval reference. Do not record decrypted values or raw tokens. Alert on unusual retrieval rates, denied access, region/role drift, and after-hours break-glass.

## 23. Secure token storage design checklist

### Authorization Server

- [ ] Tokens are generated with a high-entropy CSPRNG.
- [ ] Raw access token is returned to the client only once over TLS.
- [ ] DB stores a keyed verifier/digest instead of the raw token when only verification is needed.
- [ ] HMAC key resides in KMS/HSM/secret manager, not alongside the DB.
- [ ] Verifier has key versioning and a bounded rotation policy.
- [ ] Token lookup checks status, expiry, not-before, grant, and client.
- [ ] Introspection checks caller authorization and returns minimal metadata.
- [ ] Revocation updates token/family/grant per contract.
- [ ] Audits do not store raw tokens.
- [ ] DB roles/backups/replicas/exports follow least privilege.

### Resource Server and cache

- [ ] RS uses a trusted introspection endpoint and caller credentials.
- [ ] Principal does not contain the raw token.
- [ ] Cache value keeps only minimal verified metadata.
- [ ] Cache key does not contain the raw token.
- [ ] HMAC cache key uses a separate key if needed.
- [ ] TTL is absolute and bounded by exp/revocation policy.
- [ ] AS outage does not fabricate active/inactive verdicts.
- [ ] DPoP/mTLS proof is verified per request.
- [ ] Redis TLS/ACL/encryption/backup controls are correct.
- [ ] Logs/traces/metrics contain no token or fingerprint.

### Browser/mobile/backend

- [ ] Browser prefers BFF/server-side token handling.
- [ ] Cookies have Secure/HttpOnly/SameSite and CSRF controls.
- [ ] HttpOnly is not treated as protection against all XSS.
- [ ] SPA token storage has a clear threat model, TTL, and rotation.
- [ ] Native apps use Keychain/Keystore and check backup/debug behavior.
- [ ] Backends use workload identity/short-lived tokens when possible.
- [ ] Client credentials reside in a secret manager.
- [ ] No hardcoded tokens in source, image, env/config, or CI output.
- [ ] Do not put tokens into queues, URLs, support tickets, or analytics.

### Encryption/vault

- [ ] Use reversible encryption only when workloads must retrieve tokens.
- [ ] AEAD, nonce uniqueness, AAD, and key wrapping are reviewed.
- [ ] KMS decrypt permissions are scoped per workload/secret.
- [ ] Retrievals are audited and rate-limited.
- [ ] Plaintext exists in memory only for a short time.
- [ ] Rotation/re-encryption/backup retention are defined.

### Migration and incident

- [ ] Inventory all raw token stores/copies.
- [ ] Freeze raw writes before backfill.
- [ ] Verifier backfill has batches/checkpoints/unique constraints.
- [ ] Legacy read path has a deadline and metric.
- [ ] Drop raw columns after compatibility checks.
- [ ] Replicas/PITR/backups/exports/CI artifacts are evaluated.
- [ ] If exposure occurred, revoke/rotate per blast radius.
- [ ] Cache invalidation and all-RS denial are verified.
- [ ] Rollback does not restore the plaintext write path.
- [ ] Postmortem has root cause, owner, and due date.

## 24. Self-check questions

1. Why is an opaque token still a secret even though it cannot be decoded?
2. What semantics does a Bearer token have?
3. What surfaces does plaintext token storage include?
4. Does database encryption at rest prevent an app role from reading a raw token?
5. Where does TLS protect bytes and what does it not protect?
6. How does hashing differ from encryption?
7. Is HMAC an encryption mechanism?
8. Why can an HMAC digest still act as a stable correlation handle?
9. Why can high-entropy tokens use HMAC/digest instead of a slow password KDF?
10. Why not use `Math.random` or timestamps to generate tokens?
11. What does a 256-bit random token mean?
12. Can a token prefix/version be treated as proof of active status?
13. Does the AS need to store raw tokens in order to introspect?
14. What metadata does a verifier record need?
15. Why must the HMAC key not be stored in the same database?
16. Why are key versions needed?
17. Can old digests be re-HMACed when raw tokens are no longer available?
18. When an old key is compromised, how should tokens belonging to that version be handled?
19. Why not use `SHA256(secret + token)` instead of HMAC?
20. When is constant-time comparison meaningful?
21. When is a one-way verifier inappropriate?
22. What use case does envelope encryption solve?
23. What roles do AEAD/AAD/nonce play?
24. Is encryption at rest sufficient if every service has decrypt permission?
25. Should an RS cache the raw token or introspection metadata?
26. Why should the cache HMAC key be separated from the AS verifier key?
27. Does cache eviction revoke the token at the AS?
28. Why must the cache TTL be absolute?
29. Can DPoP/mTLS proofs be shared across requests in cache?
30. What risks does browser `localStorage` carry?
31. How does a BFF reduce token exposure in the browser?
32. Does an `HttpOnly` cookie prevent XSS from sending requests on behalf of the user?
33. What roles do `SameSite` and CSRF controls play?
34. What do iOS Keychain and Android Keystore protect?
35. Does mobile secure storage eliminate device compromise?
36. Why should backends prefer workload identity?
37. How does token exchange help limit audience/scope?
38. Why should tokens not be placed in a message queue?
39. Should Spring `OpaqueTokenIntrospector` add raw tokens to the principal?
40. Which HTTP client loggers need to be checked?
41. What step should migration from plaintext to HMAC start with?
42. When should you revoke/rotate instead of only backfilling verifiers?
43. Why does deleting a DB row not delete backups/PITR?
44. How can dual-writing plaintext become a long-term anti-pattern?
45. How do you prove there are no remaining legacy reads/writes?
46. When is a secret manager needed instead of a DB?
47. What should vault retrieval audits record and not record?
48. Why not log token hash/HMAC to correlate?
49. Which tests prove tokens are not persisted/logged?
50. What criteria allow declaring migration complete?

## 25. Takeaways

**Storing opaque tokens in plaintext turns storage into a repository of bearer credentials.** Anyone who can read the raw token can use it within its audience/scope and validity period until revocation or sender binding prevents replay. "Opaque" only refers to content interpretability; it does not make the token non-sensitive.

Principles to maintain:

- An AS that only needs to verify tokens should prefer storing keyed verifiers, not raw tokens.
- Tokens must have high entropy from a CSPRNG; HMAC keys must be protected outside the DB and versioned.
- HMAC/digests are irreversible; key rotation must be planned from the start.
- If token retrieval is required, use a secret vault/envelope encryption and IAM least privilege.
- RS caches minimal verified introspection metadata; do not persist raw tokens in principals/logs.
- Browsers prefer BFF; native mobile uses Keychain/Keystore; backends use workload identity and short-lived credentials.
- TLS, disk encryption, redaction, and vaults are distinct layers that do not replace data minimization.
- Backups, replicas, logs, traces, queues, crash dumps, and CI artifacts are all part of the data lifecycle.
- If tokens may have been exfiltrated, backfilling HMAC does not revoke copies; evaluate revoke/rotate per incident policy.
- Migration is only complete when raw writes/reads have stopped, legacy copies are handled per retention, and tests prove zero plaintext exposure.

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

**Store evidence to verify tokens, not reusable copies of credentials if the system does not need them.**

### Standards and References

**OAuth and token security:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, clients, and grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling and token disclosure risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and grant-related behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and metadata response.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security guidance.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay protection.
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819): historical threat model; read alongside RFC 9700.

**Secrets, cryptography, and platform storage:**

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage, rotation, and access controls.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): encryption/storage design.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session ID protection/lifecycle.
- [OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): browser storage and localStorage risks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data exclusion.
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): AES-GCM authenticated encryption.
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain_services): iOS/macOS credential storage.
- [Android Keystore System](https://developer.android.com/privacy-and-security/keystore): Android key protection.
- [OWASP Mobile Application Security](https://mas.owasp.org/): mobile storage and app security.

**Framework and observability:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal/SecurityContext handling.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration sources and secret handling considerations.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): avoid sensitive attributes in telemetry.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization and token misuse risks.

*Tokens, keys, schemas, JSON, endpoints, and code snippets are synthetic examples. Cross-check against actual Java/Spring/DB/KMS versions, AS token format, HMAC key lifecycle, and browser/mobile architecture. This STEP 4 lesson only authors educational material; it does not claim tests, migrations, or specialized Content QA in STEP 6 have been executed.*
