# Penetration Testing for HMAC Request Authentication: Testing Along Trust Boundaries

## 1. Why Does an HMAC-Authenticated API Need Penetration Testing?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs an HTTP request using **HMAC with a shared secret**. Both parties must agree on a **canonical request** consisting of the method, URI/query, headers, and/or body per the signing contract. The server verifies the signature, checks timestamp/nonce against replay, manages key rotation, accounts for proxy/gateway effects, and passes the authenticated identity to the **authorization** layer.

Unit tests can prove `Mac.doFinal(...)` computes the right signature. Integration tests can prove a valid request returns 200/201. However, those two test levels **are not enough** to answer critical system security questions:

- What happens if a client sends two key ID headers or two timestamps?
- Do the gateway and backend interpret the URI/query/headers/body identically?
- Does the server accept the same signed request twice inside the freshness window?
- Can two instances both accept the same nonce in a race?
- Is a revoked key still accepted via a stale cache or an un-updated gateway?
- Can a service with a valid HMAC signature read another tenant's data?
- Does the Spring Security filter skip an unexpected route or HTTP method?
- Do responses or logs expose secrets, expected signatures, key existence, or tenant permissions?

**Penetration testing** here means **authorized** security testing from an adversarial perspective using controlled data, accounts, secrets, and scope. The goal is to find paths that bypass authentication or authorization, enable replay, break canonicalization, exploit gateway–backend discrepancies, or trigger fail-open behavior during dependency failures.

This is the **"Penetration test"** lesson in the **Security testing** chapter. After this lesson, learners will be able to:

1. Establish scope and safety rules for an HMAC API pentest engagement.
2. Build a threat model marking trust boundaries and testable hypotheses.
3. Construct valid/invalid request suites with test keys and controlled mutations.
4. Test signature parsing, canonicalization, anti-replay, key lifecycle, proxies, and authorization along a risk matrix.
5. Integrate tests into Spring MVC/WebFlux, test environments, and CI without equating passing tests with absolute security.
6. Collect reproducible vulnerability evidence without leaking secrets or sensitive data.

> **Deployment scope:** Test only against environments/assets explicitly authorized by the owner under *rules of engagement*. Examples use test secrets and mock endpoints and contain no techniques for breaking into unauthorized systems. HMAC request authentication **is not identical** to OAuth Bearer, Basic authentication, or HTTP Message Signatures; always treat the API's actual contract as the source of truth.

## 2. Differences Between Pentesting, Functional Testing, and Contract Testing

| Test type | Core question | Example for HMAC |
| --- | --- | --- |
| Unit / known-answer test | Does the algorithm yield right output for fixed input? | HMAC-SHA256 test vectors, fixed canonical bytes |
| Contract test | Do client/server/gateway agree on the signing protocol? | Aligned URI, signed headers, body digest, and version |
| Integration test | Does the component chain work when configured properly? | HMAC filter → SecurityContext → AuthorizationFilter |
| Load/performance test | Does the system handle load within bounds? | Verification latency, key lookup, nonce store |
| **Penetration test** | Is there an unintended path bypassing or weakening a security invariant? | Duplicate headers, replay races, stale revocations, tenant bypasses |
| Audit/security review | Do evidence and config satisfy policy? | Key rotation approvals, log redaction, fail-closed |

Pentesting **does not replace** foundational tests. A request rejected after timestamp expiration proves neither MAC verification nor replay protection; a request returning 401 from the gateway does not prove backend HMAC verification is sound.

Each pentest case should define:

1. **Precondition:** Baseline request, key state, clock, nonce store, route, and permitted identity.
2. **Mutation or fault condition:** Alter one property under test per case whenever possible.
3. **Expected security invariant:** Which invariant must hold?
4. **Oracle/evidence:** Beyond HTTP status, check internal events/reasons and business side effects.
5. **Impact:** If the server wrongly accepts, who with what capabilities benefits?

Never conclude "zero vulnerabilities exist" simply because the test suite finished. A more accurate conclusion is **no violations detected within the tested scope, version, and conditions**.

## 3. Rules of Engagement and Safe Lab Design

### 3.1. Locking Down Scope Before Testing

A penetration test plan must specify:

| Item | Example authorized scope |
| --- | --- |
| Assets | `api.staging.example.test`, staging gateway, and test backend |
| Endpoints | `POST /internal/orders`, `GET /internal/orders/{id}` |
| Identities | `client-alpha` and `client-beta`, dedicated test permissions/tenants |
| Secrets | Test-only HMAC keys, never copied production keys |
| Constraints | Time window, rate limits, and max concurrency |
| Data | Synthetic orders, synthetic tenants, responses stripped of sensitive data |
| Dependencies | Nonce store, key registry, test proxy safely resettable |
| Out of scope | No modifying production secrets, no disrupting live services, no accessing customer data |
| Incident contact | Point of contact, stop conditions, recovery steps, and audit trail |

Tests sending many concurrent requests, slowing down the secret store, or injecting faults **must run only in isolated environments** with explicit limits. Never rely on brute-force key guessing, request flooding, or production availability disruption as default test techniques.

### 3.2. Building Reproducible Fixtures

The lab should provide:

- A **fixed HMAC contract version**, including signed fields and canonicalization bytes.
- Two verified clients: A in tenant A, B in tenant B, with distinct authorities.
- Key A1 ACTIVE, A2 STAGED or ACTIVE per case, key A0 REVOKED.
- Injected `Clock` to control freshness and rotation windows.
- Shared nonce store connected across two backend test instances.
- An ingress/proxy with toggleable rewrite profiles for comparison.
- Test event sink recording only reason codes / opaque identities, never raw keys, nonces, or sensitive bodies.
- Synthetic business data capable of checking pre/post-test side effects.

Keep a **validly signed baseline request** and verify it succeeds before each mutation batch. When the baseline fails, rejections on mutated cases prove nothing about the control under test.

### 3.3. Preventing Pentest Artifacts from Becoming a Leak Source

Never put real shared secrets, raw `Authorization`, production full canonical requests, PII-bearing request bodies, or still-valid signatures into issue trackers, screenshots, or CI artifacts. Use synthetic test vectors, redacted internal error codes, and trusted correlation IDs for evidence. For sensitive artifacts, record fingerprints or opaque references produced by a dedicated audit mechanism.

## 4. Threat Model and Trust Boundaries

```mermaid
flowchart TD
    A["Client SDK: holds shared secret"] --> B["TLS / Public API Gateway"]
    B --> C["Ingress / Reverse Proxy"]
    C --> D["Spring Security HMAC Filter/WebFilter"]
    D --> E["Key registry / Secret store"]
    D --> F["Shared nonce store"]
    D --> G["SecurityContext / Reactor Context"]
    G --> H["Authorization: route + tenant + resource"]
    H --> I["Business service / database"]
    B --> J["Edge telemetry"]
    D --> K["Authn event / metrics"]
    H --> L["Authz/audit event"]
```

**Trust boundaries** to test:

1. **Internet → Gateway:** Clients freely choose method, raw path/query, header occurrences, and body. HTTP parsers and gateways must never trust client-supplied identity headers from the Internet.
2. **Gateway → Backend:** After rewriting, does the backend verify the **exact canonical representation** signed by the client? Are any headers authenticated by the gateway beforehand?
3. **Backend → Key registry:** An unverified key ID is only a selector. The registry must return metadata/secret matching the right scope, state, and policy revision.
4. **Backend → Nonce store:** Nonce uniqueness checks must be atomic across all verifier instances eligible to accept the same client.
5. **Authentication → Authorization:** A valid HMAC identity does not imply read/write access to all resources; roles must originate server-side.
6. **Security → Telemetry:** What flows into logs/traces/metrics, and who is permitted to view them?

### 4.1. Attackers in an HMAC Model Have Varying Capabilities

| Model | What the assumed attacker can do | Invariant to preserve |
| --- | --- | --- |
| Anonymous caller | Craft arbitrary requests/headers/key IDs without knowing the secret | No Authentication without a valid signature |
| Caller with an observed valid request | Replay **the exact signed request** | Timestamp/nonce prevents reuse |
| Low-privilege valid client | Knows their own secret, signs new requests | Cannot bypass route/tenant/resource authorization |
| Client holding an old revoked key | Computes valid MAC with old secret | Lifecycle policy rejects revoked keys |
| Misaligned gateway/backend config | Modifies/normalizes URI/headers/body inconsistently | No parser differential or dropping of security-sensitive fields |
| Dependency outage | Key/nonce store timeouts, stale cache, failover | Never fails open |

Preconditions must be documented in reports. **A valid HMAC signature from a low-privilege client is not identity spoofing**, yet it can expose an **authorization vulnerability** if the system allows operations on another client's resources.

## 5. Testing Signatures and Parsers: Reject Ambiguous Inputs First

### 5.1. Signature Properties to Verify

Under an illustrative HMAC-SHA256 lowercase-hex signature contract:

| Input | Expected |
| --- | --- |
| 64 `[0-9a-f]` characters matching MAC | Proceed to freshness/nonce |
| 63/65 characters | Reject |
| Non-hex characters | Reject |
| Missing signature header | Reject |
| Two distinct signature headers | Reject per single-valued field policy |
| Uppercase/lowercase outside contract | Reject or normalize strictly per **published** rule |
| Leading/trailing whitespace | Reject if contract forbids trimming |
| Body altered by one byte keeping old signature | Reject |
| Key ID changed keeping old signature | Reject |

Never truncate MACs to "support older clients" if the protocol specifies 32 bytes. **MAC truncation**, if ever supported, must be an explicit, bounded protocol version with dedicated security analysis—not arbitrary parser behavior.

In Java code:

```java
import java.security.MessageDigest;
import java.util.HexFormat;

static boolean matchesHmacSha256Hex(
    String signatureHex, byte[] expectedMac
) {
    if (signatureHex == null ||
        !signatureHex.matches("[0-9a-f]{64}") ||
        expectedMac == null || expectedMac.length != 32) {
        return false;
    }

    byte[] supplied = HexFormat.of().parseHex(signatureHex);
    return MessageDigest.isEqual(expectedMac, supplied);
}
```

This is an illustrative helper, not a complete verifier. Expected MAC must be computed from trusted key and canonical bytes; `MessageDigest.isEqual` avoids early-exit byte-by-byte loops, though it does not make the whole pipeline constant-time. Never put `expectedMac` or `signatureHex` into error logs.

### 5.2. Testing Malformed Header Handling

Security headers such as `X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, `X-Hmac-Signature`, or `X-Hmac-Version` need a **single-value contract**. Test all of:

- Two occurrences with identical values and with differing values.
- One field containing a comma when the protocol does not define lists.
- Empty, very long, control-character, or malformed key IDs/nonces in the lab.
- Header-name casing differences across HTTP/1.1 and HTTP/2.
- Unsigned headers affecting identity, authority, or tenant.

If the edge merges two headers into one while the backend picks the first or last element, a **parser differential** exists. The safe policy is generally **rejecting ambiguous security headers both at the edge and at the verifier**, never silently picking one value.

### 5.3. Oracles Must Be Independent of the Verifier Under Test

Do not use `serverSigner.sign(request)` to generate expectations and `serverVerifier.verify(request)` sharing the same canonicalizer as sufficient proof. Maintain **known-answer vectors** with independently computed/verified key bytes, expected canonical bytes, and expected MACs.

In security pentesting, every mutation must start from a baseline known to have a valid signature; otherwise the system rejects everything due to bad fixtures and yields "false greens."

## 6. Canonicalization: Where Client, Gateway, and Backend Diverge

### 6.1. Byte-Level Mutation Matrix

| Altered field | Isolated test case | Invariant to preserve |
| --- | --- | --- |
| Method | `POST` → `PUT`, keep old MAC | Method is signed, so must reject |
| Raw path | `/internal/orders` → `/internal/orders/` | Never equate distinct bytes if contract signs raw target |
| Query order | `?a=1&b=2` ↔ `?b=2&a=1` | Accept/reject per published query canonicalization version |
| Percent-encoding | `%2F`, `%2f`, `/` | No client/backend interpretation mismatch |
| Query duplicates | `?scope=read&scope=write` | Never drop a value during canonicalization |
| Whitespace | Space/tab around signed header values | No trimming/collapsing outside contract |
| Header case | `X-Hmac-Nonce` ↔ `x-hmac-nonce` | Field names normalized per exact rule |
| Content-Type | `application/json` ↔ `application/json; charset=UTF-8` | If signed value changes, verify per contract |
| JSON body | Reorder fields or add spaces | If signing raw-body digest, old MAC must fail |
| Unicode | UTF-8, NFC/NFD per fixture | Never normalize payload outside contract |
| Empty body | 0 bytes, not literal text `"null"` | Empty digest must be explicitly specified |
| Body encoding | Compressed vs decompressed bytes | Which representation is signed must align |

There is no single "natural" canonicalization for HTTP. HTTP intermediaries can legitimately reformat transport details while preserving application meaning; the signing contract must define the **logical/byte representation** signed and the exact verification point.

### 6.2. Gateway Rewrite Scenarios

Suppose the client signs:

```http
POST /public/orders?tenant=t1 HTTP/1.1
Content-Type: application/json
X-Hmac-Key-Id: test-key-01
X-Hmac-Timestamp: 2026-11-28T08:00:00Z
X-Hmac-Nonce: nonce-lab-001
X-Hmac-Signature: <test-signature>

{"orderId":"LAB-1"}
```

The gateway routes internally to `/internal/orders?tenant=t1`. If the backend reads `request.getRequestURI()` post-rewrite while the client signed the **external path**, the signature fails. That is a compatibility/availability bug rather than a bypass by itself; the pentest must check whether any fallback branch **skips signing the path** to "fix" the error.

Two valid architectural approaches exist when implemented carefully:

1. Verify HMAC at the edge **before** rewriting; the backend receives only an identity assertion over an authenticated gateway → backend channel.
2. Backend verifies against a **trusted external target** forwarded in a controlled manner after the gateway strips client-spoofed headers and sets metadata; the signed target must still remain bound to the real request.

Never trust raw `X-Original-URI` or `X-Forwarded-*` from the Internet as a canonical source if the gateway has not stripped/overwritten them; never assume the trust boundary is secure just because proxy tests pass.

### 6.3. How Does HTTP Request Desynchronization Relate?

When hops disagree on message lengths or boundaries, the gateway may inspect one message while the backend processes another. That is a **HTTP parsing / request desynchronization** risk directly threatening protection of signed bytes.

In authorized pentests, check parsing discrepancies **only inside isolated labs** using bounded parser test suites; never send desynchronization or flooding payloads across shared/prod infrastructure. Verify that:

- Edge and backend agree on HTTP request boundaries.
- No case allows the gateway to verify request A while the backend executes request B.
- Ambiguous framing / duplicate security fields are rejected at the appropriate boundary.
- The raw signed body verified by the backend is the exact body consumed by the controller.

Operations must apply vendor patches and harden HTTP server/proxy configurations; HMAC does not substitute for safe HTTP parsing.

## 7. Replay and Nonce: Valid Signatures Must Still Be Non-Reusable

### 7.1. Basic Sequential Test

A meaningful test:

1. Using `Clock.fixed(...)` and an ACTIVE test key, generate a signed request with an in-window timestamp and unused nonce N.
2. Send it the first time; verify authn PASSES and business side effects match expectations.
3. Send the **exact same signed request** a second time before the timestamp expires.
4. Verify the second attempt is rejected as **`NONCE_REPLAY`**, not wrong key, bad MAC, or expired timestamp.
5. Verify the controller/service creates no additional side effects.

A test simply observing 401 twice proves nothing about replay protection; the baseline MAC may have been wrong. Observe **first accepted, second blocked** with the right internal reason code.

### 7.2. Single-JVM and Multi-Instance Concurrency Testing

Anti-replay requires an **atomic reserve-if-absent-with-expiry** operation, such as Redis `SET key value NX PX ttl` within a defined consistency domain. "Check-then-insert" across two calls has a race bug.

```mermaid
sequenceDiagram
    participant C as Test harness
    participant A as Backend A
    participant B as Backend B
    participant N as Shared nonce store
    C->>A: Signed request, nonce N
    C->>B: Same signed request, nonce N
    A->>N: Atomic reserve N
    B->>N: Atomic reserve N
    N-->>A: CREATED
    N-->>B: ALREADY_EXISTS
    A-->>C: One request passes authentication
    B-->>C: One request rejected as replay
```

Test **at least two backend processes/instances** pointing at a shared store. Testing two objects sharing one in-memory map fails to exercise multi-instance risk.

Mandatory scenarios:

| Scenario | Expected |
| --- | --- |
| Two requests with same nonce arrive concurrently | At most one reservation succeeds |
| Client A and B use same nonce | Independent if scoped by verified client |
| Client A uses key v1/v2 during overlap with same nonce | Blocked if nonce is scoped per client rather than key version |
| Nonce store times out | Fail closed, create no Authentication |
| Premature cache/store eviction | Must not let still-fresh request replay successfully |
| Store failover or cross-region | Practical guarantee must match published consistency policy |
| Client disconnects after reserve | Never auto-delete nonce allowing subsequent copies |

### 7.3. Timestamp Window, TTL, and Clock Skew

Suppose the verifier allows `signedAt` within:

\[
\text{serverNow}-5m \leq \text{signedAt} \leq \text{serverNow}+2m
\]

Test both **exact edges** and **1 ms past each edge**. Nonce records must outlive the entire interval in which a request remains fresh. One policy formula:

```text
expiresAt = signedAt + maxPast + safetyMargin
ttl = expiresAt - trustedServerNow
```

When receiving `signedAt` at the future edge, retention duration approaches `maxFuture + maxPast + safetyMargin`, not merely `maxPast` from reservation time. Never use `Thread.sleep(300000)` in CI; use a fake clock in unit tests and dedicated TTL tests against the store.

### 7.4. Never Reserve Nonce Before Validating Signature

If a **bad-MAC** request reserves nonce N upfront, an external attacker who can guess/observe nonces can pre-consume nonces meant for legitimate clients, causing denial of service. Test:

1. Send a bad-MAC request carrying nonce N.
2. Send a **valid-MAC** request with the same nonce N, properly signed.
3. The valid request must be accepted if N was not previously used by another valid request.

Performance ordering can check **format** and timestamp bounds early, yet **nonce uniqueness consumption** must ensure unauthenticated requests cannot occupy real clients' nonces.

### 7.5. Replay Protection Differs from Idempotency

A valid client may send **two fresh requests**, distinct nonces and signatures, for the same transfer command. The replay guard treats both as fresh. To avoid duplicate side effects, mutating APIs need a signed or securely bound **business idempotency key** handled at the business/transaction layer.

Never "fix retries" by deleting nonces after 400/403/500 errors or allowing gateways to replay identical signed requests. Business outcomes do not undo the fact that the authentication credential was used.

## 8. Key Lookup, Key Rotation, and Secret Lifecycle

### 8.1. Hypotheses to Test

| Attack/misconfiguration hypothesis | Test case | Expected |
| --- | --- | --- |
| Unknown key ID falls back to anonymous yet still reaches API | Unknown key ID + fake signature | No Authentication created |
| Key ID case normalization points to wrong secret | Two IDs differing only in casing | Strictly honors registry contract |
| Newly revoked key remains ACTIVE in local cache | Revoke in control plane, probe all verifier nodes | Rejected within revocation freshness guarantee |
| STAGED key accepted before effective time | Valid MAC with new test key | Rejected |
| RETIRING key accepted after `acceptUntil` | Clock past deadline | Rejected despite valid MAC |
| Backend times out key registry and uses default secret | Lab fault injection | Fail closed |
| Tenant A key used as tenant B | Key A signs tenant B request | Rejected per identity/scope/authorization policy |
| Key rotation resets nonce store | Replay client nonce during overlap | Rejected if still fresh |
| Tries all shared secrets to find a matching MAC | Send unknown key ID | Never brute-force all keys instead of contract selector |

### 8.2. Do Not Confuse Key Status with Permissions

A revoked or expired key is not an acceptable credential: that is an **authentication** failure, typically mapped to **401** under HMAC contracts. By contrast, a client with an ACTIVE key and valid signature lacking `PAYMENT_CREATE` must receive **403 Forbidden** from authorization. Pentests must check **both**, never reporting "HMAC bypass" for what is actually an authorization bug.

### 8.3. Timing and Key Enumeration

Latency and message differences across **unknown key**, **revoked key**, and **bad signature** can leak key existence/status. Tests can measure latency distributions in the lab at low load with enough repetitions to average out network noise. Never claim a timing leak from a handful of isolated timings.

Design safeguards:

- Authentication failure responses use consistent safe messages, never revealing "this key exists but is revoked."
- Restrict key ID format, rate-limit lookups, and govern negative/positive caches by policy.
- Avoid early-exit byte-by-byte MAC comparisons and never log expected signatures.
- Avoid arbitrary fixed sleeps to "hide" timing: they worsen DoS and do not erase all latency differences.
- Record detailed reasons **in access-controlled internal telemetry**, not public responses.

## 9. Gateways, Trusted Headers, and Boundary Traversal

### 9.1. Testing That "Internal Auth Headers" Cannot Be Self-Asserted

Suppose the gateway verifies HMAC and forwards an internal assertion `X-Verified-Client`. The backend **must never** trust a same-named header injected by an Internet caller. Lab tests:

1. Send a request to the public gateway carrying `X-Verified-Client: privileged-client` **without a valid HMAC**.
2. Gateway must strip or overwrite the header and reject or withhold identity.
3. Probe the direct backend path **inside the test network only** to confirm the backend rejects assertions lacking gateway identity/mTLS/policy.

In a gateway-authenticated architecture, the backend may skip re-verifying HMAC yet **must verify the assertion's trust boundary**. Conversely, in a backend-authenticated architecture, the gateway must forward the right signed bytes/metadata; never accidentally skip verification at both places.

### 9.2. Route/Method Bypass Paths

Common bugs arise in `securityMatcher`, `requestMatchers`, or filter ordering:

- `/internal/**` is protected while an alias or rewritten route misses the matcher.
- `GET` is protected while `HEAD`, `OPTIONS`, or other methods behave unexpectedly.
- A broader `SecurityFilterChain` with `permitAll()` intercepts requests ahead of the HMAC chain.
- A custom filter is registered both as a plain Servlet filter outside Spring Security and inside the chain, running out of order or twice.
- Gateway protects the external path while the backend exposes an alternate un-proxied route.

Test every route/method on the **allowed list**, especially with aliases, trailing slashes, encoded paths, and gateway rewrites. Never infer from one protected endpoint that neighboring endpoints are protected.

### 9.3. Retries and Double Reservation

If the gateway reserves a nonce and the backend reserves again in **the same namespace** for the same request, the backend will flag every valid request as a replay. Establish **one authoritative nonce-consumption point** or separate per-hop signing/nonce models. If a gateway retries a signed POST already reserved by the backend, the retry will be rejected; business idempotency resolves uncertain results rather than bypassing the replay guard.

## 10. Authorization, Tenant Isolation, and BOLA/IDOR Vulnerabilities

**A valid HMAC proves only that the client knows the shared secret** for the signed bytes. It **does not grant access** to arbitrary resources. A low-privilege client can validly sign a request targeting another client's resource; that is where **broken object-level authorization (BOLA/IDOR)** must be tested.

### 10.1. Minimal Authorization Matrix

Suppose:

```text
client-A -> tenant-A, authorities: [ORDER_READ]
client-B -> tenant-B, authorities: [ORDER_READ, ORDER_CREATE]
order-A  -> belongs to tenant-A
order-B  -> belongs to tenant-B
```

| Request | HMAC | Authorization | Expected |
| --- | --- | --- | --- |
| A reads order-A | Valid with key A | Permitted | Business 2xx |
| A reads order-B | Valid with key A | **Denied cross-tenant** | 403 or 404 per concealment policy |
| A creates order-A | Valid with key A | Lacks `ORDER_CREATE` | 403 |
| B creates order-B | Valid with key B | Permitted | 2xx/201 |
| Unknown key calls any order | Invalid | Permissions not evaluated | 401 per contract |

For tenant/object identifiers, use only **lab-owned synthetic data**. Never enumerate real out-of-scope resources. When testing BOLA, assert **zero side effects** and no data leaks regardless of whether the final status is 403 or 404.

### 10.2. Client-Supplied Role Claims Are Not an Authority Source

A signed `X-Role: ADMIN` header **does not permit the server to trust that role**: any client holding a shared secret can put arbitrary header values into their signed request. `GrantedAuthority` must come from a trusted key registry/policy; signed user claims matter only under an explicit contract specifying who is trusted to issue them.

In Spring Security:

```java
// Authorization fragment only; assumes HMAC filter already
// created Authentication from a trusted key registry.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/internal/orders/**")
        .hasAuthority("ORDER_READ")
    .requestMatchers(HttpMethod.POST, "/internal/orders")
        .hasAuthority("ORDER_CREATE")
    .anyRequest().denyAll()
);
```

Route-level `hasAuthority` still does not verify per-order ownership; service or method security must validate tenant/resource ownership from trusted records.

## 11. Spring MVC: Pentest Harness Running Through SecurityFilterChain

### 11.1. Fixture Principles

A harness can use `MockMvc` to execute real Spring Security filters and run controlled mutations. The helpers below are **synthetic test-project APIs**, not built-in Spring classes:

```java
record SignedRequestFixture(
    String method,
    String rawTarget,
    byte[] body,
    String keyId,
    String timestamp,
    String nonce,
    String signatureHex
) {}

interface HmacTestSigner {
    SignedRequestFixture sign(
        String method, String rawTarget, byte[] body,
        String keyId, String timestamp, String nonce
    );
}
```

`HmacTestSigner` uses test secrets and a fixed canonicalization contract; **pair it with independent golden vectors** so it does not share bugs with the server. Avoid fixtures that simply provoke a 401 and assume all parser/security checks worked.

### 11.2. Example Single-Mutation Negative Test

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class HmacPenetrationContractTest {

    @Test
    void alteredBodyWithOriginalSignatureIsRejected() throws Exception {
        byte[] original =
            "{\"orderId\":\"LAB-1\",\"amount\":100}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] modified =
            "{\"orderId\":\"LAB-1\",\"amount\":101}"
                .getBytes(StandardCharsets.UTF_8);

        SignedRequestFixture valid = signer.sign(
            "POST", "/internal/orders", original,
            "test-key-01", "2026-11-28T08:00:00Z", "nonce-lab-001"
        );

        mockMvc.perform(post("/internal/orders")
                .header("X-Hmac-Key-Id", valid.keyId())
                .header("X-Hmac-Timestamp", valid.timestamp())
                .header("X-Hmac-Nonce", valid.nonce())
                .header("X-Hmac-Signature", valid.signatureHex())
                .contentType("application/json")
                .content(modified))
            .andExpect(status().isUnauthorized());

        assertEquals(0, orderRepository.countByOrderId("LAB-1"));
    }
}
```

This **test-class snippet** assumes `signer`, `mockMvc`, `orderRepository`, and a Spring test context configured with the real verifier, frozen `Clock`, and isolated nonce store. The timestamp must lie within the test window; otherwise 401 stems from freshness rather than body tampering. Add assertions for internal reason `SIGNATURE_INVALID` or a safe spy/test hook.

### 11.3. Testing Duplicate Headers and Protected Routes

```java
@Test
void duplicateSecurityHeaderIsRejected() throws Exception {
    SignedRequestFixture valid = fixtures.freshValidSignedOrder();

    mockMvc.perform(post("/internal/orders")
            .header("X-Hmac-Key-Id", "test-key-01", "test-key-02")
            .header("X-Hmac-Timestamp", valid.timestamp())
            .header("X-Hmac-Nonce", valid.nonce())
            .header("X-Hmac-Signature", valid.signatureHex())
            .contentType("application/json")
            .content(valid.body()))
        .andExpect(status().isUnauthorized());
}
```

In some Servlet containers, adding multiple values to `MockHttpServletRequest` does not perfectly reproduce **two distinct wire header occurrences**. Repeat the test against a real HTTP client/proxy in the lab. Never treat `getHeader(...)` returning one value as proof that no second header existed.

### 11.4. Signs of a Bypassed Filter Chain

When testing missing/invalid signatures, assert more than the status code:

- `Authentication` holds no verified client.
- Controller/service does not execute and repositories remain unchanged.
- Security events record `AUTHN_REJECTED` or an equivalent reason.
- No unintended `permitAll` branch matched.
- Authorization is never invoked with a principal constructed from unverified headers.

If an endpoint intentionally returns 404/405 prior to authentication, distinguish routing behavior from missing protection. Also test a request with the **valid method/path** to verify the protected route truly traverses the HMAC chain.

## 12. Spring WebFlux: Reactive Security and Body Lifecycle

In Spring WebFlux, `SecurityWebFilterChain` and `ReactiveSecurityContextHolder` differ from Servlet filters and ThreadLocal `SecurityContextHolder`. When HMAC signs the body, a common mistake is **the verifier consuming `Flux<DataBuffer>` leaving an empty body downstream**, or subscribing twice so MAC is computed over different bytes.

### 12.1. WebFlux-Specific Checks

1. Valid body + valid signature: verifier accepts and handler receives the **exact signed bytes**.
2. Body altered by one byte + old signature: rejected before the business handler.
3. Oversized body exceeding configured cap: returns appropriate size error without unbounded allocation.
4. Two subscribers / `retry` in pipeline never reserve the nonce twice for one valid request.
5. Client cancels mid key lookup / nonce reserve: downstream never runs when verification is incomplete.
6. No blocking Redis/secret SDK calls on the Netty event loop unless properly isolated.
7. `ReactiveSecurityContextHolder` carries the exact verified identity in the service; never leaks identity from a prior request.
8. HTTP/2 gateway to Netty handles signed headers and raw target consistently per contract.

Illustrative integration snippet:

```java
// Pseudocode: verifier performed bounded body read/buffer and
// wrapped exchange/request decorator for safe downstream replay.
return reactiveVerifier.verify(exchange)
    .flatMap(verified -> replayGuard
        .reserve(verified.clientRef(), verified.nonce())
        .thenReturn(verified))
    .flatMap(verified ->
        chain.filter(verified.replayableExchange())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    verified.authentication()
                )
            )
    );
```

Never call manual `subscribe()` to run the replay guard and then let the chain continue; **compose publishers** so access opens only after verification succeeds. For `DataBuffer`, test release/replay across all lifecycle paths to prevent leaks or memory exhaustion.

### 12.2. Authorized HMAC Does Not Guarantee Every Reactive Call Sees Context

Spring Security propagates `Authentication` through Reactor Context downstream; services using `Mono.deferContextual(...)` or method security must read the right context. Testing only a controller returning 200 does not prove context survives thread hops or asynchronous `flatMap`s. Write tests with principals A/B to detect context bleed across reactive subscriptions.

## 13. Fault Injection: Key Store, Nonce Store, Cache, and Log Sink

Test infrastructure faults against a matrix in **staging/lab**, never disrupting production:

| Injected fault | Invariant to prove | Policy HTTP/telemetry |
| --- | --- | --- |
| Key registry timeout | Does not accept unknown key | 5xx/fail-closed; internal `KEY_STORE_UNAVAILABLE` |
| Stale key cache post-revoke | Does not accept key beyond revocation freshness guarantee | Reject; alert on revision lag |
| Nonce store disconnected | Does not skip replay check | 5xx/fail-closed; `NONCE_STORE_UNAVAILABLE` |
| Non-durable nonce insert on failover | Does not re-accept still-fresh requests beyond guarantee | Requires consistency test and remediation |
| Log sink unavailable | Does not leak secrets; acts per audit policy | Metric delivery failure; key-control ops stricter than authn requests |
| Gateway adds/modifies signed header | Does not bypass HMAC on MAC mismatch | 401 per contract or gateway error |
| Secret provider returns wrong key family | Does not authenticate wrong principal | Reject; never pull authority from header |

**Do not confuse fail closed with returning 401 for every error.** When the verifier cannot decide due to a dependency outage, an appropriate 5xx helps clients back off/retry safely. Regardless of HTTP status, **no case may create an `Authentication`** without full verification.

### 13.1. Controlled Rate-Limit and Resource-Exhaustion Testing

HMAC verification consumes CPU, body buffering consumes memory, and key lookup + nonce reservation consume store operations. Pentests may verify at **approved load bounds**:

- Missing signatures or malformed key IDs fail early.
- Oversized request bodies abort before large allocations.
- Nonces/key IDs enforce format/length bounds to curb parser/cache abuse.
- Registry enforces appropriate timeouts/concurrency caps.
- Metrics use bounded labels, avoiding time series per random key ID/nonce.
- Signature-error logging does not dump stack traces or raw bodies causing log storms.

Never run a pentest as an unbounded DoS attack. Reports must specify **exact lab request rates/sizes**, policy thresholds, and observed impact—never extrapolating production thresholds from an unrelated benchmark.

## 14. Penetration Testing Matrix Usable as a Test Plan

| ID | Precondition | Lab mutation/action | Expectation |
| --- | --- | --- | --- |
| HMAC-01 | ACTIVE key, valid canonical vector | Baseline request | Authentication PASS |
| HMAC-02 | Same as HMAC-01 | Flip one hex char in signature | Authentication FAIL |
| HMAC-03 | Same as HMAC-01 | Change method, keep MAC | FAIL |
| HMAC-04 | Same as HMAC-01 | Change raw query/path, keep MAC | FAIL per contract |
| HMAC-05 | Same as HMAC-01 | Add whitespace to signed body | FAIL if raw body signed |
| HMAC-06 | Same as HMAC-01 | Duplicate security header | FAIL per single-value contract |
| HMAC-07 | Missing key/signature | Call protected endpoint on real route | 401/blocked before handler |
| HMAC-08 | Unknown key ID | Fake signature | FAIL, no key-existence leak |
| HMAC-09 | Newly revoked key | Request signed with revoked test key | FAIL per freshness guarantee |
| HMAC-10 | STAGED or expired RETIRING key | Valid MAC | FAIL per policy |
| HMAC-11 | Valid HMAC, fresh nonce | Replay exact request | Second attempt `NONCE_REPLAY` |
| HMAC-12 | Valid HMAC, fresh nonce | Two concurrent requests, same nonce | At most one reserve PASS |
| HMAC-13 | Two backend nodes | Same nonce across two nodes | At most one PASS in consistency domain |
| HMAC-14 | Valid signed timestamp | 1 ms past past/future edges | FAIL |
| HMAC-15 | Nonce store unavailable | Verify valid-MAC request | Fail closed |
| HMAC-16 | Key registry unavailable | Verify uncached key request | Fail closed |
| HMAC-17 | Gateway rewrite | Alter signed target/body in transit | Never accept wrong canonical |
| HMAC-18 | Gateway identity assertion | Caller injects fake internal header | No authn bypass |
| HMAC-19 | Client A, tenant A | A queries tenant B order with valid MAC | 403/404, no data leak |
| HMAC-20 | Client A read-only | A signs POST to create order | 403, no resource created |
| HMAC-21 | Client with valid secret | Client sends `X-Role: ADMIN` | No privilege escalation |
| HMAC-22 | Two protocol versions | Alter version keeping signature | FAIL, no downgrade |
| HMAC-23 | Key rotation overlap | Reuse nonce across two keys by same client | FAIL if scoped per client |
| HMAC-24 | Signed POST already processed | Gateway retries exact signed request | Business never executes twice |
| HMAC-25 | Log/trace test sink | Inject sentinel secret/nonce in fixture | Zero sensitive output emitted |

**Each row is a conditional test case**, not a command to run all 25 blindly in production. Parser/proxy discrepancies and concurrency tests belong in bounded, observable lab runs; signature/nonce tests use test-only keys and synthetic data.

## 15. Collecting Evidence Without Leaking Secrets

### 15.1. What to Record

A reproducible finding should document:

- Test case ID, versions of client SDK, verifier, and gateway.
- Endpoint as **route template**, method, and canonicalization version.
- Test preconditions: key state (not the secret), frozen clock, nonce store scope, environment.
- Description of mutation **at field/byte delta level**, without necessarily logging full credentialed requests.
- HTTP status, internal reason code, trusted request/trace ID.
- Observed vs expected business side-effect counts.
- Evidence of which key-policy revision nodes/gateways were running.
- Practical impact in lab and preconditions required to exploit.

Never store full HMAC signatures or secrets in reports when **synthetic test vectors** suffice. In documentation samples, replace signatures with `<test-signature>` while keeping reproduction steps clear.

### 15.2. Structured Logging for Pentests

Internal events can distinguish:

```text
HMAC_AUTHN_REJECTED  reason=SIGNATURE_INVALID
HMAC_AUTHN_REJECTED  reason=NONCE_REPLAY
HMAC_AUTHN_REJECTED  reason=KEY_NOT_ACCEPTED
HMAC_AUTHN_ERROR     reason=NONCE_STORE_UNAVAILABLE
HMAC_AUTHN_SUCCEEDED reason=VERIFIED
AUTHZ_DENIED         reason=TENANT_ACCESS_DENIED
EDGE_POLICY_DENIED   reason=GATEWAY_REJECTED
```

These are **illustrative event codes**. A 403 at the gateway does not prove the verifier authenticated the request. Keep raw URIs, key IDs, nonces, signatures, and secret-bearing exception messages out of metric labels and log text. For verified-client grouping, use opaque registry-issued references with restricted access.

### 15.3. Assessing Severity from Exploitation Conditions

Do not mark a finding **Critical** merely because HTTP 401 became 403. Analyze:

1. Does reproduction require knowing a valid shared secret?
2. Does it bypass authn/authorization, or is it a compatibility bug causing false rejections?
3. Is impact scoped to one tenant, multiple tenants, or system-wide?
4. Does it create unauthorized side effects, replay payments, or leak data?
5. Do other controls detect or contain it?
6. Is it reachable from the Internet or only after compromising an internal gateway?
7. What is the availability impact and persistence of the bug?

Severity/CVSS (where used) must rest on evidence and the threat model, never guessed from a finding's title.

## 16. Sample Vulnerability Report Template

```text
Finding ID       : HMAC-PT-012
Title            : Non-atomic nonce reservation across two verifiers
Environment      : Staging / test-only tenants
Affected route   : POST /internal/orders
Precondition     : Valid HMAC, fresh nonce, two backend instances
Expected         : At most one request passes replay guard
Observed         : Both requests processed during concurrency test
Evidence         : Lab request IDs and business side-effect counters
Root-cause hint  : Check-then-insert without atomic primitive
Security impact  : Potential duplicate state-changing execution within freshness window
Remediation      : Atomic reserve-if-absent-with-TTL in shared consistency domain
Regression test  : 2-instance concurrent replay test asserting exactly one reserve
Scope/limits     : Confirmed in staging only; production impact unverified
```

This is a **hypothetical finding illustrating the format**, not a claim of an existing project flaw. If the real test actually rejected both requests, first verify the baseline had a valid signature and freshness; otherwise blocking both does not demonstrate atomicity.

### 16.1. Verifiable Remediation

Each finding should verify:

| Element | Mandatory question |
| --- | --- |
| Root cause | Parser, key policy, nonce store, gateway, `SecurityFilterChain`, or authorization? |
| Fix invariant | What guarantee holds after the change? |
| Negative regression | Are violating inputs still rejected? |
| Positive regression | Are valid requests still accepted? |
| Distributed check | Does the fix hold across multiple instances/gateways? |
| Observability | Do events/metrics detect regressions? |
| Migration | Does the change break any supported SDK contracts? |

Never "fix" a bypass by blocking a single sample request; fix the underlying parsing, signing, verification, or policy rule at its source, then test variants across the same bug class.

## 17. Automating Security Testing and Release Readiness

### 17.1. Tiering Suites by Cost and Risk

```mermaid
flowchart TD
    A["Pull request / build"] --> B["Known-answer + canonical byte tests"]
    B --> C["Negative mutation + SecurityFilterChain tests"]
    C --> D{"Required assertions pass?"}
    D -- "No" --> X["Block release"]
    D -- "Yes" --> E["Staging proxy + key rotation + replay tests"]
    E --> F["Distributed nonce / fault injection in lab"]
    F --> G{"Security invariants pass?"}
    G -- "No" --> X
    G -- "Yes" --> H["Release review + canary telemetry"]
```

A practical pipeline:

| Test group | Suggested cadence | Gate |
| --- | --- | --- |
| RFC/known signature vectors, canonical bytes | Every signer/verifier change | Mandatory |
| Malformed signature / duplicate header / route authn | Every security-related PR | Mandatory |
| Role/tenant authorization matrix | Every PR changing API rules/resources | Mandatory |
| Serial replay / frozen clock | Every PR touching verifier | Mandatory |
| Multi-instance nonce / Redis failover | Pre-release and replay-store changes | Per risk policy |
| Gateway HTTP/1.1/HTTP/2 / path rewrite | Pre-release on proxy/canonical changes | Per signing contract |
| Key rotation / revoke propagation | Pre-release in staging | Mandatory on lifecycle changes |
| Manual threat-led pentest | Major releases / security-boundary changes | Dedicated scope and approval |

### 17.2. Keeping Fuzzing Bounded

Fuzzing can uncover parser discrepancies in key IDs, nonces, URLs, and headers, provided tests are configured with:

- Input generators targeting only **lab endpoints and hosts**.
- Bounded request counts, input sizes, concurrency, timeouts, and stop conditions.
- Zero loading/publishing of real secrets or tenant data.
- A corpus combining a **valid baseline** with explained mutations.
- Oracles distinguishing 400/401/403, 5xx, crashes, and side effects.
- Minimized reproductions saved with test keys, never raw production credentials.

A fuzzer sending 100,000 bad requests and observing 401 does not mean authentication is thoroughly tested. Far more valuable is finding **one concrete discrepancy** between the signed representation and the executed representation, or an unauthenticated path reaching a handler.

### 17.3. Canaries and Monitoring

Post-remediation, monitor in deployed environments:

- `hmac_authn_total{outcome,reason_code,route_id}` with bounded labels.
- `nonce_reserve_errors_total`, replay detections, and latency.
- Key-policy revision lag across nodes and gateways.
- Signature failure rates following proxy or canonical-version changes.
- `authz_denied_total` separated from authentication failures.
- Audit/log delivery and redaction health.

Never resolve post-deploy 401 spikes by disabling HMAC verification or loosening key policies without approval. If false rejections stem from a contract mismatch, fix canonicalization/rollout cleanly with versioning rather than letting unverified requests pass.

## 18. Penetration Test Checklist for HMAC Request Authentication

1. **Authorized scope and safe lab:** Scope, test keys/tenants, rate limits, stop conditions, rollback, and contacts.
2. **Valid baseline:** Golden canonical bytes, independent MAC, fixed clock/nonce/key state.
3. **Clear threat model:** Anonymous caller, signed-request observer, low-privilege client, revoked key, and gateway/backend mismatch.
4. **Strict parser checks:** Signature encoding/length, duplicate security headers, empty/oversized inputs, version selector.
5. **Canonicalization checks:** Method, path, raw query, percent-encoding, signed headers, raw body, Unicode, and HTTP versions.
6. **No downgrade checks:** Never fall back across protocols or secrets when MAC fails; never drop signed security fields.
7. **Timestamp/nonce checks:** Exact boundaries, serial replay, atomic multi-instance reserve, TTL/failover, and fail-closed.
8. **Key lifecycle checks:** STAGED/ACTIVE/RETIRING/REVOKED, cache freshness, key selection, and secret-store outages.
9. **Gateway trust checks:** Forwarded headers, verified-client assertions, route rewriting, body transforms, and verification point.
10. **Spring Security chain checks:** Matcher/filter order, Servlet/WebFlux, `SecurityContext` propagation, method-level authorization.
11. **Low-privilege tenant/resource checks:** Valid HMAC grants no unauthorized access; 401/403/404 align with policy.
12. **Business idempotency checks:** Credential replay and duplicate logical commands are never conflated.
13. **Resource protection checks:** Body caps, timeouts, key-lookup pressure, and metric cardinality within approved limits.
14. **Privacy/telemetry checks:** No leaked secrets/signatures/nonces/raw bodies; reliable reason codes and request IDs.
15. **Reproducible findings:** Preconditions, mutation, expected/observed, impact, evidence, root cause, and regression test.
16. **Fix turned into regression test:** Re-run in the same environment across proxy/multi-instance before closing the finding.

**Key takeaway:** Penetration testing an HMAC API is not about making `Mac.doFinal(...)` compute the wrong output; it is about proving **there is no valid path for an unauthenticated request, a replayed request, a revoked key, or an unauthorized client to cross the security boundary**. Good tests always begin from the signing contract and a reproducible baseline, probe one hypothesis at a time within authorized scope, verify both HTTP outcomes and side effects, and turn every discovery into a durable regression test.
