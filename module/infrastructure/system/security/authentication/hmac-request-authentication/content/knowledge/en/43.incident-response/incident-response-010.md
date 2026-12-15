# Post-incident lessons — Post-incident review for HMAC request authentication

## 1. Objectives of the post-incident learning phase

**Incident response** does not end when alerts quiet down or HTTP `401` rates return to normal. After containing risk, restoring service, and preserving evidence, the team must conduct a **post-incident review (PIR)** to answer: what actually happened, why defenses didn't detect or stop it sooner, and what must be proven so similar incidents are unlikely to recur.

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, the HMAC contract relies on shared secrets and canonical requests covering HTTP method, URI, headers, or body per signing rules. Timestamps/nonces prevent replay; key rotation bounds credential lifetimes; proxies/gateways can alter requests; HMAC authentication and authorization are two separate layers. Therefore, post-incident lessons must assess the **entire request processing chain**, not just the HMAC computation function.

Expected outputs of a quality PIR:

- An evidence-backed timeline clearly separating **verified** events, hypotheses, and remaining unknowns.
- Impact scope across clients/tenants, endpoints, data, transactions, and service availability.
- Direct cause, contributing conditions, failed control layers, and why detection lagged.
- Remediation actions with **owners, priorities, due dates, acceptance criteria, and test evidence**.
- A regression test suite tied directly to discovered bugs, spanning unit, integration, and gateway tests as needed.
- Residual risk reassessment, risk acceptor, and review date.

PIRs should focus on systemic conditions and verifiable decisions, **not blaming individuals**. One person misconfiguring a gateway may be the trigger; lacking a canonicalization contract, cross-gateway tests, and reason-coded alerts are the fixable gaps that make the system more resilient.

## 2. Distinguishing incident recovery from lessons learned

| Workstream | During response | Once the system has stabilized |
| --- | --- | --- |
| Priority | Reduce risk, block invalid requests, restore service | Understand causes and reduce recurrence likelihood |
| Evidence | Preserve logs/audits, timestamps, configs, error samples | Correlate, verify hypotheses, finalize timeline |
| Shared secrets | Revoke/suspend if exposure suspected; reissue by urgency | Audit secret lifecycle, permission scope, caches, revocation policies |
| HMAC mismatches | Freeze changes, handle client/server drift | Lock down contract, add test vectors, and test through proxies |
| Replay | Block duplicate nonces, keep replay store running | Audit atomicity, TTL, namespacing, and store-failure behavior |
| Access permissions | Block dangerous actions and side effects | Review least privilege of authenticated principals |
| Completion | Service stable per containment/recovery criteria | Improvement actions assigned, verified, and tracked |

If an incident involves **secret compromise**, a PIR does not substitute for emergency credential revocation: ensure the exposed secret is no longer accepted before addressing long-term improvements. For canonicalization mismatch incidents, **never** resolve them by disabling HMAC or automatically trying multiple secrets/algorithms until one matches.

## 3. Running scenario: gateway alters URI after client signing

Consider a hypothetical example. A partner calls an HMAC-protected API:

```http
POST /v1/orders?customer=a%2Fb HTTP/1.1
X-Key-Id: client-42
X-Timestamp: <current-timestamp>
X-Nonce: <fresh-nonce>
X-Signature: <signature>

{"sku":"A1","quantity":2}
```

Per the illustrative signing contract, the client signs the **exact agreed percent-encoded request-target**: `/v1/orders?customer=a%2Fb`. After a config change, the gateway forwards a decoded URI `/v1/orders?customer=a/b`, while the backend builds its canonical request from the received URI. The client's HMAC signature then fails to match.

This is a **canonicalization compatibility incident**: the server may reject many valid requests. Meanwhile, an ops team reacting by temporarily allowing both decoded and undecoded URIs for quick recovery could accidentally create two interpretations of a request, widening signature confusion surfaces. The PIR must examine both the **originating bug** and **risks from temporary mitigations**.

This scenario is a learning example, **not a description of a real incident**. All timelines and results below are hypothetical.

### Illustrative timeline

| Relative milestone | Event | Evidence to verify |
| --- | --- | --- |
| `T-1` | New gateway config deployed | Change record, config diff, gateway version |
| `T0` | `INVALID_SIGNATURE` rate spikes on route | Dashboard and authentication logs by route/client |
| `T+5` | Legitimate clients start retrying; some retries hit `NONCE_REPLAY` | Correlation IDs, nonce/retry policy, replay store |
| `T+12` | On-call detects `401` spike and investigates | Alert/event timeline, incident communications |
| `T+20` | Gateway URI transform rolled back | Config revision, confirmation change took effect |
| `T+30` | Positive requests through gateway succeed | Test vectors/client probes, verifier logs |
| `T+60` | Reconcile orders during disruption window | Business audits, idempotency records, queues/dead-letters |

Clearly distinguish **when an event occurred**, **when the system recorded it**, and **when operations learned of it**; clock skew across nodes can scramble ordering. `T+...` offsets are timeline examples only, not SLAs.

## 4. Collecting evidence without exposing more sensitive data

HMAC has a specific trait: useful debugging details sit close to **shared secrets**, signatures, headers, and bodies. Logging full requests for investigation can turn an operational incident into a credential or personal-data breach.

Prioritize:

1. **Credential metadata:** client/tenant, `keyId`, algorithm profile, key state, policy revision, and change timestamps. Never copy shared secrets into PIR reports.
2. **Authentication events:** route template, method, outcome, internal error codes, latency, and region/gateway node. Never put verbatim signatures or full auth headers into logs.
3. **Canonicalization traces:** observed change classes like `RAW_TARGET_DIFFERENCE`, `BODY_DIGEST_DIFFERENCE`, `HEADER_DUPLICATE`; in test environments, compare controlled digests. Never assume a hash of a sensitive payload is automatically anonymous.
4. **Change audits:** proxy/backend config versions, build IDs, feature flags, key rotation policies, and propagation times.
5. **Business outcomes:** which requests produced side effects, which transactions failed or retried, whether double processing or idempotency conflicts occurred.
6. **Security indicators:** secret store accesses, valid requests deviating from normal behavior, cross-node duplicate nonces, and revoked keys still accepted.

Know the **limits of evidence**. When a shared secret leaked, a valid HMAC does not prove a request came from the legitimate client: anyone holding the secret can sign new requests. Conversely, rising `401` counts do not automatically prove an attack; it may be drift in clocks, URIs, encoding, or the key registry.

### Safe event record example

```json
{
  "event": "hmac_auth_rejected",
  "correlationId": "request-demo-01",
  "clientId": "client-42",
  "keyId": "key-revision-07",
  "routeTemplate": "POST /v1/orders",
  "signatureProfile": "hmac-sha256-v1",
  "reasonCode": "INVALID_SIGNATURE",
  "gatewayRevision": "gw-rev-18",
  "policyRevision": 42,
  "region": "region-a"
}
```

This is sample data, excluding secrets or full signatures. In production, identifier fields must also have appropriate access controls, retention, and anonymization rules.

## 5. Root cause analysis: from symptom to systemic gap

The **symptom** in this scenario is many requests receiving `401`. The **direct technical cause** is client and verifier building different canonical URIs after a gateway change. Concluding only "gateway changed the URI" is insufficient to decide how to prevent recurrence.

Illustrative causal diagram:

```mermaid
flowchart TD
    A["Gateway config alters URI"] --> B["Client signs raw target, backend verifies transformed target"]
    B --> C["HMAC signature mismatch"]
    C --> D["Valid requests get 401"]
    E["Missing byte-level URI contract"] --> B
    F["Missing cross-gateway integration tests"] --> G["Bug slips through pre-deploy"]
    G --> D
    H["Alerts only on total 401s"] --> I["Late root-cause detection"]
    D --> I
    J["Retries with same nonce, lacking idempotency"] --> K["Extra load and duplicate processing risk"]
    D --> J
```

### Example "5 Whys" chain

- **Why were many legitimate clients rejected?** The server's computed signature differed from the client's.
- **Why did the signatures differ?** The canonical URI used by the server differed from the signed URI.
- **Why did the URIs differ?** The gateway transformed percent-encoding before backend verification.
- **Why was this change deployed?** Pre-release testing did not run end-to-end HMAC requests through the gateway with percent-encoded characters.
- **Why wasn't that test present?** The signing contract did not explicitly define protected URI bytes and nobody owned cross-component test vectors.

"5 Whys" is just one way to explore **possible contributing conditions**, not proof that every incident has a single final root cause. If audits or packet traces do not confirm a gateway rewrite, record it as a **hypothesis** and investigate further before concluding.

### Defense mechanism matrix

| Mechanism | Post-incident question | Signals to verify |
| --- | --- | --- |
| Canonical method/URI | Do client, gateway, and server sign the same bytes/normalization? | Golden vectors and request traces in tests |
| Signed headers | Were headers changed in case/value, trimmed, or duplicates merged? | Parser contract, case/duplicate tests |
| Body digest | Does the server read exact body bytes before business deserialization? | Raw-body mutation tests |
| Timestamp | Can clock skew cause false denials, overflows, or accepting overly old requests? | Time-window boundary tests |
| Nonce | Does the store have atomic reservations, cross-node sharing, and fail-closed policy? | Concurrent replay tests, fault injection |
| Key rotation | Are old/new keys, key IDs/profiles, and revocation states consistent? | Key lifecycle tests across all nodes |
| Proxy/gateway | Are there bypass paths or rewrites differing from test environments? | Differential gateway tests |
| Authorization | Could a valid HMAC yield overly broad rights or side effects pre-auth? | Forbidden-resource and handler-not-called tests |

## 6. Turning findings into verifiable action items

A good PIR action item states **what changes, who owns it, how effectiveness is tested, and when it is reviewed**. "Add more monitoring" or "be careful during deploys" is too vague.

| Priority | Action from scenario | Role owner | Acceptance criteria |
| --- | --- | --- | --- |
| P0 | Ensure gateway stops improper rewriting or verifier uses signed contract's canonical target | Gateway + Security | Valid requests pass across all paths; altered signed targets rejected |
| P0 | Remove workarounds trying multiple canonical URIs, keys, or algorithms | Security | Negative test proves each request has **one** allowed verification path |
| P1 | Publish versioned signature contract covering path/query, percent-encoding, headers/body, LF, charset | API owner | Byte-level spec and shared test vectors exist for SDK/backend |
| P1 | Add gateway HMAC integration tests to CI/release gate | QA + Platform | Corpus covers encoded paths, duplicate headers, body bytes, proxy rewrites |
| P1 | Separate telemetry for `INVALID_SIGNATURE`, `STALE_TIMESTAMP`, `NONCE_REPLAY`, `KEY_REVOKED` | Observability | Dashboards and alerts classify by route/client/region |
| P1 | Test atomic replay store and retry/idempotency on HTTP 401/timeouts | Backend + SRE | One nonce accepted at most once in defined scope; zero double side effects |
| P2 | Drill key compromise/revocation and cross-region cache updates | Security + Operations | Validly signed `REVOKED` key rejected at every verifier |
| P2 | Update runbooks and client authentication-error guides | Incident lead + API owner | Drill diagnoses root cause without printing secrets/signatures to logs |

Here `P0/P1/P2` levels are **relative examples**, not fixed timelines or universal SLAs. In real backlogs, every action item needs an incident ID, named owner, due date, dependencies, status, and evidence links. Technical owners must confirm tests apply to the actual HTTP stack in production.

Each action must address a discovered **failure path**. If two independent bugs are found—say, gateway rewriting and a non-atomic nonce store—create **two action items and two tests**; fixing canonicalization does not prove anti-replay works.

## 7. Java 17 + JUnit 5 regression test example

The snippet below illustrates the lesson that **canonical requests must match byte-for-byte**. The test contract includes: uppercase method, agreed raw request-target (path and query), epoch-seconds timestamp, nonce, and lowercase SHA-256 of **body bytes**, joined by LF with no trailing LF. HMAC uses `HmacSHA256`. This is an **HTTP-framework-independent fixture**, not a production security filter.

```java
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CanonicalizationIncidentRegressionTest {
    private static final byte[] TEST_SECRET =
            "test-only-HMAC-secret-not-for-production"
                    .getBytes(StandardCharsets.UTF_8);
    private static final String TIMESTAMP = "1800000000";
    private static final String NONCE = "unit-fixture-nonce-001";
    private static final String EXTERNAL_TARGET =
            "/v1/orders?customer=a%2Fb";
    private static final String REWRITTEN_TARGET =
            "/v1/orders?customer=a/b";

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String canonical(
            String method,
            String rawTarget,
            String timestamp,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
        return String.join("\n",
                method, rawTarget, timestamp, nonce, digest);
    }

    private static byte[] sign(String target, byte[] body)
            throws GeneralSecurityException {
        String signed = canonical(
                "POST", target, TIMESTAMP, NONCE, body);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_SECRET, "HmacSHA256"));
        return mac.doFinal(utf8(signed));
    }

    private static boolean verify(
            String receivedTarget, byte[] receivedBody, byte[] signature)
            throws GeneralSecurityException {
        return MessageDigest.isEqual(
                sign(receivedTarget, receivedBody), signature);
    }

    @Test
    void canonicalStringMatchesIndependentGoldenFixture()
            throws GeneralSecurityException {
        // SHA-256 of an empty body is a standard known constant.
        String expected = "POST\n"
                + "/v1/orders?customer=a%2Fb\n"
                + TIMESTAMP + "\n"
                + NONCE + "\n"
                + "e3b0c44298fc1c149afbf4c8996fb924"
                + "27ae41e4649b934ca495991b7852b855";

        assertEquals(expected, canonical(
                "POST", EXTERNAL_TARGET, TIMESTAMP, NONCE, new byte[0]));
    }

    @Test
    void uriRewriteCannotReuseOriginalSignature()
            throws GeneralSecurityException {
        byte[] body = utf8("{\"sku\":\"A1\",\"quantity\":2}");
        byte[] signature = sign(EXTERNAL_TARGET, body);

        assertTrue(verify(EXTERNAL_TARGET, body, signature));
        assertFalse(verify(REWRITTEN_TARGET, body, signature));
    }

    @Test
    void changingSignedBodyAlsoInvalidatesSignature()
            throws GeneralSecurityException {
        byte[] original = utf8("{\"sku\":\"A1\",\"quantity\":2}");
        byte[] changed = utf8("{\"sku\":\"A1\",\"quantity\":9}");
        byte[] signature = sign(EXTERNAL_TARGET, original);

        assertFalse(verify(EXTERNAL_TARGET, changed, signature));
    }
}
```

**Important limitation:** In the unit test above, signer and verifier call the same `canonical()` helper, so both could share the same bug. `canonicalStringMatchesIndependentGoldenFixture` asserts a byte-level oracle for an empty body; real projects also need **independent test vectors from separately implemented client SDKs**, including Unicode/binary bodies, multi-value queries, `%` characters, and URI delimiters.

A fixed timestamp in unit tests is **unsuitable** for live HTTP verifiers checking time freshness. Integration tests must use currently valid timestamps and **fresh nonces** for every request sent into a replay store. Reusing a nonce from a positive control can cause a negative case to be rejected for replay rather than wrong canonical URI, giving a false conclusion.

### Integration tests must run through the real gateway

Alongside unit tests, build independent requests across a production-like path:

- **Positive:** client signs URI per contract with valid body; expect HMAC to pass before endpoint authorization checks.
- **Negative:** client signs URI A with a fresh nonce, while gateway/test proxy transforms the URI sent to the verifier into B (A and B differ in canonical bytes); keep signature for A. Expect `INVALID_SIGNATURE` and no business invocation.
- **Policy:** alter key ID/profile while keeping signature—must reject; validly signed `REVOKED` key remains blocked if the incident involves key lifecycle.
- **Anti-replay:** two same-nonce validly signed requests sent concurrently to multiple nodes; at most one passes nonce reservation within the defined scope.
- **Authorization:** authenticated request lacking resource permissions is denied at authorization with zero side effects.

If the gateway **legitimately** must normalize URIs before verification, the contract must specify that exact normalized form so client and server agree. If the original URI must be preserved across a proxy, accept it only from internal headers **set by a trusted gateway after stripping client-sent headers of the same name**; never treat client-sent `X-Original-URI` as verified input.

## 8. Common lessons across HMAC incidents

### 8.1. Request canonicalization must be a contract, not implicit framework behavior

HTTP libraries, servlet containers, WebFlux, and gateways can treat paths, percent-encoding, query ordering, whitespace, or JSON differently. A single-byte mismatch in signed components can reject valid requests. Lock down canonicalization and maintain test vectors **across client SDKs, gateways, and backends**.

When migrating canonical contracts, manage **signature profiles/versions** explicitly rather than adding fallbacks that try variants until one matches.

### 8.2. Timestamp/nonce stop replays but cannot fix secret compromise

If a shared secret leaks, an attacker can generate fresh timestamps and nonces and compute valid HMACs. The lesson is **fast revocation capability**, tenant/client-isolated secrets, lifecycle-managed key IDs, and negative testing with **valid HMACs from revoked secrets**. Keeping a compromised old secret in `VERIFY_ONLY` still lets attackers sign new requests.

### 8.3. Key rotation needs system-wide policy enforcement

Never declare rotation finished merely because the client switched to a new key. Check gateways, backends, regions, node caches, auxiliary workers, and gateway bypass paths. Every verifier must reject `REVOKED` keys. Config rollbacks must never accidentally resurrect old keys.

### 8.4. Replay stores need atomic operations and sensible key scopes

Non-atomic `check then put` anti-replay lets two concurrent requests slip through. Designs need `put-if-absent`/atomic reservations with TTLs, policy-driven partition/failure handling, and namespaces scoped by principal/tenant rather than defaulting only to key version or key ID. Account for idempotent client retries when responses are lost.

### 8.5. HMAC authentication differs from authorization

A valid HMAC proves the sender could use an active credential—it **does not** prove every action is permitted. Post-PIR, review scopes, tenant isolation, and least-privilege rules. A `403` after valid authentication may be proper authorization enforcement, not an HMAC mismatch.

### 8.6. HTTP status alone cannot identify root cause

Many different failures produce `401`. Internal telemetry must distinguish `INVALID_SIGNATURE`, `EXPIRED_TIMESTAMP`, `NONCE_REPLAY`, `UNKNOWN_KEY`, `REVOKED_KEY`, and parser errors. Client-facing responses must still follow the API's error-disclosure policy to avoid leaking secrets or credential existence.

## 9. Measuring improvement effectiveness

PIR metrics should track failure paths with pre/post baselines and an owner responsible for interpreting them.

| Metric | How to use |
| --- | --- |
| MTTD — mean time to detect | Measure from first anomalous event to actionable alert |
| Containment time | Measure from detection until impact is isolated/credential blocked |
| Recovery time | Measure until legitimate clients recover per SLO criteria |
| `INVALID_SIGNATURE` by gateway revision/client/route | Detect post-deploy canonicalization drift |
| `NONCE_REPLAY` and retry rate | Verify whether retry and replay semantics impact traffic |
| Key revocation propagation | Time until all nodes enforce revocation policy |
| Regression coverage through gateway | Check coverage of the exact boundary that failed |
| Side effects after auth failure | Must have zero business mutations when authentication fails |
| Accepted action items | Count by test evidence, not merely "PR merged" status |

Never pick arbitrary global alert thresholds. Compare against per-route/client/region baselines, define acceptable impact per SLO, and test in staging before applying to production. Alerts should point responders to **runbooks with verifiable actions**, not just charts.

## 10. Concise PIR template for teams to fill out

```markdown
# PIR: <incident-id> — <symptom summary>

## Impact
- Start/end times:
- Clients/tenants, routes, falsely rejected or accepted requests:
- Open side effects, data, and reconciliations:

## Timeline and evidence
| Milestone | Event | Evidence source | Confidence |
|-----------|-------|-----------------|------------|

## Causes and contributing factors
- Trigger condition:
- Direct technical mechanism:
- Systemic conditions that let the bug through:
- Why detection lagged:
- What remains inconclusive:

## Defenses that worked / failed
- HMAC canonicalization:
- Timestamp and nonce:
- Key lookup/rotation/revocation:
- Gateway/backend consistency:
- Authentication versus authorization:

## Action items
| Action | Owner | Due date | Acceptance test | Evidence |
|--------|-------|----------|-----------------|----------|

## Verification and residual risk
- Positive/negative regression vectors:
- Gateway, multi-node, failover tests:
- How post-deploy effectiveness is monitored:
- Remaining risks, risk acceptor, and review date:
```

This template is a synthesis tool, never an excuse to put secrets or sensitive payloads into public documents. Every claim must link to evidence or be labeled as a hypothesis.

## 11. When can lessons be considered implemented?

Saying "the PIR meeting happened" does not mean the system is safer. Establish closure criteria at each level:

1. **Complete PIR report:** consistent timeline stating impact, causes, contributing factors, evidence limits, and detection delays.
2. **Accountable action items:** every corrective/preventive action has an owner, deadline, priority, and behavior-based acceptance test.
3. **Tested on the relevant boundary:** e.g., proxy bugs tested through the proxy, nonce races tested concurrently across nodes, revocations tested on all verifiers.
4. **No unmanaged risky workarounds:** HMAC fallbacks, legacy active keys, skipped timestamps/nonces, or disabled authorization are removed or tracked as controlled exceptions with expiration dates.
5. **Post-release monitoring:** dashboards/alerts distinguish error categories, release gates block regressions, and effectiveness reviews are scheduled.
6. **Residual risks documented:** unfinished fixes or incomplete evidence have owners and tracking plans; never claim "risk eliminated" without verification.

Reports can close once investigation is sufficient and action items are assigned; **completing action items is tracked separately**. Avoid leaving PIRs open indefinitely waiting for a multi-quarter architecture overhaul, while never letting critical actions vanish from the backlog.

## 12. Practice exercises

**Exercise A — Reading the timeline:** Based on section 3's scenario, identify what is the symptom, what is the direct technical cause, and what are systemic conditions. Propose three independent pieces of evidence that could confirm or refute the hypothesis that the gateway altered the URI.

**Exercise B — Writing regression tests:** Extend `CanonicalizationIncidentRegressionTest` with reordered query parameters, a body containing Vietnamese characters, and duplicate headers differing in case. For each variant, state under which contract it must be rejected and under which it could be equivalent.

**Exercise C — Replay and key rotation:** Suppose post-incident one node still accepts a revoked key, and two requests with the same nonce hit two regions concurrently. Create an integration test matrix proving consistent key policy and atomic replay reservation, with assertions confirming zero duplicate side effects.

**Exercise D — PIR meeting:** Write one action item for each finding: missing golden vectors, missing reason-code telemetry, and lack of cluster-wide compromised-key blocking. Each action must have a role owner, priority, acceptance test, and evidence deliverable.

**Key takeaway:** Post-incident lessons for HMAC only hold value when moving from **"we saw an error"** to **"we know the failure path, fixed the enabling conditions, and have independent tests proving it won't recur"**. A resilient HMAC system aligns canonical requests, key lifecycles, timestamps/nonces, gateways, authn/authz, and telemetry—with clear ownership at every boundary.
