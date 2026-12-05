# Next Learning Steps

**Chapter:** Opaque Token Summary  
**Lesson:** Next Learning Steps  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Language:** Vietnamese

You have walked through the core components of an OAuth 2.0 system using **opaque access tokens**: what the token is, why it differs from a JWT, how the Authorization Server (AS) issues and manages state, how the Resource Server (RS) introspects, how scope and audience constrain permissions, how expiry/revocation behave, how caching affects freshness, and how to implement it in Spring Security. The next step is connecting that knowledge into a complete design, self-verifying it with tests, and operating it when a component fails.

The goal of the final module lesson is to move from **knowing each mechanism** to **being able to choose, explain, and prove a design**. A secure token system does not merely have a working introspection endpoint. It needs high token entropy, authoritative state, proper audience/scope, revocation with measurable latency bounds, caching that does not resurrect revoked permissions, secrets not leaking into logs, and every RS within the blast radius enforcing the same policy.

This lesson belongs to the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: understanding opaque access token mechanics in OAuth 2.0, distinguishing them from JWTs, verifying via introspection, and managing scope, audience, lifetime, revocation, caching, and resilience. The content below summarizes key decisions and provides a practical learning roadmap going forward.

## Objectives After This Lesson

After completing it, you can:

1. Explain that an opaque token is a reference credential and why it must still be protected like a bearer secret.
2. Describe the issuance, introspection, authorization, and revocation flows among client, AS, and RS.
3. Choose opaque or JWT based on requirements for state, latency, privacy, availability, and revoke freshness.
4. Design token metadata including issuer, subject/client, audience, scope, expiry, grant/family, and sender binding when needed.
5. Distinguish AS authoritative state from caching at the RS.
6. Choose revoke scope and cache/invalidation strategies fitting the risk tier.
7. Design failure policies when AS, Redis, event bus, KMS, or a region is unavailable.
8. Implement and test an opaque token resource server in Spring Security.
9. Build test evidence for token lifecycle, revocation propagation, authorization, and secret hygiene.
10. Evaluate readiness before bringing the system to production.

---

## 1. Knowledge Map of the Entire Module

The entire module can be viewed as a flow from credential issuance to access control at the resource.

```mermaid
flowchart TD
    A["Authorization request / client authentication"] --> B["Authorization Server issues opaque token"]
    B --> C["Store token state and protected verifier"]
    C --> D["Client sends Bearer token to Resource Server"]
    D --> E["RS authenticates caller to introspection endpoint"]
    E --> F["AS checks token, grant, expiry and status"]
    F --> G{"active and resource policy valid?"}
    G -->|Yes| H["RS checks audience, scope and sender proof"]
    H --> I["Authorize resource operation"]
    G -->|No| J["Reject request"]
    K["Logout / revoke / risk event"] --> L["AS commits revoked state"]
    L --> M["Push invalidation / tombstone"]
    M --> N["RS caches invalidated"]
    N --> J
```

### 1.1. Token Model and Bearer Semantics

An opaque access token is typically a reference string containing no claims that the client/RS can interpret on its own. The RS needs to query the AS or use a clearly designed verification mechanism. However, opaque does not mean the token is non-sensitive: with a Bearer token, whichever party holds the token can use it within the bounds permitted by policy.

Keep in mind:
- The token is a credential; do not put it into URLs, logs, traces, metrics, tickets, or source code.
- Send the token over TLS and use the Authorization header per Bearer Token Usage.
- Tokens should have high entropy from a CSPRNG and be unguessable.
- Do not use Base64, prefixes, or hard-to-read formats in place of credential protection.
- Sender-constrained tokens (DPoP/mTLS) can reduce replay, but proofs/certificates must still be checked per protocol.

### 1.2. Opaque Token and JWT

| Question | Opaque token | JWT access token |
| --- | --- | --- |
| How does the RS know claims? | Usually queries AS via introspection | Reads claims after verifying signature |
| Token state | AS can maintain centralized state | Can be self-contained, offline validation |
| Revoke before exp | Visible via introspection once state propagates | Offline signature check does not automatically know new revokes |
| Runtime dependency | AS/network if introspecting online | Can reduce network dependency |
| Cache | Introspection metadata/decisions | JWKS/keys and decisions per policy |
| Privacy | Token content does not self-reveal claims | Signed but unencrypted JWT still has readable payload |
| Main trade-off | Centralized state, AS capacity, freshness | Additional revocation state or TTL window |

No single choice fits every system. Opaque fits when centralized state and revoke visibility matter, and the organization accepts operating introspection. JWT fits when local validation and reduced network dependency matter; if fast revocation is needed, a state/deny mechanism must be added. Do not choose merely because a token is shorter, easier to decode, or a framework has a built-in starter.

### 1.3. Roles of AS and RS

- **Client:** obtains tokens and sends them to resources with the right audience.
- **Authorization Server:** issues tokens, stores state, checks grants/clients/subjects, and provides introspection/revocation per contract.
- **Resource Server:** validates tokens with the AS or a trusted validator, checks audience/scope, and decides permissions on resources.
- **Resource owner/user:** grants or withdraws consent and can request logout/revocation.
- **Operations/security:** monitors freshness, incidents, keys, caches, event propagation, and audits.

Do not let the client decide whether a token is active; do not let the RS infer active merely from the existence of a token string.

## 2. End-to-End Flow You Must Be Able to Explain

### 2.1. Issuance

An overview of an issuance flow:

1. The Client executes an OAuth grant flow suited to the client type.
2. The AS authenticates the client and verifies authorization/grant.
3. The AS generates a random opaque token using a CSPRNG.
4. The AS associates the token with metadata: issuer, subject/client, audience, scope, expiry, grant/family, and sender constraint if present.
5. The AS stores the state/verifier needed for lookup and revocation.
6. The AS returns the raw token over TLS to the client once.
7. The Client stores the token per platform security policy and sends it to the resource with the right audience.

If the AS only needs to verify the token, it can store a keyed verifier (e.g., HMAC) instead of the raw token. If a workload genuinely needs to recover the token to call downstream services after a restart, a vault/envelope encryption and minimal decrypt permissions are required. These two use cases have different storage models.

### 2.2. Protected Request and Introspection

1. The Client sends the Bearer token to the RS over TLS.
2. The RS checks input bounds and determines the right issuer/config.
3. The RS calls the trusted introspection endpoint using an authorized caller identity.
4. The AS checks token state, expiry, grant/client/subject policy, and caller visibility.
5. The AS returns a response per RFC 7662, where active is the primary verdict.
6. The RS verifies schema, issuer, audience, expiry, scope, and sender binding.
7. The RS applies authorization by resource/tenant/action.
8. Only when all required checks pass does the RS execute the operation.

active:true does not replace audience/scope/resource authorization. HTTP timeout/503 is not synonymous with active:false.

### 2.3. Revocation

1. The Client or control plane sends a revoke request according to granted permissions.
2. The AS checks the caller and updates authoritative state.
3. The AS writes an audit/outbox event within the appropriate transaction.
4. The event is published to RS/cache consumers.
5. The RS writes a tombstone or invalidation marker before deleting positive cache.
6. New requests are rejected; in-flight jobs/streams are handled per the revocation boundary.
7. Operations probes all RSs/audiences/regions and measures commit-to-deny.

HTTP 200 from RFC 7009 does not itself prove the token is seen as inactive at every RS. Verification is required.

## 3. Design Decisions That Must Have Answers

| Decision | Question to Answer | Expected Evidence |
| --- | --- | --- |
| Token profile | What are the opaque token's entropy/format/lifetime? | Spec, generator tests |
| Storage | Does AS store raw tokens, verifiers, or encrypted secrets? | Data model, key policy |
| Introspection | Which callers may query which tokens? | RFC 7662 contract, ACL |
| Audience | Which resource is the token intended for? | Issuance policy, RS validation |
| Scope | Which permissions do scopes map to? | Permission matrix, authorization tests |
| Expiry | Does TTL match risk and refresh flow? | Token lifetime policy |
| Revocation | Revoke token, family, grant, subject, or client? | RFC 7009/AS contract |
| Cache | Positive max age and absolute deadline? | Cache policy, tests |
| Invalidation | Push events, tombstones, TTL fallback? | Event contract, propagation tests |
| Failure | Which routes reject on AS/cache/event/KMS outage? | Failure matrix, chaos tests |
| Sender binding | Bearer or DPoP/mTLS? | Threat model, proof tests |
| Observability | How to measure freshness without logging secrets? | Metrics/audit schema |
| Operations | Who revokes, who verifies, who declares contained? | Runbook, ownership |

### 3.1. Short Decision Record

A design should not merely state “use opaque tokens + Redis.” Explicitly document:
- why opaque fits;
- who the authoritative state owner is;
- cache max age by risk tier;
- revoke enforcement SLO;
- event loss/region partition behavior;
- how audience/scope are checked;
- how AS outages are handled;
- how all-RS deny is verified;
- owners and rollback.

### 3.2. Risk Tier Examples

The values below are illustrative only; actual policies must be approved by Security and Product/Data owners.

| Risk Tier | Example | Validation Freshness | When AS Unavailable |
| --- | --- | --- | --- |
| Low | Public/non-sensitive read | Short positive cache with clear TTL | Only use fresh evidence if policy permits |
| Medium | User profile/order read | Short cache + push invalidation | Fail closed when evidence expires |
| High | Billing/PII/export | Strict freshness, mandatory invalidation | Reject if no fresh evidence |
| Very High | Payout/admin/credential change | Authoritative check/step-up/sender binding | Fail closed |

Do not classify solely based on GET/POST. GET can return PII; POST might not cause a sensitive side effect.

## 4. Next Learning Roadmap

Learn in stages. Each stage has a deliverable to prove understanding, rather than merely reading more concepts.

### Stage 1 — Consolidate OAuth and Token Model

Review:
- OAuth roles, grants, client types, and trust boundaries.
- Access token vs refresh token vs ID token.
- Bearer semantics and token disclosure.
- Opaque reference vs signed JWT.
- Issuer, subject, client, audience, scope, exp, nbf, and token type.

**Deliverable:** draw a sequence diagram from authorization to protected API and explain whom each component trusts.

### Stage 2 — Build a Minimal Authorization Server

Practice in a local/test environment:
- generate tokens using a CSPRNG;
- attach audience/scope/expiry;
- store appropriate verifiers or state;
- implement an introspection endpoint with caller authentication;
- return active:false for inactive tokens per contract;
- do not log raw tokens.

**Deliverable:** an AS test harness with clear issuance, introspection, and state transitions.

### Stage 3 — Build Resource Server and Policy

- Configure a Spring Security opaque token resource server.
- Check audience and scope.
- Map scopes to authorities per an explicit policy.
- Separate 401 authentication failure and 403 authorization denial per application semantics.
- Keep the principal minimal; do not persist raw bearer credentials.

**Deliverable:** Orders API allows only orders:read on audience orders-api; Billing tokens cannot access Orders.

### Stage 4 — Lifecycle, Refresh, and Revoke

- Define access-token TTL.
- Implement refresh-token rotation and reuse detection.
- Revoke access tokens, refresh tokens, families, and grants per contract.
- Test concurrent refresh/revoke.
- Define per-device logout and account-wide response.

**Deliverable:** tests proving new tokens are blocked after revoke and no refresh race mints tokens after family revoke.

### Stage 5 — Cache and Resilience

- Add positive introspection caching with an absolute deadline.
- Namespace cache keys by issuer/caller/audience.
- Add authenticated push invalidation and tombstones.
- Prevent stale-fill races via versioning/fencing.
- Design fail-closed for cache misses when the AS is unavailable.
- Measure commit-to-deny by region.

**Deliverable:** revocation SLO with metrics and test evidence, including event delay/loss.

### Stage 6 — Security Hardening

- Audit raw tokens in DB, Redis, logs, traces, metrics, URLs, queues, backups, and CI artifacts.
- Protect HMAC/KMS/client credentials via secret manager and least privilege.
- Use BFF/session cookies for browsers when appropriate; check HttpOnly, Secure, SameSite, and CSRF.
- Native apps use Keychain/Keystore.
- Backends use workload identity and short-lived tokens.
- Verify DPoP/mTLS proofs per request when applicable.

**Deliverable:** threat model, data-flow map, and security review findings with owners.

### Stage 7 — Production Readiness

- Load test introspection QPS, cache hit ratio, and AS DB capacity.
- Chaos test AS, Redis, event bus, KMS, and regional failover.
- Drill token compromise/family revocation.
- Restore backups and reconcile tombstones.
- Verify long-running jobs/WebSocket/SSE behavior.
- Complete ADR, runbooks, dashboards, alerts, and ownership.

**Deliverable:** release evidence and operational sign-off.

## 5. Capstone: Designing a Complete Opaque Token System

The module capstone project is a small system consisting of:
- an Authorization Server;
- a browser client or service client;
- an Orders Resource Server;
- a Billing Resource Server;
- a Reports worker;
- a metadata database;
- an introspection cache;
- an event channel for revocation;
- a secrets/KMS boundary;
- telemetry and a test harness.

### 5.1. Target Architecture

```mermaid
flowchart TB
    C["Client / BFF"] -->|"Authorization flow"| AS["Authorization Server"]
    AS --> DB[("Token / grant state DB")]
    AS -->|"RFC 7009"| RV["Revocation service"]
    C -->|"Bearer token"| O["Orders RS"]
    C -->|"Bearer token"| B["Billing RS"]
    O -->|"RFC 7662"| AS
    B -->|"RFC 7662"| AS
    AS --> OUT["Transactional outbox"]
    OUT --> BUS["Authenticated event channel"]
    BUS --> OC["Orders cache / tombstone"]
    BUS --> BC["Billing cache / tombstone"]
    AS --> KMS["KMS / secret manager"]
    O --> OBS["Metrics / audit / traces"]
    B --> OBS
    RV --> OBS
```

### 5.2. Audience and Scope Design

Example permission matrix:

| Client/Resource | Audience | Scope | Action |
| --- | --- | --- | --- |
| Web BFF → Orders | orders-api | orders:read | Read orders belonging to user/tenant |
| Web BFF → Orders | orders-api | orders:write | Create/update orders per policy |
| Web BFF → Billing | billing-api | billing:read | Read statements of user/tenant |
| Payment operator → Billing | billing-api | payments:approve | Approve payment after step-up |
| Reports worker → Reports | reports-api | reports:generate | Generate reports per workload identity |

Scope is only coarse-grained permission. The RS must still check resource ownership, tenant boundary, and business policy. Do not issue tokens with all audiences/scopes just to reduce issuance calls.

### 5.3. Capstone Acceptance Criteria

The capstone passes when:
- Tokens are generated with a CSPRNG and have explicit expiry.
- AS stores only necessary state/verifiers; does not persist raw tokens unless retrieval is needed.
- Introspection callers are authenticated and authorized.
- RS verifies active, issuer, audience, expiry, scope, and sender binding.
- Wrong-audience tokens are rejected even if active:true.
- Revoked tokens make introspection inactive after the visibility bound.
- Positive cache has an absolute deadline not exceeding expiry.
- Push invalidation is authenticated, idempotent, and version-aware.
- Stale-fill races do not make revoked tokens active again.
- AS outage + cache miss does not create an authenticated principal.
- Logs/traces/metrics/CI artifacts contain no raw tokens.
- Every RS/region within the blast radius has a revoke probe.
- Background jobs re-check permissions before critical side effects.
- Test evidence, ADR, and runbooks exist.

## 6. Suggested Hands-On Labs

| Lab | Exercise | Completion Criteria |
| --- | --- | --- |
| 1. Token issue | Generate synthetic opaque tokens with high entropy | Tokens are unique, unpredictable, with expiry |
| 2. Introspection | RS calls AS with caller credential | active and metadata match contract |
| 3. Audience/scope | Use token with wrong audience or missing scope | RS rejects properly |
| 4. Revocation | Revoke token then introspect | active false after state visibility |
| 5. Refresh family | Rotate and simulate reuse | Family revoked per policy |
| 6. Cache | Add positive cache absolute TTL | Cache does not extend freshness |
| 7. Event invalidation | Send duplicate/out-of-order events | Tombstone/version preserves deny |
| 8. Stale-fill race | Delay active response before revoke | Stale cache write is fenced |
| 9. Failure | Shut down AS/Redis/event bus one by one | Protected routes fail per policy |
| 10. Multi-region | Simulate event lag in one region | Degraded state and probes work |
| 11. Secret hygiene | Scan logs/traces/CI with synthetic marker | No raw marker in forbidden sinks |
| 12. Incident drill | Revoke family and verify all RSs | Containment evidence meets SLO |

Do not use production tokens or real user data in labs. Test fixtures must be synthetic and raw secrets must never be put into reports.

## 7. Self-Assessment Question Bank

You should be able to answer the following questions clearly without looking at code:

1. How does an opaque token differ from a JWT?
2. Why is an opaque token still a bearer credential?
3. When does the RS need introspection?
4. Is active:true sufficient to authorize?
5. What reasons can cause active:false?
6. How does HTTP 503 differ from inactive?
7. Why does the introspection endpoint need to authenticate the caller?
8. How do audience and scope differ?
9. Why does a token need a TTL?
10. How does expiry differ from revocation?
11. What two roles do RFC 7009 and RFC 7662 serve?
12. Why does revoke HTTP 200 not prove every RS has denied?
13. How does revoking an access token differ from revoking a refresh-token family?
14. When is it necessary to revoke a grant/client/account?
15. Why does refresh-token rotation need reuse detection?
16. How does a positive cache create a stale window?
17. Why is an absolute TTL important?
18. What authentication/versioning/idempotency does push invalidation need?
19. How does a tombstone prevent a stale-fill race?
20. Why must a cache key include issuer/caller/audience context?
21. What does a Bloom filter having false positives mean?
22. How should AS outage + cache miss be handled?
23. Does fail-closed mean every endpoint must go down?
24. Does an opaque token guarantee instant revocation?
25. How can a JWT be revoked using a denylist/version/online check?
26. Can DPoP/mTLS proofs be cached across requests?
27. Why should raw tokens not be stored in principals/logs?
28. When is an encrypted token vault needed instead of a verifier?
29. How does a BFF reduce token exposure in the browser?
30. Does HttpOnly eliminate all XSS risks?
31. Why do native apps need Keychain/Keystore?
32. How does workload identity reduce static secrets?
33. Which failure does the transactional outbox solve?
34. Why does an event bus not automatically guarantee exactly-once?
35. In what sequence does a stale-fill race occur?
36. What must multi-region revocation probe?
37. Do in-flight transactions/jobs automatically stop after revocation?
38. How does introspection QPS depend on protected QPS and cache hit ratio?
39. What impact does a retry storm have on the AS?
40. Which metric measures commit-to-deny?
41. How do you prove a cache restore does not resurrect tokens?
42. Which test verifies wrong audience?
43. Which test proves no raw token appears in telemetry?
44. When is an incident considered contained?
45. What evidence is required before production release?

If there are questions you cannot answer, revisit the relevant section and build a small lab to verify. Do not memorize RFC numbers without being able to explain state transitions and failure behavior.

## 8. Production Readiness Checklist

### Authorization Server

- [ ] Token generation uses a CSPRNG and a clear entropy policy.
- [ ] Token profile, issuer, audience, scope, and expiry are defined.
- [ ] Raw tokens are returned only over TLS; not persisted/logged unless retrieval is required.
- [ ] Token verifiers/key versions and key lifecycles are protected.
- [ ] Introspection endpoint authenticates and authorizes callers.
- [ ] RFC 7662 response schema is validated and documented.
- [ ] RFC 7009 revoke behavior is tested.
- [ ] Refresh rotation/reuse detection and family revocation are defined.
- [ ] Grant/client/subject disablement semantics are clear.
- [ ] Audit/outbox contains no credentials.

### Resource Server

- [ ] Trusts only configured issuers/introspection endpoints.
- [ ] Verifies active, issuer, audience, expiry, and scope.
- [ ] Resource/tenant authorization is still enforced.
- [ ] DPoP/mTLS binding is checked per request if applicable.
- [ ] Principal/SecurityContext does not store raw tokens.
- [ ] Timeouts/circuit breakers/retries are bounded.
- [ ] Dependency failures do not turn into fake active/inactive verdicts.
- [ ] High-risk routes have separate freshness policies.

### Cache and Revocation

- [ ] Cache keys are namespaced by issuer/caller/audience/policy.
- [ ] Positive TTL is an absolute deadline and clamped by exp.
- [ ] Cache timeout/503 is not treated as a token verdict.
- [ ] Push events are authenticated, idempotent, and version-aware.
- [ ] Tombstones have precedence and sufficiently long retention.
- [ ] Stale-fill races are prevented via fencing.
- [ ] Event loss has TTL fallback or emergency mode.
- [ ] All RS/regions have probes and revoke enforcement SLOs.

### Operations and Privacy

- [ ] Logs, traces, metrics, URLs, queues, backups, and CI artifacts contain no raw tokens.
- [ ] Secret manager/KMS IAM follows least privilege.
- [ ] Dashboards show AS latency/errors, cache age, event lag, and revoke lag.
- [ ] Alerts have owners/runbooks.
- [ ] Restore/replay does not resurrect old positive state.
- [ ] Background jobs/streams have revoke boundaries.
- [ ] Incident drills include all-RS verification and no-side-effect evidence.
- [ ] ADR and risk owner accept freshness/availability tradeoffs.

## 9. Advanced Topics Beyond the Module

After completing the capstone, you can continue along these directions:

- **OAuth Security Best Current Practice:** strengthen threat models, redirect URIs, client authentication, PKCE, and grant security per RFC 9700.
- **DPoP and mTLS-bound access tokens:** reduce the usability of stolen bearer tokens via sender constraints.
- **Token exchange and delegated authorization:** issue tokens with appropriate audience/scope for downstream services instead of arbitrarily forwarding tokens.
- **Multi-tenant authorization:** tenant isolation, resource ownership, scope mapping, and policy versioning.
- **Continuous access evaluation:** react to changes in risk/session/account state after a token has been issued.
- **Workload identity:** reduce static client secrets for service-to-service communication.
- **Secrets and key management:** HSM/KMS, rotation, envelope encryption, break-glass, and audit.
- **Distributed systems consistency:** outbox, event replay, monotonic versions, fencing, cache coherence, and disaster recovery.
- **API security:** object-level authorization, rate limiting, abuse detection, idempotency, and audit.
- **Formal threat modeling:** attack trees, trust boundaries, replay, token theft, confused deputy, and blast-radius analysis.

These are expansion areas after mastering the opaque token lifecycle; you do not need to implement everything at once. Choose according to the threat model and actual product.

## 10. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| AS | Authorization Server, where tokens are issued/managed |
| RS | Resource Server, where APIs/resources are protected |
| Opaque token | Reference token that does not self-disclose claims to client/RS |
| Bearer token | Credential that any holder can use within granted scope |
| Introspection | Querying the AS for token state and metadata |
| Revocation | Revoking token validity before expiry |
| Grant | Authorization context serving as the basis for issuing tokens |
| Token family | Group of refresh tokens related through rotation/lineage |
| Audience | Resource server that the token is issued for |
| Scope | Permission/authority granted in the token |
| Positive cache | Caching an active token verdict |
| Tombstone | Deny marker taking precedence over positive cache |
| Stale-fill race | Old active result writing to cache after revocation has occurred |
| Sender constraint | Binding a token to the sender's certificate/key |
| Fail closed | Denying protected operations when valid permission cannot be proven |
| Outbox | Table/event record committed alongside state change for reliable publishing |
| Revocation SLO | Target time from revoke commit to deny enforcement |

## 11. Conclusion

Opaque access tokens are a valuable architectural choice when a system needs centralized token state, reduced metadata exposed from tokens, and state verification via introspection. In return, the system must operate the AS as a critical dependency and design caching/revocation so that freshness is bounded, measurable, and aligned with risk.

The core capability after this module is not memorizing opaquetoken configuration in Spring. It is the ability to explain the entire credential lifecycle, identify trust boundaries, limit audience/scope, choose revoke scope, handle cache/event races, fail closed in the right places, and prove every RS stops accepting tokens within the committed time.

**Practical next step:** complete a small capstone with one AS, two RSs with distinct audiences, a short positive cache, revoke events, and a stale-fill race test. Once you can measure commit-to-deny, verify wrong-audience rejection, and prove zero token leakage into telemetry, you have turned module knowledge into a reviewable and operable design.

### Standards and References

**OAuth and token security:**

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access tokens and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling and disclosure risk.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke endpoint and token lifecycle.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status and token metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best current practice.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS sender constraint.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and delegation.

**Framework and security engineering:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal and SecurityContext.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth security controls.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization threats.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle and access control.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data in logs.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry attribute guidance.

*Tokens, clients, issuers, audiences, endpoints, TTLs, scopes, and systems in this lesson are composite examples. Cross-check your AS implementation/contract, Spring Security version, and product threat model before applying. This is a summary/learning-roadmap lesson; the labs and tests listed are practice suggestions, not claims of completed execution.*
