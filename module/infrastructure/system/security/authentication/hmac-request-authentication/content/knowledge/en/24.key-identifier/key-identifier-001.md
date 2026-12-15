# What Is Key ID? Key Identifier in HTTP Request Authentication with HMAC

An API receives a request with an `X-Signature` header and wants to verify HMAC-SHA256. The server has thousands of partners, and each partner may own multiple shared secrets during key rotation. A problem arises **even before computing the HMAC**: *which secret should the server retrieve to compute the expected MAC?*

The answer is usually a **Key ID** (*key identifier*): an identifier used to look up **the exact credential/secret and its policy** in a trusted registry. The client sends the key ID along with the signed request, and the server uses the key ID for lookup without **implicitly trusting the client's identity or permissions**. Only after credential selection, status checks, canonical request reconstruction, and MAC, timestamp, and nonce verification succeed may the server create an **authenticated principal**.

The lesson **What Is Key ID** belongs to the **Key identifier** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module aims to design HTTP request authentication with HMAC using a **shared secret** and a canonical request containing method, URI, headers, or body according to a signing contract; verify signatures, prevent replay with timestamp/nonce, manage key rotation, test proxies/gateways, and distinguish **authentication** from **authorization**. This lesson focuses on the role, structure, trustworthiness, and lifecycle of **Key ID**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **key ID** and distinguish it from **secret key**, **client ID**, **principal**, **tenant ID**, **scope**, **signature**, and **protocol version**.
2. Explain why a key ID is a **client-asserted lookup hint**, not an authenticated identity yet, and why **a secret must not be sent** in the key ID header.
3. Design a credential registry with the relationship `keyId → key material + status + audience + principal metadata + policy` and the rule against reusing IDs.
4. Include the key ID in the **HMAC-protected canonical request**, ensuring the server selects **one exact secret** and does not try every secret when the MAC is wrong.
5. Analyze key rotation, overlap, revocation, secret manager, key lookup outages, cache consistency, and client SDK atomic credential pair updates.
6. Practice Java 17 using `Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, `SecureRandom`, `Clock`, and a simulated registry to verify key IDs.
7. Design tests across gateways/proxies, multiple tenants, key ID case sensitivity, duplicate headers, nonce namespaces, and authentication/authorization.
8. Identify risks of key enumeration, data-leaking logs, policy errors, and how to return safe HTTP responses.

## 2. What Is Key ID?

A **Key ID** is **an identifier of a specific credential version** so that the verifier selects the exact provisioned key. In a custom HMAC API, it can be passed via a header:

```http
X-Key-Id: partner-a-202611
```

A client might send a request like this:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_OF_32_BYTE_HMAC>

{"sku":"BK-42","quantity":2}
```

The `<...>` strings here are **placeholders**, not real signatures that can be sent. `partner-a-202611` is merely an illustrative name; production can use a random non-semantic ID, such as a UUID or an opaque system-issued code.

Understand the sequence:

```mermaid
flowchart TD
    A["HTTP request: X-Key-Id = KID"] --> B["Validate single header + key ID syntax"]
    B --> C["Exact registry lookup for KID"]
    C --> D["Credential ACTIVE, valid audience and version?"]
    D -->|No| R["Reject / fail closed"]
    D -->|Yes| E["Retrieve secret via registry/secret manager"]
    E --> F["Build canonical bytes from actually received request"]
    F --> G["Expected HMAC(secret, canonical bytes)"]
    G --> H{"Valid MAC + freshness + nonce claim?"}
    H -->|No| R
    H -->|Yes| I["Create trusted principal from registry"]
    I --> J["Authorization method/tenant/resource/scope"]
```

**Key ID is the lookup address for a secret, not the secret itself.** It may appear on the wire and be observed, whereas **secret bytes must not be sent**. An actor who knows the key ID but **does not know the corresponding secret** cannot generate a valid MAC for a new request.

### Must a key ID be identical to the client ID?

**No.** One client can have multiple credentials:

```text
clientId = partner-a
  ├── keyId = partner-a-202611  → secret A
  └── keyId = partner-a-202702  → secret B
```

This is a normal rotation scenario: both keys can be **ACTIVE during the overlap period**, both mapping to the same principal `partner-a` while using **different secret bytes**.

## 3. What Key ID Is Not

| Concept | What is it? | Can it replace key ID or secret? |
| --- | --- | --- |
| **Key ID** (`kid`) | Lookup label/handle for a specific credential. | Not proof of key possession. |
| **Shared secret** | Secret bytes used as input to HMAC. | **Must not** be put into `X-Key-Id` or logs/URLs/headers. |
| **Client ID** | Identifier of the application/partner owning the credential. | Does not necessarily identify **a single secret version**. |
| **Principal** | **Verified** identity issued to the security context. | Must not be created from an unverified key ID alone. |
| **Tenant ID** | Data space or organization to which a request is bound. | Do not infer from key ID string or client-asserted header. |
| **Scope/role** | Potential permissions of the principal. | Cannot infer "admin" from a key ID name. |
| **Signature** | MAC computed from secret and canonical bytes; may be Base64-encoded. | Not used as a key ID to look up a secret. |
| **Protocol version** | Signing rules: algorithm, canonical fields, encoding. | Do not use a key ID suffix to guess the algorithm. |
| **Key material reference** | Internal handle to secret manager/HSM or vault. | Should not expose raw vault paths/internal store names on the wire. |

A key ID like `admin-prod-key` **does not mean** the caller is an admin. Even if a key ID looks like it belongs to client A, the mapping from the registry must be checked **after verifying the signature and freshness** before concluding the principal is A.

**Trust recognition rule:**

```text
HTTP header X-Key-Id         = untrusted input / lookup hint
Trusted credential registry  = source of policy + secret metadata
Correct HMAC + freshness     = cryptographic authentication checks
Nonce claimed atomically     = anti-replay check
Authenticated principal      = output only after all checks succeed
Authorization               = separate decision for the actual action
```

### Is Key ID secret information?

Cryptographically, **a key ID does not need to be kept secret** for HMAC to be secure: an attacker who knows the key ID without the secret still cannot sign a new request. However, a key ID can hint at customers, environments, rotation schedules, or credential counts. Therefore, production should use opaque, hard-to-interpret IDs where appropriate and limit unnecessary logs/telemetry.

Do not use a key ID as a bearer token. If merely knowing the key ID is enough to log in or call an API, the system is no longer performing HMAC authentication as intended.

## 4. Credential Registry: Where Key ID Becomes Meaningful

On the server, the key ID is looked up in a **protected registry**. Example model:

| Field | Example | Role |
| --- | --- | --- |
| `keyId` | `partner-a-202611` | Unique lookup key within registry scope. |
| `clientId` | `partner-a` | Application principal after authentication. |
| `tenantId` | `tenant-42` | Input for tenant policy; does not automatically grant all permissions. |
| `audience` | `orders-api-prod` | Binds the credential to the right service/environment. |
| `scheme` | `HMAC-SHA256-V1` | Accepted protocol and canonicalization. |
| `state` | `ACTIVE` | Credential lifecycle state. |
| `validFrom` | `2026-11-01T00:00:00Z` | Timestamp when the credential becomes valid. |
| `validUntil` | `2027-03-01T00:00:00Z` | Expiration boundary, e.g., **exclusive**. |
| `secretRef` | `secret-manager://opaque-reference` | **Internal** reference to the secret; never sent on the wire. |
| `scopes` | `orders:read`, `orders:create` | Entitlements for the authorization layer to evaluate next. |

The table above is an **illustrative design**, not a standard HTTP schema. Some systems place `scheme` and `audience` on the **credential**, while others set them per **API deployment** and ensure the registry is partitioned. The mandatory requirement is that the verifier determines **one unambiguous policy** and does not accept arbitrary algorithm/key descriptions supplied by the client without control.

### Three Invariants to Enforce on the Registry

1. **One ID maps to one unambiguous credential version at a time.** Do not allow two clients or two different secrets to share an ambiguous lookup key within the same verification space.
2. **Never recycle a key ID for a new secret** within the protected scope; when rotating, issue a new ID. Recycling IDs can make audits, nonce namespaces, and cache state ambiguous, especially while old requests remain valid.
3. **Never derive the principal by parsing the ID.** A string like `partner-a-202611` may exist only for operator readability; the source of the principal is **verified registry metadata**.

### Global ID or Per-Audience ID?

If the lookup key is `(audience,keyId)`, the same key ID string **can exist** in two different audiences, provided the API defines consistent partitions, secrets, and replay namespaces. If lookup is by `keyId` alone, the ID should be **unique across the registry accessed by the verifier**.

Do not accidentally take the audience from a client-asserted header and use it to select a secret from another environment. Audience must come from a **trusted endpoint/virtual host or verifier configuration**, and should appear in the canonical request.

## 5. Key ID Format: Stable, Clear, and Unambiguous

There is no universal mandatory `X-Key-Id` syntax for all HMAC APIs. Therefore, you must publish a **grammar** and process the value strictly.

Example V1 contract:

```text
Header: X-Key-Id
Allowed: ASCII lowercase letters a-z, digits 0-9, '.', '_' and '-'
Length:  1 to 64 characters
Regex:   [a-z0-9][a-z0-9._-]{0,63}
Example: partner-a-202611
```

Why impose limits?

- **Bounded length:** prevents oversized request headers and reduces pressure on lookups, logs, and indexes.
- **ASCII and character allowlist:** prevents confusable Unicode, newline/control characters, path traversal, and inconsistent serialization.
- **No whitespace/CRLF:** eliminates header injection opportunities and parser disagreements.
- **Preserve the value:** HTTP **field names** are case-insensitive, but the key ID value is a **policy-defined identifier**; do not implicitly casefold or trim internally to "fix" it.
- **Format does not grant permissions:** admin/client privileges cannot be inferred from an `admin` or `partner` prefix.

**Case sensitivity is a contract decision**, not a default property of every system. The illustrative V1 only accepts lowercase ASCII, so `Partner-A-202611` is rejected; do not silently convert it to lowercase and select the wrong credential. If a system allows both upper and lower case, it still needs an unambiguous identifier model and stable matching rules.

### Header Name and Header Value Must Be Handled Differently

The following two fields refer to **one HTTP header name**:

```http
X-Key-Id: partner-a-202611
x-key-id: partner-a-202611
```

In HTTP, **field names are case-insensitive**. However, if both appear **in the same request** as above, that is a **duplicate security header** and should be rejected rather than picking first/last or merging into `partner-a-202611, partner-a-202611`.

Conversely:

```http
X-Key-Id: partner-a-202611
X-Key-Id: Partner-A-202611
```

This is not "the same key ID differing only by case": under the V1 contract, the second value is **invalid**. The server must block duplicates right at the **trusted HTTP ingress**, before a framework merges, trims, or normalizes security fields.

## 6. Key ID Must Be Included in the Signed Canonical Request

**Key ID selects the secret used to verify.** This raises a question: since the key ID is already sent in the request, does it need to be **signed itself**?

**Yes, under this lesson's V1 contract.** Including the key ID in the canonical string ensures an attacker cannot **swap the credential identifier** while keeping the MAC of an old request, even if the registry is misconfigured or multiple credentials accidentally share the same secret.

Example custom canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The `sha256:<...>` line is an illustrative placeholder: the client must replace it with the **64 lowercase hex characters** of the SHA-256 over the **raw body bytes**.

Contract:

| Component | Illustrative rule |
| --- | --- |
| Version | First line `HMAC-SHA256-V1`; not auto-selected via key ID suffix. |
| Audience | `orders-api-prod`, determined by verifier and credential registry. |
| Method | Exact `POST`. |
| Target | Origin-form raw path/query `/v1/orders?channel=partner`. |
| `Content-Type` | Single value `application/json`, canonical lowercase name. |
| `X-Key-Id` | Single value `partner-a-202611`, signed verbatim. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed, ±300-second window. |
| `X-Nonce` | 16 random bytes, Base64URL unpadded, signed and claimed once. |
| Body | SHA-256 of raw content bytes; `Content-Encoding` disallowed in V1. |
| Byte encoding | UTF-8, LF between lines, **no trailing LF**. |
| Signature wire | Header `X-Signature: v1=` + standard padded Base64 of full 32-byte HMAC-SHA256. |

Formula:

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequestWithHex}(D)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K_{\mathrm{keyId}}, C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

**The `X-Signature` header is not itself included in the canonical string** (to avoid circularly signing the signature itself). By contrast, key ID, timestamp, and nonce are client-supplied inputs that directly affect authentication decisions and therefore **must be included in the HMAC-protected data**.

### What happens if the key ID is changed while keeping the signature?

Suppose the client signs:

```text
x-key-id:partner-a-202611
signature: v1=<MAC_WITH_SECRET_A>
```

An attacker changes it to:

```text
x-key-id:partner-a-202702
signature: v1=<SAME_OLD_MAC>
```

The server looks up secret B (if the new ID exists), constructs the canonical string containing **the new key ID**, and compares the expected MAC against the old signature. The request must be rejected. Do not run a loop "if B doesn't match, try A to rescue the request."

### What if two key IDs accidentally share the same secret?

Even if the registry is misconfigured and A and B use the same secret bytes, **signing the key ID** still produces two different canonical strings. However, **never treat that as an excuse to reuse secrets**: secure rotation requires an **independent new secret**, issued and revoked according to the proper lifecycle.

## 7. Looking Up Key ID Correctly: One Lookup, One Secret

A verifier can receive the `X-Key-Id` header before having cryptographic proof. That enables looking up the secret, but also creates attack surfaces such as key enumeration, lookup DoS, or policy confusion.

Safe sequence:

```mermaid
sequenceDiagram
    participant C as Client sending request
    participant G as Trusted ingress
    participant R as Credential registry / secret manager
    participant V as HMAC verifier
    participant N as Shared nonce store
    participant B as Backend

    C->>G: Key ID + timestamp + nonce + signature
    G->>G: Validate framing, signed header uniqueness
    G->>V: RequestView of method/raw target/body
    V->>V: Strict key ID grammar
    V->>R: Exact lookup (trustedAudience, keyId)
    R-->>V: Credential metadata + exact secret or not found
    V->>V: ACTIVE, audience, scheme, validity time
    V->>V: Canonical bytes include key ID and HMAC verify
    V->>V: Signed timestamp freshness
    V->>N: Atomic claim (audience, keyId, nonce)
    N-->>V: Claimed / exists / unavailable
    alt Authentication succeeds
        V-->>G: Authenticated principal from registry
        G->>B: Trusted security context
        B->>B: Authorization method/resource/tenant
    else HMAC/credential/freshness/replay invalid
        V-->>G: Rejected, no principal
    else Registry/provider/nonce store unavailable
        V-->>G: Unavailable, fail closed
    end
```

Keep in mind:

1. **Select one credential** via exact lookup. Revoked status, wrong audience, expiration, or non-existent key ID causes authentication to fail.
2. **Do not find the secret by signature** (trying hundreds of keys in turn until a MAC matches). That wastes CPU, breaks auditing, and increases the risk of accepting an unauthorized credential.
3. **Do not modify the key ID** for fuzzy lookup by prefix, ignoring case, trimming content, or arbitrary URL decoding.
4. **Do not derive the algorithm from the key ID**, such as a `-sha512` suffix to switch providers automatically. Algorithm/version is an explicit policy of the endpoint and registry.
5. **Do not create a principal from the key ID before MAC.** Mapping to `clientId` is registry data, not to be published to the backend until the request is verified.
6. **Do not proceed when the registry/secret manager fails.** Unable to verify with the right key means **fail closed**, distinct from "key does not exist."

### Key Enumeration and Response Timing

If an API returns:

```json
{"error":"key partner-a-202611 exists but MAC is wrong"}
```

an attacker can probe for valid IDs without knowing the secret. Similarly, a registry lookup that is noticeably faster or slower between existing and non-existent keys can create a side-channel signal.

Practical defenses include: **generic external responses for authentication errors**, rate limits/quotas, opaque non-semantic IDs where needed, consistent caching/lookup policy, monitoring anomalous queries, and minimizing processing time differences if the threat model is sensitive. **`MessageDigest.isEqual` makes MAC byte comparison safer, but it does not automatically make the entire lookup/verification path constant-time.**

## 8. Key ID and Key Lifecycle: Create, Activate, Rotate, Revoke

A key ID is useful because it allows **each secret to have its own lifecycle**.

| State | Meaning | Verifier handling |
| --- | --- | --- |
| `PROVISIONED` / `PENDING` | Credential issued but not yet enabled for use. | Do not accept before ACTIVE. |
| `ACTIVE` | Credential allowed to authenticate within audience and validity window. | May select secret to verify. |
| `OVERLAP` (operational state or policy) | Old and new secrets are **simultaneously ACTIVE** during transition. | Each request uses exactly one key ID and its corresponding secret. |
| `REVOKED` | Credential revoked due to incident, contract end, or security requirement. | **Reject** even if MAC was once valid and timestamp is fresh. |
| `EXPIRED` | Past `validUntil` per policy. | **Reject**; do not revive merely because the request was signed before expiry. |
| `DELETED` | Key material deleted per retention/audit policy. | Do not use to verify new requests. |

This is an illustrative state model, not a universal standard API. For systems using `OVERLAP`, implementation may simply be **two `ACTIVE` credentials** rather than needing a separate `OVERLAP` enum.

### A Concrete Rotation Schedule

```text
Client principal: partner-a
Audience: orders-api-prod

Key ID                 Secret     State
partner-a-202611       Secret A   ACTIVE (overlap)
partner-a-202702       Secret B   ACTIVE (new)
partner-a-202608       Secret Z   REVOKED
```

Safe procedure:

1. **Provision** an **independent new** secret B and a new key ID B; register the exact principal/audience/scopes, validity, and key policy.
2. **Distribute the `(keyIdB, secretB)` pair securely** to the client. The client must read configuration as an **immutable snapshot**, never reading the ID from the new version and the secret from the old version.
3. **Overlap:** allow A and B to both be ACTIVE during a controlled window. The verifier looks up **exactly one secret** per request's key ID.
4. **Cutover:** the client begins signing with ID B and secret B. Monitor request ratios by filtered credential ID without logging secrets.
5. **Revoke A** once cutover is confirmed, or immediately upon compromise; do not continue accepting requests from A just because the timestamp/nonce is still valid.
6. **Retain audit metadata** long enough per policy without keeping old secrets longer than necessary. Do not reuse ID A for secret C.

### Why must both key ID and secret be changed?

If only `X-Key-Id` changes without changing the secret, rotation **creates no new cryptographic key**, and can break signatures because key ID is a signed field. If only the secret changes while keeping the same ID in a cached registry, client and server may use **two different secrets under the same ID**, causing intermittent failures and unreliable audits.

**Credential changes should be a version-consistent operation**: the client picks one pair, the server looks up one registry record, and status/validity information has clear caching and revocation strategies.

## 9. Key ID, Principal, and Authorization: Three Separate Layers

Suppose the registry records:

```text
keyId:    partner-a-202611
clientId: partner-a
tenantId: tenant-42
scopes:   [orders:read]
```

A request with a valid HMAC, fresh timestamp, and new nonce can establish principal `partner-a`. But if the request is:

```http
POST /v1/orders?channel=partner
```

and the API requires scope `orders:create`, the authorization layer must **reject**, typically with `403 Forbidden`.

| Layer | Question | Primary data |
| --- | --- | --- |
| **Lookup** | Which credential does this key ID correspond to? | Untrusted `X-Key-Id` + credential registry. |
| **Authentication** | Does the request have a valid MAC from an ACTIVE secret, right audience, fresh, and non-replayed? | Canonical bytes, secret, timestamp, nonce. |
| **Principal creation** | Which client/tenant is the authenticated sender? | Metadata from registry, **not** from client headers. |
| **Authorization** | Is the principal allowed to call this method on this resource/tenant? | Scope/role, tenant/resource ownership, business policy. |
| **Business validation** | Are the payload and business state valid? | Schema, ETag, quota, transaction, domain rules. |

Do not promote headers like `X-Client-Id: admin` or `X-Tenant-Id: root` into a principal merely because the request carries a seemingly valid `X-Key-Id`. Those headers remain **untrusted input** unless verified/bound across an explicit trust boundary.

## 10. Java 17: Key ID Lookup Model and Full HMAC Verification

The following example is a **standalone Java 17 program** using only the JDK. It does **not** open HTTP sockets: the `SignedRequest` input simulates fields **already validated by HTTP ingress**. The goal is to demonstrate that key ID is used **to locate the right credential**, not as a trusted identity before HMAC.

The demo includes:

- Lowercase ASCII key ID grammar, maximum 64 characters.
- A registry mapping `keyId → Credential`; one client has **two ACTIVE keys with different secrets**, and one old REVOKED key.
- Audience `orders-api-prod`, version `HMAC-SHA256-V1`, and time validity policy for credentials.
- Canonical request containing `x-key-id`, method, raw target, Content-Type, timestamp, nonce, and SHA-256(raw body).
- Full 32-byte HMAC-SHA256, `v1=` + standard padded Base64; comparing raw bytes with `MessageDigest.isEqual`.
- Freshness ±300 seconds and 16-byte CSPRNG Base64URL unpadded nonce.
- `LocalNonceStore` atomic **within the same test JVM**, insufficient to replace a production distributed store.
- `Authenticated` result only when key/policy, HMAC, timestamp, and nonce all pass; `Rejected`/`Unavailable` carry no principal.
- Tests for swapping key ID while keeping signature, unknown ID, revoked key, registry failure, replay, and two threads claiming the same nonce.

**For learning purposes only:** credential secrets are fake test data, the registry and nonce store are in-memory, and the code lacks a real HTTP parser/TLS/secret manager/authorization engine. Do not use directly for public endpoints.

Save file `KeyIdentifierHmacDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class KeyIdentifierHmacDemo {
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final long WINDOW_SECONDS = 300;
    private static final long NONCE_MARGIN_SECONDS = 30;

    private KeyIdentifierHmacDemo() {}

    public enum KeyState { ACTIVE, REVOKED }

    public enum RejectCode {
        BAD_REQUEST, INVALID_CREDENTIAL, INVALID_SIGNATURE,
        NOT_FRESH, NONCE_REPLAY
    }

    public enum FailureCode {
        CREDENTIAL_REGISTRY, CRYPTO_PROVIDER, NONCE_STORE
    }

    public sealed interface AuthenticationResult
            permits Authenticated, Rejected, Unavailable {}

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record Authenticated(
            Principal principal, String credentialId,
            String scheme, Instant verifiedAt)
            implements AuthenticationResult {}

    public record Rejected(RejectCode reason)
            implements AuthenticationResult {}

    public record Unavailable(FailureCode reason)
            implements AuthenticationResult {}

    public record Credential(
            String keyId, String clientId, String tenantId,
            String audience, String scheme, KeyState state,
            Instant validFrom, Instant validUntil,
            byte[] secret, Set<String> scopes) {
        public Credential {
            secret = secret.clone();
            scopes = Set.copyOf(scopes);
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] rawBody,
            String signature) {
        public SignedRequest {
            if (rawBody != null) {
                rawBody = rawBody.clone();
            }
        }
        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    public static class RegistryFailure extends Exception {}
    public static class NonceFailure extends Exception {}

    public interface KeyRegistry {
        Credential lookup(String keyId) throws RegistryFailure;
    }

    public static final class LocalRegistry implements KeyRegistry {
        private final Map<String, Credential> credentials;
        private final boolean offline;

        public LocalRegistry(
                Map<String, Credential> credentials, boolean offline) {
            this.credentials = Map.copyOf(credentials);
            this.offline = offline;
        }

        @Override
        public Credential lookup(String keyId) throws RegistryFailure {
            if (offline) {
                throw new RegistryFailure();
            }
            return credentials.get(keyId);
        }
    }

    public interface NonceStore {
        boolean claim(String key, Instant expiresAt, Instant now)
                throws NonceFailure;
    }

    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        // Atomic ONLY within ONE JVM; production needs a shared store.
        @Override
        public synchronized boolean claim(
                String key, Instant expiresAt, Instant now) {
            if (!expiresAt.isAfter(now)) {
                return false;
            }
            expiries.entrySet().removeIf(
                    entry -> !entry.getValue().isAfter(now));
            if (expiries.containsKey(key)) {
                return false;
            }
            expiries.put(key, expiresAt);
            return true;
        }
    }

    // Custom grammar for this demo, NOT a universal rule for all HMAC APIs.
    private static boolean validKeyId(String id) {
        return id != null
                && id.matches("[a-z0-9][a-z0-9._-]{0,63}");
    }

    private static Instant parseTimestamp(String timestamp) {
        if (timestamp == null || !timestamp.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp syntax");
        }
        try {
            Instant parsed = Instant.parse(timestamp);
            if (!parsed.truncatedTo(ChronoUnit.SECONDS)
                    .toString().equals(timestamp)) {
                throw new IllegalArgumentException("Noncanonical time");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Bad timestamp value", invalid);
        }
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null || nonce.length() != 22) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null
                || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || !validKeyId(r.keyId())
                || !validNonce(r.nonce())
                || r.rawBody() == null
                || r.rawBody().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.rawBody()));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Demo provisioning policy requires a random secret >= 32 bytes.
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Invalid credential policy");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    private static byte[] decodeSignature(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String base64 = wire.substring(SIGNATURE_PREFIX.length());
        if (!base64.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(base64);
            return bytes.length == 32
                    && Base64.getEncoder().encodeToString(bytes)
                            .equals(base64) ? bytes : null;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    public static AuthenticationResult authenticate(
            SignedRequest request, KeyRegistry registry,
            NonceStore nonceStore, Clock clock) {
        if (!validShape(request)) {
            return new Rejected(RejectCode.BAD_REQUEST);
        }

        Instant now = clock.instant();
        Credential c;
        try {
            c = registry.lookup(request.keyId());
        } catch (RegistryFailure unavailable) {
            return new Unavailable(FailureCode.CREDENTIAL_REGISTRY);
        }

        if (c == null || c.state() != KeyState.ACTIVE
                || !AUDIENCE.equals(c.audience())
                || !VERSION.equals(c.scheme())
                || !request.keyId().equals(c.keyId())
                || now.isBefore(c.validFrom())
                || !now.isBefore(c.validUntil())) {
            return new Rejected(RejectCode.INVALID_CREDENTIAL);
        }

        byte[] supplied = decodeSignature(request.signature());
        if (supplied == null) {
            return new Rejected(RejectCode.INVALID_SIGNATURE);
        }
        try {
            // Exact secret of the looked-up key ID; DO NOT try other keys.
            byte[] expected = hmac(
                    c.secret(), canonicalBytes(request));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return new Rejected(RejectCode.INVALID_SIGNATURE);
            }
        } catch (GeneralSecurityException cryptoFailure) {
            return new Unavailable(FailureCode.CRYPTO_PROVIDER);
        }

        Instant signedTime = parseTimestamp(request.timestamp());
        if (signedTime.isBefore(now.minusSeconds(WINDOW_SECONDS))
                || signedTime.isAfter(now.plusSeconds(WINDOW_SECONDS))) {
            return new Rejected(RejectCode.NOT_FRESH);
        }

        // Per-credential/audience nonce namespace, excluding timestamp.
        String nonceKey = "replay:v1:" + AUDIENCE + ":"
                + c.keyId() + ":" + request.nonce();
        Instant expiresAt = signedTime.plusSeconds(
                WINDOW_SECONDS + NONCE_MARGIN_SECONDS);
        try {
            if (!nonceStore.claim(nonceKey, expiresAt, now)) {
                return new Rejected(RejectCode.NONCE_REPLAY);
            }
        } catch (NonceFailure unavailable) {
            return new Unavailable(FailureCode.NONCE_STORE);
        }

        // Do not use keyId/headers as principal before HMAC + nonce pass.
        Principal trusted = new Principal(
                c.clientId(), c.tenantId(), c.scopes());
        return new Authenticated(trusted, c.keyId(), VERSION, now);
    }

    private static String newNonce(SecureRandom random) {
        byte[] raw = new byte[16];
        random.nextBytes(raw);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw);
    }

    // Fixture-only signer: production clients read credentials
    // from a secret manager alongside the body/URI to be sent.
    public static SignedRequest signForTest(
            Credential c, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", TARGET, TYPE, false,
                c.keyId(), timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid signed fixture");
        }
        String signature = SIGNATURE_PREFIX
                + Base64.getEncoder().encodeToString(
                    hmac(c.secret(), canonicalBytes(unsigned)));
        return new SignedRequest(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false, c.keyId(),
                timestamp, nonce, body, signature);
    }

    private static Authenticated expectAuthenticated(
            AuthenticationResult result) {
        if (!(result instanceof Authenticated)) {
            throw new AssertionError(
                    "Expected Authenticated, got " + result);
        }
        return (Authenticated) result;
    }

    private static void expectRejected(
            RejectCode expected, AuthenticationResult result) {
        if (!(result instanceof Rejected)) {
            throw new AssertionError(
                    "Expected rejection, got " + result);
        }
        Rejected rejected = (Rejected) result;
        if (rejected.reason() != expected) {
            throw new AssertionError(
                    "Expected " + expected + ", got " + rejected.reason());
        }
    }

    public static void main(String[] args) throws Exception {
        // Fake secrets for TEST ONLY; independent keys.
        byte[] keyA = new byte[32];
        byte[] keyB = new byte[32];
        byte[] keyOld = new byte[32];
        Arrays.fill(keyA, (byte) 0x41);
        Arrays.fill(keyB, (byte) 0x42);
        Arrays.fill(keyOld, (byte) 0x43);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2027-12-31T23:59:59Z");
        Credential a = new Credential(
                "partner-a-202611", "partner-a", "tenant-42",
                AUDIENCE, VERSION, KeyState.ACTIVE,
                from, until, keyA, Set.of("orders:read"));
        Credential b = new Credential(
                "partner-a-202702", "partner-a", "tenant-42",
                AUDIENCE, VERSION, KeyState.ACTIVE,
                from, until, keyB, Set.of("orders:read"));
        Credential revoked = new Credential(
                "partner-a-202608", "partner-a", "tenant-42",
                AUDIENCE, VERSION, KeyState.REVOKED,
                from, until, keyOld, Set.of("orders:read"));

        KeyRegistry registry = new LocalRegistry(
                Map.of(a.keyId(), a, b.keyId(), b,
                        revoked.keyId(), revoked), false);
        LocalNonceStore nonces = new LocalNonceStore();
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T02:00:00Z";

        SignedRequest signedA = signForTest(
                a, timestamp, newNonce(random), body);
        Authenticated resultA = expectAuthenticated(
                authenticate(signedA, registry, nonces, fixed));
        if (!"partner-a".equals(resultA.principal().clientId())
                || !a.keyId().equals(resultA.credentialId())) {
            throw new AssertionError("Wrong principal or credential A");
        }

        // Replaying exact request: MAC is still valid but nonce was claimed.
        expectRejected(RejectCode.NONCE_REPLAY,
                authenticate(signedA, registry, nonces, fixed));

        // Swapping X-Key-Id to B while keeping A's signature:
        // server looks up B and builds canonical containing B -> MAC mismatch.
        SignedRequest swapped = new SignedRequest(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false, b.keyId(),
                signedA.timestamp(), signedA.nonce(),
                signedA.rawBody(), signedA.signature());
        expectRejected(RejectCode.INVALID_SIGNATURE,
                authenticate(swapped, registry, nonces, fixed));

        // Rotation: key B ACTIVE, independent secret B, principal remains A.
        SignedRequest signedB = signForTest(
                b, timestamp, newNonce(random), body);
        Authenticated resultB = expectAuthenticated(
                authenticate(signedB, registry, nonces, fixed));
        if (!resultA.principal().clientId()
                    .equals(resultB.principal().clientId())
                || !b.keyId().equals(resultB.credentialId())) {
            throw new AssertionError("Rotation mapping failed");
        }

        // Old credential REVOKED, even if signature used the valid old secret.
        SignedRequest signedOld = signForTest(
                revoked, timestamp, newNonce(random), body);
        expectRejected(RejectCode.INVALID_CREDENTIAL,
                authenticate(signedOld, registry, nonces, fixed));

        // Non-existent ID: must not try all secrets until matching.
        SignedRequest unknown = new SignedRequest(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false, "missing-key",
                signedA.timestamp(), newNonce(random),
                signedA.rawBody(), signedA.signature());
        expectRejected(RejectCode.INVALID_CREDENTIAL,
                authenticate(unknown, registry, nonces, fixed));

        // Grammar disallows casefolding values or using slash/colon.
        SignedRequest invalidId = new SignedRequest(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false, "Partner/A:Admin",
                signedA.timestamp(), newNonce(random),
                signedA.rawBody(), signedA.signature());
        expectRejected(RejectCode.BAD_REQUEST,
                authenticate(invalidId, registry, nonces, fixed));

        // Registry failure: DO NOT allow request through by default.
        KeyRegistry offline = new LocalRegistry(
                Map.of(a.keyId(), a), true);
        SignedRequest anotherA = signForTest(
                a, timestamp, newNonce(random), body);
        AuthenticationResult unavailable = authenticate(
                anotherA, offline, nonces, fixed);
        if (!(unavailable instanceof Unavailable failure)
                || failure.reason() != FailureCode.CREDENTIAL_REGISTRY) {
            throw new AssertionError("Registry outage failed open");
        }

        // Two threads send the same new request: only 1 claim succeeds.
        SignedRequest race = signForTest(
                a, timestamp, newNonce(random), body);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<AuthenticationResult> task = () -> {
            start.await();
            return authenticate(race, registry, nonces, fixed);
        };
        try {
            Future<AuthenticationResult> f1 = pool.submit(task);
            Future<AuthenticationResult> f2 = pool.submit(task);
            start.countDown();
            AuthenticationResult r1 = f1.get();
            AuthenticationResult r2 = f2.get();
            int accepted = (r1 instanceof Authenticated ? 1 : 0)
                    + (r2 instanceof Authenticated ? 1 : 0);
            int replayed = (r1 instanceof Rejected x
                    && x.reason() == RejectCode.NONCE_REPLAY ? 1 : 0)
                    + (r2 instanceof Rejected y
                    && y.reason() == RejectCode.NONCE_REPLAY ? 1 : 0);
            if (accepted != 1 || replayed != 1) {
                throw new AssertionError("Atomic nonce claim failed");
            }
        } finally {
            pool.shutdownNow();
        }

        // Although authenticated, A lacks the orders:create scope.
        if (resultA.principal().scopes().contains("orders:create")) {
            throw new AssertionError("Authorization bypass");
        }

        System.out.println(
                "Key ID lookup, rotation, signing and replay checks passed.");
    }
}
```

### How to Run and Read the Result

Compile and run with **JDK 17**:

```text
javac KeyIdentifierHmacDemo.java
java KeyIdentifierHmacDemo
```

If assertions throw no errors, the expected final line is:

```text
Key ID lookup, rotation, signing and replay checks passed.
```

The tests in `main` demonstrate:

- **Valid Key A:** lookup `partner-a-202611` → secret A → valid MAC → new nonce → principal `partner-a`, credential ID recorded accurately as A.
- **Replay of exact request A:** MAC still valid, but nonce already used → `NONCE_REPLAY`.
- **Swapped ID:** changing `X-Key-Id` to B while keeping A's MAC → `INVALID_SIGNATURE`; verifier **does not** try A to "rescue" the request.
- **Rotation:** secret B and key ID B authenticate validly and still map to the same `clientId=partner-a`.
- **Revocation:** an old `REVOKED` key does not authenticate even when the test fixture knows the old secret.
- **Unknown ID:** credential not found → rejected; no principal issued and no other keys tried.
- **Malformed ID:** IDs containing slashes, colons, or uppercase characters violating V1 grammar are rejected.
- **Registry outage:** returns `Unavailable(CREDENTIAL_REGISTRY)`, creates no principal.
- **Concurrent replay:** two threads submit requests with the same nonce against a shared store in one JVM; only one is authenticated and one replay is blocked.
- **Authentication vs. authorization:** principal has `orders:read` scope but lacks `orders:create`; the backend must reject order creation.

**Demo limitations:** Does not open HTTP connections, catch duplicate headers on the wire, use TLS, connect to a secret manager, provide a distributed nonce store, include an authz engine, or prove production cluster consistency. The code is solely a core test to distinguish key ID, secret, and principal.

## 11. Key ID in Client SDKs: Avoiding Credential Pair Mismatches

A common operational bug occurs when a client SDK **hot-reloads a key rotation**:

```java
// WRONG if the two properties are updated at different times:
String keyId = config.getCurrentKeyId();   // Might be key B.
byte[] secret = config.getCurrentSecret();  // Might still be secret A.
```

The request sends `X-Key-Id: B` while computing HMAC with secret A. The verifier fetches secret B from the registry and returns a MAC mismatch. Rather than opening a fallback path to try secret A, design an **immutable credential snapshot**:

```java
record SigningCredential(String keyId, byte[] secret) {
    SigningCredential {
        secret = secret.clone();
    }
    @Override
    public byte[] secret() {
        return secret.clone();
    }
}

// Atomically update the entire reference during rotation.
java.util.concurrent.atomic.AtomicReference<SigningCredential> current =
        new java.util.concurrent.atomic.AtomicReference<>(
                new SigningCredential("partner-a-202611", oldSecret));

// When a valid credential B is provisioned:
current.set(new SigningCredential("partner-a-202702", newSecret));

// Within ONE HTTP attempt:
SigningCredential selected = current.get();
String keyIdForHeader = selected.keyId();
byte[] secretForHmac = selected.secret();
```

This is an **illustrative snippet**: `oldSecret` and `newSecret` are provisioned from a secure source. Do not place secrets in unprotected plaintext config, logs, or UIs. The client must build both the canonical request and the HTTP header from **one `selected` snapshot**.

### Does Key ID need to be signed on request retries?

**Yes.** When retrying with a new timestamp/nonce, the client re-signs the full canonical request, including the key ID from the credential selected for that attempt. If a retry happens right during rotation A → B, two attempts may use two different key IDs while still mapping to the same principal.

If the endpoint has an **idempotency key**, it usually remains stable for the same business intent across retries; **nonce and timestamp must be fresh per attempt**. The endpoint's signing contract should sign the idempotency key if it affects business processing. The illustrative V1 omits this field; adding a field requires a **new contract/version** or an agreed extension policy, never silently altering the canonical format.

## 12. Key ID, Timestamp, and Nonce: Distinct Namespaces

HMAC authentication typically involves at least three independent identifiers:

| Identifier | Lifecycle | Namespace |
| --- | --- | --- |
| **Key ID** | One credential version; lives until revoked/deleted per policy. | Registry lookup by audience or verification space. |
| **Nonce** | Fresh per HTTP attempt; server remembers for the freshness lifetime. | Typically `(audience,keyId,nonce)` per V1 contract. |
| **Idempotency-Key** (if supported by API) | One business intent; preserved across retries. | Typically `(audience,clientId,tenantId,idempotencyKey)`. |

**Why does the replay key include the key ID?** Because two different ACTIVE credentials might generate colliding nonces without meaning it is the **same signed attempt**. The replay namespace `(audience,keyId,nonce)` enforces anti-replay per credential.

However, some systems require **a nonce never to be reused across rotation** for the same client. In that case, the replay key can be scoped by **authenticated client ID**. That is a threat-model/contract choice, not something inferred from an `X-Key-Id` header alone.

### Nonce TTL When Key ID Changes

With a freshness window `now - 300s ≤ signedTimestamp ≤ now + 300s`, a request can be accepted from `T - 300s` to `T + 300s`. Therefore, a claimed nonce entry must live at least until:

```text
nonceExpiresAt = signedTimestamp + allowedPast + safetyMargin
```

If deleted exactly 300 seconds from **the earliest receipt**, a request with a future timestamp could remain fresh after the nonce expires. That could reopen a replay window, **regardless of whether the key ID is valid**.

**Credential revocation and the nonce store are two independent mechanisms:** revoking a key must immediately block all new requests per policy even if a nonce has never been used; the nonce store blocks replaying requests under a still-valid key.

## 13. Multi-Tenant and Audience: Key ID Must Not Act as an Arbitrary Router

A company has an API serving multiple tenants and environments:

```text
api.orders.example / orders-api-prod
sandbox.orders.example / orders-api-sandbox
tenant-42 / tenant-99
```

If the verifier receives `X-Key-Id` and **infers the environment or tenant from the prefix** of the key ID, an attacker can assert a different value to reach the wrong registry or business route. Separate clearly:

- **Trusted routing context:** verified post-ingress endpoint/authority, tenant/resource from router and policy.
- **Credential registry mapping:** key ID selects a record within the **right audience**, mapping to the provisioned client/tenant.
- **HMAC binding:** canonical request includes audience and raw method/target, body/signed headers.
- **Authorization:** the authenticated principal must have permissions on the **actual tenant/resource**.

A dangerous example:

```text
X-Key-Id: tenant-admin
X-Tenant-Id: tenant-root
X-Authenticated-Client: admin
```

These three headers **do not prove admin privileges**. If the backend selects the tenant from `X-Tenant-Id` without binding it to the principal and resource, cross-tenant access can occur even with a valid HMAC for another credential.

### What are the benefits of an opaque Key ID?

An **opaque** Key ID, containing no customer/tenant name or expiration date in the string, reduces coupling with business metadata and avoids leaking customer layouts via headers. A server-issued UUID/random ID also limits guessing useful IDs, though **it does not replace** rate limits, registry ACLs, HMAC verification, or authorization.

Do not treat key ID unpredictability as a security layer replacing the secret. A high-entropy ID is just hard-to-guess metadata; possession of the ID **is not** authentication.

## 14. Proxy/Gateway and Key ID Header: Testing Real Boundaries

Requests may pass through a CDN, TLS terminator, API gateway, and service mesh before reaching the verifier.

| Transformation | Impact | Control/Test |
| --- | --- | --- |
| HTTP/1.1 → HTTP/2 lowercases `X-Key-Id` to `x-key-id`. | **Header names** are equivalent; MAC should not change. | Canonical lowercase name; preserve value per contract. |
| Proxy alters `partner-a-202611` to `Partner-A-202611`. | **Key ID value** changes; V1 rejects format/MAC. | Do not normalize signed header **values**. |
| Two `X-Key-Id` headers with different casing in one request. | Verifier and backend might select different values. | Reject duplicate security fields **before merging**. |
| Proxy merges headers into `a,b`. | Wrong lookup or parser discrepancy. | Disallow lists of key IDs; require exactly one value. |
| Gateway rewrites `/public/v1/orders` to `/v1/orders`. | Signed raw target differs from what backend receives. | Verify at edge before rewrite or pass trusted original target/effective route mapping. |
| Gateway routes by unverified `X-Key-Id`. | Can cause routing/tenant confusion. | Only use key ID as a lookup hint within a controlled trust boundary. |
| Proxy transforms content encoding/reserializes JSON. | Raw body digest differs, MAC mismatch. | Sign exact raw bytes; test through real gateway. |
| Client asserts `X-Authenticated-Client`. | Backend might trust fake principal. | Strip external headers; pass trusted principal over a protected channel. |
| Gateway queries a key registry with a different version/region. | May cause intermittent `unknown key` or MAC mismatch. | Synchronize registry, config versions, and rollout/revocation. |

**A key ID does not make `Host` or `X-Forwarded-Host` trustworthy.** If host determines audience/tenant, validate authority from trusted ingress and bind it with an appropriate canonical policy. Do not trust a client-sent `X-Original-URI` to "fix the signature" after a rewrite.

## 15. Error Handling and Auditing When Key ID Is Invalid

When the verifier receives an invalid key ID, error classification should be clear **internally** without helping clients/attackers enumerate the registry.

| Situation | Internal | Suggested external response |
| --- | --- | --- |
| Missing key ID, bad grammar, duplicate header. | `BAD_REQUEST`. | `400` or generic authentication error per contract. |
| Well-formed key ID that does not exist. | `INVALID_CREDENTIAL`. | Authentication failed, usually `401`. |
| Credential revoked/expired/wrong audience. | `INVALID_CREDENTIAL`. | Same error shape as unknown key to limit enumeration. |
| Real key ID, bad Base64 signature/MAC mismatch. | `INVALID_SIGNATURE`. | Generic `401`, without revealing the ID exists. |
| Valid key ID and MAC, but timestamp outside window. | `NOT_FRESH`. | Authentication failed per contract. |
| Valid key ID and MAC/freshness, but nonce reused. | `NONCE_REPLAY`. | Authentication failed/replay code per contract. |
| Registry/secret manager timeout or inconsistency. | `UNAVAILABLE(CREDENTIAL_REGISTRY)`. | **5xx**, fail closed; operational alert. |
| JCA provider unavailable. | `UNAVAILABLE(CRYPTO_PROVIDER)`. | **5xx**, do not tell client the signature is wrong. |
| Authenticated but missing scope/tenant. | Authorization failure. | Usually **403 Forbidden**; not a key ID error. |

If the API uses `401 Unauthorized` under HTTP authentication semantics, publish an appropriate `WWW-Authenticate` scheme/challenge. For custom HMAC headers, response mapping must be designed into the API contract.

### How to audit without leaking secrets or sensitive identity data?

You can log request ID, scheme version, verifier instance, elapsed time, outcome, policy version, and a **filtered key ID or audit fingerprint** as needed. Avoid logging secrets, full canonical requests containing PII, raw bodies, or full production signatures.

**Do not make responses overly granular between unknown key, revoked key, and wrong secret.** At the same time, do not swallow every error as `INVALID_SIGNATURE` internally: a registry outage requires a different alert than a mis-signing SDK.

## 16. Key ID Test Matrix for HMAC Request Auth

| Test case | Expected result |
| --- | --- |
| Valid key ID, right secret, ACTIVE key, right audience. | HMAC/freshness/nonce can pass; principal from registry. |
| Client omits `X-Key-Id`. | Reject before lookup/MAC or per contract. |
| Key ID has different casing from lowercase policy. | Reject grammar; do not auto-lowercase value. |
| Key ID contains `/`, `:`, whitespace, or control chars. | Reject before registry lookup. |
| Key ID exceeds 64 characters. | Reject without making oversized registry query. |
| Two `X-Key-Id` headers with different field-name casing. | Ingress rejects duplicate, does not pick first/last. |
| Single lowercase header name `x-key-id`, unchanged value. | Equivalent HTTP semantics; canonical lowercase name. |
| Well-formed but **unknown** key ID. | Reject credential; do not try other keys. |
| `REVOKED` key ID. | Reject even if MAC with old secret is valid. |
| Credential expired at exact exclusive `validUntil`. | Reject; boundary check. |
| Key ID swapped A → B while keeping A's signature. | MAC mismatch if B is ACTIVE; do not fall back to A. |
| Keys A/B share principal, each with its own secret. | Both can authenticate during overlap; distinct credential IDs. |
| Header has key ID B but client signed with secret A. | MAC mismatch; SDK must pick a pair-consistent snapshot. |
| Key ID has `-sha512` suffix while policy only allows V1/SHA256. | Do not auto-switch algorithm from the string. |
| Request tries key ID on a different audience. | Reject per audience/credential policy. |
| Registry timeout or secret manager error. | `Unavailable`, fail closed, do not publish principal. |
| Nonce store unavailable after valid MAC. | `Unavailable`, fail closed. |
| Two gateways receive the same signed request under key A. | Shared nonce store claims at most once. |
| New key B replays nonce from key A in per-key scope. | Under **per-key contract**, a nonce may be valid separately for B if re-signed with B; evaluate client-wide scope if needed. |
| Valid HMAC but principal lacks `orders:create`. | Authentication passes, authorization denies. |
| Client sends `X-Client-Id: admin` alongside key A. | Do not trust that header to grant principal/permissions. |
| Gateway rewrites URI or signed header value. | MAC mismatch or trust-boundary rejection. |
| Key ID contains customer name in logs/metrics. | Check data minimization and log access controls. |
| Concurrent key rotation across threads in SDK. | Every request uses a consistent `(keyId, secret)` snapshot. |

**Cross-language testing** should include test vectors (fake secrets): key ID, method, raw target, signed headers, body bytes, body SHA-256, canonical UTF-8 bytes, raw HMAC tag, and Base64 signature. For rotation, include vectors for A and B plus a test swapping ID while keeping the signature. Real-world tests through HTTP ingress must also verify duplicates, casing, gateway routing, and replay topology, not just `Mac.doFinal()` unit tests.

## 17. Practice Exercises

### Exercise 1 — Does knowing a key ID mean being logged in?

A client sends `X-Key-Id: partner-a-202611` with a bad signature. A filter extracts `partner-a` from the key ID and sets `Principal("partner-a")` in the security context. Right or wrong?

**Hint:** Wrong. Key ID is only an untrusted lookup hint. Create a principal from the registry only after credential policy, canonical HMAC, timestamp, and nonce checks succeed.

### Exercise 2 — When must key ID differ from client ID?

Client `partner-a` needs rotation, but the system uses `clientId=partner-a` as the sole key ID. What are the risks?

**Hint:** If the same ID must point to both secret A and B, the registry/SDK may not know which secret to use, audits struggle to distinguish versions, and fallback risks arise. Separate IDs per **credential version**, all mapping to the client ID, are needed.

### Exercise 3 — Swapping key ID while keeping MAC

An attacker records a request signed with secret A under key ID A, then changes `X-Key-Id` to B while keeping `X-Signature`. What should the verifier do?

**Hint:** Use **B's exact secret B** and the canonical string containing B, get a MAC mismatch (if B is ACTIVE), and reject. Do not try A as a fallback; do not issue principal B from the header.

### Exercise 4 — Registry returns a network error

The key ID is well-formed and the request signature looks valid, but the secret manager times out and returns no secret. Can the request be treated as "temporarily" authenticated?

**Hint:** No. Unable to verify with the right secret means **fail closed**, return `Unavailable`/5xx per policy, and emit an operational alert. Never use client-asserted headers to substitute a principal.

### Exercise 5 — Key rotation and retries

The SDK reads the new key ID B but the old secret A during a hot reload and sends a request. Seeing `401`, the ops team wants the verifier to try both A and B on every request. What should be done?

**Hint:** Fix the SDK to read an atomic `(keyId,secret)` snapshot. The verifier selects **one credential** by ID; trying multiple secrets muddies policy and expands the attack surface.

### Exercise 6 — Casing of header name vs. value

A proxy renames `X-Key-Id` to `x-key-id` while keeping the value intact. Does that break HMAC? What if the proxy changes the value `partner-a` to `Partner-A`?

**Hint:** HTTP header names are case-insensitive; canonical lowercase names keep the MAC unchanged. The value is a signed identifier per contract; altering the value fails grammar/MAC.

### Exercise 7 — Authenticated but accessing another tenant

A client has an ACTIVE credential and valid HMAC for a request to tenant-99's orders endpoint, whereas the registry principal belongs to tenant-42. Does the key ID grant access to tenant-99?

**Hint:** No. HMAC authenticates the client, while authorization must check resource/tenant/scope; never infer tenant from key ID or client-asserted headers.

### Exercise 8 — Nonce scope across rotation

Keys A and B map to the same client, but the nonce store keys on `(audience,keyId,nonce)`. The client accidentally reuses the same nonce under B and re-signs with secret B. Is it guaranteed to be blocked?

**Hint:** Not under a per-key scope; keys A and B differ. Define the threat model: if uniqueness across rotation is required, scope replay by authenticated principal instead of key ID, or handle business duplicates via idempotency.

## 18. Implementation Checklist and Conclusion

Before using Key ID in production HMAC authentication:

- [ ] Key ID is defined as a **credential version identifier**, not a shared secret, bearer token, or principal.
- [ ] The client sends **exactly one** `X-Key-Id` matching the published ASCII/length grammar, without secrets or sensitive internal metadata.
- [ ] HTTP ingress blocks duplicate security headers (even differing in case), CRLF, request smuggling, path ambiguity, and oversized bodies.
- [ ] Registry lookup is keyed by **(trusted audience, key ID)** or an equivalent policy partition, not client-asserted tenant or algorithm.
- [ ] Each credential version has its own key ID, independent secret, ACTIVE/REVOKED state, validity bounds, and accurate client/tenant mapping.
- [ ] Key ID is included in the **signed canonical request**, alongside version, audience, method, raw URI, signed headers, timestamp, nonce, and body digest.
- [ ] The verifier picks **one secret** from the looked-up key ID; no brute-forcing the registry, no trying alternate versions or URI normalizations until a signature matches.
- [ ] HMAC-SHA256 signatures are verified over raw bytes using a constant-time comparison API; Base64 encoding is strictly checked per contract.
- [ ] Signed UTC timestamp is checked against the server clock; random nonce is atomically claimed in a shared store before side effects.
- [ ] When the registry, secret manager, crypto provider, or nonce store is unavailable, **fail closed** and never create an authenticated principal from headers.
- [ ] Principal and tenant come from the **trusted registry after authentication**; method/resource/tenant/scope authorization runs separately.
- [ ] Rotation issues a **new key ID + new secret** with a bounded overlap, SDK picks a consistent credential snapshot, and old keys are revoked per policy.
- [ ] Key IDs are never recycled while requests/caches/audits remain active; evaluate registry consistency and propagation across regions.
- [ ] Replay namespace uses audience/key ID/nonce or verified principal fitting the threat model; TTL is based on signed timestamp.
- [ ] Proxies/gateways preserve signed key ID **values** and bind effective routes; HTTP/2 lowercase **header names** are not treated as identity alterations.
- [ ] External responses do not disclose which key IDs exist, are revoked, or which secret was used; logs record filtered metadata only.
- [ ] Tests cover unknown/malformed/duplicate/case-swapped IDs, key rotation, revoked/expired keys, wrong secret, registry outages, concurrent replay, and 403s.
- [ ] If the API uses an Idempotency-Key, sign fields affecting business logic and scope by authenticated principal, never conflating with key ID.

**Conclusion:** **Key ID is a lookup label for selecting the right shared secret and policy of a credential**, not proof of identity or access rights. In HMAC request authentication, the client must send a properly formatted key ID, **sign the key ID itself in the canonical request**, and use the matching secret; the server must look up exactly one credential, verify state/audience/version, check the full HMAC, freshness, and nonce, and only then issue a principal. A sound design must also withstand **rotation, revocation, proxy transformations, store failures, and multi-tenant authorization** without turning an unverified key ID value into a source of trust.
