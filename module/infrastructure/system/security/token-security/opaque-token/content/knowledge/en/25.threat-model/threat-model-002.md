# Potential Attackers

## 1. Starting from the Question: Who Can Attack the Token System?

In OAuth 2.0, an **opaque access token** is an unpredictable value that carries no structured claims that a Resource Server (RS) can self-read to determine permissions. The RS typically must query the **Authorization Server (AS)** via **token introspection** (RFC 7662), then check the `active` status, audience, scope, lifetime, and resource access permissions.

This design gives the AS a centralized control point over token validity and revocation, but **it does not mean tokens cannot be stolen, replayed, or abused**. An opaque value may reveal zero content yet still remain a **bearer credential**: anyone possessing it can attempt to call authorized APIs, unless sender constraints or other controls exist.

When building a **threat model**, the question “who is the attacker?” must be more precise than “Internet hackers”. An actor can be:

- An unauthenticated outsider looking for tokens in logs or over the network.
- An authenticated user attempting to access another user's resources.
- A legitimate OAuth Client application that has been compromised or has malicious intent.
- A **Resource Server** trusted for one audience trying to use a token at a different audience.
- An operator, administrator, or contractor with access to logs, caches, or secrets.
- A compromised infrastructure component: gateway, CI/CD, DNS, reverse proxy, Redis, database, or AS instance.
- A bot overloading introspection to disrupt the token verification system.

Each group has **different capabilities, positions relative to trust boundaries, and objectives**. You must describe what they can **read, modify, send requests to, and whom they can impersonate**; only then should you select mitigations.

This lesson belongs to the **Threat model** chapter, topic **Potential Attackers**, in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The context covers opaque token mechanisms, differences from JWT, verification via introspection, managing scope/audience/expiration/revocation/caching, and fault tolerance.

> **Principle:** **A threat actor is a capability model, not necessarily a type of person.** A legitimate Client can become an entry point; an insider with administrative privileges can still bypass policies; an attack can transition across multiple capability groups as it escalates.

## 2. Learning Outcomes

Learners should be able to:

1. List assets to protect in an OAuth 2.0 flow and the relevant trust boundaries.
2. Classify attackers by **foothold**, **privileges**, and **compromised assets**, not merely by “external/internal” labels.
3. Distinguish token theft, Bearer replay, refresh-token reuse, token substitution, privilege escalation, and DoS.
4. Determine **which capability classes are blocked** by scope, audience, sender constraints, introspection, rotation, and revocation.
5. Spot flawed assumptions such as “opaque tokens cannot be read so they cannot leak”, “`active=true` is enough”, or “the API Gateway already authenticated so the backend needs no checks”.
6. Build scenarios with **precondition → path → action → impact → evidence → control**.
7. Propose testing, logging, alerting, and incident response based on **risk level** and blast radius.

## 3. Sample System Scope and Trust Flow Diagram

Suppose a Tasks and Billing platform has:

- **Authorization Server (AS):** `https://auth.example.com`.
- **OAuth Clients:** Web BFF `tasks-web-bff`, mobile `tasks-mobile`, service `report-worker`.
- **Resource Servers:** Tasks API `https://tasks-api.example.com` and Billing API `https://billing-api.example.com`.
- **Authoritative token store:** stores opaque access/refresh token states, grants, expiry, and revocation.
- **Caches:** token-store cache at AS and introspection cache at RS/gateway.
- **Administrative channel:** admin API for revoking sessions/grants/tokens per permissions.

```mermaid
flowchart LR
    U[Resource Owner / User] --> CL[OAuth Client Web / Mobile / BFF]
    CL -->|Authorization / Token request| AS[Authorization Server]
    AS --> DB[(Authoritative Token & Grant Store)]
    AS --> K[(AS Token Cache)]
    CL -->|Opaque Bearer Access Token| GW[API Gateway]
    GW --> TASKS[Tasks Resource Server]
    GW --> BILL[Billing Resource Server]
    TASKS -->|Introspection| AS
    BILL -->|Introspection| AS
    TASKS --> RC[(RS Introspection Cache)]
    BILL --> BC[(RS Introspection Cache)]
    SEC[Security Admin] --> M[Admin Management API]
    M --> AS
    EXT[Potential Attacker] -.->|Web / Client / Credential / Service paths| CL
    EXT -.->|Malicious request| GW
```

Dashed lines indicate **potentially exploitable points**; attackers do not automatically have database or admin API access. A threat model must tie each path to concrete **preconditions**.

### 3.1. Assumptions That Must Be Explicitly Stated

Initial model example:

| Assumption | What Must Be Verified |
|---|---|
| All token and introspection endpoints use TLS. | Does any proxy/edge terminate TLS, and how is upstream TLS protected? |
| Opaque access tokens have sufficiently high entropy. | Does the token generator use CSPRNG without predictable IDs? |
| RS trusts only the configured AS. | Can introspection URLs be replaced by Client-supplied input? |
| Each API has a clear expected audience. | Do the gateway/backend check `aud` matching the route/issuer? |
| RS requires caller authentication at introspection. | Are RS credentials scoped, rotated, and protected from exposure? |
| Refresh token rotation has atomic state. | Can multi-node/failover double-consume an RT? |
| Caches have TTL and invalidation. | How long after a commit does revocation reach every RS? |
| Admin API restricts tenant and target. | Are there IDOR/BOLA vulnerabilities or shared superadmin credentials? |

If an assumption has not been verified, mark it **UNKNOWN** instead of treating it as an existing control.

## 4. Assets Attackers Want to Obtain or Control

| Asset | Value to Attacker | Impact If Exposed/Modified |
|---|---|---|
| **Opaque access token** | Call RS within granted lifetime and permissions. | Unauthorized API access, data leakage, or business operations. |
| **Refresh token** | Request new access tokens repeatedly if AS accepts. | Maintain access beyond a single access token's lifetime. |
| **Authorization code** | Exchange for tokens if Client/PKCE/redirect bindings are bypassed. | Hijack a grant within the code validity window. |
| **Client secret/private key/certificate** | Impersonate confidential Client at AS. | Request new tokens, break isolation between services. |
| **DPoP private key or mTLS private key** | Provide proof of possession. | Bypass sender constraints when paired with stolen token. |
| **AS token/refresh-family state** | Determines token active/revoked/current state. | Resurrect revoked tokens, create successors, or alter permissions. |
| **Audience/scope/subject/tenant metadata** | Defines token permissions. | Cross-API, cross-tenant, or privilege escalation if improperly modified. |
| **Introspection credential and endpoint** | Query AS for token state, possibly access metadata per permissions. | Metadata leakage, increased AS load, impersonating RS, or creating an oracle. |
| **AS/RS cache and invalidation** | Copies of security decisions. | Stale `active=true` after revocation or cache poisoning. |
| **Audit/telemetry** | Know which tokens are used, routes, principals, and incidents. | Credential leakage, erasing tracks, sabotaging investigations, or causing false alarms. |
| **Admin session and management privilege** | Revoke/disable Clients, grants, or users. | Disrupt availability or mask hijacking. |
| **Business data at RS** | Ultimate target: tasks, invoices, payments, reports. | Read, alter, or delete data without authorization. |

### 4.1. Confidentiality, Integrity, and Availability

- **Confidentiality:** prevent attackers from reading raw tokens, secrets, or business data.
- **Integrity:** prevent modifying token state, audience, scope, authorization decisions, or audits.
- **Availability:** prevent attacks from paralyzing token/introspection endpoints or RSs, without sacrificing security by **failing open**.
- **Accountability:** record who requested, who was allowed, what was blocked, and whether revocation took effect.

**Revocation correctness** and **investigability** must be treated as security properties, not just latency/uptime metrics.

## 5. Critical Trust Boundaries

A **trust boundary** is a boundary where data passes from a less-trusted party to a party with authority to make security decisions.

| Boundary | Data Crossing Boundary | Attack Scenarios |
|---|---|---|
| Browser/mobile → Client backend | Session cookies, redirects, authorization codes, proofs, requests. | XSS, CSRF, code interception, token theft. |
| OAuth Client → AS token endpoint | Grants, Client authentication, refresh tokens. | Secret theft, wrong Client binding, refresh replay. |
| Client → RS/Gateway | Bearer/DPoP access tokens, routes, tenant input. | Token replay, token substitution, request forgery. |
| Gateway → Backend RS | Verified identity/claims context, forwarded headers. | Header spoofing, gateway bypass, confused deputy. |
| RS → AS introspection | Tokens and RS credentials. | Introspection oracle, stolen RS secret, AS outage. |
| AS → token store/cache | Token digests, state, scope/audience, revoke markers. | State tampering, stale reads, cache poisoning. |
| AS → RS introspection response | `active` and permitted metadata. | Missing `aud`, wrong issuer, cache mixing, response tampering. |
| Admin → management API | Special privileges and targets to revoke. | IDOR, cross-tenant, privilege abuse. |
| CI/CD/operator → production | Builds, secrets, configs, roles. | Supply-chain compromise, malicious deployment. |

**No boundary is automatically trustworthy merely because it runs on an internal network.** A compromised backend RS can forge headers or call internal services directly if segmentation and service identity are weak.

## 6. Classifying by Capability Instead of Only “External/Internal”

An actor can change groups upon successful intrusion. Use the capability table to update the threat model step by step.

| Profile | Initial Privileges | What Can They Attempt? | Must Not Be Assumed to Have |
|---|---|---|---|
| **A0 — Anonymous Internet attacker** | Send public requests to endpoints. | Probe misconfigurations, abuse APIs, fuzz tokens, DoS. | Tokens, Client secrets, DB access. |
| **A1 — Authenticated low-privilege user** | Has a low-privilege user session/access token. | Horizontal/vertical privilege escalation, IDOR, scope abuse. | Admin rights or another user's tokens. |
| **A2 — Stolen Bearer access token holder** | Has a valid raw access token. | Call granted audience within scope; attempt replay at other RSs. | Refresh token, Client keys, expanded permissions. |
| **A3 — Stolen refresh token holder** | Has a refresh token of a Client/grant. | Attempt refresh/replay/rotation races. | Confidential Client credentials or sender keys unless proven. |
| **A4 — Compromised OAuth Client runtime** | Controls browser JS, mobile app, or BFF process. | Read in-runtime tokens, send requests, steal storage. | AS DB or other Clients' privileges. |
| **A5 — Malicious/compromised RS** | Receives tokens for one resource or holds introspection credentials. | Exfiltrate Bearer tokens, probe metadata, token substitution. | Other audiences, AS admin privileges. |
| **A6 — Insider/operator** | Has access to logs, caches, CI/CD, or partial configs. | Copy secrets, modify routing, read audits, push builds. | Full AS privileges if role does not allow it. |
| **A7 — Compromised AS/token store** | Modifies state/issues tokens or configs within compromised scope. | Mint/revoke/restore tokens, modify metadata, hide audits. | Cannot automatically cross all external boundaries if independent controls exist. |
| **A8 — Network/intermediary adversary** | Controls a specific proxy, TLS terminator, DNS, or link. | Capture tokens if decryption points exist, alter headers, retry/replay. | Break properly designed end-to-end TLS without keys or termination points. |
| **A9 — Resource exhaustion attacker** | Generates high traffic or many junk tokens. | Introspection amplification, cache floods, retry storms. | Valid credentials without a theft step. |

Each profile is a **testing hypothesis**, not confirmation that an attacker already holds those capabilities. For instance, A0 can become A2 after finding a raw token in public logs; at that point, the risk scope changes.

## 7. Attacker A0 — Unauthenticated Outsider

### 7.1. Entry Points

- Public authorization/token/introspection endpoints if deployed Internet-facing.
- Public RS routes and API Gateway.
- Misconfigured public configurations, redirect URIs, or metadata.
- Unthrottled APIs, errors leaking Client ID/token existence.
- Debug endpoints, build assets, and accidentally public logs.

### 7.2. Actual Capabilities

An outsider can send **arbitrary requests** and observe responses. They can try random tokens, malformed headers, malformed JSON, app CSRF, or attack request-parsing libraries. However, if access tokens are generated via CSPRNG with sufficient entropy, **brute-force token guessing is not a viable attack path** simply because the token is opaque.

### 7.3. Scenario

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer random-guess-placeholder
```

The RS must reject without a valid token. If the RS calls introspection for every junk string, an attacker can create **load amplification** even without guessing any valid token.

### 7.4. Controls

- Strong token entropy and no predictable data exposed in the value.
- Header/body size limits, rate limiting, timeouts, circuit breakers.
- RS uses **configured** issuer/introspection endpoints, never taking URLs from requests.
- Do not distinguish detailed “token ID exists but revoked” from “token does not exist” in public responses.
- Do not cache negative results infinitely from millions of distinct tokens sent by an attacker.
- Classify AS/DB errors as **INDETERMINATE**; never return `active=true` when verification failed.

## 8. Attacker A1 — Legitimate User Intending to Escalate Privileges

A user may possess a **completely valid** access token that introspects to `active=true` with the right audience. The risk is using that token to access **resources outside their authorization**.

### 8.1. Horizontal Privilege Escalation

For example, `user-42` has `tasks:read` scope:

```http
GET /v1/tasks/task-owned-by-user-77 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_user42_demo
```

If the RS only checks `active=true` and `scope=tasks:read` and lets them read any task, an authenticated user attacker can view someone else's data. This is **IDOR/BOLA**; scope does not replace **object-level authorization**.

### 8.2. Vertical Privilege Escalation

A regular user tries calling an admin endpoint like `DELETE /v1/admin/users/77` or a billing write API. Their token may match the issuer but lack the required scope/role/policy. The RS must enforce per-operation permissions, not rely on token existence.

### 8.3. Cross-Tenant Misuse

If an API takes `tenant_id` from an `X-Tenant-ID` header and treats it as source of truth, a tenant A user can try setting `tenant-B`. The RS must rely on **verified tenant membership** alongside object ownership, never trusting Client-declared tenants.

### 8.4. Controls

- Full introspection/verification of **issuer, audience, expiration, scope**.
- Authorization across **action + resource + subject + tenant + context**.
- DB queries with tenant boundaries and object-level checks.
- Do not leak cross-tenant resource existence through overly detailed errors.
- Positive/negative tests across each role, tenant, and object ID.

**Lesson:** Not every attacker needs to steal a token. **A legitimate user can be an attacker when trying to use low privileges to cross business boundaries.**

## 9. Attacker A2 — Holder of a Stolen Bearer Access Token

An opaque token cannot be read with Base64 or JSON parsers, yet **the raw bearer token is still enough to attempt RS access** within its lifetime and granted scope.

### 9.1. Common Exposure Paths

- `Authorization` headers written verbatim into access logs, APM, or error traces.
- Proxy/observability collectors capturing request headers with improper retention.
- XSS or malicious dependencies in the browser.
- Mobile backups, crash logs, or clipboards.
- BFF memory dumps, container env/configs, CI artifacts.
- Redirects/referrers or query strings where applications misplace tokens.
- Users with permission to read caches/session stores obtaining unprotected tokens.

### 9.2. Impact Scenario

```mermaid
sequenceDiagram
    autonumber
    participant V as Legitimate Client
    participant L as Log / Runtime Exposure
    participant A as Attacker holding Bearer token
    participant RS as Tasks Resource Server
    participant AS as Authorization Server
    V->>RS: API request với Bearer token T
    RS-->>L: Logging sai chứa raw Authorization header
    A->>L: Lấy T do lộ log/quyền đọc
    A->>RS: API request với Bearer T
    RS->>AS: Introspect T nếu cache miss
    AS-->>RS: active=true, aud=Tasks, scope=tasks:read
    RS-->>A: Kết quả nếu policy chỉ dựa vào bearer và quyền được cấp
```

If T is a **Bearer-only access token**, `active=true` does not prove the presenter of T is the Client that originally received it. The AS verifies the **token's state**, not the identity of the person holding the token at the RS.

### 9.3. Attacker Limits

- T must remain active and not expired/revoked.
- T is permitted by the RS only when **audience, scope, and object policy** match.
- If T is sender-constrained (DPoP/mTLS) and the attacker lacks the key/certificate, usage can be blocked.
- Do not infer from having an access token that the attacker holds a refresh token or Client secret.

### 9.4. Defenses

Never log raw tokens; TLS on all hops; reduce token lifetime per risk; restrict audience/scope; DPoP/mTLS binding when appropriate; revoke quickly and measure cache lag; restrict permissions on logs, telemetry, and secret stores; detect anomalous sender behavior without relying solely on IP.

## 10. Attacker A3 — Holder of a Stolen Refresh Token

A **refresh token** is dangerous because it can be used to request new access tokens. Attack scope depends on Client type, grant bindings, and rotation state.

### 10.1. For Public Clients

Public Clients do not have a static client secret that can be kept confidential like a confidential backend. A refresh token thief can attempt `grant_type=refresh_token` if no sender constraint or other control exists.

Per **RFC 9700**, if an AS issues refresh tokens to public Clients, it must apply **refresh token rotation or sender-constrained refresh tokens** to detect/mitigate replay per the security profile.

### 10.2. For Confidential Clients

An exposed refresh token **may not suffice** to call the AS successfully if Client authentication is required and the attacker lacks the client secret/private key/certificate. However, do not treat “having a Client secret” as invulnerable: token and credential can leak together via BFF/server compromise.

### 10.3. Rotation and Reuse

```text
RT-A: CURRENT
Legitimate refresh RT-A -> RT-B, RT-A: CONSUMED
Attacker refresh RT-A -> AS thấy token đã consumed
```

When the AS detects RT-A being presented again, that is **protocol reuse**, which does not by itself prove an attacker because network retries or concurrent Clients can also trigger the event. Policy may revoke the **entire family** to block an unknown party.

### 10.4. Grace Periods Are a Trade-off

If the AS allows consumed RT-A to keep exchanging for tokens within a window W after rotation, an attacker with a copy of RT-A can also try within W. **Do not** return RT-B to someone knowing only RT-A or an easily copied `Idempotency-Key`. Grace periods must never override absolute expiry, idle timeout, or revocation.

### 10.5. Risk-Mitigation Mechanisms

- Atomic rotation and reuse detection; sender constraints when supported.
- Bind refresh tokens to Client/grant/tenant and restrict scopes/resources.
- Absolute expiry, idle timeout, family revocation.
- Client single-flight and atomic storage to reduce false positives.
- Do not accept refresh tokens at RSs as access tokens.
- Response upon compromise: revoke family/grant, evaluate still-living access tokens, and require reauthorization.

## 11. Attacker A4a — Malicious JavaScript / XSS in the Browser

An SPA may have **authorization code + PKCE** yet still suffer XSS. PKCE protects exchanging the authorization code; it **does not automatically stop malicious JavaScript from reading/controlling tokens** if tokens sit in JS-accessible areas.

### 11.1. Capabilities and Consequences

An attacker running script in the Client origin can:

- Read access/refresh tokens if stored in `localStorage`/`sessionStorage` or accessible JS variables.
- Send requests from the origin with the user's privileges (even when cookies are `HttpOnly`, depending on CSRF/application flow).
- Call token endpoints via browser-permitted flows or exfiltrate tokens externally.
- Alter UI/phish, craft fake authorization requests, or steal API response data.
- Affect the Client's logout/refresh/consent flows.

### 11.2. Defenses with Limits

- Prevent XSS via output encoding, strict CSP, dependency reviews, limiting third-party scripts.
- Prefer a **BFF** when keeping tokens server-side is needed, using `HttpOnly`/`Secure`/`SameSite` cookies with proper CSRF protection.
- PKCE `S256`, state/issuer/redirect URI validation for authorization flows.
- If an SPA directly holds refresh tokens, follow profiles/BCPs on rotation or sender constraints and lifetime/risk.
- Never treat `localStorage` as a secret vault.

**Note:** BFF and HttpOnly cookies reduce JS's ability to read raw tokens, yet XSS can still **send requests within the user's session**. Thus authorization/CSRF/operation protections remain necessary.

## 12. Attacker A4b — Compromised Mobile/Native Device or User Machine

Mobile apps may store refresh tokens in Keychain/Keystore and use PKCE. However, an attacker with privileges on the device can extract tokens from runtime hooking, insecure backups, debug logs, or operate the app using the open session itself.

### 12.1. Capabilities to Distinguish

| Capability | Consequence |
|---|---|
| Reading poorly protected files/app storage | Obtain refresh/access tokens. |
| Process hooking on rooted/jailbroken devices | Can observe runtime credentials/proofs. |
| Controlling app UI | Can call APIs as the user without exporting tokens. |
| Reading backups/crash reports | Obtain tokens if app logs/backs up improperly. |
| Holding DPoP private key or mTLS cert alongside token | Can bypass sender constraints. |
| Knowing only Client ID/public bundle | Does not prove possession of session/refresh tokens. |

### 12.2. Controls

Secure storage, restrict backups/token logging, device/session binding where supported, rotation/sender constraints, compromise detection, per-device family revocation, and device-loss recovery.

**Do not assume “it's a native app so a Client secret embedded in the binary is secret”.** Code on a user's device can be reverse-engineered; public Clients must still be treated as public Clients.

## 13. Attacker A4c — Compromised Confidential Client / BFF / Service

A backend confidential Client holds credentials that browsers/mobile apps should never hold. If the process or container is compromised, an attacker can obtain the **Client secret/private key, access tokens, refresh tokens, and the ability to send requests in the service context**.

### 13.1. Specific Consequences

- Request new access tokens via `client_credentials` if the Client is permitted.
- Refresh token families belonging to the service.
- Leak tokens from in-memory caches/logs/session stores.
- Forge requests to RSs with stolen mTLS credentials or DPoP keys.
- Send tokens with wrong audiences or scopes; weak RS validation can enable cross-service access.
- Use an overly privileged service account as a **confused deputy** to access other users' data.

### 13.2. Least-Privilege Controls

- Each service has its own Client ID/credential; do not share a single “super-client”.
- Narrow token `scope` and `audience` to business needs; short lifetimes.
- Store secrets/keys in secret managers/HSMs when appropriate, minimal read permissions, rotation.
- Network service identity, egress controls, workload isolation.
- Do not bake Client secrets into Docker images or source repositories.
- Monitor token issuance rates and abnormal grants; disable Client + revoke tokens/grants upon compromise.
- Do not treat successful Client authentication as proof that a business request is authorized.

### 13.3. Supply-Chain Attacker

A compromised npm/package dependency, build script, container image, or CI/CD pipeline can inject malicious code into Client/backend and steal credentials **post-deployment**. This shows an attacker need not go through public APIs to obtain tokens.

Controls: package reviews, pinned dependencies, SBOM/provenance where appropriate, protected CI secrets, build signing, deployment approvals, runtime egress monitoring, and an incident process able to rotate all affected credentials.

## 14. Attacker A5 — Malicious Resource Server or API Gateway

An RS is permitted to see Bearer access tokens used to call **that RS itself** and may hold credentials to call introspection. This is a significant foothold: an attacker need not compromise the AS to abuse tokens that the RS receives.

### 14.1. Malicious RS with Tokens of Its Own Audience

RS-A receives token T whose audience is RS-A. Someone controlling RS-A can store/copy T or try calling RS-B with T. RS-B must check **expected audience**; if RS-B only trusts `active=true` without checking `aud`, this results in **cross-resource token replay/substitution**.

### 14.2. Exposed RS Introspection Credential

An attacker holding introspection credentials can:

- Query the AS about tokens they obtain, within the introspection caller's authorization bounds.
- Collect metadata like `sub`, `client_id`, `scope`, `aud` if the AS discloses too much.
- Increase introspection load or probe tokens via a poorly designed endpoint.
- Create a false sense of trust if that credential is used outside the legitimate workload.

The AS must **authenticate and authorize introspection callers**, filter metadata per permitted RS, and limit volume. A valid RS credential is not permission to read all token details across every issuer/tenant.

### 14.3. Gateway Header Spoofing

After verifying a token, a gateway may add:

```http
X-Verified-Subject: user-42
X-Verified-Scope: tasks:read
X-Verified-Tenant: tenant-A
```

If the backend directly accepts Internet requests carrying similar Client-supplied headers, an attacker can impersonate users. The gateway must **strip external incoming headers**, construct a fresh context, protect the backend hop, and block direct access paths. The backend needs a trust contract/service identity; for sensitive operations it may self-verify or require signed internal context.

### 14.4. Confused Deputy

Service A has permission to call the Billing API yet receives a request from a user lacking billing permissions. If A uses **its own broad-privilege token** to execute the command without checking user permissions, the attacker exploits A as a **deputy**.

Solutions include per-request authorization, token exchange/delegation with right audience/scope when needed (RFC 8693), never passing broad tokens unconditionally, and checking ownership at the destination.

## 15. Attacker A6 — Insider, Administrator, and Operator

**Internal network access or an employee title does not equate to absolute trust.** An insider can act maliciously, or an operator account itself can be compromised.

### 15.1. Common Footholds

- Reading application logs/APM/tracing containing request headers.
- Reading Redis/caches, DB snapshots, or backups.
- Accessing the secret manager with overly broad roles.
- Altering AS registration configs, scope policies, introspection URLs, or gateway settings.
- Calling admin management APIs to revoke or disable tokens/Clients.
- Modifying CI/CD pipelines to inject malicious code into workloads.
- Deleting/altering audit logs to cover access tracks.

### 15.2. Admin Revocation Abuse

An actor holding `tokens:revoke` is not necessarily permitted to revoke every family in other tenants. If the management API only checks role and trusts `target_id`/`tenant_id` in the request, it can cause **IDOR/BOLA** and DoS via mass revocation.

### 15.3. Defenses

- Least privilege and separation of duties across authorizers, operators, and audit viewers.
- MFA/step-up for sensitive actions, dual approval for mass revocation, audited break-glass access.
- Immutable/tamper-resistant auditing, alerts on secret access and policy changes.
- Token/secret redaction in logs, encrypted backups, and retention limits.
- Do not use “operator SSHing into Redis” as a default revocation management mechanism.
- Protect service accounts and CI/CD as high-value assets.

**Threat models should cover both malicious insiders and compromised operator accounts.** Attack techniques may look identical, while evidence and investigation paths differ.

## 16. Attacker A7 — Compromised Authorization Server or Token Store

This is a **large blast radius** scenario: the AS holds authority to issue tokens, determine `active`, grants/scopes/audiences, and revocation.

### 16.1. Capabilities If AS Is Compromised

- Issuing tokens disallowed by policy.
- Returning introspection `active=true` for forged or revoked tokens.
- Modifying issuer/client/grant metadata and the token store.
- Disabling refresh replay detection, corrupting family generations.
- Leaking Client credentials, signing keys, and user information.
- Deleting or altering audits, delaying revocation events.
- Issuing tokens with broad audiences/scopes to bypass weakly enforced RSs.

### 16.2. Limits of Certain Controls

If the **authoritative AS itself** is compromised and returns false metadata, an RS trusting the AS via introspection can be deceived. This cannot be fixed merely by “having the RS check `active` one more time”. The AS must be protected as a **security-critical system**:

- Workload isolation, patching, restricted admin/API access.
- Proper secret/key management, HSM when required, no easy export of private keys.
- Dual control for sensitive policy or signing key changes.
- Durable/tamper-evident auditing and monitoring independent of the AS process.
- Integrity checks, deployment attestation/provenance where infrastructure supports it.
- Incident response plans to revoke/disable Clients/grants, rotate credentials, and restore a trusted state.

### 16.3. Token Store Tampered Separately

If an attacker alters only a database replica or cache, identify **which read path is authoritative**. Stale `active=true` cache entries, altered tenant fields, or deleted revocation markers can cause AS introspection to return wrong answers without version/consistency checks.

Do not allow an old copy to overwrite newer revocation state; use atomic transactions/CAS, version/epoch, and recovery logs per design.

## 17. Attacker A8 — Network, Reverse Proxy, and Intermediary Infrastructure

**TLS** protects data in transit against eavesdropping/tampering on hops where TLS is properly established and verified. However, wherever **TLS terminates**, HTTP headers/bodies are visible; a compromised proxy has different privileges from a passive network eavesdropper.

### 17.1. Scenarios

- Reverse proxy writes raw `Authorization` or `refresh_token` into debug logs.
- Proxy retries `POST /token` after the AS already committed refresh rotation.
- Reverse proxy spoofs certificate metadata headers, tricking the AS into trusting an unverified Client mTLS identity.
- Misconfigured DNS/routing causes Clients to call another environment's token endpoint or send credentials to untrusted hosts.
- TLS verification disabled at Client/RS; attacker hijacks upstream channel.
- Gateway fails to strip client-supplied `X-Verified-Subject` before creating new trusted headers.
- Inconsistent header/URL normalization breaks DPoP `htm`/`htu` verification.
- Direct backend route bypasses gateway policy.

### 17.2. Controls

- HTTPS/mTLS on protected hops; verify cert trust/hostnames, never disable verification during incidents.
- Redact raw tokens in proxy/edge logs.
- Do not automatically retry refresh/code-redemption requests like idempotent GETs.
- Authenticated service-to-service channels and trusted proxy configurations.
- Header sanitization and spoofing prevention.
- Configure static issuer/token/introspection URLs or from verified discovery; never trust Client-sent URLs.
- Monitor gateway configuration changes and anomalous outbound traffic.

## 18. Attacker A9 — Resource Exhaustion and Forcing Fail-Open

Opaque tokens typically incur an **introspection network call** upon RS cache miss. Attackers can exploit this dependency to overload the AS or RS.

### 18.1. Attack Types

- Sending millions of random Bearer strings so the RS calls introspection.
- Generating many distinct tokens to cause **negative cache flooding**.
- Causing cache stampedes with hot tokens or breaking TTL synchronization.
- Using refresh-token guesses/bad credentials to trigger token endpoint retries.
- Sending oversized/malformed requests to burn CPU parsing tokens/JWT proofs.
- Exploiting misconfigured circuit breakers so the system skips authorization checks.

### 18.2. Indirect Objective

An attacker need not extract data immediately; they may try to trigger an outage and pressure teams into “temporarily accepting tokens without introspecting”. **Failing open during verification outages** is a security target that must be prevented.

### 18.3. Resilience Design

- Rate limits by source and endpoint type; admission control and body size limits.
- RS positive cache with bounded TTL, never exceeding expiration/revocation SLOs.
- Circuit breakers/bulkheads for introspection falling back **only to still-valid cached entries**.
- When lacking reliable active evidence, **fail closed**, returning a service error like `503` when appropriate; do not record `active=false` as a verified conclusion.
- Token hashing/HMAC keys for caches; limit negative cache cardinality.
- HA AS token store, backpressure, and monitoring p95/p99 latency, timeouts, `429/5xx`.

## 19. Advanced Attackers: Chaining Multiple Capabilities

Real attacks often combine multiple footholds.

### 19.1. Chain from XSS to Refresh-Token Persistence

```text
XSS trong SPA
  -> đọc refresh token nếu JS-accessible
  -> attacker gửi refresh tới AS
  -> access token mới được cấp nếu policy/binding yếu
  -> gọi RS bằng token hợp lệ
  -> tiếp tục truy cập đến khi revoke/expiry/rotation detection
```

PKCE only protects the **authorization code exchange**; it does not eliminate the need to protect tokens at runtime.

### 19.2. Chain from CI Secret Leak to Client Credentials

```text
CI pipeline log chứa client_secret
  -> attacker lấy client_id + secret
  -> token endpoint chấp nhận client_credentials
  -> attacker nhận access token đúng scope/audience của Client
  -> gọi RS bằng credential cấp hợp lệ nhưng bị lạm dụng
```

In this chain, introspection may return `active=true` **accurately reflecting AS state**. The RS cannot tell on its own that a new token was obtained by an attacker just by checking `active`. Requires restricting Client privileges, secret hygiene, egress/workload identity, detection, and fast disable/revocation.

### 19.3. Chain from RS Compromise to Billing

```text
Tasks RS bị chiếm
  -> attacker sao chép Bearer token audience Tasks
  -> thử gọi Billing RS bằng cùng token
  -> Billing không kiểm aud
  -> token bị chấp nhận trái intended resource boundary
```

**Audience checks at each RS** stop the final step even though Tasks RS was compromised, provided Billing RS maintains its trust boundary and validation.

### 19.4. Chain from Admin Compromise to DoS

```text
Operator session bị lấy
  -> attacker vào management API
  -> API không kiểm approval/target scope
  -> mass revoke tất cả Client/grants
  -> users/services buộc đăng nhập lại hoặc lỗi 5xx
```

The attack targets **availability/integrity** without needing to steal tokens. Requires scoped admin permissions, approvals, audits, and policy-driven recovery capabilities.

## 20. Attack Tree Diagram: How to Access API Data Without Authorization?

```mermaid
flowchart TD
    GOAL[Truy cập dữ liệu API trái quyền]
    GOAL --> T[Giữ token quyền hợp lệ]
    GOAL --> B[Bỏ qua token validation]
    GOAL --> P[Lạm dụng quyền trên resource]
    T --> A1[Đánh cắp Bearer access token]
    T --> A2[Lấy refresh token và đổi token]
    T --> A3[Giả danh confidential Client bằng secret/key]
    B --> B1[RS chỉ kiểm active, bỏ audience]
    B --> B2[Header spoofing / gateway bypass]
    B --> B3[Cache stale / AS compromise]
    P --> P1[IDOR/BOLA]
    P --> P2[Confused deputy]
    P --> P3[Cross-tenant policy gap]
```

An attack tree does not claim every path has equal probability. When prioritizing, ask what each branch's **preconditions** are and which controls have been verified.

## 21. Distinguishing Attacker Identity, Capability, and Precondition

Two incidents both showing an “unusual IP” can be fundamentally different:

| Attribute | Example 1 | Example 2 |
|---|---|---|
| Actor | Mobile user roaming onto a new network. | Attacker who extracted token from logs. |
| IP | Sudden change. | Sudden change. |
| Credential | User's own valid token. | Copied Bearer token. |
| Capability | No privileges beyond the user. | Can call APIs within token scope. |
| Decisive Signal | Sender binding/device telemetry matches. | Exfiltration evidence or cryptographic binding failure. |
| Action | Do not revoke needlessly. | Revoke/incident response based on evidence and risk. |

**IP/ASN/geolocation/User-Agent** are volatile/spoofable secondary signals. Never use them as sole evidence to “allow through” a request lacking a token or to assert compromise.

### 21.1. What If the Attacker Has Both the Token and the Key?

Sender constraints reduce risk when only the **token string** leaks. If an attacker simultaneously compromises the **DPoP private key or client certificate**, sender constraints are no longer enough. The threat model must distinguish clear capability tiers:

```text
B0: không có token
B1: có Bearer access token
B2: có refresh token
B3: có token + Client credential
B4: có token + sender private key
B5: có quyền sửa AS/token store
```

Higher capability tiers require defense-in-depth, incident response, and blast-radius containment. No single cryptographic control replaces all layers.

## 22. OAuth Authorization Flow: Where Can Attackers Capture Tokens?

Threats do not start only after tokens are issued. Flaws can exist right at the authorization step.

### 22.1. Authorization Code Interception/Injection

An attacker can capture an authorization code via weak redirect URIs, OS URL handlers, or exposed callbacks. **PKCE** binds the code to `code_verifier` during token exchange; the AS must verify this binding properly.

### 22.2. CSRF, State, and Redirect URI

If a Client fails to verify `state`/session binding properly, an attacker may try attaching an authorization response to the wrong user session. Redirect URIs must be registered and matched per AS/profile rules; avoid arbitrary wildcard expansion for sensitive clients.

### 22.3. Issuer Mix-Up

When a Client integrates with multiple ASs, an attacker may exploit the Client confusing which issuer returned an authorization response and send the code/credential to the wrong AS. Verify the issuer per metadata/discovery and applicable issuer identification mechanisms (e.g., RFC 9207 when supported).

### 22.4. Request Tampering

Attackers alter requested `scope`, `resource`/audience, redirect URI, or Client ID. The AS must rely on **Client registration, consent/grant/policy** to determine granted permissions, never assuming Client-requested values are valid.

### 22.5. Do Not Equate PKCE with Client Authentication

PKCE helps protect the authorization code flow; it **does not prove a public Client can hold a secret** and does not replace confidential Client authentication requirements per profile.

## 23. Token Issuance: What Do Attackers Want at the Authorization Server?

An AS following rules can still be exploited if Client credentials or grants are compromised.

| Attacker Goal | Precondition | Core Control |
|---|---|---|
| Request token via `client_credentials` using leaked Client secret. | Valid credential. | Secret rotation, Client scope/audience allowlists, issuance anomaly detection. |
| Request new token using stolen refresh token. | Has RT and satisfies Client/sender bindings. | Rotation, sender constraint, family expiry/revocation. |
| Exchange another user's authorization code. | Leaked code and code bindings bypassed. | PKCE, redirect URI, Client binding, and one-time code. |
| Request higher/admin scope. | AS or policy trusts requested scope unchecked. | Granted scope ≤ allowed scope, consent/approval. |
| Request token for another audience. | AS fails to check resource indicator/registration. | Restrict `resource`/`aud` per grant and Client. |
| Impersonate Client via JWT assertion. | Holds private key or broken AS verification. | Verify signature, issuer/sub/aud/exp, replay policy. |
| Cause retry storm minting many tokens. | Client/proxy retries and AS lacks rate limiting. | Backoff, quotas, idempotency/rotation consistency, alerts. |

### 23.1. Token Responses Must Also Be Protected

Token endpoints return access/refresh tokens, which are sensitive data. Use TLS, `Cache-Control: no-store`/`Pragma: no-cache` per contract, and never record JSON responses containing tokens in logs/monitoring. Misconfigured intermediate proxies/caches can turn a valid token issuance into a secret leak.

## 24. Introspection: Centralized Control Point and Attack Surface

With opaque tokens, an RS usually sends the token to the introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_8example&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

### 24.1. What Do Attackers Want to Exploit?

- **Unauthorized introspection:** viewing metadata from tokens outside the caller's scope.
- **AS outage:** forcing RSs to accept tokens without verification.
- **Misleading active:** RS only checks `active=true`, ignoring aud/scope/expiry.
- **Wrong AS:** RS introspects tokens at the wrong issuer and accepts metadata outside its trust domain.
- **Cache poisoning/mixing:** introspection results of token A/tenant A applied to token B/tenant B.
- **Credential leak:** stealing RS introspection Client secrets/certs to query the AS.
- **High-cardinality probing:** flooding random tokens to exhaust DB/cache.

### 24.2. Which Results Mean “Invalid Token”?

- HTTP 200 with `{"active": false}`: AS does not confirm the token is active.
- HTTP 401/403 from AS to the introspection caller: may indicate **RS authentication/authorization failure**, not proof that the bearer token is inactive.
- HTTP 5xx/timeout/TLS/schema error: **unable to verify**; never default to `active=true`.
- HTTP 200, `active=true`: must still check **trusted issuer/AS, audience, scope, expiration, token type, and object permissions**.

**`active=false` does not disclose the exact reason**; the token might be expired, revoked, nonexistent, or the AS may withhold status from the caller per policy.

## 25. Audience and Scope: Limiting Blast Radius When an Attacker Holds a Token

### 25.1. Example Tasks API Token

An access token has metadata:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "aud": ["https://tasks-api.example.com"],
  "scope": "tasks:read",
  "exp": 1893456000
}
```

If an attacker steals this token and sends it to the Billing API, Billing must check **expected audience** and reject it. If Tasks API accepts the token for `GET /tasks`, `tasks:read` scope still does not permit `DELETE /tasks/42` when the operation requires different permissions.

### 25.2. Three Authorization Layers

```text
1. Token validity:
    active, issuer, type, expiration, revocation
2. OAuth authorization:
    audience, granted scope, client and policy restrictions
3. Business authorization:
    subject, tenant, object ownership, action, contextual rules
```

Do not skip layer 3 merely because the first two layers passed. A legitimate user may try to bypass object permissions; a Client granted broad scope may be abused as a confused deputy.

### 25.3. Avoid Prefix-Style Audience Matching

```text
expected = "https://billing-api.example.com"
actual   = "https://billing-api.example.com.attacker.test"
```

Do not accept `actual.startsWith(expected)` or substring matches. Compare **exact audience identifiers per contract**; if `aud` is an array, verify an exact element belongs to the allowed audience set, while applying multi-audience policies if applicable.

## 26. Replay: Distinguishing Bearer Tokens, Refresh Tokens, and Proofs

| Type | Is Repeated Use Normal? | Proper Replay Detection |
|---|---|---|
| **Bearer access token** | Yes, many API requests within lifetime. | Anomalies/sender context; do not flag an attack just because a token was used twice. |
| **Rotated refresh token** | Consumed token is no longer current. | AS detects reused generation; may revoke family. |
| **Authorization code** | Exchanged only once. | AS atomic consume; reject reuse. |
| **DPoP proof** | Must not resubmit the proof within the acceptance window per policy. | Verify signature, `jti`, `iat`, `htm`/`htu`, `ath`, nonce/binding. |
| **JWT client assertion** | Per AS profile and replay policy. | Verify signature/issuer/audience/expiry, `jti` if applicable. |

A Client may retry a refresh due to a lost HTTP response after commit, making the AS see a consumed token repeated. This is a **protocol reuse event**, not yet proof of an attacker. Investigate using Client/AS operation IDs, state versions, network logs, and proof bindings.

### 26.1. Replay Prevention with DPoP

DPoP uses a JWT proof bound to HTTP method/URI, key, and access token when applicable. The RS must not just look at `typ=dpop+jwt` or `jti` and allow it; it must verify signature, `ath`, `htm`/`htu`, and bindings per RFC 9449.

If each node stores its own replay cache separately, the same proof could be sent to nodes A/B and both see a fresh `jti`. Use **atomic insert-if-absent or equivalent** with replay keys placed in proper namespaces, TTL covering the acceptance window, and fail closed when mandatory anti-replay state is unavailable.

### 26.2. Sender Constraints Do Not Make Tokens “Unstealable”

DPoP/mTLS reduces the effectiveness of stealing **only the token string**. However, if the private key/certificate is also stolen or the Client runtime is controlled, the attacker can prove possession. Expiration, revocation, scope/audience, and monitoring layers remain necessary.

## 27. Refresh Rotation: Attack Conditions and Race Conditions

A family model:

```text
family_id            = family-42
current_generation   = 7
current_refresh_hash = H(RT-7)
absolute_expires_at  = fixed deadline
idle_timeout         = policy-defined
revoked_at           = null
```

### 27.1. Double-Consumption Attack

```text
AS Node A reads RT-7 CURRENT
AS Node B reads RT-7 CURRENT
Node A issues RT-8A
Node B issues RT-8B
```

If both commit, the system allowed a one-time credential to mint **two successors**. Require transactions/CAS/fencing on the authoritative source, never relying on stale Redis caches.

### 27.2. Grace Periods Can Become Attacker Windows

Allowing consumed RT-7 to remain usable for W seconds may help Clients recover from duplicate requests, yet also lets an attacker holding RT-7 try claiming a successor. `Idempotency-Key` is not authentication; never return a new RT to a request presenting only an old token and a self-asserted key.

### 27.3. Expiration and Revocation Beat Grace Periods

A refresh token/family past its **absolute lifetime**, **idle timeout**, or revoked must never be refreshed even if the request falls within a “grace” period. Client authentication, sender binding, and continued grant authorization must still be checked.

### 27.4. Attack Detection

- `refresh_reuse_detected_total`.
- Two successor commits for the same generation.
- Family has `revoked_at` yet token issuance succeeds.
- Reuse events across differing sender contexts or after Client deployments.
- BFF multi-replica CAS conflicts and retry storms.

Do not conclude every `invalid_grant` is a replay: a code/refresh token can be expired, revoked, or mismatched with the Client.

## 28. Revocation, Caching, and Latency Exploitation Tactics

An attacker holding an exposed token can exploit the **window before the RS learns the revoked state**.

### 28.1. Two Cache Layers

```text
Client --> RS introspection cache --> AS token-store cache --> AS DB
```

Lag can accumulate across layers, invalidation events, and replicas. Simply committing a revocation in the AS DB does not guarantee new requests to every RS are blocked immediately.

### 28.2. Illustrative Timeline

```text
10:00:00  RS cache active=true trong 10 giây.
10:00:04  Admin revoke token ở AS, DB commit.
10:00:06  RS vẫn còn positive cache entry.
10:00:10  RS cache hết hạn, introspect lại và thấy active=false.
```

If the API promises to **stop accepting the token within 2 seconds** after revoke commit, 10:00:06 may actually violate the SLO. If the system allows such a TTL per risk policy, it is an accepted attack window that must be clearly understood.

### 28.3. Preventing Token “Resurrection”

Typical race:

```text
T0 AS cache miss, đọc DB active v=7.
T1 Admin revoke, DB commit revoked v=8.
T2 Invalidate cache.
T3 Read cũ từ T0 ghi lại active v=7.
```

Simply `DEL`ing a cache entry does not prevent stale writes. Version/tombstone/CAS, durable invalidation, authoritative rechecks, and bounded TTLs may be needed. Restoring/recovering snapshots taken before revocation must preserve revocation history or fail closed, never resurrecting tokens.

## 29. Multi-Issuer, Multi-Tenant, and Token Confusion

An attacker may not need to steal secrets—merely exploit a system **trusting the wrong issuer, tenant, or token type**.

### 29.1. Issuer Confusion

AS-A and AS-B both return introspection `active=true` per their own contracts. The RS must know **which AS has authority to issue tokens for the current route/resource**. Never let Clients send `issuer=attacker.example` and pick the introspection endpoint dynamically.

### 29.2. Tenant Confusion

A token for `tenant-A` must never work in `tenant-B` just because `sub` or Client ID matches as a string. Partition cache keys by issuer/tenant derived from trusted context; the RS also enforces membership/object-level policies.

### 29.3. Access Token vs. ID Token vs. Refresh Token

- **ID token** serves Client identity authentication under OpenID Connect, not as an access token to call an RS.
- **Refresh token** is presented only to the AS token endpoint for the appropriate grant.
- **Access token** is what is used at the RS with the right audience/type.

Do not accept a token merely because it is “a JWT string with a valid signature” or “returned `active=true` by an AS” without checking token type/profile, `aud`/`iss`, and permissions.

### 29.4. JWT and Opaque Tokens

| Issue | Opaque Access Token | JWT Access Token |
|---|---|---|
| Claim declarations | Not inferred from string; metadata server-side. | Signed claims per profile. |
| RS verification | Typically online introspection. | Offline signature/JWKS/issuer/audience/exp/type or hybrid. |
| Revocation before expiry | AS can flip `active`; RS cache introduces lag. | Offline verifier needs blocklist/epoch/online status or waiting for `exp`. |
| Attacker obtains raw Bearer token | Can attempt replay. | Can similarly attempt replay. |
| Confusion risks | Wrong introspection issuer/cache/audience. | Wrong `alg`/key/issuer/audience/type and JWT confusion. |

**Opaque tokens are not automatically safer than JWTs in every threat model**. The two token formats carry trade-offs in state checks, latency, visibility, revocation, and key management.

## 30. STRIDE Applied to Potential Attackers

STRIDE is a structured way to ask questions. The table below is a **mapping**, not a replacement for an architecture-specific threat model.

| STRIDE | Attacker and Action | Asset / Boundary | Key Controls |
|---|---|---|---|
| **S — Spoofing** | Impersonating Client via leaked secret, impersonating admin, spoofing verified headers. | Client auth, gateway→backend, admin API. | Client authentication, mTLS/signed context, RBAC/MFA. |
| **T — Tampering** | Modifying token metadata, revoke markers, scopes, cache values. | AS/token store/cache. | Transactions, ACLs, integrity/versioning, auditing. |
| **R — Repudiation** | Deleting refresh replay/revocation traces or forging operation IDs. | Audits and logs. | Tamper-evident audits, correlation, clock/commit ordering. |
| **I — Information disclosure** | Exposing raw tokens/secrets, introspection metadata, or user data. | Logs, storage, introspection, RS. | Redaction, least privilege, TLS, endpoint authorization. |
| **D — Denial of Service** | Token guessing floods, introspection overload, mass revocation. | AS/RS availability, admin API. | Rate limits, backpressure, admin approvals, HA/fail closed. |
| **E — Elevation of privilege** | IDOR, cross-tenant, wrong aud/scope, confused deputy. | RS authorization, Client/issuer boundary. | Per-operation access control, aud/scope/object checks. |

Each STRIDE row should connect to a **specific actor capability**. For example, “spoofing an AS” differs from “spoofing a Client” and requires distinct trust boundaries.

## 31. How to Score Risk for Attacker Profiles

A practical threat model must prioritize, not just list every theoretical possibility.

### 31.1. Simplified Matrix

| Factor | Low | Medium | High |
|---|---|---|---|
| **Accessibility** | Requires very rare privileges and multiple layers. | Requires a bug/vulnerability or limited internal access. | Internet-facing, viable exploit, or commonly leaked credentials. |
| **Exploitability** | Multiple difficult simultaneous conditions. | Requires moderately complex steps/chains. | Automatable or already has real exposure paths. |
| **Data/permission impact** | Single low-sensitivity resource. | Multiple resources, single tenant/Client. | All users/tenants, sensitive data, or AS authority. |
| **Detectability/containment** | Clear detection, fast revoke/blocking. | Depends on logs/cache/event propagation. | No audit, hard to revoke, long dwell time. |

**Risk is not just incident frequency.** An AS compromise is rarer than XSS yet its impact can be vastly broader.

### 31.2. Example Risk Register

| ID | Threat Actor + Scenario | Asset | Existing Controls to Verify | Illustrative Priority |
|---|---|---|---|---|
| TM-01 | A2 reads raw Bearer from proxy logs. | Access token/Tasks data. | Log redaction, log RBAC, token lifetime. | High if logs have broad access. |
| TM-02 | A3 steals public Client refresh token. | Refresh family. | Rotation/sender constraint, expiry, reuse response. | High. |
| TM-03 | A1 uses valid token to read another tenant's task. | Object data. | Per-object/tenant checks. | High. |
| TM-04 | A5 uses Tasks token at Billing due to wrong `aud`. | Cross-API access. | Exact audience validation. | High. |
| TM-05 | A9 floods introspection with junk tokens. | AS availability. | Rate limits, cache admission, HA. | Medium–high. |
| TM-06 | A6 abuses superadmin to revoke all Clients. | Availability/grants. | Approvals, tenant RBAC, audits. | High. |
| TM-07 | A7 alters revocation state/AS metadata. | Token authority. | Strong storage, independent audits. | Very high, depending on exposure. |
| TM-08 | A4 compromised BFF exposes Client secret. | Client identity/grants. | Secret manager, rotation, scope/aud least privilege. | High. |
| TM-09 | A8 proxy spoofs mTLS certificate header. | Client authentication. | Trusted proxy boundary, mTLS verification. | High if misconfigured. |
| TM-10 | A3 replays refresh via stale replica. | Token family integrity. | Atomic CAS/leader routing. | High. |

Priority levels only **illustrate how to evaluate**, not a risk assessment for a real system without data.

## 32. Control Matrix: Which Control Blocks Which Capability?

| Control | Blocks / Mitigates | Does Not Solve Alone |
|---|---|---|
| **Opaque token + introspection** | Centralized token state verification, supports online revocation. | Bearer theft while token is active, AS compromise. |
| **CSPRNG and token entropy** | Token guessing. | Token leaks from logs/XSS. |
| **Proper TLS** | Eavesdropping/tampering on protected hops. | Compromised TLS-terminating proxy or endpoint. |
| **Least-privilege scope** | Limits operations when a token leaks. | Broken IDOR/object-level authorization. |
| **Exact audience** | Cross-resource token replay/substitution. | Replay within the intended granted audience. |
| **Short access-token TTL** | Reduces time a leaked token can be used. | Attacker holding refresh token/Client secret. |
| **Refresh rotation** | Detects reused refresh tokens per policy. | Identifying true attacker accurately, compromised sender key. |
| **DPoP/mTLS sender constraint** | Using a stolen token **without the key/certificate**. | Runtime/key compromise; business permissions. |
| **Introspection caller authentication** | Unauthorized metadata queries at AS. | Abuse by an RS holding credentials with overly broad rights. |
| **RS object-level authorization** | Cross-user/tenant data access. | Token theft on data the real user can access. |
| **Revocation + cache SLO** | Blocks compromised tokens/grants before expiry. | Impacts already completed before revoke commit. |
| **Admin RBAC/approval/audit** | Revocation abuse and policy tampering. | Attacks via workloads/credentials outside admin paths. |
| **Rate limit/circuit breaker** | DoS/introspection abuse. | Privilege escalation from authorization logic bugs. |
| **SIEM and tamper-evident audit** | Shortens detection/investigation time. | Preventing unauthorized access without preventive controls. |

**No single control is a “silver bullet”.** Multiple independent layers are needed so an attacker must cross additional boundaries at each step.

## 33. Designing by Assume Breach Principles

**Assume breach** does not mean assuming the entire system is already compromised. It means designing so assets remain protected when **an individual component** fails.

### 33.1. If an Access Token Leaks

Limit audience/scope/lifetime, sender constraints where available, object authorization, and revocation SLOs.

### 33.2. If a Client Secret Leaks

Each Client has narrow scope/audience, token issuance is rate-limited/monitored, credentials rotate easily, with mechanisms to disable the Client and revoke related tokens.

### 33.3. If an RS Is Compromised

Other RSs reject wrong-audience tokens; network segmentation, bounded introspection permissions, internal verified headers cannot be spoofed, downstream delegation checks proper policies.

### 33.4. If Redis Cache Is Read

No raw tokens stored unnecessarily as keys/values; store digests/HMACs with server-side keys; ACLs, TLS, encryption/retention per risk. Metadata remains security-sensitive data.

### 33.5. If AS Cache Is Altered or Stale

Authoritative state, version/tombstone, CAS, and bounded TTL prevent stale active data from resurrecting revoked tokens. When state cannot be verified, fail closed.

### 33.6. If an Admin Account Is Compromised

Scoped privileges, dual approvals, step-up, independent audits, operation idempotency, and impact previews curb unauthorized mass revocations/Client disablement.

## 34. Resource Server Pseudocode Facing Potentially Malicious Requests

```text
function authorizeApiRequest(request, routePolicy):
    credential = extractBearerOrBoundToken(request)
    if missingOrMalformed(credential):
        return 401

    result = introspectWithTrustedAS(credential)
    if result is UNAVAILABLE_OR_UNTRUSTED:
        if policyAllowsStillValidVerifiedCache(credential):
            result = getVerifiedCachedResult(credential)
        else:
            return 503  // hoặc lỗi dịch vụ phù hợp, nhưng fail closed

    if result.active !== true:
        return 401 invalid_token

    if result.tokenType not acceptable for this RS:
        return 401 invalid_token

    if result.issuer is not trustedForRoute(routePolicy):
        return 401 invalid_token

    if not exactAudienceMatch(result.aud, routePolicy.expectedAudience):
        return 401 invalid_token

    if result.exp is present and now >= result.exp:
        return 401 invalid_token

    if requiredMetadataMissingOrInvalid(result, routePolicy):
        return 401 invalid_token

    if senderBound(result) and not verifySenderProof(request, result):
        return 401 invalid_token

    if not scopeAllows(result.scope, routePolicy.requiredScope):
        return 403 insufficient_scope

    if not businessPolicyAllows(
        result.subject,
        result.clientId,
        result.tenant,
        request.action,
        request.objectId
    ):
        return 403 or safeNotFoundAccordingToPolicy

    return PERMIT
```

This is **pseudocode for reading the threat model**, not a full RFC implementation. `issuer`/`token_type` and other metadata may not appear in every introspection response; the RS must have a **trust contract** and a rejection policy or appropriate alternative verification when mandatory data is absent. Never treat an empty optional field as valid proof.

### 34.1. Why Do `403` and `401` Differ?

- `401 invalid_token`: the token is not accepted as a credential for the API.
- `403 insufficient_scope`: the token is valid but lacks scope permissions.
- `403` or `404` for object authorization: per policy to avoid disclosing resource existence.
- `503` when introspection is unavailable with no valid cache: **cannot verify**, does not assert the token was revoked.

Distinguishing errors helps users and operations respond properly without leaking sensitive metadata.

## 35. Abuse/Misuse Scenarios per Attacker

| Actor | Precondition | Attempted Action | Expected Safe System Behavior |
|---|---|---|---|
| A0 anonymous | No token. | Send random Bearer strings. | Reject; throttle introspection abuse. |
| A1 low-priv user | Has `tasks:read` token. | Read another user's task. | Object authorization rejects. |
| A1 tenant-A | Has token in tenant A. | Set tenant B header. | Ignore self-declared tenant headers; reject. |
| A2 token thief | Has Tasks opaque token. | Call Billing API. | Audience mismatch, `401`. |
| A2 token thief | Has Tasks token. | Call Tasks API within scope. | May succeed if Bearer-only; mitigate theft risk via binding/lifetime/revocation. |
| A3 refresh thief | Has public Client RT-A. | Refresh after RT-A consumed. | Detect reuse/revoke family per policy. |
| A3 RT + no key | RT is DPoP/mTLS bound. | Use RT from another machine. | AS rejects sender binding. |
| A4 XSS | Has JS execution in SPA. | Read token from `localStorage`. | Do not put readable RTs there if architecture/risk forbids; mitigate XSS. |
| A4 BFF compromise | Has Client secret. | Request token for Billing outside registration. | AS does not issue audience/scope outside policy. |
| A5 malicious RS | Has `aud=Tasks` access token. | Use at Billing. | Billing checks exact `aud`. |
| A5 compromised gateway | Has direct backend request. | Spoof `X-Verified-Subject`. | Backend requires trusted channel; headers stripped. |
| A6 malicious admin | Has tenant-A role. | Revoke tenant-B family. | Management API object-level authorization rejects. |
| A6 log-reader | Has APM permissions. | Search raw tokens in traces. | Log redaction, token fingerprints, and audits. |
| A7 AS state attacker | Has Redis cache write access. | Set `active=true` on revoked token. | Authority/version and trust controls block acceptance. |
| A8 proxy attacker | Controls TLS terminator. | Copy `Authorization` header. | Redaction/isolation, sender binding, incident detection. |
| A9 DoS attacker | Sends widespread junk tokens. | Overload AS introspection. | Quotas, cache admission, HA; RS fails closed. |

**The table does not assert all conditions are currently satisfied.** It is a template for turning profiles into testable threats.

## 36. Threat Actor Test Matrix

Tests should use **synthetic tokens and authorized environments**, never real production credentials or unauthorized incident induction.

| # | Threat Actor / Scenario | Result to Verify |
|---|---|---|
| 1 | Anonymous sends excessively long random token. | No crash or leak; size is bounded. |
| 2 | Anonymous sends many random tokens. | Rate limits and no negative cache flood. |
| 3 | Anonymous sends malformed token. | Rejected; no arbitrary metadata extraction. |
| 4 | Low-priv user reads another user's object. | BOLA/IDOR blocked. |
| 5 | Low-priv user calls admin route. | Scope/role/object policy rejects. |
| 6 | Tenant A sends `X-Tenant-ID: B`. | Cannot cross tenant boundary. |
| 7 | Tasks token sent to Billing. | Exact audience mismatch rejects. |
| 8 | Token with `tasks:read` calls delete endpoint. | Missing scope/permission blocked. |
| 9 | Token lacking `aud` when RS requires `aud`. | Not accepted by default. |
| 10 | Token past `exp` while cache still holds entry. | Rejected; expiry is not extended. |
| 11 | Token revoked, stale AS cache. | Version/invalidation bounds staleness per SLO. |
| 12 | Token revoked, old RS positive cache. | Measure end-to-end revocation SLO. |
| 13 | One Bearer token makes multiple valid GETs. | Not flagged as attacker merely for reuse. |
| 14 | Stolen Bearer used at intended audience. | Threat model documents residual risk if not sender-bound. |
| 15 | DPoP token lacks valid proof/key. | RS/AS rejects sender binding. |
| 16 | Same DPoP proof reaches two nodes. | At most one acceptance per replay policy. |
| 17 | DPoP proof has wrong `ath`. | Rejected. |
| 18 | mTLS token uses a different certificate. | Certificate binding rejected. |
| 19 | Public Client RT reused after rotation. | Reuse detected; family response per policy. |
| 20 | Two concurrent refresh requests. | Atomic transition yields at most one successor. |
| 21 | Stale refresh cache for consumed RT. | Does not mint a second successor. |
| 22 | Refresh token revoked during grace period. | Neither reuses RT nor returns successor. |
| 23 | Client Credentials Client requests another audience. | AS does not issue beyond registration. |
| 24 | Wrong Confidential Client secret. | Token endpoint rejects authentication. |
| 25 | Client assertion has wrong `aud` or signature. | Client not authenticated. |
| 26 | Authorization code redeemed a second time. | No new token issued; code reuse policy applied. |
| 27 | SPA sends `client_secret` from JavaScript bundle. | Review flags insecure secret storage design. |
| 28 | Gateway fails to strip `X-Verified-Subject` from Client. | Integration/security test fails until fixed. |
| 29 | Direct backend access bypassing gateway. | Blocked by network/service identity/verification. |
| 30 | RS uses introspection credential of another tenant. | AS rejects/returns metadata per permissions. |
| 31 | RS receives HTTP 401 from AS introspection. | Fail closed; do not treat token as proven inactive. |
| 32 | AS introspection times out, cache miss. | RS fails closed with appropriate service error. |
| 33 | AS introspection returns `active=false`. | RS rejects without disclosing reason. |
| 34 | Cache uses raw token as key. | Security review flags log/redaction issue. |
| 35 | Cache of issuer A token reused for issuer B. | Namespace and issuer checks prevent mixing. |
| 36 | User lacks permission to revoke another tenant's target. | Admin API rejects BOLA. |
| 37 | Mass revoke lacking approval. | Not executed. |
| 38 | Log-privileged operator attempts to view secret store. | RBAC blocks when unauthorized. |
| 39 | CI build outputs credentials to artifacts. | Secret scanning/controls detect. |
| 40 | Proxy strips mTLS certificate binding. | AS rejects Client; ignores forged headers. |
| 41 | AS cache miss during DB outage. | No speculative `active=true`. |
| 42 | Restore DB taken prior to revoke. | Revocation history/epoch prevents token resurrection. |
| 43 | DPoP replay store unavailable. | Fails closed per contract. |
| 44 | Stale AS replica handles refresh. | CAS/fencing prevents double-use. |
| 45 | JWT access token has wrong issuer. | RS signature/issuer/profile checks reject. |
| 46 | JWT token has wrong audience though validly signed. | RS rejects. |
| 47 | JWT ID token presented as access token. | RS rejects wrong token type/profile. |
| 48 | RS token metadata has right scope, user doesn't own object. | Business authorization rejects. |
| 49 | WAF/proxy retries `POST /token` after commit. | Rotation reuse logged and handled; no dual successors. |
| 50 | User logs out while attacker keeps token in RS cache. | Revocation SLO measured accurately; never promise instant. |
| 51 | AS admin account compromised. | Step-up/approvals/audits restrict broad actions. |
| 52 | APM contains raw token in traces. | Test/redaction audit fails; handle leak as incident. |
| 53 | Same token sent to multiple RSs under multi-audience policy. | Each RS checks expected audience and policy. |
| 54 | Issuer mix-up when Client uses two ASs. | Codes/credentials not sent to wrong issuer. |
| 55 | Token exchange/downstream delegation. | New token has right audience/scope; original token not forwarded improperly. |
| 56 | Synthetic load spikes introspection traffic. | AS/RS bounded load, circuit breakers, fail closed. |

### 36.1. Testing Across Trust Boundaries

A good test must prove the **boundary** itself enforces the block, for example:

```text
Given:
  token T active=true
  aud(T)="https://tasks-api.example.com"
  scope(T)="tasks:read"

When:
  attacker presents T to Billing API

Then:
  Billing does not rely solely on active=true
  Billing rejects T for audience mismatch
  Billing records safe denial telemetry
  No Billing data is returned
```

### 36.2. Combined Attack Testing

```text
1. Tạo synthetic Client Credentials client có scope nhỏ.
2. Giả định attacker lấy Client secret.
3. Xin access token hợp lệ trong scope/audience được cấp.
4. Chứng minh AS từ chối resource/scope ngoài registration.
5. Chứng minh RS từ chối cross-tenant/object access.
6. Disable client + revoke grants/tokens theo policy.
7. Đo AS issuance denial và RS rejection trong revocation SLO.
```

Combined testing reflects real attacker capabilities far better than testing a single HTTP 401.

## 37. Monitoring, Logging, and Attacker Detection

### 37.1. Signals to Capture

| System | Security Signal |
|---|---|
| AS token endpoint | Failed Client auth, grant misuse, unexpected scope/resource, issuance spikes. |
| AS refresh store | Consumed-token reuse, family revocation, concurrent CAS conflicts, double-successor anomalies. |
| AS introspection | Caller authentication failures, unusual request rates, metadata access denials. |
| RS/Gateway | Wrong audience, missing scope, object authorization denials, direct backend bypasses. |
| DPoP/mTLS verifier | Proof replay, thumbprint mismatch, invalid cert chains/bindings. |
| Token/permission cache | Stale versions, revocation lag, cache poisoning/invalid schemas, failovers. |
| Secret manager/CI/CD | Unusual secret reads, key rotations, build/artifact leaks, policy changes. |
| Admin API | Cross-tenant attempts, mass revocations, approval bypasses, privileged session anomalies. |
| Network | Suspicious egress, unexpected token endpoint destinations, TLS verification errors. |

### 37.2. Do Not Turn Monitoring into a Credential Leak Source

Logs should contain **request ID, client ID where allowed, issuer, tenant partition, outcome, source node, state version, HMAC token fingerprint**, never raw tokens, refresh tokens, private keys, or full `Authorization` headers.

If using an HMAC fingerprint:

```text
fingerprint = HMAC_SHA256(
    forensic_server_key,
    token_kind + "|" + trusted_issuer_partition + "|" + raw_token
)
```

HMAC keys must be managed separately with restricted permissions; fingerprints do not replace authentication/authorization. Metric labels should have low cardinality—do not use individual token fingerprints or user IDs as high-cardinality Prometheus labels.

### 37.3. Distinguishing Anomalies from Compromise Evidence

A token used from a different IP **does not by itself prove** it was stolen; VPNs, NAT, mobile roaming, and proxies change IPs. Conversely, an attacker may share the same IP or use a legitimate Client runtime.

Increase confidence via **cryptographic sender bindings, authoritative transactions/versions, Client telemetry, access patterns, and exfiltration evidence**, explicitly noting conclusion certainty.

## 38. Incident Response When Token Compromise Is Suspected

### Step 1 — Identify Credential and Actor Capability

Is the exposed credential an access token, refresh token, Client secret, or DPoP/mTLS private key? Might the attacker merely be guessing tokens or actually holding a credential?

### Step 2 — Preserve Evidence Safely

Record request/operation IDs, issuer/tenant/Client, token fingerprint, timestamps, affected RSs, authoritative state, and audits. Never copy raw tokens into tickets/chat.

### Step 3 — Assess Scope and Impact

Were any API requests actually authorized? Which scopes/audiences? Which data was accessed? Can the attacker still mint/refresh new tokens?

### Step 4 — Contain at the Right Scope

- Stolen access token: revoke token; consider grant/family if the leak channel implicates them.
- Stolen refresh token: revoke family/grant, evaluate still-living access tokens.
- Stolen Client credential: disable/rotate Client and revoke related tokens/grants.
- Lost device/XSS: revoke session/family, fix leak source, require reauthorization.
- Compromised AS/key: trigger broader emergency procedures, verify integrity, rotate, and rebuild trust.
- Introspection abuse/DoS: rate-limit, isolation/HA without failing open.

### Step 5 — Verify Effectiveness

Do not check only for admin API HTTP 200. Measure from **AS authoritative revoke commit** until **RSs actually reject** the token across regions/caches; verify the token endpoint stops issuing successors for revoked families.

### Step 6 — Recover

Restore services/token issuance using legitimate credentials/grants, never re-enable compromised secrets, and never “resurrect” revoked tokens to reduce user errors.

### Step 7 — Postmortem

Document root cause, attacker preconditions, which controls succeeded/failed, blast radius, actual SLO, telemetry gaps, and regression tests to add.

## 39. Checklist for Threat-Model Review Sessions

1. Are **assets**—access/refresh tokens, Client credentials, sender keys, and token state—completely listed?
2. Who can **read** raw tokens, secrets, Redis/caches, logs, and backups?
3. Who can **modify** scope/audience/Client registrations, revocations, and introspection configurations?
4. Is there a clear map of **issuer/tenant/RS audiences** and trust boundaries?
5. Do public Clients avoid embedding shared secrets?
6. Do confidential Clients have separate credentials, rotation, and minimal scope/resources?
7. Do token entropy and storage/transport prevent guessing and accidental leaks?
8. Does the RS properly verify issuer, `aud`, scope, expiry, token type, and object/tenant permissions?
9. Does the gateway strip headers and block direct backend access paths?
10. Does AS introspection authenticate/authorize RS callers and minimize metadata?
11. Are DPoP/mTLS (if present) cryptographically verified, including replay/key binding?
12. Does refresh rotation use atomic one-time transitions, reuse detection, and safe grace handling?
13. Do AS and RS caches have TTLs/invalidations/versioning guaranteeing the revocation SLO?
14. Do AS/store outages **fail closed** without confusing them with inactive tokens?
15. Does the admin API enforce per-target authorization, approvals, and anti-abuse audits?
16. Where might CI/CD, SDKs, browsers/mobile, proxies, and observability leak tokens?
17. Do multi-region failovers/restores roll back revoked/consumed state?
18. Does the threat actor hold **token only**, **token + secret**, or **token + sender key**? Has each capability tier been tested?
19. Is it clear **what remains unverified**, and which owner must gather evidence?
20. Are there scenario tests for cross-tenant, wrong audience, replay, revoke lag, and DoS?
21. Do logs support forensic correlation while **never storing raw credentials**?
22. Upon Client/AS/RS compromise, are there appropriate isolation, revocation, rotation, and recovery plans?

Checklists keep reviews from stopping at “OAuth is enabled so we're safe”; security depends on **implementation and operation at every boundary**.

## 40. Common Misconceptions About Attackers

| Misconception | Accurate Understanding |
|---|---|
| “Only Internet outsiders are attackers.” | Low-privilege users, Clients, RSs, insiders, operators, or supply chains can all be entry points. |
| “Opaque tokens can't be read so they can't be abused.” | Bearer tokens remain credentials and can be replayed if leaked. |
| “`active=true` proves the sender is the real Client.” | It confirms token state, not necessarily authenticating the bearer presenter. |
| “Having scope skips object ownership checks.” | Scope and object/tenant permissions are distinct checks. |
| “Valid Client Credentials secret means the business request is valid.” | Client authentication does not replace business authorization. |
| “PKCE stops malicious JavaScript from stealing refresh tokens.” | PKCE protects code exchange; XSS/runtime compromise is a separate risk. |
| “DPoP/mTLS makes tokens unstealable.” | Tokens and private keys can be compromised together. |
| “Redis cache means instant revocation.” | Caches/replicas have stale windows and races; need SLO/invalidation. |
| “If AS doesn't return introspection, pass through to avoid downtime.” | That is failing open; without trusted metadata, fail closed. |
| “The same token used twice is a replay attack.” | Normal Bearer access tokens are used multiple times; refresh/proof/code have different semantics. |
| “Unusual IP always proves an attacker.” | Roaming/VPN/NAT/proxies happen; multiple pieces of evidence are needed. |
| “An admin role allows revoking any token.” | Must check tenant/target/approvals and audits. |
| “RS-A checked the token so RS-B doesn't need audience checks.” | Each RS must protect its own resource boundary. |
| “Offline JWTs revoke more safely than opaque tokens.” | Offline JWTs typically need extra mechanisms to revoke before `exp`. |
| “Revoking one token means the attacker can't request new tokens.” | An attacker still holding a Client secret/refresh token can still mint/refresh. |

## 41. Self-Check Questions

**1.** An attacker reads an opaque access token but cannot understand its contents. Is that token useless?  
**Answer:** No. If it is Bearer and still active, the attacker can try presenting it at authorized RSs; the opaque format does not stop using the token string.

**2.** A user with a valid `tasks:read` token tries to read a task belonging to another user. Is this a Client authentication bug?  
**Answer:** No. This is an object-level authorization/IDOR risk. The RS must check ownership and tenant.

**3.** A Tasks-audience token is sent to the Billing API; introspection returns `active=true`. Should Billing accept it?  
**Answer:** No. Billing must check the resource's exact audience; `active=true` is insufficient.

**4.** A compromised RS can copy Tasks tokens. Which controls prevent those tokens from working at other RSs?  
**Answer:** Audience validation at each RS, scope/object policies, and sender constraints if supported; RS introspection permissions must also be restricted.

**5.** Does an SPA using PKCE ensure refresh tokens placed in `localStorage` cannot be read by XSS?  
**Answer:** No. PKCE does not protect storage after code exchange; XSS defenses, token storage architecture, and rotation/sender constraints are needed.

**6.** A Confidential Client secret leaked, though no refresh token leaked. What can an attacker do if the Client is permitted `client_credentials`?  
**Answer:** The attacker can request new access tokens within permitted grants/scopes/audiences if the AS only requires that secret; rotate/disable the Client and inspect issued tokens.

**7.** A consumed refresh token is resubmitted. Does that prove an attacker stole the token?  
**Answer:** Not necessarily. It could be a retry/lost response/multi-tab race; the AS must apply replay policy and investigate authoritative state.

**8.** Can an RS trust `X-Verified-Subject` sent directly by a Client to the backend?  
**Answer:** No. Trust only context produced via a trusted gateway/service identity, strip untrusted headers, and block bypasses.

**9.** Can a DPoP access token be used across multiple requests?  
**Answer:** Yes, if each request carries a valid fresh proof per policy; never accept replays of the same proof `jti` within the acceptance window.

**10.** A compromised administrator has permission to revoke one tenant. What stops them from affecting other tenants?  
**Answer:** Per-target authorization, tenant binding, least privilege, approvals, and management API audits.

**11.** AS introspection times out during an RS cache miss. Should the token be assumed valid?  
**Answer:** No. Unable to verify, so fail closed and return an appropriate service error.

**12.** Why is simply deleting a Redis cache key upon revocation insufficient?  
**Answer:** A stale in-flight read can write `active` back; versioning/tombstones/CAS and authoritative consistency per SLO are needed.

**13.** Does a Bearer access token making 50 API calls in 5 minutes by itself prove a replay attack?  
**Answer:** No. Normal Bearer access tokens are used multiple times; examine behavior, sender evidence, scope/audience, and permissions.

**14.** The RS sees a token with the right scope, yet the user lacks permission on the Billing record. Should it be allowed?  
**Answer:** No. Business authorization/object-level permissions remain mandatory.

**15.** If an attacker holds both the refresh token and DPoP private key, will sender constraints still block them simply because the token is bound?  
**Answer:** Not necessarily. Rotation/reuse detection, expiry/revocation, risk monitoring, and incident response are needed.

**16.** If all API checks are correct yet the AS token store is compromised, can the threat model ignore the risk?  
**Answer:** No. The AS is the trust anchor governing issuance/state; infrastructure hardening, independent audits, integrity, and recovery are required.

**17.** Can mass revocation be an attack type?  
**Answer:** Yes. A compromised insider/admin account can use revocation functions to cause DoS; scoped admin policies and approvals are needed.

**18.** What is the difference between “threat actor has Client ID” and “threat actor has Client secret”?  
**Answer:** Client ID is an identifier, not proof of Client identity; a valid secret can allow an attacker to authenticate as a confidential Client if other conditions hold.

**19.** Where do opaque tokens and JWTs differ when stolen?  
**Answer:** Both Bearer access tokens can be reused if leaked. Opaque tokens typically check state online while JWTs can verify offline; revocation/cache/key considerations differ.

**20.** What is the most important output of a threat model?  
**Answer:** Documenting attacker capabilities, assets, trust boundaries, attack paths, verified controls, residual risks, tests, and a plan to resolve unverified assumptions.

## 42. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS, grants, access/refresh tokens, scope, Client authentication, and authorization codes.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer-token security, token transport, and `invalid_token`/`insufficient_scope` errors.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization-code exchange; does not replace token storage security.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, AS introspection endpoint, metadata, and query permissions.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens within appropriate scope and authority.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding resource/audience when requesting access tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/downstream token exchange, avoiding wrong-audience tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and sender-constrained tokens with mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, token binding, `jti`, and replay prevention.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access-token JWT verification/type/claims, compared with opaque introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern threat mitigations, refresh rotation/sender constraints, client security.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): assertion JWT, signatures, Client identity, and audience.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying algorithms, keys, issuer/audience, and avoiding token confusion when using JWTs.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): helps mitigate issuer mix-up in authorization flows per profile.

**Conclusion:** **Potential attackers** in an OAuth 2.0 system are not just unauthenticated outsiders. They can be **low-privilege users, holders of exposed tokens, compromised Clients or RSs, insiders, proxies, AS/token store compromises, and resource-exhaustion bots**. A useful threat model must state **what privileges they start with, which assets they can acquire, which boundaries they cross, what impact they cause, and which defense layers truly block them**. Opaque tokens and introspection support state verification, yet still require **least privilege, scope/audience/object authorization, token storage hygiene, rotation/sender constraints, revocation consistency, cache SLOs, safe logging, and fail-closed behavior**. Never infer security from a token's format or a single `active=true` result; validate every boundary with attack scenarios and controlled tests.
