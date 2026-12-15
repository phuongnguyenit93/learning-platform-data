# Access Token Lifecycle in IAM: Issuance, Usage, Expiration, and Revocation

**Access token lifecycle** is the end-to-end process from when the **Authorization Server (AS)** decides to issue an access token to a client, until the token is received, verified, and used in an access decision by the **Resource Server (RS)**, and then **expires or is rejected/revoked** according to policy. The problem is not merely generating a signed string with an expiration time: an organization must also ensure the token has the right **subject, client, audience, scope, time, tenant, and current privilege state**, especially after an employee changes roles or leaves the organization.

The lesson **“Access Token Lifecycle”** belongs to the **Tokens and Credentials** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module examines identity management across **Joiner–Mover–Leaver (JML)**: verification, account creation, entitlement provisioning, role changes, review, and revocation; combining **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access. In this lesson, every JML event is examined from the perspective of **access tokens issued before the event** and **access tokens issued after the event**.

**Opening scenario:** An employee with payment approval permission receives an access token at 08:55, and the token expires at 09:25. At exactly 09:00, the HRIS records a **Mover** event and IGA removes the Approver permission. If the API only checks the JWT's signature, audience, and expiration time, the old token might still be able to invoke the approval function until 09:25. Removing the group in the IdP or completing a SCIM PATCH is not enough to prove that the permission is gone. You need to understand **token lifetime, early blocking mechanisms, policies at the RS/PEP, and actual access evidence**.

## 1. What Is an Access Token and What Is It Not?

In OAuth 2.0, an **access token** is a credential that a client uses to access a **protected resource** at a Resource Server within the scope permitted by the authorization system. A token can be an **opaque** string that must be checked via the AS/introspection, or have a self-contained format such as a **JWT** so that the RS can verify it locally under a trust contract.

| Concept | Function | What Not to Infer |
| --- | --- | --- |
| **Access token** | Carries proof for the client to call an API within the authorized scope. | A valid token permits every object/action. |
| **Refresh token** | A credential that an eligible client uses with the AS to request a new access token. | A token used directly to call a Resource Server. |
| **OIDC ID token** | Confirms the user authentication event for the OIDC client per protocol. | A credential for calling APIs in place of an access token. |
| **SSO/IdP session** | A login session that helps the user authenticate or initiate a new authorization flow. | When the session closes, all issued access tokens immediately become invalid. |
| **Application/client credential** | Authenticates a confidential client or workload with the AS/STS. | This credential itself is the API's access token. |
| **Entitlement/role/grant** | Permissions of a subject/client in IAM or an application. | All issued tokens always reflect the latest permissions. |
| **API key / PAT** | A target/API-specific credential; may exist outside OAuth. | Automatically follows the revocation cycle of an OAuth access token. |

**An access token does not necessarily contain a user identity.** In **client credentials**, the token may represent an application/workload without a user present. In a **delegated** flow, the token involves both the client, the resource owner/user, and the authorized scope per the AS/RS contract. Do not impose a single universal claims structure across all providers.

### Distinguishing Validity and Authorization

- **Token validity**: Was the token issued by a trusted issuer, is it within its validity window, for the right intended recipient, of the right type, and does it have the required authentication proof?
- **Token authorization**: Does the subject/client **currently** have permission to perform the specific action on this resource/tenant/context?
- **Enforcement**: Do APIs, batch workers, and data-write paths actually block the request when either check fails?

A **valid** token does not automatically mean the action is **ALLOW**. This is a fundamental boundary to maintain throughout the token lifecycle.

## 2. Components Involved in the Token Lifecycle

~~~mermaid
flowchart LR
    HR["HRIS / JML"] --> IGA["IGA: desired access, roles, expiry"]
    IGA --> IDP["IdP / Directory"]
    IGA --> POL["Policy / Entitlements"]
    U["User or workload"] --> C["OAuth Client"]
    C --> AS["Authorization Server"]
    IDP --> AS
    POL --> AS
    AS --> TOK["Access token + metadata"]
    TOK --> C
    C --> RS["Resource Server / API"]
    RS --> V["Token verification"]
    RS --> PEP["PEP + domain authorization"]
    POL --> PEP
    PEP --> DATA["Protected resource"]
    RS --> AUD["Audit / Monitoring"]
    AS --> AUD
~~~

| Component | Role in Lifecycle | Evidence to Reconcile |
| --- | --- | --- |
| **Resource owner/user** | Logs in or grants authorization when the flow requires it. | Stable subject ID, JML status, grant/consent. |
| **Client** | Requests tokens and presents them to the right RS. | Client ID, client type, authentication method, redirect/PKCE or workload trust. |
| **Authorization Server** | Verifies token issuance conditions, scope/grant, issues tokens, supports refresh/revocation/introspection depending on design. | Issuer, policy/grant version, token events, credential trust. |
| **Resource Server** | Receives the credential and determines whether the action is allowed. | Audience, validity, tenant/resource, PEP outcome. |
| **Identity Provider / HRIS** | Provides identity, employment status, and authentication events. | Subject mapping, effectiveAt, status/revision. |
| **IGA / RBAC / ABAC** | Manages desired privileges, policies, and permission changes. | Granted vs. effective, conditions, SoD, TTL. |
| **Gateway/API worker** | Entry point or secondary processing path. | Coverage of all endpoints/bulk/async paths. |
| **Audit/SIEM** | Records token issuance, usage, rejections, revocations, and anomalies. | Timestamp, correlation, issuer, client, policy version, without raw tokens. |

### Separating Component Identities

**User identity**, **OAuth client identity**, **workload identity**, and **target resource/account ID** can be different. A backend calling an API on behalf of a user must pass proper **valid delegation**; an app-only batch job should not be misattributed as an action by the employee who owns the job.

## 3. States of an Access Token

For operations, you can picture a token moving through the following logical states; this is a **descriptive model**, not a standard state machine mandated by OAuth:

~~~mermaid
stateDiagram-v2
    [*] --> NOT_ISSUED
    NOT_ISSUED --> ISSUED: AS approves grant and creates token
    ISSUED --> ACCEPTABLE: Within validity + passes verification checks
    ISSUED --> EXPIRED: Expiration time passed
    ACCEPTABLE --> ACCEPTABLE: Valid request, authorization ALLOW
    ACCEPTABLE --> REJECTED: Wrong scope/resource/tenant or blocked
    ACCEPTABLE --> EXPIRED: exp reached
    ACCEPTABLE --> REVOKED_OR_BLOCKED: Token/grant/subject invalidated per enforcement mechanism
    REJECTED --> ACCEPTABLE: If only a specific request was DENY, token remains valid for other actions
    REVOKED_OR_BLOCKED --> [*]
    EXPIRED --> [*]
~~~

### Do Not Confuse REJECTED with REVOKED

A request returning **403 Forbidden** because the token lacks a scope does not make the token disappear; the client may still successfully call another endpoint that matches its scope. Conversely, a token **revoked by policy** needs to be rejected at mandatory RSs according to defined capabilities and SLAs, rather than being blocked for just a single action.

### A Token Has No Uniform System-Wide “Lifecycle State”

An issued self-contained JWT may have **no separate session record** at each RS. The AS may have invalidated the refresh grant while the RS still verifies the old JWT using the public key and accepts it until expiry. Do not infer that because the AS shows “revoked”, every node/edge cache has stopped returning ALLOW.

## 4. Issuance: What Must Pass Before Issuing an Access Token?

Issuing a token is a **security decision**, not an arbitrary random-string generation action. Checks depend on the OAuth grant type, client class, and deployment policy.

1. **The client is identified** and registered or trusted by the AS.
2. **Client authentication or proof** matches the client type: confidential client secret, mTLS, `private_key_jwt`, workload federation, or other public-client protections.
3. **Valid grant flow**: authorization code + PKCE for appropriate user flows, client credentials for app-only when permitted, token exchange if a contract exists.
4. **Subject/grant remains eligible**: HRIS/IdP status, contract, suspended, consent, approved entitlement, and restrictions.
5. **Audience/resource is selected accurately** for the target API; do not issue multipurpose tokens arbitrarily.
6. **Scopes/app roles are checked** against client grant, user permissions, and policy; do not trust the scope string requested by the client as already approved.
7. **Expiration** is set according to risk, token type, and revocation capability; do not assume a short TTL replaces authorization.
8. **Issuance metadata**: issuer, timestamps, token ID/reference if applicable, client/subject, and sufficient audit events for investigation.
9. **Sender constraint** if required by policy; the token may be bound to a certificate or proof-of-possession key.
10. **Do not return credentials into logs, URLs, or unnecessary storage locations**.

### Two Common Issuance Models

| Flow | Audience | Lifecycle Notes |
| --- | --- | --- |
| **Authorization Code + PKCE** | Applications with interactive users. | User authentication, redirect/PKCE, consent/grants, access token and possibly refresh token; a session cookie does not equal an access token. |
| **Client Credentials** | Confidential clients/workloads without user interaction. | App-only permissions, client authentication/trust, usually no refresh token needed; must manage the workload principal and separate credentials. |

Other flows should only be used when compliant with standards/AS contracts. **Do not use Resource Owner Password Credentials as the default for new jobs/apps**, and do not turn an employee's username/password into an automation credential.

## 5. Sequence Example from Login to API

~~~mermaid
sequenceDiagram
    participant U as Employee
    participant C as Client application
    participant AS as IdP / Authorization Server
    participant RS as Finance API / Resource Server
    participant P as Current policy + resource state
    U->>C: Access Finance feature
    C->>AS: Authorization request (PKCE, redirect, scopes...)
    AS->>U: Authenticate and request consent if needed
    U-->>AS: Complete authentication
    AS-->>C: Authorization code
    C->>AS: Exchange code + PKCE verifier
    AS-->>C: Access token (+ refresh token if issued)
    C->>RS: Request with access token
    RS->>RS: Validate token/issuer/audience/expiry
    RS->>P: Check actor, tenant, action, resource, JML/SoD
    P-->>RS: ALLOW or DENY
    RS-->>C: Data or appropriate error
~~~

**Important note:** the diagram simplifies browser/client components and redirect protection; it does not depict tokens being passed via URL query parameters. In an application with a backend-for-frontend, tokens may be kept server-side rather than in the browser. Choose the design based on the threat model; do not treat the diagram as guidance to store tokens arbitrarily in JavaScript.

## 6. Access Tokens as JWT vs. Opaque

| Criterion | Self-Contained JWT | Opaque/Reference Token |
| --- | --- | --- |
| **Visible data** | Claims in the payload can be Base64URL-decoded, usually **not encrypted**. | Does not need to be meaningful to client/RS other than the verifier. |
| **RS verification** | Verify signature/JWKS, issuer, audience, time, token type, claims. | Usually introspected with the AS or checked via a dedicated system. |
| **Latency** | Can be verified locally/offline quickly. | May incur network calls or cached introspection results. |
| **Early revocation** | Needs additional mechanisms if not waiting for expiry. | AS can report inactive, though dependent on caching and propagation. |
| **Risks** | Stale claims, key/cache drift, payload data exposure, token replay. | AS availability, stale cache, token secret exposure. |
| **Best suited for** | APIs needing high throughput/offline verification with suitable TTL/controls. | Needing centralized state control or hiding claims from the client. |

**There is no rule that “JWT is always better than opaque” or vice versa.** Selection is based on risk, latency, revocation SLA, AS/RS capabilities, privacy, and operations. A JWT can still be a **bearer token**; a digital signature does not automatically make a token sender-constrained.

## 7. Key Claims and How to Interpret Them

Example JWT token carrying minimal information (illustrating structure only, **not a valid token or standard claim set for every issuer**):

~~~json
{
  "iss": "https://idp.example.internal",
  "sub": "person-4821",
  "aud": "finance-api",
  "client_id": "finance-web-client",
  "scope": "invoice.read payment.approve",
  "iat": 1795400000,
  "nbf": 1795400000,
  "exp": 1795400900,
  "jti": "token-demo-001"
}
~~~

| Claim/Attribute | Typical Meaning | Controls to Note |
| --- | --- | --- |
| **iss** | Token issuer. | Match exact issuer trust configuration; do not trust automatically. |
| **sub** | Token subject per contract. | May be a user or application; do not default to email, do not interpret all providers identically. |
| **aud** | Audience or set of audiences. | Token must be intended for the current RS; avoid token confusion. |
| **client_id / azp / appid** | Client/authorized party per profile/provider. | Select claim per issuer contract; do not copy vendor mappings arbitrarily. |
| **scope / scp / roles** | Scopes or roles assigned by AS per profile. | Permissions per action/resource/tenant are still needed at RS; do not assume the entire policy is inside the token. |
| **iat** | Issued-at timestamp. | Helps analyze token age; insufficient on its own to verify currency. |
| **nbf** | Must not be accepted before this timestamp. | Check with bounded clock skew tolerance. |
| **exp** | Expiration timestamp. | Do not accept token after expiry; do not promise early revocation without a mechanism. |
| **jti** | Token ID when provided by issuer. | Useful for denylist/replay detection; not every token has a `jti`. |
| **cnf** | May describe proof-of-possession binding. | RS must verify actual proof/certificate, not merely read the claim. |

**Merely parsing a JWT and reading its claims is not enough.** The RS must verify cryptographic integrity, token type, issuer/audience, and policy; never trust a JWT string from another source simply because its contents look reasonable.

## 8. Expiration: exp, nbf, TTL, and Clock Skew

A token may be issued at **issuedAt** and expire at **exp**. **TTL** is the duration a token can be accepted with respect to time validity, not the total duration a user's entitlement remains valid.

~~~text
08:55     Access token issued for Payment Approver
09:00     Mover takes effect, Approver permission removed in IGA
09:00+    Old token still has exp=09:25
09:25     Token expires by time
~~~

### The “Stale Authorization Window” Problem

If the RS only checks signature and `exp`, the interval **09:00–09:25** is a **potentially residual privilege window** (assuming the token still has claims/permissions used by the RS). If current-state authorization or token revocation is honored by the RS, access can be blocked before 09:25.

### TTL Principles

- **Shorter** typically reduces how long a leaked bearer token can be used, but increases token issuance frequency and AS dependency.
- **Longer** reduces refresh needs but increases risk when privileges change or tokens are exposed.
- Choose TTL based on **risk/sensitivity, client type, refresh/reissue capability, RS revocation model, availability**, and JML SLA.
- Maintain **bounded clock skew tolerance**; do not add an overly large “grace” period that defeats `exp`.
- Check `nbf`, `exp`, and issuance time per profile with synchronized timezones/clocks; do not treat the client clock as a policy source.
- **An expired token does not automatically clean up server-side grants** and does not prove the refresh token has been invalidated.

### Revocation Capability Calculation Example (For Analysis Only)

If an access token has a 15-minute TTL and the RS cannot reject it early, a token issued **right before the revocation mark** may remain usable for nearly 15 minutes. This does not guarantee every token lives a full 15 minutes: it also depends on enforcement policy, network, session/grant, and target. You must **measure actual behavior at the RS**, rather than relying on promises from configuration.


## 9. Storing and Transmitting Access Tokens from Client to API

Access tokens are typically **sensitive credentials**. With bearer tokens, anyone who captures a valid token can use it within the token's limits and any additional protections, so reading, copying, and transmitting tokens must be restricted.

### Controls Categorized by Client Type

| Client Type | Handling Approach | Typical Risks |
| --- | --- | --- |
| **Backend confidential client** | Keep token on server, protect process/secrets, send to target over TLS, partitioned cache. | SSRF, logs/traces leaking `Authorization` header, mixing up tokens across tenants. |
| **Browser SPA/public client** | Authorization Code + PKCE, token storage based on threat model; consider BFF/server-side session. | XSS, malicious extensions, token living in browser context, CSRF when using cookies. |
| **Native/mobile public client** | PKCE, OS-backed secure storage, secure redirect URI, limit token exposure. | Device compromise, backup/clipboard/log leaks, app impersonation. |
| **CLI** | Token cache protected by OS permissions, expiry, revoke on sign-out. | Shared workstation, terminal history, diagnostic output. |
| **Batch/workload** | Managed/federated identity, short-lived tokens, workload-bound storage, no hard-coding. | Container image/log/process memory, broad trust bindings. |

**There is no universal advice that “always storing access tokens in localStorage” or “cookies are always completely safe” holds true.** Cookies can reduce JavaScript's ability to read the token if `HttpOnly`, but require CSRF/SameSite protections, session fixation defenses, and backend policies; `localStorage` carries XSS and lifetime risks. Choose according to topology, threat model, and client protection capabilities.

### Token Transmission Rules

- Transmit access tokens over **TLS**; for bearer tokens, typically use **`Authorization: Bearer`** per the API contract.
- **Do not send tokens in URL query parameters**, as they easily leak via logs, browser history, referrer, and monitoring.
- Do not log raw bearer tokens in **application logs, reverse-proxy logs, traces, crash reports, error telemetry, or tickets**.
- Only send tokens to **allowed target origins**; be cautious with HTTP redirects and clients that automatically forward the `Authorization` header.
- Avoid forwarding a token to a downstream API with a **different audience**; use a valid flow to obtain a new token or token exchange if needed.
- When the response is 401/403, do not automatically fall back to a **shared admin credential** to “fix” it.

## 10. How Does the Resource Server Verify an Access Token?

Verification differs between **self-contained JWTs** and **opaque tokens**, but the end result must be a **trusted principal and authorization context**.

### JWT Verification Flow

~~~mermaid
flowchart TD
    A["API receives token via permitted channel"] --> B{"Valid token type/syntax/size?"}
    B -->|No| N["Reject 401 / invalid credential"]
    B -->|Yes| C["Issuer trust + allowed signature algorithms"]
    C --> D["Verify signature/JWKS & key validity"]
    D --> E["Check exp, nbf, audience, issuer, token profile"]
    E --> F{"Cryptographic & protocol checks PASS?"}
    F -->|No| N
    F -->|Yes| G["Resolve client/subject from verified claims"]
    G --> H["Check current role/ABAC/SoD/tenant/resource"]
    H --> I{"Action authorized?"}
    I -->|No| J["DENY 403/404 per API contract"]
    I -->|Yes| K["ALLOW and audit authorized action"]
~~~

**The order in the diagram is conceptual**; frameworks may order checks differently. What is mandatory is that all relevant constraints pass **before side effects**.

1. **Accept only the right token type** for the endpoint; do not accept an OIDC ID token in place of an access token.
2. **Issuer allowlist** per trusted configuration; do not automatically accept any issuer URL from the token.
3. **Signature and keys**: verify allowed algorithms and keys belonging to the right issuer; do not trust arbitrary JWT headers to dictate a remote key URL or algorithm.
4. **Audience** matches the exact API; additionally check client/authorized party if mandated by policy.
5. **Time claims** including `exp`, `nbf`, and other profile conditions, with bounded clock skew.
6. **Claim semantics** per issuer contract; `sub` may represent a human or an app, and roles/scopes vary by profile.
7. **Grant/current-state checks** when needed to meet revocation SLAs before token expiration.
8. **Business authorization** by subject, action, tenant, resource, workflow state, and SoD.
9. **No unauthorized effects** upon denial, including async jobs, exports, or queued tasks.
10. **Audit reason** and policy version without storing raw tokens.

### For Opaque Tokens

The RS may call an **introspection endpoint** (if provided by the AS) to check whether the token is active and inspect metadata. The RS must **authenticate the introspection channel**, restrict target/issuer, and not accept responses from arbitrary endpoints. **Caching introspection** improves performance but can create a delayed revocation window; cache TTL must be factored into the SLA of sensitive privileges.

### 401 and 403

Per API contracts, **401 Unauthorized** is generally for invalid tokens/missing authentication; **403 Forbidden** is for a valid token lacking sufficient permissions. Some APIs may use 404 to reduce resource disclosure. Do not assume **a single HTTP status code** proves policy enforcement, especially when the API returns 503 or a route bypasses the PEP.

## 11. Refresh Token: A Separate Credential and Lifecycle

A **refresh token (RT)** allows an eligible client to request a new access token without repeating the full authentication flow. Not every client receives a refresh token; **client credentials** typically request a new access token via client authentication without needing an RT.

### Typical Refresh Lifecycle

~~~mermaid
sequenceDiagram
    participant C as Eligible client
    participant AS as Authorization Server
    participant DB as Token / Grant Store
    participant RS as Resource Server
    C->>AS: Valid authorization flow
    AS->>DB: Store grant and refresh-token family metadata
    AS-->>C: Access token AT1 (+ refresh token RT1)
    C->>RS: Request using AT1
    RS-->>C: ALLOW/DENY per token + policy
    C->>AS: Request AT2 with RT1 when appropriate
    AS->>DB: Check grant, client, RT validity/reuse
    DB-->>AS: Active / revoked / compromised
    AS-->>C: AT2 (+ RT2 if rotation is applied)
~~~

### Refresh Token Controls

- **A refresh token is a sensitive credential**; do not place it in URLs/logs, and protect it according to client type.
- **Public clients** need controls aligned with Security BCPs such as **refresh token rotation or sender-constraining**, depending on the AS/client contract.
- With rotation, when RT1 is used and replaced by RT2, **RT1 must not be reusable as a valid refresh token** by design; reuse can trigger risk detection and invalidate the token family/grant.
- **Design for race conditions**: two concurrent refresh requests or network retries must not cause the system to silently accept replay or disrupt legitimate user experiences uncontrollably.
- Policy may apply **absolute expiry, idle timeout, session reauthentication, and device/client binding**; do not assume RTs live indefinitely.
- **Revoking a refresh token does not automatically invalidate already-issued access tokens** if the RS still accepts the old AT.
- On Mover/Leaver, check both **the ability to issue new tokens** and **permissions from old tokens**.

### Reuse and Token Theft

If RT rotation detects reuse of a replaced token, the AS can **revoke the refresh token family** and require fresh authentication; however, this detection does not automatically identify which party is the attacker and does not guarantee existing ATs are blocked by RSs. Telemetry, incident response, and risk-based checking of issued access tokens are required.

## 12. Renewing Access Tokens, Reauthentication, and Refresh Are Not Synonymous

When an access token is nearing expiration, the client can:

1. **Refresh**, if issued an RT and the client has a valid flow.
2. **Request a new access token** via client credentials/workload federation, when there is no RT.
3. **Perform a new authorization flow**, which may reuse the SSO session or require reauthentication/step-up per policy.
4. **Deny or prompt the user to re-authenticate** if the grant or session is no longer eligible.

| Event | What to Check | Does Not Mean |
| --- | --- | --- |
| Access token expired | API rejects expired token; client can request a new one if grant remains. | User has logged out of SSO. |
| Refresh success | AS decided the grant/refresh was valid at refresh time. | Every action at the API is ALLOW. |
| Refresh failed | RT grant revoked/expired, invalid client, or AS error. | API has definitely blocked old ATs. |
| Reauthentication | User re-verified per policy. | Old permissions are re-granted without checking IAM. |
| Step-up MFA | Raises assurance for sensitive actions if defined. | SoD and tenant/resource checks are bypassed. |

### Reasonable Client Retries

If an API returns an invalid/expired token error, the client **should not refresh infinitely**; handle it once in a controlled manner to avoid request storms when the AS fails and keep user/session state consistent. When receiving a 403 due to missing permissions, continuously auto-refreshing **will not make entitlements appear** and creates unnecessary load.

## 13. Access Token Revocation: Different Mechanisms

**Revocation** can involve **a token, a refresh token, an authorization grant, a client credential, or an entire subject/client**. Each model has a different scope; be explicit about what is actually invalidated and where.

| Control | Strengths | Limitations / What Must Be Proven |
| --- | --- | --- |
| **Short TTL** | Limits the age of tokens not checked for status. | Does not block immediately on Mover/Leaver, leaks, or key compromise. |
| **OAuth token revocation endpoint** | Client/AS has a contract-based revoke mechanism, often involving RT/AT. | Actual effectiveness depends on token type, AS/RS, and propagation. |
| **Token introspection** | RS checks token status near request time. | AS availability, network latency, stale cache, multi-RS verification. |
| **JWT `jti` denylist** | Can block a specific token before expiry. | Requires `jti`, shared/state store, TTL, propagation, and proper operation. |
| **Subject/client entitlement version** | Blocks old tokens when policy version/account state changes. | RS must check online/cache or a trusted policy information point. |
| **Central authorization at PEP** | Blocks actions no longer permitted even when token is valid. | All execution paths must call PEP; policy/cache must be sufficiently fresh. |
| **Sender-constrained token** | Limits reuse of copied tokens if attacker lacks key/cert. | Does not revoke tokens by itself or stop a compromised legitimate client/runtime. |
| **AS signing key rotation** | Rotates signing keys for key governance. | Should not be treated as an individual revocation mechanism; may impact all tokens using the old key. |
| **Gateway deny/containment** | Blocks requests during incidents using edge policies. | Does not block gateway bypass paths if they exist. |

### OAuth Revocation Endpoint

RFC 7009 defines the **token revocation** mechanism with specific semantics and support options. A client can send a token to be revoked to the AS via a protected endpoint; however, **do not infer that a single successful call immediately causes every issued JWT to be rejected at every RS**. You must understand access/refresh token types, token families, RS caching, and provider architecture.

### Comparing Revocation vs. Introspection

- **Revocation**: changes the state of a credential/grant at the authoritative system.
- **Introspection**: the RS **queries the status** or metadata of a token; it is not a revocation command.
- **Verification**: testing a request at the RS after the change; this is the true enforcement evidence.

**A successful revoke request alone is not enough.** When deciding to terminate access, you must measure **when required RSs actually DENY** per policy and SLA.

## 14. Logout, Session Termination, SSO, and Access Tokens

A system may simultaneously have:

- User's **IdP/SSO session**.
- **Web application session** at the Service Provider/Relying Party.
- Client's **OAuth authorization grant**.
- **Refresh token** in a protected cache/store.
- **Access tokens** issued for one or more RSs.
- **Local API keys/PATs** outside OAuth flows.
- Other **workload/service account credentials**.

### Logout Does Not Equal Token Revocation

~~~mermaid
flowchart TD
    L["User logs out of web app"] --> S["App deletes local session/cookie"]
    L --> I["May request IdP session logout"]
    L --> R["May revoke refresh grant/token per flow"]
    S --> A["Access tokens issued for RS"]
    I --> A
    R --> A
    A --> Q{"Does RS support early revocation/current-state?"}
    Q -->|Yes| D["Token can be DENIED before exp"]
    Q -->|No| E["Token may remain valid until exp"]
~~~

Arrows indicate **relationships that must be examined**, not an assertion that clearing a cookie directly affects tokens. OIDC logout has multiple mechanisms and support levels; SSO sign-out, RP sign-out, and API access token revocation must be designed separately.

### IdP Disable and SCIM Deprovision

- **Disabling a user at the IdP** typically prevents new authentication/issuance depending on policy.
- **SCIM PATCH `active=false`** or removing groups typically modifies accounts/groups at the target application; **it is not a global JWT/refresh token revocation standard**.
- **Application-local roles/sessions/ACLs** can exist outside what SCIM synchronizes.
- If the target continues allowing API calls with old ATs, current-state checks/revocation/TTL mitigation are needed at the target.
- On Leaver, **do not close deprovisioning solely based on IdP/SCIM acknowledgments**.

## 15. How Does JML Affect the Access Token Lifecycle?

| Event | Requirements for New Tokens | Requirements for Old Tokens | Final Evidence |
| --- | --- | --- | --- |
| **Joiner before `effectiveAt`** | Do not issue business privileges before eligibility. | Pre-provisioned account must not use tokens for access. | API DENY before start date and ALLOW right scope after activation. |
| **Joiner activation** | Issue tokens per approved role/tenant. | Do not auto-restore old grants from an account sharing the same email. | Positive/negative probes at RS. |
| **Mover role change** | New tokens must not carry old conflicting permissions. | Old tokens carrying old permissions must be blocked per SLA. | DENY old action, ALLOW new action, no SoD conflict. |
| **Suspension/security hold** | Stop issuing new tokens violating the hold. | Block active tokens/sessions per incident policy. | PEP DENY and timing audit. |
| **Leaver** | Do not issue new grants/tokens for terminated subject. | Access/refresh tokens, sessions, local PATs handled per design. | Verified DENY at mandatory targets. |
| **Rehire** | Verify identity link, new roles, and new approvals. | Do not automatically reuse historical tokens/permissions. | Current entitlement checks and no regrant. |
| **Contract expiry** | Client/user must not continue receiving privileges after expiry. | Grants/tokens/keys within contract scope are revoked. | RS/target deny per SLA. |

### Mover and SoD Risks

An employee moving from **Payment Creator** to **Payment Approver** might hold a token containing Creator claims issued before the Mover event. If the system grants the new Approver role before blocking the old Creator permission, it can create a **SoD conflict window**. A strict policy may require **revoke-before-grant** or holding activation of the new privilege until the RS verifies the old action is no longer allowed.

**However**, even after Creator permissions are removed, **transaction-level SoD** must still deny the employee from approving a transaction they previously created. Actor/resource history does not vanish simply because roles/tokens changed.

### Do Not Rely on Email to Identify Subjects

JML must use a **stable subject ID**, verified target account mappings, and event `revision`/`effectiveAt`. Emails that change or get reused can cause the system to revoke the wrong tokens or re-grant old privileges to someone else.

## 16. Service Identity and Client Credentials in the Token Lifecycle

For **machine-to-machine**, the privileged subject may be a **service principal** rather than a human user. Notable risks:

1. **App registration** exists without an owner or inventory.
2. A client secret/certificate is shared between staging and production.
3. **Client Credentials Grant** is permitted to obtain tokens for overly broad tenants or APIs.
4. Workload federation trusts wildcard repositories/namespaces/issuers out of scope.
5. A job is deleted, yet **client grants, trust mappings, and local API keys** remain active.
6. A principal has permission to **assumeRole/impersonate** a stronger service.
7. Someone with permission to edit CI/CD pipelines uses the workload identity to bypass SoD.
8. A credential is rotated, yet access tokens issued from it are still valid.

### Application Lifecycle Corresponding to JML

| Phase | Required Actions |
| --- | --- |
| **App Joiner/onboarding** | Create principal, owner, trust, grants/TTL, positive/negative tests. |
| **App Mover/change** | Change repo/cluster/owner/tenant/scope; re-approve and remove old trust/grants. |
| **App Leaver/decommission** | Stop workload, revoke clients/keys/trust/grants, and verify API DENY. |
| **Human owner Mover/Leaver** | Transfer ownership, revoke old permissions on vault/repo/CI/CD, evaluate rotation; do not indiscriminately delete valid running services. |

**A Client ID is not a secret**, and a token carrying a client identity does not automatically grant all privileges. The Resource Server must enforce scope/app role **and resource-level policy**.

## 17. Sender-Constrained Tokens: Reducing Bearer Token Copying Risk

A copied bearer access token can be used elsewhere if RS conditions allow it. **Sender-constrained** tokens bind token usage to proof that the caller possesses a key/certificate.

| Mechanism | Idea | Verification Points |
| --- | --- | --- |
| **mTLS-bound access token** | Token is bound to a client-side certificate/key. | RS verifies certificate presented on the connection and binding in the token/introspection per profile. |
| **DPoP** | Client proves possession of private key via per-request proof. | RS verifies proof signature, `htm`/`htu`, timestamp, `jti`/replay, key binding, and access-token hash per profile. |
| **Bearer token + TLS** | Secures transport channel, though token is not sender-bound. | Prevent token leaks in endpoints, logs, browsers, and service intermediaries. |

### Properly Understanding Defensive Capabilities

- Sender-constrained tokens **can reduce the replayability of an individually stolen token** if the attacker lacks the key.
- They do not block every case of a **compromised runtime/client**, where an attacker can make the client sign proofs or use credentials in place.
- They do not replace **audience, scope, object authorization, SoD, or expiry/revocation**.
- With proxies/load balancers terminating TLS, proper **binding and trusted forwarding** must be ensured; do not trust self-asserted client HTTP headers as mTLS proof.
- DPoP proofs may require **replay protection and nonces** depending on deployment; key rotation for DPoP clients must also be designed.

This is a supplemental control for the threat model, not an assertion that every token in a system is sender-constrained.


## 18. Token Exchange, OBO, and Token Lifecycle Across Multiple APIs

In multi-tier systems, a backend may receive a token intended for **API A** and then need to call **API B**. **Do not forward API A's raw bearer access token to B** when the audience is not intended for B, and do not use a broad app-only credential to accidentally bypass user permissions.

### Two Clear Models

| Model | Authorized Subject | What Must Be Preserved |
| --- | --- | --- |
| **Delegated/OBO** | Backend acts on behalf of the user per grant permitted by the AS. | User identity, client identity, audience B, scopes, consent, and resource policy at B. |
| **Application-only** | Backend acts under the application's own permissions. | Application principal, tenant/resource access, which functions are allowed without a user. |

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as API A / Backend
    participant AS as Authorization Server
    participant B as API B
    U->>A: Request with token intended for API A
    A->>A: Verify token and user rights on resource A
    A->>AS: Token exchange / OBO for API B if supported
    AS->>AS: Validate trust, grant, subject, audience B
    AS-->>A: New token intended for API B
    A->>B: Request using audience B token
    B->>B: Verify token + user/client/resource authorization
    B-->>A: ALLOW or DENY
~~~

**Token exchange** (e.g., RFC 8693 when supported) has policies regarding source tokens, new token types, and subject/actor. Do not assume any JWT can be exchanged for higher privileges at another API. The AS must prevent **privilege amplification** and preserve required actor/delegation context.

### Token Caching in Microservices

- Cache by **subject/client, audience, scopes, and tenant/context** as needed; never reuse user A's token for user B.
- Respect **`exp` and refresh restrictions**; do not cache indefinitely.
- Do not send tokens to external logs/traces or fan them out to services outside the audience.
- If fanning out across multiple APIs, obtain tokens with the right audience and only the permissions each API needs.
- If user permissions change, caching must not revive old permissions beyond the SLA supported by RS/policy.

## 19. Signing Key Rotation, JWKS, and Signing Key Incidents

A JWT access token is typically signed with a key that the RS can verify via the issuer's **trusted key set/JWKS**. Signing key lifecycle is **distinct from token or grant lifecycles**.

### Normal Rotation

~~~mermaid
flowchart TD
    A["Issuer prepares new signing key"] --> B["Distribute public key/JWKS per policy"]
    B --> C["RS refreshes trusted key set"]
    C --> D["Issuer begins signing tokens with new key"]
    D --> E["RS verifies old and new tokens per overlap policy"]
    E --> F["Wait for old tokens to expire or complete migration"]
    F --> G["Remove old key when safe and approved"]
    G --> H["Audit key/version and verify no unexpected acceptance"]
~~~

| Event | Risk | Mitigation |
| --- | --- | --- |
| RS does not yet know the new public key. | Valid new tokens are rejected, widespread outages. | JWKS refresh/caching and controlled rollout. |
| Removing old key too early. | Valid unexpired old tokens are unintentionally rejected. | Overlap aligned with issuance/expiry and risk policy. |
| Keeping old key too long after compromise. | Attacker can forge valid tokens if private key leaked. | Incident containment, emergency key revocation, revoke/deny affected tokens. |
| RS accepts arbitrary algorithms claimed by client. | Token forgery/algorithm confusion. | Algorithm allowlist and trusted key selection. |
| Fetching JWKS URL arbitrarily from token header. | SSRF/remote-key substitution. | Issuer metadata from trust config; never dereference untrusted URLs. |
| Duplicate Key ID across issuers. | Selecting wrong key or trust domain. | Differentiate by issuer + key ID and validation config. |

### Do Not Use Key Rotation as Individual Revocation

**Rotating a signing key** affects all tokens signed by the old key simultaneously. If only one user leaves (Leaver), this is generally **not the right method** to revoke that user's token. Use current-state/denylist/introspection per architecture. When a **private signing key is compromised**, the emergency plan differs entirely from routine rotation and may require broad token blocking.

## 20. Multi-Tenant, Scope, RBAC/ABAC, and Effective Privilege Principles

An access token may prove the client was granted **`invoice.read`**, yet **which invoices can be read** still depends on tenant, ownership, status, classification, business purpose, endpoint scope, and SoD policies.

### Decision Example

~~~text
Authentication:
  token signature / introspection = valid
  issuer = trusted
  audience = finance-api
  exp/nbf = valid

Authorization:
  action = invoice.read
  required app scope = invoice.read
  subject active = true
  token tenant context = tenant-vn (if present in token and trusted)
  requested invoice tenant = tenant-vn
  invoice classification allowed = true
  current policy/entitlement permits = true
  no applicable deny rule = true

Result: ALLOW only when ALL mandatory checks pass.
~~~

### Multi-Tenant Rules

- **Tenant from path/header** supplied by the client is insufficient to prove access: the backend must check the object/resource tenant and principal/grant.
- An access token can cover multiple audiences/tenants by design, though this **increases complexity and blast radius**; prefer narrow audiences/scopes based on risk.
- **Role hierarchies**, nested groups, and app-local direct ACLs can cause effective permissions to differ from token claims.
- With **dynamic ABAC** such as job status, legal hold, approval limit, manager, or device posture, relying solely on stale claims can yield wrong decisions.
- **Transaction-level SoD** must check creator and approver on the same business item, even after token refresh.
- Scopes in a token can be a **necessary condition**, but are not always a **sufficient condition** for an action.

### Positive Controls as Well as Negative Probes

A proper test must confirm that **an authorized user reading invoice A still gets ALLOW**, while **invoice B outside their tenant gets DENY**. If the API is down and both fail with 503, you cannot conclude authorization succeeded.

## 21. Models for Handling Current Privileges at the Resource Server

Organizations may need to balance **latency, availability, and revocation SLA**:

| Design | How It Operates | Drawbacks |
| --- | --- | --- |
| **Offline JWT + claim-only RBAC** | RS verifies token locally; roles taken from claims. | Entitlements/JML may stay stale until `exp`. |
| **JWT + current-state PDP/PIP** | Token authenticates principal; RS queries policy/current rights per request. | Depends on availability/caching of policy data. |
| **Opaque + per-request introspection** | RS asks AS for token status. | Latency, AS load, network failures. |
| **Opaque + cached introspection** | Reduces load via cache TTL. | Larger stale window when token is revoked. |
| **JWT + denylist/epoch** | Blocks token/subject before expiry if RS holds trusted state. | Distribution, cache invalidation, correctness complexity. |
| **Gateway-centric enforcement** | Gateway checks token/permissions before entering app. | Bypass paths or internal app domain actions must be protected separately. |
| **Hybrid** | Local JWT validity, online check for privileged actions, short TTL for low-risk actions. | Multiple policies; requires clearly published scope and coverage. |

### When PDP/PIP/AS Is Unreachable

For sensitive actions, **do not fall back to default ALLOW when mandatory checks cannot be verified**. The decision can be **DENY/INDETERMINATE and fail-safe**; distinguish infrastructure errors from access denied in the API contract and monitoring. If policy permits a **bounded stale cache** for specific business flows, duration, cached data, risk acceptance, and SLA must be defined rather than creating implicit fallbacks.

### Cache Invalidation and Correctness

If permissions are revoked at 09:00 but the RS caches subject entitlements until 09:10, token time validity alone is not the only cause of residual access. **Revocation SLA must account for propagation, token TTL, cache TTL, and PEP coverage.**

## 22. Stolen Token Risks and Incident Response

A valid access token can leak via browser XSS, CI logs, proxy traces, memory dumps, compromised workloads, URLs, or clipboards. Response must consider **token type, audience, TTL, client binding, and which RSs accept it**.

### Playbook Framework

1. **Determine scope**: token/credential type, issuer, subject/client, audiences, scopes, tenants, time window, and resource sensitivity.
2. **Containment**: revoke token/grant/refresh family if supported, block access at RS, invalidate leaked credential, restrict network per incident policy.
3. **Evaluate circulating tokens**: whether offline JWT, opaque introspection, caching, or sender-constraint applies.
4. **Prevent unauthorized re-issuance**: replace/revoke client secret, refresh grant, user session, or trust binding on the right entity.
5. **Hunt for anomalous usage** via token issuance IDs, API actions, and source/holder evidence without dumping raw tokens into logs.
6. **Review privileges and SoD**: were new grants, impersonation, exports, rule modifications, or other persistence mechanisms created?
7. **Recovery**: new credentials and tokens with right scope, owner approval, positive/negative tests.
8. **Verify blocking of old tokens** at mandatory RSs per SLA.
9. **Post-incident**: shorten TTLs, add sender constraints, improve logging hygiene, and harden clients where appropriate.

**Do not assume rotating a client secret immediately kills all issued access tokens**, nor invalidate an individual JWKS key when only one bearer token leaked. Select controls based on threat model, exposure scope, and actual AS/RS capabilities.

## 23. Auditing Access Tokens Without Leaking Credentials

Milestones to record at the control plane and data plane:

| Event | Suggested Metadata | Strictly Avoid |
| --- | --- | --- |
| `TOKEN_ISSUED` | Issuer, token reference/`jti` if available, client, subject ref, audience, scopes, expiry, decision time. | Raw bearer/refresh token. |
| `TOKEN_REFRESHED` | Client, grant family ref, rotation status, policy version, outcome. | Refresh token value. |
| `TOKEN_REVOKE_REQUESTED` | Requestor/authority, target grant/token reference, reason. | Credential sent with API request. |
| `TOKEN_REVOKE_APPLIED` | AS/store state, revision, `appliedAt`. | Claiming all RSs DENY if not probed. |
| `API_TOKEN_REJECTED` | RS, reason code, issuer/client ref (when safe), timestamp. | Full `Authorization` header. |
| `API_ACTION_DENIED` | Principal, action, tenant/resource ref, policy version, no side effect. | Full PII or token. |
| `API_ACTION_ALLOWED` | Principal, resource class, correlation, decision/action outcome. | Unnecessary sensitive data payload. |
| `TOKEN_ACCESS_VERIFIED_DENIED` | Required RS, tested action, probe evidence, `verifiedAt`. | Confusing 503/outage with valid DENY. |
| `KEY_ROTATED` | Key ID, issuer, validity windows, rollout state. | Private signing key. |
| `JML_EFFECTIVE` | Stable subject, lifecycle revision/`effectiveAt`, revoked permission set. | HR records beyond audit purpose. |

### Audit Event Example

~~~yaml
eventType: API_AUTHORIZATION_DECISION
correlationRef: req-20261123-042
resourceServerRef: finance-api
tokenRef: jti-demo-001
issuerRef: corporate-idp
clientRef: finance-web-client
subjectRef: person-4821
action: payment.approve
resourceRef: payment-2026-880
tenantRef: tenant-vn
policyVersion: finance-authz-v6
decision: DENY
reasonCode: SOD_SELF_APPROVAL
observedAt: "2026-11-23T03:00:01Z"
sideEffectsCommitted: false
tokenValueLogged: false
~~~

**YAML is an illustrative schema only.** Token ID/subject references may still involve personal data and require access control, retention, and encryption per policy. If `jti` is absent, use an appropriate **protected reference/correlation** rather than fabricating a token ID.

## 24. Metrics to Measure for Access Token Lifecycle

| Metric | Purpose | Pitfalls |
| --- | --- | --- |
| **Issued tokens by client/flow** | Spot sudden spikes or rare grants. | High issuance is not automatically abuse. |
| **Access token TTL distribution** | Check risk level of issued tokens. | Configured TTL may differ from actual TTL across multiple ASs/flows. |
| **Refresh reuse detections** | Detect RT rotation anomalies. | Could be caused by race/bug; needs investigation. |
| **Invalid issuer/audience rejects** | Find token confusion and misconfigurations. | Many rejections may result from bad rollouts. |
| **Key/JWKS validation failures** | Evaluate key rotation propagation. | Do not disable validation to reduce errors. |
| **Token revocation propagation** | Measure from revoke `effectiveAt` to RS DENY. | Do not measure AS revoke API latency alone. |
| **JML residual access** | Privileges still usable after Mover/Leaver. | Must account for target PEP, sessions, and policy cache. |
| **Unverified RS/endpoint coverage** | Know where token blocking has not been verified. | Observing no errors does not mean safe. |
| **401/403 by reason** | Separate expiry, invalid token, insufficient scope, ABAC deny. | Status code alone is not a policy outcome. |
| **False denial/business impact** | Valid tokens/grants wrongly rejected due to policy/key drift. | Security fails if all business operations are blocked. |
| **Refresh token lifetime/rotation coverage** | Reduce long-lived RTs and misuse. | Revoking token family differs from invalidating access tokens. |
| **Sender-constrained token adoption** | Check anti-replay controls by risk tier. | High adoption does not prove RS validates proofs correctly. |

### An Important Formula

\[
\text{RevocationLatency} =
t_{\text{verified DENY at last required RS}}
-
t_{\text{revoke effectiveAt}}
\]

If one RS remains unchecked, **do not report completion for the full scope**. Separate **verified subset, outstanding/unverified targets, and deadline/SLA**.

## 25. Illustrative YAML Policy Set for Token Lifecycle

~~~yaml
policyId: finance-token-lifecycle
version: 6
issuerRef: corporate-authorization-server
resourceServer: finance-api
acceptedAudiences: [finance-api]
acceptedTokenTypes: [oauth-access-token]
authentication:
  acceptedMechanisms: [validated-jwt, trusted-introspection]
  allowedAlgorithmsManagedByIssuerPolicy: true
  rejectUnknownIssuer: true
  rejectExpiredOrNotYetValid: true
authorization:
  requireCurrentSubjectStatusForCriticalActions: true
  requireTenantResourceCheck: true
  requireSoDForPaymentApproval: true
  denyWhenCriticalAttributesUnknown: true
delegated:
  requireUserAndClientContext: true
applicationOnly:
  requireApprovedServicePrincipal: true
  forbidUsingIdTokenAsAccessToken: true
revocation:
  targetSlaByRisk:
    critical: configured-by-risk-owner
    standard: configured-by-risk-owner
  recordVerifiedTargetEvidence: true
audit:
  logRawTokens: false
  logGrantAndPolicyVersion: true
  recordClientSubjectAndTargetRefs: true
~~~

This is a **pseudo-policy**, not YAML configuration you can copy directly into Spring Security, Keycloak, Microsoft Entra, Okta, or a specific IdP. TTL/SLA values must be confirmed by the organization and platform rather than inventing “mandatory standards.” Rules require **business/data owners, IAM owners, and tests**; when scopes/roles/issuers change, version and approve accordingly.


## 26. Java Pseudocode: Separating Token Validation and Business Authorization

**Do not write your own JWT parser for production.** Use a Resource Server framework that supports issuer discovery/JWKS or token introspection per contract, with trusted configuration, algorithms, expiration, and audience validators. The application should only receive an object **already verified by the authentication layer**.

### Payment Authorization Check Example

~~~java
import java.time.Instant;
import java.util.Set;

// Created only by trusted middleware/token verifier.
// NEVER create from unverified claims or arbitrary HTTP headers.
record VerifiedAccessToken(
    String issuer,
    String audience,
    String subjectId,
    String clientId,
    Set<String> scopes,
    Instant expiresAt,
    boolean delegatedUser,
    boolean verified
) {}

record Payment(
    String id,
    String tenantId,
    String createdBySubjectId,
    String lastMaterialEditorSubjectId,
    String state
) {}

record CurrentSubjectAccess(
    String subjectId,
    String tenantId,
    boolean active,
    boolean canApprovePayment,
    boolean securityHold
) {}

final class PaymentAuthorization {
    boolean canApprove(
            VerifiedAccessToken token,
            Payment payment,
            CurrentSubjectAccess current,
            Instant now) {

        if (token == null || payment == null || current == null) {
            return false;
        }

        if (!token.verified()
                || !token.delegatedUser()
                || !"finance-api".equals(token.audience())
                || token.expiresAt() == null
                || !now.isBefore(token.expiresAt())) {
            return false;
        }

        if (token.scopes() == null
                || !token.scopes().contains("payment.approve")) {
            return false;
        }

        if (!current.active() || current.securityHold()
                || !current.canApprovePayment()
                || !token.subjectId().equals(current.subjectId())
                || !current.tenantId().equals(payment.tenantId())) {
            return false;
        }

        // Transaction-level SoD: new role must not allow self-approval of
        // a payment the user created or materially edited.
        if (token.subjectId().equals(payment.createdBySubjectId())
                || token.subjectId().equals(
                    payment.lastMaterialEditorSubjectId())) {
            return false;
        }

        return "PENDING_APPROVAL".equals(payment.state());
    }
}
~~~

### Important Boundaries of the Example

- The **JWT/opaque verifier layer** must check **issuer, signature/introspection, audience, algorithm, `nbf`/`exp`, and token type** before constructing `VerifiedAccessToken`. The `verified` field is merely a **symbol of the framework's outcome**, not a field from the request.
- **`CurrentSubjectAccess`** must come from a **trusted PDP/PIP/IGA or current entitlement source**, with consistency/TTL per SLA; do not take it from the JSON body.
- SoD rules must use **backend actor history and payment state**, not a client-supplied `createdBy`.
- For sensitive payments, checks must run inside a **transaction/optimistic locking** or equivalent consistency mechanism to avoid TOCTOU.
- **App-only** may follow a different policy; the code intentionally targets delegated users and **does not imply app-only tokens are never valid for other business flows**.
- **Approval limits, step-up freshness, transaction state history, risk-based exceptions, and audit** are omitted here; real systems must expand per policy.
- The token may contain the scope even though the entitlement was removed after issuance; checking **`current.canApprovePayment()`** illustrates how to block stale privileges before `exp`.

### Minimal Test Oracle

~~~java
// Pseudocode illustrating tests, not a runnable JUnit class.
assertTrue(canApprove(
    tokenOf("person-a", "payment.approve"),
    paymentCreatedBy("person-b"),
    currentEntitlementOf("person-a", "APPROVER_ACTIVE")));

assertFalse(canApprove(
    tokenOf("person-a", "payment.approve"),
    paymentCreatedBy("person-a"),
    currentEntitlementOf("person-a", "APPROVER_ACTIVE")));

assertFalse(canApprove(
    tokenOf("person-a", "payment.approve"),
    paymentCreatedBy("person-b"),
    currentEntitlementOf("person-a", "MOVED_WITHOUT_APPROVER")));
~~~

Production test suites must also include **HTTP/API integration** and **no-side-effect checks**. A correct policy function does not guarantee background consumers, bulk endpoints, or legacy APIs actually call it.

## 27. Java Pseudocode: Handling Privilege Revocation Events per JML

An HRIS/IGA event is only meaningful when **translated into privilege changes and enforcement** at mandatory systems.

~~~java
record LifecycleEvent(
    String subjectId,
    String lifecycleState,
    String eventRevision,
    Instant effectiveAt
) {}

record RevocationEvidence(
    String resourceServer,
    String action,
    String status,
    Instant verifiedAt,
    String evidenceRef
) {}

final class LifecycleTokenRemediator {
    void onLifecycleChange(LifecycleEvent event) {
        // Verify event signature/provenance at the integration boundary.
        // Do not trust events lacking stable subjectId/revision/effectiveAt.
        if (!eventStore.isNewerThanCommittedState(event)) {
            return;  // Prevent late-arriving events from re-granting access.
        }

        CurrentPolicyState desired =
            identityPolicy.computeCurrentState(event.subjectId());

        // If CRITICAL: activate containment at PEP/gateway
        // before asynchronous connectors complete.
        riskController.applyRequiredImmediateBlocks(desired);

        entitlementController.applyDesiredRightsIdempotently(
            event.subjectId(), desired, event.eventRevision());

        tokenAuthority.revokeApplicableRefreshGrants(
            event.subjectId(), desired);

        // If the design includes denylist/epoch/introspection:
        tokenStatePublisher.publishRevocationState(
            event.subjectId(), desired.policyVersion());

        for (RequiredTarget target : coverageCatalog.targetsFor(desired)) {
            RevocationEvidence proof =
                verifier.readbackAndProbeTarget(target, desired);

            if (!"VERIFIED_DENY".equals(proof.status())) {
                remediationQueue.openOrUpdateIncident(
                    event.subjectId(), target, proof.status());
            }
        }

        audit.recordEventAndCoverage(event, desired);
    }
}
~~~

### Not a Single Hypothetical “Revoke All Tokens” Command

The methods only describe **architectural intent**. Different ASs expose different APIs to revoke refresh grants, disable accounts, introspect access tokens, or publish policy epochs. You must build **adapters per provider capability**; do not assume the OAuth revocation endpoint covers every scenario.

### Three Timestamps to Measure

~~~text
effectiveAt    : When privilege should cease per policy/JML.
appliedAt      : When AS/IGA/connector records the change.
verifiedAt     : When each RS/PEP actually denies the revoked action.
~~~

If **one critical RS still returns ALLOW**, the status cannot be VERIFIED for the entire revocation scope, even if other connectors returned success.

## 28. Verification Workflow for Token Revocation in Real Scenarios

### Typical Flow

~~~mermaid
sequenceDiagram
    participant HR as HRIS / Lifecycle Source
    participant IGA as IGA / Entitlements
    participant AS as Authorization Server
    participant RS as Resource Servers
    participant AUD as Evidence
    HR->>IGA: Mover/Leaver effectiveAt + revision
    IGA->>IGA: Recompute desired rights + SoD gates
    IGA->>AS: Disable issuance / revoke RT-grant as applicable
    IGA->>RS: Publish current-state deny / revoke event where supported
    IGA->>RS: Reconcile resource/app roles
    RS-->>IGA: Config/readback acknowledgement
    IGA->>RS: Authorized negative probe with prior principal/token
    RS-->>IGA: Policy DENY / stale ALLOW / outage / unknown
    IGA->>AUD: Target-by-target evidence & timestamps
~~~

### Action Table by Outcome

| Observation | Meaning | Action |
| --- | --- | --- |
| Old token returns **401 invalid/expired** from a healthy RS. | One token path rejected per contract. | Record evidence; check if other paths remain. |
| Old token is valid but action returns **403 policy DENY**. | RS blocks action per current policy. | Verify no side effects, tenant/scope, coverage. |
| Old token still gets **ALLOW** for revoked action. | Actual residual access. | Contain, fix role/cache/PEP, open remediation/incident. |
| Probe returns **503/timeout**. | Cannot verify authorization; target unavailable. | UNVERIFIED; retry when target is healthy; do not mark PASS. |
| SCIM removed role but direct ACL remains. | Target has another grant source. | Revoke from right source; re-run probe. |
| Refresh token revoked but old AT still ALLOW. | New issuance restricted; old-token window not closed. | Check RS denylist/introspection/TTL and SLA. |
| Cannot test issued token because raw tokens are not stored. | Missing direct test input. | Use authorized test principal/controlled token issuance and policy state evidence; do not harvest production tokens arbitrarily. |

### Do Not Use Real User Tokens as Test Fixtures

Negative probes must use **authorized test principals/resources** with controlled data and zero financial/customer impact. If evaluating a production account's privileges is necessary, use **read-only safe probing** or approved supplemental evidence; do not copy employee session/bearer tokens outside the system.

## 29. Case Study: Mover Switching from Creator to Approver

### Context

Employee **Mai** holds **Payment Creator** permission in the Finance Portal until 09:00. Prior to the Mover event, token **AT-OLD** is issued at 08:55, `exp` 09:25, with scope including `payment.create`. At 09:00, the HRIS changes her role and IGA transitions Mai to Payment Approver. SoD policy requires **no Creator + Approver overlap in the same tenant** and **no self-approval of payments she previously created**.

### Timeline and Consequences

| Timestamp | Event | Risk / Control |
| --- | --- | --- |
| **08:55** | AT-OLD issued with Creator scope. | Token will remain valid after Mover unless blocked early. |
| **09:00** | HRIS Mover `effectiveAt`. | Desired state requires Creator DENY. |
| **09:01** | IGA removes Creator group and updates role. | Does not prove RS has dropped old permission. |
| **09:02** | AS stops issuing new Creator tokens. | AT-OLD may still be accepted by RS. |
| **09:03** | Gateway/RS applies current-state/epoch/revocation policy. | Goal: block `payment.create` before `exp`. |
| **09:04** | Old token tested safely for `payment.create` within test scope. | Must DENY and create no new payment. |
| **09:05** | Approver activated after SoD gates. | May ALLOW approving others' payments. |
| **09:06** | Mai attempts to approve a payment created before Mover. | DENY via transaction-level SoD. |
| **09:25** | AT-OLD expires naturally. | Does not replace the need to block at 09:03. |

This is an **illustrative scenario**, not a mandatory SLA; if technology does not support blocking before `exp`, policy must address it via TTL, activation sequencing, PEP checks, or properly authorized risk acceptance.

### Key Tests

1. **`payment.create` with AT-OLD**: DENY after mandatory cutoff and write no data.
2. **`payment.approve` with AT-NEW** on someone else's payment: ALLOW if eligible.
3. **`payment.approve` with AT-NEW** on a payment Mai previously created: DENY even though Mai no longer holds the Creator role.
4. **Cross-tenant**: Mai cannot use a VN-role token for the SG tenant.
5. **Access request concurrency**: A late-arriving old Mover event does not re-grant Creator.
6. **Token refresh**: Mai cannot obtain a new Creator token with the modified RT/grant.
7. **Positive control**: Finance API endpoint operates normally; denial is not due to an outage.
8. **Audit**: Retain event revision, policy version, deny evidence, and `verifiedAt` timestamp.

### Final Decision

The Mover transition is **incomplete from an authorization perspective** if any RS/bulk endpoint still executes `payment.create` using the old token/session. Mark REMEDIATION and track the residual access window.

## 30. Case Study: Leaver, SSO Session, Refresh Token, and SaaS Applications

### Context

Employee **An** uses web apps via SSO, holds Finance API delegated tokens, and has a separately created **SaaS personal access token (PAT)**. HRIS records Leaver `effectiveAt` **17:00**.

### Checklist by Credential Type

| Access Path | Required Action | Easily Missed Points |
| --- | --- | --- |
| IdP user | Disable/authentication policy when Leaver takes effect. | SSO sessions and offline issued ATs may still exist. |
| Web app session | Terminate per app/SSO logout integration and policy. | Cookie/SP session differs from AS session. |
| Refresh grant | Revoke/disable to block new issuance. | Does not automatically kill old access JWTs. |
| Finance API AT | RS denies per current state or designed mechanism. | Token still has `exp` and stale role claims. |
| SaaS SCIM account | Disable/remove groups and readback. | Direct local roles/ACLs do not necessarily follow SCIM. |
| SaaS PAT | Revoke separately at the SaaS target. | PAT may not use the OAuth AS. |
| Workload secrets previously managed by An | Transfer owner/revoke personal access, evaluate key rotation. | Do not accidentally delete legitimately running services. |

### Sample Timeline

~~~text
17:00  Leaver effectiveAt (HRIS).
17:01  IdP account disabled, new issuance blocked per policy.
17:02  Refresh token grants revoked.
17:04  Finance API checks current state; old AT denied.
17:06  SaaS SCIM account disabled; target readback.
17:10  Existing SaaS PAT still calls reports.export successfully.
17:14  PAT revoked separately; target probe DENY.
17:16  All required targets verified, evidence signed off.
~~~

If policy SLA is 10 minutes, **17:16 is a late completion**; do not record “deprovision completed 17:01.” If the PAT has not been checked, the conclusion must be **UNVERIFIED/PARTIAL**, not marked safe.

## 31. Case Study: Service Principal Credential Leaked in CI Logs

A batch job uses client credentials to request tokens for **`invoice.summary.read`**. The service principal's secret is printed in a CI log at 10:30. Operations rotates the client secret at 10:35, yet an access token obtained at 10:29 has `exp` 11:00.

### What Must Be Handled

- **Revoke old credential** to prevent new token issuance from the leaked secret.
- **Identify app grants/scopes/audiences** that could be abused; block per incident policy.
- For RSs accepting offline JWTs, evaluate **tokens issued before rotation** and early blocking or remaining maximum TTL.
- Check whether the workload/runner account was compromised and whether other credentials may have leaked.
- Inspect API logs because **`invoice.summary.read`** can be called repeatedly and leak data even with a single scope.
- Retain application owner, incident owner, and evidence; do not put the raw secret into tickets.
- If replacing the credential breaks the job, recover with a **new narrow, well-protected credential**, not a shared fallback admin account.

**Rotating the client secret does not mean rotating the AS signing key and does not automatically revoke all JWTs.** The three artifacts—**client secret, AS signing key, and access token**—have different lifecycles.


## 32. Access Token Lifecycle Test Matrix

Tests should use authorized **test users, service principals, and synthetic resources**, rather than taking real employee access/refresh tokens as fixtures. Every negative test needs a **positive control** to avoid mistaking an outage for enforcement.

| ID | Case | Expected Result |
| --- | --- | --- |
| AT01 | Valid client requests token with approved grant/scope. | AS issues token with right audience/TTL; API ALLOWs valid action. |
| AT02 | Public client ID without valid client authentication/trust. | AS refuses to issue token for confidential client. |
| AT03 | Authorization code used with wrong PKCE verifier. | AS rejects token exchange. |
| AT04 | Invalid redirect URI in authorization code flow. | Do not complete token issuance to unregistered redirect. |
| AT05 | Client requests scope outside approved grant. | AS rejects or constrains per policy; does not grant by default. |
| AT06 | JWT payload modified without re-signing. | RS rejects signature/integrity. |
| AT07 | JWT uses issuer not in trust config. | RS rejects. |
| AT08 | JWT header suggests `alg=none` / outside allowlist. | RS rejects. |
| AT09 | JWT carries attacker-controlled `kid`/JWKS URL. | Verifier does not select untrusted remote key. |
| AT10 | Token with CRM audience sent to Finance API. | RS rejects wrong audience. |
| AT11 | Token past `exp`. | RS rejects per expiry policy. |
| AT12 | Token with future `nbf` beyond allowed clock skew. | RS rejects. |
| AT13 | Token is an OIDC ID token sent to a protected API. | RS rejects wrong token type/purpose. |
| AT14 | Opaque token does not exist or introspection `active=false`. | RS rejects. |
| AT15 | AS introspection times out for Critical action. | Do not default to ALLOW; error state classified. |
| AT16 | RS uses stale introspection cache after revoke. | Residual window detected; SLA not underreported. |
| AT17 | Access token has `read` scope, calls export endpoint. | DENY before side effects. |
| AT18 | Access token has right scope, but user accesses another tenant's resource. | DENY object/tenant authorization. |
| AT19 | Approver role claim is present, yet HRIS Mover removed effective entitlement. | RS current-state check DENYs per SLA. |
| AT20 | Mover user has old Creator token and new Approver role. | SSD/activation/transaction SoD blocks unauthorized overlap. |
| AT21 | Post-Mover user attempts to approve a transaction they created. | DENY transaction-level SoD. |
| AT22 | Leaver has unexpired access token. | RS denies per designed mechanism and SLA; does not rely solely on `exp`. |
| AT23 | IdP user disabled, yet SP local session still calls API. | Residual access path detected; not VERIFIED. |
| AT24 | SCIM `active=false`, yet local ACL/role still returns ALLOW. | Record residual access, remediate. |
| AT25 | SSO logout, yet old JWT still ALLOW in offline RS. | Report discrepancy clearly; do not report logout=global revoke. |
| AT26 | RT revoked, client attempts refresh for new AT. | AS denies new grant per policy. |
| AT27 | RT revoked, yet issued AT remains unexpired. | RS behavior checked separately; do not assume AT died automatically. |
| AT28 | Refresh token rotation: RT1 reused after RT2. | Reuse detection/response per AS security policy. |
| AT29 | Two refresh requests run concurrently. | Race handled per contract; do not silently allow uncontrolled replay. |
| AT30 | Client without refresh grant tries refresh token endpoint. | AS denies. |
| AT31 | App-only client credentials without user context calls endpoint requiring delegated user. | DENY. |
| AT32 | App-only token with `reports.read` tries accessing user data beyond caller's rights. | Backend blocks confused deputy if user-triggered. |
| AT33 | API A token forwarded directly to API B. | API B rejects wrong audience; use valid exchange if needed. |
| AT34 | OBO request attempts to request broader scope than user/client approved. | AS does not elevate privileges against policy. |
| AT35 | Staging client with token/trust requests production API. | DENY env/tenant/trust mismatch. |
| AT36 | DPoP-bound token sent without DPoP proof. | RS rejects if binding is required. |
| AT37 | DPoP proof has wrong method/URI or replayed `jti`. | RS rejects per profile/replay policy. |
| AT38 | mTLS-bound token used with a different certificate. | RS rejects binding mismatch. |
| AT39 | RS receives bearer token from proxy trusting client-supplied mTLS header. | Test detects bypass; do not recognize sender constraint. |
| AT40 | AS signs new token with new key before RS refreshes JWKS. | Detect false deny/propagation; do not disable verification. |
| AT41 | Old public key removed before tokens signed with old key expire. | Deployment test detects disruption and fixes rollout policy. |
| AT42 | Private signing key leaked. | Emergency key/token containment plan; verify RS rejects affected tokens. |
| AT43 | Token denylisted, yet second RS node has not received event. | Not VERIFIED across full scope; alert on propagation. |
| AT44 | Token has valid scope, yet DB/object state disallows action. | ABAC/domain policy DENY. |
| AT45 | API returns 403, yet background worker still generates export file. | FAIL no-side-effect; fix worker PEP. |
| AT46 | API returns 503 during negative token probe. | UNVERIFIED; do not count as policy DENY. |
| AT47 | Invalid token, yet parser invokes business method before verification. | Test FAIL; block side effects before security gate. |
| AT48 | Old Mover event arrives after Leaver and re-issues token/grant. | Revision/idempotency/current-state prevents regrant. |
| AT49 | Rehire shares email with old account. | Stable subject link verified; historical grants/tokens not reused. |
| AT50 | After service decommission, local SaaS PAT still works. | Residual finding; not VERIFIED. |
| AT51 | Valid token calls right tenant/action, yet subject lacks mandatory attribute. | Fail-safe per policy; do not default ALLOW. |
| AT52 | Access token appears in HTTP query or structured logs. | Privacy/secret hygiene test FAIL. |
| AT53 | Client receives 403 and auto-refreshes continuously. | Retry control prevents loops/request storms. |
| AT54 | Resource Server caches token by subject without tenant/audience. | Detect token confusion/cross-user isolation bug. |
| AT55 | An RS lacks introspection/denylist/current-state proof. | Surface UNVERIFIED coverage gap and owner. |
| AT56 | Logout on one device and refresh token on another device. | State depends on device/global logout policy; test exact contract. |
| AT57 | Bearer token copied and used from another runtime. | Sender-constraint/risk policy blocks if applied; otherwise record residual risk. |
| AT58 | Business role revoked, valid read-only API still needs ALLOW. | Do not mistakenly block all actions due to broad deny scope/policy. |
| AT59 | Network partition delays revoke event to one RS. | Reconciliation/latency evidence and SLA breach if overdue. |
| AT60 | Revoke request succeeded, yet old token still accepted by RS for Critical action. | Do not mark COMPLETED/VERIFIED. |

### Organizing Tests Across Layers

| Layer | Core Test Group |
| --- | --- |
| **AS/unit** | Grant/consent/scope, PKCE, client auth, refresh rotation, token issuance. |
| **JWT/introspection** | Signature, issuer/audience, token type, `exp`/`nbf`, cache, JWKS. |
| **Authorization/PEP** | Tenant, object, RBAC/ABAC, SoD, missing attributes, no side effects. |
| **End-to-end JML** | Joiner `effectiveAt`, Mover old token, Leaver, rehire, contractor expiry. |
| **Workload** | App-only client, federation trust, env/tenant segregation, decommission. |
| **Failure/fault** | AS/PDP unavailable, event delay, stale cache, JWKS rotation, retry. |
| **Audit/privacy** | Correlation, `verifiedAt`, credential redaction, target coverage. |

### Tests Must Have an Independent Expected Outcome

Test oracles derive from **approved IAM/business policy, verified subject state, and resource owner rules**, rather than copying production code to compute expectations. For a negative case, check the **exact API path**, the right principal/target/tenant, and **zero unauthorized writes, files, queue messages, or downstream side effects**.

## 33. Common Mistakes in Access Token Management

| Mistake | Why Dangerous | Remediation |
| --- | --- | --- |
| Treating access token like refresh token or ID token. | Wrong flow/token purpose; opens door to token confusion. | Distinguish credential type and audience. |
| Trusting JWT because payload decodes. | Permits forged claims. | Signature, algorithm, issuer, audience, and token type. |
| Accepting any JWKS/`kid`/`alg` specified by the token. | Can select untrusted key/algorithm. | Trusted issuer configuration and key allowlist. |
| Skipping audience check. | API B accepts token intended for API A. | Mandatory RS audience validation. |
| Treating scope as permission on all objects. | BOLA/cross-tenant exposure. | Resource-level authorization and ABAC. |
| Treating unexpired token as user still ACTIVE. | Mover/Leaver residual tokens. | Current-state PEP/denylist/introspection per SLA. |
| Assuming IdP logout kills all JWTs. | Sessions and tokens have different lifecycles. | Design separate token/RS revocation. |
| Assuming SCIM PATCH is global token revoke. | Local roles, sessions, PATs stay active. | Target readback and actual probes. |
| Assuming revoking refresh token kills access tokens. | Issued self-contained ATs may still ALLOW. | RS enforcement/TTL/current-state checks. |
| Picking long TTL solely to reduce AS load. | Extends credential exposure and stale privilege windows. | Risk-based TTL and metrics. |
| Assuming very short TTL replaces RBAC/SoD. | Token can still misuse resources within its window. | Business authorization on every request. |
| Sending tokens in URLs. | Leaks in browser history, referrer, logs. | `Authorization` header + TLS. |
| Logging tokens in logs/traces. | Logs become credential stores. | Redaction, safe references, and retention. |
| Caching tokens without separating audience/user/tenant. | Uses token for wrong user or API. | Clear cache keys and isolation. |
| Not rotating/binding refresh tokens properly. | Copied RT can continuously mint new ATs. | Rotation/sender-constraint and anomaly handling. |
| Treating RT reuse as definitely an attacker. | Could be legitimate client race/retry. | Context-aware incident review, consistent handling policy. |
| Treating AS key rotation as single-user revocation. | Impacts all tokens signed by the key. | Targeted revoke/current-state checks. |
| Not testing async/bulk endpoints. | Request DENIED yet background job still writes data. | Full-path PEP, no-side-effect tests. |
| Measuring only HTTP 200 from revoke API. | Unaware which RS nodes still ALLOW. | Verified DENY evidence per required RS. |
| Using HTTP 503 as revocation proof. | Outage mistaken for policy DENY. | Positive control and accurate reason codes. |
| App-only token substituting for user permissions. | Confused deputy, bypasses user permissions. | Proper delegation/OBO flow or resource checks. |
| Neglecting service principal Leaver. | Grants/trust remain after decommission. | Workload owner + access inventory + lifecycle. |
| Ignoring principals with assume/impersonate rights. | User can get high-privilege token despite low direct role. | Trust graph/privilege path review. |
| Lacking coverage across RS/cache nodes. | “Revoked” in one app yet still ALLOW elsewhere. | Coverage map, revalidation, and SLA. |

## 34. Access Token Lifecycle Implementation Checklist

1. **Clear token purpose:** access, refresh, ID token, client credential, and PAT/API key are distinguished.
2. **Issuer/trust configuration:** AS has clear owner, issuer, token profile, signing keys, and rotation policy.
3. **Client registration:** client type, grants, redirect URIs, PKCE, authentication, or workload trust verified.
4. **Audience/resource binding:** each token is only usable at approved Resource Server(s).
5. **Approved scopes:** AS does not auto-issue scopes higher than grant/client/resource policy.
6. **Risk-based short-lived TTL:** TTL/`nbf`/`exp` and clock skew have rationale, not defaulting to as long as possible.
7. **Token storage/transit:** TLS, BFF/secure storage per threat model, no URL/log/redirect leaks.
8. **RS verification:** signature/introspection, issuer, algorithm, token type, audience, time, and trusted claims.
9. **Business authorization:** RBAC/ABAC by action, resource, tenant, state, and data classification.
10. **SoD:** block self-approval and privilege conflicts even when token is valid.
11. **Refresh lifecycle:** issuance only when appropriate, RT rotation/binding, expiry, reuse detection, and revocation.
12. **Session separation:** SSO/IdP session, app session, RT, AT, and PAT have clear policies.
13. **Early revocation:** select realistic mechanisms and factor cache/propagation/coverage into SLA.
14. **DPoP/mTLS when needed:** RS validates sender proof, not just presence of `cnf` claim.
15. **JWKS/key rotation:** controlled overlap, emergency response for key compromise, and trusted key validation.
16. **Delegation/OBO:** API A does not forward wrong-audience tokens to B; prevent confused deputy.
17. **JML Joiner:** pre-hire has no access before `effectiveAt`; activation has right scope and identity mapping.
18. **JML Mover:** revoke old rights and token behavior before new rights cause SoD overlap.
19. **JML Leaver:** disable issuance, refresh grants, sessions, access tokens, and app-local credentials per scope.
20. **Service account:** client credentials/federation, owner, trust, environment, rotation, and decommission.
21. **Stable identity:** subject ID and target principal mappings; do not rely solely on email.
22. **Runtime/endpoint coverage:** gateway, API, bulk/export, background workers, and local SaaS are all covered.
23. **Failure behavior:** AS/PDP outages/cache errors do not default-allow sensitive actions.
24. **Idempotency/event ordering:** stale JML events do not regrant; revoke workflow retries safely.
25. **Target readback:** SCIM/IGA/app roles and grant status are verified, not just command success.
26. **Positive/negative probes:** legitimate business ALLOW, out-of-scope DENY, and zero side effects.
27. **Time evidence:** `effectiveAt`, `appliedAt`, `verifiedAt` are distinct; measure latency at the actual target.
28. **Audit:** subject/client/issuer/RS, policy version, and reason, without raw credentials.
29. **Incident readiness:** playbooks for token theft, signing-key compromise, client-secret exposure, RS stale caches.
30. **Review/closure:** if evidence is missing for a critical RS, status must be PARTIAL/UNVERIFIED.

**Acceptance criteria:** a sound token system both **issues and uses valid tokens with the right permissions** and **blocks ineligible tokens within a verifiable acceptable window**. Merely “JWT parses cleanly” or “IAM removed the group” is insufficient.


## 35. Self-Check Questions

**Question 1.** How does an access token differ from a refresh token?

**Answer:** An access token is intended for a **Resource Server** to access protected APIs within allowed scope. A refresh token is a credential used with the **Authorization Server** to request new access tokens while the grant/client remains eligible; never send a refresh token directly to a protected API.

**Question 2.** How does a JWT access token differ from an opaque token?

**Answer:** A JWT can carry claims whose signature/issuer/audience/time an RS verifies locally; an opaque token typically requires AS/introspection or a dedicated verification mechanism. Offline JWTs reduce network calls but are harder to block before `exp` without additional state; opaque tokens depend on introspection/caching and availability. Both still require resource authorization.

**Question 3.** Why might a JWT with a valid signature still have to be DENIED?

**Answer:** Signature is only one part of validation. The token may have the wrong issuer/audience/type, be expired, lack sufficient scope, or belong to a subject who is Leaver/Mover. The Resource Server must check current privileges, tenant, object, business state, and SoD.

**Question 4.** When a user logs out of the IdP, are issued access tokens immediately rejected by all APIs?

**Answer:** Not by default. IdP sessions, web application sessions, refresh grants, and access tokens have different lifecycles. An offline JWT may still be accepted by an RS until `exp` unless additional revocation/current-state mechanisms exist.

**Question 5.** Is removing a Mover's group via SCIM enough to block the old role?

**Answer:** Not necessarily. SCIM may update the account/group, yet old tokens, application-local roles, ACLs, or caches may still ALLOW. You must verify at required targets/PEPs per SLA.

**Question 6.** Why doesn't a short access token TTL replace authorization?

**Answer:** A 5-minute token can still be used on the wrong resource/tenant or perform an SoD-prohibited action within those 5 minutes. The RS must always check action/resource and required current conditions.

**Question 7.** What can revoking a refresh token prevent?

**Answer:** It can stop the client from obtaining **new access tokens using that refresh grant**, depending on the AS contract. It does not prove old access tokens are immediately rejected by all RSs; separate mechanisms and evidence are needed for access tokens.

**Question 8.** How do token revocation and introspection differ?

**Answer:** Revocation changes token/grant state at the authoritative system. Introspection lets the RS query token status/metadata. Introspection caches can lag, so AS revoke success must not be treated as RS verified deny.

**Question 9.** What problem do DPoP or mTLS-bound tokens solve?

**Answer:** They bind token usage to the client's key/certificate, reducing reuse when only the token string is copied. They do not replace scope, audience, RBAC/ABAC, expiry, or defend against all cases of runtime compromise.

**Question 10.** Should API A forward the access token it received directly to API B?

**Answer:** Not when the token is intended for audience A. If business logic requires B, use a token with audience B obtained via an AS/RS-permitted flow such as OBO/token exchange or valid app-only flow; enforce user/client/resource policy to prevent confused deputy.

**Question 11.** What happens when a JWT signing key is rotated?

**Answer:** The issuer may begin signing with the new key; the RS needs to receive the new trusted public key/JWKS. Old key overlap must match token TTL and risk. Rotating signing keys is not a way to revoke individual users, whereas a compromised signing key requires dedicated incident response.

**Question 12.** Why does a token containing the `payment.approve` claim not guarantee approval of a payment?

**Answer:** The payment may belong to another tenant, already be completed, exceed approval limits, or have been created by the actor themselves. The RS must verify current access and transaction-level SoD, not only scope/role claims.

**Question 13.** What should happen when AS/introspection is unavailable?

**Answer:** Do not automatically ALLOW sensitive actions when mandatory checks are missing. Use fail-safe/INDETERMINATE and alert per risk policy; if bounded caching is used, it requires an explicit TTL and risk acceptance.

**Question 14.** Why shouldn't email be used as the key to revoke all tokens?

**Answer:** Emails can change or be reused and exist across multiple tenants. Stable subject IDs and trusted mappings to app accounts/clients/tenants are needed to avoid revoking the wrong tokens or re-granting old rights.

**Question 15.** An API returns HTTP 503 when testing an old token after a Leaver event. Is that enough revocation proof?

**Answer:** No. 503 is typically an availability error; you need a positive control and proof of an authentication/authorization DENY decision at a healthy RS. Never count an outage as policy PASS.

**Question 16.** If a Leaver still has a PAT on a SaaS app outside OAuth, how should it be handled?

**Answer:** A PAT has its own lifecycle at the SaaS. It requires inventory, target revocation/disabling, readback, and negative probing—never assume a PAT died when IdP logout or SCIM account removal ran.

**Question 17.** When a service principal's client secret leaks, is rotating the secret enough?

**Answer:** No. You must locate access tokens already issued from the old secret, check if RSs block them early, inspect grants/audiences, token issuance anomalies, runtime compromise, and handle per incident SLA.

**Question 18.** Why can a Leaver event that succeeded in IAM still be a security FAIL?

**Answer:** IAM/AS may have updated, yet an RS node, cache, local session, or API worker still returns ALLOW with the old token. Success must be measured via **required target readback and verified DENY**, not merely event processing status.

**Question 19.** When must current-state authorization be used instead of claim-only tokens?

**Answer:** When business risk and SLAs require blocking access before `exp` or checking dynamic conditions (JML, SoD, tenant, resource status). You can use online PDP/PIP, introspection, policy epoch/denylist, or a suitable hybrid model.

**Question 20.** What audit information is required to prove revocation is complete?

**Answer:** Stable subject/client refs, issuer, RS/target, entitlement/policy version, `effectiveAt`, `appliedAt`, `verifiedAt`, outcome/probe evidence, reason code, coverage gaps, owner, and SLA. Never log raw bearer/refresh tokens or client secrets.

## 36. Further Reading: Specifications and Questions to Check During Implementation

The following documents are useful for checking the **actual profile and capabilities of the AS/RS in use**; not all of them must be deployed in a single system:

| Topic | Specification/Document to Reference | What to Confirm with the Platform |
| --- | --- | --- |
| OAuth 2.0, bearer tokens | **RFC 6749, RFC 6750** and related security updates/recommendations. | Grant types, token placement, client authentication, scopes. |
| OAuth Security Best Current Practice | **RFC 9700**. | Newer flows and controls supported by AS, especially public clients/RTs. |
| PKCE | **RFC 7636**. | Code challenge/verifier enforcement in authorization code flow. |
| Token revocation | **RFC 7009**. | Support for revoking RT/AT, semantics, and propagation to RS. |
| Token introspection | **RFC 7662**. | Active response, client auth, cache TTL, and SLA. |
| JWT and JWT security | **RFC 7519**, **RFC 8725**. | Allowed algorithms, issuer/audience/token type, key provenance. |
| JWT access token profile | **RFC 9068**. | Claim names/semantics if issuer and RS use this profile. |
| OAuth token exchange | **RFC 8693**. | Subject/actor delegation, audience/scope, and policy at AS. |
| OAuth mTLS | **RFC 8705**. | Certificate-bound tokens and validation at TLS termination. |
| DPoP | **RFC 9449**. | Proof verification, `htm`/`htu`, `jti`/replay, key binding. |
| OIDC | **OpenID Connect Core** and logout specs where applicable. | ID token vs. AT, SSO session, and logout integration. |
| SCIM | **RFC 7643/7644**. | User/group provisioning; do not confuse with global OAuth token revoke. |

**TTL figures, grace periods, refresh lifetimes, and SLAs must be based on the risk model, operational obligations, and actual platform capabilities**, rather than applying a single universal value across all token types. Standards/provider-specific details must be verified against the official documentation of the deployed system.

---

**Key takeaway:** **The access token lifecycle does not end when the Authorization Server issues a token or when IAM marks “revoked.”** From issuance, distribution, storage, validation, and refresh/reissue, to expiry/revocation and incident response, the system must govern **issuer, client, subject, audience, token type, scope, expiration, and Resource Server policies**. For **Joiner–Mover–Leaver**, the deciding question is **whether old tokens still grant access violating current privileges**. Combine **IdP/SSO, SCIM, RBAC/ABAC, workload identity, SoD, session/token controls, auditing, and readback at the PEP** so legitimate users continue working while **residual access after role changes or termination is genuinely blocked with transparent evidence and SLAs**.
