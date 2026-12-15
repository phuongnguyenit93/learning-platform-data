# Documenting Decisions When Designing an HMAC HTTP Request Authentication System

## 1. The Problem: Secure Design Requires Memory and Evidence

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client computes an HMAC signature using a **shared secret** over a **canonical request**. The signing contract can include method, URI/query, signed headers, and body or body digest. The backend or gateway must select the right secret by key ID, verify the MAC, enforce timestamp/nonce anti-replay, handle key rotation, and **separate authentication from authorization**.

These choices are far more than a few lines of Java code. Questions like "should the server sign the original URL or the post-proxy-rewrite URL?", "are nonces scoped by key ID or client ID?", and "when the nonce store fails, should requests proceed?" directly govern the **correctness and security** of the protocol. If a decision lives only in someone's head or a buried chat thread, another team might alter it without understanding why the original rule existed.

**Documenting decisions** means creating, reviewing, and maintaining a set of **Architecture Decision Records (ADRs)** alongside the corresponding contracts and evidence. A good ADR answers: *What did we decide, in what context, which alternatives were considered, why was this option chosen, what are the trade-offs, and how do we verify it still holds?*

This lesson belongs to the **HMAC System Design** chapter and focuses on capturing security decisions so client teams, gateway teams, Spring Security engineers, SREs, and security reviewers share one unified understanding of the system.

After this lesson, learners can:

- Identify architectural decisions **worthy of an ADR**, distinct from minor implementation details.
- Write ADRs covering context, constraints, options, rationale, consequences, security impact, and revisit triggers.
- Use **canonical byte contracts and golden test vectors** as executable proof rather than slogans like "sign requests."
- Document decisions covering trust boundaries, key registry/rotation, replay stores, error semantics, and authorization.
- Trace decisions to JUnit tests, `MockMvc`, `WebTestClient`, gateway E2E tests, monitoring, and runbooks.
- Govern proposal, approval, superseding, and retirement of decisions as the system evolves.
- Keep shared secrets, raw signatures, and sensitive data out of design documents.

## 2. Why Does HMAC Require Explicit Documented Decisions?

HMAC-SHA-256 can be implemented mathematically accurately while request verification still fails because **both sides disagree on what constitutes the same request**.

Example:

```text
Client signs:
  POST /public-api/orders?b=2&a=1

Gateway rewrites:
  POST /internal/orders?b=2&a=1

Backend reads the rewritten URI to recompute HMAC.
Result: signature mismatch even though client and server hold the right secret.
```

Someone might suggest "dropping the path from the signature to stop the error"; another adds an `X-Original-URI` header that the backend trusts unconditionally. Both quick fixes can weaken the binding between **the signed action** and **the executed action**.

An ADR must specify:

1. Which **trust boundary** is authorized to construct the canonical request?
2. Which representation of URI/headers/body is protected?
3. Which intermediaries may rewrite? Does rewriting happen before or after verification?
4. If a client sends spoofed forwarded headers, who strips or validates them?
5. Are out-of-contract requests rejected at the gateway or the backend?
6. Which test suite proves the decision still holds after proxy upgrades?

With an ADR and linked tests, implementers do not have to guess. They can still propose changes, yet doing so becomes a **new risk-assessed decision** rather than a "harmless refactor."

## 3. Distinguishing ADR, Specification, Runbook, Threat Model, and Code

| Artifact | Question Answered | Example in HMAC | Should Not Substitute For |
| --- | --- | --- | --- |
| **ADR** | *Why was this approach chosen over alternatives?* | Why verify prior to gateway rewrite | Byte-level canonical specification |
| **Protocol/specification** | *What exact bytes and responses are required?* | Signed header order, UTF-8, LF, body digest | ADR rationale and trade-offs |
| **Threat model** | *Who can attack, and what goals need protection?* | Replay, key confusion, request-target mismatch | Approved architectural decision |
| **Test vectors/contract tests** | *Does the implementation obey the spec?* | Canonical hex, HMAC bytes, expected statuses | Operational/cost evaluation |
| **Code/config** | *What does the system currently execute?* | Java `AuthenticationProvider`, gateway routes | Rationale behind the chosen architecture |
| **Runbook** | *During operations/incidents, what happens and who acts?* | Key revocation, fail-closed nonce outage, rollback | Protocol specification |
| **Change/incident record** | *When did someone change what, and what happened?* | Secret A cutoff, replay incident | Long-term target architecture |

A sentence saying "HMAC signs the query string" in an ADR is **not enough** to build a signer. The spec must state literally: raw vs. decoded query, ordering and duplicate handling, and exact percent-encoding rules.

Conversely, Java source code computing a MAC **does not explain** why the team chose raw URL signing over sorted queries; reviewers need both artifacts.

## 4. When Does a Decision Deserve an ADR?

A change warrants an ADR if it:

- Affects a **security boundary**, client identity, permission scope, or signed data.
- Changes a protocol across **multiple systems/partners** with compatibility cost.
- Involves multiple viable options carrying clear trade-offs in security, latency, or availability.
- Is hard to reverse once SDKs or credentials are distributed.
- Could introduce **downgrade**, replay, key confusion, or bypass risks if misunderstood operationally.
- Requires coordination across gateways, backends, secret management, and multiple deployment regions.
- Requires auditability, security sign-off, or compliance evidence under organizational policy.

Renaming a Java variable or splitting internal helper classes usually **needs no dedicated ADR** if contracts and trust boundaries stay unchanged. However, a small refactor-looking tweak—such as switching from `getRequestURI()` to `getServletPath()` inside the canonicalizer—can alter signed bytes and **demands ADR/spec review**.

**Rule of thumb:** If a new teammate asks "Why didn't we do it the simpler way?" and the answer involves long-term risk, document the decision.

## 5. Minimum Structure of a Security ADR

An ADR can be brief, yet must be **testable**:

| Field | What to Record | Common Pitfall |
| --- | --- | --- |
| **ID / title** | Stable identifier, one clear decision | Stuffing everything about HMAC into one ADR |
| **Status** | Proposed, Accepted, Superseded, Rejected... | Unclear whether decision is active |
| **Date, owners, reviewers** | Who is accountable and who approved | Listing only one author who left the team |
| **Context / problem** | System, requirements, triggering event | Generic statement "to improve security" |
| **Constraints & assumptions** | HTTPS, API gateway, clients/platforms, SLAs | Hidden assumptions causing rapid staleness |
| **Options considered** | Viable alternatives with trade-offs | Describing only the winning option |
| **Decision** | Unambiguous declarative statement | "May use A or B" |
| **Rationale** | Why option A wins against the threat model | "Because the team prefers A" |
| **Consequences** | Gains, costs, residual risks | Listing only positives |
| **Enforcement/verification** | Tests, metrics, config gates, acceptance criteria | No way to tell if code drifted from decision |
| **Rollout/reversal** | Versioning, canary, policy-compliant rollback | "Rollback if broken" without explaining how |
| **Revisit triggers/links** | When to re-evaluate, linked specs/tests/runbooks | ADR frozen while infrastructure changed |

Security ADRs must explicitly record **accepted risks**, approvers, and expiration/review dates; never write "risk accepted" lacking an owner, rationale, or review date.

## 6. ADR Lifecycle: Decisions Are Not Forever Immutable

```mermaid
flowchart LR
    P["PROPOSED\nunder review"] --> A["ACCEPTED\napproved"]
    P --> R["REJECTED\nnot selected"]
    A --> I["IMPLEMENTED\nevidence in place"]
    I --> S["SUPERSEDED\nreplaced by new ADR"]
    A --> S
    I -. "revisit trigger" .-> P2["NEW PROPOSAL\nre-evaluation"]
    P2 --> S
```

Statuses follow **organizational convention**; there is no single mandatory label set for all projects. If distinguishing `Accepted` from `Implemented`, clarify:

- `Accepted`: architecture approved; production compliance not yet guaranteed.
- `Implemented`: code/config and **test/deployment evidence** verify compliance.
- `Superseded`: old decision replaced by a newer ADR with back-links.
- `Rejected`: evaluated and declined; rationale preserved to prevent rehashing.

Never **silently edit** an accepted ADR to turn an old decision into a new one. For changes carrying security or compatibility impact, author a new ADR with `Supersedes: ADR-...` and link back from the older ADR. Typo fixes or non-substantive clarifications can follow normal review.

**Practical reminder:** ADR status is not a runtime feature flag. The backend accepts v2 only after code and policy deploy; changing `Status: Accepted` in Markdown does not change the verifier.

## 7. Minimum Decision Catalog for an HMAC System

Rather than one 40-page monolith ADR, maintain a **decision catalog** tracking dependencies:

| Illustrative ID | Decision | Questions to Settle | Evidence |
| --- | --- | --- | --- |
| ADR-001 | Canonical request contract | Raw URI? Which headers? Body bytes? Encoding? | Golden vectors + contract tests |
| ADR-002 | HMAC verification placement | Gateway pre-rewrite or backend? | Gateway E2E + trust boundary diagram |
| ADR-003 | Key registry & secret storage | Where do Key ID, state, `secretRef` live? | Rotation/revocation tests |
| ADR-004 | Timestamp & nonce scope | Window, TTL, atomicity, multi-region? | Replay/concurrency/failover tests |
| ADR-005 | Suite/algorithm agility | HmacSHA256? Supported versions? Cutoff? | Negative downgrade vectors |
| ADR-006 | Authentication → authorization | Where do principal/tenant/authorities come from? | 401/403 and cross-tenant tests |
| ADR-007 | Error semantics & fail closed | How does bad MAC differ from dependency outage? | Fault injection, response assertions |
| ADR-008 | Client SDK contract/migration | Version negotiation, retries, compatibility? | Consumer/provider contract tests |
| ADR-009 | Observability & auditing | What is logged, redaction, privacy, labels? | Audit schema/redaction tests |
| ADR-010 | Operations/incident & rollback | What happens if nonce store fails or secret leaks? | Runbook exercises |

These are **illustrative ADR IDs** for teaching, not claims that any actual repository uses them. Real projects assign IDs and paths per local conventions.

ADRs depend on one another: verifying at the gateway (ADR-002) determines the URI in ADR-001; global nonce rules (ADR-004) constrain auth placement and failovers; secret rotation (ADR-003) affects migrations (ADR-008). Whenever one link changes, review connected links.

## 8. Documenting the Canonical Request at Byte Level, Not Just Conceptually

HMAC signatures protect the **exact bytes of the canonical request**. This decision typically has the broadest impact on client/server interoperability.

Illustrative **HMAC-REQ-V2** contract using:

- `X-Hmac-Version: hmac-req-v2`, bound by domain prefix line `HMAC-REQ-V2` and exact header matching.
- Uppercase method per HTTP contract; changing `POST` to `PUT` changes signed data.
- Raw external path/query **at the boundary chosen in the gateway ADR**, without silent sorting or query decoding.
- Lowercase header names, non-duplicate, syntax/value-validated, in a fixed order.
- `X-Key-Id`, `X-Nonce`, `X-Timestamp`, and body digest all signed.
- `X-Content-SHA256` as lowercase hex SHA-256 of **exact body bytes**, not a re-serialized JSON object.
- Full **32-byte** `HmacSHA256` output, standard padded Base64 in `X-Signature`.

Example canonical bytes viewed as UTF-8 text, joined by LF `0x0A`, **no trailing LF**:

```text
HMAC-REQ-V2
POST
/integrations/orders?source=partner
content-type:application/json
x-content-sha256:<64-lowercase-hex>
x-key-id:partner-orders-2026b
x-nonce:nonce-example-000001
x-timestamp:2026-11-28T03:15:00Z
```

When writing the ADR, do not paste this example and stop. Also document:

| Decision Point | Clarifying Questions |
| --- | --- |
| URI/query | Raw or normalized? Percent-encoding hex case? Query order/duplicates? |
| Headers | Case-insensitive names, how are OWS and duplicate values handled? |
| `Content-Type` | Exact signed media type or optional charset parameters? |
| Body | Hash bytes pre/post `Content-Encoding`? Size caps? |
| Timestamp | ISO-8601 UTC or epoch? Precision, skew, inclusive boundaries? |
| Nonce | Charset, entropy, uniqueness scope, TTL, atomicity? |
| Key ID | Signed? Single-valued? Key registry version/cutoff? |
| Signature | Base64 or base64url? Padding, full/truncated MAC, validation? |
| Version | Supported/cutoff versions, downgrade behavior? |
| HTTP transport | HTTP/1.1/2/3 and which proxy transforms are permitted? |

**The ADR answers why** this contract was chosen; the **protocol spec** nails down exact byte construction so independent implementations match. Golden vectors prove client and server conform to the spec.

## 9. Recording Rejected Options to Prevent Future "Quick Fixes"

A strong `Options considered` section looks like:

| URI Signing Option | Advantages | Risks / Costs | Example Decision |
| --- | --- | --- | --- |
| Raw external request-target, verify at edge pre-rewrite | Binds exact action sent by client | Gateway hosts verifier/registry and anti-replay | **Chosen** when edge is trust boundary |
| Raw external request-target, verify at backend via trusted forwarding | Auth logic stays centralized in Spring | Demands airtight protection of forwarded target | Viable if design is trustworthy |
| Post-gateway-rewrite URI, client knows internal path | Easy for backend to recompute | Leaks internal routes, couples SDK to gateway | Declined for public integrations |
| Omit URI from MAC | Fewer rewrite mismatches | Unbinds target; risks cross-route signature reuse | **Rejected** |
| Try multiple URI normalizations until MAC matches | "Compatible" across clients | Expands valid request set; obscures audits | **Rejected** |

Never turn rejected options into "special-case exceptions" without writing a new ADR. Record explicitly **what invalidates the original assumptions**: for instance, moving HMAC verification from gateway to backend or introducing a new rewriting proxy.

## 10. Key ID, Secret, and Rotation Decisions Need an Audit Trail

An HMAC system may store multiple key versions per verified client:

```text
clientId: partner-orders
tenant: tenant-a

keyId=partner-orders-2026a
  suite=HmacSHA256, state=RETIRING, acceptedUntil=T

keyId=partner-orders-2026b
  suite=HmacSHA256, state=ACTIVE, acceptedUntil=T2
```

A key-lifecycle ADR should lock down:

1. **Key ID is a lookup hint**, not a credential itself. Only the trusted registry maps key IDs to clients/tenants.
2. Each key version points to a **distinct secret**, with explicit algorithm suite, state, and validity window.
3. Verifiers try **exactly one key** matching the validated ID; never fall back across other secrets on MAC mismatch.
4. `PREPARED`/`REVOKED` never authenticate; `RETIRING` succeeds only before its approved cutoff.
5. Shared secrets live in a secret manager/HSM or access-controlled storage; never hard-coded in Java, images, logs, or public SDKs.
6. The clock governing cutoffs is the **server clock**, never a client-supplied timestamp.
7. Caching must define revocation semantics so pods cannot honor revoked keys indefinitely.

**Decision records must never contain raw secrets.** Record only dummy `secretRef` paths or storage classes alongside provisioning/rotation policies. Real cryptographic material stays inside access-controlled credential stores.

Changing a secret **differs** from changing a canonical contract or algorithm; if all three change together, document their relationship and migration sequence so testers know which axis failed.

## 11. Anti-Replay Is a Consistency Decision

Timestamps bound signature lifetime; nonces prevent **reusing the same signed message** within that window. When HMAC requests hit multiple instances or regions, pod-local nonce memory fails global uniqueness.

The ADR must state a testable **replay invariant**, such as:

> For every `(verifiedClientId, nonce)` across the entire timestamp acceptance window, at most one HMAC-verified request may claim successfully across all permitted ingress points.

Accompanying decisions:

| Aspect | Illustrative Decision | Testable Consequence |
| --- | --- | --- |
| Nonce scope | `verifiedClientId + nonce`, not implicitly split by key version | Replays across key rotation remain blocked |
| Store | Shared atomic store with `insert-if-absent` | Two concurrent requests yield at most one winner |
| TTL | Computed from signed timestamp + allowed skew + safety margin | Marker never vanishes while request stays valid |
| Clock | Server time, explicit skew bounds | Boundary tests around expiry |
| Failures | Store unavailable → **fail closed** | Zero side effects on timeout |
| Failover | Required multi-region consistency | Never accept in both A and B after split-brain |
| Order | MAC/key status verified before nonce claim | Bad-MAC requests cannot burn client nonces |

Under `abs(serverNow - signedTimestamp) <= allowedSkew`, markers must persist until the timestamp ceases to be accepted. When TTL starts at **first claim**, retention may need nearly **`2 × allowedSkew + margin`** if the initial request arrives early and the replay arrives late. Exact formulas depend on contract details (inclusive/exclusive boundaries, asymmetric skew, clock drift).

Writing "Redis stores nonces for 5 minutes" without a replay invariant is **insufficient**. Normal single-node Redis operation also fails to prove multi-region atomicity: failovers or async replication can drop or split markers. The ADR must specify consistency architecture, failure modes, and mitigations.

## 12. Deciding Between Gateway and Backend Verification

```mermaid
flowchart LR
    C["Client signer"] --> E["Public gateway\nTLS + routing"]
    E --> R["Reverse proxy / internal network"]
    R --> S["Spring MVC/WebFlux service"]
    S --> A["Authorization + business handler"]
    K["Trusted key registry"] -. "key/policy" .-> E
    N["Atomic nonce store"] -. "freshness" .-> E
```

The diagram shows **gateway verification**. Choosing this option requires the ADR to establish:

- The gateway verifies HMAC **before** rewriting any canonical request component.
- The gateway checks key status, signature, timestamp, and nonce claim prior to forwarding to the backend.
- The backend **rejects** Internet-originated `X-Verified-Client` headers; the gateway strips external identity headers.
- The gateway passes minimal verified identity/authorities over an **authenticated, tamper-resistant internal channel**, such as policy-enforced mTLS or signed internal assertions.
- The backend still enforces **authorization/tenant ownership** and blocks public paths bypassing the gateway.
- Controls cover gateway outages, region failovers, internal route bypasses, and any service accepting traffic off-edge.

If choosing **backend verification**, the ADR must explain how the backend receives exact external path/query and signed headers past proxies without trusting caller-sent `X-Original-URI` or `X-Forwarded-*`. Options include gateway-scrubbed, internally protected trusted forwarding metadata, or signing the exact representation the backend receives.

**Never let two layers both claim authority** while running divergent canonical contracts. Defense-in-depth can exist, yet each layer's role and principal-creation prerequisites must be explicitly documented.

## 13. Documenting Spring Security and Authorization Decisions

HMAC provides **authentication**. It proves a request came from a holder of an active key version's secret and conforms to contract; it **does not grant permissions**.

A security ADR should specify:

1. Post-MAC key-registry lookup supplies `verifiedClientId` and tenant mapping.
2. Spring MVC uses `OncePerRequestFilter`/`AuthenticationManager`/`AuthenticationProvider` wired into the actual security chain; WebFlux uses `AuthenticationWebFilter`/`ReactiveAuthenticationManager`.
3. An authenticated `Authentication` is created only after signature, key status, timestamp, and nonce claim all pass.
4. Authorities come from **server policy**; never read permissions from unsigned headers like `X-Roles`.
5. Controllers/services enforce permissions like `ORDER_CREATE` and resource ownership prior to side effects.
6. Rotating from key A to B **does not automatically alter** principal/permissions unless registry/policy dictates otherwise.

Illustrative decision table:

| Request | Authentication | Authorization | Typical HTTP |
| --- | --- | --- | --- |
| Nonexistent Key ID | Failed | Not run | `401` |
| Bad MAC or nonce replay | Failed | Not run | `401` |
| Revoked key despite mathematically valid MAC | Failed | Not run | `401` |
| Valid MAC, missing `ORDER_CREATE` | Succeeded | Denied | `403` |
| Valid MAC, cross-tenant request | Succeeded | Denied or hidden per policy | `403`/`404` |
| Valid MAC, valid role and ownership | Succeeded | Succeeded | Appropriate business code |

Statuses illustrate API contracts; malformed header syntax can be rejected with `400` by the HTTP parser pre-authn. `401` must include a `WWW-Authenticate` challenge matching the API's published scheme, never emitting `Bearer` on an HMAC-only endpoint.

**The ADR must assign ownership** for `401` vs. `403`. If a filter emits `403` for bad MACs, operators may misdiagnose authorization errors and broaden permissions instead of fixing the signer.

## 14. Documenting Infrastructure Failures and Fail-Closed Behavior

An HMAC system depends on a **credential registry/secret manager**, **crypto provider**, and **nonce store**. Their availability is part of security design, not just a downstream SRE concern.

| Failure | Safe Reaction | Never Do |
| --- | --- | --- |
| Secret provider unavailable | Fail closed, appropriate server error, typically `503` | Use hardcoded fallback secrets |
| Key registry lookup timeout | Create no principal | Loop over cached keys or trust client ID |
| Nonce store timeout/unknown commit | Block business execution | `onErrorReturn(true)` or skip nonce check |
| Crypto provider error | Do not treat signature as valid | Return `200` to protect SLA |
| Gateway cannot verify | Block or isolate route per runbook | Forward client-supplied "verified" header |
| Policy cache unsure of revocation | Restrict/fail closed per threat model | Keep verifying revoked keys indefinitely |

The ADR must document **how credential errors differ from infrastructure errors**, since they govern client retries. A bad MAC cannot be fixed by blind retries; key-store outages require backoff, monitoring, and idempotency.

In WebFlux, every async step must compose into the reactive chain **before** the handler executes. Never call `block()` on the event loop, nor call `subscribe()` manually while letting downstream run. In Servlet, manage filters/`SecurityContext` properly across async dispatches and exceptions.

## 15. Reusable Markdown ADR Template

Below is a **document template** containing no real secrets or mandatory project paths:

```markdown
# ADR-XXX: <One Clear Decision>

- Status: Proposed | Accepted | Implemented | Superseded
- Date (UTC): YYYY-MM-DD
- Owners: <accountable role/team>
- Reviewers: <Security, API, SDK, SRE, ...>
- Scope: <services, endpoints, clients, environments>
- Supersedes / Superseded by: <ADR IDs if applicable>

## Context
State problem, threat model, constraints, and trigger event.

## Decision drivers
- Security properties to uphold
- Compatibility/client constraints
- Performance, availability, operating cost

## Options considered
| Option | Benefits | Risks/costs |
| --- | --- | --- |
| A | ... | ... |
| B | ... | ... |

## Decision
Selected option and non-negotiable invariants.

## Rationale
Why this option wins against security and operational goals.

## Consequences and residual risks
- Benefits, downsides, new dependencies
- Failure modes, mitigations, risk owner

## Enforcement and evidence
- Protocol spec / golden vectors
- Unit, integration, E2E, chaos tests
- Runtime config, metrics, audits, runbooks

## Rollout, rollback, revisit triggers
- Approvers, canary/cutoff, stop conditions
- Triggers requiring a superseding ADR

## References
- Threat-model ID, spec ID, test suite, runbook, related ADRs
```

**Never copy this template and treat it as "secure process" while leaving sections at `...`.** An accepted ADR needs concrete decisions, assigned verification evidence/plans, and real system constraints.

## 16. Complete ADR Example: Verifying at Gateway Before Rewrite

This is a **hypothetical scenario** illustrating the reasoning structure, not a description of an existing deployment:

```markdown
# ADR-002: Verify HMAC at public gateway prior to route rewrite

- Status: Accepted
- Date (UTC): 2026-11-28
- Owners: API Platform + Security Architecture
- Reviewers: Client SDK, Backend, SRE
- Scope: /public-api/integrations/*, production ingress
- Related: ADR-001 canonical request; ADR-004 replay store

## Context
Clients sign the external raw request-target. Gateway rewrites:
/public-api/integrations/orders -> /internal/orders.
Backend cannot safely deduce the external target merely from
the rewritten URI or a caller-sent X-Original-URI header.

## Decision drivers
- Signature must bind the exact operation sent by the client
- Block spoofed identity headers
- Prevent direct backend bypass
- Support HTTP/1.1 and HTTP/2

## Options considered
1. Verify at gateway before rewrite
   + Has exact external target
   - Gateway requires key registry, anti-replay, and on-call support
2. Verify at backend via trusted forwarded target
   + Auth logic stays centralized in Spring
   - Requires airtight protection of forwarding semantics
3. Omit path/query from HMAC
   - Rejected: loses operation binding

## Decision
Gateway verifies HMAC prior to rewrite, checking key status,
timestamp, and atomic nonce claim. Only on pass does the gateway
forward minimal identity over an authenticated internal channel.
Gateway strips all incoming X-Verified-Client and Internet-facing
identity headers. Backend denies direct public traffic and still
enforces authorization and tenant ownership.

## Consequences and residual risks
- Increases operational footprint of edge/auth tier
- Gateway outage blocks API authentication
- Internal assertions require appropriate TTL and context binding
- Backend routes must never bypass the gateway

## Enforcement and evidence
- Golden HMAC vectors for external URI/query
- E2E: signed external path -> rewrite -> right principal
- E2E: forged X-Verified-Client -> rejected
- E2E: direct backend call -> blocked
- Concurrent replay across gateway instances -> at most 1 accept
- Fail-closed when key registry/nonce store unavailable

## Rollout and revisit triggers
- Canary on one cohort; rollback only when policy permits
- Revisit if API moves to backend-direct authentication
  or adds an ingress bypassing the gateway
```

### 16.1. Why This Example Beats "Gateway Handles Auth"

It pins down **trust boundaries**, signed data, ordering relative to rewrites, internal identity transport, and mandatory blocked paths. It also owns the costs: added gateway dependencies and operational ownership.

Writing only "Gateway handles auth for speed" risks backend teams trusting Internet-sent `X-Verified-Client` headers, opening an authentication bypass. Complete ADRs drive **negative tests** for spoofed identities and direct backend access.

### 16.2. Don't Forget Domain Separation for Internal Assertions

If the gateway passes signed internal assertions to the backend, that is a **separate protocol**: specify issuer/audience, expiry, signature/key lifecycle, scope/route/request binding, and replay protection as needed. Never reuse a partner's HTTP shared secret to sign internal assertions. The gateway ADR must reference the assertion design instead of waving at "trusted internal headers."

## 17. Second ADR Example: Shared Nonces and Fail-Closed Behavior

A summarized companion ADR:

```markdown
# ADR-004: Atomic nonce claim scoped to verified client

- Status: Accepted
- Scope: all side-effecting HMAC requests
- Related: ADR-001 canonical signed timestamp/nonce,
           ADR-002 location of verification

## Context
API runs multiple gateway instances with two key versions
co-ACTIVE/RETIRING during secret rotation.

## Options considered
A. Per-instance in-memory nonce set
   - Rejected: requests hitting another instance can replay
B. Shared atomic insert-if-absent store
   - Chosen: guarantees single winning claim in scope
C. Timestamp only
   - Rejected: does not block replays inside skew window

## Decision
Nonce scope = (verifiedClientId, signedNonce), not split
by keyId by default. Claim only after HMAC/key status pass.
Claim atomically with TTL covering full freshness window.
Store error/timeout -> fail closed, handler never executes.

## Consequences
Nonce-store latency, availability, and consistency become
part of authentication SLOs.

## Evidence
JUnit + integration replay tests; 2-instance concurrency test;
cross-key rotation test; TTL boundary; store failover tests;
MockMvc/WebTestClient negative and positive controls.
```

**Note:** a shared store satisfies global uniqueness only if the actual architecture delivers required consistency. If active-active regions use unsynchronized stores, add routing affinity, a consistent single claim point, or ingress constraints so two regions cannot both accept the same nonce. Saying "use Redis" proves nothing on its own.

## 18. Turning ADRs Into Contract Tests and Golden Vectors

An ADR accepting a canonicalization scheme must materialize into a **testable contract**. Example per-case fixture:

```yaml
caseId: hmac-req-v2-post-valid
contract: HMAC-REQ-V2
method: POST
rawTarget: /integrations/orders?source=partner
headers:
  Content-Type: application/json
  X-Hmac-Version: hmac-req-v2
  X-Key-Id: partner-orders-2026b
  X-Timestamp: "2026-11-28T03:15:00Z"
  X-Nonce: nonce-example-000001
bodyUtf8: '{"orderId":"O-17"}'
bodyDigestEncoding: lowercase-hex-sha256
canonicalBytesHex: "<compute-from-reviewed-golden-vector>"
expectedMacHex: "<compute-using-test-only-secret>"
expectedResult: AUTHENTICATED
```

The `<...>` entries are **fixture template placeholders**, not computed golden vectors. Production-quality fixtures hold concrete bytes, fixed-length dummy keys, independently computed expected MACs, and tests asserting exact canonical bytes. Never store real shared secrets in repositories.

### 18.1. Decision-Driven Mutation Matrix

| Mutation | Rule in ADR/Spec | Test Result |
| --- | --- | --- |
| `X-Key-Id` altered after signing | Key ID is MAC-protected | `401` |
| `X-Timestamp` altered after signing | Timestamp is MAC-protected | `401` |
| `X-Nonce` altered or reused | Nonce is signed and atomically claimed | `401` |
| Method `POST` → `PUT` | Method is in canonical string | `401` |
| Raw query reordered | Contract signs raw query | `401` when keeping old signature |
| Body changed by one byte, old digest/MAC | Digest over exact body bytes | `401` |
| Header name casing changed | Canonical field names lowercase | MAC unchanged if semantics unchanged |
| Duplicate key ID/nonce | Single-valued credential contract | Ambiguity rejected |
| Gateway rewrites post-edge-verify | Verify pre-rewrite, protected assertion | Authenticated identity preserved |
| Self-declared `X-Verified-Client` | Scrubbed at gateway | Cannot spoof principal |
| Revoked key with valid MAC | Lifecycle policy overrides MAC match | `401` |
| Nonce store outage | Fail closed | Server error, zero side effects |
| Valid HMAC lacking authority | Authentication ≠ authorization | `403` |

**Positive controls are crucial:** a test asserting "mutated timestamp → `401`" can pass falsely if the baseline request never passed auth due to a broken test clock. Verify the baseline succeeds with `Clock.fixed`, active test key, fresh nonce, and proper grants **before** testing mutations.

## 19. Java Example: Turning the Contract Into Independent Checks

A compact helper can verify golden canonical values without booting a Spring context. For illustrative v2, signed header names sit in a fixed order:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacDecisionContract {
    private HmacDecisionContract() {}

    public static byte[] canonicalPost(
            String rawTarget,
            String keyId,
            String timestamp,
            String nonce,
            byte[] exactBodyBytes) throws Exception {
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(exactBodyBytes);
        String canonical = String.join("\n",
                "HMAC-REQ-V2",
                "POST",
                rawTarget,
                "content-type:application/json",
                "x-content-sha256:" + HexFormat.of().formatHex(bodyHash),
                "x-key-id:" + keyId,
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static String signForTest(
            byte[] testSecret, byte[] canonical) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
        return Base64.getEncoder().encodeToString(mac.doFinal(canonical));
    }

    public static boolean verifyMacForTest(
            byte[] testSecret, byte[] canonical,
            String signatureBase64) throws Exception {
        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false; // Reject malformed signature encodings.
        }
        if (received.length != 32) return false; // Full HMAC-SHA-256.

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
        byte[] expected = mac.doFinal(canonical);
        return MessageDigest.isEqual(expected, received);
    }
}
```

This code **illustrates v2 JSON POST only**, not a production canonicalizer. `verifyMacForTest` rejects bad Base64 and non-32-byte tags, then compares MAC bytes via `MessageDigest.isEqual` rather than `String.equals`; production still needs strict canonical encoding rules and HTTP-boundary header limits. The sample does not validate raw targets, duplicate/malformed HTTP headers, timestamp windows, body sizes, key states, or nonce uniqueness; inputs must pass a strict parser first. In production, never accept client-sent `canonical` strings and never use hardcoded test keys as real credentials.

JUnit 5 example verifying a byte-level property mandated by the spec:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class CanonicalDecisionTest {
    private static final byte[] BODY =
            "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);

    @Test
    void canonicalBytesAreDeterministic() throws Exception {
        byte[] a = HmacDecisionContract.canonicalPost(
                "/integrations/orders?source=partner",
                "partner-orders-2026b",
                "2026-11-28T03:15:00Z",
                "nonce-example-000001",
                BODY);
        byte[] b = HmacDecisionContract.canonicalPost(
                "/integrations/orders?source=partner",
                "partner-orders-2026b",
                "2026-11-28T03:15:00Z",
                "nonce-example-000001",
                BODY);
        assertArrayEquals(a, b);
    }

    @Test
    void changingSignedKeyIdChangesCanonicalBytes() throws Exception {
        byte[] a = HmacDecisionContract.canonicalPost(
                "/integrations/orders", "key-a",
                "2026-11-28T03:15:00Z", "nonce-1234567890123456", BODY);
        byte[] b = HmacDecisionContract.canonicalPost(
                "/integrations/orders", "key-b",
                "2026-11-28T03:15:00Z", "nonce-1234567890123456", BODY);
        assertFalse(Arrays.equals(a, b));
    }
}
```

These two tests prove only **byte properties** of the helper; they **do not** prove the parser or server never skips signature checks. Proving the architectural decision requires independent tests against expected vectors plus integration tests driving real HTTP requests through the security chain.

## 20. From ADR to Spring MVC, WebFlux, and Gateway E2E

A traceability matrix shows reviewers where proof resides:

| Decision | Unit/Contract | Spring Integration | Gateway E2E / Chaos |
| --- | --- | --- | --- |
| Sign exact canonical method/URI/headers/body | Golden vectors, mutation tests | `MockMvc`/`WebTestClient` with real filters | Rewrites, encoding, H1/H2 |
| Key ID binds one key version | Registry and MAC tests | Unknown/revoked/wrong-key `401` | Stale caches, cross-region cutoffs |
| Timestamp and atomic nonce | Window/TTL/concurrency tests | Replay `401`, zero side effects | Multi-instance/failover |
| Verify at gateway pre-rewrite | Internal assertion contract | Backend rejects untrusted identities | Spoofed headers / direct-backend tests |
| Fail closed on dependency failure | Fault injection | `503`, empty security context | Outage/timeout edge cases |
| AuthN separated from AuthZ | Authority mapping tests | Valid HMAC lacking grants → `403` | Cross-tenant routing |
| Prevent secret logging | Redaction unit tests | Error/audit assertions | Gateway/access log scans |

### 20.1. Spring MVC

Use `@SpringBootTest` and `@AutoConfigureMockMvc(addFilters = true)` against real HMAC endpoints. Tests must use active test keys, fixed `Clock`, and isolated nonce state—never replace HMAC authentication with `@WithMockUser`. On rejected requests, assert no authenticated principal and **zero business side effects**.

If the ADR places verification at the gateway, backend integration tests should test the **internal assertion trust boundary** rather than pretending the backend re-verifies external HMACs. Gateway paths require a real HMAC verifier component or properly configured sandbox gateway in tests.

### 20.2. Spring WebFlux

With `AuthenticationWebFilter`/`ReactiveAuthenticationManager`, HMAC, key lookup, and reactive nonce claim must finish **before** the handler runs. When hashing `Flux<DataBuffer>` bodies, enforce size limits, release buffers properly, and replay the body downstream. Never `block()` on the event loop or manually call `subscribe()` ignoring errors.

`WebTestClient` suites need positive controls, tampering negatives, revoked-key tests, provider timeouts, and status/side-effect assertions. Seeing `401` alone does not tell canonicalization bugs apart from freshness errors.

### 20.3. Gateway/Proxy

Test HTTP/1.1 → HTTP/2/HTTP/3 where supported; check case-insensitive header names, connection-specific headers, duplicate header handling, URI rewrites, signed body bytes, and `Host`/`:authority`. Do not sign transport framing like `Transfer-Encoding` if the contract protects application body bytes; never drop signed URIs from the MAC just to clear a proxy hurdle.

Whenever gateway routes or HTTP libraries change, re-run tests tied to ADR-001/ADR-002 even if Java application code did not change.

## 21. Documenting Residual Risks and Decision Observability

No architecture lacks trade-offs. An accepted ADR should include a **compact risk register**:

| Residual Risk | Mitigation | Owner | Revisit Trigger |
| --- | --- | --- | --- |
| Gateway verification adds dependency/latency | Policy-bounded key cache, benchmarks, SLO | Platform/SRE | p95 auth latency breaches SLO |
| Nonce store becomes single dependency | HA + fail-closed, capacity tests | SRE | Outage or failover breaks consistency |
| SDK clients update slowly | Versioned contracts, migration cohorts | API/Partner team | Legacy traffic near cutoff |
| Key revocation misses a region | Config versioning, invalidation, active probes | Security/Platform | Valid revoked MAC accepted |
| Logs risk leaking signatures/bodies | Redaction schemas, access controls | Observability/Security | Audit scan detects sensitive data |
| Proxy rewrites drift | Golden E2E vectors and canaries | Gateway team | Route, HTTP stack, or TLS termination change |

Never list an anonymous "risk owner." In real projects, the owner is an **accountable role or team** wired to alerts, change approvals, and scheduled reviews.

### 21.1. Observability Must Not Become a Secret Leak

Useful metrics:

- `hmac_auth_attempts_total` by outcome and route template.
- `hmac_auth_failures_total` by reason enum like `mac_mismatch`, `nonce_replay`, `key_unusable`.
- `hmac_nonce_claims_total` by claimed/replayed/error.
- `hmac_auth_dependency_errors_total` by key store / nonce store.
- `hmac_auth_verification_seconds` tracking latency.
- Audit events carrying request correlation, contract/policy version, and **verified client reference** once authenticated.

Never expose shared secrets, raw `X-Signature`, nonces, raw URIs/queries, unbounded client IDs, or expected MACs in Prometheus labels. Stick to route templates and bounded reason enums to avoid cardinality explosions and leaks.

A failed request asserting `X-Key-Id` must never be logged as "authenticated client X" simply because that ID exists; trusted identity exists only after valid MAC under policy.

## 22. Updating Decisions When Incidents or Migrations Break Assumptions

Events warranting a new or revised ADR:

1. **Replay incident:** local caches let two instances accept the same nonce. The new nonce ADR must define the consistency model and multi-region tests, not just "bump TTL."
2. **Key compromise:** a hardcoded secret leaked. Credential storage/rotation ADRs may shift from environment variables to managed secret providers with cache invalidation plans.
3. **Gateway migration:** a new path-rewriting reverse proxy is added. ADRs covering verify placement and external URI representation need review even if the MAC algorithm is untouched.
4. **Algorithm retirement:** the organization retires an older suite. Needs an ADR covering server allowlists/cutoffs with zero silent fallback.
5. **Authorization changes:** clients hold valid HMACs while tenant ownership rules shift. Review identity/authority ADRs without treating key IDs as roles.

Decision update workflow:

```text
Context shift / incident evidence
    -> draft new proposal/ADR
    -> update threat model + options
    -> review across Security, API, SDK, Gateway, SRE
    -> approve and publish new spec/version if needed
    -> golden vectors + integration/E2E tests
    -> controlled rollout and monitoring
    -> mark old ADR Superseded, preserving historical links
```

When multiple independent clients rely on an API, never silently tweak v1 canonicalization to "normalize better": v1's MAC bytes are already the live wire protocol. Incompatible changes require a **contract version, migration window, and cutoff** backed by evidence that clients migrated.

## 23. Anti-Patterns in Documenting Decisions

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| "Use HMAC for security" | Unclear what is signed or who is protected | Document threat model, signed fields, and trust boundaries |
| ADR describes only Java libraries | Ambiguous across protocols/languages | Pair with byte-level specs and golden vectors |
| ADR omits rejected options | Future engineers repeat risky designs | Record trade-offs and rejection reasons |
| Marked Accepted while code is unimplemented | False belief system is already protected | Separate Accepted vs. Implemented with evidence |
| Editing old ADRs without history | Impossible to trace legacy client failures | Supersede via a new ADR/version |
| Pasting real secrets into examples | Credentials leak via repositories | Use test-only placeholders/references |
| Writing "Redis blocks replay" | Omits atomicity/TTL/consistency | State invariants and concurrency/failover tests |
| Writing "gateway trusts internal headers" | Leaves spoofed client-identity risk | Document header scrubbing + protected internal assertions |
| Documenting "fallback for compatibility" | Opens downgrade and key-confusion flaws | Enforce one request, one key, one allowed version |
| No owner or revisit trigger | ADR silently goes stale | Assign owners and explicit review triggers |
| Ignoring operational impact | Harder to spot outages or bypasses | Define SLOs, fail-closed tests, metrics, and runbooks |

Good ADRs need not be long, yet they must make architectural changes **challengeable, testable, and auditable**. A sprawling document repeating security slogans without invariants is weaker than a crisp ADR with clear decisions and verifiable evidence.

## 24. Practical Exercise: Building a Decision Record Set for an HMAC System

Suppose an organization runs:

- Client `partner-reporting` in `tenant-a` with `ORDER_READ`.
- Client `partner-fulfillment` in `tenant-b` with `ORDER_READ` and `ORDER_CREATE`.
- `GET /integrations/orders/{id}` and `POST /integrations/orders`.
- An API gateway rewriting `/public-api` to `/internal`, backed by Spring MVC or WebFlux.
- Multiple backend instances, key rotation, and a shared nonce store.

Tasks:

1. **Map trust boundaries:** client signer, TLS termination/gateway, backend, key registry, secret provider, nonce store, and business handler.
2. **Draft a decision catalog:** covering at minimum canonical contract, verification location, nonce consistency, key rotation, and authN/authZ.
3. **Author ADR-001:** specify raw URI/query, signed headers, body digest, timestamp/nonce, UTF-8/LF, version, Base64 signature; document at least two rejected canonicalization alternatives.
4. **Author ADR-002:** choose gateway vs. backend verification; record rationale and defenses against spoofed identities and direct bypass.
5. **Author ADR-004:** define nonce scope across key versions, atomic store, TTL, failover, and `503` on dependency errors.
6. **Build protocol spec and golden vectors:** dummy keys, exact canonical bytes, expected HMACs, positive/negative mutations.
7. **Write JUnit tests:** determinism, wrong key ID, mutated method/URI/body, mutated timestamp, duplicate headers, and nonce replay.
8. **Write `MockMvc`/`WebTestClient` tests:** valid HMAC → authenticated principal; bad MAC → `401`; valid MAC lacking permissions → `403`; dependency outage → fail closed.
9. **Run gateway E2E tests:** route rewrites, header spoofing, H1/H2, direct backend bypass, and replaying one signed request across two instances.
10. **Build a traceability table:** link each security invariant to ADR, spec, tests, and metrics/audits.
11. **Simulate an incident:** a revoked key still passes in one region due to stale cache; write a proposal updating the ADR/key policy and rollout criteria.
12. **Review decisions:** confirm security owner, rejected options, residual risks, and revisit dates/triggers.

### Self-Check Questions

**1. Can an ADR replace an HMAC protocol specification?** No. The ADR explains why a design was chosen; the spec defines exact bytes so independent clients and servers interoperate.

**2. Why document rejected alternatives?** To stop future engineers from re-introducing risky shortcuts, such as dropping URIs from MACs or trying multiple secrets.

**3. Is writing "nonces use Redis" sufficient?** No. You must specify nonce scope, atomicity, TTL, consistency/failover, fail-closed behavior, and tests.

**4. Is a Key ID an authenticated client identity?** No. Key ID only locates the secret; valid MAC, key status, and freshness are required to create a verified principal.

**5. When an API gateway rewrites paths, what must the ADR state?** Verification location, which representation is signed, trust boundaries, and how internal identity assertions are protected.

**6. Does an Accepted ADR prove production complies?** No. You need Implemented status backed by code/config, tests, and live deployment evidence.

**7. Should real shared secrets appear in ADRs so reviewers can reproduce tests?** No. Use test-only secrets/vectors and non-sensitive `secretRef`s; real credentials belong in secret managers.

**8. What should a valid HMAC lacking `ORDER_CREATE` return?** Typically `403` from authorization; authentication and authorization must be documented separately.

**9. When changing v1 canonical bytes, can we edit the old ADR and deploy?** You should not. Evaluate backward compatibility, introduce a new version, publish golden vectors, and execute a migration plan.

**10. What proves an ADR fails closed when the nonce store breaks?** Fault-injection integration/E2E tests confirming zero principal creation, zero side effects, and the proper server status code.

## 25. Pre-Approval Checklist for an HMAC Security Decision

| Verification Check | Yes / Not Yet |
| --- | --- |
| Does it carry an ID, status, owners, reviewers, scope, and decision date? |  |
| Do context and threat model explain why change is needed? |  |
| Are alternatives and rejection reasons documented? |  |
| Is signed data defined **at byte level**, with protocol version and encoding? |  |
| Are verification location and trust boundaries across gateways/proxies clear? |  |
| Does Key ID → secret/key status/client mapping come from a trusted registry? |  |
| Are anti-replay invariants, nonce scope/atomicity/TTL/failover specified? |  |
| Are authN/authZ separation, 401/403/503, and fail-closed behavior covered? |  |
| Do test vectors and positive/negative integration/E2E tests exist? |  |
| Are risk owners, telemetry/redaction, and incident/runbook links attached? |  |
| Are migration, cutoffs, rollback, and revisit triggers appropriate? |  |
| Is the ADR free of real secrets, raw signatures, or personal data? |  |

An ADR with several "Not Yet" items need not be discarded immediately: it can remain **Proposed** with explicit action items. However, an important security decision lacking locked **invariants, owners, and test evidence** should never be declared complete.

## 26. Key Takeaways

**Documenting decisions is part of HMAC security design, not post-coding paperwork.** A useful ADR clarifies context, options, choices, consequences, residual risks, and the evidence proving the system complies. Byte-level contracts, golden vectors, security integration tests, and gateway E2E tests turn those decisions into observable behavior.

For HTTP HMAC, document explicitly **canonical method/URI/signed headers/body**, key ID/secret lifecycles, timestamp/nonce anti-replay, gateway/proxy trust boundaries, fail-closed dependency behavior, and **authorization by verified principal/tenant**. When circumstances shift, create a new historically linked decision with controlled versioning and migration—never silently "patch" the protocol to force a failing test green.

A trustworthy system does more than compute valid signatures: it knows **why those signatures carry meaning, where they are checked, what residual risks remain, and how to prove those decisions hold as the system evolves**.
