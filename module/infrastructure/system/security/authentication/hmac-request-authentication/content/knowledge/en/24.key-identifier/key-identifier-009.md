# Secure Key Lookup in HTTP Request Authentication with HMAC

When receiving an HTTP request with `X-Key-Id: partner-a-202611`, the server needs to find the **right shared secret** to verify the HMAC signature. Yet `X-Key-Id` is sender-asserted data with **no proof of identity**. If this header is used to pick the wrong tenant, scan through multiple secrets, or ignore credential registry errors, the system can misauthenticate requests or leak key intelligence.

**Secure key lookup** is the process of: obtaining **audience and policy from a trusted routing context**, validating Key ID syntax/uniqueness, looking up **one exact credential**, verifying status/validity/version, using the **exact secret** to compute HMAC over a canonical request **signing the Key ID**, and issuing a principal only after freshness and nonce checks pass too. Lookup merely **selects a verification candidate**—it never automatically authenticates or authorizes the client.

The lesson **Secure key lookup** belongs to the **Key identifier** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. This module designs HTTP request authentication with HMAC using a **shared secret**, a canonical request binding method, URI, headers, or body per signing contract; signature verification, timestamp/nonce replay defense, key rotation management, proxy/gateway testing, and separating authentication from authorization. The lesson focuses on **trust boundaries and key lookup decisions**, not merely `Map.get(keyId)`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Key ID** (lookup hint), shared secret, credential record, client ID, principal, tenant, audience, and scope.
2. Design a registry/secret manager to look up by **`(trustedAudience, keyId)`** or an equivalent namespace, preventing key mix-ups across tenants, environments, and services.
3. Block duplicate/invalid `X-Key-Id` headers **before the framework merges headers**, preserve values per contract, and sign the Key ID in the canonical request.
4. Verify a credential is **ACTIVE, right audience, right scheme, and within validity**, never trying all keys or automatically falling back on algorithms when HMAC fails.
5. Distinguish **non-existent credential** from **unavailable registry/KMS/HSM**, always failing closed while curbing key enumeration.
6. Understand the benefits and limits of safe MAC comparison, standardized responses, rate limits, positive/negative caching, cache invalidation, and processing timing.
7. Write a self-contained **Java 17** example: scoped registry lookup, signed Key ID, HMAC-SHA256, timestamp/nonce, rotation, revoked/expired keys, outages, wrong audience, and concurrency.
8. Run integration tests across proxies/gateways, multi-instance rotation/revocation, nonce namespaces, auditing, and authorization.

## 2. Where Does Key Lookup Sit in the Authentication Chain?

Suppose a request arrives:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

`<...>` is a placeholder, not a real signature. The server needs to find the secret yet **must never treat the `X-Key-Id` header as an authenticated principal**.

```mermaid
flowchart TD
    A["HTTP ingress receives request"] --> B{"Framing, duplicate headers, raw target/body valid?"}
    B -->|No| X["Rejected; no principal"]
    B -->|Yes| C["Determine trusted audience + scheme policy from route"]
    C --> D{"Key ID matches format/length?"}
    D -->|No| X
    D -->|Yes| E["Exact lookup (trustedAudience, keyId)"]
    E --> F{"Lookup result?"}
    F -->|Not found| X
    F -->|Registry unavailable| U["Unavailable: fail closed"]
    F -->|Found| G{"Credential ACTIVE, version, audience, validity?"}
    G -->|No| X
    G -->|Yes| H["Rebuild canonical request; verify full HMAC with exact secret"]
    H -->|Wrong| X
    H -->|Right| I{"Signed timestamp fresh, nonce claimed atomically?"}
    I -->|Invalid / replay| X
    I -->|Store unavailable| U
    I -->|Pass| J["Authenticated principal from registry"]
    J --> K["Authorization method/resource/tenant/scope"]
```

**Invariant:** only **`Authenticated`** carries a trusted identity. `Key ID exists`, `lookup returned secret`, and even `valid HMAC` are **insufficient** if freshness, nonce, or credential policy is missing. Lookup is the **first step of verification**, never permission to act.

## 3. Key ID, Secret, and Principal: Never Conflate Them

| Component | Source | Purpose | Trust level before HMAC |
| --- | --- | --- | --- |
| `X-Key-Id` | Client header | Hint for which credential to look up. | **Untrusted**; not a bearer token. |
| Trusted audience | Verified host/route config at ingress | Selects namespace, policy, service/environment. | Must derive from **trusted routing context**. |
| Credential record | Server-controlled registry | Status, secret reference, client/tenant metadata, scheme. | Trusted metadata to **verify against**; principal not yet published. |
| Shared secret | Protected secret manager/HSM/vault | Computes expected HMAC-SHA256. | Strictly inside secret handling boundary; never in headers/logs. |
| `clientId` / `tenantId` | Registry mapping | Builds principal post-authentication. | Never read from client-asserted headers or key ID prefixes. |
| Authenticated principal | Complete verifier output | Input to authorization/business logic. | Available only after **HMAC + freshness + nonce**. |
| Role/scope | Registry/authorization service | Governs permissions on endpoints/resources. | Not a result of lookup alone. |

Example of two valid credentials belonging to the **same client**:

```text
Registry partition: orders-api-prod

keyId: partner-a-202611
clientId: partner-a
tenantId: tenant-42
secretRef: <opaque-internal-reference-A>
state: ACTIVE

keyId: partner-a-202702
clientId: partner-a
tenantId: tenant-42
secretRef: <opaque-internal-reference-B>
state: ACTIVE
```

Both can yield principal `partner-a`, yet **each ID maps to an independent secret**. Key ID contracts are not user-identity naming rules: `partner-a-...` is merely a readable example. Production often benefits from **opaque IDs** omitting tenant, environment, or customer names.

**Never let clients pass an internal secret reference** and force the server to read arbitrary paths. Turning `X-Key-Id` directly into a URL or file path to load a secret opens SSRF, path traversal, or out-of-allowlist secret retrieval surfaces. The server must query a **controlled, indexed registry with enforced policy**.

## 4. Designing the Namespace: Lookup by Trusted Audience

A common design:

```text
LookupKey = (trustedAudience, keyId)
Credential = registry.find(LookupKey)
```

Example:

| Trusted audience | Key ID | Meaning |
| --- | --- | --- |
| `orders-api-prod` | `partner-a-202611` | Production credential A. |
| `orders-api-sandbox` | `partner-a-202611` | A **different** credential sharing the ID string if partitioning permits. |
| `billing-api-prod` | `partner-a-202611` | Not implicitly usable; requires billing's registry/policy. |

If the registry enforces **globally unique Key IDs**, looking up by key ID alone can still be safe **provided** the verifier strictly validates audience/route, version, and credential policy. Nevertheless, `(audience,keyId)` makes the namespace explicit and lowers the chance of picking the wrong key. There is no single mandate forcing all APIs onto one key schema; what is mandatory is **unambiguity and sound trust boundaries**.

### Never Pull Audience Arbitrarily from Client Input

```java
// UNSAFE if value comes from an uncontrolled client-asserted header:
String audience = request.header("X-Audience");
Credential c = registry.find(audience, request.header("X-Key-Id"));
```

Letting clients pick an arbitrary audience lets them manipulate namespaces or choose weaker policies. Audience should bind to a **verified virtual host, route, or service deployment**. When using `Host`, `:authority`, or forwarded headers for routing, ingress must enforce corresponding trust rules; Internet-sent `X-Forwarded-Host` is **never inherently trustworthy**.

The canonical request contract should also sign the audience so a request signed for sandbox cannot be **replayed verbatim** against production if environments accidentally share secrets. Picking the right registry and signing the audience are **complementary controls**, not substitutes for each other.

### Tenant Is Not a Lookup Override

Never do this:

```text
X-Key-Id: partner-a-202611
X-Tenant-Id: tenant-root
# Server looks up tenant-root's key merely because of this header
```

The actual tenant/resource must bind to the **authenticated principal** and **handled route/resource**. Client-supplied tenant parameters can serve as inputs for authorization checks, never as automatic access grants.

## 5. Validating Key ID Before Lookup: Grammar, Length, Duplicates

HTTP header field names are **case-insensitive**, whereas the **`X-Key-Id` value** is a protocol identifier and not implicitly case-insensitive.

Illustrative V1 convention:

```text
Field name: X-Key-Id
Format: [a-z0-9][a-z0-9._-]{0,63}
Length: 1..64 ASCII chars
Case of value: lowercase only
Encoding: no Unicode normalization, no percent-decoding
Occurrence: exactly one value, not comma-separated list
```

| Input | Handling |
| --- | --- |
| `X-Key-Id: partner-a-202611` | Valid format. |
| `x-key-id: partner-a-202611` | Valid: header **name** differs in case yet represents the same field. |
| `X-Key-Id: Partner-A-202611` | **Reject** under V1; never auto-lowercase value. |
| `X-Key-Id: partner/a` | **Reject** out-of-grammar character. |
| `X-Key-Id: ../../vault/secret` | **Reject**; never interpret ID as a path. |
| `X-Key-Id: a,b` | **Reject**; lists of key IDs unsupported. |
| Key ID longer than 64 characters | **Reject before registry lookup**. |
| Both `X-Key-Id` and `x-key-id` on one request | **Reject duplicate** before framework merges. |
| Null/control chars, CRLF/obs-fold, or ambiguous framing | **Reject at HTTP ingress**. |

**Do not merely call `request.getHeader("X-Key-Id")` assuming duplicates are blocked.** Many HTTP APIs return the first/last value or concatenate fields before application code runs. Ingress must count occurrences **on a trusted parsed representation**; for HTTP/2/3, also validate pseudo-headers, authority, protocol framing, and corresponding header-uniqueness rules.

**Canonical values must remain untouched:** signed field names are canonicalized to lowercase, while the signed Key ID value must stay the exact byte representation required by the protocol. Never trim, URL-decode, Unicode-normalize, strip dots, or change case to "find a key."

## 6. Key Lookup Must Bind to the Signed HMAC Contract

If the verifier picks a key from `X-Key-Id` while omitting Key ID from the signed payload, swapping the ID in transit can steer secret/policy selection without cryptographic binding to the signer's intent.

Illustrative contract `HMAC-SHA256-V1`:

| Part | Value / rule |
| --- | --- |
| Version | First line `HMAC-SHA256-V1`, chosen by verifier from endpoint/credential policy. |
| Audience | `orders-api-prod` determined by trusted route. |
| Method | Exact `POST`, case-sensitive. |
| Raw target | Exact `/v1/orders?channel=partner` in demo. |
| `Content-Type` | Single field with value `application/json`. |
| **`X-Key-Id`** | Single value; line `x-key-id:<value>` is signed. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, fresh ±300 seconds. |
| `X-Nonce` | 16 CSPRNG bytes, unpadded Base64URL, single-use. |
| Body | SHA-256 of **raw content bytes**, lowercase hex. |
| `Content-Encoding` | Disallowed in V1. |
| Canonical encoding | UTF-8, lines joined by LF, **no trailing LF**. |
| Signature | `X-Signature: v1=` + standard padded Base64 of full **32-byte** HMAC-SHA256. |

Canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<SHA256_RAW_BODY_LOWERCASE_HEX>
```

`<...>` is a placeholder; compute the body digest over the actual **received bytes** rather than re-serializing JSON.

\[
\begin{aligned}
d &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequestWithHex}(d)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K_{\mathrm{lookup}},C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

The server **reconstructs `C`** from the adapter-validated method, raw URI, signed header values, and raw body. `X-Signature` itself never enters the signed string. **Never try multiple URI/query/body normalizations until the HMAC matches**—that breaks protocol semantics and creates signature confusion.

### Signed Key ID Does Not Fix Improperly Shared Secrets

If credentials A and B accidentally **share the same secret**, whoever owns A's secret can **compute a brand-new HMAC** over `x-key-id:B`. Signing Key ID defends against **swapping the ID while keeping an old MAC**, not against two principals holding **identical secrets**.

Therefore enforce **independent secrets per credential/trust domain** with proper provisioning and policy validation. For rotation, issue **new Key ID + new secret**, never just a new label.

## 7. One Exact Lookup, No Secret Brute-Forcing

Wrong approach:

```java
// WRONG: hunting for any secret that matches the signature.
for (Credential c : registry.allCredentials()) {
    if (verifyHmac(c.secret(), request)) {
        return authenticatedAs(c.clientId());
    }
}
```

Consequences:

- A sender can **declare Key ID A** yet get authenticated under secret **B**.
- As the registry grows, CPU/latency costs spike, inviting DoS on public endpoints.
- **REVOKED/EXPIRED/WRONG_AUDIENCE** states are easily bypassed or misapplied across versions.
- Audited `keyId` disagrees with the secret actually used, sabotaging revocation and incident response.
- Arbitrary secret/algorithm fallbacks invite **downgrades or policy confusion**.

Right approach:

```java
Credential candidate = registry.find(trustedAudience, suppliedKeyId);
if (candidate == null || !eligible(candidate)) {
    return rejected();  // Never try another credential.
}
byte[] expected = hmac(candidate.secret(), canonicalBytes);
if (!MessageDigest.isEqual(expected, suppliedTag)) {
    return rejected();  // Never fall back to another key.
}
```

**One key lookup** does not strictly mean one physical network RPC under caching or failover: a registry adapter may read caches or retry connections safely per policy. **Logically**, however, each request binds to **one unambiguous credential identity/version**. Never change which credential is verified merely because the first candidate's MAC failed.

If a protocol allows multiple ACTIVE keys during overlap, **the client must pick one concrete key ID** and send its matching signature; the verifier never guesses keys on the client's behalf.

## 8. Structured Lookup Outcomes: Found, Missing, Unavailable

A registry API should distinguish:

```text
lookup(trustedAudience, keyId)
  ├─ FOUND(Credential)
  ├─ MISSING
  └─ UNAVAILABLE(failure)
```

| Result | Trusted credential available? | Verifier action |
| --- | --- | --- |
| **FOUND** | Record exists, yet status and MAC still require checking. | Validate ACTIVE/expiry/scheme/audience and verify. |
| **MISSING** | No record in chosen namespace. | **Rejected**; never try another secret. |
| **UNAVAILABLE** | Cannot determine reliably due to registry, secret manager, or infra failure. | **Fail closed**, create no principal; log/alert separately from missing. |

### Why Not Collapse MISSING and UNAVAILABLE Internally?

When the registry goes down, treating every lookup as "missing key" tricks operators into thinking clients were revoked or SDKs broke signing. Worse, teams may "loosen rules" to recover, letting unverified requests slip through.

**On the wire**, avoid letting attackers distinguish **unknown key**, **revoked key**, and **wrong secret** via overly detailed messages. **Internally**, however, separate `INVALID_CREDENTIAL`, `INVALID_SIGNATURE`, and `REGISTRY_UNAVAILABLE`. An infrastructure outage is not a MAC mismatch.

### Secret Manager or HSM

The credential registry may store an **opaque reference** to a secret manager instead of raw secrets. HMAC can be computed:

- In the application process after fetching the secret over a protected channel and caching per policy.
- Inside a KMS/HSM/MAC service supporting **HMAC operations on a key handle** without exporting key bytes.

Never assume every KMS exposing **asymmetric digital signature** signing APIs works for HMAC; verify the key type and API natively support `HmacSHA256` or equivalent. When the MAC provider or secret manager fails, return **Unavailable/fail closed**, never falling back to a stale disallowed secret.

### Design Bug: Fetching Secrets from Uncontrolled Input

```text
X-Key-Id: https://internal-vault.example/admin-secret
X-Key-Id: ../../tenant-root/master
```

Directly turning the value into a URL or path to fetch secrets creates SSRF, path traversal, and registry-escape vulnerabilities. **Key ID must strictly index a server-managed namespace**, protected by allowlist grammars and access controls.

## 9. Key Enumeration, Timing, and DoS: Pre-HMAC Defenses

Even without a secret, an attacker can send floods of fake Key IDs to:

- **Enumerate existing Key IDs** via error messages, status codes, or lookup timings.
- Overload DBs/secret managers with uncached random IDs.
- Send abnormally long IDs to inflate parsing, logging, and indexing costs.
- Probe Key IDs from other tenants searching for namespace or authorization bugs.
- Exhaust quotas or evict useful caches via negative lookup storms.

### Defenses and Their Limits

| Control | What it helps | What it does NOT guarantee |
| --- | --- | --- |
| **Grammar + length cap** before lookup | Constrains input and curbs injection/resource abuse. | Does not stop high-volume request floods alone. |
| **Generic auth failure response** | Hides public hints about key existence/state. | Does not eliminate timing side channels. |
| **Ingress rate limits/quotas** | Throttles query floods and crypto CPU load. | Does not replace credential validity or authz. |
| **Opaque, nonsemantic Key ID** | Cuts metadata leaks and ID guessing. | Neither a secret nor an authentication factor. |
| **Bounded positive cache** | Cuts latency and registry load. | Can go stale post-revoke without invalidation/TTL. |
| **Very short, bounded negative cache** | Dampens repeated missing-ID lookups. | Can mask newly provisioned keys; cache pollution risk. |
| **Aggregated metrics without raw ID labels** | Prevents cardinality blowups and enumeration leaks in telemetry. | Does not fix underlying registry bugs. |
| **MAC compare over decoded raw bytes** | Eliminates timing leaks from byte-by-byte string comparisons. | Does not make full lookup/infra constant-time. |
| **Dummy computation on missing** for matching threat models | Can narrow gross timing gaps between found and missing. | **Never proves** end-to-end constant time; requires benchmarking and rate limits. |

`MessageDigest.isEqual` is the right API to compare MAC bytes, yet registry lookup, active-state checks, Base64 validation, cache hits, network jitter, and error paths still vary. **Never claim the whole verifier is constant-time** solely because `String.equals` was swapped for `MessageDigest.isEqual`.

If you compute a dummy HMAC on missing keys to smooth timings, use a **dedicated internal dummy key** and ensure the dummy path can never produce an authentication success. Dummy work also spends CPU, so pair it with rate limiting and side-channel/threat-model testing before enabling.

## 10. Safe Credential Caching: Revocation and Rotation Must Not Lag Indefinitely

Hitting the secret manager on every HTTP request adds latency and load. Yet caching credentials raises a key question: **how long can a revoked key still be accepted due to stale caches?**

### Cache Types and Risks

| Cache | Purpose | Risk | Mitigation |
| --- | --- | --- | --- |
| **Positive metadata + secret** | Reduces registry calls. | Revocations/expirations lag; secrets stay in RAM too long. | Short appropriate TTL, push invalidation, bounded cache, secret lifecycle. |
| **Negative missing ID** | Reduces repeated queries for non-existent IDs. | Newly provisioned key appears missing until TTL expires. | Low TTL, invalidate on create, bounded size. |
| **Revoked/disabled state** | Enforces policy blocks. | Stale node state; inconsistent regional behavior. | Versioned registry/config, audits, SLA-backed invalidation/consistency. |
| **Per-audience partition** | Isolates environments. | Cache key missing audience returns wrong record. | Include **trusted audience** in cache key or prove unambiguous global mapping. |
| **Unbounded Key ID cache** | Zero security benefit. | Memory exhaustion from random IDs. | Bound size/eviction and control cardinality. |

**Never fall back to "cached revoked old keys" when the registry fails** without an explicit risk-accepted policy design. Under high security requirements, unavailable dependencies must fail closed or enforce strict freshness/consistency criteria; document these decisions as **policy** and test them.

### Rotation Is Not "Trying Two Secrets on One ID"

During overlap:

```text
partner-a-202611 → secret A, ACTIVE (old)
partner-a-202702 → secret B, ACTIVE (new)
```

Clients must select a `(keyId, secret)` pair atomically per attempt. The verifier looks up the exact ID to retrieve the exact secret. Once A is revoked, nodes must stop honoring A within the revocation SLA; even if request timestamps remain fresh, credential A is no longer valid.

**Never reuse a Key ID for a new secret.** Reuse confuses caches, nonce replay namespaces, audits, and incident response. Issue a new ID per credential version.

### TOCTOU and Policy Snapshots

A verifier might see ACTIVE and then have the credential revoked mid-MAC computation. No single consistency level fits every system: you may require a **policy snapshot at authentication time**, or an extra revocation check on high-sensitivity transactions. Document SLAs, cache invalidation mechanics, metadata fetch timing, and mid-flight status changes. Never claim "instant revocation across all nodes" when the infrastructure does not guarantee it.

## 11. Gateway/Proxy Integration: Where Wrong-Key Selection Happens

```text
Client → CDN/TLS termination → Gateway → Service Mesh → Backend
```

Across hops, headers and raw URIs can be altered or re-encoded. Key lookup must rely on **trust-boundary policy**, never blindly trusting all client-signed request components.

| Scenario | Risk | Control |
| --- | --- | --- |
| HTTP/1.1 `X-Key-Id` becomes HTTP/2 `x-key-id`. | Benign if only **header name** changes. | Canonical lowercase field name; preserve value. |
| Proxy alters value `partner-a` to `Partner-A`. | Key ID/canonical MAC differs; or wrong credential on casefold. | Strict grammar and signed value. |
| Two `X-Key-Id` occurrences with differing case. | Gateway and backend pick different first/last values. | Block duplicates **before merging**. |
| `Host`/`:authority` altered by proxy. | Picks wrong audience or verifies for wrong resource. | Configure trusted virtual host/route; handle authority strictly. |
| Client sends `X-Forwarded-Host`/`X-Original-URI`. | Tricks verifier into using fake context for lookup/canonicalization. | Trust only gateway-**authenticated/overwritten** values. |
| Gateway rewrites URI after verification. | Backend runs a different action than signed method/target. | Bind effective route and trusted context. |
| Gateway and backend hold different registry/cache versions. | During rotation, acceptance varies by node; revoked keys linger. | Sync config, cache invalidation, versioned rollouts. |
| Gateway verifies, backend trusts external `X-Authenticated-Client`. | Identity spoofing via forged header. | Strip client headers; transmit principal via mTLS/protected assertion. |
| Nonce claimed in one region only. | Replay succeeds in another region despite right lookup. | Shared anti-replay scope or strict partitioning architecture. |

**Principle:** the verifier must know **where and under which audience/route the request executes**, not just which secret satisfies HMAC. A valid credential does not legitimize route or tenant mismatches.

## 12. Lookup with Nonce, Timestamp, and Authorization

Key ID is just **one link** in authentication:

```text
parse HTTP safely
  → trusted audience + scheme policy
  → validate key ID + exact registry lookup
  → validate credential ACTIVE/version/validity
  → verify full HMAC on signed key ID/method/URI/headers/body
  → check signed timestamp against server clock
  → atomic claim signed nonce
  → authenticated principal
  → authorize resource/tenant/method/scope
  → business handler / idempotency
```

### Replay Namespace Must Align with Key Lookup

A common choice:

```text
replay:v1:<audience>:<keyId>:<nonce>
```

Nonces are claimed **after valid MAC**. If a request has a non-existent key ID or bad MAC, **never** consume the nonce—preventing attackers without secrets from poisoning nonces.

With a `±300s` timestamp window, nonces must be retained until **`signedTimestamp + allowedPast + safetyMargin`**, because a pre-signed request can arrive as early as `T-300s` and stay fresh through `T+300s`. A 300-second TTL from earliest receipt is **insufficient** and can reopen a replay window.

During rotation, `(audience,keyId,nonce)` separates key A and key B. If your threat model needs client-wide uniqueness across rotation, scope by **authenticated client ID**—never taking client ID from headers before HMAC passes.

### Idempotency Must Never Be Conflated with Key ID or Nonce

When a client retries the same `POST` intent after a timeout, each HTTP attempt needs a **fresh nonce, timestamp, and signature**. An `Idempotency-Key` (if supported) should **stay constant for the business intent**, be signed when affecting execution, and use a store scoped by the right **principal/tenant/resource**. Key ID selects a secret/version, not an order ID or idempotency key.

### Separate Authorization

Suppose the credential maps:

```text
keyId=partner-a-202611
clientId=partner-a
tenantId=tenant-42
scopes=[orders:read]
```

A valid MAC and fresh nonce authenticate `partner-a`, yet `POST /v1/orders` requiring `orders:create` must still be denied by authorization—typically `403`. Never infer permissions from key ID names, and never let client `X-Tenant-Id` override principal metadata.

## 13. Java 17: Implementing Secure Lookup and Typed Authentication Outcomes

This is a **self-contained Java 17 demo** with no frameworks. It models HTTP fields **after ingress has rejected duplicates and malformed framing**. Main focus: **exact registry lookup by trusted audience and Key ID** without trying other secrets, plus HMAC, freshness, and nonce checks.

V1 contract in code:

- `X-Key-Id` header value matches regex `[a-z0-9][a-z0-9._-]{0,63}`.
- Full 32-byte HMAC-SHA256 tag; signature header `v1=` + standard padded Base64.
- UTC timestamp `YYYY-MM-DDTHH:mm:ssZ`, ±300-second window.
- Nonce: 16 CSPRNG bytes, unpadded Base64URL.
- Method `POST`, raw target `/v1/orders?channel=partner`, Content-Type `application/json`, max 8 KiB body.
- `(trustedAudience, keyId)` resolves **one** credential; scheme `HMAC-SHA256-V1`, state `ACTIVE`, interval `[validFrom, validUntil)`.
- Outcome is **`Authenticated` / `Rejected` / `Unavailable`**; only success carries a principal.
- `LocalNonceStore` is atomic **within one JVM**, not a production distributed store.

Save file `SafeKeyLookupHmacDemo.java` in your Java 17 environment:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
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
import java.util.concurrent.atomic.AtomicInteger;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SafeKeyLookupHmacDemo {
    private static final String SCHEME = "HMAC-SHA256-V1";
    private static final String PROD = "orders-api-prod";
    private static final String SANDBOX = "orders-api-sandbox";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String MEDIA_TYPE = "application/json";
    private static final String SIG_PREFIX = "v1=";
    private static final long WINDOW = 300;
    private static final long NONCE_MARGIN = 30;

    private SafeKeyLookupHmacDemo() {}

    public enum State { ACTIVE, REVOKED }

    public enum RejectCode {
        BAD_REQUEST, INVALID_CREDENTIAL, INVALID_SIGNATURE,
        NOT_FRESH, NONCE_REPLAY
    }

    public enum FailureCode {
        REGISTRY_UNAVAILABLE, CRYPTO_UNAVAILABLE, NONCE_STORE_UNAVAILABLE
    }

    public sealed interface AuthResult
            permits Authenticated, Rejected, Unavailable {}

    public record Principal(
            String clientId, String tenantId, Set<String> scopes) {
        public Principal {
            scopes = Set.copyOf(scopes);
        }
    }

    public record Authenticated(
            Principal principal, String credentialId,
            String audience, Instant verifiedAt)
            implements AuthResult {}

    public record Rejected(RejectCode reason) implements AuthResult {}
    public record Unavailable(FailureCode reason) implements AuthResult {}

    public record RegistryKey(String audience, String keyId) {}

    public record Credential(
            String keyId, String clientId, String tenantId,
            String audience, String scheme, State state,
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

    public record RequestView(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId,
            String timestamp, String nonce, byte[] body,
            String signature) {
        public RequestView {
            if (body != null) {
                body = body.clone();
            }
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public static class RegistryFailure extends Exception {}
    public static class NonceFailure extends Exception {}

    public interface CredentialRegistry {
        Credential find(String trustedAudience, String keyId)
                throws RegistryFailure;
    }

    public static final class TestRegistry implements CredentialRegistry {
        private final Map<RegistryKey, Credential> records;
        private final boolean offline;
        private final AtomicInteger lookupCount = new AtomicInteger();

        public TestRegistry(
                Map<RegistryKey, Credential> records, boolean offline) {
            this.records = Map.copyOf(records);
            this.offline = offline;
        }

        @Override
        public Credential find(String audience, String keyId)
                throws RegistryFailure {
            lookupCount.incrementAndGet();
            if (offline) {
                throw new RegistryFailure();
            }
            return records.get(new RegistryKey(audience, keyId));
        }

        public int lookups() {
            return lookupCount.get();
        }
    }

    public interface NonceStore {
        boolean claim(String replayKey, Instant expiresAt, Instant now)
                throws NonceFailure;
    }

    /** Atomic ONLY within a single demo JVM; never replaces a distributed store. */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        @Override
        public synchronized boolean claim(
                String replayKey, Instant expiresAt, Instant now) {
            expiries.entrySet().removeIf(
                    entry -> !entry.getValue().isAfter(now));
            if (!expiresAt.isAfter(now)
                    || expiries.containsKey(replayKey)) {
                return false;
            }
            expiries.put(replayKey, expiresAt);
            return true;
        }
    }

    private static boolean validKeyId(String keyId) {
        return keyId != null
                && keyId.matches("[a-z0-9][a-z0-9._-]{0,63}");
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

    private static Instant parseTimestamp(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        try {
            Instant parsed = Instant.parse(text);
            if (!parsed.toString().equals(text)) {
                throw new IllegalArgumentException(
                        "Noncanonical timestamp");
            }
            return parsed;
        } catch (DateTimeParseException malformed) {
            throw new IllegalArgumentException(
                    "Invalid timestamp value", malformed);
        }
    }

    /** Accepts request fields only after ingress checks duplicate headers. */
    private static boolean validShape(RequestView r) {
        if (r == null
                || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !MEDIA_TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || !validKeyId(r.keyId())
                || !validNonce(r.nonce())
                || r.body() == null
                || r.body().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException badTimestamp) {
            return false;
        }
    }

    private static byte[] canonicalBytes(
            String trustedAudience, RequestView r)
            throws GeneralSecurityException {
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(r.body()));
        String canonical = String.join("\n",
                SCHEME, trustedAudience, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Demo provisioning policy, not a JCA limitation.
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Bad secret configuration");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    private static byte[] decodeTag(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIG_PREFIX)) {
            return null;
        }
        String encoded = wire.substring(SIG_PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] bytes = Base64.getDecoder().decode(encoded);
            return bytes.length == 32
                    && Base64.getEncoder().encodeToString(bytes)
                            .equals(encoded) ? bytes : null;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    public static final class Verifier {
        private final String trustedAudience;
        private final CredentialRegistry registry;
        private final NonceStore nonces;
        private final Clock clock;

        public Verifier(
                String trustedAudience, CredentialRegistry registry,
                NonceStore nonces, Clock clock) {
            this.trustedAudience = trustedAudience;
            this.registry = registry;
            this.nonces = nonces;
            this.clock = clock;
        }

        public AuthResult authenticate(RequestView r) {
            // Invalid grammar never reaches registry.
            if (!validShape(r)) {
                return new Rejected(RejectCode.BAD_REQUEST);
            }
            Instant now = clock.instant();
            Credential c;
            try {
                // EXACT scoped lookup, no try-all-secret fallback.
                c = registry.find(trustedAudience, r.keyId());
            } catch (RegistryFailure failure) {
                return new Unavailable(FailureCode.REGISTRY_UNAVAILABLE);
            }
            if (c == null || c.state() != State.ACTIVE
                    || !trustedAudience.equals(c.audience())
                    || !SCHEME.equals(c.scheme())
                    || !r.keyId().equals(c.keyId())
                    || now.isBefore(c.validFrom())
                    || !now.isBefore(c.validUntil())) {
                return new Rejected(RejectCode.INVALID_CREDENTIAL);
            }

            byte[] supplied = decodeTag(r.signature());
            if (supplied == null) {
                return new Rejected(RejectCode.INVALID_SIGNATURE);
            }
            try {
                byte[] expected = hmac(
                        c.secret(), canonicalBytes(trustedAudience, r));
                if (!MessageDigest.isEqual(expected, supplied)) {
                    // NEVER try a different credential if MAC fails.
                    return new Rejected(RejectCode.INVALID_SIGNATURE);
                }
            } catch (GeneralSecurityException providerFailure) {
                return new Unavailable(FailureCode.CRYPTO_UNAVAILABLE);
            }

            Instant signedTime = parseTimestamp(r.timestamp());
            if (signedTime.isBefore(now.minusSeconds(WINDOW))
                    || signedTime.isAfter(now.plusSeconds(WINDOW))) {
                return new Rejected(RejectCode.NOT_FRESH);
            }

            // Scope replay by trusted audience + actual credential ID.
            String replayKey = "replay:v1:" + trustedAudience + ":"
                    + c.keyId() + ":" + r.nonce();
            Instant expiresAt = signedTime.plusSeconds(
                    WINDOW + NONCE_MARGIN);
            try {
                if (!nonces.claim(replayKey, expiresAt, now)) {
                    return new Rejected(RejectCode.NONCE_REPLAY);
                }
            } catch (NonceFailure failure) {
                return new Unavailable(FailureCode.NONCE_STORE_UNAVAILABLE);
            }

            Principal trusted = new Principal(
                    c.clientId(), c.tenantId(), c.scopes());
            return new Authenticated(
                    trusted, c.keyId(), trustedAudience, now);
        }
    }

    private static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    /** Test-only client signer. No production secret is used. */
    public static RequestView signForTest(
            Credential credential, String audience,
            String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        RequestView unsigned = new RequestView(
                "POST", TARGET, MEDIA_TYPE, false,
                credential.keyId(), timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Bad test request");
        }
        String signature = SIG_PREFIX
                + Base64.getEncoder().encodeToString(
                    hmac(credential.secret(), canonicalBytes(
                            audience, unsigned)));
        return new RequestView(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false,
                unsigned.keyId(), timestamp, nonce, body, signature);
    }

    private static Authenticated requireAuthenticated(AuthResult result) {
        if (!(result instanceof Authenticated)) {
            throw new AssertionError(
                    "Expected authentication success, got " + result);
        }
        return (Authenticated) result;
    }

    private static void requireRejected(
            RejectCode code, AuthResult result) {
        if (!(result instanceof Rejected rejected)
                || rejected.reason() != code) {
            throw new AssertionError(
                    "Expected " + code + " rejection, got " + result);
        }
    }

    public static void main(String[] args) throws Exception {
        // Fake secrets for TEST ONLY. Distinct key material per ID.
        byte[] secretA = new byte[32];
        byte[] secretB = new byte[32];
        byte[] secretOld = new byte[32];
        Arrays.fill(secretA, (byte) 0x51);
        Arrays.fill(secretB, (byte) 0x52);
        Arrays.fill(secretOld, (byte) 0x53);

        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant until = Instant.parse("2028-01-01T00:00:00Z");
        Credential a = new Credential(
                "partner-a-202611", "partner-a", "tenant-42",
                PROD, SCHEME, State.ACTIVE, from, until,
                secretA, Set.of("orders:read"));
        Credential b = new Credential(
                "partner-a-202702", "partner-a", "tenant-42",
                PROD, SCHEME, State.ACTIVE, from, until,
                secretB, Set.of("orders:read"));
        Credential old = new Credential(
                "partner-a-202608", "partner-a", "tenant-42",
                PROD, SCHEME, State.REVOKED, from, until,
                secretOld, Set.of("orders:read"));
        Credential expired = new Credential(
                "partner-a-expired", "partner-a", "tenant-42",
                PROD, SCHEME, State.ACTIVE, from,
                Instant.parse("2026-11-28T02:00:30Z"),
                secretA, Set.of("orders:read"));

        // Synthetic sandbox uses same key ID AND same secret as prod,
        // deliberately to test that signed audience stops direct replay.
        // Never share a real secret across prod and sandbox.
        Credential sandbox = new Credential(
                a.keyId(), "sandbox-client", "tenant-test",
                SANDBOX, SCHEME, State.ACTIVE, from, until,
                secretA, Set.of("orders:read"));

        Map<RegistryKey, Credential> data = Map.of(
                new RegistryKey(PROD, a.keyId()), a,
                new RegistryKey(PROD, b.keyId()), b,
                new RegistryKey(PROD, old.keyId()), old,
                new RegistryKey(PROD, expired.keyId()), expired,
                new RegistryKey(SANDBOX, sandbox.keyId()), sandbox);
        TestRegistry registry = new TestRegistry(data, false);
        LocalNonceStore sharedNonces = new LocalNonceStore();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        Verifier prod = new Verifier(
                PROD, registry, sharedNonces, clock);
        Verifier test = new Verifier(
                SANDBOX, registry, new LocalNonceStore(), clock);
        SecureRandom random = new SecureRandom();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T02:00:00Z";

        RequestView signedA = signForTest(
                a, PROD, timestamp, newNonce(random), body);
        Authenticated acceptedA = requireAuthenticated(
                prod.authenticate(signedA));
        if (!"partner-a".equals(acceptedA.principal().clientId())
                || !a.keyId().equals(acceptedA.credentialId())) {
            throw new AssertionError("Wrong principal or credential ID");
        }
        requireRejected(RejectCode.NONCE_REPLAY,
                prod.authenticate(signedA));

        // Swapped key ID B but kept MAC signed using A:
        // one lookup for B, then MAC mismatch, no fallback to A.
        RequestView swapped = new RequestView(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false,
                b.keyId(), signedA.timestamp(), signedA.nonce(),
                signedA.body(), signedA.signature());
        int before = registry.lookups();
        requireRejected(RejectCode.INVALID_SIGNATURE,
                prod.authenticate(swapped));
        if (registry.lookups() != before + 1) {
            throw new AssertionError("Verifier searched multiple keys");
        }

        // Invalid Key ID grammar is rejected before registry call.
        RequestView malformed = new RequestView(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false,
                "../tenant-root", timestamp, newNonce(random),
                body, signedA.signature());
        before = registry.lookups();
        requireRejected(RejectCode.BAD_REQUEST,
                prod.authenticate(malformed));
        if (registry.lookups() != before) {
            throw new AssertionError("Malformed ID reached registry");
        }

        // Correctly formed but unknown ID: no principal, no fallback.
        RequestView unknown = new RequestView(
                signedA.method(), signedA.rawTarget(),
                signedA.contentType(), false,
                "missing-key", timestamp, newNonce(random),
                body, signedA.signature());
        before = registry.lookups();
        requireRejected(RejectCode.INVALID_CREDENTIAL,
                prod.authenticate(unknown));
        if (registry.lookups() != before + 1) {
            throw new AssertionError("Unknown key used fallback lookup");
        }

        // Revoked / exactly-expired keys must not authenticate.
        RequestView signedOld = signForTest(
                old, PROD, timestamp, newNonce(random), body);
        requireRejected(RejectCode.INVALID_CREDENTIAL,
                prod.authenticate(signedOld));
        RequestView signedExpired = signForTest(
                expired, PROD, timestamp, newNonce(random), body);
        requireRejected(RejectCode.INVALID_CREDENTIAL,
                prod.authenticate(signedExpired));

        // Both ACTIVE rotation credentials independently verify.
        RequestView signedB = signForTest(
                b, PROD, timestamp, newNonce(random), body);
        Authenticated acceptedB = requireAuthenticated(
                prod.authenticate(signedB));
        if (!acceptedA.principal().clientId()
                    .equals(acceptedB.principal().clientId())
                || !b.keyId().equals(acceptedB.credentialId())) {
            throw new AssertionError("Rotation principal mismatch");
        }

        // Even when sandbox has same ID and secret (TEST ONLY),
        // prod-signed request must not verify for sandbox audience.
        requireRejected(RejectCode.INVALID_SIGNATURE,
                test.authenticate(signedA));

        // Freshness check happens after MAC; old signature cannot be
        // refreshed by changing timestamp without re-signing.
        RequestView oldTime = signForTest(
                a, PROD, "2026-11-28T01:55:29Z",
                newNonce(random), body);
        requireRejected(RejectCode.NOT_FRESH,
                prod.authenticate(oldTime));

        // Registry outage means unavailable, never authenticated.
        TestRegistry offline = new TestRegistry(data, true);
        Verifier offlineVerifier = new Verifier(
                PROD, offline, sharedNonces, clock);
        AuthResult registryDown = offlineVerifier.authenticate(
                signForTest(a, PROD, timestamp, newNonce(random), body));
        if (!(registryDown instanceof Unavailable failure)
                || failure.reason() != FailureCode.REGISTRY_UNAVAILABLE) {
            throw new AssertionError("Registry outage failed open");
        }

        NonceStore downNonceStore = (key, expiresAt, now) -> {
            throw new NonceFailure();
        };
        Verifier nonceOutageVerifier = new Verifier(
                PROD, registry, downNonceStore, clock);
        AuthResult nonceDown = nonceOutageVerifier.authenticate(
                signForTest(a, PROD, timestamp, newNonce(random), body));
        if (!(nonceDown instanceof Unavailable)) {
            throw new AssertionError("Nonce store outage failed open");
        }

        // Two threads, same signed request, shared local store:
        // exactly one Accepted and one Rejected(REPLAY) in this JVM.
        RequestView raceRequest = signForTest(
                a, PROD, timestamp, newNonce(random), body);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        Callable<AuthResult> task = () -> {
            start.await();
            return prod.authenticate(raceRequest);
        };
        try {
            Future<AuthResult> f1 = pool.submit(task);
            Future<AuthResult> f2 = pool.submit(task);
            start.countDown();
            AuthResult x = f1.get();
            AuthResult y = f2.get();
            int ok = (x instanceof Authenticated ? 1 : 0)
                    + (y instanceof Authenticated ? 1 : 0);
            int replayed = (x instanceof Rejected rx
                    && rx.reason() == RejectCode.NONCE_REPLAY ? 1 : 0)
                    + (y instanceof Rejected ry
                    && ry.reason() == RejectCode.NONCE_REPLAY ? 1 : 0);
            if (ok != 1 || replayed != 1) {
                throw new AssertionError("Local atomic claim failed");
            }
        } finally {
            pool.shutdownNow();
        }

        // Authentication success does NOT imply create-order scope.
        if (acceptedA.principal().scopes().contains("orders:create")) {
            throw new AssertionError("Authorization bypass");
        }
        System.out.println(
                "Scoped key lookup, HMAC, rotation, outage and replay passed.");
    }
}
```

### How to Run and Expected Output

On a machine with JDK 17, save the class in a file matching its name and run:

```text
javac SafeKeyLookupHmacDemo.java
java SafeKeyLookupHmacDemo
```

If all assertions pass, the program prints:

```text
Scoped key lookup, HMAC, rotation, outage and replay passed.
```

The program uses **fake secrets and synthetic timestamps**. Two `Verifier` instances with distinct trusted audiences are configured **via constructor**, never from client `X-Audience`. `TestRegistry.lookups()` counts logical lookups to verify that swapped Key ID and unknown Key ID cases **never try other secrets**.

**Not verified in STEP 4:** the code is presented for learners to compile and run in their own environments; this example does not replace a production HTTP parser, distributed registry/nonce store, or a real integration test suite.

## 14. Analysis of the Demo's Negative Cases

| Test | Lookup / verification | Required outcome |
| --- | --- | --- |
| Key A ACTIVE, valid MAC | Exact lookup `(PROD,A)`, HMAC with secret A. | `Authenticated(partner-a, credential A)`. |
| Replay exact request A | MAC and timestamp still valid; nonce already claimed. | `Rejected(NONCE_REPLAY)`. |
| Swap `X-Key-Id` A → B keeping A's MAC | Lookup **only B**; new canonical has key ID B. | `Rejected(INVALID_SIGNATURE)`, no fallback to A. |
| Key ID contains `../` | Invalid grammar before lookup. | `Rejected(BAD_REQUEST)`, lookup count unchanged. |
| Well-formed yet unknown ID | Single lookup returns missing. | `Rejected(INVALID_CREDENTIAL)`, tries no others. |
| `REVOKED` credential | Registry has record, yet ineligible. | `Rejected(INVALID_CREDENTIAL)`. |
| Credential expired **at exact `now`** | `validUntil` exclusive. | `Rejected(INVALID_CREDENTIAL)`. |
| Rotation A → B, both ACTIVE | Two distinct secrets, same principal. | `Authenticated` on both new attempts with matching IDs. |
| Prod-signed request sent to sandbox sharing ID and secret in fixture | Different trusted audience produces different canonical bytes. | `Rejected(INVALID_SIGNATURE)`. |
| Timestamp older than 300 seconds, valid MAC | Credential/HMAC pass, yet freshness fails. | `Rejected(NOT_FRESH)`. |
| Credential registry unavailable | Cannot complete lookup. | `Unavailable(REGISTRY_UNAVAILABLE)`, no principal. |
| Nonce store unavailable | Valid HMAC, yet cannot check replay. | `Unavailable(NONCE_STORE_UNAVAILABLE)`, fail closed. |
| Two threads claim same nonce | Synchronized local store. | Exactly one Authenticated and one `NONCE_REPLAY` within **one JVM**. |
| Authenticated yet scope only `orders:read` | Lacks `orders:create`. | External authorization layer must deny. |

**Limitation note:** the "prod vs. sandbox sharing a secret" test only proves **a signature recorded for PROD cannot be replayed verbatim against SANDBOX** when audience is signed. It **does not prove** sharing secrets across environments is safe: anyone **knowing the shared secret** can compute a **new** signature for the sandbox audience. Production requires independent secrets and clear policy namespaces.

## 15. Secure Lookup Integration Test Matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| `LOOKUP-01` | ACTIVE Key ID, right audience, valid full MAC, fresh nonce. | Authentication succeeds with registry principal. |
| `LOOKUP-02` | Missing `X-Key-Id` header. | Reject before registry; no principal created. |
| `LOOKUP-03` | Key ID longer than 64 characters. | Bad request; no unbounded query sent. |
| `LOOKUP-04` | Key ID contains uppercase or confusable Unicode. | Reject grammar; no casefold/normalization. |
| `LOOKUP-05` | ID contains colon, slash, CRLF, or control characters. | Reject at ingress/grammar; never read path/URL. |
| `LOOKUP-06` | Two `X-Key-Id` headers with different case in same request. | Ingress rejects duplicate; no first/last/merge. |
| `LOOKUP-07` | Header name changes from `X-Key-Id` to `x-key-id` via HTTP/2. | Does not alter authenticated identity if value stays unchanged. |
| `LOOKUP-08` | Well-formed yet unknown Key ID. | Single lookup, generic rejection; never try another secret. |
| `LOOKUP-09` | Revoked or disabled Key ID. | Reject even with signature computed using old secret. |
| `LOOKUP-10` | Key expires at exact `validUntil`. | Reject because `validUntil` is exclusive. |
| `LOOKUP-11` | Key ID swapped A to B while signature A kept. | Reject MAC; no key fallback. |
| `LOOKUP-12` | Header has B while signer mistakenly used secret A during hot reload. | MAC mismatch; SDK fixes atomic credential snapshot. |
| `LOOKUP-13` | Credential scheme differs from endpoint version. | Policy rejects; no auto-downgrade or try-all-algorithms. |
| `LOOKUP-14` | Look up PROD Key ID on SANDBOX audience. | Reject missing or MAC/policy mismatch per registry. |
| `LOOKUP-15` | Registry timeout / network partition. | `Unavailable`/5xx; never treat as missing or authenticated. |
| `LOOKUP-16` | Secret manager / HSM MAC provider unavailable. | Fail closed; alert infrastructure cause. |
| `LOOKUP-17` | Nonce store unavailable after valid MAC. | Fail closed; publish no principal. |
| `LOOKUP-18` | Positive cache holds un-invalidated revoked key. | Test catches stale acceptance and measures revoke SLA. |
| `LOOKUP-19` | Negative cache holds missing ID, then key is provisioned. | Behaves within published TTL/invalidation; no permanent failure. |
| `LOOKUP-20` | Two regions hold different rotation snapshot versions. | Observe/fail within SLA; never fall back to invalid keys. |
| `LOOKUP-21` | Flood of thousands of random/fake Key IDs. | Rate limits and bounded caches/metrics keep registry stable. |
| `LOOKUP-22` | Responses for unknown/revoked/invalid signature. | Leak no key existence/state details to the Internet. |
| `LOOKUP-23` | Gateway rewrites URI or authority post-verify. | Never authorize wrong resource; apply trust-boundary policy. |
| `LOOKUP-24` | Identical signed request reaches two gateways. | Shared nonce claimed at most once per scope. |
| `LOOKUP-25` | Keys A/B for same client in overlap, distinct nonces. | Both authenticate with exact ID/secret and same trusted principal. |
| `LOOKUP-26` | Two credentials for different clients **mistakenly share secret**. | Config test blocks secret reuse/cross-principal confusion. |
| `LOOKUP-27` | Authenticated principal only has `orders:read`. | Authorization denies order-creating `POST`. |
| `LOOKUP-28` | Client asserts `X-Client-Id: admin` alongside another key. | No privilege escalation; principal comes from registry. |
| `LOOKUP-29` | Credential lookup metadata altered/wrong owner in cache. | Detects mapping mismatch; protects registry cache integrity. |
| `LOOKUP-30` | Key revoked while many requests are in flight. | Adheres to revocation/consistency policy; controlled race tests. |

For key lookup, **passing HMAC unit tests alone is insufficient**. Test **HTTP ingress, registry/cache, crypto provider, nonce store, multi-region deployment**, and backend authorization. A concurrency test on local `synchronized` does not prove atomicity across multiple JVMs.

## 16. Performance, Observability, and Auditing Without Leaking Keys

### Useful Metrics

| Metric | Reason |
| --- | --- |
| `credential_lookup_latency_ms` (by service/region, never raw Key ID) | Catches registry/cache performance regressions. |
| `credential_lookup_result_total` by internal `found/missing/unavailable` | Separates client typos/enumeration from outages. |
| `credential_cache_hit_rate`, cache age, invalidation delay | Measures stale credential/rotation risks. |
| `hmac_mismatch_total` | Spots SDK canonicalization bugs or forged traffic. |
| `nonce_claim_result_total` by `inserted/exists/error` | Monitors replays and store health. |
| `credential_revocation_propagation_seconds` | Measures real-world revocation propagation across nodes. |
| `authentication_result_total` by `accepted/rejected/unavailable` | Separates authentication failures from dependency outages. |
| `rate_limited_key_lookup_total` | Alerts on lookup floods before vault/DB impact. |

**Never use raw Key IDs, nonces, signatures, or secrets as metric labels**: raw IDs cause cardinality explosions and leak metadata. When audits need correlation per credential, use a **credential pseudonym** or HMAC fingerprint keyed by a **dedicated audit key** with access control and retention; never put full raw credential secrets or signatures in logs.

### What to Log When a Key Does Not Exist?

Example filtered event:

```json
{
  "requestId": "req-1042",
  "audience": "orders-api-prod",
  "scheme": "HMAC-SHA256-V1",
  "stage": "credential_lookup",
  "outcome": "MISSING",
  "credentialFingerprint": "masked-audit-tag",
  "gateway": "gw-a",
  "elapsedMs": 6
}
```

Never log raw request bodies, canonical strings containing PII, full signatures, secret manager paths, or shared secrets. External responses can use a generic error `request_authentication_failed`, while monitoring stores internal codes under appropriate access controls.

### Response Semantics

| Internal outcome | HTTP response per illustrative contract |
| --- | --- |
| Malformed/duplicate Key ID | `400 Bad Request` or generic auth error per policy. |
| Unknown/revoked/expired Key ID | Usually generic `401 Unauthorized`, curbing enumeration. |
| Invalid MAC | Generic `401`, without revealing the Key ID exists. |
| Registry/secret manager/nonce store outage | **5xx**, typically `503`, fail closed and alert. |
| Authenticated yet lacking scope/resource permission | **403 Forbidden** or resource-hiding policy; not a lookup failure. |

If the API returns `401`, follow `WWW-Authenticate` challenge rules for the defined HTTP authentication scheme. With custom HMAC headers, response and challenge semantics must be documented in the contract.

## 17. Incident Runbook: Lookup Failures and Disrupted Rotation

### Scenario A — `INVALID_CREDENTIAL` Spikes After Deployment

1. Break down **missing**, **revoked**, **wrong audience**, **expired**, and **invalid grammar** from internal telemetry rather than just counting `401`s.
2. Check trusted audience config, registry version, cache namespaces, and client SDK credential snapshots.
3. Verify the ACTIVE key ID and `validFrom/validUntil` bounds; never mutate key state based on client-asserted headers.
4. Check differences across gateways/regions, TLS termination, and route/authority.
5. If rotation-related, fix provisioning/SDK/caches/invalidation; **never enable try-all-secret fallbacks**.
6. Validate a new-key test vector using fake/sandbox secrets and monitor post-fix.

### Scenario B — Registry Disconnected

1. Confirm infrastructure outage via `lookup_unavailable` metrics, circuit breakers, latency, DNS/network, and secret manager health.
2. Confirm the verifier returns **Unavailable/fail closed** and emits no principals.
3. Apply approved operational recovery/traffic-shedding policies; never permit unauthenticated fallbacks.
4. Restore registry/cache consistency; confirm revocations and expirations apply as service returns.
5. Run integration checks confirming valid, unknown, and revoked requests behave properly post-recovery.

### Scenario C — Revoked Key Still Accepted in One Region

1. Isolate instances/regions still caching the key ACTIVE; collect **version + cache age**.
2. Inspect invalidation, rollout, partitions, clock skew, and positive/negative cache TTLs.
3. Prioritize blast-radius containment per incident procedure; never wipe the entire nonce store as that reopens replay windows.
4. Measure **actual propagation latency** against the revocation SLA.
5. Add cluster-level tests and alerts for any path honoring a revoked credential.

**Critical evidence:** registry config and status **at the time the request was verified**, not merely today's snapshot. A record showing `REVOKED` today does not by itself tell you what state the credential had when yesterday's request ran.

## 18. Practice Exercises

### Exercise 1 — Looking Up Keys by Client-Asserted Name

A gateway reads `X-Audience: billing-api-prod` from requests to choose a registry, then fetches the matching `X-Key-Id`. What could go wrong?

**Hint:** Audience is a trust boundary; never let clients pick policies or namespaces arbitrarily. Determine trusted audience from ingress-protected route/authority; sign audience in the canonical request and verify the credential matches that audience.

### Exercise 2 — Key ID A, HMAC Secret B

A client sends `X-Key-Id=A` while the MAC was computed with secret B. A developer suggests looping over all ACTIVE keys and authenticating as client B when B matches. Should you do this?

**Hint:** No. That renders Key ID assertions, audits, and policies meaningless and can cause key confusion. Look up **exactly one credential** by ID A and reject on MAC mismatch, with no fallback.

### Exercise 3 — Duplicate HTTP Headers

A proxy receives both `X-Key-Id: A` and `x-key-id: B`. The gateway framework picks A while the backend picks B. What is the consequence?

**Hint:** HTTP header names are case-insensitive; this is a duplicate security field. Reject at ingress before merging to prevent parser differentials and verifying under a key different from the processed resource.

### Exercise 4 — Secret A Revoked, Cache Unrefreshed

Key A is `REVOKED` in the registry, yet one node holds a 10-minute positive cache saying ACTIVE and keeps accepting valid MACs. Is this a bug in HMAC or in lookup policy?

**Hint:** It is a **cache consistency/revocation policy** risk. Enforce revocation SLAs, invalidation/push, TTLs, versioned metadata, and multi-region tests; never let a valid MAC preserve revoked privileges.

### Exercise 5 — Timing Enumeration

An API returns `unknown_key_id` fast for non-existent keys and `invalid_signature` slower for existing keys. What can an attacker learn? Does `MessageDigest.isEqual` solve the whole problem?

**Hint:** Attackers can probe key existence via status/timing. Use generic responses, rate limits, metadata restrictions, and end-to-end timing evaluation. `MessageDigest.isEqual` only protects MAC byte comparisons, not registry lookups.

### Exercise 6 — Secret Reused Across Two Clients

Credentials A and B map to two different principals yet were issued **the same shared secret**. Key ID is signed. Client A knows the secret; can it forge a valid MAC with `x-key-id:B`?

**Hint:** **Yes**, if key B uses the same secret and protocol/audience allow it. Signing Key ID only prevents modifying an **old** signature, not someone holding the secret from signing a **new** one. Enforce independent secrets per security principal/credential and strict provisioning policies.

### Exercise 7 — Unavailable Registry vs. Missing

When the registry DB times out, a service converts all lookup errors into `null` and returns generic `401`. What is the problem?

**Hint:** Failing closed on authorization may still hold, yet the system **loses infrastructure visibility** and can mis-alert/mis-debug. Maintain an internal `Unavailable` branch and 5xx response per contract; never fall back to anonymous access or out-of-policy caches.

### Exercise 8 — Principal and Authorization

A request is validly signed under Key ID `partner-a-202611`. The registry returns `clientId=partner-a`, `tenantId=tenant-42`, scope `orders:read`. The request asks to create an order in tenant-99. Which step rejects it?

**Hint:** Authentication can pass if MAC/timestamp/nonce succeed. **Authorization** must check method/resource/tenant and deny—typically 403. Never infer permissions from Key ID or tenant headers.

### Exercise 9 — Concurrent Key Rotation

The SDK reloads Key ID B while still reading secret A for an outgoing request. Why does the test get `INVALID_SIGNATURE` even though both A and B are ACTIVE?

**Hint:** The verifier looks up B → secret B, while the client used A. Read an **atomic credential snapshot `(keyId,secret)`** per attempt, never trying another key on the server.

## 19. Implementation Checklist and Summary

Before deploying **secure key lookup** to a production HMAC API:

- [ ] `Key ID` is treated as an **untrusted lookup hint**, not a self-sufficient authentication factor, principal, or bearer token.
- [ ] Audience/scheme policy comes from a **trusted route**, never from unprotected `X-Audience`/`X-Forwarded-Host` headers.
- [ ] HTTP ingress enforces single `X-Key-Id`, blocking duplicates even differing in case, framing/CRLF issues, and ambiguous bodies/paths.
- [ ] Key ID grammar/length/canonical value are validated **before lookup**, never turning raw IDs into secret-manager URLs/paths.
- [ ] Registry and caches are partitioned cleanly by `(audience,keyId)` or a proven unambiguous global namespace.
- [ ] The verifier **selects one credential identity** and one secret; never tries every secret/algorithm/URI when signatures mismatch.
- [ ] Credentials must be **ACTIVE, right audience, right scheme, within validity window**, with no recycled IDs and no secret reuse across trust domains.
- [ ] Key ID, version, audience, method, raw URI, signed headers, timestamp, nonce, and body digest are **canonicalized per contract** and signed.
- [ ] Base64 signatures are strictly decoded; full 32-byte HMAC-SHA256 tags are compared over raw bytes using a constant-time API.
- [ ] Signed timestamps are checked against a trusted clock; signed nonces are claimed **atomically** in a shared store with sufficient TTL.
- [ ] Missing/revoked/invalid signatures are classified internally without letting external responses enumerate keys; rate limits and metrics stay bounded.
- [ ] Registry/secret manager/crypto provider/nonce store failures → **Unavailable, fail closed**, issuing no principals and never trying stale out-of-policy secrets.
- [ ] Positive/negative caches enforce bounded size, TTLs, invalidation, revocation SLAs, and multi-region race tests.
- [ ] Rotation issues **new Key ID + new secret** with immutable client snapshots and explicit overlap/revocation milestones.
- [ ] Principals are built solely from **registry metadata post-authentication**, never from `X-Client-Id` or Key ID parsing.
- [ ] Authorization on method/tenant/resource/scope runs independently even after lookup/HMAC/replay pass.
- [ ] Gateways/proxies preserve signed header values, enforce trusted authority/raw target, and distrust client-supplied forwarded metadata.
- [ ] Unit/integration tests cover unknown/revoked/expired keys, swapped IDs, wrong audience, duplicate headers, stale caches, outages, and concurrent replays.
- [ ] Audits/telemetry omit shared secrets, raw signed bodies, full signatures, and unnecessary raw Key IDs; monitor latency, outages, and revocation propagation.
- [ ] When using `Idempotency-Key`, sign it per contract and scope by authenticated principal—never treating credential IDs as business intents.

**Conclusion:** **Secure key lookup is not just finding a secret in a `Map`.** It is a decision across a **trust boundary**: obtain the right audience from routing, accept a syntactically valid Key ID, look up **exactly one credential**, check status/version/validity, verify HMAC over canonical bytes **signing the Key ID**, and check freshness and nonce before issuing a principal. **Rotation, cache invalidation, fail-closed handling, anti-enumeration, proxy trust, and authorization** must all align with the same model; only then does Key ID serve as an effective key selector **without turning unverified input into access privileges**.
