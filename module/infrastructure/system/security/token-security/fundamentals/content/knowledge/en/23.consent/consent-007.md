# Consent Revocation

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, learners study the trust model and lifecycle of secure tokens: JWT vs. opaque tokens, access tokens vs. refresh tokens; authentication, authorization, and OAuth 2.0/OIDC; issuing, validating `iss`/`aud`/`scope`, storage, transport, revocation, and preventing stolen or replayed tokens. In the **Consent** chapter, the lesson **"Consent revocation"** focuses on the question: **What must happen when a Resource Owner withdraws previously granted approval from an OAuth client?**

After this lesson, you will be able to:

- Distinguish **consent**, **authorization grant**, **token**, and **login/session**; explain why revoking one does not automatically revoke all the others.
- Design **consent revocation** operations scoped to the exact user, client, scope, resource, and grant; identify consequences for access tokens, refresh tokens, and API access.
- Understand the role of **OAuth 2.0 Token Revocation (RFC 7009)**: revocation endpoint, client authentication usage, `200 OK` responses hiding token existence, and endpoint limitations.
- Analyze differences between **offline-verified JWT access tokens** and **introspection-backed opaque access tokens**, including revocation propagation lag and fail-closed requirements at Resource Servers.
- Handle refresh token rotation/families, concurrent refreshes, grant versioning, and races between revocation and token issuance.
- Contrast consent revocation with **RP/OP logout**, token expiry, account locks, scope/permission changes, and user consent denial.
- Build connected-app management UIs, safe audits, status disclosures, and tests covering failure paths.
- Apply diagrams, HTTP examples, and Java pseudocode to enforce a policy of **issuing no new tokens once an authorization grant is withdrawn**.

> **Core Principle:** **Revoking consent must terminate the authorization basis for the client to keep accessing resources under that grant.** Invalidating refresh tokens, unexpired access tokens, sessions, and caches must be designed **explicitly**. Never assume a "Disconnect" button protects users simply because the UI deleted a row from a database.

## 1. Consent Is an Authorization Decision, Not a Token

In OAuth 2.0, the four core roles are:

| Role | Responsibility |
| --- | --- |
| **Resource Owner (RO)** | Subject authorized to allow or deny a client accessing protected resources under policy. |
| **Client** | Application requesting access permissions and using issued tokens to call APIs. |
| **Authorization Server (AS)** | Evaluates/authenticates authorization requests, persists grants per system model, and issues tokens. |
| **Resource Server (RS)** | API validating access tokens and enforcing permissions on specific resources. |

An example:

```text
Resource Owner:       user-42
Client:               expense-dashboard
Authorization Server: https://identity.example.com
Resource Server:      Orders API (aud = api://orders)
Approved scopes:      orders:read, orders:summary:read
Grant reference:      grant-7c42
Refresh token:        RT0 -> RT1 -> RT2 (family belonging to grant)
Access token:         AT_a (exp in 15 minutes)
```

The user approved `expense-dashboard` to read Orders data within a defined scope. Later they wish to **revoke consent**, meaning they no longer allow the application to operate under that grant. This differs from changing a password, closing a browser tab, or deleting an access token from client memory.

### Distinguishing Related Concepts

| Concept | Question Answered | Who Primarily Controls It? |
| --- | --- | --- |
| **Authentication** | Who is the user, authenticated strongly/recently enough? | AS/IdP; OIDC OP if using OIDC. |
| **Consent** | Does the user agree to grant this **client** access within a specific scope? | RO and AS/organizational governance policy. |
| **Authorization grant** | On what authorization basis may the client request tokens? | AS; bound to subject, client, scope/resource, policy, and status. |
| **Access token (AT)** | Which credential does the client hold to call a Resource Server? | Issued by AS; verified by RS. |
| **Refresh token (RT)** | Can the client request new access tokens under the grant? | AS token endpoint, token/grant policy. |
| **RP/OP session** | Does the user still hold an active login session at the app/Identity Provider? | RP and OP manage separate sessions per policy. |
| **Resource authorization** | Does the user/client have rights on this specific order/tenant/object? | Resource Server and business authorization policy. |

**Not every client/grant relies on interactive user consent.** For instance, Client Credentials for machine-to-machine workloads rely on service identities/rights and AS policy; there is no delegated user consent step. Never display a "Revoke user permission" button for a service grant if the system actually requires an admin to alter service permissions.

## 2. What Is Consent Revocation?

**Consent revocation** is the act of a Resource Owner or policy-authorized principal **withdrawing previously granted permission** from a client. In an OAuth implementation, this typically leads to **invalidating the corresponding authorization grant**, handling already-issued tokens, and rejecting future token requests tied to that grant.

### Guarantees Needed After Revoking Consent

1. **The AS stops issuing tokens under the withdrawn grant**, even if the client still holds a refresh token, authorization code, or session referencing the old grant.
2. **Refresh tokens belonging to the grant are invalidated** per policy; rotation must not let clients "bypass" revocation.
3. **Existing access tokens are handled to match security requirements**: near-instant API invalidation may require introspection, denylists, or policy versions; if accepting short TTLs, disclose the window openly.
4. **The client can no longer call APIs on the user's behalf** under that grant. If the user re-grants access later, it must be a **fresh authorization/consent decision**, never silently reviving the old grant.
5. **Audits retain proof of the action** without exposing raw tokens, unnecessary personal data, or unauthorized access history.
6. **The UI reports completion truthfulness.** If the system only blocks refreshes while a JWT access token stays usable for 10 minutes, do not claim "all access ended immediately" unless the RS genuinely enforces immediate checks.

### Before and After Example

```text
Before:
  grant.status = ACTIVE
  RT2 = ACTIVE
  AT_a = VALID for Orders API until exp

User revokes consent:
  grant.status = REVOKED
  RT family = REVOKED
  AS stops issuing new ATs on old grant
  RS applies revocation policy to unexpired AT_a

After:
  refresh(RT2) -> denied
  old grant reuse -> denied
  request with AT_a -> denied immediately if RS has revocation-aware checks;
                       or expires at exp if verifying JWTs offline only.
```

**Revoking consent does not delete data the application already downloaded.** This is an important practical limit: tokens control **future access**, never erasing file copies, cached records, or backups the client obtained legally or illegally prior to revocation.

## 3. Revocation Scope: Client, Grant, Scope, and Resource

A user may hold multiple clients, multiple authorization grants, and multiple resources. Design must avoid two opposite mistakes: **revoking too little** so the app keeps unwanted rights, or **revoking too broadly** and breaking unrelated apps the user never chose to disconnect.

| Operation Level | User/Admin Intent | Considerations |
| --- | --- | --- |
| **Revoke a specific grant** | Disconnect one authorization link between a client and subject. | Grant ID, client, issuer, subject, resources/scopes, token family, linked sessions. |
| **Revoke permissions for one resource** | Stop client access to Orders while keeping Billing if previously separated into distinct grants. | Actual AS granularity; multi-audience tokens may require revoking the whole grant and re-issuing the rest. |
| **Revoke a single scope** | Remove `orders:write` while keeping `orders:read`. | Can the grant be **downgraded** and tokens re-issued, or must it revoke and re-consent? |
| **Revoke a client across all devices** | Completely disconnect a third-party app from the account. | Multiple refresh families/sessions/grants for the same client/subject. |
| **Revoke all delegated user grants** | Respond to compromise or broad security requirements. | Needs strong authorization, clear impact warnings, and cleanup across affected clients/resources. |
| **Admin policy revocation** | Remove permissions granted against org policy. | Admin authority, tenant boundaries, audits, and appropriate notifications. |

### 3.1. Should Consent Bind Only to a Scope String?

**No.** Consent records should never be keyed solely by `user_id + scope`. Two different clients can request the same `orders:read` without sharing grants or refresh tokens. A consent/grant also binds to:

- **Issuer/Authorization Server**: prevents mixing identity providers.
- **Subject/Resource Owner**: verified identity, including tenant/context where needed.
- **Client registration**: which client was authorized, not any app using the same scope.
- **Authorized scopes and resources/audiences**: granted rights/RSs per policy.
- **Grant identifier/version**, creation timestamp, `ACTIVE`/`REVOKED` status, and revision.
- **Consent decision context**: how/when/within what scope the user or admin approved, policy version, and audit retention.
- **Token binding**: refresh token families/access token references derived from the grant, if AS/RS need to revoke them.

**Never use display names or unverified emails as permission keys.** In OIDC, user identities are reliably keyed by `(iss, sub)`; clients by their AS-authenticated/verified registration ID.

### 3.2. Incremental Consent and Narrowing Scopes

A client may request `orders:read` first and `orders:write` later. When a user withdraws write rights while keeping read, the AS must know **whether the grant model supports partial withdrawal**:

```text
Grant G1: orders:read
Grant G2: orders:write          # if AS manages separate grants

Or:

Grant G: {orders:read, orders:write}
Revocation requires modifying grant G:
  - revoke G and issue a read-only grant G_new per authorization policy,
  - or update scopes + increment grant version and reissue tokens,
  depending on AS design.
```

**Never merely edit scopes in the database** while leaving old refresh tokens and scoped JWTs alive: RS/AS must recognize permission versions and handle unexpired tokens.

### 3.3. Users May Only Revoke Their Own Grants

Consent management endpoints must verify **principal and authority** before revoking. Never trust client-supplied `user_id` in query/form params or raw grant IDs without object-level authorization:

```text
Authenticated user A
POST /account/consents/grant-belongs-to-user-B/revoke
-> DENY, without leaking B's private grant.
```

Admins may hold special authority, yet must be constrained by role/tenant/policy, MFA/step-up for high risk, and proper audits. Never rely on `scope=admin` on an arbitrary access token to bypass object checks.

## 4. Consent Lifecycle and Grant States

Consent is a mutable decision over time, not a permanent flag. A state machine might look like:

```mermaid
flowchart TD
    Q["Client requests scope/resource"] --> L["AS authenticates user<br/>and applies client/policy"]
    L --> D{"Valid grant/consent<br/>for request?"}
    D -- No --> UI["Prompt consent<br/>if policy requires"]
    UI -->|User denies| DENY["DENIED / access_denied<br/>issue no token"]
    UI -->|User approves| ACTIVE["Grant ACTIVE<br/>bound to client/subject/resource"]
    D -- Yes --> ACTIVE
    ACTIVE --> TOK["Issue AT/RT per grant"]
    TOK --> ACTIVE
    ACTIVE -->|Withdraw consent / policy revoke| REVOKED["Grant REVOKED<br/>record version/time"]
    REVOKED --> RTF["Revoke refresh token family<br/>block new issuance"]
    RTF --> AT["Handle unexpired access tokens<br/>per RS revocation policy"]
    REVOKED -->|Client requests access again| NEW["New authorization request<br/>requires new approval if needed"]
    NEW --> ACTIVE2["New grant with new ID/version"]
```

This is an **illustrative state model**, not a mandatory RFC 6749 API set. The non-negotiable rule is that a **REVOKED authorization grant must never silently resurrect via refresh or stale consent reuse**.

### 4.1. Consent Denial ≠ Consent Revocation

- **Consent denial**: user rejects an authorization request **before the corresponding grant is issued**; OP/AS can return `access_denied` if redirect URI is valid.
- **Consent revocation**: user withdraws an **existing grant**; AS must handle already-issued tokens.
- **Consent expiration**: grant expires per TTL/policy if configured.
- **Consent supersession/update**: user approves new scope or reduces rights; requires handling **older grant versions/tokens**.

Never show "Successfully revoked" when the user merely closed a consent dialog without changing grant/token state.

### 4.2. One Account with Multiple Sessions and Refresh Families

```text
User user-42
 ├─ Grant G1 for expense-dashboard, Orders API
 │   ├─ Refresh family F1 on laptop
 │   ├─ Refresh family F2 on mobile
 │   └─ Access tokens AT1, AT2, AT3 (sessions)
 ├─ Grant G2 for calendar-sync, Calendar API
 └─ OP/SSO session: still valid
```

If the user clicks **"Disconnect expense-dashboard"**, policy may demand revoking **G1 along with F1/F2 and associated ATs**, while **leaving G2** and the OP session untouched. If the UI says "Sign out of all devices", a different scope may apply and consequences must be stated clearly.

## 5. Consent Revocation Differs from Logout and Token Revocation

| Action | Directly Affected Part | What Is **Not Automatically Guaranteed** |
| --- | --- | --- |
| **User revokes consent/grant** | AS platform revokes authorization for the client to keep acting under the grant. | All external bearer JWT ATs become invalid immediately if RS lacks revocation checks. |
| **Client calls Token Revocation Endpoint (RFC 7009)** | AS invalidates the presented token and potentially related tokens per policy. | All of the user's consents across every client/resource are deleted. |
| **RP/app logout** | Session at the app/BFF ends; local cookies/tokens may be cleared. | OP SSO session or all app grants expire automatically. |
| **OP/SSO logout** | Login session at the Identity Provider ends per profile. | Previously issued OAuth ATs are blocked immediately at all Resource Servers. |
| **Access token `exp`** | RS rejects token after expiry if validator is sound. | Refresh token/grant is automatically revoked. |
| **Refresh token rotation** | Old RT stops working after a successful refresh. | Grant is revoked or all active access tokens immediately fail. |
| **Password change / enabling MFA** | Credentials and assurance for future logins. | Existing grants/tokens expire automatically unless linked by policy. |
| **User business role change** | Resource authorization policies and viewable/editable data. | Scope claims inside already-issued JWTs automatically update. |

**Important:** OAuth 2.0 and OpenID Connect do not define a **uniform consent revocation API across all providers**. Where users manage "Apps connected to account", disconnect behavior, grant persistence, and RS propagation are **product/AS decisions**. RFC 7009 standardizes **token revocation**, not full self-service consent management.

### 5.1. Example: "Logged Out of App" Yet Delegated Grant Remains

A user logs out of `expense-dashboard` and the browser clears its session cookie. If the AS still holds an ACTIVE grant and refresh token on another backend/device, the app can keep background syncing within granted scopes—unless logout policy also revokes grants/tokens.

If the user genuinely wants to **"Remove this app's access"**, provide a true consent/grant revocation action, not merely local logout.

### 5.2. Example: Revoking RT While Consent Remains

A client may proactively call RFC 7009 to invalidate an old refresh token on uninstall/logout. The AS might retain the consent/grant record, skipping consent prompts on the next authorization if policy allows. **This differs from the user withdrawing permission.**

When a user genuinely revokes consent, the AS must transition the grant state rather than deleting one refresh token while leaving the old grant able to mint new tokens.

## 6. RFC 7009: What Is the Token Revocation Endpoint?

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint for **clients** to ask the AS to invalidate an issued token. It is one piece of consent revocation, **not a replacement for the full grant/permission model**.

### 6.1. Sample Request

Example of a confidential backend registered for `client_secret_basic`:

```http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token>&token_type_hint=refresh_token
```

Mandatory security points:

- Use **HTTPS** and a trusted AS endpoint; never send tokens to untrusted URLs.
- **`token`** is the credential **to revoke**; `token_type_hint` is merely a **lookup hint** for the AS, not proof of token type.
- Confidential clients must perform **client authentication** per registration. For public clients, the AS applies appropriate client identification/binding rules without demanding embedded shared secrets in SPAs/mobile apps.
- **AS verifies the token belongs to the client authorized to revoke it** per protocol/policy; prevent client A from passing client B's token string to arbitrarily invalidate permissions.
- Never log raw `token`, `Authorization` headers, or form bodies in access logs, APM, tracing, or crash dumps.
- The revocation endpoint is not a place for clients to escalate scopes or obtain replacement tokens.

### 6.2. `200 OK` Response and Anti-Oracle Behavior

Under RFC 7009, successful revocation returns **HTTP 200 OK** with an empty body:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**The AS also returns 200 when the presented token is invalid or unrecognized** per RFC 7009; clients must not infer whether a token existed or was active from status 200 alone. This prevents the revocation endpoint from acting as a *token existence oracle*.

A **200 response does not prove every Resource Server worldwide has stopped accepting copies of an access token**. It confirms the AS processed the revocation request per contract; propagation delay depends on token format, RS validation, caching, and deployment.

### 6.3. When Must the AS Support RT/AT Revocation?

RFC 7009 requires ASs supporting token revocation to handle **refresh token revocation** and recommends supporting **access token revocation**. The AS may invalidate related tokens under the same grant per policy. Consequently:

- Revoking **refresh tokens** is essential to stop token renewal via that credential.
- If the AS supports access token revocation and propagation to RSs, it can invalidate unexpired ATs under the same grant.
- Revoking **one AT** does not by default revoke the consent/grant and **all RTs**, unless AS policy mandates it.
- **Never assume an entire token family, scope, or resource was revoked** solely because a single RFC 7009 request returned 200.

For example, upon user consent withdrawal, an AS may set `grant.status=REVOKED`, revoke **all refresh families** linked to the grant, and flag related ATs. This behavior must be designed and tested **at the AS/grant level**, not left to a single RFC 7009 RT call.

### 6.4. Error Responses and Limits

```json
{"error":"unsupported_token_type"}
```

`unsupported_token_type` is defined by RFC 7009 when the AS does not support revoking the presented token type. Client authentication/HTTP transport/implementation errors still must follow relevant RFCs/profiles. Never echo the original token, client secret, or details like "this token belongs to user X" in error responses.

**An important UX limitation:** while RFC 7009 handles token revocation, **it gives users no standard mechanism to list and revoke consents by client/resource**. That capability typically lives in an **Identity Account/Consent Management** UI or dedicated API guarded by user authentication/authorization.

## 7. Refresh Token Rotation, Grant Binding, and Consent Revocation

Refresh tokens prolong API access after access tokens expire. Consequently, a system claiming consent was revoked while still letting clients refresh successfully **has incomplete revocation**.

### 7.1. Refresh Token Families

Many ASs use **refresh token rotation**: each successful refresh issues a new RT and retires the previous RT.

```text
Grant G1 (ACTIVE)
  Family F1:
    RT0 (ROTATED) -> RT1 (ROTATED) -> RT2 (ACTIVE)

User revokes consent G1:
  G1 = REVOKED
  F1 = REVOKED
  RT0/RT1/RT2 = UNUSABLE FOR REFRESH
  AS issues no ATs from G1 via any RT in family F1.
```

If a grant spans multiple refresh families (multiple devices/sessions), **fully cutting off the client** usually requires revoking **all associated families**, not just the most recently seen RT.

### 7.2. Concurrent Refresh Racing Against Revocation

```mermaid
sequenceDiagram
    autonumber
    participant U as Resource Owner
    participant CM as Consent Management
    participant DB as AS Grant/Token Store
    participant C as OAuth Client
    participant AS as Token Endpoint
    U->>CM: Revoke consent for Grant G1
    par Revoke transaction
        CM->>DB: G1 ACTIVE -> REVOKED<br/>increment grant version
        DB-->>CM: Commit succeeded
    and Refresh in-flight
        C->>AS: POST /token grant_type=refresh_token
        AS->>DB: Check grant G1 and RT family
    end
    alt Refresh evaluated after revoke
        DB-->>AS: Grant REVOKED
        AS-->>C: invalid_grant
    else Refresh committed before revoke
        DB-->>AS: Token issued prior to revoke commit
        AS-->>C: New AT (possibly unexpired)
        Note over AS,DB: RS needs revocation policy<br/>for this in-flight AT
    end
    CM-->>U: Completion status per policy
```

**Never rely on UI display order to assume server-side races were resolved safely.** Define a **linearization/commit point**: once the grant commits as REVOKED, **all subsequent refreshes/new token issuances under that grant must be denied**. For issuances committed prior to the revocation commit, unexpired ATs are governed by the RS's revocation policy.

### 7.3. Grant Versioning/Generations

An effective design gives each grant a revision:

```json
{
  "grant_ref": "grant-7c42",
  "issuer": "https://identity.example.com",
  "subject_ref": "user-42",
  "client_id": "expense-dashboard",
  "resources": ["api://orders"],
  "scopes": ["orders:read"],
  "version": 4,
  "status": "REVOKED",
  "revoked_at": "2027-02-10T14:30:00Z"
}
```

Refresh tokens or server-side token families must bind to **grant ID and generation/version**. When the AS receives a refresh, it checks **grant status**, not just RT signatures. No new token may issue if the grant is revoked or versions mismatch. If the user re-consents later, a **new grant or new generation** must be created per policy, never allowing an old RT from version 3 to revive.

### 7.4. Replay Detection Differs from Consent Revocation

If the AS detects **refresh token reuse** post-rotation, it can revoke the token family to contain a stolen credential. That is an **anti-replay security action**, not necessarily the user withdrawing consent. Still, policies may link both:

- **RT reuse signal**: suspected theft; revoke family, alert user, require reauthentication.
- **User consent revoke**: authorized principal chooses to terminate permissions for the client/grant.
- **Admin revoke**: organizational policy disables client/grant within chosen bounds.

Audits and UIs should distinguish **reason** and **scope** rather than falsely reporting "user withdrew permission" when the AS actually caught a refresh replay attack.

### 7.5. Public Clients and Refresh Token Protection

Per **RFC 9700 (OAuth 2.0 Security Best Current Practice)**, when issuing refresh tokens to **public clients**, the AS must enforce replay protections such as **refresh token rotation or sender-constrained refresh tokens**. This **does not remove consent revocation requirements**. Even for a DPoP-bound RT, once the user revokes the grant, the RT must stop refreshing.

Sender-constraining stops an attacker who merely copies the RT string; it does not turn a public SPA into a confidential client and cannot stop active XSS from abusing the app's signing/request capabilities.

## 8. Unexpired Access Tokens: JWTs and Opaque Tokens Differ

This is the **single biggest source of confusion** when implementing "Revoke access": **access tokens may continue being accepted by the RS after the user revoked consent**, unless the architecture includes dynamic revocation checks.

### 8.1. Opaque Tokens with Introspection

For opaque access tokens, the RS can query the AS **RFC 7662 Token Introspection Endpoint**:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Once the grant is revoked, the AS can return:

```json
{
  "active": false
}
```

The RS must additionally check **audience, scope, client/subject, and API business policies** whenever introspection returns `active=true`. The AS should consider a token active only if it remains valid under policy; `active=true` does not mean the principal can read every order.

**Beware of caching:** if the RS caches `active=true` for 5 minutes, a revocation may **remain invisible to the RS until the cache expires**, unless invalidation/events or stricter policies apply.

### 8.2. Offline-Verified JWT Access Tokens

An illustrative JWT access token payload:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "expense-dashboard",
  "scope": "orders:read",
  "grant_ref": "grant-7c42",
  "grant_version": 3,
  "iat": 1800000000,
  "exp": 1800000900
}
```

Claims `grant_ref` and `grant_version` are **system-specific illustrative extensions**, not mandatory JWT/OAuth claims. An RS checking only **signature + `iss` + `aud` + `exp`** has no way of knowing the user revoked the grant without **supplementary revocation connectivity/state**. Thus the JWT remains usable until `exp` even after the AS blocks refreshes.

### 8.3. Strategies for Invalidating Issued ATs

| Strategy | How It Works | Trade-offs |
| --- | --- | --- |
| **Short-lived ATs** | JWT expires after a small window. | Simple; **does not immediately block** live tokens, risk window equals remaining TTL. |
| **AT introspection/revocation-aware check** | RS consults AS/authorization service state. | Near real-time without long caches; adds latency/infrastructure dependency. |
| **`jti`/token-reference denylist** | RS checks revoked token IDs. | Needs state distribution/queries across every API; manage denylist TTL/size. |
| **Grant ID/version check** | RS checks grant is ACTIVE and version current before accepting token. | Effective when tokens carry trusted metadata; requires version/cache sync and authz policy. |
| **Revocation event + RS cache invalidation** | AS publishes events so RS updates grant/cache state. | Subject to latency and dropped events; requires idempotency, retries, reconciliation. |
| **Mass signing-key rotation** | RS stops trusting JWTs signed by retired key. | **Far too coarse**: impacts unrelated tokens/clients; never use for single-consent revocation. |

High-risk systems can combine **short TTLs + grant revocation checks + event invalidation** to shrink exposure windows. Lower-risk APIs may accept short AT lifetimes disclosed transparently. **Never call the latter "instant revocation".**

### 8.4. Limits of Revocation Events

```text
T0: User revokes grant, AS commits REVOKED
T1: AS publishes GrantRevoked event
T2: RS A receives event -> denies old AT
T3: RS B is offline or queue lags -> not yet updated
T4: RS B reconnects -> replays/reconciles event -> denies AT
```

While RS B trusts its cached ACTIVE state during the lag, that window is a **stale authorization window**. The architecture must specify **consistency semantics**:

- **Strict**: every request (or every sensitive request) verifies current grant status at a trusted source, failing closed if unreachable.
- **Bounded staleness**: short cache TTLs paired with invalidation events; accept/measure a bounded risk window.
- **Offline JWT**: accept JWTs until expiry; understand security impact and never advertise instant revocation.

**Never let an older ACTIVE cache entry overwrite a newer REVOKED version.** Events can arrive late or out of order, requiring sequence/version numbers and idempotent processing.

### 8.5. Do Sender-Constrained ATs Replace Revocation?

DPoP/mTLS bind ATs to client keys/certificates, mitigating **simple token-string copying** and replay. Yet when a user withdraws consent, **the client still possesses its keys** and can keep presenting tokens until the RS enforces revocation policy. Thus sender-constraining **never replaces consent revocation**.

## 9. Resource Server Verification After Revocation

The Resource Server needs an explicit trust contract with the AS. For the Orders API, a valid request requires:

```text
allow(request) =
    accessTokenAuthenticAndExpectedKind
    AND issuerTrusted
    AND audienceMatchesOrdersAPI
    AND tokenTimeValid
    AND tokenNotRevokedUnderPolicy
    AND authorizationGrantStillValidUnderPolicy
    AND scopeAllowsOperation
    AND userOrClientMayAccessRequestedObject
```

### 9.1. Valid Signature Yet Revoked Consent

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant CM as Consent Management
    participant AS as Authorization Server
    participant C as Client expense-dashboard
    participant RS as Orders API
    U->>CM: Disconnect expense-dashboard
    CM->>AS: Revoke Grant G1, token families
    AS-->>CM: Commit G1 REVOKED
    CM-->>U: Confirm result per policy
    C->>RS: GET /orders with unexpired AT
    RS->>RS: Verify signature, issuer, audience, expiry
    RS->>AS: Introspect/check grant revocation if policy requires
    AS-->>RS: INACTIVE / REVOKED
    RS-->>C: 401 invalid_token or profile-appropriate error
    C->>AS: Present old refresh token for new AT
    AS-->>C: invalid_grant
```

This diagram shows a **revocation-aware RS** architecture. If the RS checks JWTs strictly offline, the AS lookup disappears and the AT may stay accepted until `exp`. This trade-off must be an **intentional architectural decision**.

### 9.2. Distinguishing Authentication Failures from Authorization Failures

| Situation at Resource Server | Typical HTTP | Why? |
| --- | --- | --- |
| Missing credential where Bearer is required. | `401 Unauthorized` with appropriate challenge. | No valid access token presented. |
| Expired/revoked/`active=false` AT. | `401`, possibly `invalid_token` per RFC 6750. | Credential is no longer valid. |
| Valid AT lacking required scope. | `403 Forbidden`, possibly `insufficient_scope`. | Valid credential lacks OAuth operation rights. |
| Valid AT with scope, yet user lacks rights on another tenant's order X. | `403` or `404` per anti-enumeration policy. | Object-level authorization failed. |
| Cannot check revocation due to AS/introspection backend failure. | Infrastructure error, typically `503`; **never auto-allow** in strict mode. | Insufficient evidence to validate token state. |

`401` or `403` signals the client and **does not prove the user revoked consent**: the token might be expired, under-scoped, wrong audience/issuer, or revoked for another reason. Never return responses leaking "User X revoked app Y" to unauthenticated callers.

### 9.3. RS Must Not Re-Authorize from Its Own Cache

Orders API might maintain a permission cache:

```text
Cache: user-42 canReadOrders = true (30-minute TTL)
Grant G1 revoked at AS
Request from expense-dashboard using old AT
```

If the RS consults only its permission cache while skipping **token validity/grant status**, it will keep serving data. **Business permission caches** and **OAuth grant/token revocation state** are two separate layers; both must be validated per policy.

### 9.4. API Token Exchange or Delegation

When API A calls API B on behalf of a user, a delegated grant can spawn multiple exchanged ATs via **Token Exchange (RFC 8693)** if supported. Withdrawing the underlying consent may require:

- Stopping new issuance from the source grant.
- Handling unexpired exchanged ATs via provenance/grant mapping.
- Ensuring B does not blindly trust "token from A is validly signed" while skipping audience/scope/delegation-chain checks.

Never assume RFC 7009 automatically cascades through every hop and revokes all exchanged tokens in a custom architecture.

## 10. Designing Self-Service Consent Management APIs and UI

Consent management usually appears as **"Connected Applications", "Account Access", or "Disconnect"** in account/security settings at the AS or organization. Because this product API **varies across providers**, define an explicit contract and test authorization thoroughly.

### 10.1. Flow: User Selects an App and Revokes

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant UI as Account Security UI
    participant CM as Consent Service
    participant DB as Grant/Token Store
    participant EV as Revocation Outbox/Event Bus
    participant RS as Resource Servers
    U->>UI: Open connected applications list
    UI->>CM: GET /me/consents via authenticated session
    CM->>DB: Query grants by verified subject/tenant
    DB-->>CM: Grant summaries and statuses
    CM-->>UI: Client + scopes + resources + grant timestamp
    U->>UI: Pick expense-dashboard -> Disconnect
    UI->>CM: POST /me/consents/{grantRef}/revoke<br/>CSRF + session/step-up if needed
    CM->>CM: Verify subject owns grant + policy
    CM->>DB: Atomic REVOKED + revoke RT families
    CM->>EV: Outbox GrantRevoked(version,time)
    DB-->>CM: Commit
    CM-->>UI: Actual outcome + propagation policy
    EV-->>RS: Invalidate grant/token cache
    UI-->>U: Show revoked status and unexpired token note if any
```

**UI goal:** let users see **which app**, **which data**, **which read/write rights**, and the consequences of disconnecting. Never just dump cryptic token hashes or ambiguous revoke buttons.

### 10.2. Illustrative Product API

Listing grants for the **currently authenticated user**:

```http
GET /account/consents HTTP/1.1
Host: identity.example.com
Cookie: __Host-as-session=<protected-session-cookie>
```

Minimal response:

```json
{
  "items": [
    {
      "grant_ref": "grant-7c42",
      "client_display_name": "Expense Dashboard",
      "client_id": "expense-dashboard",
      "resources": ["Orders API"],
      "scopes": ["orders:read", "orders:summary:read"],
      "granted_at": "2027-02-01T08:00:00Z",
      "status": "ACTIVE"
    }
  ]
}
```

**Include no `access_token` or `refresh_token` in consent management responses.** Display names/logos must come from AS-managed client metadata, never trusting an attacker-crafted `client_name` from a request.

Revoking a grant:

```http
POST /account/consents/grant-7c42/revoke HTTP/1.1
Host: identity.example.com
Cookie: __Host-as-session=<protected-session-cookie>
Content-Type: application/json
X-CSRF-Token: <protected-csrf-token>

{"reason":"user_requested"}
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "grant_ref": "grant-7c42",
  "status": "REVOKED",
  "refresh_grants_blocked": true,
  "access_token_effect": "revocation-aware-policy",
  "revoked_at": "2027-02-10T14:30:00Z"
}
```

This is a **mock application contract**, not an RFC 7009 response. `access_token_effect` carries meaning only if the organization defines exact values like `immediate`, `bounded_staleness`, or `until_expiry`; never declare immediate effect when APIs verify JWTs offline only.

### 10.3. Authority, CSRF, and Step-Up

Revocation endpoints need:

- **Authentication:** identify the user strictly from verified session/ID Token, never reading `user_id` from the request body to decide authority.
- **Object authorization:** verify the grant truly belongs to the subject, matching tenant or permitted admin scope; prevent BOLA/IDOR.
- **CSRF protection:** when cookie-authenticated, protect state-changing requests with CSRF tokens/Origin checks and appropriate `SameSite`.
- **Step-up** for high risk: require reauthentication via the genuine OP, never asking for passwords inside another OAuth client.
- **Idempotency:** clicking revoke twice must never resurrect the grant or mint tokens. Return REVOKED status or contract-defined output without leaking info to unauthorized callers.
- **Transactions/retries:** if the DB commits REVOKED yet the HTTP response drops, retries must stay REVOKED rather than reverting to ACTIVE.
- **Rate limits and audits:** prevent enumerating consent records or causing sustained disruption.

### 10.4. "Disconnected" Must Have a Clear Meaning

An interface should separate:

1. **Sign out of current app** — closes local session, likely leaving consent intact.
2. **Revoke application's access** — revokes grant, blocks refreshes, handles unexpired ATs.
3. **Delete previously shared data** — may require a separate workflow between user and client/data controller, **not achieved automatically via OAuth revoke**.

This prevents users from mistakenly assuming "revoking a token" equals "wiping all copies of data the app already downloaded".

## 11. Java Pseudocode: Revoking Grants Without Token Issuance Races

The example below illustrates the **Consent Service and AS**; class/method names are not drop-in production Spring APIs. Rely on tested Authorization Servers, transaction stores, and event infrastructure.

### 11.1. Consent Revocation Handler

```java
public final class ConsentManagementService {
    private final GrantStore grants;
    private final RefreshFamilyStore refreshFamilies;
    private final RevocationOutbox outbox;
    private final TransactionTemplate transaction;

    public RevocationResult revokeGrant(
            VerifiedSubject caller,
            String grantReference,
            RequestContext request) {
        requireAuthenticated(caller);
        requireCsrfOrAppropriateApiProtection(request);
        requireStepUpIfPolicyRequires(caller, request);

        return transaction.execute(tx -> {
            Grant grant = grants.findForUpdate(grantReference)
                .orElseThrow(() -> hiddenNotFoundOrForbidden());

            // Distrust self-asserted subject/tenant in request body.
            requireOwnerOrAuthorizedAdmin(
                caller, grant.subject(), grant.tenantId());
            requireIssuerAndClientContextAllowed(caller, grant);

            if (grant.status() == GrantStatus.REVOKED) {
                return RevocationResult.alreadyRevoked(grant.safeReference());
            }

            long newVersion = grant.version() + 1L;
            grants.markRevoked(
                grant.id(), newVersion, trustedClock.instant(),
                "USER_REQUESTED"
            );
            refreshFamilies.revokeAllForGrant(grant.id(), newVersion);

            // Outbox inside the exact same transaction as the grant update.
            outbox.insertGrantRevoked(
                grant.safeReference(),
                newVersion,
                grant.issuer(),
                grant.clientId(),
                grant.affectedResources()
            );
            audit.recordSafeRevocation(
                caller.safeReference(), grant.safeReference());

            return RevocationResult.revoked(
                grant.safeReference(), newVersion);
        });
    }
}
```

**Invariants to uphold:**

- Only a **verified subject/authorized admin** may revoke that grant; prevent users from targeting another user's `grant_ref` for DoS.
- Marking grant REVOKED and blocking refresh families occur within a **trusted transaction** or equivalent mechanism ensuring refreshes fail post-commit.
- Writing the outbox event in the **same transaction** prevents losing RS notifications after DB commit.
- Repeated revocations never "reopen" the grant; re-consent creates a **new authorization decision**.
- Never log raw RTs/ATs, sensitive claims, session cookies, or client secrets.

### 11.2. Refresh Token Handler Must Verify Grant Status

```java
TokenResponse handleRefresh(RefreshRequest request,
                            AuthenticatedClient client) {
    return transaction.execute(tx -> {
        RefreshTokenRecord rt = refreshTokens.lockAndLookup(
            request.refreshToken()
        ).orElseThrow(InvalidGrantException::new);

        requireTokenBoundToClient(rt, client);
        requireRefreshTokenActive(rt);

        Grant grant = grants.findForUpdate(rt.grantId())
            .orElseThrow(InvalidGrantException::new);

        // If the user revoked consent, issue no new tokens.
        if (grant.status() != GrantStatus.ACTIVE) {
            throw new InvalidGrantException();
        }
        if (rt.grantVersion() != grant.version()) {
            throw new InvalidGrantException();
        }
        requireGrantPolicyStillValid(grant, client);

        // Rotation/issuance must serialize consistently with revoke commit.
        RefreshTokenRecord successor = refreshTokens.rotateOnce(rt);
        TokenResponse issued = tokenIssuer.mintAuthorizedTokens(
            grant, client, successor);
        audit.outboxRefreshSuccess(rt.safeReference(), grant.safeReference());
        return issued;
    });
}
```

**Crucial point:** if a handler checks only RT expiry and signature while **skipping grant ACTIVE/version checks**, a client can keep getting tokens after consent was withdrawn. Enforce transaction/locking or concurrency control between `revokeGrant` and `handleRefresh`, never two detached reads.

### 11.3. Access Token Check at the RS

```java
AuthorizationDecision authorizeOrdersRequest(
        VerifiedAccessToken token,
        Order order,
        String operation) {

    requireTrustedIssuer(token.issuer());
    requireAudience(token.audiences(), "api://orders");
    requireNotExpired(token);
    requireAccessTokenType(token);
    requireScopeForOperation(token.scopes(), operation);

    // Applies only when token profile + AS/RS contract includes grant ref.
    GrantState grant = grantStateService.requireTrustedCurrentState(
        token.issuer(), token.grantReference());

    if (!grant.active() ||
        grant.version() != token.grantVersion()) {
        throw new InvalidTokenException();
    }

    requireOwnerTenantAndObjectPermission(
        token.subject(), order, operation);
    return AuthorizationDecision.allow();
}
```

**Example scope:** `grantReference`/`grantVersion` are hypothetical system metadata. An arbitrary OAuth access token **need not contain these claims**. With opaque tokens, grant state can come from trusted introspection rather than JWT claims. The RS must fail closed per policy when unable to verify state, never trusting client-sent `grant_ref` headers.

## 12. Preventing Dropped Events and Handling Distributed Revocation

In distributed systems, the AS, Consent Service, Resource Servers, token vaults, and BFFs run across many nodes. The challenge is **consistency of the REVOKED state**.

### 12.1. Transactional Outbox

```mermaid
flowchart LR
    U["User revokes consent"] --> CM["Consent Service"]
    CM --> DB["Grant Store<br/>mark REVOKED + version"]
    CM --> O["Outbox in same transaction"]
    O --> P["Event Publisher with retries"]
    P --> EA["Orders RS revocation cache"]
    P --> EB["Billing RS revocation cache"]
    P --> ES["BFF/Client session cleanup"]
    DB --> AS["AS Token Endpoint<br/>checks grant ACTIVE"]
    EA --> APIA["Orders API rejects old AT"]
    EB --> APIB["Billing API rejects old AT"]
```

If the DB commits yet the process crashes before publishing, the **outbox** retains the event for retry. Event consumers must be **idempotent** (handling duplicate events safely) and guard against out-of-order delivery using `version`/sequence numbers.

### 12.2. Minimal Event Payload

```json
{
  "event_type": "AUTHORIZATION_GRANT_REVOKED",
  "event_id": "evt-cc31",
  "grant_ref": "grant-7c42",
  "grant_version": 4,
  "issuer": "https://identity.example.com",
  "client_ref": "expense-dashboard",
  "affected_resources": ["api://orders"],
  "revoked_at": "2027-02-10T14:30:00Z",
  "reason_code": "USER_REQUESTED"
}
```

This payload is strictly a **design schema**, not a standard OAuth event. Never publish raw tokens, passwords, emails, subject PII, or unnecessary claims onto an event bus if consumers lack need/authority. Event buses need authentication, authorization, transport encryption, and proper retention.

### 12.3. Recovering from Event Loss and Network Partitions

Never rely solely on best-effort notifications:

- **Outbox retries** with backoff and dead-letter handling.
- **Consumer version checks:** a higher REVOKED version must never be overwritten by a stale ACTIVE message.
- **Periodic reconciliation** against the AS/grant store for consumers that were offline too long.
- **Bounded cache TTLs/staleness**; high-risk APIs may require synchronous revocation checks.
- **Metrics**: event lag, grants revoked yet unacknowledged by RSs, introspection cache age, and post-revoke API rejection rates.
- **Fail closed** under strict policy when grant status cannot be verified; never return `200 OK` sensitive data merely because the event bus is down.

### 12.4. Issuing No Tokens in the "Post-Revoke Window"

A race scenario:

```text
T0  Refresh handler reads Grant G1 ACTIVE
T1  Consent Service commits G1 REVOKED
T2  Refresh handler mints new AT from stale ACTIVE read at T0
```

Without locking/version checks at commit, the system **issued a token after revocation**. Require token issuance to verify grant state **at decision/commit time**, or use transaction isolation/CAS to guarantee no token issues from a stale ACTIVE read.

For access tokens issued **before** the revocation commit, enforcement shifts to **RS revocation checking** as covered in sections 8–9.

## 13. Consent Revocation with OIDC

**OpenID Connect** governs user identity authentication via **ID Tokens** and login flows; **consent revocation primarily concerns an OAuth client's delegated access to data/resources** and does not automatically end the user's OP login session.

### 13.1. What May Remain Valid

```text
User logged into OP -> OP SSO session still ACTIVE
RP has local session -> may remain ACTIVE
OAuth grant G1 -> REVOKED
RT family G1 -> REVOKED
Access token G1 -> depends on RS revocation policy
Issued ID Token -> assertion that authentication occurred,
                   does not itself guarantee current delegated API access.
```

Never use an unexpired ID Token as justification to keep calling Orders API after the grant is revoked. ID Tokens target the RP (`aud=client_id`), not Orders RS (`aud=api://orders`).

### 13.2. RP-Initiated Logout and Consent Revocation

OIDC defines several logout profiles depending on the OP (RP-Initiated, Front-Channel, Back-Channel...). A user clicking "Sign out of app" may close RP/OP sessions without deleting OAuth consent. Conversely, clicking "Revoke app access" may preserve the OP SSO session so the user stays signed into other apps.

**Never call the OP logout endpoint as a substitute for consent management** when the goal is revoking delegated permissions. Nor use RFC 7009 as proof an OP session ended.

### 13.3. Cached UserInfo and Claims

An RP may have fetched `email` and `profile` from UserInfo under an approved scope. After the user revokes consent:

- The RP must stop calling UserInfo with the revoked AT or invalid grant.
- Data **already downloaded** into the RP's cache/database persists without separate deletion/retention policies.
- The AS/OP may have responsibilities to help users exercise data rights under applicable contracts/rules, yet **OAuth consent revocation does not automatically delete shared copies**.

When managing account linking, the RP must preserve verified `(iss, sub)` identities. Never mislink accounts just because the user granted fresh consent at the old OP.

### 13.4. Re-Consent After Revocation

If the user later wants to reconnect `expense-dashboard`, the client should initiate **Authorization Code + PKCE** (and OIDC if login is needed) per allowed registration. The AS evaluates:

1. Is the client still allowed to operate?
2. Do user/tenant/resource policies still allow the requested scopes?
3. Should a fresh consent prompt appear since the user previously revoked?
4. Create a **new grant/version** and new tokens if authorization succeeds.

**Never reuse old refresh tokens**, never flip a REVOKED grant back to ACTIVE merely because the user holds an SSO session, and never restore old broad scopes if the user approves a narrower set.

## 14. When Revocation Fails: Safe States and HTTP Responses

Consent revocation spans multiple services and token lifecycles, so failures must be classified cleanly. Returning **200 OK** to the UI when only part succeeded while the AS can still mint new tokens is dangerous.

| Situation | Recommended Response/Action | What Not to Do |
| --- | --- | --- |
| User revokes own grant; DB commits REVOKED and RT families are blocked. | Report **grant revoked**, noting unexpired AT limits per policy. | Claim all APIs blocked immediately unless propagation is verified. |
| User revokes same grant a second time. | Idempotent: return REVOKED status or contract-appropriate response. | Re-activate or mint tokens due to retry. |
| Unauthenticated caller hits Consent Management API. | `401` or app login redirect; perform no revocation. | Trust self-asserted `user_id` in body. |
| Logged-in caller targets another user/tenant's grant. | `403`/`404` per anti-enumeration policy. | Leak app name, scopes, or grant owner's subject. |
| Invalid CSRF token on cookie-authenticated revoke request. | Reject request; audit safely. | Accept it assuming "revoke lowers privileges so it's harmless". |
| Grant store database unavailable. | Do not claim revoked; return operational error asking to retry. | Clear UI state only while leaving grant ACTIVE at AS and reporting success. |
| Grant committed REVOKED yet outbox hasn't reached RS. | Acknowledge DB commit; disclose propagation status per contract, retry/reconcile outbox. | Roll grant back to ACTIVE to "stay in sync". |
| Token endpoint receives RT of REVOKED grant. | `invalid_grant` at OAuth token endpoint per flow. | Mint new AT because RT has valid `exp` or `jti`. |
| RS receives revoked/`active=false` AT. | `401` with `invalid_token` per RFC 6750. | Serve data because JWT signature is valid. |
| RS cannot reach introspection in strict mode. | Fail closed with appropriate infrastructure error, e.g. `503`. | Treat all unknown tokens as active. |
| Client calls RFC 7009 with already-invalid token. | Empty-body `200 OK` per RFC 7009. | Reply "token belongs to user X" or leak existence oracle. |
| User withdraws write scope yet old AT carries `orders:write`. | RS enforces dynamic scope/consent/grant policy or invalidates old tokens. | Edit scopes column in DB while ignoring signed tokens. |

**Distinguish the two endpoints:** RFC 7009 returns `200 OK` even for unrecognized tokens, whereas **self-service consent management product APIs** may return detailed JSON to **authenticated, authorized users**. Never copy RFC 7009's silent `200 OK` semantics into account APIs in ways that hide uncommitted DB failures.

### 14.1. Infrastructure Failures and Fail-Closed Behavior

Especially for introspection/revocation-aware RSs, AS/DB outages can leave the RS unable to confirm token status. In strict mode:

```text
verificationStatus = UNKNOWN (AS unavailable)
NOT EQUAL TO
verificationStatus = ACTIVE

UNKNOWN + strict policy => DENY / 503 appropriate service error
```

Never write:

```java
// ANTI-PATTERN — UNSAFE.
try {
    return introspection.isActive(token);
} catch (Exception error) {
    return true; // fail-open: AS outage turns into bypassing revocation.
}
```

If a product chooses offline JWTs/short TTLs to reduce AS dependency, that is a **different risk contract**, not an improvised fallback when introspection fails.

### 14.2. Never Disclose Revocation Reasons to Unauthorized Parties

An access token might be rejected for expiry, wrong issuer, wrong audience, user revocation, or security policy. The RS should return protocol errors sufficient for the client, **never** leaking who revoked it, email addresses, private tenants, MFA details, or consent history to unauthenticated callers.

Internal audits can store `reason_code=USER_REQUESTED` or `ADMIN_POLICY` under restricted access, while public responses omit those details.

## 15. Securing Revocation Operations Against Misuse and Abuse

A revocation API must defend not only against **unauthorized access** but also **intentional denial of service**, user impersonation, and state corruption.

### 15.1. CSRF and Session Fixation

When account pages rely on session cookies, malicious websites can try triggering a POST revoke while the user is signed in. Revocation "reduces permissions" yet **remains a sensitive state change** capable of disrupting workflows, breaking data sync, and forcing constant re-authentication.

Apply CSRF tokens, Origin/Referer policies, `SameSite`, `Secure`, `HttpOnly`, HTTPS, session expiration, and session fixation defenses; never treat `SameSite` cookies alone as complete CSRF protection.

### 15.2. IDOR/BOLA on Grant References

A grant reference may be an unguessable opaque ID, yet **unguessability does not replace object authorization**:

```text
Verified actor: tenant A / user 42
Requested grant_ref: grant belonging to tenant B / user 99

Result: DENY (403/404 per policy)
Never revoke B's grant.
```

Never let a frontend or BFF holding a broad admin service token revoke arbitrary grants from unvalidated user/tenant query inputs: that creates a *confused deputy* flaw.

### 15.3. Scope/Resource Confusion

User revokes `orders:write` on client A; the system must not disable `orders:read` on client B unless selected. Conversely, if client A holds a JWT carrying both `orders:read` and `orders:write`, "revoking write" may require invalidating the old JWT (which still asserts `orders:write`) and issuing a read-only token from a valid new grant.

Never inspect a bare `scope` string while ignoring **`aud`/resource indicators** and tenants. `orders:read` on one API does not automatically match scope/binding semantics on another.

### 15.4. Token Leakage Through Observability

A user might revoke a token while copies of the old token linger in:

- Gateway access logs and HTTP request/response body captures.
- APM traces, exception messages, and crash dumps.
- Browser history/query links, analytics, and support screenshots.
- Database/token-vault backups, CI/CD secret dumps, or message queues.

**Revocation restricts future usability of credentials**, rather than erasing copies from every log store. Enforce redaction/retention and dedicated leak response; if a token leaked elsewhere, assess the entire compromise window.

### 15.5. Admin Revocation and Mass Revocation

Admin actions affecting many users/clients require:

- Strongly authenticated admins, least privilege, and separation of duties where fitting.
- Explicit tenant/client/resource/grant selection filters with impact preview.
- Safeguards against accidental mass deletion from filter/wildcard bugs.
- Auditing reviewer/actor, ticket, reason, affected grant count, and commit time.
- Operational procedures handling propagation order and recovery **without resurrecting revoked grants**.

## 16. Case Studies: Three Common Revocation Scenarios

### 16.1. User Disconnects a Third-Party Accounting App

`expense-dashboard` held a grant to read orders and a refresh token. The user opens the AS account page and clicks **Disconnect**:

1. Consent Service authenticates the user and verifies grant ownership.
2. AS commits `grant=REVOKED` and revokes all refresh families for the grant.
3. AS/RS invalidation updates revocation caches or introspection.
4. Client tries refreshing old RT → `invalid_grant`.
5. Client calls Orders with old AT → `invalid_token` if RS supports immediate revocation checks; if offline JWT RS, remains valid only until `exp`.
6. UI shows access disconnected, noting unexpired token windows if applicable.

**Does not affect** an unrelated app `calendar-sync` unless the user chose to revoke that client too.

### 16.2. User Revokes Write Permission Only While Keeping Read

Initial grant had `orders:read orders:write`. User wants read-only:

1. AS must support **partial scope revocation** or revoke the old grant and issue a fresh read-only grant.
2. Old ATs carrying `orders:write` must be invalidated or RS must verify grant version/current scopes.
3. If an RT remains usable, the token endpoint issues only read permissions per current grant, never restoring `orders:write`.
4. If the app later asks for `orders:write`, the user must pass appropriate authorization/consent; AS enforces policy and never "auto-approves" from past consent.

**Primary risk:** updating only a UI badge to "write revoked" while old write-scoped JWTs stay accepted by APIs.

### 16.3. Suspected Account Compromise

Security detects refresh token reuse or the user reports a lost device:

1. AS revokes the **token family** to stop replay, and evaluates revoking the entire grant or all grants for that client/subject.
2. Review client credentials, session cookies, user sessions, issued tokens, and Resource Server policies.
3. Require reauthentication/MFA based on risk and avoid silently re-granting old rights upon return.
4. Notify the user per security policy without exposing raw tokens or unnecessary internal details.
5. Audits distinguish `SECURITY_REPLAY_DETECTED` from `USER_CONSENT_REVOKED` for accurate investigation.

### 16.4. Consent Revoked Yet Data Remains in App

User revokes Orders read access; months earlier the client saved a CSV export. **OAuth revocation cannot erase that CSV.** Provide separate guidance for data deletion/retention requests governed by the user–app relationship and applicable legal policies; never claim protocol revocation covers privacy on prior copies.

## 17. Consent Revocation Test Matrix

Setup:

```text
Issuer:             https://identity.example.com
Owner:              user-42 / tenant-A
Client:             expense-dashboard
Grant:              grant-7c42 version 3 ACTIVE
Resource Server:    Orders API, audience api://orders
Scopes:             orders:read, orders:write
Refresh token:      family F1, token RT2 ACTIVE
Access token:       AT_a with 10 minutes remaining
Client B's grant:   calendar-sync (unrelated)
```

| Scenario | Expected Result |
| --- | --- |
| Authorized user revokes `grant-7c42`. | Grant becomes REVOKED, version/timestamp updated, RT families blocked, safe audit written. |
| User clicks revoke twice. | Idempotent; grant stays REVOKED, never reopens or issues tokens. |
| Unauthenticated caller sends revoke request. | 401/safe login redirect; grant untouched. |
| Caller user 99 tries revoking user 42's grant. | 403/404 per policy; user 42's grant untouched, no details leaked. |
| User 42 in tenant A tries revoking tenant B's grant. | Rejected unless verified admin authority exists; no cross-tenant access. |
| Bad CSRF token on cookie-authenticated POST. | Rejected, grant unmutated. |
| Concurrent revoke and RT2 refresh, refresh evaluated **after revoke commit**. | Token endpoint returns `invalid_grant`, no new AT issued. |
| Refresh minted AT prior to revoke commit. | That AT enters the set handled by RS revocation policy. |
| Post-revoke, previously rotated RT1 is presented. | No AT issued; reuse policy may trigger extra alerts. |
| Grant has two RT families F1/F2; user selects "disconnect client completely". | Both families revoked within selected scope. |
| User revokes G1 while client B holds G2. | G2 unaffected; client B's tokens stay valid if other policies pass. |
| RFC 7009 receives valid token and processes revocation. | HTTP 200, empty body; AS updates state per contract. |
| RFC 7009 receives nonexistent/expired token. | HTTP 200, empty body; never reveals token existence. |
| RFC 7009 receives token client is unauthorized to revoke. | Does not invalidate another client's grant; safe profile-compliant response. |
| Product API returns REVOKED yet DB commit failed. | Test FAILS; never report success while grant stays ACTIVE. |
| Unexpired JWT AT_a, RS checks signature only. | Test documents token remains valid until `exp`; never claims instant revocation. |
| JWT AT_a carries grant_ref/version; RS checks DB and sees REVOKED. | RS rejects token per policy despite unexpired `exp`. |
| Opaque AT introspection returns `active=false`. | RS returns `401 invalid_token` per profile, serves no data. |
| Introspection cache holds `active=true` unexpired post-revoke. | Measure/bound stale window or invalidation; never ignore risk. |
| Introspection service unreachable in strict mode. | Fail-closed, appropriate infra error; never allow request on network outage. |
| Grant revoked event delivered twice. | Consumers idempotent, no unintended side effects. |
| Stale ACTIVE event arrives after higher-version REVOKED event. | Consumer never downgrades REVOKED back to ACTIVE. |
| Event delayed/lost post-AS commit. | Outbox retry/reconciliation restores RS state; lag metric emitted. |
| RS receives scoped AT yet subject does not own order X. | Denies object-level authorization; no cross-tenant data leak. |
| User revokes only `orders:write`. | Old RT cannot re-issue write; old write-scoped AT invalidated or caught by grant version check. |
| User re-consents after revocation. | New grant/version per policy; old grant's RTs stay invalid. |
| User logs out of RP without revoking consent. | Test confirms distinction; never claim "grant revoked" for session cleanup alone. |
| User revokes grant while OP SSO session stays active. | RP cannot auto-login under old grant; OP session does not revive consent. |
| Client uses user's OIDC ID Token to call Orders. | RS rejects wrong purpose/audience; login is not API authorization. |
| Tokens/exact grant details appear in logs, metrics, or public responses. | Security test FAILS; enforce redaction and least-privilege audits. |
| User requests deletion of previously shared data. | OAuth revocation completes within scope; route data request separately without claiming client data was wiped. |

### 17.1. Unit Test Pseudocode

```java
// Test doubles merely illustrate testing ideas.
@Test
void revokePreventsFutureRefresh() {
    consentService.revokeGrant(user42, grant7c42, validRequest);
    assertEquals(REVOKED, grantStore.get(grant7c42).status());

    assertOAuthError("invalid_grant", () ->
        tokenEndpoint.refresh(rt2, expenseDashboardClient));
}

@Test
void retryRevokeIsIdempotent() {
    consentService.revokeGrant(user42, grant7c42, validRequest);
    consentService.revokeGrant(user42, grant7c42, validRequest);
    assertEquals(REVOKED, grantStore.get(grant7c42).status());
    assertEquals(0, newTokensIssuedForRevokedGrant(grant7c42));
}

@Test
void otherUsersGrantCannotBeRevoked() {
    assertAccessDenied(() ->
        consentService.revokeGrant(user99, grant7c42, validRequest));
    assertEquals(ACTIVE, grantStore.get(grant7c42).status());
}

@Test
void revokedGrantInvalidatesActiveJwtUnderStrictRsPolicy() {
    consentService.revokeGrant(user42, grant7c42, validRequest);
    assertApiDenied(() ->
        ordersApi.getOrdersWithAccessToken(stillUnexpiredAtA));
}
```

The final test **assumes Orders API uses a revocation-aware validator**. If the RS validates JWTs offline only, that assertion **does not hold** for the real architecture; tests must match the published revocation contract.

### 17.2. Testing Races in Distributed Systems

Across multiple AS nodes, write tests with **controlled barriers**:

```text
Node A: starts refresh, reads G1 ACTIVE, then pauses
Node B: commits G1 REVOKED + increments version
Node A: resumes and attempts to mint AT

Expected:
  Must not commit new issuance based on stale ACTIVE.
  Refresh fails invalid_grant or transaction conflict/retry-and-deny.
```

Similarly, test out-of-order events, outbox retries, cache staleness, and session cleanup across multiple Resource Servers. **Never test single-process `synchronized` and declare system-wide atomicity.**

## 18. Self-Check Questions

1. How does **consent revocation** differ from **RFC 7009 token revocation**?
2. When a user revokes consent for client A, are all tokens for client B automatically revoked?
3. If `grant.status=REVOKED` yet an RT remains active in the DB, may the AS issue a new access token on refresh?
4. Why does refresh token rotation alone not prove the user still permits the client?
5. User revokes consent at 14:30; access JWT expires at 14:40 and RS checks only signature/`exp`. Until when might the API accept the AT?
6. When immediate cut-off is needed, what mechanisms exist beyond waiting for JWT `exp`?
7. Does `active=true` from introspection mean access is allowed on any order in any tenant?
8. What goal does RFC 7009 achieve by returning `200 OK` for unrecognized tokens?
9. Why might a single RT revocation via RFC 7009 fail to revoke all user consent?
10. If a user revokes `orders:write` yet an old JWT still holds write scope, how must it be handled?
11. Why does a user grant-revocation endpoint need **CSRF protection** even though it lowers privileges?
12. When an RS loses introspection connectivity under strict immediate-revocation policy, should it trust a stale ACTIVE cache indefinitely?
13. Event `GrantRevoked(version=4)` arrives before `GrantActive(version=3)`. How should the consumer handle it?
14. Does an active OP SSO session automatically restore a REVOKED grant?
15. When a client already downloaded a copy of Orders data, does OAuth revocation erase that copy immediately?
16. If a user wants to reconnect a previously revoked client, can the old grant's RT resume working?
17. Why must refresh–revoke race tests use multi-node/transaction barriers instead of sequential runs?
18. When do `401 invalid_token`, `403 insufficient_scope`, and token-endpoint `invalid_grant` apply?

**Suggested Answers:**

1. Consent revocation withdraws the user's **authorization/grant** from the client; RFC 7009 is an endpoint revoking a **presented token**, potentially affecting related tokens per policy, yet is not a full consent management protocol.
2. No. It must follow the exact scope selected by user/admin and policy, avoiding unintended impact on other clients/resources.
3. No. The AS must verify grant ACTIVE status/version and reject refreshes on revoked grants.
4. Rotation prevents replay within one family; **it does not replace the user's authorization decision** at the AS.
5. Potentially until `exp=14:40` if the RS performs no revocation checks beyond signature/expiry.
6. Short-cache opaque introspection, token `jti` denylists, grant version checks, event invalidation + reconciliation, or synchronous checks per risk policy.
7. No. The RS still validates `aud`, `scope`, and user/tenant/owner/object policies.
8. Prevents turning the endpoint into an oracle revealing whether a token exists.
9. The AS might keep the grant/consent ACTIVE and other RT families alive; revoking one token does not equal deleting the grant.
10. Invalidate the old JWT or require the RS to check current scopes/grant version; AS issues new tokens only for remaining permissions.
11. State-changing requests can be forged by another site inside an authenticated cookie browser session, causing unwanted disruption.
12. No. Under strict mode, fail closed/return an appropriate error rather than treating UNKNOWN as ACTIVE.
13. Never let a lower version overwrite a newer REVOKED state; consumers handle events with versioning/idempotency.
14. No. Fresh re-consent/authorization must be evaluated by the AS; SSO never revives old grants.
15. No. Deleting previously shared data requires separate workflows/contracts, not a direct effect of OAuth revocation.
16. No. Issue a new grant/version and new tokens per policy upon fresh user consent.
17. Stale-read/commit races, event lag, and uniqueness must be verified across a multi-instance store.
18. Revoked/invalid AT at RS → `401 invalid_token`; valid AT missing scope → `403 insufficient_scope`; RT of revoked grant at AS token endpoint → `invalid_grant`.

## 19. Consent Revocation Implementation Checklist

### 19.1. Permission Model and Scope

- [ ] Key **consent/grants** by verified issuer, subject, client, resource, scope, tenant, version, and state.
- [ ] Distinguish user consent, admin policy grants, Client Credentials service grants, and tokens/sessions.
- [ ] UI displays client name and specific permissions, separating **Sign out** from **Revoke access**.
- [ ] Revocation APIs allow only **authorized principals** to revoke grants, enforcing object/tenant policies and preventing IDOR/BOLA.
- [ ] Define explicitly whether revocation targets **one grant, one scope, one client, one resource, or all grants**.
- [ ] For partial scope revocation, handle versions/old ATs properly rather than merely editing a DB scope column.

### 19.2. AS and Token Lifecycle

- [ ] Commit `grant.status=REVOKED` durably with `revoked_at`/version/reason; **never auto-reopen**.
- [ ] Revoke all **refresh families** within the revoked scope and block refreshing revoked grants.
- [ ] Token endpoint verifies grant ACTIVE/version **at issuance decision time**, never trusting stale caches.
- [ ] Concurrent revoke and refresh use locks/transactions/CAS to prevent issuing tokens post-revoke commit.
- [ ] RFC 7009 revocation endpoint uses HTTPS, proper client authentication/binding, form-body tokens, and standard response semantics.
- [ ] Never infer RFC 7009 `200 OK` handled **all grants/resources/ATs** without an explicit AS contract guaranteeing it.
- [ ] Specify access token revocation behavior for JWT/opaque tokens and RSs: immediate, bounded staleness, or until-expiry.
- [ ] When using RT rotation or sender-constrained RTs, still enforce grant state in refresh decisions.
- [ ] Re-consent creates a new authorization decision/version; old RTs/grants remain invalid.

### 19.3. Resource Server and Authorization

- [ ] RS verifies JWTs or introspects opaque tokens for `iss`, `aud`, `exp`/`nbf`, token type, and scope.
- [ ] RS can detect revoked tokens/grants per risk contract, rather than relying solely on JWT signatures.
- [ ] Bound introspection/grant-status cache TTLs; use invalidation, versioning, or synchronous checks when needed.
- [ ] Event pipelines use transactional outboxes, retries, idempotency, ordering/versioning, and reconciliation.
- [ ] In strict mode, **UNKNOWN revocation status ≠ ACTIVE**; fail closed rather than allowing on AS errors.
- [ ] After token validation, enforce object-level authorization: owner, tenant, ACL, business policy.
- [ ] Never accept ID Tokens or refresh tokens as bearer access tokens at APIs.
- [ ] Return `401 invalid_token`, `403 insufficient_scope`, and infrastructure errors properly without leaking sensitive revocation reasons.

### 19.4. UX, Privacy, and Logging

- [ ] Revocation endpoints use authenticated sessions, CSRF/Origin protections, HTTPS, step-up when needed, and rate limits.
- [ ] Users see **grant revoked** status alongside realistic propagation limits; never promise immediate effect when JWTs remain unexpired.
- [ ] Clearly inform users OAuth revocation **does not delete data copies** previously downloaded by the client.
- [ ] Never log raw access/refresh tokens, auth codes, cookies, client secrets, grant bearer references, or excess consent PII.
- [ ] Audit with correlation IDs and safe grant/client references, reason codes, verified actors, and proper retention.
- [ ] Distinguish `USER_REQUESTED`, `ADMIN_POLICY`, `SECURITY_REPLAY_DETECTED`, and token expiration in audits.
- [ ] Prevent unauthorized callers from enumerating other users'/tenants' grants via responses or obvious timing.

### 19.5. Testing and Operations

- [ ] Test successful revocation, idempotent retries, unauthorized callers, CSRF, multiple clients/grants, and partial scopes.
- [ ] Test REVOKED grants blocking RT refreshes, including rotated tokens and re-requests.
- [ ] Test concurrent refresh–revoke across multiple AS nodes, issuing zero tokens from stale ACTIVE post-commit.
- [ ] Test unexpired JWT ATs on offline RSs and revocation-aware RSs to verify documented limits.
- [ ] Test opaque introspection `active=false`, stale caches, and AS outages.
- [ ] Test dropped/out-of-order/duplicate revoke events, outbox retries, and reconciliation.
- [ ] Test ID Token/AT purpose confusion, scope/audience substitution, and cross-tenant/object access.
- [ ] Test re-consent with new grant versions, independent session/OP logout, and client-retained data handling.
- [ ] Monitor event lag, post-revoke token issuance (must be 0), failed refreshes, stale cache age, and security audit anomalies.

## Foundational Documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Resource Owner, client, AS, and RS roles; authorization grants, access/refresh tokens, scopes, token endpoints, and `invalid_grant`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** standard revocation endpoint, `token_type_hint`, client authentication, 200 responses for invalid/unrecognized tokens, and related-token handling.
- **RFC 7662 — OAuth 2.0 Token Introspection:** RS checking active state/metadata via trusted AS; caching and revocation lag considerations.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token rotation/sender-constraining for public clients, token protection, and anti-replay.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer transport, `WWW-Authenticate`, `401 invalid_token`, and `403 insufficient_scope`.
- **RFC 7519 / RFC 9068:** JWT claims and JWT Profile for OAuth 2.0 Access Tokens; issuer/audience/lifetime and offline JWT validation limits.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** constraining client-requested resources/audiences per AS policy.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation/exchange scenarios where AS supports them and grant provenance tracking requirements.
- **RFC 9449 / RFC 8705:** DPoP and mTLS sender-constrained access tokens mitigating bearer theft without replacing consent revocation.
- **OpenID Connect Core 1.0:** user authentication via OP/ID Token, `openid` scope, UserInfo, and boundaries between authentication and OAuth authorization.
- **OpenID Connect RP-Initiated Logout / Front-Channel Logout / Back-Channel Logout:** dedicated session/logout profiles, not equivalent to revoking delegated consent.
- **OWASP OAuth 2.0 Cheat Sheet / API Security Top 10:** OAuth client/token security, CSRF, BOLA/IDOR, and data-exposure prevention.

**Takeaway:** **Consent revocation withdraws the client's authorization basis for a user/resource**, not merely deleting a token or closing a login session. The AS must **invalidate the grant, block refresh tokens, and stop minting tokens from the withdrawn grant**; the Resource Server needs an explicit policy for **unexpired access tokens**, especially offline-verified JWTs and cached opaque introspection. RFC 7009 aids token revocation yet **does not standardize full consent management**. A sound solution combines **exact grant scoping, user/admin permission checks, atomicity, propagation, session and token lifecycles, safe auditing, explicit re-consent, and object-level API authorization**.
