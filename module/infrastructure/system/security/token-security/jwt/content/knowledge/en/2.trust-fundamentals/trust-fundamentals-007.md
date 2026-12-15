# Threat Modeling Before Choosing a JWT Type

JWT is not automatically the safest choice for every system. Before deciding whether to use signed JWTs, encrypted JWTs, opaque access tokens, or another session mechanism, you must understand **which assets need protection, who might attack, which boundaries data crosses, and which security and operational requirements the system must meet**. The process of identifying these factors is called **threat modeling**.

This lesson belongs to the **Trust Fundamentals** chapter of the **Security – JSON Web Token (JWT)** module. Its scope covers application, API, and distributed system security in general, independent of programming language or framework. The goal is to select a token mechanism driven by the threat model and practical requirements rather than choosing JWT simply because the format is popular.

## 1. What Is Threat Modeling?

Threat modeling is a structured analysis method to identify:

- **Assets:** data, identities, permissions, keys, sessions, and functions the system must protect.
- **Actors:** users, applications, services, administrators, and potential adversaries.
- **Trust boundaries:** points where data or privileges cross into another control domain.
- **Data flows:** how tokens are issued, stored, transmitted, verified, used, refreshed, and revoked.
- **Threats:** how adversaries could obtain, forge, tamper with, replay, or abuse tokens.
- **Controls:** cryptographic verification, authorization, lifetime limits, sender constraints, monitoring, and incident response.
- **Residual risk:** the risk that remains after controls are applied.

Threat modeling is not a checklist proving a system is absolutely secure. It helps development and operations teams make informed decisions, document assumptions, and recognize which risks are being accepted.

### 1.1. Why Do It Before Choosing JWT?

JWT can solve problems like carrying claims across services and verifying signed data without querying state on every request. Yet it can also introduce problems:

- JWS payloads are generally readable; sensitive info can leak if placed in claims.
- Self-contained JWTs can continue to be accepted until expiration if resource servers verify offline without checking revocation state.
- Multiple APIs trusting the same issuer may accidentally accept tokens not meant for them if audience checks are omitted.
- Signing keys, HMAC keys, JWKS caching, and rotation workflows become operational responsibilities.
- Stolen bearer JWTs can still be reused during their validity window.
- Claims are a snapshot at issuance time; permissions and account status can change afterward.

If the system needs immediate revocation, constantly changing permissions, or centralized per-session control, opaque tokens with introspection may be a better fit. If only sessions for a single web application are needed, session cookies may be simpler and easier to revoke. There is no need to pick JWT if requirements do not call for the properties JWT provides.

## 2. Start by Defining Scope and Assets

An overly broad threat model is hard to apply; an overly narrow scope can miss critical boundaries. Pick a concrete flow, for example: a user logs in, receives an access token, and calls an API to read data.

### 2.1. Identify Assets Needing Protection

| Asset | Value to the System | Consequence if Compromised |
| --- | --- | --- |
| User and workload identities | Determines who is requesting an action | Impersonating users or services |
| Access tokens | Carry API access privileges | Unauthorized data reading/modification or transactions |
| Refresh tokens and login sessions | Maintain ability to obtain new access tokens | Prolonged session hijack, even after old access tokens expire |
| JWT signing private key | Allows generating signatures trusted by resource servers | Attackers can forge tokens for the issuer |
| HMAC keys | Allow creating and verifying MACs | All parties sharing the key may be affected |
| JWE encryption keys | Allow decrypting protected content | Exposure of claims or sensitive data |
| Claims and authorization policies | Determine privileges on actions/resources | Privilege escalation or cross-tenant access |
| Personal and business data | Information reachable via tokens | Data leakage, alteration, or loss |
| Audit logs and security events | Support detection and investigation | Failure to detect abuse or determine incident scope |

Tokens are not the only assets. Keys, issuer metadata, audience configurations, authorization data, and logs also need protection.

### 2.2. Classify Sensitivity Levels

Document the sensitivity level of the data a token can access:

- **Public:** data anyone can read; low confidentiality risk, though integrity remains important.
- **Internal:** data intended only for authorized members or services.
- **Confidential:** personal data, customer records, financial, or business data.
- **Highly sensitive:** fund transfers, administrative actions, privilege changes, signing keys, credentials, or high-impact data.

Sensitivity levels influence TTL, scope breadth, token storage, revocation requirements, monitoring, and whether sender-constrained tokens are needed.

## 3. Identify Actors and Adversary Capabilities

Do not assume all malicious requests arrive from the Internet. Adversaries can be ordinary users trying to bypass privileges, compromised accounts, malware on a device, a compromised workload, or someone with access to logs.

| Actor | Possible Capabilities | Related Threats |
| --- | --- | --- |
| Malicious logged-in user | Modify requests, swap resource IDs, probe other scopes | IDOR/BOLA, privilege escalation, cross-tenant access |
| External attacker | Send arbitrary requests, forge tokens, probe endpoints | Token forgery, issuer confusion, parser exploits |
| Malware/XSS in browser | Read storage, manipulate page, send requests as user | Token theft, session hijacking |
| Personnel with log or telemetry access | Find accidentally logged tokens, cookies, or secrets | Credential theft and replay |
| Compromised internal workload | Call internal APIs, read secrets, spoof headers | Lateral movement, confused deputy |
| Compromised external provider/issuer | Mint tokens or alter keys/metadata | Token forgery across all parties trusting that issuer |
| Compromised admin or operations account | Alter issuer config, JWKS, permissions, and secrets | Trust-source tampering, key theft, unauthorized privilege grants |

Threat models must state assumptions explicitly. For instance, "An attacker can steal a copy of an access token from the browser yet does not control the DPoP private key" is a different assumption from "An attacker has full control over the device and can make the client sign proofs."

### 3.1. Do Not Equate Different Levels of Device Control

- **Token copy only:** sender constraints can make a standalone token copy hard to use.
- **JavaScript storage readable:** tokens can be exfiltrated; a BFF can reduce token exposure in the browser.
- **XSS execution within origin:** malicious script can manipulate the session and send requests on the user's behalf, even with HttpOnly cookies.
- **Device compromise:** can extract in-memory data, manipulate the app, or use keys accessible to the device.
- **Backend or issuer compromise:** can affect tokens, keys, and data at broader scale; client-side defenses are insufficient.

Controls must match the adversary capabilities modeled, not only the easiest scenario.

## 4. Map Data Flows and Trust Boundaries

Before choosing a token type, map the flow from authentication to API decision. Example:

~~~mermaid
flowchart LR
    U["User"] --> B["Browser / Mobile client"]
    B -->|"Login"| I["Identity / Authorization Server"]
    I -->|"Access token"| B
    B -->|"Bearer token"| G["API Gateway"]
    G --> A["Resource API"]
    A --> D["Database / resources"]
    I -->|"JWKS / metadata"| A
    A --> L["Audit / telemetry"]
~~~

Notable boundaries:

1. User device → client application.
2. Client → authorization server.
3. Authorization server → client when returning tokens.
4. Client → gateway or resource server when sending tokens.
5. Gateway → internal services.
6. Resource server → data stores and downstream services.
7. Issuer → resource server when distributing metadata/JWKS.
8. Application → logging, tracing, and monitoring systems.

At each boundary, ask: what data crosses, does the recipient verify the source, could the token leak, are privileges constrained, and if the sender is compromised, how far does the impact spread?

### 4.1. Token Lifecycle Flow

~~~mermaid
flowchart TD
    A["Authentication / authorization"] --> B["Issue token"]
    B --> C["Store token at client or BFF"]
    C --> D["Send token to API"]
    D --> E["Verify token and audience"]
    E --> F["Evaluate scope and resource permissions"]
    F --> G["Execute request"]
    C --> H["Refresh / exchange token"]
    H --> B
    B --> I["Expiration / revocation / rotation"]
    I --> J["Reject old token"]
~~~

Threat modeling must cover the entire lifecycle, not solely the moment the API checks the signature. Tokens can be exposed during issuance, storage, refresh, transit, logging, caching, or revocation.

## 5. Identify Threats Using STRIDE

STRIDE is a common threat categorization framework in threat modeling. Its six categories help teams ask systematic questions; for token systems, add replay and credential theft analyses since they frequently cut across multiple categories.

| Category | Meaning | Examples in JWT Systems | Controls to Consider |
| --- | --- | --- | --- |
| **S — Spoofing** | Identity impersonation | Forged tokens, fake issuers, spoofed workloads or user headers | Verify signatures, issuers, workload identities, key sources, and header boundaries |
| **T — Tampering** | Data modification | Altering roles, scopes, audiences, or claims | Properly verified signatures/MACs, post-verification data checks |
| **R — Repudiation** | Denying actions or lacking evidence | Unknown which token/subject performed a sensitive action | Audit logs with correlation IDs, verified subject/issuer, timestamps, and decisions |
| **I — Information Disclosure** | Data leakage | JWS payload contains personal data; tokens written to logs | Minimal claims, JWE when needed, redaction, log controls, and TLS |
| **D — Denial of Service** | Service disruption | Requests causing heavy parser/JWKS fetches; refresh storms | Size limits, timeouts, rate limits, controlled caching, algorithm allowlists |
| **E — Elevation of Privilege** | Privilege escalation | Accepting wrong audience, overly broad scopes, tenant mix-ups, or wrong token types | Validate audience, scope, tenant, token type, and resource permissions |

### 5.1. Cross-Cutting Threats

**Token theft:** obtaining a copy of a token from storage, memory, logs, clipboard, extensions, or compromised devices.

**Replay:** reusing a valid token or proof. The `jti` claim by itself does not block replay without state or a protocol checking usage.

**Token substitution:** substituting one token type for another, such as using an ID token instead of an access token or using an API A token at API B.

**Issuer/key confusion:** causing a resource server to verify using another issuer's key, a token-specified key, or an inappropriate algorithm.

**Confused deputy:** a broadly privileged service tricked into using its own privileges to perform an action the caller is not authorized to perform.

**Stale authorization:** a token holding privileges valid at issuance when permissions, account status, or tenant changed before expiration.

**Privacy correlation:** stable subjects or claims used to correlate user activity across multiple applications when such correlation is unnecessary.

## 6. Assess Risk and Prioritize Remediation

Not all threats carry equal severity. A pragmatic assessment examines:

- **Likelihood:** how easily can an adversary exploit it, what access is needed, is prior compromise required?
- **Impact:** what data is exposed, what actions are executed, how many users/tenants/services are affected?
- **Detectability:** do logs and signals enable early detection?
- **Recoverability:** can tokens be revoked, clients disabled, keys rotated, or data restored within an acceptable timeframe?

Example simple matrix:

| Likelihood | Impact | Suggested Priority |
| --- | --- | --- |
| High | High | Address before deployment or before expanding scope |
| High | Low | Reduce attack surface and monitor |
| Low | High | Design mitigations and explicit incident response workflows |
| Low | Low | Document, monitor, and revisit when context changes |

Do not treat this matrix as an absolute quantitative formula. Document the rationale behind rankings, assumptions, and who owns acceptance of residual risks.

### 6.1. Example Risk Register for Access Tokens

| Threat | Asset | Likelihood | Impact | Controls | Residual Risk |
| --- | --- | --- | --- | --- | --- |
| XSS extracts token from browser | Access token, user data | Medium | High | BFF, CSP, output encoding, short TTL | XSS can still interact with active session |
| Token written to logs | Access/refresh tokens | Medium | High | Redact headers/cookies, restrict log access, revoke | Old log copies may persist |
| API accepts wrong-audience token | API data | Low if fully checked | High | Dedicated audiences, resource-server validation | Misconfiguration or inconsistent profiles |
| Signing key leaked | Trust in issuer | Low | Very High | HSM/KMS, access controls, auditing, rotation | Attackers can forge tokens before key invalidation |
| Permissions revoked while JWT remains unexpired | Sensitive resources | Depends on TTL and policy | High | TTL, introspection, denylist, central state | Synchronization or cache delay |
| Bearer token replay | Sessions and resources | Medium | High | TTL, DPoP/mTLS, anomaly detection | Compromised endpoints can still use tokens/proofs |

## 7. Turn Security Requirements Into Token Selection Criteria

After identifying assets, adversaries, and risks, write testable requirements. Avoid vague statements like "tokens must be secure" or "must use JWT".

Examples of good requirements:

- The API must verify tokens were issued by one of the registered issuers.
- Tokens may only be accepted by resource servers matching the audience.
- Access tokens have minimal privileges and lifetimes not exceeding the chosen limit.
- Revoked permissions must take effect within a defined timeframe.
- Payloads must not expose personal information to token holders lacking decryption rights.
- A standalone copied token must not suffice to call a group of high-risk endpoints.
- Every sensitive operation must emit an audit event linked to subject, issuer, client, and request ID.
- No access tokens, refresh tokens, or private keys may appear in logs, URLs, frontend bundles, or repositories.

### 7.1. Architecture-Driving Questions

| Question | If the Answer Is "Yes" | Design Direction to Consider |
| --- | --- | --- |
| Do multiple resource servers need independent verification without calling the issuer per request? | Distributed/offline verification needed | JWT/JWS may fit; key management and rotation are mandatory |
| Is near-real-time token revocation or permission updates needed? | Current state is critical | Opaque tokens + introspection, or JWT paired with denylist/introspection/central state |
| Does the payload carry data that must stay secret from the token holder? | Token-layer confidentiality needed | JWE or omit such data from the token; JWE still needs separate issuer verification when required |
| Do APIs only verify signatures and must not issue tokens? | Signing/verification privilege separation needed | Asymmetric signatures usually fit better than shared HMAC |
| Is there only one small trust domain where all key holders may create MACs? | Shared-secret trust accepted | HS256 may fit if keys are properly protected and distributed |
| Must a standalone copied token be insufficient to call endpoints? | Proof of possession needed | DPoP or mTLS-bound access tokens depending on environment |
| Do permissions vary per resource or relationship? | Claims alone are insufficient to decide | Enforce policies and resource permissions at the API |
| Does the app only need internal login sessions? | Self-contained cross-service claims not needed | Session cookies and a session store may be simpler than JWT |

## 8. Choosing Between Opaque Tokens, JWS, JWE, and Other Models

"JWT type" practically encompasses several decisions: structured or opaque tokens, signed or encrypted, symmetric or asymmetric keys, bearer or sender-constrained, and offline or online state verification.

### 8.1. Opaque Tokens vs. Self-Contained JWTs

| Criterion | Opaque/Reference Token | Self-Contained JWT |
| --- | --- | --- |
| Client-side content | String requiring no structural parsing | Typically has readable header/payload if JWS |
| Verification at API | Introspection or state lookup per design | Can verify signatures and claims offline |
| Revocation | Central state can be updated and reflected on the next introspection | Needs denylist, introspection, or waiting until expiration if verified offline |
| Network dependency during verification | Usually requires connecting to state service or cache | Can reduce issuer dependency when verifying offline |
| Latest permissions and claims | Can be fetched from current state | Claims reflect issuance time and can become stale |
| Operations | Requires introspection availability, load handling, and caching | Requires key management, JWKS, rotation, TTL, and claims policies |
| Privacy | Does not expose claims directly via token string | JWS generally exposes payload; JWE is required to encrypt content |

Opaque tokens are not automatically safer than JWTs, and JWTs do not automatically scale better. The choice depends on state requirements, latency, availability, privacy, and operational capacity.

### 8.2. JWS or JWE?

| Need | Mechanism to Consider | Things to Remember |
| --- | --- | --- |
| Resist claims tampering and verify issuer | Digital signature or MAC JWS | JWS payloads are generally readable |
| Only need integrity/authenticity within a secret-sharing group | JWS with HMAC | Any party with the secret can create MACs |
| Keep claims confidential from parties lacking the decryption key | JWE | Successful decryption does not automatically prove the issuer |
| Both authenticate issuer and keep payload confidential | JWS nested in JWE per suitable profile | Must fully verify every layer in the right order |
| Do not need self-contained claims or cross-party sharing | Consider opaque tokens/sessions | Can reduce claim exposure and simplify revocation |

### 8.3. Bearer or Sender-Constrained?

Bearer tokens are suitable when the threat model accepts the risk of a copied token during a short window and storage/revocation controls suffice. For high-impact data or operations, consider:

- **DPoP:** binds the token to a client key and per-request proofs.
- **mTLS-bound tokens:** binds the token to a client certificate in the TLS connection.

Sender constraints do not replace endpoint protection. If malware can use keys on the device, it can generate valid proofs on behalf of the client.

## 9. Architectural Examples Driven by Threat Models

### Scenario A — One Backend and One API, Rapid Revocation Required

An internal application has a backend and one API. Employee permissions change frequently, and sessions must be invalidated immediately upon account lockout. The backend can use session cookies or opaque access tokens with introspection/central state.

**Rationale:** current state and rapid revocation matter more than offline verification. JWTs could still be used, yet must add state checks if requirements do not permit a validity window until expiration.

### Scenario B — One Issuer, Multiple Independent APIs

An Identity Provider issues tokens for multiple resource servers operated by different teams. APIs need to verify tokens locally to reduce latency and network dependencies.

**Rationale:** JWT/JWS with asymmetric signatures can fit well. The issuer keeps the private key; APIs hold public keys via a trusted JWKS. Each API must check issuer, audience, token type, expiration, and permissions.

### Scenario C — Token Carrying Sensitive Data

A system wants to pass sensitive claims across multiple components, some of which must not be permitted to read the content.

**Rationale:** first examine whether sensitive claims can be omitted from the token and looked up via API. If token-layer encryption is required, consider JWE for the intended recipient; if independent issuer verification is also required, use an appropriate inner signature and verify completely.

### Scenario D — Financial API With Token-Copying Risk

An API allows initiating payment orders. Damage from a stolen bearer token is high; client devices can securely hold keys under the deployment model.

**Rationale:** consider DPoP or mTLS-bound tokens, short access token TTLs, narrow scopes, contextual transaction confirmation, permission checks, and anomaly monitoring. Never treat sender constraints as the sole control.

### Scenario E — Multi-Tenant System With Multiple IdPs

A SaaS platform accepts tokens from different issuers. Each tenant has its own policies and keys.

**Rationale:** requires a governed issuer registry, identity mapping by issuer/subject pair, isolated JWKS caches, and audience validation. Never fetch metadata from arbitrary issuer URLs inside tokens.

## 10. Practical Threat Modeling Workflow

Apply this workflow for a new feature or authentication changes:

1. **Lock the scope:** choose the endpoints, users, services, data, and environments to analyze.
2. **Enumerate assets:** tokens, refresh tokens, keys, claims, data, sessions, and logs.
3. **Draw data-flow diagrams:** mark browser, IdP, BFF, gateway, resource servers, data stores, and third parties.
4. **Mark trust boundaries:** wherever credentials, data, or privileges cross.
5. **Identify adversaries and assumptions:** access capabilities, privileges, devices, networks, and systems an adversary might control.
6. **Enumerate threats:** use STRIDE plus token threats like theft, replay, substitution, issuer confusion, and stale authorization.
7. **Assess risk:** examine likelihood, impact, detectability, and recoverability.
8. **Define security requirements:** issuer, audience, scope, TTL, privacy, revocation, sender constraint, audit.
9. **Compare options:** opaque, JWS, JWE, nested JWT, session cookies, and introspection.
10. **Select controls and record trade-offs:** who operates keys, JWKS, introspection, denylists, caches, rotation, and incident response?
11. **Define tests:** every major threat must have a test case or control verification.
12. **Review when context changes:** adding APIs, tenants, issuers, sensitive data, or new refresh flows can invalidate old models.

### 10.1. Threat Model Documentation Template

| Field | Content to Fill In |
| --- | --- |
| Feature / flow | Example: browser calls Billing API to read invoices |
| Assets | Access token, invoice data, verification keys, audit logs |
| Actors | Malicious user, XSS, attacker harvesting tokens from logs |
| Boundaries | Browser–API, issuer–API, API–database |
| Assumptions | TLS active; issuer registered; browser may face XSS |
| Threats | Token theft, replay, wrong audience, cross-tenant access |
| Impact | Invoice exposure, data tampering, forged requests |
| Controls | BFF, dedicated audience, minimal scope, resource authorization, TTL |
| Residual risk | XSS can still send requests through an active session |
| Testing | Wrong-audience token, expired token, revoked token, user accessing another tenant |
| Owner / decision | Responsible team and risk-acceptance owner |

This template can be stored alongside design documentation so token decisions can be revisited as the system evolves.

## 11. Threat-Driven Testing

A threat model is useful only when controls can be tested. Test suites should simulate both valid tokens and out-of-context tokens.

| Test Scenario | Expected Outcome |
| --- | --- |
| Token with invalid signature or tampered claims | Rejected |
| Token from an issuer not in the allowlist | Rejected |
| Token with valid issuer but wrong audience | Rejected |
| ID token sent to a resource server requiring an access token | Rejected |
| Expired or not-yet-valid token | Rejected |
| Token missing required scope | Rejected |
| Token with right scope yet subject does not own the resource | Rejected |
| Token with adversary-controlled issuer/key URL | No arbitrary fetch performed; rejected |
| Unreachable JWKS or nonexistent kid | Handled per fail-closed policy, never skip verification |
| Token passed into logs | Logs must mask/strip token value |
| Old refresh token reused after rotation | Detected and handled per policy |
| Copied bearer token | Exploitation window bounded; sender constraint verified if applied |
| Permissions revoked while JWT is unexpired | Revocation takes effect within defined SLA |

For every scenario, verify HTTP status, audit events, and that the system does not leak extra sensitive information in error messages.

## 12. Mistakes When Choosing JWT Without Threat Modeling

### Mistake A — Using JWT Thinking Stateless Is Always Better

JWTs can be verified offline, yet the system must still manage keys, rotation, JWKS, TTL, revocation, and stale claims. If immediate revocation is required, opaque tokens with introspection can lower resource-server complexity.

### Mistake B — Putting All User Info in the Payload

JWS does not hide the payload. Claims can be read by token holders, proxies, logs, or intermediate systems. Include only necessary info and do not use tokens as personal data stores.

### Mistake C — Verifying Only the Signature

A valid signature does not verify audience, token type, expiration, scope, tenant, or resource permissions. The entire required profile and policies must be checked.

### Mistake D — Using One Token for Every API

Overly broad audiences and scopes enlarge the blast radius if a token leaks. Issue tokens scoped to individual resource servers and tasks.

### Mistake E — Believing JWT Needs No State

If token revocation, replay detection, concurrent session limits, or immediate permission updates are needed, the system still requires central state or equivalent mechanisms.

### Mistake F — Thinking Encryption Solves Everything

JWE protects payload confidentiality and configured cryptographic authentication, yet does not automatically prove issuer identity, decide permissions, or prevent bearer token replay.

### Mistake G — Neglecting Key Operations

Picking RS256 without plans for private key protection, JWKS publishing, caching, rotation, and key-compromise response creates severe operational risk.

### Mistake H — Threat Modeling Only at Login Time

Tokens also travel through refresh, API gateways, service-to-service calls, logs, queues, and observability systems. The model must cover the full lifecycle.

## 13. Key Takeaways

- Threat modeling starts from **assets, adversaries, trust boundaries, and data flows**, not from "which JWT algorithm should we pick?".
- Explicitly define requirements for integrity, origin authentication, confidentiality, revocation, replay, privacy, and availability.
- JWT/JWS fits when self-contained claims and distributed verification are needed; you must accept and manage keys, stale claims, TTLs, and revocation.
- Opaque tokens/introspection or sessions may fit better when current state and rapid revocation are needed without self-contained claims.
- JWE is only needed when payload confidentiality is required; signatures are still needed if independent issuer authentication is required.
- Bearer tokens are easy to use yet carry replay risks if exposed; consider DPoP/mTLS for high-risk flows.
- Every option requires validating issuer, audience, token type, scope, and resource permissions, along with an incident response plan.
- Document trade-offs, assumptions, residual risks, and corresponding tests; update the threat model whenever architecture changes.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OWASP Threat Modeling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html)
