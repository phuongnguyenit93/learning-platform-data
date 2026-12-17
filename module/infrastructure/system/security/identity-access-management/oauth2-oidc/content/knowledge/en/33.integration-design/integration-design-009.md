# Pre-Production Threat Modeling

An OAuth 2.0 or OpenID Connect (OIDC) integration may pass test login flows while still harboring critical risks in live deployment. For instance, a redirect URI might allow redirecting to external domains, access tokens might be written into logs, an API might accept tokens meant for another audience, or an intermediary service might forward tokens to an unauthorized resource server. These flaws typically sit at boundaries between components and cannot be caught merely by clicking through a login screen.

**Threat modeling** is the process of identifying assets, principals, data flows, trust boundaries, ways attackers can abuse the system, and corresponding controls. For OAuth/OIDC, a threat model must cover the authorization server, identity provider, clients, browsers or native apps, APIs/resource servers, token storage systems, gateways, downstream services, and key operations. The outcome must yield evidence-backed decisions: which risks are mitigated, which remain, who owns them, and what conditions must be satisfied prior to go-live.

Within module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, threat modeling is an integration design step for web, mobile, and service workloads. It applies at a general protocol, architectural, and operational level, independent of Java, Spring, or Spring Security.

## 1. What questions does a threat model answer?

Before releasing an integration into production, the team must be able to answer:

1. Which assets does the system protect: identities, authorization codes, access tokens, refresh tokens, sessions, API data, signing keys, or consent?
2. Who participates: users, clients, authorization servers, identity providers, resource servers, workloads, administrators, and third parties?
3. Which components and trust boundaries does data cross?
4. Which data can attackers steal, tamper with, replay, forge, or redirect?
5. If one component is compromised, which resources can an attacker reach?
6. Which controls prevent, detect, contain, or recover from each risk?
7. What evidence proves the controls work in the production configuration?
8. Who accepts residual risks, for how long, and under what conditions?

A threat model is not merely a vulnerability checklist. It is a testable description of the system, its assumptions, and its security decisions. Whenever architecture, issuers, client types, token formats, redirect URIs, resource servers, or data flows change, the threat model must be updated.

## 2. Defining scope and assessment goals

Do not start by listing every conceivable OAuth attack. First, scope the specific integration under review:

- Is the application server-rendered web, a browser-based SPA, a mobile/native app, a CLI, or a backend service?
- Is OAuth used for authorization, OIDC for authentication, or both?
- Is the client public or confidential? Where are credentials protected?
- Is the authorization server/OP internal, a SaaS provider, or federated across multiple issuers?
- Is Authorization Code, Device Authorization, Client Credentials, or Token Exchange used?
- Are tokens JWT or opaque; do APIs verify locally or via introspection?
- Are refresh tokens, SSO logout, federation, multi-tenancy, or service-to-service delegation present?
- Which sensitive resources and data are in scope?

Scope should also record external components outside the team's control. For example, an application may trust a partner IdP to authenticate users while not controlling how the IdP stores passwords or enforces MFA. In that case, the threat model must document assumptions about the IdP and define resource-tenant controls to cap permissions if the IdP is compromised.

## 3. Enumerating actors and system components

An OAuth/OIDC model typically involves the following actors and components:

| Actor/component | Role | Security questions |
|---|---|---|
| Resource Owner / end user | User requesting access to resources. | Exposed to phishing, session theft, or deceptive consent? |
| Client / Relying Party | Application initiating authorization requests and using tokens. | Public or confidential? Where are tokens and credentials stored? |
| Authorization Server / OpenID Provider | Authenticates, handles consent, issues codes and tokens. | Are issuer, endpoints, keys, client registrations, and policies trusted? |
| User-Agent | Browser or external browser performing redirects. | What data can URLs, cookies, history, extensions, and referrers leak? |
| Resource Server / API | Verifies access tokens and protects resources. | Does it check audience, scope, tenant, and object-level permissions? |
| API Gateway / reverse proxy | Routes traffic and may validate tokens at the edge. | Could it log tokens or forward tokens to the wrong destination? |
| Downstream service | Service called subsequently. | Does the token have the right audience? Is delegation explicit? |
| Key/secret management | Stores signing keys, client keys, certificates, and secrets. | Who can read, use, rotate, or export keys? |
| Operations / administrator | Deploys, configures, supports, and handles incidents. | Are admin permissions overly broad? Are config changes audited? |

Never collapse authorization server, identity provider, client, and resource server into one "OAuth" box. Each role holds separate responsibilities and trust boundaries, even when a single vendor implements several roles.

## 4. Drawing data-flow diagrams and trust boundaries

Diagram actual data flows for each client type. Mark where requests, responses, tokens, cookies, keys, metadata, and user data travel. General diagram:

```mermaid
flowchart LR
    U[User] -->|Browser / native app| C[OAuth/OIDC Client]
    C -->|Authorization request| AS[Authorization Server / OP]
    AS -->|Code or JARM response| C
    C -->|Token request + PKCE verifier| AS
    AS -->|Access token / ID Token| C
    C -->|Access token| GW[API Gateway]
    GW --> RS[Resource Server]
    RS --> DB[(Data and tenants)]
    C --> K[Token / session storage]
    AS --> KM[Signing key / KMS]
    RS --> JWKS[Trusted JWKS / introspection]
```

On the diagram, identify at least the following trust boundaries:

- User device and network vs. organizational infrastructure.
- Browser/user-agent vs. client backend.
- Client vs. authorization server.
- Authorization server vs. resource server.
- API gateway vs. downstream services.
- Tenant A vs. Tenant B.
- Production vs. staging, development, and CI/CD.
- Application vs. secret manager, KMS/HSM, and logging systems.

Any flow crossing a trust boundary must specify how data is verified, encrypted, restricted, or sanitized. Never treat a private network, shared cloud account, or shared cluster as sufficient reason to trust every service unconditionally.

## 5. Identifying assets and security objectives

Assets requiring protection extend beyond access tokens. They can be grouped as:

| Asset group | Examples | Protection objectives |
|---|---|---|
| User credentials | Passwords, MFA sessions, recovery methods. | Never collected by clients or third parties outside trusted authentication flows. |
| Authorization transaction | `state`, `nonce`, PKCE verifier, authorization code. | Confidentiality, integrity, binding to exact request, single-use. |
| Tokens | Access tokens, refresh tokens, ID Tokens, Logout Tokens. | Correct issuer/audience, uncompromised, no replay beyond scope. |
| Sessions | OP sessions, RP sessions, device sessions. | Resistant to session fixation/theft and revocable within proper scope. |
| Client credentials | Client secrets, private keys, certificates, workload identities. | Only authorized workloads can authenticate and use them. |
| Signing/encryption keys | AS signing keys, client decryption keys, mTLS keys. | Confidentiality, integrity, rotation, and revocation capability. |
| Consent/grants | User consent, admin consent, authorization grants. | Accurate client, user, tenant, resources, and approved permissions. |
| APIs/data | Profiles, orders, payments, documents, tenant data. | Confidentiality, integrity, availability, and accurate authorization. |
| Audit/configuration | Issuer allowlists, redirect URIs, policies, logs. | Protected from unauthorized modification and fully traceable. |

For each asset, document owner, storage location, lifetime, read/write accessors, and impact of disclosure, tampering, or deletion. For example, a refresh token can live long and mint new access tokens, therefore requiring stronger protection than a short-lived authorization code.

## 6. STRIDE analysis and abuse cases

STRIDE categorizes threats into six groups and can systematically review each component and data flow:

| Category | Question | OAuth/OIDC examples |
|---|---|---|
| Spoofing | Who or which component can an attacker impersonate? | Spoofing an issuer, client, redirect endpoint, or workload identity. |
| Tampering | Which data can be altered? | Altering authorization responses, scopes, tenant IDs, or callback parameters. |
| Repudiation | Can actions be denied due to missing evidence? | Missing audit trails for admin consent, token exchange, or redirect URI edits. |
| Information Disclosure | Which credentials or data can leak? | Tokens in logs, URLs, crash dumps, browser storage, or traces. |
| Denial of Service | Which component can be disrupted? | Flooding token endpoint, introspection, JWKS refreshes, or callbacks. |
| Elevation of Privilege | How can privileges be escalated? | Scope/audience escalation, BOLA, tenant crossing, or confused deputy. |

STRIDE does not replace flow-based analysis. A single risk may span multiple categories. For instance, authorization code injection can involve tampering while leading to elevation of privilege. Alongside STRIDE, write action-oriented abuse cases: "Attacker controls browser session, alters redirect URI, captures victim's code, and exchanges code for tokens."

## 7. Analyzing authorization requests and callbacks

This surface frequently traverses browsers and external inputs. Threat modeling must check:

- Are redirect URIs registered strictly and validated consistently at both the authorization endpoint and token exchange?
- Are there open redirects, wildcard hosts, wildcard paths, or dynamic callbacks driven by query/headers?
- Does the client generate random `state` per transaction and verify it on callback?
- Does Authorization Code Flow enforce PKCE `S256` for public clients and per policy for confidential clients?
- Does OIDC generate `nonce` and verify it in the ID Token?
- Do multi-issuer clients bind transactions to the intended issuer to prevent mix-up attacks?
- Does the callback reject ambiguous responses, duplicate parameters, or already-used transactions?
- Are error responses handled safely without rendering HTML or automatically opening untrusted URLs?
- Can query strings, fragments, or form bodies be logged or leaked to other pages?

### Abuse case: stolen authorization code

An attacker captures a code from callback URLs, browser history, logs, or insecure redirect URIs and attempts to exchange it at the token endpoint.

Required controls:

1. Authorization codes have short lifetimes and single-use enforcement.
2. PKCE `S256` binds the code to the client-held verifier.
3. Redirect URIs use exact matching.
4. Client authentication is enforced for confidential clients.
5. `state` and OIDC `nonce` are verified in their respective roles.
6. Callbacks and token exchanges never write codes/verifiers to logs.

## 8. Analyzing issuers, discovery, and key distribution

Discovery and JWKS are trusted configuration sources for clients and resource servers. A wrong issuer or tampered metadata leads to flawed token validation.

Threat modeling must ask:

- Where are issuers configured and who approves them?
- Does the client accept issuers from query parameters, email domains, or unverified tokens?
- Can an attacker control the discovery URL to trigger SSRF or load metadata from arbitrary hosts?
- Does `issuer` inside metadata match the expected issuer strictly?
- Is JWKS fetched from the URL bound to the trusted issuer?
- When `kid` is missing, does the system refresh JWKS from the trusted source within limits or fail open?
- Do key rotations include proper overlap and procedures for private key compromise?
- Are TLS certificates, DNS, proxies, and metadata caches protected?

Never fetch metadata/JWKS from `jku`, `x5u`, or URLs supplied by unverified JWTs. Never let users input arbitrary issuers that cause the backend to fetch URLs without an allowlist, SSRF protections, and an onboarding workflow.

## 9. Analyzing client types and client authentication

Client classification is foundational because public clients cannot protect static secrets like confidential backends.

| Client type | Examples | Core risks |
|---|---|---|
| Confidential web client | Web app with backend. | Secrets/private keys leaked via configs, logs, CI/CD, or operational access. |
| Browser-based SPA | JavaScript running in browser. | XSS, token exposure, malicious dependencies, browser storage, and cookie CSRF. |
| Native/mobile app | App installed on device. | Compromised device, custom URI scheme interception, local storage, and embedded secrets. |
| CLI/device | Terminal tool or input-constrained device. | Shell history, terminal output, device code phishing, and credential caches. |
| Machine-to-machine client | Service, worker, or automation. | Workload credential theft, overly broad client permissions, and lateral movement. |

Evaluate client authentication methods: `client_secret_basic`, `private_key_jwt`, mTLS, or workload identity per AS capabilities. Client secrets packaged in SPAs/mobile binaries are not trustworthy secrets. For public clients, favor PKCE and appropriate sender constraints rather than pretending a client is confidential via obfuscation.

## 10. Analyzing token lifecycles and replay

Tokens have distinct purposes, audiences, and lifecycles. Threat modeling must trace tokens from issuance through storage, usage, refresh, and revocation.

| Token | Primary risks | Controls to evaluate |
|---|---|---|
| Authorization code | Interception, injection, replay. | PKCE, short lifetime, one-time use, exact redirect URI. |
| Access token | Theft, replay, wrong audience, overly broad scope. | TLS, short TTL, audience/scope restrictions, sender constraint, revocation strategy. |
| Refresh token | Theft and prolonged minting of new access tokens. | Secure storage, rotation/reuse detection or sender constraint, revocation. |
| ID Token | Replay or misuse as an API credential. | Verify OIDC claims, nonce, issuer/audience; never substitute for access token. |
| Logout Token | Forgery, replay, or logging out wrong session. | Verify signature/issuer/audience/event/`jti` and correlate by `sid`/`sub`. |
| Token Exchange output | Delegation abuse, audience/scope escalation. | Subject/actor policy, target allowlist, scope ceiling, short TTL, and audit. |

For JWT access tokens, resource servers verify locally and cannot detect recent revocations without additional mechanisms. For opaque tokens, introspection provides centralized status at the cost of network dependencies and cache trade-offs. The threat model must explicitly state the maximum window during which a revoked token may still be accepted.

## 11. Analyzing refresh tokens and sessions

Refresh tokens generally carry high value because they can mint fresh access tokens. Verify:

- Where are refresh tokens stored, who can read them, and are they backed up or logged?
- Are rotation, reuse detection, or sender constraints enforced?
- When reuse of an old refresh token is detected, does the AS revoke the token family/grant or only reject the single request?
- Are appropriate idle timeouts and absolute lifetimes configured?
- Are local logout, SSO logout, and token revocation clearly distinguished?
- Do session cookies enforce `Secure`, `HttpOnly`, `SameSite`, and server-side invalidation?
- How are session fixation, concurrent sessions, device management, and account recovery handled?
- When a user is disabled or guest membership is revoked, how are active sessions and refresh tokens affected?

### Abuse case: refresh token replay

An attacker extracts a refresh token from storage or backups. If the AS accepts long-lived refresh tokens without rotation/reuse detection, the attacker can continuously mint new access tokens.

Controls include secure storage, rotation or sender constraints, reuse detection, token family revocation, lifetime caps, and auditing anomalous refresh events. Never assume deleting a cookie in one RP revokes the refresh token at the AS.

## 12. Analyzing resource servers and API authorization

Access token validation is necessary, yet APIs must also check permissions for specific actions and data objects.

Resource servers must verify per token profile:

- Signature or introspection status.
- `iss` matches a trusted issuer.
- `aud` targets the current API.
- `exp`, `nbf`, and time constraints.
- Scopes/permissions required by the endpoint/action.
- Token type and sender constraints if used.
- Subject, client, actor, and tenant context per policy.
- Object-level authorization and business state.

Additional questions:

- Do any endpoints verify only authentication without checking object permissions?
- Do list/search/export/bulk APIs omit tenant filters?
- Does a gateway verify tokens while downstream trusts gateway-added identity headers without a clear trust boundary?
- Are access tokens forwarded to services not listed in their audience?
- Are ID Tokens mistakenly accepted as bearer tokens for APIs?
- Is CORS mistakenly relied upon as an authorization control? CORS does not replace server-side authentication and authorization.

### Abuse case: valid signature, wrong audience

An attacker obtains a token issued for Orders API and sends it to Payments API. If Payments API verifies only signature and expiry while skipping `aud`, the token may be accepted outside its intended scope.

Controls include audience restrictions, scope/resource policies, and independent verification at every resource server. Never rely on a gateway as the sole enforcement layer if downstream services can be called directly.

## 13. Analyzing federation and multi-tenancy

With multiple issuers or tenants, the threat model must pin down trust mappings accurately:

- Which issuer is trusted for which client or tenant?
- Are identities keyed by `(iss, sub)` or a verified internal mapping?
- How are home tenants and resource tenants distinguished?
- Are guest invitations bound to specific identities with expiry/one-time use?
- Does tenant context come from trusted claims/server-side membership or client inputs?
- Can group/role claims grow stale or exceed size limits?
- Does admin consent grant overly broad application permissions?
- When a user leaves a home tenant or guest membership expires, how are current tokens/sessions invalidated?

Never rely solely on email, domain hints, or client-supplied `X-Tenant-ID`. Resource servers must enforce membership, tenant boundaries, and object-level permissions. When a user spans multiple tenants, policies must pinpoint the active tenant for each transaction.

## 14. Analyzing token forwarding, delegation, and service-to-service

In microservice architectures, tokens may traverse gateways and multiple services. Every forward is a trust decision.

Threat modeling must evaluate:

- Does Service A forward raw bearer tokens to B even when tokens are scoped only for A?
- Does B verify audience and issuer independently?
- Can a service be tricked into exercising its own privileges on behalf of a subject (confused deputy)?
- Does Token Exchange enforce audience/resource allowlists and per-client scope ceilings?
- Are subject and actor distinguished in delegation contexts?
- Are workload identities separated from user identities?
- Can HTTP client redirects leak `Authorization` headers to other origins?
- Can SSRF cause a service to send tokens to attacker-controlled URLs?

If A needs to call B on behalf of a user, consider RFC 8693 Token Exchange to obtain a fresh token for B with minimal scopes. If A calls using its own workload privileges, use a dedicated client/workload identity. Never treat forwarding original tokens as the default pattern.

## 15. Analyzing consent and administrative permissions

Consent is both an asset and an authorization decision. Threat modeling must ask:

- Do users understand which application is requesting permissions and for which resources?
- Do scopes exceed the client's actual functionality?
- Are delegated permissions and application permissions clearly separated?
- Is admin consent approved by tenant, owner, and purpose?
- Can consent/grants be inspected, revoked, or reviewed?
- Can an application alter redirect URIs, publisher metadata, or scopes without review?
- Can consent screens be spoofed or abused for phishing?

Do not treat a user clicking "Accept" as proof that scopes were well designed. Clients should request only necessary permissions; AS and resource servers must enforce granted limits. Tenant-wide or app-only permissions require separate approval and auditing.

## 16. Analyzing logout and revocation

Logout spans multiple layers: local RP sessions, OP SSO sessions, token revocation, front-channel/back-channel logout, and downstream sessions. The threat model must clarify the exact guarantee behind a "Sign out" button.

- Does local logout invalidate server-side sessions and clear cookies with exact domain/path?
- Does RP-Initiated Logout use `end_session_endpoint` from trusted issuer metadata?
- Is `post_logout_redirect_uri` registered strictly?
- Is logout `state` random, short-lived, single-use, and verified?
- Are Back-Channel Logout Tokens verified for signature, issuer, audience, `events`, `jti`, `sid`/`sub`, and rejection of `nonce`?
- Can duplicate or delayed events accidentally terminate a newer session?
- How long do already-issued tokens remain valid after logout/revocation?
- Do all nodes, caches, background jobs, and other RPs synchronize state?

Never report "signed out of all applications" merely because the OP redirected back to the callback. Require evidence and define acceptable synchronization windows.

## 17. Risk ranking and remediation prioritization

After identifying threats, assess risk by impact and likelihood. A simple matrix can guide prioritization:

| Level | Evaluation guidance | Examples |
|---|---|---|
| Critical | Broad privilege compromise, sensitive data exposure, or authentication/authorization bypass with practical exploitability. | Private signing key leaked; wrong-audience tokens accepted across APIs; privileged client exchanges into unrestricted admin resources. |
| High | Account takeover, token replay, or significant unauthorized access to important data. | Refresh token theft without rotation; redirect URI allows authorization code capture. |
| Medium | Limited impact or requires additional exploitation prerequisites. | Internal logs capture session metadata without tokens; slow logout propagation in some RPs. |
| Low | Minor impact, hard to exploit, with compensating controls. | Missing operational alert that does not alter authorization decisions. |

Assessments should document:

- **Impact:** affected data, users, tenants, or services.
- **Likelihood:** ease of exploitation, exposure, required privileges, and feasibility of attacker preconditions.
- **Exploit path:** steps an attacker must take and exploited components.
- **Existing controls:** current controls and evidence they work.
- **Residual risk:** remaining risk after controls are applied.
- **Owner/due date:** accountable owner and remediation deadline.

Never use scores to mask a proven exploit path. If a flaw allows unauthorized cross-tenant data access, prioritize per real impact and organizational policy.

## 18. Selecting risk treatments

For each threat, choose one or more treatments:

1. **Avoid:** remove unnecessary features or flows, e.g., eliminate Password Grant.
2. **Mitigate:** enforce PKCE, exact redirect URIs, audience restrictions, secure storage, or rate limits.
3. **Detect:** audit token exchanges, alert on refresh token reuse, monitor issuer/key mismatches.
4. **Limit blast radius:** least-privilege scopes, short token TTLs, tenant isolation, sender constraints, and dedicated workload identities.
5. **Recover:** revocation, key rotation, credential resets, session invalidation, and incident response.
6. **Accept:** only when an authorized owner approves residual risk with justification, expiration date, and compensating controls.

Never mark a threat "mitigated" merely because a setting exists. Verify the setting applies to the right client/resource/tenant, is active in production, and passes both positive and negative tests.

## 19. Threat and control matrix for OAuth/OIDC

| Threat | Affected assets | Preventive/detective controls |
|---|---|---|
| Authorization code interception | Authorization code, session. | Authorization Code + PKCE `S256`, exact redirect URI, short-lived one-time code. |
| CSRF/login CSRF | Browser transaction and session. | `state`, transaction binding, CSRF defenses for cookie-based endpoints. |
| OIDC replay/mix-up | Authentication response, ID Token. | Issuer binding, `nonce`, audience validation, transaction-specific issuer. |
| Open redirect | Code/tokens and user navigation. | Exact redirect registration, eliminate open redirects, destination allowlists. |
| Token theft/replay | Access/refresh tokens. | TLS, secure storage, redacted logs, short TTL, rotation, DPoP/mTLS where suitable. |
| Wrong audience | API data/actions. | Resource-specific audience and validation at each API. |
| Scope/role escalation | Privileged operations. | Least privilege, server-side policies, admin consent reviews. |
| BOLA/IDOR | Objects and tenant data. | Object-level authorization, tenant predicates, negative tests. |
| Client credential compromise | Token endpoint and downstream APIs. | KMS/secret manager, workload identity, rotation, client allowlists, kill switch. |
| SSRF/discovery abuse | Metadata, JWKS, token, or internal endpoints. | Trusted issuer registry, URL allowlists, egress controls, DNS/IP validation. |
| Refresh token reuse | Long-lived grants. | Rotation/reuse detection or sender constraints, family revocation. |
| Logout desynchronization | RP sessions, API access. | Back-channel/front-channel policies, session mapping, token lifecycles, reconciliation. |
| Federation trust abuse | Identity and tenant membership. | Issuer onboarding, `(iss, sub)` binding, tenant membership validation. |
| DoS against AS/RS | Availability. | Rate limits, quotas, timeouts, bounded JWKS refreshes, circuit breakers. |

This matrix is a starting point. Every system must add threats specific to its flows, data, providers, and sensitivity.

## 20. Pre-go-live test plan

A threat model has value only when controls are tested. Build test cases for normal flows and rejection cases:

| Test | Expected behavior |
|---|---|
| Missing, wrong, or replayed `state` | Client rejects callback and creates no session. |
| Wrong or missing PKCE verifier | Token endpoint rejects code exchange per policy. |
| Redirect URI off by one character | AS rejects request. |
| Response from an issuer different from transaction | Client rejects mix-up. |
| ID Token with wrong `iss`, `aud`, `exp`, or `nonce` | Client rejects authentication. |
| Access token with wrong audience | Resource server rejects. |
| Token lacking required scope | API denies corresponding action. |
| Valid token targeting wrong object/tenant | API denies without leaking out-of-scope data. |
| Refresh token reuse | AS detects reuse or rejects per policy. |
| Revoked client credential | Token endpoint rejects client. |
| Missing `kid`/JWKS failure | System refreshes from trusted source within bounds or fails closed. |
| Forged or replayed logout event | RP rejects or processes idempotently per verified event. |
| Tokens in logs/tracing | Zero raw credentials in logs, traces, or analytics. |
| Outbound redirect from HTTP client | `Authorization` header never forwarded to untrusted origins. |
| Token exchange requesting out-of-allowlist audience/scope | AS rejects or grants only policy-permitted subset. |

Run tests against production-equivalent configurations, not solely mocked environments. Record client versions, issuers, metadata, redirect URIs, policies, token profiles, and test results. For external providers, archive configuration evidence or relevant attestations while still testing everything under organizational control.

## 21. Go-live gate: minimum release criteria

An integration should not enter production unless criteria applicable to its scope are satisfied:

- [ ] Data-flow diagrams, actors, trust boundaries, and assets have been reviewed.
- [ ] Issuers/OPs are approved; discovery metadata and JWKS come from trusted sources.
- [ ] Client types, redirect URIs, and client authentication are properly classified/configured.
- [ ] Authorization Code uses PKCE `S256`; `state` and OIDC `nonce` are handled properly.
- [ ] No deprecated or threat-model-inappropriate flows are enabled.
- [ ] Access tokens have appropriate audience, scopes, TTL, and token types.
- [ ] Resource servers validate tokens and enforce object/tenant authorization.
- [ ] Refresh tokens, sessions, logout, and revocation have defined lifecycles.
- [ ] Client credentials, signing keys, and encryption keys have owners, storage, rotation, and recovery plans.
- [ ] Logs/traces contain zero tokens, secrets, authorization codes, or PKCE verifiers.
- [ ] Critical negative security tests pass with recorded evidence.
- [ ] Critical/High threats are remediated or covered by valid risk acceptance decisions.
- [ ] Monitoring, alerting, incident response, and rollback plans are ready.
- [ ] Operational owners, review cadence, and threat-model re-evaluation triggers are assigned.

Go-live approval must rest on control evidence, not merely a working login demo. If unresolved Critical/High risks remain, an authorized decision-maker must sign off under formal risk acceptance; delivery teams must not waive them just to meet release dates.

## 22. Threat model example: mobile app calling APIs through a gateway

A mobile app uses OIDC Authorization Code + PKCE to sign in. The app receives an access token with audience set for an API gateway. The gateway routes to Orders API; Orders API may call Inventory API.

### Assets and assumptions

- Access tokens and refresh tokens on the device.
- PKCE verifier and authorization transaction.
- User sessions and tenant memberships.
- Orders and Inventory data.
- Client registrations, issuer metadata, and signing keys.
- Assumption that the IdP and TLS trust chain are properly governed.

### Prioritized threats

1. Malware on the device steals the refresh token.
2. Attacker uses a gateway-targeted token to call Inventory API directly.
3. Gateway logs the `Authorization` header.
4. Orders API forwards the bearer token to Inventory despite mismatched audience.
5. Guest alters a tenant ID to access another tenant's orders.
6. Orders service client credential or workload identity is compromised.

### Controls

- Use external user-agent, PKCE `S256`, proper native app redirect URI, and `state`/`nonce`.
- Store refresh tokens in OS secure storage; enforce rotation/reuse detection or sender constraints if supported.
- Narrow token audiences; each API validates audience independently.
- Gateway redacts `Authorization` headers; traces carry only correlation IDs.
- Orders uses Token Exchange to obtain an Inventory-scoped token, or a dedicated workload identity per business design.
- Tenant context comes from trusted membership/claims; queries enforce tenant predicates and object-level authorization.
- Workload credentials are managed via secret manager/KMS with rotation and a kill switch.

### Go-live evidence

- Tests with invalid redirect URI, `state`, PKCE, and `nonce` are rejected.
- Wrong-audience tokens are rejected by both the gateway and APIs.
- Guests cannot switch tenants or read unshared objects.
- Logs/traces verified free of raw tokens.
- Refresh token reuse and credential revocation drills completed.
- Incident response can identify client, subject, actor, audience, and timestamp without storing raw tokens.

## 23. Operations, monitoring, and updating the threat model

Threat modeling does not end on go-live day. The following changes must trigger a review:

- Adding issuers, tenants, client types, redirect URIs, or resource servers.
- Changing grants, response modes, token formats, scopes, or audiences.
- Enabling Token Exchange, federation, admin consent, or new workload identities.
- Modifying session stores, gateways, proxies, caches, log pipelines, or secret managers.
- Key rotation, key compromise, refresh token reuse, or security incidents.
- Changing IdP/AS vendors, SDKs, browser policies, or mobile platforms.
- New CVEs, RFCs/BCPs, or security advisories impacting active flows.

Monitor signals such as abnormal authorization failures, redirect mismatches, issuer/audience mismatches, refresh reuse, anomalous token exchanges, JWKS refresh failures, logins from new devices, and cross-tenant access attempts. Logs must support investigation without storing raw tokens or secrets.

Every threat should have an owner, status, controls, test evidence, residual risk, and next review date. Whenever a control is disabled, configs shift, or telemetry invalidates an assumption, re-evaluate risk severity.

## 24. Threat and decision record template

The following template can track each threat:

```yaml
threat_id: OIDC-THREAT-014
title: Access token forwarded to wrong-audience resource server
component: Orders API -> Inventory API
asset: Access token and Inventory data
actor: Attacker controlling request or Orders workload
preconditions:
  - Orders API receives bearer token intended for Orders API
  - Outbound client can forward Authorization header
attack_path:
  - Attacker triggers request causing Orders to call Inventory
  - Orders forwards original token
  - Inventory skips audience validation
impact: Unauthorized access to Inventory data
likelihood: Medium
severity: High
controls:
  - Inventory validates aud independently
  - Orders uses token exchange or workload identity
  - Outbound client never forwards tokens to non-allowlisted origins
verification:
  - Test token with aud=Orders at Inventory must be rejected
owner: API Platform
status: Mitigated
residual_risk: Low
review_trigger: Change in service topology or token policy
```

This template is an internal tracking format; values must be replaced with actual system specifics. Never record access tokens, refresh tokens, private keys, or secrets in threat registers.

## 25. Pre-production threat modeling checklist

- [ ] Scope, client types, issuers, grants, resource servers, and in-scope data defined.
- [ ] Actors, components, assets, and trust boundaries enumerated.
- [ ] Data-flow diagrams drawn for every client type and service-to-service path.
- [ ] STRIDE and abuse cases analyzed for each flow.
- [ ] Authorization requests, redirect URIs, `state`, PKCE, `nonce`, and issuer binding checked.
- [ ] Discovery, JWKS, TLS, SSRF, and key rotation checked.
- [ ] Client authentication and credential protection checked.
- [ ] Access tokens, refresh tokens, ID Tokens, audiences, scopes, and replay checked.
- [ ] API authorization, tenant boundaries, and object-level access checked.
- [ ] Consent, admin permissions, federation, and guest lifecycles checked.
- [ ] Token forwarding, token exchange, and confused deputy risks checked.
- [ ] Logout, revocation, caching, and session consistency checked.
- [ ] Logging, monitoring, rate limiting, availability, and incident response assessed.
- [ ] Risks ranked, owners assigned, and Critical/High threats addressed prior to go-live.
- [ ] Positive/negative security tests executed on production-like configurations.
- [ ] Evidence, residual risks, acceptance decisions, and review dates archived.

## References

- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8414 – OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 9207 – OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP Threat Modeling](https://owasp.org/www-community/Threat_Modeling)
