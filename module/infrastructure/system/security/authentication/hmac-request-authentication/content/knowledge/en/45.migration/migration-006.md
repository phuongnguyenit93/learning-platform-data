# Phased Client Rollout When Transitioning HTTP HMAC Authentication

## 1. Context: Why Shouldn't All Clients Switch at Once?

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module covers HTTP request authentication using **HMAC** with a shared secret and a **canonical request** that may include the method, URI/query, agreed headers, and body or body digest. The server verifies the MAC, checks timestamp/nonce anti-replay, manages key rotation, handles proxies/gateways, and only then establishes identity and performs **authorization**.

Suppose an integration platform serves 120 clients across multiple partners. Some use an older SDK; some built custom signers in Java, JavaScript, or Python; some route through an API gateway that rewrites paths. The organization wants to transition to the `HMAC-REQ-V2` signing contract with explicit signed headers and dedicated key IDs per key version. If rolled out all at once, a single discrepancy in UTF-8 encoding, percent-encoding, JSON serialization, or retry nonces can trigger widespread `401` rejections on valid requests. Conversely, making the server try every canonical variant and secret to maximize "compatibility" opens downgrade vulnerabilities and weakens key controls.

This **Phased Client Rollout** lesson in the **Migration** chapter addresses that problem: moving from the first client cohort to the entire ecosystem through steps with **technical gates, observability metrics, pause mechanisms, and legacy retirement criteria**.

Upon completing this lesson, learners will be able to:

- Inventory and group clients into ordered rollout cohorts based on blast radius and risk.
- Distinguish **SDK version**, **canonical HMAC contract**, **key version**, **algorithm suite**, and **API version**.
- Design a rollout progression of **server-ready → pilot → waves → 100% → retire legacy** without bypassing security checks.
- Implement a Java signer protecting method, URI/query, signed headers, body digest, timestamp, and nonce accurately.
- Monitor each client cohort using bounded-label metrics/audits, diagnosing `401`s caused by canonical mismatch, replay, or key lifecycle.
- Define **go/no-go** criteria, safe rollbacks, Spring MVC/WebFlux tests, and E2E tests through gateways.
- Prove at migration closure that the server no longer accepts legacy authentication paths outside policy.

## 2. Who Is the "Client" and Which Versions Must Not Be Conflated?

In this lesson, a **client** is an application or partner with registered credentials calling the HMAC API. One client can run multiple instances, multiple SDK releases, and multiple key versions concurrently during migration. Never equate a single instance, a single request, or a single key ID with the entire client.

| Change axis | Example | Affects MAC? | Who controls it? |
| --- | --- | --- | --- |
| Client SDK release | `sdk-java-2.4` → `sdk-java-3.0` | May alter signed bytes or retry behavior | Client/partner engineering |
| Canonical contract | `HMAC-REQ-V1` → `HMAC-REQ-V2` | **Yes**; method/URI/header/body format changes | Provider publishing contract |
| Secret/key version | `reporting-a` → `reporting-b` | **Yes**; HMAC key changes | Credential registry and client |
| Algorithm suite | `HmacSHA1` → `HmacSHA256` | **Yes**; MAC and length change | Security policy and key binding |
| Gateway/proxy policy | Path rewrite, header normalization | Potentially | Edge/platform team |
| API version | `/api/v1/orders` → `/api/v2/orders` | Yes if method/URI are signed | API contract owner |
| Authorization policy | `ORDER_READ`/`ORDER_CREATE` | Does not change HMAC itself | Server identity/policy owner |

**Crucial example:** an upgraded SDK might still sign validly with `HMAC-REQ-V1` during migration; conversely, a client not using the official SDK might already implement `HMAC-REQ-V2` accurately. Thus, "90% of SDKs upgraded" **does not mean** "90% of requests are verified by the server under v2."

Tie migration progress to **requests actually verified successfully under the target contract/key version** and verified per-client states, not merely self-reported `X-Hmac-Version` headers from the Internet.

## 3. Security Invariants That Must Hold Across Every Phase

Never sacrifice protective properties to drive down failure rates:

1. **One request → one allowed contract → one key version → one authentication outcome.** If a v2 signature fails, never try v1 or other secrets as a hidden fallback.
2. **Complete signed coverage:** method, URI/query, signed headers, and body/digest are protected per contract. If the client modifies the payload after signing, the server must reject it.
3. **Key ID is an untrusted lookup hint:** principal and tenant are established from the registry only after MAC validation; never rely on self-asserted `X-Client-Id`.
4. **Freshness:** timestamp and nonce must be inside signed bytes, validated against the time window and atomically claimed in a shared store where required.
5. **Key lifecycle:** `PREPARED`/`REVOKED` keys must never verify; `RETIRING` keys are allowed only within a bounded overlap.
6. **Independent authorization:** a valid MAC does not guarantee `ORDER_CREATE` or permission to access another tenant's resources.
7. **Fail closed:** unavailability of the key registry, nonce store, or verifier must never cause requests to pass automatically.
8. **Consistent trust boundaries:** client and verifier must sign and inspect the same agreed representation, even across gateways.
9. **Controlled error disclosure:** never expose secrets, expected MACs, key enumeration cues, or internal canonical bytes in public responses or logs.

This is a **protection-invariant migration**, not a migration that "accepts any signature to reach 100% adoption."

## 4. Specify the Target HMAC Contract Before Releasing SDKs

An illustrative **hypothetical `HMAC-REQ-V2`** for `POST /integrations/orders`:

| Header | Required? | Rule | Signed? |
| --- | --- | --- | --- |
| `X-Hmac-Version` | Yes, exactly one | `hmac-req-v2` | Yes, via domain prefix in canonical string |
| `X-Key-Id` | Yes, exactly one | Opaque ASCII ID registered in registry | Yes |
| `X-Timestamp` | Yes, exactly one | Fixed UTC ISO-8601 | Yes |
| `X-Nonce` | Yes, exactly one | Random, sufficient entropy, contract syntax | Yes |
| `X-Content-SHA256` | Yes, exactly one | Lowercase hex SHA-256 of body bytes | Yes |
| `Content-Type` | Yes for example POST | `application/json` | Yes |
| `Idempotency-Key` | Yes for example POST | Opaque ASCII operation ID, stable across retries of same intent | Yes; governs business deduplication |
| `X-Signature` | Yes, exactly one | Standard Base64 of 32-byte HMAC-SHA-256 | **No**; this is the MAC output |
| `X-Request-Id`/`traceparent` | Optional | Correlation, may be sanitized at gateway | No |
| `Host`/`:authority` | Per HTTP protocol | May be rewritten by proxies | Not in example v2 |
| `Content-Length`/`Transfer-Encoding` | Per transport | Framing, may change across hops | No |

Example canonical bytes as **UTF-8**, lines separated by LF (`0x0A`), with no trailing LF:

```text
HMAC-REQ-V2
POST
/integrations/orders?source=partner
content-type:application/json
idempotency-key:order-operation-17
x-content-sha256:<lowercase-hex-sha256-of-exact-body>
x-key-id:fulfillment-2026b
x-nonce:<nonce>
x-timestamp:2026-11-28T03:15:00Z
```

In this contract, the `HMAC-REQ-V2` line binds the protocol version, so the parser must verify `X-Hmac-Version` equals `hmac-req-v2`. The signed headers list is **fixed by the provider**, lowercased, and ordered as specified. Because `Idempotency-Key` governs side-effect deduplication, example v2 signs it as well so attackers cannot alter the operation ID without invalidating the MAC. `X-Signature` does not sign itself.

**Do not treat this example as a universal HMAC standard.** Production protocols must explicitly specify raw path/query handling, percent-encoding, duplicate query parameters, OWS, duplicate headers, body encoding, version negotiation, and maximum sizes. If another API must sign authority or additional headers, version the contract and golden vectors accordingly.

### 4.1. Even one byte difference changes the contract

```text
Client signs: POST /integrations/orders?b=2&a=1
Server reads: POST /integrations/orders?a=1&b=2
```

Both queries may be semantically equivalent to some applications, yet if v2 signs raw query bytes, different byte order produces a different HMAC. Likewise, JSON whitespace, `%2F` vs `/`, spaces in header values, and gateway-decompressed bodies must all be evaluated against the contract.

Therefore, publish **golden canonical bytes and expected MACs with test secrets**, not just a reference signer snippet. Test vectors must be independent of client/server implementations to uncover shared bugs.

## 5. Overall Rollout Roadmap

```mermaid
flowchart LR
    A["0. Inventory / contract\nbaseline + golden vectors"] --> B["1. Server-ready\ncontrolled v2 verification"]
    B --> C["2. Pilot\nlow-risk clients"]
    C --> D["3. Waves\nexpand cohorts"]
    D --> E["4. Full adoption\nall in-scope clients"]
    E --> F["5. Retire legacy\ncutoff + remove"]
    C -. "Pause / repair" .-> B
    D -. "Pause / rollback cohort" .-> C
```

| Phase | Goal | Gate before advancing |
| --- | --- | --- |
| 0. Inventory | Know who uses which credentials/contracts | Owner list, baselines, and test vectors ready |
| 1. Server-ready | Backend/gateway can verify v2 for authorized clients | Golden vectors, negative tests, and failure injection PASS |
| 2. Pilot | A few fast-feedback clients send v2 on real traffic | Success/latency/side effects stable over observation window |
| 3. Waves | Transition by cohorts with pause/rollback capability | Prior wave met SLOs with zero security regressions |
| 4. Full adoption | All in-scope clients use v2 | Verified v2 adoption per client; zero legacy dependencies |
| 5. Retire legacy | Disable v1 acceptance and remove old code per policy | Valid v1 MAC **rejected** at every ingress; v2 stays healthy |

Percentages like 1%, 5%, 25%, 50%, and 100% are **illustrative**. With few partners carrying high volume each, rolling out by **client/capability/route** is more practical than random per-request percentages.

## 6. Phase 0: Inventory and Cohort Selection

Before writing feature flags, build a table:

| Client/group | Current SDK and signing | Sensitive routes | Gateway path | Owner | Rollout strategy |
| --- | --- | --- | --- | --- | --- |
| Partner sandbox | New SDK, test secret | GET/read-only | Sandbox proxy | Integration team | First pilot |
| Reporting partner | Legacy Java SDK | Report GETs | Shared gateway | Partner owner | Wave 1 |
| Fulfillment service | Custom Python SDK | Order-create POST | Rewrites `/public` → `/internal` | Backend team | Wave 2 after E2E |
| Payment adapter | Signs sensitive POST, multi-region | Transactions | Multi-gateway | Payment/security | Final wave, narrow canary |

Cohort selection criteria:

- **Blast radius on failure:** read-only vs state-mutating transactions, and strength of idempotency?
- **Rollback capability:** can the client switch between two signing profiles via controlled configuration?
- **Network path:** direct integration vs multiple rewriting proxies/gateways?
- **Support responsiveness:** can the owner collaborate on testing, inspect logs, and patch the SDK?
- **Security readiness:** does the client have a CSPRNG nonce, synced clock, secret manager, and safe retry signer?
- **Traffic volume:** enough samples to measure success rate without causing a large pilot blast radius.

**Cohort assignment is an operational control**, not identity proof. Never trust Internet-supplied `X-Rollout-Wave: pilot` to qualify for relaxed policies. Server-managed registries/feature flags determine which contracts a client may use, and the verified client ID is attached only after MAC verification.

### 6.1. Which baselines must be recorded?

Measure pre-migration: attempts/s, authentication success/failure rates, breakdown by `mac_mismatch`/`timestamp_invalid`/`nonce_replay`/`key_unusable`, p95/p99 auth latency, key/nonce-store availability, `401`/`403`/`503`, business SLOs, and idempotency duplicate events. Segment baselines by route/bounded traffic groups and hourly/daily cycles rather than taking one global API average.

If the system does not yet distinguish authentication from authorization, fix telemetry semantics before rollout; you cannot blame a broken SDK signer when a validly signed request receives `403` for missing permissions.

## 7. Phase 1: Server-Ready First, Client Switchover Second

**The server must accept v2 for authorized clients before clients start signing v2.** Conversely, flipping clients to v2 before gateways/backends deploy the v2 verifier causes mass `401` errors.

Server-ready steps:

1. Publish the v2 contract, golden vectors, SDK guidance, and error schema.
2. Add strict parsers for version, key ID, timestamp, nonce, body digest, and signature; reject duplicate/malformed headers.
3. Register new key versions in the credential registry, bound to client/tenant, suite, and effective window.
4. Deploy the v2 verifier allowlisting **one protocol/key version per request**; restrict v1 to approved migration scope and deadlines.
5. Configure the shared atomic nonce store, sufficiently long TTL, clock policy, and fail-closed behavior on store errors.
6. Test Spring MVC/WebFlux with real security filters and proxy/gateway E2E.
7. Deploy backend canaries and check metrics, audits, and config revisions in each region.
8. Enable `v2-eligible` only for registered clients properly provisioned with v2 secrets.

**Never turn dual acceptance into silent fallback:**

```text
CORRECT:
  Strictly parse X-Hmac-Version and X-Key-Id
  -> check server policy/key binding
  -> select exactly one canonical contract + key version
  -> verify MAC once
  -> freshness + nonce claim
  -> authorization

WRONG:
  v2 MAC fails -> try v1 MAC
  v1 MAC fails -> try another old key
  still fails -> skip nonce check so legacy client passes
```

If legacy is a weaker or non-HMAC scheme, enforce a **time-bounded per-client/endpoint exception policy** with documented risk acceptance and sunset. Never leave a public legacy route open to all clients merely to ease migration.

## 8. Phase 2: Controlled Pilot

A pilot needs **positive controls** and an approved revert path, without lowering security:

1. Pick one or a few clients with responsive owners and low-side-effect routes.
2. Provision new secrets/key IDs via a secure channel; verify signer connectivity in sandbox.
3. Enable the v2 signing profile on the pilot client via versioned config; **never switch algorithms automatically from error responses**.
4. Send real canary traffic with fresh requests, fresh nonces, valid timestamps, and the golden contract.
5. Measure verified v2 successes, `401` reasons, latency, and business outcomes over a meaningful window.
6. Verify retries after timeouts, gateway rewrites, and body digests in the live environment.
7. Record gate decisions, owners, enable/disable timestamps, and resolved incidents.

If the pilot fails criteria, **pause expansion** and fix root causes. If v1 is still **server-permitted by policy**, the pilot client may roll its signing profile back to v1 via an approved change; never auto-retry v1 after every `401` like credential probing. If v1 was already banned due to compromise or cutoff, that rollback is **invalid**.

### 8.1. Example sample-sized gate

These thresholds are **illustrative**, not universal across all systems:

- At least 500 authenticated attempts in 30 minutes on the pilot route, or an SLO-appropriate sample size.
- HMAC failure ratio does not increase by more than 2 percentage points over comparable baseline across at least three consecutive windows.
- Zero `auth.success` with already-claimed nonces, zero duplicate side effects, zero revoked keys accepted.
- Key/nonce store errors and p95 verification latency stay within agreed operational bounds.
- Client, API, and security owners sign off on E2E results, especially for POST endpoints.

If a workload handles 10 requests/day, do not synthesize 500 fake production orders to hit the count. Instead, run soak tests or controlled synthetic traffic and evaluate impact according to client traffic patterns.

## 9. Phase 3: Expand in Waves, Not Randomly Per Request

Example progression:

| Wave | Scope | Additional checks |
| --- | --- | --- |
| Pilot | Sandbox + 1–2 small clients | Golden vectors, header/method/body |
| Wave 1 | Read-only clients, single region | Clock skew, GET/query/path |
| Wave 2 | Order-create POSTs, single gateway | Atomic nonce, retry/idempotency, body replay |
| Wave 3 | Diverse SDKs/languages | Unicode, Base64, URL encoding, `Content-Type` |
| Wave 4 | Multi-region, sensitive endpoints | Failover, revocation propagation, alerts and recovery |
| Full | All in-scope approved clients | Reject legacy after cutoff |

Keep **cohorts stable per registered client identity or deployment unit** rather than using `request_id`/`nonce` to pick rollout paths. Randomly flipping one client between signing profiles per request complicates retry debugging and risks mixing key versions. In most systems, switching profiles lives in **client deployment config**; the server verifies whichever contracts policy permits.

### 9.1. Recommended signing profile configuration

```yaml
integration:
  clientId: partner-fulfillment
  rollout:
    wave: wave-2
    signingProfile: hmac-req-v2
    configRevision: migration-2026-11-28.3
  hmac:
    keyId: fulfillment-2026b
    secretRef: secure-credential-store://partner/fulfillment/2026b
    canonicalContract: HMAC-REQ-V2
    macAlgorithm: HmacSHA256
  retry:
    regenerateTimestampNonceAndMac: true
    preserveBusinessIdempotencyKey: true
```

This config is **illustrative**, not default Spring properties or a real URL. `secretRef` holds no raw secret and must resolve from a secure credential store. Never allow clients to pick arbitrary algorithm strings or disable MAC/freshness via feature flags.

**Configurations must update atomically as a bundle:** `keyId`, secret reference, and canonical contract version belong to one profile. Updating only `X-Key-Id` while signing with the old secret causes `401` on every request. Use versioned atomic refreshes and run smoke tests on every release.

## 10. Java Signer: Generating an HMAC Request for Exactly One Profile

The snippet below implements **HMAC-REQ-V2** from Section 4. It builds only the signed headers from client-prepared inputs; the HTTP sender must transmit the **exact body bytes and raw request-target signed**. The secret here is a **managed test/credential input**, not a hardcoded string in source.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacV2ClientSigner {
    public record SigningProfile(String keyId, byte[] secret) {
        public SigningProfile {
            if (keyId == null || keyId.isBlank()
                    || secret == null || secret.length < 32) {
                throw new IllegalArgumentException("Invalid signing profile");
            }
            secret = secret.clone();
        }
        @Override
        public byte[] secret() { return secret.clone(); }
    }

    public record SignedHeaders(
            String version,
            String keyId,
            String idempotencyKey,
            String timestamp,
            String nonce,
            String bodySha256,
            String signature) {}

    private final Clock clock;
    private final SecureRandom random;

    public HmacV2ClientSigner(Clock clock, SecureRandom random) {
        this.clock = clock;
        this.random = random;
    }

    public SignedHeaders sign(
            SigningProfile profile,
            String method,
            String rawPathAndQuery,
            String contentType,
            String idempotencyKey,
            byte[] exactBodyBytes)
            throws GeneralSecurityException {

        if (!"POST".equals(method)
                || !"application/json".equals(contentType)
                || idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9._-]{1,128}")
                || rawPathAndQuery == null
                || !rawPathAndQuery.startsWith("/")) {
            throw new IllegalArgumentException(
                    "Unsupported method or HMAC contract");
        }

        byte[] nonceBytes = new byte[18];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);
        // V2 requires second-precision timestamp in UTC.
        String timestamp = clock.instant()
                .truncatedTo(java.time.temporal.ChronoUnit.SECONDS)
                .toString();
        String digestHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(exactBodyBytes));

        String canonical = String.join("\n",
                "HMAC-REQ-V2",
                method,
                rawPathAndQuery,
                "content-type:" + contentType,
                "idempotency-key:" + idempotencyKey,
                "x-content-sha256:" + digestHex,
                "x-key-id:" + profile.keyId(),
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp);

        Mac mac = Mac.getInstance("HmacSHA256");
        byte[] secretCopy = profile.secret();
        try {
            mac.init(new SecretKeySpec(secretCopy, "HmacSHA256"));
        } finally {
            java.util.Arrays.fill(secretCopy, (byte) 0);
        }
        byte[] macBytes = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

        return new SignedHeaders(
                "hmac-req-v2",
                profile.keyId(),
                idempotencyKey,
                timestamp,
                nonce,
                digestHex,
                Base64.getEncoder().encodeToString(macBytes));
    }
}
```

Returned fields map to `X-Hmac-Version`, `X-Key-Id`, `Idempotency-Key`, `X-Timestamp`, `X-Nonce`, `X-Content-SHA256`, and `X-Signature`. Also send `Content-Type: application/json`. Never mutate `exactBodyBytes` after signing or re-serialize JSON via another serializer. The client must send the exact `Idempotency-Key` protected by the MAC without letting an interceptor alter it between signing and transmission.

**Example scope:** fixed `POST` method and content type are intentionally constrained so the lesson stays focused on profile rollout. Production code must validate key ID/nonce/path/query syntax, enforce body size limits, handle HTTP client redirects, prevent duplicate headers, and support GET contracts. `SigningProfile` still retains a copy of the secret on the heap; zeroing `secretCopy` only shortens the lifetime of the **temporary copy**, without guaranteeing key material is scrubbed from the JVM/provider. Use a secret manager with bounded lifecycles; for HSM/non-exportable keys, invoke the corresponding crypto provider instead of requesting raw bytes.

### 10.1. Never reuse mutable `Mac` instances across requests

`javax.crypto.Mac` is stateful. Never store a single mutable `Mac` instance in a Spring singleton where concurrent clients/threads interleave `init/update/doFinal`. During multi-key rollouts, mixing secrets between requests A and B causes signature errors and violates key isolation. Creating a local `Mac` per calculation is the safe default; optimize only when benchmarks prove necessary while strictly preserving key isolation.

## 11. Retries, Nonces, and Idempotency Across SDK Upgrades

A frequent rollout bug is a new SDK generating nonce and signature **once**, then an HTTP retry interceptor replaying the exact same request after a timeout.

```text
First attempt:
  POST /orders
  X-Timestamp=T1, X-Nonce=N1, X-Signature=MAC1
  -> Server claims N1, creates order, response lost

Wrong retry:
  POST /orders
  X-Timestamp=T1, X-Nonce=N1, X-Signature=MAC1
  Idempotency-Key=order-operation-17
  -> 401 NONCE_REPLAY

Contract-compliant retry:
  POST /orders
  X-Timestamp=T2, X-Nonce=N2, X-Signature=MAC2
  Idempotency-Key=order-operation-17 (signed in example v2)
  -> Authentication passes; business layer returns prior result
```

**Nonces and idempotency keys serve distinct roles:**

- Nonces reject **replays of the same signed message** within the allowed window; they must be signed and atomically claimed.
- Idempotency keys identify **the same business intent** across attempts; the server must enforce them with appropriate unique constraints/ledgers. When a header governs business behavior, **sign it** (as in example v2) or protect it inside a verified trust boundary.
- `request_id`/`trace_id` provide correlation and replace neither.

Valid retries must generate a **fresh timestamp, nonce, and MAC**, yet you should never blindly retry every POST: know whether the initial request could have created side effects and whether the API guarantees idempotency. Without idempotency, clients must query status or reconcile rather than blindly re-issuing transactions.

### 11.1. Nonce scope when migrating between two key versions

When the same client uses v1 and v2 keys during overlap, nonce uniqueness must follow the **contract-defined scope**, typically `verifiedClientId + nonce`, rather than partitioning into `keyId + nonce` in a way that allows replaying a request across versions. The atomic nonce store must share a consistent namespace across instances/regions, with TTL covering the entire freshness window including clock skew.

If the nonce store errors or claim status is uncertain, the backend **fails closed**; the client must never switch to legacy or bypass MAC checks to boost success rates. For timestamp skew, fix clocks/formatting rather than widening the window indefinitely for old SDKs.

## 12. Gateways and Proxies: Comparing Contracts at the Real Verification Point

A client SDK may pass unit tests yet fail behind a gateway:

```text
Client signs:
  POST /public-api/orders?source=partner
  X-Key-Id: fulfillment-2026b

Gateway forwards:
  POST /integrations/orders?source=partner
  X-Key-Id: fulfillment-2026b

Backend builds canonical from /integrations/orders
  -> MAC_MISMATCH, even though shared secret is right
```

Two valid architectures depending on system design:

1. **Gateway verifies before rewriting** over the signed external request-target, then passes verified identity via a protected internal assertion/channel; the backend never trusts client-supplied identity headers.
2. **Backend verifies after rewriting** with an agreed canonical representation contract and a trusted way to obtain the external target if needed; never blindly trust Internet-supplied `X-Original-URI`/`X-Forwarded-*` headers.

For each cohort, test:

| Transform | Expected outcome |
| --- | --- |
| Header name casing changed on `X-Key-Id` | MAC unchanged when canonical field names are lowercase |
| `X-Key-Id` **value** changed after signing | `401` |
| Duplicate `X-Key-Id` merged | Rejected; never arbitrarily picks first/last |
| Rewrite of signed path/query | Rejected or verified at contract's trust boundary |
| Body decompressed / JSON re-serialized | Raw-byte digest differs; never skip body verification |
| HTTP/1.1 chunked → HTTP/2 DATA | Never sign transport framing; preserve content bytes |
| HTTP/1.1 `Connection: X-Signature` | Gateway should reject; backend missing signature fails closed |
| Added `traceparent`/`X-Request-Id` | Does not alter MAC if unsigned; never grants authority |
| Redirect to different origin | Never leak HMAC secrets/headers to untrusted origins |

When testing gateways, cover HTTP/1.1, HTTP/2, and HTTP/3 if supported, TLS termination, signed headers, and signed body bytes. Never "fix" mismatches by dropping method, URI, headers, or body from the signature.

## 13. Server Policy While Supporting Two Contracts

Example metadata:

```text
partner-reporting:
  allowedContracts: [HMAC-REQ-V1, HMAC-REQ-V2]  # grace only
  keys:
    reporting-2026a -> HMAC-REQ-V1, RETIRING, cutoff T
    reporting-2026b -> HMAC-REQ-V2, ACTIVE

partner-fulfillment:
  allowedContracts: [HMAC-REQ-V2]
  keys:
    fulfillment-2026b -> HMAC-REQ-V2, ACTIVE
```

This policy is **server-managed**, not client-selectable self-authorization. Key metadata can span versions/suites; each request must bind to **one** exact key version, key state, and contract. If a client is marked `v2-only`, a request claiming `HMAC-REQ-V1` must not revert to v1 merely because v1 code still exists.

```mermaid
flowchart TD
    R["HTTP request: version, key ID, signed bytes"] --> P["Strict parse / reject duplicates"]
    P --> L["Server allowlist + key registry\ncontract/key/status/effective time"]
    L --> D{"Contract/key allowed?"}
    D -- "No" --> X["401; no fallback"]
    D -- "Yes" --> C["Exact canonicalizer for contract"]
    C --> M{"MAC matches?"}
    M -- "No" --> X
    M -- "Yes" --> N["Timestamp + atomic nonce claim"]
    N --> A["Authenticated client/tenant from registry"]
    A --> Z["Endpoint + resource authorization"]
```

Never call `Mac.getInstance(request.getHeader("X-Algorithm"))` on arbitrary strings. If migration also changes algorithms, suites must come from an enum allowlist bound to key/policy metadata. If a key is revoked or a contract is past cutoff, even a mathematically valid MAC **must be rejected**.

### 13.1. Cutoff timestamps and in-flight requests

Enforce cutoffs using the **server clock** at verification time, not client-supplied `X-Timestamp` values that could extend v1's window. A request signed just before `T` arriving after `T` is typically rejected; if the business requires an in-flight grace period, govern it with explicit time-bounded rules and sign-off.

Policy propagation across gateways, pods, and regions must satisfy security consistency requirements. If one pod still accepts v1 after cutoff due to stale cache, migration is incomplete. Especially upon key compromise, cached state must never override active revocation.

## 14. Telemetry: Measure Verified Adoption, Never Trust Self-Asserted Headers

A useful rollout dashboard covers both **technical success** and **customer impact**:

| Category | Signal | Meaning |
| --- | --- | --- |
| Volume | `hmac_auth_attempts_total{outcome}` | One outcome per attempt |
| Authentication failures | `hmac_auth_failures_total{reason}` | Signature, timestamp, nonce, key, or contract failure |
| Verified adoption | Audit `auth.success` with `verified_contract_version` | How many clients/requests truly use v2? |
| Latency | `hmac_auth_verification_seconds`, p95/p99 | Did key lookup/nonce store/canonicalization slow down? |
| Infra health | `hmac_auth_dependency_errors_total{dependency}` | Nonce/key store failures |
| Authz | `hmac_authorization_denied_total` | Separate `403` from `401` |
| Business health | Order creation SLO, duplicate effects, error budget | Is rollout hurting business operations? |
| Deployment | `config_revision`/wave/cutoff marker | Which change preceded an error spike? |

**Beware pre-MAC identity fields:** `X-Key-Id`, `X-Hmac-Version`, and `X-Client-Id` are spoofable inputs. Only attribute "Client A migrated to v2" after **authentication success**. For failed attempts, emit internal reason codes and allowlisted `claimed_contract` in aggregate, without attributing failures to a verified client.

Never put raw key IDs, nonces, signatures, request IDs, trace IDs, URLs/queries, or thousands of partner client IDs into Prometheus labels. Use bounded `service`, `route template`, `environment`, `outcome`, `reason`, `contract_version`, and trusted-config `wave` labels. Investigate specific clients via access-controlled, retention-bounded audits with sanitized correlation IDs.

### 14.1. PromQL error ratio with minimum sample guard

Assuming an exporter emits `hmac_auth_attempts_total` and `migration_wave` carries only bounded values from **server config**:

```promql
(
  sum by (service, migration_wave) (
    rate(hmac_auth_attempts_total{
      environment="prod", outcome="failure"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, migration_wave) (
      rate(hmac_auth_attempts_total{environment="prod"}[5m])
    ), 0.001
  )
) > 0.05
and
sum by (service, migration_wave) (
  increase(hmac_auth_attempts_total{environment="prod"}[5m])
) > 200
```

This example alerts on a **failure ratio above 5% when more than ~200 attempts occur in 5 minutes**. Thresholds are illustrative only and must be tuned to baselines, traffic volume, business SLOs, and cohort tolerance. One failed request in a 1-request window yields 100%, which should not trigger a false outage alert.

If `migration_wave` is known only after MAC verification, do not assign failed attempts to a wave based on unverified key IDs. Monitor aggregate service failures or use trusted route/gateway cohort assignments, then inspect client configs in audits.

Missing metrics do not equal zero errors: alert on `up==0`, scrape targets down, or missing regional telemetry.

## 15. Go/No-Go Criteria and Actionable Alerts

A wave can advance when:

1. **Signer and verifier** pass golden vectors and contract tests.
2. **Authentication success** and p95/p99 latencies stay within baseline-relative thresholds.
3. Zero invalid MACs accepted, zero revoked keys verified, zero nonce replays succeeded.
4. Gateways, every region, and every SDK platform are tested on exact signed bytes.
5. No abnormal increase in duplicate side effects or business incidents.
6. Nonce/key stores are healthy, failures fail closed, and no unexplained `401`/`503`s appear.
7. Client, API, and security owners formally record the rollout decision.

**Pause or roll back the wave** on systematic authentication regressions, `NONCE_REPLAY` spikes after an SDK retry release, widespread canonical mismatches, unstable key registries/nonce stores, any bypass/replay acceptance signal, or clear business SLO degradation.

Never treat rising `403`s alone as proof of a broken HMAC signer: a validly signed client lacking `ORDER_CREATE` rightly receives `403`. Trace the authentication outcome before altering the signer.

## 16. Error Semantics and Client Migration Experience

| Scenario | Typical HTTP status | What should the client do? |
| --- | --- | --- |
| Bad MAC, unknown key ID, revoked key, disabled contract | `401 Unauthorized` | Check config and contract; **never try other secrets/algorithms** |
| Timestamp outside window | `401` | Sync clock, check format and latency; re-sign fresh request if policy permits |
| Reused nonce | `401` | Fix retry logic; never replay the exact request |
| Malformed/duplicate HMAC header | `401` per credential contract, or `400` from parser | Fix parser/signer; never skip validation |
| Valid HMAC but insufficient authority | `403 Forbidden` | Fix permissions; do not rotate secrets arbitrarily |
| Valid HMAC accessing another tenant | `403`/`404` per policy | Stay within client scope |
| Key registry/nonce store unavailable | `503` or appropriate server error | Retry with backoff per contract, preserving idempotency |
| Rate limited | `429 Too Many Requests` | Honor `Retry-After` if present, avoid retry storms |
| Body too large | `413 Content Too Large` | Respect size limits; never omit body digest |

`401` responses should include a `WWW-Authenticate` challenge matching the API's published scheme; a custom HMAC scheme must document its own challenge syntax. Never return `WWW-Authenticate: Bearer` on an HMAC-only API if Bearer is unsupported.

Public responses can unify unknown key ID, revoked key, and bad MAC under a single code like `INVALID_REQUEST_AUTHENTICATION` to curb key enumeration. Detailed reason codes belong in internal audits/metrics; never send expected MACs, key lists, or sensitive canonical bodies to clients.

### 16.1. `401` is not a command to "revert to v1"

A client failing v2 with `401` and automatically re-signing v1 with an old secret creates a **silent downgrade**. The actual cause might be modified body bytes, a proxy stripping headers, an expired nonce, or an unactivated key version; fallback hides the root cause and defeats cutoff. Investigate via request ID, deployment revision, and contract vectors, then adjust profiles strictly via approved operational config.

## 17. Safe Rollback and Kill Switches

A migration needs a **rollback path for the new feature**, never an **authentication bypass path**.

| Scenario | Acceptable rollback? | Never do |
| --- | --- | --- |
| Pilot v2 has canonical bug; v1 still permitted and uncompromised | Revert pilot client signing profile to v1 with approval | Auto-fallback on every `401` |
| v2 key revoked due to leak | Never reuse leaked v2 key; provision new key version | Re-enable revoked key to raise success rate |
| v1 already cut off by security policy | Do not default back to v1 | Set `allowLegacy=true` without security approval |
| Nonce store failure | Throttle ingress/`503`, restore dependency | Skip nonce checks or `onErrorReturn(true)` |
| Gateway rewrite breaks signed path | Fix route/canonical boundary, roll back gateway if safe | Remove URI from MAC |
| Client SDK retry bug | Pause rollout, patch retry/idempotency | Allow replaying the same nonce |

A **client-side kill switch** should mean "halt rolling out v2 profile to cohort clients," never "send unsigned requests." When HMAC is mandatory and no server-approved signing profile is available, halt sensitive business calls or fail loudly with a clear configuration error.

During emergency key rotation, rollbacks must respect revocations and incident response; never re-distribute a suspected compromised secret to old clients.

## 18. Coordination Runbook Across Provider, SDK, and Partners

| Milestone | Owner | Actions | Exit evidence |
| --- | --- | --- | --- |
| Inventory | API owner + partner success | Map clients, routes, SDKs, credentials, proxies | Signed-off owner list and baselines |
| Contract | Security + API | Specify v2 canonical bytes, headers, freshness, errors | Reviewed golden vectors |
| Server-ready | Platform/SRE | v2 verifier allowlisted, nonce/key stores, gateway configs | Negative/positive integration PASS |
| Provision | Credential admin | Issue new keys/secrets via secure channel | Provisioning audit, keys `ACTIVE` |
| Pilot | Client/SDK owner | Enable v2 for canary clients | Verified adoption and stable SLOs |
| Waves | Migration lead | Expand cohorts, monitor, pause as needed | Per-wave go/no-go sign-off |
| Full adoption | Partner owners | Transition remaining clients | Zero verified legacy usage over adequate window |
| Cutoff | Security owner | Disable legacy per server clock across all regions | Valid legacy MAC rejected |
| Cleanup | Credential admin/platform | Revoke old keys, delete legacy code paths per policy | Audits, E2E tests, inventory closed |

Milestones require **UTC timestamps, change records, and approvers**. A deadline like "T+7 days" is meaningful only when specifying what `T` anchors to, which regions apply, and when server enforcement triggers.

### 18.1. Wave incident response procedure

1. Confirm telemetry completeness and scope the issue: cohort, route, region, deployment.
2. Inspect verified outcomes and reason codes (`MAC_MISMATCH`/`KEY_UNUSABLE`/`TIMESTAMP_INVALID`/`NONCE_REPLAY`).
3. Verify key ID/secret version in **secure config**, without pasting secrets into tickets.
4. Use golden vectors and test requests with fresh timestamps/nonces to pinpoint byte divergence between signer and verifier.
5. Inspect gateway raw/external paths, header normalization, and body encoding before touching policy.
6. If business risk exists, pause the cohort/route cleanly while staying fail closed.
7. Apply a **security-policy-compliant** hotfix or rollback, then verify both positive and tampering-negative tests.
8. Resume gradually, reconcile business side effects, and document timelines/postmortems.

## 19. Testing Migration from Unit to Gateway E2E

| # | Test | Expected outcome |
| --- | --- | --- |
| 1 | v2 SDK and v2 provider against independent golden bytes/MAC | Output matches expected vector |
| 2 | Pilot client signs v2, `ACTIVE` key, fresh nonce | Authenticates successfully with right client/tenant |
| 3 | Legacy client permitted during grace window | Succeeds under v1 contract, no fallback |
| 4 | v2-only client sends v1 even while old key stays stored | `401` |
| 5 | v2 client sends MAC computed with v1 secret | `401`, never tries other keys |
| 6 | Modify `X-Key-Id` after signing | `401` |
| 7 | Missing/duplicate/malformed HMAC headers | Rejected, never picks first/last arbitrarily |
| 8 | Modify method or raw URI/query after signing | `401` |
| 9 | Modify `Content-Type` or body byte after signing | `401` |
| 10 | Header name casing changes, value unchanged | Canonical equivalent per contract |
| 11 | Timestamp too old/too far in future | `401` |
| 12 | Sequential nonce replay | Second attempt `401`, zero side effects |
| 13 | Concurrent nonce replay across multiple instances | At most one atomic claim succeeds |
| 14 | Re-signed retry with same idempotency key | No duplicate business execution |
| 15 | v1 key revoked at cutoff | Even valid v1 MAC returns `401` |
| 16 | Key registry/nonce store unavailable | Fails closed with appropriate server error |
| 17 | Valid v2 HMAC lacking `ORDER_CREATE` | `403`, order not created |
| 18 | Valid v2 HMAC accessing another tenant | `403`/`404` |
| 19 | Gateway rewrites path/signed headers | Preserves trust boundary or rejects |
| 20 | HTTP/1.1 ↔ HTTP/2/3 if supported | Framing never alters signed semantics |
| 21 | Cohort flag/profile update mid-retry | Never mixes key ID, secret, and contract |
| 22 | Rollback while legacy still allowed | Controlled behavior, no automatic fallback |
| 23 | Legacy disabled after cutoff across all regions | Valid v1 MAC actively blocked |
| 24 | Missing telemetry/scrape failure | Alerts on data gap rather than falsely reporting "healthy" |

**A negative test asserting only `401` is insufficient:** all requests might be failing due to a skewed test `Clock` or reused nonce. Pair with a **positive control** using the right contract/key, fresh timestamp, and independent nonce. Also assert security principal, controller side effects, and audit reason codes.

### 19.1. Signer unit test with fixed Clock

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class HmacV2ClientSignerTest {
    private final Clock fixedClock = Clock.fixed(
            Instant.parse("2026-11-28T03:15:00Z"), ZoneOffset.UTC);

    @Test
    void producesV2HeadersWithNewNonceForEachAttempt()
            throws Exception {
        var profile = new HmacV2ClientSigner.SigningProfile(
                "fulfillment-2026b",
                "test-secret-has-at-least-thirty-two-byte-entropy-placeholder"
                    .getBytes(StandardCharsets.UTF_8));
        var signer = new HmacV2ClientSigner(
                fixedClock, new SecureRandom());
        byte[] body = "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);

        var first = signer.sign(
                profile, "POST", "/integrations/orders",
                "application/json", "order-operation-17", body);
        var second = signer.sign(
                profile, "POST", "/integrations/orders",
                "application/json", "order-operation-17", body);

        assertEquals("hmac-req-v2", first.version());
        assertEquals("fulfillment-2026b", first.keyId());
        assertEquals("order-operation-17", first.idempotencyKey());
        assertEquals("2026-11-28T03:15:00Z", first.timestamp());
        assertEquals(44, first.signature().length()); // Base64 of 32-byte MAC
        assertNotEquals(first.nonce(), second.nonce());
        assertNotEquals(first.signature(), second.signature());
    }
}
```

This tests **signer shape and nonce randomness**, not a MAC golden vector. It uses a synthetic test secret from a fixture and contains **no** production secrets; in real suites, prefer randomized test byte arrays and independent vectors over demo strings. The collision probability of two 18-byte random nonces is negligible here, though strictly deterministic tests can inject a test-double `SecureRandom` with a fixed byte sequence.

### 19.2. MockMvc for a dual-accepting provider

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class PhasedMigrationMvcTest {
    @Autowired MockMvc mockMvc;

    @Test
    void v2OnlyClientCannotDowngradeAfterPolicyChange()
            throws Exception {
        // Fixture: fixed Clock, fresh nonce store; registry still holds
        // legacy key for testing, but client policy is V2_ONLY.
        // oldSigner generates a genuinely valid v1 MAC per v1 contract.
        SignedRequest old = oldSigner.validPost(
                "/integrations/orders", "nonce-legacy-001");

        mockMvc.perform(post("/integrations/orders")
                .headers(old.headers())
                .content(old.body()))
            .andExpect(status().isUnauthorized());

        // Assert: HMAC V1 verifier did not allow fallback;
        // business service created no order.
    }
}
```

`SignedRequest`/`oldSigner` are **application-defined test helpers**, not Spring APIs. The test must produce a **genuinely valid** v1 MAC with the fixture key to prove `401` comes from **policy cutoff**, not malformed input. Add a positive v2 control in the same security chain with appropriate `ORDER_CREATE` authority.

### 19.3. WebTestClient and proxy testing

In WebFlux, run `WebTestClient` against the real `SecurityWebFilterChain`, testing v1/v2 per policy and sending the exact body bytes hashed by the signer. `ReactiveAuthenticationManager` must await HMAC verification, timestamp checks, and reactive nonce claiming before executing the controller—never calling `block()` or manual `subscribe()` on the event loop.

Through gateways, send real signed v1/v2 requests to verify rewrites, signed headers, and HTTP protocol translation. If the gateway verifies HMAC and forwards an identity assertion, the backend must verify the internal trust boundary and reject external client-supplied `X-Verified-Client` headers. Test stale configuration on one region as well as pod failovers/restarts.

## 20. Closing Migration: Never Look Only at "100% Clients Upgraded"

To close migration, prove:

- Every in-scope client is confirmed **signing with the target profile**, not merely running a new SDK binary.
- Gateways and backends at all ingresses share the same cutoff policy and key registry state.
- Legacy contracts/keys are forbidden after the effective cutoff time, even if raw secrets remain archived per retention rules.
- **Valid legacy signed requests** are actively rejected; **valid v2 signed requests** continue succeeding.
- Replay checks and nonce history are never reset across key-version transitions.
- No fallback paths to old credentials, direct-to-backend gateway bypasses, or `skipAuthentication` flags remain.
- Authorization/tenant checks remain accurate and business idempotency is preserved.
- Metrics, incident runbooks, test vectors, SDK docs, and key cleanup are updated.

Never declare "legacy is off" simply because zero v1 requests appeared over seven days: traffic may simply be quiet or one region may lack telemetry. **Actively testing with a valid v1 MAC after cutoff** is what proves the enforcement gate actually works.

## 21. Practice Exercise: 4-Wave Rollout for a Java/Spring System

Suppose the API has:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.
- `partner-reporting` in `tenant-a` (read-only); `partner-fulfillment` in `tenant-b` (read and create).
- Java clients supporting `HMAC-REQ-V1` and `HMAC-REQ-V2` under temporary server policy; keys A/B managed independently.
- A gateway that may rewrite `/public-api` to `/integrations`; backends running Spring MVC or Spring WebFlux depending on service.

Execute:

1. Build a **migration inventory** and baseline: client owners, traffic, SDKs, routes, gateways, key versions, and freshness failures.
2. Write the byte-level **HMAC-REQ-V2 contract**, producing independent golden vectors covering method/URI/query/signed headers/body digest.
3. Implement the Java signer with immutable `SigningProfile`, injected `Clock` and `SecureRandom`, and a fresh nonce per attempt.
4. Prepare the server verifier allowlisting v1/v2 per key/client policy with no fallback on MAC mismatch.
5. Run integration tests with v1/v2 keys, valid timestamps, atomic nonces, and `401`/`403`/`503` error semantics.
6. Run a **pilot** on read-only routes; verify HMAC success, authz denial, and gateway behavior.
7. Open **Wave 2** to idempotent POSTs; test timeouts and retries re-signing fresh nonces while keeping business idempotency keys.
8. Open **Wave 3** to other SDKs/languages; fuzz percent-encoding, query ordering, Unicode, and duplicate headers.
9. Open **Wave 4** to multi-region/critical clients; test cache propagation, revocation, and failover.
10. Build dashboards by verified contract, failure reason, and health; set sample-appropriate go/no-go thresholds.
11. Drill pre-cutoff rollback where policy permits; never re-enable legacy after revocation or expiration.
12. Enforce **v1 cutoff** by server clock, verify valid v1 MACs are rejected at every ingress, and finish cleanup and change records.

### Self-check questions

**1. Why be server-ready before switching client signers?** Because if backends/gateways lack the new contract/keys, valid client requests will be rejected; server-readiness also lets you test policy and failure modes before live traffic.

**2. Does upgrading an SDK version prove the client uses HMAC v2?** No. The SDK may still run the legacy profile; you must observe **successful authentication under the verified contract and key**.

**3. If a v2 MAC fails, should the client immediately retry v1?** No. That is a silent downgrade; diagnose canonical bytes/keys/config and switch profiles only via controlled config if policy still permits.

**4. When may two contracts be accepted concurrently?** Only during an approved migration window, scoped by allowlist/client/key with a finite cutoff; each request still traverses only one verification path.

**5. Why is rolling out by stable client/cohort better than random per-request sampling?** It prevents mixing keys/contracts across retries, isolates blast radius, and enables accurate per-client adoption tracking.

**6. Why must `X-Nonce` and `X-Timestamp` be signed?** Otherwise they can be modified independently of the MAC, undermining freshness and anti-replay protection.

**7. Does an HTTP `403` spike after rollout prove the signer is broken?** No. A validly signed client may lack permissions or access the wrong tenant; that is authorization and must be tracked separately from `401`.

**8. If a gateway URI rewrite breaks MACs, should URI be removed from the canonical request?** No. Fix the verification point or the canonicalization contract across the trust boundary.

**9. When the nonce store is unavailable, can requests pass temporarily?** No. Fail closed; requests lacking complete verification must not execute business logic.

**10. When can v1 be declared retired?** When server policy enforces cutoff across all ingresses, tests sending valid v1 MACs are rejected, v2 operates cleanly, and zero bypasses or fallbacks remain.

## 22. Key Takeaways

**Phased client rollout is a measured, risk-controlled transition, not simply flipping a percentage slider from 5% to 100%.** Prepare verifiers and golden contracts first, pick stable pilot/client cohorts, advance wave by wave using verified HMAC outcomes, latency, replay health, and business SLOs, then cut off legacy under explicit policy.

Every request must still sign and verify **exact canonical method/URI/signed headers/body**, valid key IDs, and anti-replay timestamps/nonces; never conflate secret rotation with protocol versioning. When rollout errors occur, **pause, investigate, and roll back only within policy**, rather than trying every secret/algorithm or disabling checks to protect SLAs. Close the migration only when **target clients succeed cleanly and legacy paths are actively proven rejected**, while authorization, tenant isolation, and idempotency remain intact.
