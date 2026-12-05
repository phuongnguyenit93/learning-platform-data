# Assets to Protect

## Learning Objectives

After completing the lesson **“Assets to Protect”** in the **Threat model** chapter, you will be able to:

- Define **asset** in threat modeling, distinguishing business assets, credentials, authorization state, security data, and supporting infrastructure.
- List the key assets of an OAuth 2.0 architecture using **opaque access tokens**: access tokens, refresh tokens, grants/consents, client credentials, token store, revocation state, introspection data, caches, keys, trust configurations, logs, and API data.
- Describe the three **Confidentiality – Integrity – Availability (CIA)** properties and add **privacy, verification data freshness, and accountability** requirements when appropriate.
- Identify the **owner, storage locations, transit paths, authorized readers/writers, lifetime, and trust-boundary crossings** for each asset.
- Distinguish **Bearer token exposure** from **exposure of client secrets, refresh tokens, introspection credentials, or digest-generation keys**; each incident has a different impact scope and remediation approach.
- Explain why **audience, scope, issuer, expiration, revocation, and object permissions** are all **authorization-decision data** whose integrity must be protected, not merely metadata strings.
- Draw the data flow from **Client → Authorization Server (AS) → token store → Resource Server (RS) → business data**; mark where credentials and trusted metadata appear.
- Build an **asset register, asset–threat–control matrix**, STRIDE scenarios, testing requirements, and practical incident response procedures.

## 1. A Threat Model Starts with Assets, Not Tools

In security design, an **asset to protect** is anything that, if **disclosed, altered erroneously, used without authorization, lost, or rendered unavailable**, could cause harm to users, the business, or other components.

In OAuth 2.0, assets are not limited to “tokens”. **A token is a credential or a representation of a grant** that permits access to valuable business data and operations. A good threat model must answer:

1. **What are we protecting?** For example, user orders, money, refund permissions, access tokens, refresh tokens, backend secrets.
2. **Where do the assets reside?** Browser, mobile device, BFF, AS database, RS cache, queues, backups, secret manager.
3. **Who is permitted to use or modify them?** AS, registered Clients, authorized RSs, administrators, and specialized workloads.
4. **What could happen if an asset is exposed or modified?** Bearer token replay, unauthorized issuance of new tokens, audience bypass, scope escalation, object permission expansion.
5. **How do we detect and remediate?** Introspection, revocation, rotation, access control, auditing, TTL, trust-domain segmentation, testing.

**Do not merely list vulnerabilities such as XSS, SQL injection, or SSRF.** Those are attack vectors; prioritization must be based on **which assets are affected and the consequences of compromise**.

### 1.1. The Three CIA Properties and Extended Requirements

| Property | Question | Example in Opaque Tokens |
|---|---|---|
| **Confidentiality** | Who can read or copy the value? | Refresh tokens and client secrets must not be exposed in logs/backups. |
| **Integrity** | Who can create, modify, revoke, or forge the state? | Attackers must not modify `aud`, `scope`, or `active` in data sources trusted by the RS. |
| **Availability** | Do required components continue serving within committed levels? | RS must be able to verify tokens; AS introspection must not be paralyzed by overload. |
| **Privacy** | Is subject/tenant data exposed beyond what is necessary? | Introspection must not allow unrelated RSs to read another party's token `sub`. |
| **Freshness** | Do authorization decisions reflect recent revocations/permission changes? | Stale cached `active:true` can delay detection of revoked tokens. |
| **Accountability** | Can events be investigated without storing raw credentials? | Audit token issuance/revocation records using internal IDs and correlation IDs. |

In the remainder of this lesson, we use **CIA** as the primary evaluation axis while adding **privacy, freshness, and auditability** when they alter architectural decisions.

### 1.2. Primary Assets and Supporting Assets

- **Primary assets (business assets):** order data, user profiles, balances, payment/refund execution permissions, customer data.
- **Access-enabling assets (security assets):** access tokens, refresh tokens, grants, consents, sessions, client secrets, sender-binding keys.
- **Authorization-decision assets:** token state, scope, audience, issuer, expiry, revocation, and object access-control policies.
- **Supporting infrastructure assets:** AS, token database, introspection endpoint, caches, secret manager, network configuration, TLS, logs, and backups.

A token store database may be a supporting asset, but **when modified without authorization** it directly corrupts token state, impacting primary assets. Therefore, threat assessment must follow the **impact chain**, not stop at component names.

## 2. Scope of the Analyzed OAuth 2.0 System

This lesson uses a sample architecture:

| Component | Example | Role |
|---|---|---|
| **Authorization Server** | `auth.example.test` | Authenticates Clients/grants, issues opaque tokens, introspects, and revokes. |
| **Public Client** | `shopping-spa` | Requests tokens via authorization code + PKCE; does not hold a reliable static client secret. |
| **Confidential Client** | `billing-worker` or BFF | Authenticates to AS with server-side credentials; holds tokens per policy. |
| **Resource Server 1** | `orders-api` | Validates tokens and enforces order authorization. |
| **Resource Server 2** | `payments-api` | Validates tokens and enforces payment authorization. |
| **Token store** | Database controlled by AS | Stores lookup keys, metadata, and issuance/revocation state. |
| **Introspection endpoint** | `/oauth2/introspect` | Provides token state to callers authorized by AS. |
| **Secret manager/KMS** | Dedicated secret vault | Protects Client credentials, HMAC keys, signing keys, and RS credentials. |
| **Cache** | Cache at AS/gateway/RS | Stores verification results with TTL; reduces dependency load. |
| **Logging/backup systems** | Audit, telemetry, and snapshots | For investigation and recovery; must not become a credential distribution channel. |

This is an **illustrative architecture**, not the sole deployment structure of OAuth. An AS may use a state store other than a relational database; an RS may receive verification data through a trusted gateway. What remains invariant is identifying the **authoritative source** for each decision.

### 2.1. Data Flow Diagram and Asset Locations

~~~mermaid
flowchart LR
    U["Người dùng / thiết bị"] -->|"Đăng nhập, thao tác"| C["Client hoặc Browser"]
    C -->|"Authorization Code + PKCE / token request"| AS["Authorization Server"]
    AS -->|"Đọc ghi token state"| DB[("Token Store")]
    AS -->|"Client secret/RS credential trong hệ thống bảo vệ"| SM["Secret Manager"]
    AS -->|"Opaque access token, refresh token nếu cấp"| C
    C -->|"Bearer access token qua TLS"| GW["API Gateway (tùy chọn)"]
    GW -->|"Route đã được xác thực"| RS["Resource Server"]
    RS -->|"Introspection bằng credential RS"| AS
    RS -->|"Tra scope/subject/tenant/object"| D[("Dữ liệu nghiệp vụ")]
    RS -->|"Cache trạng thái tạm"| CACHE[("Introspection Cache")]
    AS -->|"Audit đã giảm dữ liệu nhạy cảm"| LOG["Audit/Monitoring"]
    RS -->|"Audit đã giảm dữ liệu nhạy cảm"| LOG
~~~

Edges in the diagram depict **data/responsibility flows**. In real deployments, there may be proxies, WAFs, load balancers, message brokers, and multiple regions. Each edge must specify **which credentials traverse it, what data may be disclosed, and who authenticates the sender**.

### 2.2. Request Flow from Client to Data

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    participant DATA as Business Data

    C->>AS: Token request theo grant và Client authentication phù hợp
    AS->>AS: Xác định client, subject, scope, audience, lifetime
    AS->>DB: Persist token metadata và trạng thái
    DB-->>AS: COMMIT / xác nhận
    AS-->>C: Opaque Bearer access token
    C->>RS: Authorization: Bearer token
    RS->>AS: POST /introspect bằng credential riêng của RS
    AS->>DB: Tra trạng thái token theo lookup key
    DB-->>AS: active/expiry/revocation/metadata
    AS-->>RS: active, scope, aud, exp... theo quyền caller
    RS->>RS: Kiểm tra issuer, audience, scope, sender proof nếu có
    RS->>DATA: Kiểm tra quyền user/tenant trên object
    DATA-->>RS: Dữ liệu được phép
    RS-->>C: API response
~~~

**Both authorization-issuance data at the AS and permission enforcement at the RS must be protected.** Client IDs or HTTP headers alone cannot prove authorization to access enterprise data.

## 3. Asset Inventory Methodology

To avoid omissions, each asset should have at least the following attributes:

| Field in Asset Register | Question to Answer |
|---|---|
| **Asset ID / name** | Unique identifier; avoid generic “token”. |
| **Business purpose** | The value the asset supports and consequences when compromised. |
| **Owner** | Team responsible for controls, rotation, revocation, and recovery. |
| **Trust boundary** | Which components, processes, tenants, or network zones may use it. |
| **Storage / in-transit** | Where it is stored, cached, backed up, and where data transits. |
| **Authorized access** | Who is allowed to read, create, update, or revoke it. |
| **CIA priority** | Does it especially require confidentiality, integrity, or availability? |
| **Lifetime / retention** | Token TTL, log retention, key rotation, backup lifetime. |
| **Threat / abuse case** | Threats directly tied to the asset. |
| **Controls / verification** | How to mitigate risk and tests proving controls work. |

Short record example:

~~~yaml
# Ví dụ asset register; không chứa credential thực
id: A01
name: Opaque access token
owner: Identity Platform + OAuth Client owner
where: Client memory/BFF token cache, request Authorization header
sensitive: true
lifetime: short, defined by AS
protected_properties: [confidentiality, integrity, freshness]
threats: [token_theft, same_audience_replay, cross_api_substitution]
controls: [TLS, redaction, audience_scope, introspection, expiry, revocation]
verification: [wrong_audience_401, revoked_token_401, log_redaction]
~~~

This is a **thinking-tool template**, not a standard OAuth YAML schema. The `owner` and `controls` fields must be filled according to the real organization, not merely copied from the example.

## 4. Prioritized Asset Inventory for an Opaque Token System

The table below is a starting point for a threat modeling session. **C/I/A** represents relative priority in the sample architecture (C=confidentiality, I=integrity, A=availability), not an automated risk-scoring formula.

| ID | Asset | Where It Appears | Priority | Suggested Owner |
|---|---|---|---|---|
| **A01** | Raw opaque **access token** | Client/BFF, HTTP header, token endpoint response. | **C, I** | Client owner; AS manages state. |
| **A02** | **Refresh token / token family** | Client/BFF, AS token store. | **C, I** particularly high | AS and Client owner. |
| **A03** | **Authorization code, PKCE verifier, state/nonce** | Browser redirect, Client transaction, AS. | **C/I** per value | Auth flow owner. |
| **A04** | **Client secrets, private keys, mTLS certificates/keys** | Confidential Client, secret manager, AS. | **C, I** | Workload/Identity owner. |
| **A05** | **RS introspection credentials** | RS/gateway and AS. | **C, I, A** | RS owner and AS. |
| **A06** | **AS token store + lookup HMAC keys** | AS database, KMS, backups. | **I, C, A** | Identity Platform. |
| **A07** | **Grant, consent, session, and revocation state** | AS, grant store, events/caches. | **I, freshness** | Identity Platform + product. |
| **A08** | **Audience, scope, issuer, and route policy** | AS registration, RS/gateway config. | **I** very high | Identity + API owners. |
| **A09** | **Introspection responses and authorization cache** | AS–RS link, RS memory, gateway. | **I, freshness, privacy** | RS owner. |
| **A10** | **Protected user/business data** | RS, business data, API responses. | **C, I, A, privacy** | Business/API owner. |
| **A11** | **Sender-constraining keys/proofs** if present | Client key store, TLS, DPoP proof. | **C/I** | Client/RS/AS owners. |
| **A12** | **Configuration trust anchors** | AS issuer metadata, TLS trust, allowed audiences. | **I, A** | Platform/SRE/Identity. |
| **A13** | **Audit logs, traces, security events** | Telemetry and SIEM. | **I, C, A** | Security Operations. |
| **A14** | **Backups, snapshots, deployment artifacts** | Storage/CI/CD/DR. | **C, I, A** | SRE/Platform. |
| **A15** | **Token issuance/introspection availability** | AS, DB, network, gateway, caches. | **A**, but impacts I if fail open | SRE + Identity/RS. |

**The most important asset is usually the business data and operations (A10).** Access tokens and credentials sit ahead of it in the attack chain: if exposed or misconfigured, primary assets can be accessed without authorization.

### 4.1. Sensitivity Does Not Equal Secret Length

- A random 256-bit token can be a **strong credential**, yet if exposed it remains usable under Bearer semantics.
- A public `client_id` is not a secret, yet Client registration/policy records must have their **integrity** protected.
- `aud` and `scope` are not necessarily secrets, yet if an attacker can modify the data source trusted by AS/RS, the damage can be severe.
- An introspection response may contain `sub`, Client ID, scope, and sensitive metadata even though it does not contain the raw token.
- An HMAC lookup key is not an access token, yet exposing both the key and the database simultaneously weakens defense layers.

**A threat model does not protect only “secrets”**; it also protects **decision values** and **attestation services** for access control.

## 5. A01 — Raw Opaque Access Token Is an Abusable Asset

A Bearer access token is a **credential presented by the Client to the Resource Server**. In this module, tokens are opaque, so the RS **cannot self-read scope/audience/exp from the string** and typically verifies via AS introspection.

Example:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <opaque-access-token>
~~~

### 5.1. Where Tokens Can Leak

- JavaScript/browser memory if an SPA holds tokens directly; **XSS** can read or use the token.
- Mobile app storage, crash dumps, rooted/jailbroken devices, or malware.
- Proxy/gateway logs, tracing, or analytics capturing `Authorization`.
- URL query, redirects, or Referer/history if the Client sends tokens over the wrong channel.
- Debug dumps, exception messages, CI integration tests, or support tickets.
- Downstream services where tokens are forwarded with the wrong audience.
- Shared caches whose keys derived from raw tokens end up in logs.

**Losing token confidentiality does not necessarily require the ability to modify the token store.** An attacker only needs a valid Bearer string and an API for which the token is authorized.

### 5.2. What Consequences Does Token Exposure Lead To?

| Condition | Potential Impact |
|---|---|
| Token is still **active**, audience matches RS, scope is sufficient, no sender binding. | Attacker can attempt to use the token on **that same RS**. |
| Token is active but sent to a different RS outside its audience. | RS must reject **cross-resource token substitution**. |
| Token has read scope, but endpoint requires write scope. | RS must reject with **insufficient_scope**. |
| Token is expired/revoked and AS returns inactive. | RS must reject when receiving a trusted verification result. |
| Token is mTLS/DPoP-bound and attacker lacks the appropriate key proof. | Replay of the token value alone is mitigated. |
| Token has valid scope/aud, but the object does not belong to the subject. | Object/tenant authorization must block it. |

**Opaque does not mean immune to theft or replay.** It only prevents RS/Client from inferring contents from the string by decoding claims like a JWT.

### 5.3. Controls for Protecting A01

1. Generate tokens with a **CSPRNG** and sufficient entropy; do not use predictable sequential IDs.
2. Use **TLS** for the token endpoint and APIs; do not pass Bearer tokens in URL queries when safer alternatives exist.
3. Do not log raw tokens; apply **redaction** to sensitive headers and request bodies.
4. Protect Clients: prevent XSS, dependency compromise, enforce secure storage, and consider a **BFF** to keep tokens server-side when appropriate.
5. Limit **scope, audience, and lifetime**; do not issue “all-API” tokens unnecessarily.
6. Check **active, expiry, and revocation** at the RS via trusted mechanisms.
7. When required by the model, use **sender-constrained tokens** such as mTLS-bound or DPoP-bound tokens.
8. Provide revocation mechanisms and bound introspection cache TTL to control the abuse window.

### 5.4. Evidence Requiring Testing

A test suite must verify:

~~~text
Token O: active=true, aud=orders-api, scope=orders:read

Test 1: GET orders-api /orders/123
    -> Xét tiếp quyền dữ liệu, không chỉ check token.

Test 2: GET payments-api /payments/456
    -> Reject do wrong audience.

Test 3: POST orders-api /orders/123/cancel
    -> Reject khi thiếu orders:cancel.

Test 4: Revoke Token O, chờ cache hết hạn theo SLO
    -> Reject token đã revoked.

Test 5: Gửi token có sender binding nhưng không có proof
    -> Reject theo profile.
~~~

If Test 2 fails, the issue is typically **integrity of the audience policy** or missing RS checks, not necessarily a malformed token.

## 6. A02 — Refresh Tokens and Token Families Have Longer-Term Value

A **refresh token** is used to request new access tokens under a grant when permitted by the AS. If an attacker obtains a valid refresh token, they can attempt to mint **multiple access tokens** rather than abusing just a single short-lived token.

### 6.1. Assets to Protect

- **The refresh token value** held by the Client.
- **Token family/generation**, if the AS supports refresh token rotation.
- **Used, replaced, revoked, and expired states** at the AS.
- **Binding to Client, grant, subject, and sender**.
- **Reuse/replay detection rules** and family revocation procedures.

Rotation example:

~~~text
Client có RT1
  -> POST /token grant_type=refresh_token, RT1
AS cấp AT2 + RT2; RT1 không còn được dùng theo policy.

Attacker gửi lại RT1 sau đó:
  -> AS phát hiện reuse theo cơ chế rotation
  -> có thể thu hồi token family/grant theo policy.
~~~

**Rotation alone does not stop an attacker controlling an active legitimate session** or able to use the refresh token before the Client. It helps detect certain forms of replay; it requires consistent implementation and multi-instance coordination.

### 6.2. Risks and Protections Different from Access Tokens

| Risk | Why It Is Severe | Controls |
|---|---|---|
| RT appears in logs/token endpoint bodies. | Allows requesting new ATs repeatedly. | Redaction, TLS, log access controls. |
| SPA stores long-lived RT and suffers XSS. | Malicious scripts can hijack the session or perform refreshes. | XSS prevention, BFF, rotation/sender constraint per policy. |
| Multiple instances use the same RT1 after rotation. | Can trigger reuse detection and family revocation. | Single-flight, distributed coordination/CAS, atomic token bundle. |
| AS times out after consuming RT1. | Client does not know whether RT2 was issued. | AS-guided recovery; do not blindly retry RT1. |
| RT lacks absolute/inactivity lifetime. | Credential can persist longer than intended. | Lifetime policies and grant/session revocation. |
| Client secret is exposed alongside RT. | Attacker can satisfy both Client authentication and refresh grant. | Secret rotation, RT/grant revocation, investigation of issued tokens. |

According to [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), protecting refresh tokens against replay is an important requirement, especially for public clients issued refresh tokens; mechanisms include sender constraints and refresh token rotation per profile/policy.

## 7. A03 — Authorization Code, PKCE Verifier, State, and Nonce

These are **short-lived assets**, typically living only within a single authorization transaction, yet if tampered with they can lead to **unauthorized token issuance or session mix-up**.

| Value | Role | What Must Be Protected? |
|---|---|---|
| **Authorization code** | Value returned by AS to Client to exchange for access token; short-lived, single-use. | Prevent leakage via open redirects/logs; bind Client and redirect. |
| **PKCE `code_verifier`** | Temporary secret generated by Client for the code transaction. | Keep from code interceptors, do not log, do not share across transactions. |
| **`code_challenge`** | Value derived from verifier sent to AS during authorize. | Integrity of `S256` binding; not a secret like the verifier. |
| **`state`** | Binds the callback to the Client transaction that initiated it. | Random value and proper verification to prevent CSRF/transaction mix-up. |
| **OIDC `nonce`** | Binds ID token/authorization flow per OIDC profile. | Verify when required by profile; not an access token or PKCE. |
| **Redirect URI** | Target receiving the authorization response. | Register and exact-match per applicable rules; avoid open redirects. |

**PKCE is not Client authentication**, nor does it prevent replay of an already issued Bearer token if stolen. It protects **authorization code exchange**, a different boundary from introspection and API authorization.

### Integrity Tampering Scenario

A Client interacting with multiple ASs can suffer **authorization-server mix-up** if callbacks are not bound to the actual issuer. Issuer identification per [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) or an equivalent profile mechanism can be used. Do not send code/verifier to an untrusted token endpoint.

### Guarantees Needed

- Generate code verifier from CSPRNG; use **PKCE S256** per policy.
- Code is short-lived, single-use, bound to the right Client and redirect URI.
- Verify `state` when receiving the callback; do not skip just because redirects share a domain.
- Authorization responses must not be sent to an attacker domain.
- Do not record code/verifier/token responses in public telemetry.

## 8. A04 — Client Credentials, Keys, and Token-Issuance Authority

A Confidential Client such as `billing-worker` can be authenticated by the AS using:

- **client_secret_basic** or a supported client secret method;
- **private_key_jwt** with a protected private key;
- **mTLS** with certificate/private key and AS policy;
- Other client authentication methods permitted by the AS.

**A Client credential is not an access token.** If an attacker steals a client secret, they can attempt to request **new tokens** within the allowed Client/grant scope; if they steal an access token, they can attempt to call **APIs** immediately while the token remains valid.

### 8.1. Assessment by Client Type

| Environment | Common Classification | Protection Rules |
|---|---|---|
| SPA running JavaScript in browser | **Public client** | Do not hardcode secrets as confidential proof; Authorization Code + PKCE. |
| Widely distributed mobile/desktop | **Public client** in many models | Do not embed shared secrets; OS storage/PKCE/external browser per profile. |
| Server-controlled backend/BFF | Can be **confidential** | KMS/secret manager, runtime identity, rotation, TLS, and audit. |
| Service-to-service worker | Can be **confidential** | Narrow credential scope, Client authentication, and short token lifetime. |

**Do not treat a secret packaged inside a mobile binary or frontend bundle as a reliably confidential asset.** Anyone with a copy of the application can inspect or extract it.

### 8.2. Threats to A04

| Threat | Impact | Risk Mitigation |
|---|---|---|
| Secret leaked in Git or container image. | Attacker impersonates Client to request tokens. | Revoke/rotate credential, secret manager, scanning, and least privilege. |
| Private key exported or used without authorization. | Attacker creates Client assertions/proofs. | HSM/KMS, separated signing permissions, strong keys, audit, and rotation. |
| Tampering with Client registration/grant/scope. | Client is granted broader permissions than expected. | RBAC, change control, audit, policy testing. |
| Rotating secret while forgetting legacy jobs. | `invalid_client` errors, token-issuance disruption. | Inventory, canary, dual-secret overlap if AS supports it and no compromise occurred. |
| Rotating secret only after an incident. | Tokens already obtained by attacker may remain active. | Evaluate revoking access/refresh tokens/grants and caches. |

**Client secret rotation does not automatically render old access tokens inactive.** During an incident, both **the ability to request new tokens** and **already issued tokens** must be evaluated.

## 9. A05 — Resource Server Introspection Credentials

With opaque tokens, a Resource Server typically needs to call the AS **introspection endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). The AS must **authenticate and/or authorize** the caller so the endpoint does not become an arbitrary token-lookup oracle.

Example:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**The credential of `orders-rs` used to introspect is not necessarily the Client secret of `shopping-spa`**. The two credential types belong to two distinct roles and trust boundaries.

### 9.1. Consequences When A05 Is Exposed

Someone holding introspection credentials can:

- Call the AS to query the state of tokens they possess, within what the AS permits.
- Harvest metadata such as `scope`, `aud`, `sub`, `client_id`, `exp` if the AS discloses overly broad scope.
- Generate heavy query load, increasing AS/DB cost or causing DoS when rate limiting is absent.
- Exploit overly broad permission configurations to inspect tokens belonging to other RSs/tenants.

**An exposed introspection credential does not by itself enable an attacker to mint new access tokens** unless the same credential is permitted to execute other grants. Therefore, separate the **introspection caller identity** from Client registrations that hold broad token-issuance permissions.

### 9.2. Controls

- Store credentials **server-side** at the RS/gateway; never place them in SPAs/mobile apps.
- TLS, trusted AS URL, and certificate validation.
- **Dedicated identity per RS** or an authentication method with restricted permissions.
- AS checks which token types/audiences/metadata the caller is permitted to view.
- Rotation and revocation independent of application Client secrets used to request tokens.
- Rate limits, query auditing, brute-force protection, and no raw token logging.
- Test when RS credentials are invalidated: RS must **fail closed** rather than skipping introspection.

### 9.3. RS Credential Failure Does Not Prove a Token Is Invalid

If the AS returns HTTP 401/403 for introspection because `orders-rs` failed authentication, the conclusion is that **the RS was not verified by the AS for lookup permission**. It is **not** proof that the Client-presented token was revoked.

The RS must avoid both mistakes:

~~~text
Sai 1: introspection credential không hoạt động -> allow() để giữ uptime.
Sai 2: introspection 401 do credential RS sai -> coi mọi access token inactive.
~~~

Instead, classify it as an **authorization dependency failure**, use unexpired verified cache per policy, or reject with an appropriate dependency error, commonly HTTP 503. This is an **Integrity + Availability** requirement for access-control decisions.

## 10. A06 — Token Store and Lookup Keys Are Core AS Security Assets

In a stateful opaque-token architecture, the AS may store:

- Lookup key or **digest/HMAC derived from the raw token**;
- `client_id`, subject/grant, issuer, tenant;
- `scope`, `audience`, `issued_at`, `expires_at`, `not_before`;
- `revoked_at`, grant/session generation;
- Sender-binding metadata such as certificate thumbprints or DPoP keys when supported.

### 10.1. Record Modification Permission Affects Authorization

If an attacker alters `revoked_at` from a timestamp to null, a previously revoked token can **appear active again**. If scope is changed from `orders:read` to `orders:read orders:cancel`, the RS may be given overly broad permission metadata by the AS.

Therefore, for the token store, **Integrity is critical**: only approved AS components may create, modify, or revoke tokens. Improper DB write privileges can be more dangerous than DB read privileges in several threat scenarios.

| Unauthorized Action | Impact on Assets |
|---|---|
| Reading raw access tokens if AS stores plaintext. | Exposes credentials usable at the RS. |
| Reading subject, scope, tenant, grant. | Exposes user and organizational metadata. |
| Setting `revoked_at=NULL` on a revoked token. | Can **restore permissions** without authorization. |
| Extending `expires_at`. | Extends the token abuse window. |
| Altering audience or scope. | Expands RSs/endpoints that may accept the token. |
| Deleting many active records. | Causes verification errors, impacting availability. |
| Altering a token's lookup digest. | Corrupts token–metadata mapping, causing errors or wrong grants. |

### 10.2. Storing Digests Instead of Raw Tokens

A design may use:

~~~text
rawOpaqueToken = Base64URL(CSPRNG.randomBytes(32))
lookupDigest = HMAC_SHA256(
    serverLookupKey,
    "oauth2:access-token:v1:" || rawOpaqueToken
)

Database stores:
    lookup_key_version
    lookup_digest
    token metadata
~~~

This is **architectural pseudocode**, not specific language syntax. If raw tokens have sufficient random entropy, SHA-256 can also serve as a lookup digest; **HMAC adds an extra protection layer** when the secret key is kept in the AS/KMS. HMAC does not fix weak predictable tokens and does not block someone who already holds the raw token.

**Storing digests does not render metadata non-sensitive.** Subject, tenant, scope, audience, and issuance logs must still have restricted access.

### 10.3. HMAC Key Rotation Is an Availability Risk If Poorly Designed

If only `HMAC(key_v1, rawToken)` exists in the DB and the AS drops `key_v1` before old tokens expire, the AS **cannot compute the corresponding digest** to look up old tokens using `key_v2`.

Key versioning, old-key retention windows bounded by token lifetime, or planned revocation/reissuance are needed. Never share a single HMAC key across all environments/tenants without evaluated boundaries.

### 10.4. Token Issuance Must Commit Before Response

~~~mermaid
flowchart TD
    A["AS xác thực grant và quyền"] --> B["Sinh token khó đoán"]
    B --> C["Tính lookup digest và metadata"]
    C --> D["Ghi token record trong transaction"]
    D --> E{"COMMIT thành công?"}
    E -->|"Không"| F["Không trả token như đã phát hành"]
    E -->|"Có"| G["Trả opaque token tới Client"]
    G --> H["RS có thể introspect trạng thái đã ghi"]
~~~

If the token reaches the Client before the record is persisted, the RS may unexpectedly reject it. If the AS has slow read replicas, **read-after-write consistency** after issuance and propagation after revocation must also be considered.

### 10.5. Database Restore Can Resurrect Revoked Permissions

~~~text
10:00  Backup chứa Token A đang active.
10:05  AS thu hồi Token A trên primary.
10:10  Khôi phục DB từ backup 10:00 mà không replay revocation.
10:11  Token A có thể lại được coi active.
~~~

**Backup integrity/freshness**, WAL/PITR procedures, revocation logs, grant versions, or broad invalidation mechanisms must be protected when state data is lost. **Disaster recovery of the token store is an authorization integrity issue**, not merely getting a database running again.

## 11. A07 — Grant, Consent, Session, and Revocation State

An access token does not exist outside its context. It may depend on:

- A registered and active Client;
- An authenticated/authorizing user/subject;
- Still-valid grant and consent;
- Appropriate session, tenant, entitlement, and policies;
- The token not having been revoked by the AS or expired;
- The refresh-token family not being flagged for reuse/compromise.

These states are **decision-making assets**. If an attacker changes consent to `payments:refund` or reverses a revoked state, the consequence can resemble editing metadata directly on the token.

### 11.1. Revoking a Grant and All Related Tokens

Suppose a user requests disconnecting a Client's access. If the AS only deletes the session cookie without **enforcing a token/grant invalidation policy**, active access tokens may still be usable until expiration.

The threat model must define:

1. Does **logout** revoke access tokens or only terminate the Client session?
2. Which token types/related grants does the **RFC 7009 revocation endpoint** affect?
3. On password change or detected compromise, are refresh tokens/grants forcibly revoked?
4. When scope/consent changes, do issued tokens remain valid by snapshot or must they be invalidated immediately?
5. How long is the window between AS commit and RS observing the revocation?

No single policy fits all systems; **the consequences of stale state** must be documented in security requirements and SLOs.

### 11.2. Race Condition Between Issuance and Revocation

Example:

~~~text
T1: AS bắt đầu revoke grant G.
T2: AS đang issue token mới theo grant G.
T1: UPDATE các token hiện có thành revoked.
T2: COMMIT token mới sau truy vấn cập nhật.
=> Một token mới có thể vẫn active dù grant vừa bị thu hồi.
~~~

Proper transactions/versioning/locking or generation checks are needed so issuance and revocation do not produce unintended outcomes. Do not assume a single batch UPDATE statement resolves every race condition.

### 11.3. Accountability

Security Operations needs to know:

- Who requested token issuance/revocation;
- Which Client/subject/grant/issuer was involved;
- When state changed and whether invalidation events occurred;
- Which RSs, scopes, and audiences were affected;
- Which tokens the AS recorded as issued during a suspected abuse window.

This information should use **internal IDs/correlation IDs**, without copying raw Bearer/refresh tokens into incident reports.

## 12. A08 — Scope, Audience, Issuer, and Route Policies Are Integrity Assets

Names like `orders:read` and `orders-api` themselves are usually not secrets. However, **permission to alter them at the AS/RS** can lead to unauthorized data access.

| Policy Asset | What Happens If Wrong? | Primary Control |
|---|---|---|
| **Trusted issuer/AS** | RS queries/accepts metadata from a fake AS or different environment. | Issuer allowlist, TLS, trusted endpoint configuration. |
| **Audience mapping** | Token intended for API A is accepted by API B. | Exact match or explicit AS–RS mapping. |
| **Scope catalog** | Sensitive endpoint treated as requiring only a read scope. | Policy as code, review, integration tests. |
| **Client grant/registration** | Public Client granted overly broad workload permissions. | Grant allowlist, Client auth, registration change control. |
| **Resource indicator** | Client issued token for an API it has no permission for. | AS validates resource per RFC 8707 when supported. |
| **Route-to-RS mapping** | Gateway verifies the audience of the wrong backend. | Route-specific policy and preventing gateway bypass. |
| **Tenant/object policy** | Token has valid scope but reads someone else's data. | Server-side authorization, isolation, and IDOR/BOLA tests. |

### 12.1. Do Not Confuse Public `client_id` with Client Authentication Evidence

`client_id` is just an identifier. An SPA that knows `client_id=shopping-spa` cannot hold a static client secret like a backend. The AS must use appropriate **grants/redirects/PKCE**, not rely on secrets hardcoded in bundles.

### 12.2. The AS Determines Audience, Not Client Headers

Example of a Client requesting a token per [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

`resource` is a **request**, not a self-granted permission. The AS determines the actual issued audience metadata according to Client/grant/policy. The RS trusts audience only from introspection results or a protected verification contract.

Do not trust:

~~~http
X-Audience: payments-api
X-Scopes: payments:refund
X-User: admin
~~~

sent by the Client as proof of authorization.

### 12.3. Protecting Against Cross-Resource Replay

A token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

must be rejected by `payments-api` **even when `active:true`**. If an RS only checks `active` and permits any token from the same AS, the system is vulnerable to token substitution across APIs with distinct boundaries.

**Audience restriction does not prevent replay at the intended audience.** If an `orders-api` Bearer token is exposed, an attacker can try using it at `orders-api`; when higher assurance is required, use sender constraints such as mTLS-bound tokens [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) or DPoP [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449).

### 12.4. Policy Changes Are Security Events

When changing required scopes for an endpoint or target audiences on a gateway, you need:

- Code/config review by owners;
- Separation of dev/staging/prod environments;
- Testing of the new policy and previously issued tokens;
- Auditing who changed it, why, and when;
- Invalidating authorization decision caches if policy versions differ;
- Controlled rollback, avoiding restoration of dangerous configurations.

Do not treat a YAML file containing audiences/scopes as “non-sensitive” just because it holds no passwords; it is an **Integrity** asset.

## 13. A09 — Introspection Responses and RS Caches

Per RFC 7662, the AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**`active` is a required field and must be a Boolean**. The remaining metadata fields are optional/restricted by the AS depending on the caller and token profile.

### 13.1. Why Is the Response a Critical Asset?

The RS can use that data to decide **access to sensitive data**. If an attacker forges a response:

~~~json
{
  "active": true,
  "scope": "payments:refund",
  "aud": ["payments-api"]
}
~~~

and the RS trusts it, the attacker can cause the API to grant unintended access. Therefore, **the integrity of the AS–RS channel, endpoint, AS identity, and JSON parser** are core security assets.

### 13.2. Do Not Treat HTTP 200 as Proof of an Active Token

The AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

When a token does not exist, is expired, is revoked, or the AS is not permitted to disclose information to the caller, **`active:false`** is a valid conclusion. **HTTP 200 only means the HTTP/introspection request succeeded**; it does not mean the Bearer token is valid.

Conversely, **AS timeouts/5xx/401 due to bad RS credentials** represent an **unverified** state and must not be turned into `active:true` or a verified `active:false` conclusion.

### 13.3. Trust Metadata Only in the Right Context

| Question the RS Must Answer | Reason |
|---|---|
| Which AS/issuer issued the token? | Avoid accepting metadata from another trust domain. |
| Which introspection caller is permitted to view metadata? | Do not expose token info of other RSs/tenants. |
| Does the `active:true` token have `aud` matching the target API? | Prevent cross-API replay. |
| Is the scope sufficient for the endpoint? | Prevent unauthorized operations. |
| Are `exp`, `nbf` (if present), and binding still valid? | Block tokens with invalid timing/sender. |
| Does the subject have permission on this object/tenant? | Prevent BOLA/IDOR on actual data. |

**Absence of `aud` in the response does not by default mean the token is accepted at every API**. If audience is mandatory, the RS needs an alternative trusted verification source or must reject.

### 13.4. Active Cache Is an Asset with Bounded Freshness

Suppose an RS caches `active:true` for 30 seconds. The AS revokes the token after 5 seconds. Even though the AS recorded `revoked_at`, the RS may still accept the token for the **remaining ~25 seconds** if the system does not invalidate early.

~~~text
cacheTTL = min(configuredMaxTTL, max(0, exp - nowUnixSeconds))
~~~

TTL must be finite; caches must not accept tokens past expiration. If the AS does not return `exp`, policy requires a finite TTL and a reliable source of token age.

### 13.5. Cache Keys Must Match Boundaries

Do not share one global `active:true` cache across all RSs without accounting for **issuer, audience, RS caller, tenant, or policy**. The AS may return different metadata depending on the caller, so cached results for `orders-api` do not automatically apply to `payments-api`.

Do not put raw Bearer tokens into cache keys visible in logs/metrics. Use protected derived keys and unambiguous namespace encoding.

**Authorization decision caches** (allowing specific objects) are even more sensitive than metadata caches: if `allow(user-42, order-123)` is stored, it must be bound to action, object, tenant, policy version, and change state. Do not reuse stale allow decisions after permissions have been removed merely because the token is still active.

## 14. A10 — Business Data and Operations Are the Ultimate Target

An OAuth threat model should not stop at “protecting tokens”. Attackers usually want to access or alter **the data/resources the token grants access to**.

Example in a retail system:

| Business Asset | Impact If C Is Broken | Impact If I Is Broken | Impact If A Is Broken |
|---|---|---|---|
| **Customer profiles** | PII, address, purchase history leakage. | Wrong identity, altered delivery rights. | Inability to access needed information. |
| **Orders** | Leakage of history, prices, customers. | Unauthorized order cancellation/modification, fraud. | Fulfillment processing disruption. |
| **Payments and refunds** | Transaction data leakage. | Duplicate payments, refund to wrong account. | Legitimate transactions fail to process. |
| **Inventory** | Business intelligence disclosure. | Corrupt inventory levels, causing overselling. | Unable to evaluate order fulfillment capacity. |
| **Administrative permissions** | Disclosure of permission lists and users. | Self-privilege escalation, policy tampering. | Unable to administer or revoke permissions. |

A Bearer token with `aud=["orders-api"]`, `scope="orders:read"` can still cause data leakage if `orders-api` **does not check which user/tenant owns the order**.

### 14.1. Three Essential Decision Layers

~~~text
Layer 1 — Token validity:
    AS có công nhận token đang active không?

Layer 2 — API authorization:
    Token có đúng audience và đủ scope cho endpoint không?

Layer 3 — Object/business authorization:
    Chủ thể/Client có quyền với order-123, payment-456,
    tenant-A và hành động cụ thể không?
~~~

Some APIs also require risk checks, multi-level approvals, quotas, step-up authentication, idempotency, or transaction guards.

**Having the right scope does not mean having the right object.** Nor does `payments:refund` automatically allow refunding any amount in any state.

### 14.2. Business Asset Owners Must Participate in Threat Modeling

The Identity team can protect token issuance/introspection, yet only the **business team** knows rules such as:

- Refunds must not exceed the amount paid;
- Users may only view orders belonging to their own account/tenant;
- An already refunded transaction cannot be refunded a second time;
- A support role must not see full payment details;
- High-risk actions require additional approval.

Hence, the asset register must record both **business owner** and **security owner**, rather than assigning all responsibility to the OAuth team.

## 15. A11 — Sender-Constrained Token Keys and Proofs

**Audience restriction** helps prevent API A's token from being used at API B. It **does not by itself stop** a Bearer token from being replayed at API A itself if the token value leaks.

When mitigating this risk is required, **sender-constrained access tokens** can be used.

### 15.1. mTLS Certificate-Bound Access Tokens

Per [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), the AS can issue tokens bound to a Client's mTLS certificate. The RS must verify that the token presenter possesses the corresponding TLS certificate/evidence.

**Assets to protect:**

- Client private key;
- Certificates/chains and trust configuration;
- Thumbprint/binding metadata in AS token state or introspection;
- mTLS authentication result at the gateway/RS;
- Channel protecting forwarding of certificate information if TLS terminates before the backend.

An `X-Client-Cert` header arriving from the Internet is **not cryptographic evidence** unless the gateway authenticates and prevents spoofing. A token with a valid `cnf` where the RS ignores binding checks can still be abused like a plain Bearer token.

### 15.2. DPoP-Bound Access Tokens

Per [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), the Client uses a private key to sign a DPoP proof; the access token is bound to the public key thumbprint. The RS must verify applicable properties:

| Asset / Field | Must Ensure |
|---|---|
| **DPoP private key** | Not exported or abused to sign unauthorized proofs. |
| **Public key/thumbprint `cnf.jkt`** | Token and proof must be bound to the same key. |
| **`htm`, `htu`** | Proof applies to the exact HTTP method/URI per profile. |
| **`iat`** | Proof falls within the acceptable time window. |
| **`jti` replay cache** | Old proofs replayed within the window must be rejected. |
| **`ath`** | Resource request proof binds to the presented access token. |
| **Nonce if required** | Client satisfies challenge controlled by AS/RS. |

**DPoP does not eliminate all risks when the Client environment is compromised.** An attacker may not be able to export the private key yet still control the app to use the key for signing. Combine it with XSS/malware prevention, narrow scope/audience, expiry, revocation, and object policies.

### 15.3. Sender Binding Does Not Replace API Authorization

Even with a valid proof, the RS still needs:

~~~text
active == true
AND trusted_issuer
AND audience == expected_resource
AND required_scopes_satisfied
AND sender_proof_valid
AND object_tenant_permission_granted
~~~

An attacker holding a valid DPoP/Client key with an `orders-api` audience token **must not be permitted** at `payments-api`. **Proof of possession and audience protect two orthogonal dimensions**.

## 16. A12 — Trust Anchors, Configuration, and Configuration Supply Chain

The following values may not be secrets, yet their integrity must be strictly protected:

- Issuer and introspection/token endpoint URIs used by RS/Client;
- TLS trust store, certificate validation, list of trusted ASs;
- Client registrations, grant types, allowed redirect URIs, and resource lists;
- Audience IDs of each RS, gateway route mappings, and scope catalogs;
- Policy cache TTL, sender-binding requirements, and fail-open/fail-closed flags;
- Key references (KMS secret version, mTLS key, HMAC key version);
- CI/CD configurations, feature flags, and deployment manifests.

### 16.1. Changing the Introspection URL Can Break the Entire Boundary

If an RS constructs the introspection URL from a token, request parameter, or Client header:

~~~text
introspectionEndpoint = request.headers["X-AS-URL"]
~~~

an attacker can trick the RS into sending Bearer tokens and introspection credentials to an untrusted destination. **Endpoints must come from trusted configuration tied to approved issuers/tenants/ASs**, with TLS verification.

### 16.2. Do Not Enable Fail-Open to “Fix” Outages

A configuration:

~~~yaml
# Ví dụ cấu hình NGUY HIỂM
authorization:
  skipIntrospectionWhenASUnavailable: true
~~~

can cause the system to authorize tokens **without valid evidence** during AS failures. This is an **Integrity** change, not merely Availability.

Instead of failing open, design bounded caching, high availability, bounded timeouts/retries, rate-limit coordination, circuit breakers, and dependency error reporting when verification is impossible.

### 16.3. Policy as Code Requires Testing

Changing audience `orders-api` to `*"` or prefix matching `orders-api*` can expand access to other APIs. Check:

- Exact audience matching or explicit trusted mapping.
- Exact scope-token matching, not substring matching.
- Policy update rights restricted to owners and peer-reviewed.
- Staging/dev/prod tests reject cross-environment tokens.
- Security regressions when adding new routes/APIs.
- Auditing policy changers and controlled rollbacks.

## 17. A13 — Logs, Metrics, Traces, and Security Events

Logs are both an **investigation asset** and a potential **credential leak source** if uncontrolled.

### 17.1. What Should Be in Audit Logs

| Data | Investigation Value | What Must Be Restricted? |
|---|---|---|
| Correlation/request ID | Links issuance–introspection–API–revoke chain. | Do not use IDs as credentials. |
| Client ID/issuer | Identifies token requester and AS domain. | Restrict metadata viewing permissions. |
| Token internal ID/derived fingerprint | Correlates events for a single token. | Do not log raw tokens; manage retention and keys if using HMAC. |
| Scope/audience category | Analyzes abused permissions. | Do not copy unnecessary PII/grant payloads. |
| Result code and reason class | Distinguishes `invalid_client`, `invalid_grant`, `invalid_token`, `insufficient_scope`, `unavailable`. | Do not expose verification details to external callers. |
| Issued/revoked/cache timings | Measures lifetime and propagation lag. | Synchronize clocks / mark data sources. |
| Deployment/policy version | Correlates config changes. | Control write permissions / audit trail. |

### 17.2. Strictly Avoid Credentials in Telemetry

Values that require redaction and restricted collection:

- Raw opaque access tokens, refresh tokens;
- Client secrets and RS introspection credentials;
- DPoP/mTLS private keys or sensitive Client assertions;
- Authorization codes, PKCE code verifiers;
- `Authorization` headers, introspection form bodies, token endpoint form bodies;
- URLs containing tokens or session secrets;
- Full JSON responses containing user metadata beyond what is needed.

**A broadly readable logging system can become a higher-value attack path than the token store database.** Check proxy configurations, tracing middleware, and HTTP debugging at both the AS and RS.

### 17.3. Audit Trail Integrity

If an attacker can delete or alter logs:

- Unauthorized token issuance can be hidden;
- Tokens issued during client secret exposure cannot be identified;
- Revocation lag or bypassed requests cannot be measured;
- Incident response may misjudge scope.

Require append-only/WORM write permissions where appropriate, retention, integrity protection, managed clocks, alerts on broken log pipelines, and evidence retrieval procedures.

## 18. A14 — Backups, Snapshots, and Deployment Artifacts

A backup may contain:

- Uncleaned token state;
- Grants, subjects, permission metadata, and tenants;
- Secret/key versions if poorly managed;
- Audit logs and user activity traces;
- Issuer, audience, and policy configurations at backup time.

### 18.1. Protecting Confidentiality

- Encrypt data at rest/backups and use TLS in transit;
- Separate restore, read, and delete privileges;
- Do not mix production secrets into development environments;
- Enforce retention policies, purge old data, and audit backup access;
- Avoid snapshots containing raw Bearer/refresh tokens when unnecessary.

### 18.2. Protecting Integrity/Freshness on Restore

**DR testing must include scenarios where tokens/grants were revoked after the snapshot timestamp.** If restoring makes old records active, replay logs/transactions, use PITR, or apply safe invalidation policies to affected tokens.

Rolling back an application to old code/config can also **reintroduce weak policies** such as accepting wildcard audiences. Backups and artifacts must therefore be treated as Integrity assets, not merely Availability assets.

## 19. A15 — Availability of the Authorization Server and Verification Path

When the RS must introspect opaque tokens, the availability of the AS/token store/network becomes a **direct API dependency**. Attackers can target the introspection endpoint with high-volume queries or random token guesses.

### 19.1. Availability Must Not Be Traded for Bypass

| Condition | Correct Decision |
|---|---|
| AS returns HTTP 200 `active:true` with valid metadata. | RS checks audience/scope/expiry/object before allowing. |
| AS returns HTTP 200 `active:false`. | Token is inactive; RS usually returns 401 `invalid_token`. |
| AS timeout or DB outage. | No fresh evidence; use unexpired cache per policy or fail closed. |
| AS rejects RS introspection credential. | System authentication error; do not mark all tokens inactive or skip checks. |
| AS overloaded by token lookup brute-force. | Rate limits, quotas, retry/backoff, capacity; do not allow unverified tokens. |
| RS cache expires while AS is down. | Do not use stale cache indefinitely just to maintain uptime. |

**Failing closed** protects decision integrity but may reduce availability. The threat model must explicitly state this trade-off and design HA, approved caching, connection pooling, bounded retries, and circuit breakers.

### 19.2. Availability Metrics to Measure

- Token endpoint/introspection p95/p99 latency;
- RS caller auth failures, timeouts, and HTTP 429/5xx;
- DB read-after-write and replica lag;
- Rate limits and cache hit ratio per RS;
- Cache TTL vs. expiration, invalidation state;
- Count of fail-closed requests and API impact;
- Rate at which revoked tokens are still accepted during the cache window.

**Do not confuse “RS returned 503 due to AS outage” with “token was revoked”**. Clients should not mass-refresh tokens just because the verification service has an outage.

## 20. Marking Trust Boundaries Before Enumerating Attacks

A **trust boundary** is where data crosses from a less-trusted domain into a domain granted greater control. Whenever a credential or metadata crosses a boundary, the system must determine **who authenticates the sender, who verifies integrity, and who owns authorization**.

### 20.1. Critical Boundaries

| Boundary | Data Crossing | What the Receiver Must Protect |
|---|---|---|
| **Browser/mobile → AS authorize** | Client ID, redirect URI, state, code challenge, resource/scope request. | Do not trust self-asserted Client permissions; prevent redirect/code interception; validate grant/PKCE. |
| **Browser/mobile → token endpoint** | Authorization code + verifier or valid grant. | Code binding, token endpoint security, Client authentication when required. |
| **Backend Client → AS token endpoint** | Confidential credential, grant, scope/resource. | TLS, secret storage, client registration/policy. |
| **AS → Client** | Access token, refresh token, TTL, scope. | Protected transport, `no-store` where appropriate, no credential logging. |
| **Client → RS/gateway** | Bearer access token and API request. | Token validation, audience/scope, sender proof if any, object auth. |
| **RS → AS introspection** | Raw token, RS caller credential. | Trusted AS endpoint, TLS, caller authorization, metadata minimization. |
| **AS → token database** | Digest lookup, scope/audience/state. | DB RBAC, atomic transactions, integrity, consistency, key separation. |
| **Gateway → backend** | Authenticated identity/authorization context or token. | Do not trust external headers; prevent bypass and spoofing; right target audience. |
| **AS/RS → logging/analytics** | IDs, errors, event metadata. | Redaction, retention, access control, log integrity. |
| **DB → backup/DR** | Snapshot state, grant/consent, audit. | Encryption, integrity, revocation replay, restore testing. |

### 20.2. Trust Boundary Diagram

~~~mermaid
flowchart TD
    subgraph Untrusted["Thiết bị / vùng Client không tin cậy hoàn toàn"]
        UI["SPA / Mobile / Browser"]
    end
    subgraph ControlledClient["Môi trường backend Client được kiểm soát"]
        BFF["BFF / Confidential Client"]
    end
    subgraph IdentityDomain["Miền Authorization Server"]
        AS["Token endpoint + Introspection"]
        Store[("Token State + Grant DB")]
        Keys["KMS / Secret Manager"]
        AS --> Store
        AS --> Keys
    end
    subgraph ResourceDomain["Miền Resource Server"]
        Gate["API Gateway"]
        API["orders-api / payments-api"]
        Policy["AuthZ policy / cache"]
        Data[("Dữ liệu nghiệp vụ")]
        Gate --> API
        API --> Policy
        API --> Data
    end
    UI -->|"Authorization Code / Token request"| AS
    UI -->|"Bearer token / session request"| Gate
    BFF -->|"Confidential Client auth"| AS
    BFF -->|"Bearer token"| Gate
    API -->|"Introspection caller auth"| AS
~~~

Even a **controlled backend domain** is not unconditionally trustworthy: it requires least privilege, secret management, auditing, hardening, and internal spoofing checks. Boundaries are drawn to decide **where controls belong**, not to declare internal zones completely safe.

### 20.3. Example of an Asset Crossing Multiple Boundaries

A raw access token may:

1. Be created at the AS;
2. Be returned to the BFF over TLS;
3. Be temporarily stored in the BFF's token cache;
4. Be sent to the gateway/RS in the Authorization header;
5. Be presented by the RS to AS introspection;
6. Never appear in logs/traces or unnecessary backups.

If any component **writes the raw token to a broadly accessible log system**, the confidentiality of A01 can be broken even if the AS token store is highly secure.

## 21. Using STRIDE to Map Assets to Threat Categories

**STRIDE** is a way to categorize attack scenarios, not an automated checklist proving system security.

| STRIDE | Question to Ask | Examples and Affected Assets |
|---|---|---|
| **S — Spoofing** | Who can impersonate Client/AS/RS? | Exposed client secret A04; altered AS URL A12; fake RS introspection caller A05. |
| **T — Tampering** | Who can alter authorization-decision data? | Altering scope/audience A08, `revoked_at`/grant A06–A07, cache `active` A09. |
| **R — Repudiation** | Who can deny actions? | Logs lacking integrity A13, inability to trace issued/revoked grants. |
| **I — Information Disclosure** | Which credentials/PII are read without authorization? | Bearer token A01, refresh token A02, introspection metadata A09, order data A10. |
| **D — Denial of Service** | Which security dependencies can be crippled? | Introspection/token DB A15, broken rate limits, botched RS credential rotation A05. |
| **E — Elevation of Privilege** | How can privileges be escalated? | RS skipping audience/scope A08, altering grant/policy A07, BOLA at business API A10. |

**Proper usage:** Pick a specific asset, identify the boundary, state how an attacker achieves the goal, consequences, preconditions, existing controls, and verification tests. Do not simply write “STRIDE: Tampering” and consider it a threat model.

### 21.1. Threat Scenario Recording Template

~~~yaml
# Ví dụ threat register, không chứa dữ liệu sản xuất
threat_id: T-004
asset_ids: [A01, A08, A10]
trust_boundary: Client_to_payments_RS
actor: attacker_holds_stolen_orders_token
precondition: token_active_and_bearer
attack: replay_token_to_payments_API
impact: unauthorized_access_if_audience_not_checked
current_controls:
  - trusted_introspection
  - exact_audience_match
  - endpoint_scope_check
  - object_tenant_authorization
verification:
  - test_stolen_orders_token_rejected_by_payments_API
owner: Payments_API_team
status: mitigated_pending_regression_test
~~~

The `status` line describes a **hypothetical example status**, not a conclusion about a deployed system. In practice, every risk must have an owner, completion criteria, and evidence from real tests/monitoring.

## 22. Prioritizing Asset Protection by Impact and Exploitability

Not every asset carries the same risk level. For example:

- An exposed **`orders:read` access token** may disclose order data within a certain scope.
- An exposed **refresh token** may allow an attacker to keep requesting many access tokens.
- An exposed **client secret for a `payments:refund` workload** may enable minting new tokens with high-risk permissions.
- An **RS policy accepting any audience** can open a vulnerability class for multiple Clients/tokens.
- Compromised **AS database write permission** can affect the state of bulk tokens/grants.

### 22.1. Qualitative Assessment Model

A simple approach is scoring **Likelihood (L)** and **Impact (I)** on a 1–3 scale. This is an **example methodology**, not a mandatory security rating standard.

| Level | Likelihood | Impact |
|---|---|---|
| **1 — Low** | Requires unlikely conditions or rare access privileges. | Small scope, easy recovery, no sensitive data touched. |
| **2 — Medium** | Some feasible conditions exist, attack surface exists. | Affects a single Client/RS or group of users. |
| **3 — High** | Easily exploitable surface or signs of compromise exist. | Loss of access/mass data, fraud, long-lived credential leak. |

**Preliminary priority score = L × I**, then adjusted by detectability, blast radius, dependencies, and regulatory obligations. This is a **discussion aid**, not a formula asserting objective risk without threat intelligence and operational evidence.

### 22.2. Example Prioritization Matrix

| Hypothetical Scenario | Assets | L | I | Score | Priority Action |
|---|---|---|---|---:|---|
| SPA logs raw access token to analytics. | A01, A13 | 3 | 2 | **6** | Redact logs, restrict read permissions, revoke at-risk tokens. |
| `payments-api` skips audience during introspection. | A08, A09, A10 | 2 | 3 | **6** | Enforce exact audience, regression test gateway/RS. |
| AS database grants introspection worker UPDATE scope privilege. | A06, A08 | 2 | 3 | **6** | DB least privilege, audit, restrict write access. |
| A BFF worker accidentally uses an already rotated refresh token. | A02 | 2 | 2 | **4** | Single-flight/CAS, recovery, reuse detection. |
| RS introspection lacks timeout/circuit breaker. | A15 | 2 | 2 | **4** | SLO, timeout, bounded retry, and HA. |
| Old backup restores revoked token to active. | A06, A07, A14 | 1 | 3 | **3** | PITR/revocation replay, DR testing, and invalidation policy. |

These scores **merely illustrate how to prioritize work in a workshop**. A low-likelihood scenario with catastrophic impact may still warrant high priority per organizational policy.

### 22.3. Prioritizing Along Harm Chains

A good asset register traces the **consequence path**:

~~~text
Attacker đánh cắp Client secret
  -> Xin opaque access token mới từ AS
  -> Token còn active, aud=payments-api, scope=payments:refund
  -> RS thiếu business approval hoặc idempotency
  -> Refund trái phép / gây thiệt hại tài chính
~~~

From this chain, controls must be placed across **multiple layers**: secret manager/rotation, narrow Client authorization, token issuance auditing, audience/scope checks, business approvals, idempotency, and revocation mechanisms.

Merely “increasing client secret length” without controlling log exposure, scopes, or refund permissions leaves the attack chain unresolved.

## 23. Three End-to-End Attack Scenarios

### 23.1. Scenario A — Exposed Access Token Replayed at the Intended Audience

**Threatened assets:** A01, A09, A10.

**Assumption:** `shopping-spa` holds Token O for `orders-api`, `scope=orders:read`. A malicious script via XSS reads the Bearer token.

~~~mermaid
sequenceDiagram
    autonumber
    participant Victim as SPA người dùng hợp lệ
    participant Attacker as Attacker
    participant RS as orders-api
    participant AS as Authorization Server

    Victim-->>Attacker: Token O bị lộ qua XSS/log
    Attacker->>RS: GET /orders/123 với Bearer Token O
    RS->>AS: Introspection Token O
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS->>RS: Audience/scope đúng, kiểm tra quyền object
    RS-->>Attacker: Có thể trả dữ liệu nếu object thuộc quyền và không có sender binding
~~~

**Observation:** Audience restriction and `active:true` alone **are not enough to stop same-audience replay**.

**Priority protections:** reduce token exposure in SPAs (BFF when appropriate), XSS prevention, short TTL, revoke on suspected leak, mTLS/DPoP sender-constrained tokens if possible, object authorization, anomaly auditing.

**Test:** After revoking Token O, the RS must reject it within the approved SLO; Token O sent to `payments-api` must be rejected for wrong audience.

### 23.2. Scenario B — RS Introspection Credential Exposed

**Threatened assets:** A05, A09, A13, A15.

**Assumption:** `orders-rs` credentials appear in CI logs. An attacker tries calling introspection with many different tokens.

**Possible impacts:**

- Reading token metadata within what the caller is allowed to query;
- Exposing subject/Client/scope if the AS returns overly broad fields;
- Probing abnormal token state;
- Overloading the introspection token DB.

**Controls:** rotate/revoke RS credentials, isolate narrow RS caller permissions, mTLS/`private_key_jwt` where appropriate, rate limits, metadata minimization, redaction, and auditing.

**Test:** Use `orders-rs` credentials to try introspecting a `payments-api`-only token; the AS must not disclose unauthorized metadata. After revoking the credential, the AS rejects the caller and `orders-api` does not bypass introspection.

### 23.3. Scenario C — Attacker Modifies AS Metadata or Policy

**Threatened assets:** A06, A07, A08, A09, A10.

**Assumption:** a database role for the introspection service was granted UPDATE permission on `scope_text` and `revoked_at`.

~~~text
Before:
  token A revoked_at = 10:05
  token A scope      = orders:read

Unauthorized change:
  token A revoked_at = null
  token A scope      = orders:read orders:cancel

After:
  AS introspection có thể trả active=true và scope rộng hơn
  nếu không có kiểm soát integrity bổ sung.
~~~

**Controls:** least-privilege DB roles, separating issuance/introspection/revocation permissions, immutable audit/outbox, policy review, DB monitoring, and testing backup restores so revoked tokens do not resurrect.

**Test:** The DB account used only for introspection **cannot modify** token state; any scope/revocation change through valid admin paths is audited, authorized, and has a cache invalidation strategy.

## 24. Multi-Layer Control Matrix by Asset

| Asset | Prevention | Detection | Response / Recovery |
|---|---|---|---|
| **A01 Access token** | TLS, no logs, scope/audience/TTL, sender constraint. | Token anomalies, 401 wrong audience, abnormal token use. | Revoke token/grant, invalidate cache where available, investigate leak source. |
| **A02 Refresh token** | Protected storage, rotation/sender binding, lifetime. | Reuse detection, refresh failure patterns. | Revoke family/grant, reauthorize, and secure Client. |
| **A03 Code/PKCE** | S256, exact redirect, state/issuer binding. | `invalid_grant`, PKCE mismatch, redirect abuse. | Block invalid Client/redirect, investigate flow and fix. |
| **A04 Client credential** | KMS, RBAC, secret rotation, no frontend placement. | `invalid_client` spikes, unexpected issuance. | Revoke/rotate secret, evaluate issued tokens. |
| **A05 RS introspection credential** | Caller authorization, TLS, secret manager. | Introspection auth failures, query spikes. | Revoke/rotate credential, fail closed, restore RS. |
| **A06 Token store** | HMAC digest, DB RBAC, transactions, encryption. | DB audits, suspicious updates, integrity checks. | Restore/repair proper revocation state, rotate keys if needed. |
| **A07 Grant/revocation** | Approvals, transactions/versions, policy. | Revocation lag, unusual grant updates. | Revoke affected grants, reconcile state and caches. |
| **A08 Audience/scope/issuer policy** | Exact match, policy review, config integrity. | Wrong-audience metrics, policy drift. | Safe rollback, revoke tokens if policy opened access. |
| **A09 Introspection/cache** | AS authenticity, TTL bounded by exp, caller isolation. | Cache lag, mismatches, schema errors. | Invalidate cache, fail closed when evidence is missing. |
| **A10 Business data** | Object authorization, least privilege, idempotency. | BOLA/IDOR detection, operation audits. | Isolate user/Client, investigate, recover transactions. |
| **A11 Sender keys** | Secure key handling, proper proof validation. | DPoP replay, mTLS thumbprint mismatch. | Rotate key/rebind token, revoke compromised tokens. |
| **A12 Configuration** | Code review, signed/configured deployment, RBAC. | Drift detection, unauthorized config changes. | Restore trusted policy, regression tests. |
| **A13 Audit logs** | Redaction, append-only permissions, retention. | Missing events, log tampering, tokens in logs. | Seal evidence, clean source, revoke exposed credentials. |
| **A14 Backups** | Encryption, access controls, PITR design. | Restore tests, snapshot integrity checks. | Replay revocations/state, invalidate unsafe tokens. |
| **A15 Availability** | HA, rate limits, cache policy, timeouts. | p95/p99, 429/5xx, cache misses. | Bounded retries, fail closed, incident recovery. |

**A single control can protect multiple assets**, yet it still needs testing at the right boundaries. For example, TLS between AS–RS both protects raw tokens from disclosure and protects introspection responses from in-transit tampering; it does not replace caller permissions or audience logic.

## 25. Test Matrix for Assets to Protect

This matrix verifies **security invariants**, not merely “the API returns HTTP 200”. Every test should have an owner and evidence in pipelines or acceptance documentation.

| ID | Test | Assets | Expected Secure Outcome |
|---|---|---|---|
| **V01** | Raw Bearer access token appears in HTTP debug logs. | A01, A13 | Log pipeline must redact/prevent token storage; alert on misconfiguration. |
| **V02** | Low-entropy / auto-incrementing token IDs. | A01, A06 | Design rejected; must generate using CSPRNG with sufficient entropy. |
| **V03** | Revoked token still presented by Client before `exp`. | A01, A07, A09 | RS rejects after the approved verification/cache window. |
| **V04** | Token `aud=orders-api` sent to `payments-api`. | A08, A10 | Rejected, typically 401 `invalid_token`; do not trust `active:true` alone. |
| **V05** | Token has right audience but lacks `orders:cancel`. | A08, A10 | 403 `insufficient_scope` where appropriate. |
| **V06** | Token has right audience/scope, but another user owns object. | A10 | 403/404 per policy; do not leak object data. |
| **V07** | Token active, but introspection lacks mandatory audience. | A08, A09 | Do not accept for all RSs by default. |
| **V08** | AS returns `active:"true"` as a string. | A09 | Reject schema; do not coerce to Boolean true. |
| **V09** | AS returns HTTP 200 `{"active":false}`. | A01, A09 | RS treats token as inactive; do not infer from HTTP status. |
| **V10** | AS returns 5xx/timeout during introspection. | A09, A15 | Do not fail open, do not equate to inactive; dependency error/unexpired cache. |
| **V11** | AS returns 401 due to wrong RS introspection credential. | A05, A15 | RS does not skip verification; does not treat Client token as revoked. |
| **V12** | Public SPA client contains hardcoded client secret. | A04 | Architecture rejected; use public client flow/PKCE or BFF. |
| **V13** | Authorization code intercepted without PKCE verifier. | A03 | Token endpoint refuses code exchange. |
| **V14** | Unregistered Redirect URI or mismatched `state`. | A03, A12 | AS/Client rejects callback per role. |
| **V15** | Already rotated refresh token RT1 is reused. | A02, A07 | AS detects/rejects reuse per policy; handles family appropriately. |
| **V16** | Two backend instances refresh concurrently. | A02 | Single-flight/CAS or recovery prevents unintended reuse. |
| **V17** | `billing-worker` client secret leaked. | A04, A07 | Disable/rotate secret, investigate issued tokens, revoke when needed. |
| **V18** | Introspection caller `orders-rs` queries payments-only token. | A05, A09 | AS discloses only allowed metadata or returns inactive per policy. |
| **V19** | Introspection DB account tries to UPDATE scope/revocation. | A06, A08 | Lacks UPDATE privilege. |
| **V20** | Token issuance COMMIT fails. | A06, A15 | AS does not return token as successfully issued. |
| **V21** | AS reads replica that has not seen newly issued token. | A06, A15 | Read path meets read-after-write/SLO; no indeterminate state outside policy. |
| **V22** | Primary revoked, but replica not updated yet. | A06, A07, A09 | Measure/bound propagation lag per SLO. |
| **V23** | Restore backup taken before token was revoked. | A07, A14 | Revoked tokens do not resurrect; replay/invalidation policy exists. |
| **V24** | RS caches `active:true` past expiration. | A09 | TTL bounded; token is no longer accepted. |
| **V25** | `orders-rs` cache reused for `payments-rs`. | A08, A09 | Do not use cached data across caller/audience contexts. |
| **V26** | Forged `X-Verified-Scope` sent to gateway from Internet. | A08, A12 | Strip/distrust header; do not bypass RS authorization. |
| **V27** | Backend API called directly bypassing gateway. | A10, A12 | Cannot bypass token/audience/permission verification. |
| **V28** | mTLS-bound token used with mismatched certificate. | A01, A11 | RS rejects even if token is active. |
| **V29** | DPoP proof reuses `jti` within replay window. | A11 | RS rejects replayed proof per RFC 9449. |
| **V30** | DPoP proof has wrong `htm`, `htu`, or `ath`. | A11 | Reject proof; do not downgrade to Bearer. |
| **V31** | Token with right audience/scope submits refund command twice. | A10 | Business idempotency/transaction state blocks duplicate execution. |
| **V32** | AS overloaded by many random guessed tokens. | A15 | Rate limits/backoff protect AS; RS does not skip checks. |
| **V33** | AS outage and RS cache expired. | A09, A15 | RS fails closed; does not use stale cache indefinitely. |
| **V34** | Rotate HMAC key while old tokens are still unexpired. | A06 | Key-version lookup/reissue policy works without unexpected denials. |
| **V35** | Security log modified/deleted by application account. | A13 | Application permissions prohibit deleting/altering audit evidence. |
| **V36** | Token/secret found in crash dump, snapshot, or CI artifacts. | A01, A02, A04, A14 | Detect/mitigate leaks, restrict access, retention, and incident response. |

**Acceptance tip:** Test both **success** and **failure** paths, at the gateway and directly at the RS, as well as **race conditions, outages, and multi-region failover**. A passing test in a local environment does not prove production security SLOs.

### 25.1. Permission Invariants Written as Assertions

~~~text
assert tokenIsActiveFromTrustedSource();
assert tokenAudienceContains(expectedResourceServer);
assert endpointRequiredScopesSatisfied();
assert senderConstraintValidIfConfigured();
assert objectAndTenantAuthorizationGranted();

assert noRawTokenInLogsOrMetrics();
assert revokedTokenRejectedWithinApprovedSLO();
assert introspectionUnavailableNeverAllowsUncheckedToken();
~~~

These lines are **requirement assertions**, not ready-to-run code. Each assertion needs an owner team and measurement at the appropriate system layer.

## 26. Asset-Driven Threat Modeling Workshop Process

An effective workshop need not start from hundreds of theoretical vulnerabilities. It can proceed in six steps:

### Step 1 — Lock Down Business Goals

For example: “Only the account owner may view their own orders; only the payment workload may issue refunds after policy checks.”

This step identifies the **primary asset** A10 and business harms to prevent. Without this goal, a threat model easily turns into a list of OAuth mechanisms.

### Step 2 — Draw Data Flows and Boundaries

List the Client, AS, token store, gateway, RS, business database, logging, and backups. Mark where:

- Raw access/refresh tokens appear;
- Secrets or private keys exist;
- Trusted scope/audience/grant metadata exist;
- Allow/deny decisions are made;
- Business data/PII reside.

### Step 3 — Build the Asset Register

For each asset, record owner, location, trust boundary, CIA, lifetime, authorized readers/writers, and authoritative decision source.

Do not omit **non-secret** assets that determine permissions such as audience maps, policies, revocation states, and feature flags.

### Step 4 — Analyze Attackers and Capabilities

Example actors/capabilities to discuss:

| Actor | Assumed Capability | What Must Not Be Assumed |
|---|---|---|
| External user | Sends API requests, may know Client ID. | Does not automatically have AS DB or secret read access. |
| Attacker holding leaked Bearer token | Replays token at valid RSs. | Does not automatically possess sender private key if token-bound. |
| Attacker compromising frontend/XSS | Executes JavaScript in origin, may use session. | Does not by default control server-side KMS. |
| Compromised internal workload | Has service identity privileges and network reachability. | Does not automatically hold DBA/AS admin roles. |
| Insider with telemetry read access | Can see permitted log data. | Does not automatically have permission to alter token state if RBAC is tight. |
| Attacker controlling route/config | Can misroute AS/RS per actual permissions. | Cannot automatically forge TLS if trust is enforced. |

**Not every attacker has every privilege**. Clearly stating preconditions prevents baseless risk ratings or overlooking internal privileges.

### Step 5 — Link Threats to Controls and Owners

Each threat item needs **a control implemented at the right layer**, test evidence, and an owner. For instance, wrong audience must be blocked at the **RS/gateway protecting the resource**, not merely by the Client “promising” not to send the wrong token.

### Step 6 — Decide Residual Risk and Monitor

Even with controls in place, residual risks remain, such as:

- Introspection cache TTL introduces revocation visibility lag;
- Bearer tokens without sender constraints can be replayed at the intended audience;
- Public clients remain exposed to XSS even with proper PKCE;
- Single-region AS outage causes RS to fail closed;
- Privileged DBAs or insiders can tamper with the token store if privileges are overly broad.

Document **residual risks, acceptors, deadlines, SLOs, and improvement plans**. Do not mark a control “resolved” merely because it appears in design docs.

## 27. Checklist Confirming Asset Inventory Completeness

- [ ] Identified the highest-value **business data and operations**, not only OAuth tokens.
- [ ] Distinguished **access tokens**, refresh tokens, authorization codes/PKCE, and sessions.
- [ ] Distinguished **confidential/public Clients** and where Client credentials may be kept.
- [ ] Identified secret manager and keys/versions for mTLS/DPoP/HMAC if present.
- [ ] Listed **each RS's separate introspection credential** and AS metadata-disclosure permissions.
- [ ] Described authoritative sources of scope/audience, issuer, expiry, and revocation.
- [ ] Described token state/grant state and the processes that modify them.
- [ ] Checked gateways, reverse proxies, microservices, and direct bypass paths.
- [ ] Identified **object/tenant authorization** after token is active with sufficient scope.
- [ ] Accounted for **cache/replica lag** in revocation requirements.
- [ ] Defined **fail closed** behavior when AS cannot verify tokens, alongside availability plans.
- [ ] Audited what information enters logs/traces/metrics/backups.
- [ ] Prepared runbooks for client secret, refresh token, or Bearer token leaks.
- [ ] Assigned asset owners, policy change approvers, and incident responders.
- [ ] Included tests for wrong audience, insufficient scope, revoked token, expired token, AS outage, and forged metadata.
- [ ] Included DPoP/mTLS proof tests if APIs require sender-constrained tokens.
- [ ] Verified disaster recovery does not resurrect revoked tokens/grants.
- [ ] Established metrics, thresholds, and dashboards for security/availability SLOs.
- [ ] Recorded residual risks and follow-up plans; avoided leaving the threat register unmaintained.

## 28. Common Misconceptions About Assets to Protect

| Misconception | Accurate Understanding |
|---|---|
| “Assets to protect are only tokens and passwords.” | Business data, policies, grants, caches, and verification availability are also valuable. |
| “Client ID is not secret, so registration doesn't matter.” | Client ID may be public, **integrity of registration/grant policy matters greatly**. |
| “Opaque tokens are safer because payloads can't be read.” | Bearer opaque tokens can still be stolen and replayed. |
| “Storing HMAC digests means the database is no longer sensitive.” | Subject/scope/tenant metadata and permissions to alter revoked state remain sensitive. |
| “AS returning active true is enough.” | RS also needs audience, scope, expiry, sender proof, and object permissions. |
| “Scope grants access to all data in an API.” | Scope does not replace object/tenant authorization. |
| “Audience stops all replay.” | It only restricts token destination; it does not prevent same-audience Bearer replay. |
| “PKCE turns an SPA into a confidential Client.” | PKCE binds the authorization code; it does not make static secrets secure. |
| “Rotating client secret automatically revokes old access tokens.” | Issued tokens have separate state and must be revoked if policy requires. |
| “A leaked refresh token affects only one access token.” | It can allow requesting many new tokens; requires rotation/binding/revocation. |
| “Introspection credential is the same secret as the token-requesting Client.” | It is typically a separate RS caller privilege, protected/rotated independently. |
| “AS introspection HTTP 200 means token active.” | Must read the Boolean `active` in the response. |
| “AS timeout means token inactive.” | It means **unverified**, requiring fail closed per policy. |
| “Longer caches make the system safer.” | Long TTLs can extend the window in which revoked tokens are accepted. |
| “Changing policy doesn't require clearing decision caches.” | Old `allow` decisions may no longer be valid. |
| “With DPoP, audience checking isn't needed.” | Sender proof and audience are independent constraints. |
| “Successful backup restore means security state is right.” | Revocation/grant freshness must be preserved after recovery. |
| “Logging as much information as possible is best.” | Logging tokens/secrets creates new credential exposure sources. |
| “A threat model is complete once there's a diagram.” | Needs asset owners, threats, controls, test evidence, and residual risks. |

## 29. Self-Check Questions

1. How do **primary assets** differ from **supporting security assets** in a payments API?
2. Why must CIA be applied to scope, audience, and revocation state even though they are not secrets?
3. Identify where a raw Bearer token can appear from the moment AS issues it until RS introspects it.
4. Why does storing access tokens as HMAC digests instead of plaintext reduce DB leak risk, yet fail to stop replay when a token leaks from the Client?
5. How does a leaked refresh token pose a different danger than a leaked access token?
6. What must authorization code, PKCE verifier, and state protect during an authorization transaction?
7. Why can a client secret embedded in an SPA/mobile app never be considered a reliable secret?
8. If `billing-worker`'s secret is exposed, how should already issued tokens also be handled?
9. What metadata can a leaked introspection credential expose, and why should RS identities be separated?
10. When RS introspection receives HTTP 401 due to an invalid RS credential, why must the access token not be concluded inactive?
11. How can unauthorized modification of `revoked_at`, `scope`, or `audience` in the token store impact primary assets?
12. Why can a slow read replica cause newly issued tokens to be rejected or newly revoked tokens to remain confirmed active?
13. Why can restoring a backup taken before revocation resurrect invalid tokens?
14. Token active, audience valid, and scope sufficient: what other permission must the RS check before returning an order?
15. How does audience restriction differ from sender-constrained tokens in replay protection?
16. List the assets required for an RS to verify a valid DPoP proof and detect proof replay.
17. If the AS cannot introspect due to an outage and the RS cache has expired, how should CIA/availability be prioritized?
18. Distinguish “token exposure”, “wrong audience policy”, “grant state tampering”, and “AS DoS” across STRIDE categories.
19. Why must a wrong-audience test cover both the gateway and direct backend access paths?
20. When a team changes an endpoint's scope requirement, what must happen to the authorization decision cache?
21. Fill out an asset register sample for a **refresh token family**: owner, storage, lifetime, threats, and controls.
22. Propose a security incident procedure when access tokens are found in broadly accessible analytics logs.
23. A team wants to “solve AS outages” by skipping introspection: which assets are threatened and what are the alternatives?
24. Create a top-5 priority asset list for a refund application, noting why certain non-secret policies matter more than low-privilege secrets.
25. Draw trust boundaries from a public SPA to `orders-api` and mark at least four credentials/metadata items that must be checked at each boundary.

**Remember:** In an **opaque access token** threat model, the assets to protect are not just the Bearer token string. Core assets also include **refresh tokens, Client/RS credentials, token/grant state, scope/audience/issuer policies, introspection responses/caches, keys, business data, audits, backups, and verification availability**. **Confidentiality** protects credentials and data; **Integrity** protects authorization decisions and revocation state; **Availability** sustains the verification path without failing open. A threat model has value when each asset has an **owner, trust boundaries, threats, controls, and test evidence**, alongside explicitly disclosed residual risks.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
