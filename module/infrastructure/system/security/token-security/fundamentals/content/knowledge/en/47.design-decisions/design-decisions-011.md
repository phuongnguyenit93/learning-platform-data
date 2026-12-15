# Documenting threat models and limitations of token security decisions

## 1. Why do token design decisions need a threat model?

A token decision typically affects many components simultaneously: clients, Authorization Server, Resource Server, API Gateway, session store, key-signing systems, caches, logs, and integrating services. Choosing JWT vs. opaque tokens, access token lifetimes, refresh token storage, or revocation mechanisms each introduces a distinct set of assumptions and risks.

Merely writing "use JWT for good performance" or "use refresh token rotation for security" leaves the implementation team unaware of which assets the system is protecting, where attackers can position themselves, under what conditions controls remain effective, and which risks still remain. A **threat model** describes assets, actors, trust boundaries, data flows, attack paths, and controls. A **decision record** documents the choice, rationale, assumptions, alternatives, and limitations of that choice.

In the token security module, these two belong together. The threat model uncovers risks; the decision record helps engineers understand why a control was selected and when it must be revisited. Documentation must reflect the actual running system, not just an idealized design diagram.

After this lesson, learners can:

- Identify assets, principals, trust boundaries, and token flows in OAuth 2.0/OIDC.
- Analyze threats to JWTs, opaque tokens, access tokens, refresh tokens, and token exchange.
- Document security decisions with assumptions, scope of applicability, trade-offs, and residual risks.
- Explicitly state the conditions under which a decision ceases to fit and signals requiring review.
- Link decisions to testing, monitoring, operations, and risk-acceptance evidence.

## 2. Scope and boundaries of a threat model

A threat model should start with a clear answer to the question: **which system and flows are being analyzed?** Do not claim to have threat-modeled the entire platform if the document only examines the token endpoint or a single API.

Scope example:

```text
In scope
- Authorization Server issuing access tokens and refresh tokens.
- JWTs signed with asymmetric keys and public keys published via JWKS.
- Resource Server verifying issuer, audience, expiration, and scope.
- Refresh token rotation, revocation, and logout.
- Tokens transmitted between gateway and internal services.
- Logs, traces, and caches that may come into contact with credentials.

Out of scope (explicitly stated)
- Identity verification procedures at external identity providers.
- End-user device security beyond the stated assumptions.
- Business data storage workflows unrelated to authorization.
```

Out of scope does not mean risks do not exist. It means this document does not analyze those parts deeply. If something out of scope could invalidate a decision inside scope, record the dependency and require confirmation from the corresponding owner.

### Questions to define scope

| Question | Example answer to record |
| --- | --- |
| Which systems are reviewed? | Authorization Server, Orders API, Gateway, and service-to-service clients. |
| Which tokens are used? | JWT access tokens, opaque refresh tokens; ID tokens are not used to call APIs. |
| Which grants/flows? | Authorization Code + PKCE, Client Credentials, and Token Exchange. |
| Who are the principals? | End users, confidential clients, service actors, and administrators. |
| Which environments? | Production and staging environments sharing critical trust boundaries. |
| Which dependent systems? | KMS/HSM, JWKS/CDN, session store, introspection, event bus, and log platform. |
| What is not analyzed? | External IdPs and personal device security, along with owners/dependencies. |

## 3. Identifying assets to protect

Threats cannot be evaluated without knowing what has value and the consequences of exposure, tampering, deletion, or unauthorized use. In token systems, assets include both data and the capability to perform actions.

| Asset | Consequence if compromised | Example controls |
| --- | --- | --- |
| Access token | Attacker calls APIs within the token's permissions and lifetime | TLS, secure storage, TTL, audience, scope, sender constraints, and revocation. |
| Refresh token | Attacker requests new access tokens, sustaining access longer | Rotation, reuse detection, secure storage, family revocation. |
| Authorization code + PKCE verifier | Exchanges code for tokens if both are obtained under valid conditions | PKCE S256, short-lived code, single-use, redirect URI binding. |
| Client secret/private key | Impersonates confidential client or signs assertions | Secret manager/KMS, least privilege, rotation, and auditing. |
| Signing private key | Issues forged JWTs trusted by verifiers | KMS/HSM, separation of duties, key rotation, and incident response. |
| JWKS/public key trust configuration | Verifiers might use wrong keys or fail to receive new keys | Issuer pinning, TLS, metadata trust, cache policy. |
| User identity and memberships | Permissions granted to wrong tenant or not revoked when user is locked | Identity lifecycle, membership versioning, authorization checks. |
| Consent/grant/session state | Client retains authorization after user revokes | Grant revocation, session invalidation, auditing. |
| Audit/logs/traces | Leakage of tokens, PII, or loss of investigative evidence | Allowlisting, early redaction, retention, and access control. |
| Authorization policy | Wrong scope/role/resource mapping causes privilege escalation | Policy review, negative tests, versioning, and change approval. |

Classify assets by confidentiality, integrity, and availability (CIA), while adding **proper authorization**. A system can be always available and leak zero tokens yet still grant `admin` to a read-only client.

## 4. Identifying actors and adversary capabilities

A threat model should neither assume an omnipotent attacker nor assume all clients are trustworthy. Describe adversaries by realistic capabilities.

| Actor | Potential capabilities | What must not be assumed |
| --- | --- | --- |
| Malicious user | Alters requests, tries other tokens/tenants/resources, automates APIs | Do not assume users only access through the official UI. |
| Malware/browser extension | Reads browser data or exploits XSS | Do not assume all scripts in the origin are safe. |
| Compromised client | Extracts tokens, secrets, caches, or sends requests with client permissions | Do not treat client ID as proof the host running the client is uncompromised. |
| Privileged operations insider | Reads logs, configs, secrets, or performs key operations | Do not assume all admin privileges are necessary or monitored. |
| Network attacker | Eavesdrops/impersonates on misconfigured TLS, launches DoS, or probes endpoints | Do not assume TLS protects data after the endpoint receives the request. |
| Attacker compromising internal service | Calls peer APIs, abuses inter-service trust | Do not treat internal networks as absolute trust boundaries. |
| Attacker holding leaked token | Replays Bearer token within its validity window | Do not assume JWT signatures prevent replay. |
| Attacker holding private signing key | Signs forged JWTs with chosen claims | Do not assume `exp` checks can detect forged signatures. |

Tie each actor to entry points and preconditions. For instance, "an attacker obtains an access token leaked in logs" differs from "an attacker gains permission to invoke KMS to sign tokens." The two scenarios demand different controls and priorities.

## 5. Drawing data flows and trust boundaries

A Data Flow Diagram (DFD) shows where tokens travel, which components mint or verify them, and where trust boundaries are crossed. Example Authorization Code + PKCE flow:

```mermaid
flowchart LR
    U[Browser / User] -->|Authorization request + PKCE challenge| AS[Authorization Server]
    AS -->|Authorization code| U
    U -->|Code + verifier| AS
    AS -->|Access token| C[Client]
    C -->|Bearer token over TLS| G[API Gateway]
    G --> RS[Orders Resource Server]
    RS -->|JWKS fetch| J[JWKS Endpoint]
    AS --> K[KMS / HSM]
    AS --> S[Refresh Token Store]
    AS --> A[Audit / Telemetry]
```

Trust boundaries to mark:

- User browser/device ↔ organization-managed backend.
- Client application ↔ Authorization Server.
- Gateway ↔ Resource Server/internal services.
- Application ↔ KMS/HSM and secret store.
- Verifier ↔ JWKS endpoint/CDN.
- Production runtime ↔ log, trace, analytics, and support platforms.
- Tenant A ↔ Tenant B within the same API or database.

For each boundary, record the protocol, authentication mechanism, data crossing it, owner, and trust assumptions. "Internal" is not a control description. Explicitly state which service identity, mTLS, network policy, token audience, or authorization mechanism protects that boundary.

## 6. Identifying threats via STRIDE and token specifics

STRIDE is a useful threat taxonomy: Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege. Use it as a checklist, then add OAuth/token-specific scenarios.

| Category | Example in token security | Questions to ask |
| --- | --- | --- |
| Spoofing | Impersonating client, issuer, or subject; using forged JWT | Do verifiers verify issuer, signature, client identity, and audience? |
| Tampering | Altering JWT claims, scope, tenant, or redirect URI | Do signatures, code binding, and policies detect tampering? |
| Repudiation | Unable to identify who exchanged/revoked a token | Do audits record actor, subject reference, decision, and timestamp? |
| Information Disclosure | Tokens logged, refresh tokens read from storage | Are credentials redacted, encrypted, or access-restricted? |
| Denial of Service | JWKS refresh storm, introspection flood, token endpoint brute force | Are rate limits, caching, timeouts, backoff, and capacity in place? |
| Elevation of Privilege | Requesting higher scope/audience, confused deputy, tenant escape | Are permissions bound to subject, actor, resource, and tenant? |

### Token-specific threat catalog

1. **Token theft:** access/refresh tokens extracted from browser storage, mobile devices, memory, logs, crash dumps, or proxies.
2. **Replay:** Bearer tokens or authorization codes reused within their validity windows.
3. **Algorithm/key confusion:** verifiers accept unsafe algorithms, confuse key types, or use keys from untrusted sources.
4. **Issuer/audience confusion:** tokens from another issuer or API are accepted.
5. **Scope/role escalation:** clients request higher scopes themselves, or claims are copied verbatim from source tokens.
6. **Cross-tenant access:** tenant ID taken from request or stale membership is not re-verified.
7. **Refresh token reuse:** old tokens are reused after rotation without the system detecting it or revoking the family.
8. **Authorization code interception:** codes are intercepted while PKCE, redirect URI, or single-use validation is weak.
9. **Signing key compromise:** private keys leak, enabling forged JWT signing.
10. **Stale authorization:** JWT still carries a valid signature after the user, membership, or grant was revoked.
11. **Confused deputy:** a trusted service performs actions on behalf of an unauthorized principal.
12. **Telemetry leakage:** headers/bodies/traces contain tokens or secrets.
13. **Availability failure:** token endpoint, JWKS, introspection, KMS, or event bus suffers disruption.
14. **Configuration drift:** staging/production environments unexpectedly use different issuers, audiences, keys, or policies.

## 7. Assessing risk and prioritizing remediation

Not every threat has the same priority. Record impact, likelihood, detectability, and blast radius. A simple matrix can use Low/Medium/High/Critical tiers, though the organization must define criteria so teams score consistently.

Example:

| Threat | Likelihood | Impact | Illustrative priority | Rationale |
| --- | --- | --- | --- | --- |
| Bearer access token leaked in logs | Medium | High | High | Logs have many consumers; token can be replayed before expiration. |
| Private signing key compromised | Low | Critical | Critical | Attacker can forge JWTs for many APIs sharing the issuer. |
| JWKS endpoint temporarily times out | Medium | Medium/High | High | New tokens with an unknown `kid` may fail verification. |
| Client requests scope outside allowlist | Medium | High | High | Can cause privilege escalation if server trusts requested scopes. |
| An old refresh token is reused | Medium | High | High | May indicate the refresh credential was stolen. |

When scoring risk, record the rationale and evidence source. Avoid pseudo-precise scores like `7.3/10` without an empirical methodology. When a threat is mitigated by controls, distinguish **inherent risk** (before controls) and **residual risk** (after controls). Residual risk still needs an owner and a decision to accept or remediate.

A practical prioritization approach:

1. Determine impact on confidentiality, integrity, availability, and authorization.
2. Determine exploitability, required privileges, and entry point exposure.
3. Assess blast radius: one user, one tenant, one client, one issuer, or the entire system.
4. Consider detectability and response time.
5. Document current controls, remaining gaps, and next actions.

## 8. Documenting design decisions with explicit limitations

A good decision record must help readers understand **where the decision applies, which assumptions it rests on, which threats it mitigates, and which threats it does not solve**.

Structural template:

```text
Decision ID:
Title:
Status: Proposed | Accepted | Superseded | Rejected
Date / Owner / Reviewers:

Context and problem:
Scope and affected components:
Assets and threats:
Assumptions and dependencies:
Decision:
Alternatives considered:
Security controls and rationale:
Operational impact:
Residual risks / known limitations:
Validation evidence:
Rollback / incident response:
Review triggers and review date:
```

### Specific content to write

- **Context:** describe the problem and conditions driving the decision.
- **Scope:** clearly state affected components, clients, issuers, tenants, and environments.
- **Assumptions:** e.g., KMS/HSM protects private keys, TLS is verified, clocks are synchronized, Resource Servers enforce an issuer allowlist.
- **Alternatives:** list options genuinely considered and why they were rejected.
- **Rationale:** connect the choice to threats and security objectives.
- **Limitations:** explicitly state threats left unsolved or only partially mitigated.
- **Validation:** point to tests, audits, metrics, or canary results proving the decision works.
- **Review triggers:** specify conditions requiring re-evaluation, not merely "review as needed."

Never record secrets, real tokens, private keys, or PII inside a decision record. Use aliases, diagrams, and safe references to configuration management systems.

## 9. Decision example: JWT access token vs. opaque token?

### Context

Resource Servers need to verify access tokens across multiple APIs. The system is weighing JWTs for local verification against opaque tokens with centralized introspection.

### Illustrative choice

Choose JWT access tokens for internal APIs with strict latency requirements, under these conditions: asymmetric signing keys in KMS/HSM; issuer and audience allowlists; short access token TTL; JWKS cache with a freshness policy; online authorization state checks for sensitive operations; key rotation with overlap and emergency revocation.

### Mitigated threats

- Resource Servers do not need to share private signing keys.
- Forged or tampered tokens are detected via signatures and claim checks.
- Audience allowlists reduce cross-API token misuse.
- Short TTLs limit the usage window of stale tokens without online lookups.

### Limitations to document

- Issued JWTs are not automatically invalidated when a user is locked; without a denylist/version/introspection, tokens remain accepted until `exp`.
- JWKS caching can delay recognition of new or revoked keys.
- Claims can become stale when memberships/roles change.
- JWTs can leak via logs or storage, and Bearer tokens can be replayed.

### Review triggers

- APIs require near-immediate revocation without an authorization-state lookup.
- Access token TTL must be increased past the approved threshold.
- The number of Resource Servers or integrators with unmanageable JWKS caches grows significantly.
- An incident occurs involving key compromise, token theft, or stale authorization.
- Regulatory/partner requirements change how tokens are stored or verified.

If APIs require immediate token status and the issuer can serve introspection with adequate availability, opaque tokens may be a better fit for certain boundaries. No token format is automatically secure across every system.

## 10. Decision example: access token lifetime and refresh token rotation

### Context

The application needs to maintain user sessions while reducing impact if access tokens leak. It may choose a short access token TTL and refresh token rotation.

### Illustrative decision

- Access tokens have short TTLs matched to API sensitivity and user experience.
- Refresh tokens are stored via a secure mechanism appropriate to the client type.
- Each successful refresh issues a new refresh token and invalidates the old one.
- Reuse detection revokes the token family and emits a security event.
- Logout, account disablement, and deletion workflows revoke the refresh family/session.

### Mitigated threats

- Stolen access tokens have a shorter usable window.
- Reuse of an old refresh token can surface signs of compromise.
- Family revocation blocks subsequent refresh chains.

### Limitations to document

- Rotation cannot stop an attacker from using the latest refresh token if they control the client or stole the token after the rotation.
- Already-issued access tokens may stay active until `exp` if Resource Servers lack revocation state.
- Clients firing concurrent refresh requests can trigger false-positive reuse if refreshes are not synchronized.
- Compromised devices can expose tokens even when encrypted at rest.

### Review triggers

- Refresh reuse rates rise or significant false positives occur.
- Clients do not support rotation or cannot protect refresh tokens.
- Session duration, TTL, or retention requirements change.
- The system requires sender-constrained tokens or risky-device detection.

## 11. Decision example: audience- and tenant-bound tokens

An access token with a broad `aud` like "all internal APIs" and no clear tenant binding can be used at unintended services. The decision should restrict audience per API/resource and determine tenant context from trusted data.

Example claims using application conventions:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "https://orders.api.example.test",
  "tenant_id": "tenant-A",
  "scope": "orders.read",
  "exp": 1900000300
}
```

`tenant_id` is not a mandatory OAuth claim. The issuer emits the claim only after verifying membership. The Resource Server checks audience, current membership, and object permissions; do not treat a standalone tenant claim as sufficient to access every record in that tenant.

Decision limitations: a token with the right audience still does not prevent object-level authorization bugs; tenant claims can go stale; an authorized service can be abused as a confused deputy if policies do not check both actor and subject.

## 12. Linking decisions to testing and operations

Every critical threat needs at least one control and verification evidence. Do not mark "protected" solely because a configuration exists; verify actual runtime behavior.

| Threat | Control/decision | Evidence to retain |
| --- | --- | --- |
| Forged tokens or tampered claims | JWT signature verification, issuer/audience allowlists | Integration tests with wrong signature, wrong issuer, wrong audience. |
| Replayed tokens | TTL, sender constraints, or appropriate replay detection | Token reuse tests, anomaly telemetry, and incident runbook. |
| Refresh token reuse | Rotation and family revocation | Old-token reuse tests confirming family revocation. |
| Scope escalation | Scope allowlist and policy mapping | Tests requesting out-of-scope rights; audit of policy denials. |
| Cross-tenant access | Membership checks and object-level authorization | Tests swapping tenant IDs and resource IDs. |
| Signing key compromise | KMS/HSM, rotation, emergency revocation | Rotation drills, key usage audits, verifier invalidation tests. |
| Tokens leaked in logs | Allowlist logging and redaction | Sentinel tests on apps, gateways, APM, and CI. |
| JWKS outage | HA, bounded caching, and fail-closed for unknown keys | Chaos/integration tests for timeouts, stale caches, and unknown `kid`. |
| Stale membership | Version checks, introspection, or event invalidation | Tests using old tokens after membership changes and measuring revocation latency. |

Decisions must have an owner monitoring metrics and alerts. Without someone accountable or a way to detect broken controls, a decision record describes only intent rather than an operational control.

## 13. Managing assumptions, dependencies, and residual risks

Assumptions are conditions a decision relies on without directly proving them in scope. For example: "KMS/HSM meets required SLAs and auditing"; "all Resource Servers trust only registered issuers"; "clock skew does not exceed 60 seconds"; "JWKS caches refresh within at most 5 minutes." Every assumption needs an owner, verification method, and failure impact.

Common dependencies include:

- External Identity Providers or Authorization Servers.
- KMS/HSM, secret managers, and IAM policies.
- DNS, TLS certificates, CDNs, JWKS endpoints, and networks.
- Session/token stores, databases, event buses, and caches.
- API Gateways, Resource Servers, mobile/web clients, and integrators.
- Log/trace platforms, backups, and data processors.

Residual risks must be stated in concrete language. For example: "Old JWTs can remain accepted for up to 5 minutes after membership revocation due to cache invalidation; admin operations check membership directly." Writing "some risks remain" is insufficient for accountable stakeholders to make decisions.

When accepting a risk, document:

1. Specific risk and blast radius.
2. Why it is not remediated immediately and alternative options.
3. Accountable owner authorized to accept it.
4. Acceptance expiration date or review date.
5. Metrics/triggers that reopen the decision.
6. Next-step mitigation plan if the risk exceeds thresholds.

Do not treat an engineer writing "accepted" in a document as organizational approval if governance requires a security owner, risk owner, or another authorized approver.

## 14. When must a threat model be updated?

A threat model is a living document. Review it whenever changes alter trust boundaries, assets, attacker capabilities, or control effectiveness.

Common triggers:

- Adding new issuers, grant types, token exchanges, or client types.
- Changing JWT/opaque formats, signing algorithms, key storage, or JWKS endpoints.
- Increasing access/refresh token TTLs or changing rotation/revocation policies.
- Adding APIs, audiences, tenant models, service-to-service paths, or third-party integrations.
- Changing browser/mobile storage, gateways, APM, or logging pipelines.
- Experiencing incidents of token theft, key compromise, replay, privilege escalation, or cross-tenant access.
- Changes in regulations, data processing agreements, or audit requirements.
- SLO/availability changes making introspection, revocation, or key lookup mechanisms unsuitable.
- Security testing uncovering unmodeled threats or ineffective controls.

During reviews, update the version, date, owner, changes from the prior version, and superseded decisions. Do not erase history to make the document look neat; history explains why risks were once accepted.

## 15. Threat model and decision record completion checklist

- [ ] Scope and out-of-scope are clearly stated, with dependency owners.
- [ ] Token, key, identity, grant, policy, log, and session assets are enumerated.
- [ ] Actors/attackers and realistic capabilities are described.
- [ ] DFD shows trust boundaries, token flows, issuers, audiences, and verifying components.
- [ ] STRIDE threats and OAuth/token-specific threats are assessed.
- [ ] Likelihood, impact, blast radius, and residual risks have rationale/evidence.
- [ ] Decision record states context, alternatives, rationale, and status.
- [ ] Assumptions/dependencies have owners and verification methods.
- [ ] Decision limitations are stated clearly without claiming protection beyond scope.
- [ ] Tests, metrics, audits, or runbooks exist to validate controls.
- [ ] Accepted risks have owners, expiration dates, and review triggers.
- [ ] Review dates and update conditions when the system changes are defined.

**Core takeaway:** A token security decision is meaningful only when implementers know which assets it protects, which threats it counters, which assumptions it depends on, and which risks it leaves behind. Threat modeling clarifies the context; decision records turn analysis into choices that can be verified, operated, and revisited.

## Reference documents

- IETF, **RFC 9700 — Best Current Practice for OAuth 2.0 Security**: OAuth 2.0 security recommendations and token flows. <https://www.rfc-editor.org/rfc/rfc9700>
- IETF, **RFC 6749 — The OAuth 2.0 Authorization Framework**: roles, grants, access tokens, and refresh tokens. <https://www.rfc-editor.org/rfc/rfc6749>
- IETF, **RFC 7519 — JSON Web Token (JWT)**: JWT structure and claims. <https://www.rfc-editor.org/rfc/rfc7519>
- IETF, **RFC 8725 — JSON Web Token Best Current Practices**: JWT verification and implementation risks. <https://www.rfc-editor.org/rfc/rfc8725>
- IETF, **RFC 8707 — Resource Indicators for OAuth 2.0**: confining tokens per resource server. <https://www.rfc-editor.org/rfc/rfc8707>
- OWASP, **Threat Modeling Cheat Sheet**: organizing threat modeling and identifying risks. <https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html>
- Microsoft, **STRIDE threat modeling**: categorizing threats by Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, and Elevation of Privilege. <https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats>
