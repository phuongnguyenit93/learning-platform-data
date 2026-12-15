# Next Steps After Completing HMAC Request Authentication

## 1. From "Knowing How to Compute HMAC" to "Operating an Authentication Protocol"

In module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**, learners explored HTTP request authentication using **HMAC with a shared secret**, constructing a **canonical request** per signing contract (method, URI, headers, and/or body), verifying the MAC, bounding replay via **timestamp/nonce**, managing **key rotation**, examining **proxy/gateway** effects, and clearly distinguishing **authentication** from **authorization**.

The **HMAC Authentication Summary** chapter should not end at memorizing how to call `Mac.getInstance("HmacSHA256")`. This **Next Steps** lesson turns knowledge into a capability roadmap: moving from writing a simple signer to testing the protocol at the byte level, integrating into Spring Security, proving safety across multiple replicas, and ultimately making grounded architectural and operational decisions.

**Central question:** if an HMAC-authenticated API is running in production, can you prove that **a valid request is accepted, invalid requests are rejected before side effects, and those outcomes still hold across gateway rewrites, key rotations, Redis failovers, or new deployments**?

**Expected outcomes of the roadmap:**

1. A concise, unambiguous byte-and-encoding **signature contract**.
2. A set of **independent golden vectors** for client and server.
3. An HTTP authentication component integrated with Spring Security that never conflates authentication with access permissions.
4. A replay-protection layer tested for **atomicity** against a shared store.
5. A suite of contract/security tests across gateways and multiple replicas.
6. Threat model documentation, observability, key lifecycle rules, and incident runbooks.
7. An acceptance report containing **both positive and negative evidence**, not merely "tests are green."

These are **suggested next steps**, not rigid mandates requiring a specific framework, HMAC variant, or infrastructure service. When real applications differ from the lab, adapt to your threat model and organizational policy.

## 2. Self-Assessment Before Choosing a Track

Assess yourself with **verifiable evidence**, not subjective confidence:

| Capability | Self-Check Question | Passing Evidence |
| --- | --- | --- |
| Cryptographic primitive | How does HMAC differ from hashing and digital signatures? | JUnit test matching HMAC against known vectors |
| Secret/encoding | Should a Base64 secret be used directly as plain text? | Decode secret to raw bytes and match expected MAC |
| Canonical request | Exactly which bytes do both sides sign? | Emit canonical bytes/hash from dummy-data fixtures |
| Raw URI and gateway | Does the verifier sign the public path or internal path? | Test through a rewriting proxy |
| Body handling | After the filter runs, can the controller still read the body? | Real Servlet or WebFlux integration test |
| Replay | What happens when two requests with the same nonce arrive concurrently? | Exactly one claim wins on shared Redis |
| Key lifecycle | What happens if a key is revoked yet still cached? | Multi-replica negative test with revoked key |
| Authorization | What if MAC is valid yet caller lacks permission? | 403 and zero business execution |
| Fault handling | What if the nonce/key store is unavailable? | Fail closed, availability error per contract |
| Operations | Post-deploy, how do you detect a bypassed filter? | Positive + unsigned/invalid-MAC probes and dashboards |

If you lack evidence for the first three rows, start with the **fundamentals track**. If you already have a signer/verifier and single-JVM tests, focus on **Spring Security integration and distributed replay**. If already running in production, prioritize **security testing, incident response, migrations, and operational observability**.

### 2.1. Four Proficiency Levels

| Level | What You Can Do | What Not to Claim Yet |
| --- | --- | --- |
| **L1 — Byte-level** | Compute valid HMAC, align canonical bytes | "We have secure HTTP authentication" |
| **L2 — HTTP/Spring** | Derive principal from verified key, protect routes | "Safe across all proxies/instances" |
| **L3 — Distributed security** | Atomic nonces, key revocation, and proxy E2E tested | "Zero residual operational risk" |
| **L4 — Production-ready** | Threat model, tests, monitoring, rollbacks, and runbooks in place | "No re-evaluation needed on contract changes" |

Do not jump from L1 to L4 merely by adding a Redis client or a filter. Each level demands **a different kind of evidence**.

## 3. Map of Follow-On Knowledge Tracks

~~~mermaid
flowchart TD
    A[HMAC fundamentals + secret bytes] --> B[Canonical contract + golden vectors]
    B --> C[Spring Security / HTTP integration]
    C --> D[Authn vs authz / tenant isolation]
    C --> E[Timestamp + nonce atomic replay protection]
    C --> F[Proxy/gateway trust boundaries]
    D --> G[Security/contract testing]
    E --> G
    F --> G
    G --> H[Key rotation / signature migration]
    G --> I[Metrics, tracing, failure handling]
    H --> J[Canary + incident response]
    I --> J
    J --> K[Capstone: production-like signed API]
~~~

The path need not be strictly linear: WebFlux users may dive into `DataBuffer` early; platform teams may prioritize gateways first; security teams may start with threat modeling and mutation testing. However, **canonical contracts and trust boundaries** must be settled before any optimization.

### 3.1. Three Tracks by Role

| If You Aim to Be... | Priorities | Practical Deliverable |
| --- | --- | --- |
| **Backend Java/Spring** | HTTP filters, body replay, security context, authorization | Signed read/write API with MockMvc or WebTestClient |
| **Security engineer** | Threat modeling, protocol ambiguity, key lifecycle, downgrade/replay attacks | Security test matrix + proof-of-rejection |
| **Platform/SRE** | Gateways, multi-region, Redis/key stores, metrics, canary/rollback | Staging topology + operational runbook |

If unsure which track to pick, finish the **baseline capstone** in Section 14 first; the failures you uncover will show where to go deeper.

## 4. Stage 1 — Master the Exact Bytes Being Signed

### 4.1. Exercise: Freeze the `HMAC-V1` Contract

Create a dedicated specification page in your practice project defining **exactly one** profile. For example:

~~~text
Profile: HMAC-V1
MAC: HMAC-SHA256, output 32 bytes
Secret: opaque bytes from secret manager
Canonical charset: UTF-8, no BOM
Separator: LF, no trailing LF
Field 1: literal "HMAC-V1"
Field 2: uppercase HTTP method
Field 3: trusted public raw path
Field 4: trusted public raw query or empty
Field 5: key ID
Field 6: signed UTC timestamp
Field 7: signed nonce
Field 8: lowercase hex SHA-256 of exact body bytes
Wire signature: standard Base64 padded
~~~

This is an **example contract**, not a universal standard for all HMAC APIs. If your system includes signed headers, `Host`, differently formatted body digests, or normalized canonical URIs, document those rules fully and version them.

### 4.2. Exercise: Independent Primitive Testing

Before signing HTTP requests, verify Java JCA against a published HMAC-SHA256 vector. For example, a standard test case using a 20-byte key of `0x0b` and UTF-8 message `Hi There`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacPrimitiveTest {
    @Test
    void sha256MatchesKnownTestVector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] result = mac.doFinal(
                "Hi There".getBytes(StandardCharsets.UTF_8));

        assertEquals(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7",
                HexFormat.of().formatHex(result));
    }
}
~~~

When this test passes, you only know the HMAC primitive works on that vector. It **does not yet prove** your canonical request or HTTP verifier is right.

### 4.3. Independent Client and Server Task

1. Write a Java signer and a second signer implementation (another language SDK or an independent testing tool).
2. Use the **same dummy secret**, inputs containing UTF-8/Unicode, and a JSON body with whitespace.
3. Compare layer by layer: body SHA-256 → canonical UTF-8 bytes → MAC bytes → Base64.
4. Intentionally flip `LF` to `CRLF`, append a trailing newline, re-serialize JSON, and reorder query parameters.
5. Confirm those changes break the signature **when the contract signs raw bytes/ordering**.

**Completion criterion:** at least one golden vector with expected literals, verified **independently of the signer under test**.

## 5. Stage 2 — Integrate Request Signing Into Spring Security

Once the byte-level contract is stable, connect the verifier to a **real HTTP path**.

~~~text
Ingress → Parser → HMAC verifier → Freshness/nonce → Authentication
       → Authorization → Handler
~~~

### 5.1. Mandatory Questions to Answer

- Spring MVC/Servlet or Spring WebFlux? Where is the body read, and can handlers re-read it?
- Does HMAC run at the gateway, inside the service, or at both across two distinct trust boundaries?
- Which headers are required and strictly single-valued? How are duplicates handled?
- From which **trusted** source is the pre-rewrite request-target obtained?
- Which routes require authentication; which routes are intentionally public?
- Are authentication principals/authorities built from the **verified key record** or from caller-declared headers?
- Which error handlers handle invalid MACs, stale timestamps, nonce replays, store outages, and missing permissions?

### 5.2. Sample Contract Interfaces Without Locking Architecture

~~~java
public interface SignedRequestVerifier {
    VerifiedClient verify(
            SignedRequestView request,
            byte[] exactBodyBytes);
}

public record VerifiedClient(
        String clientId,
        String tenantId,
        java.util.Set<String> grantedAuthorities) {}

// SignedRequestView and exception classes are part of the application adapter.
// Never create VerifiedClient before checking MAC + key policy.
~~~

Separating **HTTP adapter**, **cryptographic verifier**, **key repository**, **replay guard**, and **principal factory** makes each trust boundary testable. These interfaces only suggest decomposition; also verify body limits and security chain configuration.

**Servlet pitfall:** `ContentCachingRequestWrapper` caches read bytes, yet does not automatically let downstream re-read the stream after a filter has consumed it. **WebFlux pitfall:** `Flux<DataBuffer>` can typically be consumed only once; avoid `block()` on event loops, bound body sizes, and manage pooled buffers.

### 5.3. Stage 2 Graduation Test

Create two fixture endpoints:

~~~text
GET  /public/signed-probe    -> requires probe:read
POST /public/signed-admin    -> requires probe:admin
~~~

Given a client holding only `probe:read`:

| Request | Expected |
| --- | --- |
| Valid MAC to `signed-probe` | 2xx per contract |
| Missing or bad MAC to `signed-probe` | 401 |
| Valid MAC to `signed-admin` | 403 |
| Signed query or path altered post-signing | 401 if reaching protected verifier |
| Malformed route rejected early by proxy | 400/404 per policy, zero side effects |

If a request missing a MAC still reaches the handler, **stop at this stage** and debug your matchers/filter chain before optimizing further.

## 6. Stage 3 — Distributed Replay Protection

A valid HMAC does not stop a request from being replayed while the signature remains valid. Next, solidify **freshness + nonce + shared storage**.

### 6.1. Timestamp Window and TTL

Suppose timestamp `T` is accepted when:

\[
now-W \le T \le now+W
\]

where `W = 300 seconds` is a **lab assumption**, not a default recommendation for every system.

If a request is received at `T-W`, it remains valid until `T+W`. Maximum potential replay lifetime is **2W**. Therefore:

- Fixed TTL from claim time must be **at least 2W plus a safety margin** per clock/store policy; or
- TTL computed from `T+W-now` plus margin ensures entries survive until the MAC expires.

**A TTL equal to W can open a replay gap** if the initial request arrives near the future timestamp boundary.

### 6.2. Atomic Claim in Shared Storage

With Redis, the conceptual command is:

~~~text
SET hmac:nonce:<trusted-client-scope>:<hashed-nonce> 1 NX PX <ttl-ms>
~~~

`NX` and TTL must be applied **atomically**. Never use `GET` then `SET`, and never store nonces only in a single instance's local map.

**Mandatory order:** verify MAC and key policy → freshness → atomic nonce claim → create `Authentication` → authorization → handler. Format/timestamp syntax may be rejected earlier to save resources, but **never claim a nonce for a request with a bad MAC**.

### 6.3. Three Tests to Write Before Implementing Redis

1. **Same-request replay:** first attempt succeeds; second attempt with exact same signature/timestamp/nonce is rejected; handler runs once.
2. **Invalid-MAC does not poison nonce:** an invalid-MAC request carrying nonce N **must not** cause a valid request with nonce N to fail as "already claimed."
3. **Two-replica race:** two valid requests carrying the same nonce hit two service instances concurrently; only one atomic claim succeeds.

Then tackle harder tests: **Redis failover losing a newly claimed entry, memory eviction before TTL, and clock skew across replicas**. `SET NX PX` proves single-command atomicity on the active node, not durability/exactly-once across every failover mode.

**Distinction:** anti-replay stops nonce reuse, not a client sending **two newly nonced requests** with the same payment command. Mutating APIs also require idempotency keys and business-outcome reconciliation.

## 7. Stage 4 — Key Rotation, Revocation, and Algorithm Agility

Once nonces are controlled, learn how to rotate keys without breaking invariants.

| State | Behavior to Test |
| --- | --- |
| Key K1 active | MAC using K1 verified when other conditions hold |
| K1/K2 both active during overlap | Both work per policy while mapping to the right principal/tenant |
| K1 revoked | Mathematically valid K1 MAC rejected across all replicas within revoke bounds |
| K2 active | Request signed with K2 and fresh nonce accepted |
| Key store unavailable | Never fall back on secrets or bypass verifier; fail closed |

### 7.1. Put Key ID in Its Proper Place

`X-Key-Id` **is not an authenticated identity**. It only helps the server locate the key record. Only after MAC passes, the key is active, and policy holds should principal/tenant/authorities be built from server-owned data.

Never try every key until a matching MAC is found. Never trust `X-Tenant-Id`, `X-Role`, or caller-supplied key metadata to grant permissions.

### 7.2. Migrating Signature Profiles Differs From Rotating Secrets

Key rotation may keep `HmacSHA256` unchanged. Signature migration may alter:

- MAC primitive, such as a profile introducing HMAC-SHA512.
- Canonical version or signed fields.
- Output encoding (Base64 vs. Base64URL).
- Key ID format and profile negotiation rules.

Every compatibility-breaking change needs a **versioned contract and golden vectors**. In a profile migration:

~~~text
legacy / v1-allowed → dual-capable → v2-required → v1-retired
~~~

This state is dictated by **server policy**. Once `v2-required`, a request with a bad V2 MAC **must not fall back to V1** even if a V1 MAC would succeed, and a revoked V1 key must never "resurrect" upon code rollback.

### 7.3. Stage 4 Task

Design a "valid MAC yet forbidden by policy" test to prove the security boundary genuinely exists. If a V1 test is rejected because the key does not exist or the timestamp expired, that test **does not prove** anti-downgrade.

## 8. Stage 5 — Gateway, URI, and HTTP Parser as Part of the Protocol

An external request may traverse TLS termination, a WAF, a reverse proxy, and a routing layer. Those layers can alter paths, queries, headers, or body representations.

~~~text
Client signs:  POST /public/v1/orders?mode=preview
Gateway sends: POST /orders?mode=preview
Handler:       orders.create
~~~

If the contract signs the **public raw path**, the verifier must have a trusted mechanism to verify that exact public target. Never rely on a client-declared `X-Original-URI` to "recover" the signed path. Gateways must strip/overwrite external metadata and secure internal service communication, or verify signatures at the gateway and forward a protected assertion.

### 8.1. Variants to Test

| Input | What to Detect |
| --- | --- |
| `/orders` vs. `/orders/` | Do trailing-slash aliases share the same policy? |
| `/public//v1/orders` | Which layer collapses double slashes? |
| `/orders/%2e%2e/admin` | Dot-segment decoding / path traversal |
| `/orders%2Fadmin` | Is encoded slash treated as segment or separator? |
| `/orders%252Fadmin` | Double decoding across hops |
| `a=1&b=2` vs. `b=2&a=1` | Query order in raw vs. canonical modes |
| `role=user&role=admin` | Duplicate parameter semantics |
| `q=hello+world` vs. `q=hello%20world` | Form encoding vs. raw query |
| Self-declared `X-Original-URI` header | Spoofing signed target |
| HTTP/2 `:path` over HTTP/1.1 | Request-target semantics across protocol translation |

Do not expect every malformed path to return 401. Containers or gateways may return **400/404 before the verifier**; what matters is **never entering a protected handler via an unguarded path** and never acting on a different resource than signed.

**Completion criterion:** run tests through a **real proxy or production-equivalent config**, not just calling the verifier with hand-built path strings.

## 9. Stage 6 — Level Up Security Testing Quality

Organize tests so **each failure proves exactly one thing**.

| Test Type | Fixed Preconditions | Changed Variable | Expectation |
| --- | --- | --- | --- |
| MAC path binding | Active key, valid timestamp, fresh nonce | Signed path A → actual B | MAC mismatch/reject |
| Body integrity | Exact original body, fresh nonce | Alter body bytes post-signing | Reject |
| Timestamp freshness | Valid MAC for test timestamp | T outside window | 401 freshness |
| Replay | First request claimed | Resend same nonce/MAC | 401 replay |
| Revocation | Valid MAC for revoked key | Key state active → revoked | 401 per policy |
| Authorization | Valid MAC, verified principal | Missing required authority | 403 |
| Store outage | Valid MAC, valid key/policy | Redis/key store down | 503/fail closed |
| Downgrade | Valid legacy/V1 MAC | Client state `v2-required` | 401 |

An HTTP 401 from a reused nonce **does not prove** the URI is signed; a 401 from a revoked key **does not prove** the HMAC primitive works; a 403 **does not prove** authentication ran if the security chain is misconfigured. Use **fixed clocks, fresh nonces, controlled key states, handler spies**, and internal audit reasons in your test harness.

### 9.1. High-Value Mutation Tests

Intentionally inject bugs **strictly in test environments**:

1. Omit path from canonical request.
2. Skip MAC check yet still assign principal.
3. Claim nonce before verifying signature.
4. Use Redis `GET` then `SET` instead of atomic claim.
5. Allow `legacy` when client is `v2-required`.
6. Trust client-sent `X-Original-URI` header.
7. Catch nonce store exceptions and return success.
8. Remove authorization on a protected route.

A sound test suite must turn **red** on every single mutation. If it stays green, existing tests fail to guard that invariant.

## 10. Stage 7 — Observability, Performance, and Incidents

The HMAC verifier often sits on the request **critical path**:

~~~text
HTTP parsing → body digest → key lookup → MAC verify
             → timestamp/nonce claim → Authentication
             → Authorization → Handler
~~~

Metrics worth measuring include key lookup p95/p99, nonce claim latency, input/body sizes, invalid signature rate, replay rejections, 401/403/503 counts, and protected-route filter coverage. Never benchmark `Mac.doFinal` inside one JVM to claim "HMAC is fast" and conclude production endpoints will be fast.

### 10.1. Metric Cardinality and Privacy

Use bounded labels:

~~~text
hmac_auth_requests_total{
  route="orders.create",
  profile="v1",
  outcome="rejected",
  reason="signature_invalid"
}
~~~

Never place raw nonces, full signatures, bodies, raw queries, unverified key IDs, self-declared tenant headers, or trace IDs in metric labels. They expose sensitive data and cause cardinality explosions. Internal failure logs should rely on controlled enums, correlation IDs, and strict access/retention controls.

### 10.2. Mini Runbook per Failure Mode

| Symptom | Investigation Actions | What Never to Do |
| --- | --- | --- |
| 401s spike after gateway deploy | Inspect canonical public path/query, golden vectors | Drop signed URI to reduce 401s |
| Invalid timestamps spike | Check UTC/NTP, client clock, queue delay | Widen window without replay review |
| Replay rejections spike | Check retry/nonce generator and audits | Disable nonce check |
| Revoked key still accepted | Check cache invalidation across all replicas | Extend revoked key without approval |
| Redis unavailable | Fail closed, restore store, monitor 503s | Catch errors and let requests proceed |
| Authn passes yet foreign tenant accessed | Check authorization and resource ownership | Treat key ID/client headers as full permissions |

When incidents impact customers, communicate **verified facts**, separate hypotheses from conclusions, never paste secrets/full MACs into emails/tickets, and never advise partners to turn off authentication. For suspected key compromise, verify recipients **out-of-band** to coordinate revocation/rotation.

## 11. Three Progressive Follow-On Projects

### Project A — Signed Read API (Foundations)

**Goal:** a read-only API requiring every request to carry a valid HMAC-V1 MAC.

**Deliverables:**

- Java client signer using dummy secrets in tests and a secret manager operationally.
- Spring MVC or WebFlux verifier implementing an explicit canonical request.
- Protected route `GET /signed-probe`, no side effects.
- Golden vectors and negative HTTP tests.

**Acceptance:** validly signed GET passes; missing/invalid MAC or tampered signed path/query fails; no route alias bypasses the filter. Redis is unnecessary at this stage, yet explicitly document **lack of replay protection**.

### Project B — Signed Write API With Replay Protection

**Goal:** protect a **simulated** resource-creation endpoint running across at least two replicas.

**Additions:**

- Timestamp + 128-bit nonce (CSPRNG, Base64URL per profile).
- Redis atomic claim with TTL and verified-identity scope.
- Business idempotency key independent of the nonce.
- Key rotation K1/K2 and revocation tests.
- Negative tests for fail-closed behavior, 401/403/503, and zero side effects.

**Acceptance:** two concurrent requests sharing a nonce yield at most one claim; newly nonced retries sharing an idempotency key create no duplicate resources; Redis unavailability never disables authentication.

### Project C — Production-Like HMAC Gateway Lab

**Goal:** prove the contract holds across proxies, multiple profiles/keys, and a simulated rollout.

**Additions:**

- Gateway rewrites public path to internal path.
- Tests for percent-encoding, duplicate headers, and forwarded-header spoofing.
- Client policy `dual-capable → v2-required`; V1 key revoked.
- Dashboards/alerts keyed on route/profile/reason enums.
- Canary running positive **and negative** probes.
- Tabletop incident: Redis outage or suspected shared-secret leak.

**Acceptance:** no legacy/V1 fallback violating policy; bypass routes caught; fail-closed verified; proof that rollbacks neither resurrect revoked keys nor purge nonce history.

> **Project progression rule:** advance to the next project only when the prior project's test suite genuinely **catches** at least one bug intentionally injected into a test fixture (e.g., skipping HMAC verification or claiming nonces before MAC).

## 12. Sample Four-Stage Learning Schedule

This is an **illustrative pacing guide**, not a fixed timeline or commitment; moving slower to collect solid evidence beats rushing by skipping tests.

| Stage | Focus | Reviewable Output | Exit Criterion |
| --- | --- | --- | --- |
| **1. Contract** | HMAC primitive, encoding, raw URI/body | HMAC-V1 spec + independent golden vectors | Bytes/MAC match across two implementations |
| **2. Integration** | Spring Security, route coverage, authn/authz | Signed read API + HTTP tests | Zero protected-route bypasses |
| **3. Distributed** | Timestamp, Redis nonces, rotation | Signed write API + race/TTL/revoke tests | Replay, revocation, store outages all fail closed |
| **4. Operations** | Gateway, canary, telemetry, incidents | E2E gateway lab + runbook/ADR | Security gates pass across tested replicas/regions |

Inside each stage, iterate with the loop:

~~~text
Write contract → Implement minimal slice → Create negative test
→ Inject one deliberate bug → Verify test detects bug
→ Fix → Record evidence → Review before expanding scope
~~~

Never treat feature speed as the sole metric. In authentication software, **proving exact behavior on invalid requests** is just as critical as the happy path.

## 13. Sample Definition of Done for the Final Lab

A lab system can be considered complete when:

### 13.1. Cryptographic Contract

- [ ] Secrets are independent byte arrays managed from a trusted source, with no hard-coded production credentials.
- [ ] Profile/version, canonical charset/separator, signed fields, body digest, and wire MAC encoding are documented.
- [ ] Independent **literal** golden vectors exist covering UTF-8, queries, and body bytes.
- [ ] Altering signed method/path/query/header/body per contract causes MAC mismatch.
- [ ] Signature parsing is bounded, rejecting malformed/duplicate/overlong headers.

### 13.2. Authentication and Authorization

- [ ] Key lookup assigns no identity before MAC; revoked/expired/profile-disallowed keys are rejected.
- [ ] HTTP security chain covers all protected routes, including aliases and HTTP methods.
- [ ] Principal/authorities come from the verified key record, never self-declared headers.
- [ ] Valid HMAC with missing permission → 403; zero side effects.
- [ ] Key/nonce/policy store unavailable → fail closed; no fallback to legacy schemes.

### 13.3. Replay and Distributed State

- [ ] Timestamp defines explicit window/format; nonces are signed and CSPRNG-generated.
- [ ] Nonce is claimed only after valid MAC; atomic claim on shared store.
- [ ] TTL covers the entire period a signed timestamp could still be accepted.
- [ ] Two replicas cannot both claim one nonce; failover/eviction assumptions verified.
- [ ] Nonce scopes properly to verified client/tenant and holds across key rotation per policy.
- [ ] Business idempotency is tested separately.

### 13.4. Operations

- [ ] Golden vectors and signed requests traverse a real gateway, including rewrites.
- [ ] Forged forwarded headers cannot substitute for the trusted public target.
- [ ] Canaries measure positive/negative outcomes for the right release/region.
- [ ] Metrics/logs never leak secrets, full MACs, nonces, or bodies, and avoid unbounded labels.
- [ ] Runbooks exist for revoke/rotate, replay incidents, store outages, and security-safe rollbacks.

**Hard stop:** if even **one** un-MAC'd request reaches a protected handler, a revoked key is accepted outside policy, a nonce replay causes side effects, or an unauthorized request executes, the lab **is not done**, even if every other test is green.

## 14. Synthesis Exercise: Write the Acceptance Matrix Before Coding

Assume:

- Client A holds keys K1 and K2, both mapped to verified principal A.
- K1 uses profile V1, K2 uses V2; A's current policy is `v2-required`.
- Request `POST /orders` is signed with nonce N1 within the timestamp window.
- Shared Redis nonce store spans two replicas.
- Client A holds `orders:read`, **not** `orders:create`.

Predict the outcome for each case:

| Scenario | Correct Prediction |
| --- | --- |
| Valid HMAC V1 with K1, fresh nonce | **401** per `v2-required` policy |
| Valid HMAC V2 with K2, fresh nonce, `POST /orders` | **403** insufficient permission |
| Valid HMAC V2 with K2, previously claimed nonce N1 | **401** replay if nonce checked before authorization |
| Valid HMAC V2 yet Redis cannot claim | **503** fail closed per illustrative HTTP contract |
| Reuse V2 MAC, alter path to `/admin` | **MAC mismatch** if path signed; may reject earlier at routing |
| Valid HMAC V2, has write grant, yet K2 just revoked | **401** per key lifecycle |
| Caller sends `X-Role: admin` while key record holds only read | **No privilege escalation**; authorization still returns 403 |

**Ordering note:** if an implementation runs authorization prior to replay claims, responses for unauthorized requests can differ in some combinations. The table reflects **verify MAC → freshness/nonce → Authentication → authorization**; align expected tests with your specific contract, yet **never let handlers execute before mandatory checks**.

### 14.1. Open Design Question

When migrating replay scope from `keyId + nonce` to `verifiedClientId + nonce` while rotating K1/K2, how would you:

1. Retain visibility of nonces already claimed in the old namespace until their signatures expire?
2. Prevent replays across the two namespaces during the transition window?
3. Concurrently test across two replicas/regions with fixtures?
4. Evaluate impacts on Redis memory, TTL, failover, and client retries?

There is no single configuration valid for every system. A strong answer details the **threat model, invariants, migration strategy, and test evidence**, rather than merely pointing to a single Redis command.

## 15. When to Learn Technologies Beyond Application-Specific HMAC

HMAC request signing is valuable for **server-to-server** models or clients holding shared secrets. It **does not replace** TLS, authorization, credential management, or other identity mechanisms.

| Next Topic | When to Learn It | Questions to Answer |
| --- | --- | --- |
| **HTTP Message Signatures** | Exploring structured/interoperable HTTP signing | How do signature base, covered components, key discovery, and profiles differ from custom HMAC? |
| **OAuth 2.0 / OpenID Connect** | Needing delegated access, user identity, or scopes | How do tokens, issuer/audience, and delegation differ from shared-secret request signing? |
| **mTLS and workload identity** | Service-to-service, mutual auth, managed workloads | Does connection identity replace request-content protection across proxies? |
| **API gateway security** | Multiple reverse proxies, edge auth, zero-trust boundaries | Who verifies, and who is trusted to issue assertions to backends? |
| **KMS/HSM, secret management** | Many keys/tenants, audits, revocation, rotation | What are secret lifetimes, access scopes, outage modes, and key hierarchies? |
| **Distributed consistency** | Replay state across replicas/regions | How do atomicity, replication lag, failover, and durability affect replays? |
| **Threat modeling / AppSec** | APIs handling sensitive or financial data | How are credential compromise, SSRF, request smuggling, parser ambiguity, and authz flaws tested? |

Useful foundational references to read next include **RFC 2104** (HMAC), **RFC 4231** (test vectors), **RFC 9110** (HTTP semantics), **RFC 3986** (URI), **RFC 9421** (HTTP Message Signatures), and **RFC 9530** (HTTP Digest Fields). Those documents **do not define** the exact canonical request of the lab's custom HMAC-V1 protocol; distinguish general-purpose standards from application contracts.

### 15.1. Architectural Comparison Before Choosing a Technology

Never pick HMAC simply because it seems "simpler than OAuth," or OAuth solely because it is "more popular." Draft a decision table:

- Is the caller a human, mobile app, browser, workload, or controlled server?
- Who holds the secret and can protect it? Are distinct secrets per client/tenant needed?
- Do you need **delegated authorization** or merely partner authentication?
- Do intermediate proxies mutate requests? To what degree is end-to-end integrity of method/path/body required?
- What level of replay protection, business idempotency, key rotation, and incident response is needed?
- Does a trusted standard/SDK already meet requirements without inventing custom canonicalization?

HMAC request signing can complement OAuth/mTLS depending on the threat model, yet **stacking mechanisms is not automatically safer** if trust boundaries and key ownership remain undefined.

## 16. Engineering Learning Log Template per Stage

To turn exercises into reviewable engineering capability, log each completed change:

~~~yaml
learning_stage: distributed-replay
artifact: signed-orders-lab
environment: staging
signature_profile: HMAC-V1
assumptions:
  timestamp_window_seconds: 300
  nonce_scope: verified-client
  nonce_store: shared-redis
checks:
  valid_signed_request: PASS
  invalid_mac_rejected: PASS
  nonce_not_claimed_on_invalid_mac: PASS
  two_replica_atomic_claim: PASS
  revoked_key_rejected: PASS
  insufficient_authority_403: PASS
  store_unavailable_fail_closed: PASS
  no_side_effect_on_rejection: PASS
evidence:
  - golden-vector-test-report
  - integration-test-report
  - gateway-probe-result
decision: READY_FOR_REVIEW
~~~

**This is a report-format example, not results from an executed test run.** In real practice, every `PASS` must link to actual test-run evidence, code/config versions, timestamps, and environments; never substitute a hand-filled table for testing. Never embed secrets, full signatures, raw bodies with real data, or production nonces into logs.

## 17. Self-Guided Checklist: Where to Start Today?

If you just finished the theory, tackle **Stage 1**: draft a one-page contract and verify an independent HMAC vector. If you already have a REST API and working filter, add **negative integration tests** for missing/invalid MACs and denied permissions. If tests pass in one JVM while deployments run multiple pods, move next to **two-replica Redis atomic nonce tests** and key-revocation cache invalidation.

If your API is already live behind a gateway, prioritize **trusted public path** tests, percent-encoding variants, and route coverage. Once technical gates are met, the highest-value next step is usually **verifiable operations**: proper-cardinality dashboards, canaries with negative probes, incident communications, and security-preserving rollbacks.

### 17.1. Closing Questions Before Claiming "HMAC Mastery"

- When a secret leaks, can you revoke that exact key without breaking the entire tenant?
- When Redis fails, can any code path let a request skip nonce checking?
- When a proxy rewrites paths, do you know **which bytes are signed** and **which handler runs**?
- When clients upgrade V1 → V2, do tests prove downgrades are blocked?
- When HMAC passes yet the caller lacks permission, do assertions verify 403 and zero side effects?
- When two requests hit two replicas concurrently, do you have evidence a nonce is claimed at most once?
- When a deploy causes 401s to drop unusually, have you checked whether the authentication filter was bypassed?

**Any question you cannot answer with clear tests, traces, and policies defines your exact next topic to study.**

## 18. Conclusion

After HMAC request authentication, the most effective next step is shifting from **memorizing cryptographic APIs** to **proving security invariants across the entire HTTP request lifecycle**. Progress step by step from **bytes and golden vectors → Spring Security → replay/key lifecycles → proxies/gateways → security testing → operations/incident response**, leaving a reviewable artifact at each stage.

A sound system does not just sign valid requests—it **refuses to accept requests that are tampered, replayed, using revoked keys, violating profiles, or lacking permissions**, even through rollouts, failovers, and migrations. Once you can **explain, implement, deliberately try to break with tests, and safely recover** those guarantees, your HMAC knowledge has matured into real-world authentication engineering capability.
