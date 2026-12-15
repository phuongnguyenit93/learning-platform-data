# Retiring legacy algorithms in HMAC HTTP request authentication

## 1. The problem: retiring an algorithm is a security protocol change

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients use a **shared secret** to sign HTTP requests with HMAC over a **canonical request** defined by contract. The canonical request can protect the method, URI/query, required headers, and body or body digest. The server checks the signature, timestamp/nonce anti-replay, key rotation, and only then identifies the client and evaluates **authorization**.

Suppose an API has served partners for years with `HmacSHA1`. The security team wants to migrate to `HmacSHA256` and **stop accepting HmacSHA1**. Simply changing code to `Mac.getInstance("HmacSHA256")` will break un-upgraded clients; letting the server "try SHA-256 first and then try SHA-1" lets attackers exploit fallback and leaves everyone unsure whether the legacy algorithm has truly been turned off.

The topic **Retiring legacy algorithms** belongs to the **Algorithm agility** chapter: the ability to change cryptographic suites under a controlled policy without accidentally breaking signing contracts or creating security downgrade paths.

After this lesson, learners can:

- Distinguish **MAC algorithm retirement**, **shared secret rotation**, **canonical contract upgrades**, and **client identity revocation**.
- Build a roadmap of inventory → announcement → bounded dual-accept → cutoff → removal with safe rollback conditions.
- Bind `algorithm suite`, contract version, key ID, and secret to the right request; avoid `algorithm confusion` and `downgrade`.
- Design an **allowlist-first** Java/Spring Security verifier with no fallback across algorithms or secrets.
- Keep replay protection, authorization, proxy/gateway contracts, and error semantics consistent during the transition.
- Write positive/negative, contract, concurrency, and observability tests proving the legacy algorithm is genuinely retired.

> **Guiding principle:** the algorithm accepted by the verifier must come from **server-side policy**, never unconditional choice from a client header.

## 2. Why retire old algorithms, and why not oversimplify the risk?

An algorithm may be retired due to security standards, internal policy, higher assurance goals, implementation/provider issues, auditability, or SDK synchronization plans.

For example, `SHA-1` is no longer suitable for many **digital signature or collision-resistant hashing** use cases. However, one must distinguish **collision attacks on plain SHA-1 hashes** from **the security of HMAC-SHA1**: the existence of SHA-1 collisions does **not automatically** mean an attacker can forge HMAC-SHA1 without knowing the secret. Even so, a system can and often should move to HMAC-SHA-256 for assurance, policy, or system-longevity reasons. Likewise, concerns about plain MD5 hashes should not be mechanically overstated as an exact description of every HMAC-MD5 variant.

Never claim an algorithm is "100% secure" or "completely broken" without clear context, version, key length, and threat model. In this document, `HmacSHA1` is used as a **hypothetical legacy algorithm to retire by policy**, and `HmacSHA256` as the target algorithm; real decisions must follow your organization's current cryptographic requirements.

Retiring an algorithm also shrinks the **attack surface**: fewer parsers, fewer MAC verification paths, and fewer configuration combinations to test. However, it is a potentially breaking change for long-lived clients, so transition planning and observability are mandatory.

## 3. Four things often mistakenly called "version"

| Concept | Example | Purpose | Automatically implies algorithm change? |
| --- | --- | --- | --- |
| **Algorithm suite ID** | `hmac-sha256-v2` | Specifies exact MAC algorithm and supported parameters | Yes, by suite definition |
| **Canonical contract version** | `HMAC-REQ-V2` | Specifies signed bytes: method, URI, headers, body, newlines, encoding | Not necessarily |
| **Key ID / key version** | `partner-a-key-2026b` | Selects the active secret for a client | Not necessarily, though it can be bound to a suite |
| **API version** | `/api/v2/orders` | Changes business contract or routing | Not by default |

Two requests both using `HmacSHA256` still produce different MACs if one signs the raw path and the other signs the post-gateway-rewrite path. Conversely, a client can rotate from key A to key B while keeping `HMAC-REQ-V2`. Therefore, **algorithm migration**, **key rotation**, and **canonicalization migration** must be tracked as distinct changes even when rolled out together.

A configuration can bind key IDs to suites:

```text
client: partner-reporting
  key_id: reporting-old      suite: hmac-sha1-v1    status: RETIRING
  key_id: reporting-current  suite: hmac-sha256-v2  status: ACTIVE

client: partner-fulfillment
  key_id: fulfillment-v2     suite: hmac-sha256-v2  status: ACTIVE
```

**Never infer the algorithm by parsing substrings of `key ID`**. The suite, key status, client/tenant mapping, and validity bounds must come from a trusted registry/policy.

## 4. Threat model: downgrade and algorithm confusion

### 4.1. Downgrade via self-declared headers

A client might send:

```http
X-Hmac-Suite: hmac-sha1-v1
X-Key-Id: reporting-old
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-0000000000000001
X-Signature: <legacy-signature>
```

These headers are **untrusted input**. If the server lets `X-Hmac-Suite` pick any provider-supported algorithm, an attacker can force the verifier onto a weak or poorly controlled verification path. The value may only serve as a **candidate selector**, which must then pass the allowlist, migration phase check, per-client/key policy, and canonical request binding.

After the cutoff date, requests declaring the legacy suite must be rejected even if the old secret remains stored for audit or approved rollback. "Key still stored" does **not** mean "algorithm is still allowed for authentication".

### 4.2. Algorithm confusion

Common mistakes:

- Accepting arbitrary strings like `alg=none` or identifiers not in the allowlist.
- Choosing the algorithm by **signature length** instead of suite ID and key policy.
- Changing `X-Hmac-Suite` after the request is signed without the verifier checking that the suite is inside the protected scope.
- Using a key version belonging to HMAC-SHA-256 yet verifying with HMAC-SHA-1 because the header requested it.
- Accepting the same request through multiple verification paths with different canonicalizations.
- Having different instances use different crypto providers/algorithm aliases, producing inconsistent cluster behavior.

**Safety condition:** the set of accepted suites must be finite, determined by server policy, and explicitly bound to key version/canonical version. If the suite does not match the registered key, **do not try another suite**.

### 4.3. No fallback on MAC mismatch

The following code illustrates what **not** to do:

```java
// WRONG: for a contract with explicit suite and key ID.
if (!verifyWithSha256(request)) {
    if (verifyWithSha1(request)) {
        accept(request);
    }
}
```

Why is it wrong? A client declaring v2 with a wrong MAC could be accepted via v1; logs fail to indicate which credential actually authenticated; cutoff policy is bypassed; and key rotation and replay stores can fragment across versions. **One request → one permitted suite → one key version → one canonical contract → one outcome.**

## 5. Designing a canonical request with domain separation

An illustrative v2 puts the suite name and contract version at the top:

```text
HMAC-REQ-V2
suite:hmac-sha256-v2
POST
/integrations/orders?source=partner
x-key-id:reporting-current
x-nonce:n-0000000000000001
x-timestamp:2026-11-28T03:15:00Z
content-type:application/json
x-content-sha256:<lowercase-hex-sha256-of-body>
```

Lines are joined with **LF (0x0A)** per contract with no trailing LF and UTF-8 encoded; signed header names/ordering, path/query, and raw body representation must be specified precisely. V2 signs or **cryptographically binds** the suite selector, key ID, and timestamp/nonce. `X-Signature` is the HMAC output so it is omitted from the input.

When an attacker changes only:

```text
X-Hmac-Suite: hmac-sha256-v2
→ X-Hmac-Suite: hmac-sha1-v1
```

both policy and key-suite binding must reject. Even while the legacy suite is in its grace period, the canonical bytes/suite/key of the request must conform to **the single selected contract**, never tweaked to "guess" how it was signed.

Putting a distinct prefix into the canonical message provides **domain separation** between protocol versions, avoiding accidental reuse of the same bytes across signing domains. However, **do not retroactively add a prefix for already-deployed v1 clients if v1 previously did not sign that prefix**; preserve the exact v1 contract while permitted, release v2 under the new contract, and retire v1 on schedule.

In HTTP, `Host`/`:authority`, raw URI/query, percent-encoding, duplicate parameters, HTTP/1.1 ↔ HTTP/2/3, and signed headers can change across proxies. The v2 contract must clearly specify the **verification point**: at the gateway before rewrites or at the backend using trusted metadata. Retiring an old algorithm does not replace ensuring a sound canonical request.

## 6. State machine for algorithm retirement policy

To avoid "indefinite dual accept", define server-level migration states:

```mermaid
flowchart LR
    A["INVENTORY\nknow active clients/suites"] --> B["ANNOUNCED\nnotify + publish deadline"]
    B --> C["DUAL_ACCEPT\nlegacy v1 + new v2\ntime-bounded"]
    C --> D["NEW_ONLY\nonly v2 authenticated"]
    D --> E["REMOVED\ndelete legacy code/provider\npaths and fixtures"]
    C -. "Emergency: revoke early\nif policy requires" .-> D
```

| Phase | Behavior for legacy | Behavior for new suite | Transition condition |
| --- | --- | --- | --- |
| **Inventory** | Follow current policy; measure baseline | May not be released yet | Identify clients/SDKs, verification points, and proxy hops |
| **Announced** | May continue during support window | Publish new test vectors/SDKs | Deadline and support channels communicated |
| **Dual accept** | Only for clients/keys in grace-period allowlist | Prefer v2, issue new keys | Canary, monitor success/errors and migration ratio |
| **New only** | **Reject** all legacy requests outside approved exceptions | Accept valid v2 | Cutoff policy enforced on every node |
| **Removed** | No v1 verification code path remains | Only v2 per policy | Proven zero valid traffic depends on v1 |

Do not treat **announced** as **retired**. The cutoff date is when **the server rejects authentication** with the old suite, not merely when it stops issuing new secrets. The removal date can come later to allow controlled code rollback, provided policy keeps v1 blocked.

### 6.1. Deadlines and clocks

The server checks cutoff against the **trusted server clock** at the verification point, never using the client-sent `X-Timestamp` to "qualify" for pre-cutoff policy. If a request was signed before the deadline but arrives after the deadline, the system must define a clear rule: typically rejected under current policy; if an in-flight exception exists, it must be bounded and explicitly documented.

A timestamp valid for HMAC freshness **does not prove** that the algorithm is still permitted by policy.

### 6.2. Canary and controlled exceptions

During the grace period, some partners may need extra time to migrate. Allowlists can be scoped to **registered clients and specific keys** with expiration, approvers, and auditing. Never let a client extend legacy algorithm privileges merely via a self-declared `X-Client-Id`.

If a new risk emerges, the security team may move the cutoff earlier. This procedure requires a **server-side kill switch** with change control, tests, and monitoring; a kill switch never means turning on a "skip HMAC" mode.

## 7. Practical migration plan for client and server

### Step 1 — Inventory before changing policy

List all **actual verification points**: gateways, Spring MVC `OncePerRequestFilter`, Spring WebFlux `AuthenticationWebFilter`, batch adapters, webhook endpoints, and instances still supporting v1. Evaluate whether each point shares the same policy/configuration.

From authorized telemetry, break down attempts by suite, route, environment, outcome, and **authenticated** clients. For failed requests, never infer a verified client from a self-declared key ID.

### Step 2 — Choose target algorithm, key, and contract

In this example, the target `HmacSHA256` is an explicit JCA algorithm, not an arbitrary string. Generate **new secrets using an appropriate random source**, store them in a vault/KMS/secret manager, and issue **new key IDs**. Use independent keys between old and new suites to reduce credential misuse risk and simplify targeted revocation.

For HMAC-SHA-256, a random shared secret with strong entropy, such as 256 bits, is a common choice; actual key length must follow organizational policy. Never use guessable human passwords as HMAC keys, and never send secrets through logs or support tools.

### Step 3 — Release v2 with test vectors

The client SDK and server verifier must agree on:

- Suite/version identifier and how it is bound into the canonical message.
- Byte-level method, raw URI/query, signed headers, body digest, charset, LF/CRLF.
- Signature encoding: e.g., standard Base64 of the **full 32-byte** HMAC-SHA-256 MAC.
- Key ID → key version → allowed suite → client/tenant mapping.
- Timestamp/nonce format, allowed skew, and nonce TTL.
- HTTP 401/403/503 contract and appropriate `WWW-Authenticate` challenge.

Golden vectors must be generated and verified **independently** for signer/verifier, rather than using one shared function and concluding both are right.

### Step 4 — Bounded dual accept

During migration, the server may accept **two distinct contracts**, but only when the suite header has been strictly parsed, the suite is allowlisted, and the key registry confirms that key is permitted to use that suite. Never invoke v1 just because a v2 MAC failed.

Every verification must still check body integrity, timestamp, nonce, key status, client mapping, and authorization. Never "widen the timestamp window" or disable anti-replay to reduce rollout errors.

### Step 5 — Cutoff and block legacy paths

At the announced time (or earlier per security decision), switch policy to **new-only** on all instances. Verify that v1 requests are rejected **before entering business logic**, including old keys still present in the registry.

If issues arise, prefer fixing the client, issuing new keys, or rolling back v2 canonicalization bugs. **Never silently re-enable a retired algorithm** without a risk assessment and explicit approval.

### Step 6 — Removal and attack surface reduction

Once proven that v1 is no longer accepted and no valid client depends on it, remove v1 verifier code paths, legacy config aliases, old keys from the online credential store per retention policy, old SDK docs, and expired exceptions. Keep regression tests verifying v1 **is rejected** instead of deleting all negative tests.

## 8. Policy model: the server decides which suites are allowed

A minimal model in Java:

```java
import java.time.Instant;
import java.util.Set;

public enum HmacSuite {
    LEGACY_SHA1("hmac-sha1-v1", "HmacSHA1", 20),
    CURRENT_SHA256("hmac-sha256-v2", "HmacSHA256", 32);

    private final String wireId;
    private final String jcaName;
    private final int macBytes;

    HmacSuite(String wireId, String jcaName, int macBytes) {
        this.wireId = wireId;
        this.jcaName = jcaName;
        this.macBytes = macBytes;
    }
    public String wireId() { return wireId; }
    public String jcaName() { return jcaName; }
    public int macBytes() { return macBytes; }

    public static HmacSuite parseStrict(String wireId) {
        for (HmacSuite suite : values()) {
            if (suite.wireId.equals(wireId)) return suite;
        }
        throw new InvalidHmacCredentials("Invalid HMAC credentials");
    }
}

public record SuitePolicy(
        Set<HmacSuite> globallyAllowed,
        Instant legacyCutoff) {

    public boolean allows(HmacSuite suite, Instant now) {
        if (!globallyAllowed.contains(suite)) return false;
        if (suite == HmacSuite.LEGACY_SHA1
                && !now.isBefore(legacyCutoff)) return false;
        return true;
    }
}
```

This is an **illustrative model**: `InvalidHmacCredentials` is an application exception you define or replace with Spring Security's `BadCredentialsException`. `SuitePolicy` must be built from trusted configuration (validated policy snapshot). `globallyAllowed` must be defensively copied/frozen in production implementations if shared across threads; never accept a mutable `Set` from a request.

After the cutoff date, `LEGACY_SHA1` is rejected **even if the v1 key is still active in the registry**. Per-client/key policies may tighten restrictions further during the grace period, but must never implicitly extend the global cutoff.

Illustrative post-cutoff configuration:

```yaml
hmacAuthentication:
  policyVersion: "retirement-2026-11"
  globallyAllowedSuites:
    - hmac-sha256-v2
  legacySuite:
    name: hmac-sha1-v1
    acceptance: disabled
  requireExplicitSuite: true
  rejectUnknownSuite: true
  rejectFallbackVerification: true
  nonceStore:
    mode: atomic-shared
```

The YAML above is **not built-in Spring Security configuration**. The application must implement its own policy class, validated loader, synchronized gateway/backend rollout, and config tests. Never store shared secrets in plain YAML.

## 9. Java verifier: selecting exactly one suite and key

The code below focuses on **algorithm selection rules**. Interfaces `SignedHmacRequest`, `KeyRegistry`, `CanonicalRequestEncoder`, and `NonceStore` are application-implemented abstractions, not built-in Spring Security APIs:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import org.springframework.security.authentication.BadCredentialsException;

public final class StrictHmacVerifier {
    private final SuitePolicy policy;
    private final KeyRegistry keys;
    private final CanonicalRequestEncoder encoder;
    private final NonceStore nonces;
    private final Clock clock;

    public StrictHmacVerifier(
            SuitePolicy policy,
            KeyRegistry keys,
            CanonicalRequestEncoder encoder,
            NonceStore nonces,
            Clock clock) {
        this.policy = policy;
        this.keys = keys;
        this.encoder = encoder;
        this.nonces = nonces;
        this.clock = clock;
    }

    public VerifiedClient verify(SignedHmacRequest request) {
        // Parser must reject duplicate/malformed suite, keyId,
        // timestamp, nonce, signature before reaching this method.
        HmacSuite suite = HmacSuite.parseStrict(request.suiteId());
        Instant now = clock.instant();
        if (!policy.allows(suite, now)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Registry must fail closed if infrastructure lookup fails.
        ClientHmacKey key = keys.findUsable(request.keyId())
                .orElseThrow(() ->
                        new BadCredentialsException("Invalid HMAC credentials"));

        if (key.suite() != suite || !key.allowedForClientNow(now)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        byte[] received;
        try {
            received = Base64.getDecoder()
                    .decode(request.signatureBase64());
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
        if (received.length != suite.macBytes()) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Encoder extracts method/URI/headers/body from actual request,
        // binding suite+keyId+timestamp+nonce per contract.
        byte[] canonicalBytes = encoder.encode(request, suite);
        byte[] expected;
        try {
            Mac mac = Mac.getInstance(suite.jcaName());
            mac.init(key.secretKey());
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException ex) {
            throw new HmacInfrastructureException(
                    "HMAC provider unavailable", ex);
        }
        if (!MessageDigest.isEqual(expected, received)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Freshness check and nonce claim must execute fail closed
        // before invoking business logic. Both timestamp and nonce are signed.
        if (!nonces.timestampWithinWindow(request.timestamp(), now)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
        if (!nonces.claimAtomically(
                key.clientId(), request.nonce(), request.timestamp())) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        return new VerifiedClient(key.clientId(), key.tenantId());
    }
}
```

The snippet intentionally **omits** the full HTTP parser, body size limits, duplicate header handling, key-cache invalidation, authorization, or credential hygiene. Those responsibilities belong to companion components. `ClientHmacKey` must supply `suite`, `clientId`, `tenantId`, and `SecretKey` from a secure store, enforcing status and validity windows per policy. For keys stored in HSMs or non-exportable providers, the crypto layer must use provider handles rather than assuming raw key bytes can always be extracted.

**Key points to note in the code:**

- `suite.jcaName()` comes from an internal enum **after allowlist validation**, never `Mac.getInstance(request.getHeader("X-Algorithm"))`.
- `key.suite() != suite` rejects claiming an algorithm different from the key's metadata. Never try a second key/suite when the MAC fails.
- `encoder.encode(...)` must protect the suite ID/key ID and freshness fields; never accept a canonical string sent by the client.
- `MessageDigest.isEqual(...)` compares MAC bytes; signature length must match the suite exactly. Never truncate MACs arbitrarily for "compatibility".
- `nonces.claimAtomically(...)` must use a shared store with atomicity and appropriate TTL, never determining "nonce seen" from logs.
- If the key store, nonce store, or crypto provider fails, fail closed and return an appropriate server error; never fall back to legacy or treat the request as valid.

### 9.1. Notes on exceptions and security context

`HmacInfrastructureException` is an example application runtime exception. Do not map infrastructure failures to credential failures across the board, as that can cause clients to retry signing fruitlessly and mask outages. In Spring MVC, an `AuthenticationProvider` can throw `AuthenticationException` for bad credentials; the filter or entry point must return `401` without setting `SecurityContextHolder` to authenticated.

In WebFlux, `ReactiveAuthenticationManager` returns a `Mono<Authentication>` once all checks pass or `Mono.error(...)` on failure; never call `block()` on the event loop to query the registry/nonce store, and never manually `subscribe()` and let downstream execute before verification finishes.

The authenticated `Authentication` must contain the client/tenant from the registry, then load authorities from server policy. A valid HMAC does **not** automatically grant all permissions: missing `ORDER_CREATE` is a `403` issue, not a SHA-256 algorithm failure.

## 10. Cross-algorithm and cross-version replay protection

A subtle migration bug is using **two independent nonce stores**:

```text
nonce-store-v1: (client=A, nonce=N) → unseen
nonce-store-v2: (client=A, nonce=N) → unseen
```

If a client or attacker can produce valid requests under both suites during the grace period, the same nonce could be used across two different verification paths, violating replay policy if the contract expects **each nonce to be used once per client**.

Define the **replay scope** by contract. When the same client needs a single nonce namespace across all versions, the anti-replay key should bind `verifiedClientId + nonce` (namespaced by API where appropriate), **without accidentally splitting by algorithm suite**. Claiming must be atomic across all instances and the TTL must cover the valid timestamp window.

If versions have separate nonce namespaces for a legitimate reason, document it in the threat model; never assume "separate stores" are harmless. For retries, an **idempotency key** serves legitimate business retries, distinct from nonces preventing replay of signed requests.

A v1 request rejected at cutoff **should not reach the nonce claim step** just to record it in the store. When a MAC is invalid, recording the nonce can allow an attacker without the secret to "burn" a legitimate client's nonces. The order of MAC, timestamp, nonce, and key selection checks must be designed and tested consistently.

## 11. Key rotation and algorithm retirement: parallel yet distinct

During migration, the following may coexist:

```text
Partner A
  key-v1: HMAC-SHA-1,  RETIRING
  key-v2: HMAC-SHA-256, ACTIVE

Partner B
  key-v2: HMAC-SHA-256, ACTIVE
```

**Both policy levels must pass:**

1. The suite is in the allowlist and not past cutoff.
2. The specific key ID is active, bound to the right suite and client, and not revoked.

Do not allow a revoked v1 key back in simply because `dual-accept` is enabled. Do not treat key v2 as automatically replacing key v1 if a request still sends the old key ID: v2 must be explicitly selected and signed under the v2 contract by the client.

During transition, audit the **actually verified suite** and authorized key reference. Requests with invalid signatures or nonexistent key IDs can only record `client_ref=unknown`; never treat self-declared `X-Client-Id` as an authenticated client.

If retiring an algorithm responds to an urgent security issue, affected keys/credentials may need immediate revocation rather than a long overlap period. That decision belongs to policy/threat modeling and requires change control.

## 12. Distinguishing authentication, authorization, and availability errors

| Scenario | Typical HTTP | Semantics and what not to do |
| --- | --- | --- |
| Client declares unsupported suite | `401 Unauthorized` per credential contract | Do not try a similar suite |
| Legacy suite after cutoff | `401` | Do not allow even if old key remains stored |
| Wrong signature for valid suite | `401` | Do not fall back to legacy algorithm |
| Nonexistent, revoked, or wrong-suite-bound Key ID | `401` | Do not disclose which keys exist |
| Expired timestamp or reused nonce | `401` | Do not disable freshness to boost success rate |
| Invalid HTTP header syntax/framing | `400 Bad Request` at parser/gateway | Do not pass ambiguous requests to verifier |
| Valid HMAC but missing authority | `403 Forbidden` | Do not grant roles based solely on signature |
| Valid HMAC but cross-tenant access | `403` or `404` per policy | Do not return another tenant's data |
| Key registry, nonce store, or crypto provider unavailable | Appropriate server error, typically `503 Service Unavailable` | Fail closed; never assume MAC is valid |
| Rate limited from probing suites/keys repeatedly | `429 Too Many Requests` | Do not turn into a key-status oracle |

For HMAC-protected endpoints, `401` needs a `WWW-Authenticate` challenge matching the published authentication scheme. If the API defines `HMAC` as a scheme, document the challenge syntax; never return `WWW-Authenticate: Bearer` on an endpoint that does not support Bearer.

Public responses for unsupported suite, known key + bad MAC, and unknown key should be **uniform within the intended disclosure boundary**, for example:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="integrations"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "INVALID_REQUEST_AUTHENTICATION",
  "requestId": "req-6af1"
}
```

`HMAC` here is a hypothetical application scheme name. Never send lists of secrets, valid key IDs, fallback algorithms, or expected signatures to callers. Migration details belong in **authenticated integration docs** or proactive partner notices, not in authentication errors acting as an exploration oracle for internal policy.

## 13. Monitoring migration without creating leakage channels

Useful operational signals:

| Signal | Recommended attributes | Helps answer |
| --- | --- | --- |
| `hmac_auth_attempts_total` | `suite`, `outcome`, `route`, `environment` | How much v1/v2 traffic remains? |
| `hmac_auth_failures_total` | Bounded `reason`: `suite_disabled`, `mac_mismatch`, `key_unusable`... | Policy rejection or signer bug? |
| `hmac_auth_dependency_errors_total` | `dependency`, `service` | Outage in key/nonce store? |
| `hmac_auth_verification_seconds` | `suite`, `outcome` | Does v2 noticeably increase latency? |
| Security audit events | `request_id`, `trace_id`, `verified_client_ref`, policy version | Which client authenticated and with which suite? |
| Deployment markers | `build`, `policy_version`, deployment timestamp | Do alerts correlate with cutoff/canary? |

Prometheus labels should use the **finite suite set** such as `hmac-sha1-v1` and `hmac-sha256-v2`; never put raw `X-Key-Id`, arbitrary partner client IDs, nonces, signatures, or raw URIs in labels. A suite label from an unverified header may only be counted as a validated **claimed suite**, never conflated with "successfully authenticated under that suite".

Metrics to separate:

- **Legacy authenticated traffic**: v1 requests with valid MACs allowed by policy during the grace period.
- **Legacy rejection after cutoff**: attempts declaring v1 rejected by policy.
- **v2 signature mismatch**: canonicalization, key/version, or SDK bugs.
- **Infrastructure error**: unable to verify due to unavailable dependencies; never lump into client errors.

After cutoff, seeing v1 metrics "near 0" is insufficient. Run **active probes** verifying that every gateway instance and backend deployment rejects v1. A forgotten instance behind a load balancer can create a hole even when aggregate dashboards show low traffic.

## 14. Contract testing during algorithm retirement

A safe migration needs **two independent sets of golden vectors**:

```text
Legacy contract v1:
  testKeyId
  testSharedSecret
  canonicalBytesV1 (hex)
  expectedHmacSha1Bytes (20 bytes)
  expectedSignatureEncoding

Current contract v2:
  testKeyId
  testSharedSecret
  canonicalBytesV2 (hex)
  expectedHmacSha256Bytes (32 bytes)
  expectedSignatureEncoding
```

Never use production secrets in vectors. While v1 is allowed, v1 positive tests must succeed under the proper key/policy; after cutoff, **those exact same vectors must fail at the policy gate**, even though the underlying MAC computation would still succeed.

### 14.1. Mandatory decision matrix

| Case | During dual-accept for valid v1 key | After cutoff/new-only |
| --- | --- | --- |
| v1 + v1 key + valid v1 MAC + fresh nonce | Can authenticate if policy allows | **401** |
| v2 + v2 key + valid v2 MAC + fresh nonce | Authenticate | Authenticate |
| Declare v2 but send v1 MAC | 401 | 401 |
| Declare v1 but send v2 MAC | 401 | 401 |
| v2 using key ID bound only to v1 | 401 | 401 |
| v1 using key ID bound only to v2 | 401 | 401 |
| Suite `none`/unknown string | 401 | 401 |
| Missing/duplicate suite header | Reject | Reject |
| Revoked v1 key, valid MAC | 401 | 401 |
| Valid v2 MAC, expired timestamp | 401 | 401 |
| Valid v2 MAC, reused nonce | 401 | 401 |
| Valid v2 MAC, client lacks `ORDER_CREATE` | 403 | 403 |
| Registry/nonce store unavailable | Server error and fail closed | Server error and fail closed |

Every negative test must have a **positive control** with a valid timestamp, fresh nonce, and an endpoint genuinely enforcing HMAC. If every test returns `401` due to a misconfigured test clock, you cannot conclude the verifier rejected the old suite for the right policy reason.

### 14.2. Testing no silent fallback

In unit tests, use spies/mocks to assert:

```java
// Illustrative pseudocode for validly selected v2 suite:
verify(algorithmResolver, times(1))
        .resolve(HmacSuite.CURRENT_SHA256);
verify(algorithmResolver, never())
        .resolve(HmacSuite.LEGACY_SHA1);

// And when the suite is disabled:
verifyNoInteractions(cryptoVerifier); // Policy gate rejects before MAC.
```

These assertions only hold if the real application separates `algorithmResolver` and `cryptoVerifier` as dependencies called in that order. Tests may instead use counters or audit instrumentation to verify **at most one allowed suite per attempt**, without forcing mock structures where production code has no resolver abstraction.

### 14.3. JUnit example for cutoff policy

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Instant;
import java.util.EnumSet;
import org.junit.jupiter.api.Test;

class HmacRetirementPolicyTest {
    static final Instant CUTOFF =
            Instant.parse("2026-12-01T00:00:00Z");

    SuitePolicy policy = new SuitePolicy(
            EnumSet.of(
                    HmacSuite.LEGACY_SHA1,
                    HmacSuite.CURRENT_SHA256),
            CUTOFF);

    @Test
    void legacyAllowedBeforeCutoffOnlyWhenPolicyListsIt() {
        assertTrue(policy.allows(
                HmacSuite.LEGACY_SHA1, CUTOFF.minusSeconds(1)));
        assertFalse(policy.allows(
                HmacSuite.LEGACY_SHA1, CUTOFF));
        assertFalse(policy.allows(
                HmacSuite.LEGACY_SHA1, CUTOFF.plusSeconds(1)));
    }

    @Test
    void currentSuiteRemainsAllowedAcrossCutoff() {
        assertTrue(policy.allows(
                HmacSuite.CURRENT_SHA256, CUTOFF.minusSeconds(1)));
        assertTrue(policy.allows(
                HmacSuite.CURRENT_SHA256, CUTOFF.plusSeconds(1)));
    }

    @Test
    void disablingLegacyInAllowlistRejectsItEvenBeforeCutoff() {
        SuitePolicy strict = new SuitePolicy(
                EnumSet.of(HmacSuite.CURRENT_SHA256), CUTOFF);
        assertFalse(strict.allows(
                HmacSuite.LEGACY_SHA1, CUTOFF.minusSeconds(10)));
    }
}
```

This test covers **pure policy logic**, not HTTP, canonicalization, key registry, or nonce store. The date `2026-12-01` is a **hypothetical fixture**, not a real retirement schedule for any module.

### 14.4. MockMvc and WebTestClient

Spring MVC:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class RetiredSuiteMvcTest {
    @Autowired MockMvc mockMvc;

    @Test
    void retiredLegacySuiteCannotAccessBusinessEndpoint()
            throws Exception {
        // Test fixture: policy is past cutoff;
        // headers/body, key, and v1 MAC all satisfy the legacy contract.
        var signedLegacy = legacyTestSigner.validPost(
                "/integrations/orders", "nonce-after-cutoff");

        mockMvc.perform(post("/integrations/orders")
                .headers(signedLegacy.headers())
                .content(signedLegacy.body()))
            .andExpect(status().isUnauthorized());

        // Spy/repository: assert no order created, no authenticated principal.
    }
}
```

`legacyTestSigner` and `signedLegacy` are **application-defined test helpers**. Use a fixed `Clock`, a test key registry where v1 keys may still exist, an isolated nonce store, and a signer producing a **genuinely valid v1 MAC**; never use a placeholder signature. If the legacy request already has a bad MAC, a `401` status proves nothing about retirement policy.

For WebFlux, use `WebTestClient` exercising `SecurityWebFilterChain` with identical body/headers, while asserting the reactive authentication manager produces no `Authentication` when the suite is disabled. In both MVC and WebFlux, also test with a v2 key and fresh nonce to confirm the **positive control still passes**.

## 15. Gateway/proxy: every verification point must share the same policy

```mermaid
flowchart LR
    C["Client v1 / v2"] --> G["API Gateway\nHMAC? rewrite?"]
    G --> P["Reverse proxy"]
    P --> S["Spring MVC / WebFlux\nHMAC verifier"]
    S --> A["Authorization\nbusiness handler"]
    O["Trusted retirement policy"] -. "gate" .-> G
    O -. "gate" .-> S
```

A common risk is that the gateway blocks v1, while an internal endpoint can hit the backend directly and get authenticated by a legacy filter. Conversely, the backend retires v1 while the gateway still verifies it and forwards a "verified client" header that the backend trusts unconditionally.

To prevent such bugs:

1. **Inventory trust boundaries**: where signatures are verified and where assertions from the gateway are accepted.
2. **Only trust verified identity from the gateway over a protected channel** (e.g., mTLS or signed internal assertions); the gateway must strip any Internet-supplied identity headers.
3. **Synchronize cutoff policy** across every verification point, including special routes, canary instances, and failover regions.
4. **Do not let proxies alter signed fields**: method, URI/query, key ID, suite, timestamp/nonce, signed headers, and body digest per contract.
5. **Test H1/H2/H3**: lowercase header names, hop-by-hop stripping, `Connection` tokens, body framing; do not sign `Transfer-Encoding`/`Connection`.
6. **Prevent direct bypass**: keep the backend unexposed so clients cannot skip the gateway when edge verification is mandatory.

If changing canonicalization alongside the algorithm, split tests along each axis: v1/v2 algorithm, raw/external/internal path, with/without proxy, old/new key. When a test fails, the team can immediately isolate whether it is a suite policy issue or a request-bytes mismatch.

## 16. Rollback and kill switches must not become backdoors

A real migration may uncover a v2 bug after turning on new-only: client SDK mistakenly signs with URL-safe Base64, gateway rewrites the query, or the key registry updates slowly. The reaction **should not** be "re-enable SHA-1 cluster-wide" just to make traffic green again.

Preferred options:

- Fix the canonicalizer/SDK/gateway and release a hotfix.
- Provision secrets/key IDs properly for the new suite and revoke misconfigured keys.
- Adjust canary rollout before the deadline if security conditions allow.
- Roll back to the old code build while **keeping the policy blocking legacy**, if the implementation decouples code from policy.
- Only open an **approved, time-bounded legacy exception** when risk assessment permits, with auditing, monitoring, and a closure plan.

If the reason for retiring the algorithm is a severe vulnerability, there is **no default right to roll back**. An `"allow-legacy=true"` toggle must be a protected, audited change, not a public feature flag a client can flip via a header.

Any rollback must verify that timestamps/nonces, authorization, and key revocation remain intact. Restoring availability must never mean skipping signature verification.

## 17. Pre- and post-retirement checklist

| Milestone | Check | Pass criterion |
| --- | --- | --- |
| Before migration | Inventory verification points, SDKs/partners | No unmonitored backend/gateway paths |
| Before v2 release | Suite and canonical version specified | Independent golden vectors PASS |
| Before key issuance | Key material generated securely, registry binding | No secret sharing outside policy |
| Before dual accept | Single-valued suite/key headers and allowlist | Reject unknown, duplicate, `none` |
| During grace | v1 only for allowed keys/clients | No fallback on bad v2 MAC |
| During grace | v2 positive and tampering negative | MAC/body/nonce tests PASS |
| Before cutoff | Clocks, policy rollout, regions/instances | Uniform cutoff semantics |
| At cutoff | **Valid** v1 MAC is rejected | `401`, no principal/side effect |
| After cutoff | Valid v2 continues working | Auth success and proper authorization |
| After cutoff | Replay across v1/v2 paths | No policy-violating nonce reuse |
| After cutoff | Logs, metrics, audits, and alerts | Shows `suite_disabled`, no key/secret leaks |
| Before removal | v1-rejected regression suite | PASS across all ingress paths |
| After removal | Legacy code/config gone | No bypass via old configuration |

**Never treat "no SHA-1 requests seen in logs" as proof that SHA-1 is blocked.** There might simply be no traffic. You must actively send requests with valid legacy signatures through every valid ingress path and verify they are rejected.

## 18. Exercise: retire HmacSHA1 without disrupting HmacSHA256

Suppose:

- `POST /integrations/orders` requires `ORDER_CREATE`.
- `GET /integrations/orders/{id}` requires `ORDER_READ`.
- `partner-reporting` belongs to `tenant-a`, has `ORDER_READ`, and holds both v1 and v2 keys during migration.
- `partner-fulfillment` belongs to `tenant-b`, has `ORDER_READ` and `ORDER_CREATE`, and uses only v2.

Steps:

1. **Build the inventory table**: client, key ID, suite, canonical contract, endpoint, gateway, last successful authentication timestamp, and owner.
2. **Design the header contract** with `X-Hmac-Suite`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and body digest; define single-value rules, format, and canonical bytes.
3. **Implement the suite enum and policy gate** using the server clock, allowlist, and cutoff; never call raw `Mac.getInstance` with a client-supplied header.
4. **Provision two separate test key sets** for v1/v2; never use production secrets. Build independent golden vectors and signer/verifier tests.
5. **During dual accept**, verify v1 and v2 succeed only with the right key/suite/policy; declaring v2 with a v1 MAC must return `401` with no fallback.
6. **Test anti-replay** across both suites, ensuring uniform nonce scope and TTL, rejecting cross-version client/nonce reuse when required by contract.
7. **Test authorization**: `partner-reporting` validly signing v2 yet calling POST still returns `403`; `partner-fulfillment` signs validly and is authorized to create orders.
8. **Simulate cutoff** with `Clock.fixed`: the same v1 request with a valid MAC is accepted before cutoff and gets `401` at/after cutoff; valid v2 requests continue to succeed.
9. **Run E2E through a gateway** including URI rewrites, HTTP/1.1, and HTTP/2 if supported, confirming signed headers are neither dropped nor altered.
10. **Set up dashboards/alerts** for `suite_disabled`, v2 mismatches, dependency errors, and rotation; add a runbook and removal plan.

### Self-check questions

**1. Do plain SHA-1 hash collisions immediately prove HMAC-SHA1 can be forged?** No. They are two different cryptographic constructions. Nonetheless, retiring HMAC-SHA1 may still be required for assurance, policy, or upgrade plans.

**2. Why not let clients send any `X-Algorithm` and call `Mac.getInstance(...)`?** Because untrusted input must not dictate which algorithms are accepted. You must parse against an allowlist and enforce policy and key binding.

**3. If the header declares v2 but the v2 MAC fails, should we try v1?** No. That creates a silent downgrade and can accept requests violating the contract.

**4. Does a new `X-Key-Id` automatically guarantee SHA-256 is used?** No. The registry must bind the key ID to its allowed suite; code must check that mapping before MAC verification.

**5. At cutoff, should a v1 request signed before the deadline but arriving after the deadline be accepted?** Under typical policy, no; the server uses verification time and effective cutoff rather than letting a client-declared timestamp govern policy. Any exception must be explicitly defined.

**6. Why not use two separate nonce stores for v1 and v2 without careful review?** It can allow the same client to reuse a nonce across versions if the anti-replay contract requires client-wide nonce uniqueness.

**7. Once v1 is disabled, what should a validly signed v2 request missing `ORDER_CREATE` return?** `403` per authorization policy; a valid MAC does not automatically grant authority.

**8. When the key store is unavailable, may we let legacy requests through to preserve SLA?** No. The system must fail closed and record an appropriate infrastructure error.

**9. If there have been zero v1 requests for 7 days, is it safe to remove v1 code?** Not yet. All ingress routes/regions and client contracts must be checked, and active tests must prove v1 is already rejected by policy.

**10. Can v1 code remain in the codebase after cutoff?** It may remain temporarily during a controlled operational phase, provided policy blocks v1; the subsequent removal phase deletes legacy code paths to reduce the attack surface.

## 19. Key takeaways

**Retiring a legacy algorithm is an authentication acceptance policy change, not just renaming an algorithm in code.** An agile HMAC system must control suites via a server-side allowlist, bind suites to key versions and canonical contracts, enforce cutoffs using a trusted clock, and **never fall back** when a signature fails. Key rotation, protocol version, and algorithm suite must be managed separately to avoid state confusion.

During dual-accept, you must still verify method/URI/signed headers/body, timestamp/nonce anti-replay, key revocation, and authorization per authenticated principal/tenant. After cutoff, a **mathematically valid** legacy MAC must still be rejected because **policy no longer permits it**. Prove this with golden vectors, HTTP/Spring Security integration tests, gateway E2E tests, and telemetry, then remove legacy support paths according to an approved schedule.
