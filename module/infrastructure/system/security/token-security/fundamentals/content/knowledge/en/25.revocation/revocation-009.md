# Admin Revoke After an Incident

## Learning Objectives

After this lesson, you will be able to:

- Explain **admin revocation after an incident** as an administrative action to invalidate high-risk credentials, grants, or sessions before normal expiration.
- Identify the exact **revocation target**: access token (AT), refresh token (RT), entire refresh-token family, authorization grant, application/SSO session, client credential, client registration, or signing key.
- Distinguish **RFC 7009 Token Revocation** from dedicated **administrative revocation APIs**; understand why a success response from the AS does not prove all Resource Servers (RSs) have blocked the token.
- Design a workflow covering detection, scoping, admin permission verification, approval, execution, state distribution, enforcement verification, and post-incident recovery.
- Understand revocation mechanics of **opaque tokens via introspection** vs. **offline JWTs**, caches/denylists, and propagation limits.
- Resolve race conditions between revocation and refresh, token reuse, duplicate requests, multi-tenancy, and multi-RS topologies.
- Build playbooks for token theft, RT reuse, client-secret compromise, signing-key compromise, and account takeover.
- Read HTTP, Mermaid, Java/pseudocode examples, negative tests, and production operational checklists.

## 1. What Is Admin Revocation in the Token Lifecycle?

An OAuth 2.0 access token has a general lifecycle:

~~~text
Authorization Server issues access token
    -> client stores/receives credential
    -> client sends token to Resource Server
    -> RS verifies issuer, audience, scope, expiry, and status
    -> token expires or is revoked
    -> client must hold a valid grant to obtain a new token
~~~

**Admin revocation** is a command executed by an **authorized security administrator/incident responder** to stop further use of tokens or token-issuing sources when credentials or sessions are no longer trustworthy.

Examples:

- An access token is accidentally written into logs, source code, dumps, or tickets.
- A refresh token is stolen or **refresh-token reuse** is detected.
- A user account is hijacked, a device is lost, or an SSO session is abused.
- A workload's client secret, private key, or mTLS credential leaks.
- The Authorization Server's JWT signing private key is suspected compromised.
- The AS issued tokens with overly broad scope/audience due to misconfiguration.
- An employee departs while grants/tokens on an old device remain active.

**Revocation does not erase an incident that already happened.** It stops ongoing risk, while responders still must investigate accessed data, executed actions, and the root leak source.

### Who Is Responsible?

- **Authorization Server (AS)** manages token issuance, RT/grant/client status, and key material per design.
- **Resource Server (RS)** enforces accepting or rejecting access tokens at endpoints.
- **Relying Party (RP)/OP**, where OIDC applies, may manage separate SSO sessions and session cookies.
- **Admins** are permitted to trigger actions within a defined issuer/tenant/client scope.
- **Clients** may retain copies of revoked tokens; what matters is that AS/RS block those credentials from working.

## 2. Revoking at the AS Does Not Automatically Reject Tokens at All RSs

Suppose the AS issued a JWT access token:

~~~text
iss = https://identity.example.test
aud = https://orders.example.test/api
scope = orders:read
jti = token-123
exp = 15 minutes remaining
~~~

An admin marks `jti=token-123` revoked in the AS database. Yet Orders API **verifies JWTs offline** without querying the AS:

~~~text
signature valid: yes
issuer trusted: yes
audience correct: yes
expiration valid: yes
scope granted: yes
~~~

Without a state mechanism, Orders API can **keep accepting the token** until `exp` even though the AS recorded `revoked=true`.

With opaque tokens, RSs typically query the introspection endpoint and receive `active=false`; still, if an RS caches `active=true`, revocation has **propagation lag**.

Clearly distinguish four concepts:

1. **Control-plane revocation**: AS records the revoked state.
2. **Issuance prevention**: clients/attackers cannot use old RTs/grants/credentials to get new ATs.
3. **Data-plane enforcement**: RSs actually reject the revoked AT.
4. **Propagation verification**: measuring that RSs/gateways/caches updated state within the required SLO.

**Seeing HTTP 200 from a revoke command is insufficient to close an incident.**

## 3. Exactly Which Target Should Be Revoked?

| Target | Desired Effect | What Does Not Happen Automatically |
| --- | --- | --- |
| **Single access token** | RS rejects that AT within SLO. | Same-grant RT is also locked unless linked by policy. |
| **Current refresh token** | That RT cannot request new ATs. | Whole rotation family dies unless family logic exists. |
| **Refresh-token family** | Blocks all RTs in the affected rotation chain. | Previously issued ATs are immediately rejected by offline RSs. |
| **Authorization grant** | Blocks subsequent issuance under the grant and revokes related tokens per policy. | OP/SSO sessions or RP cookies expire automatically. |
| **Application session** | RP cookie/session can no longer be used. | ATs/RTs outside the session are revoked. |
| **OP/SSO session** | Ends the authentication session at the OP. | All logged-in RP apps immediately close sessions. |
| **Client secret/private key** | Old credential can no longer authenticate the client at the AS. | Prior ATs lose validity at offline RSs. |
| **Client registration** | Stops the client from continuing grants/token issuance. | All old tokens are blocked immediately. |
| **Signing key** | RS stops trusting tokens signed by the suspected key. | Filtering out forged tokens while keeping all real tokens signed by that key. |
| **Role/permission** | Blocks business operations the principal no longer holds. | Old claims and permission caches refresh immediately. |

### Narrowest Safe Scope, Broader When Evidence Is Incomplete

- If only **one AT** leaked and RT/client credentials are proven safe: revoke that specific AT and audit abuse.
- If an **RT** leaked, consider revoking the **entire family** and ATs issued from that family.
- If a **client secret** leaked, revoking one AT is insufficient because the attacker can mint new ATs.
- If an **AS signing key** leaked, denylisting observed `jti`s is insufficient because the attacker can sign forged JWTs.

### Never Use "Revoke All" Without Specifying Scope

~~~text
Revoke all:
    which user?
    which issuer?
    which tenant?
    which client or device?
    all access tokens or all refresh-token families?
    are grants closed?
    are SSO/app sessions terminated?
    does it affect all of production?
~~~

Admin UIs, APIs, and runbooks must explicitly display **target, scope, consequences, and enforcement lag**.

## 4. Incident Classification and Response Scope

| Incident Type | Initial Containment | Further Assessment Required |
| --- | --- | --- |
| AT leaked in logs | Revoke AT, stop leak channel. | Access logs, cache/RS enforcement, accessed data. |
| AT publicly exposed | Urgent AT revocation; identify audience and lifetime. | Did RT/client credentials leak too? |
| RT stolen or reused | Revoke RT family/grant. | Issued ATs, device/session, reauthentication. |
| Account takeover | Invalidate related sessions and grants. | MFA factors, account recovery, anomalous activity. |
| Client secret leak | Disable/rotate secret. | Revoke issued tokens/grants and audit client activity. |
| Workload private key leak | Replace key/cert/workload identity. | Scan for anomalous issuance; isolate runtime. |
| Signing private key leak | Emergency key trust response, rotation. | Forged JWTs, mass impact, JWKS/caches. |
| AS issued wrong scope/aud | Lock faulty policy; halt new issuance. | Revoke misissued tokens; audit accessed data. |
| Lost device | Invalidate device-specific grants/sessions/RTs. | Unexpired ATs stored on the device. |

**This is an evaluation framework, not a blind policy.** Balance operational blast radius against risk and document decisions in the incident record.

## 5. Overall Playbook: Detect → Revoke → Verify

~~~mermaid
flowchart TD
    A["Detect token/credential compromise"] --> B["Create incident ID, preserve evidence safely"]
    B --> C["Identify issuer, client, subject, tenant, resource, grant"]
    C --> D{"Admin has authority and approval?"}
    D -->|No| E["Escalate and contain within available permissions"]
    D -->|Yes| F["Select revoke scope by blast radius"]
    F --> G["Record revocation state controlled/idempotently"]
    G --> H["Block new token issuance, propagate state"]
    H --> I["Verify AS, RS, gateway, caches, and sessions per scope"]
    I --> J{"Enforcement meets SLO?"}
    J -->|No| K["Escalate: cache flush, emergency deny, key action"]
    K --> I
    J -->|Yes| L["Investigate impact, recover, write postmortem"]
~~~

### 5.1 Triage and Evidence

Record:

- Incident ID, discovery timestamp, and alert source.
- Issuer, `client_id`, tenant, resource audience, and token/grant/session/device IDs if available.
- Token type, expiration, environment, and involved RS systems.
- Signals of replay, unusual geography, token issuance, refresh reuse.
- RS validation mode: offline JWT, introspection, gateway, or hybrid.
- SLO targets for **halting new issuance** and **blocking old-token requests**.
- Decision maker and approver for expanding scope.

**Never copy raw ATs/RTs into tickets/chats.** Use token identifiers, HMAC fingerprints/lookup handles, or access-controlled audit metadata.

### 5.2 Containment with Incomplete Evidence

Under high risk, you may have to disable grants/clients or lock accounts before finishing the investigation. Record legitimate operational impact, approvers, and recovery plans.

### 5.3 Verify Both Paths Post-Revocation

- **Issuance path**: compromised RT/grant/client credentials cannot mint new ATs.
- **Resource path**: RSs actually reject the revoked AT within SLO and never serve expired cached authentications.

DB returning `revoked=true` **does not prove** RSs enforced the block.

## 6. Securing Admin Revocation Operations

An admin revocation endpoint is a powerful tool capable of disrupting an entire company or tenant.

Recommended controls:

- Strong MFA, step-up, or phishing-resistant factors for sensitive actions.
- RBAC/ABAC scoped by admin role, tenant, environment, issuer, token kind, and resource.
- **JIT elevation** or short-lived permissions instead of permanent universal privileges for every support agent.
- **Dual control/approval** for broad revocations, signing keys, or disabling critical production clients.
- Backend scope enforcement; **never trust a UI that merely hides options**.
- CSRF protection if the admin console uses cookies; replay/idempotency protections for APIs.
- Log **who/what/why/when/scope/outcome** in tamper-resistant/append-only audits.
- Prevent under-privileged admins from probing token existence in other tenants.
- Log, independently monitor, and post-review break-glass uses.
- Restrict raw tokens/secrets from appearing in forms, logs, or responses.

Example permission check:

~~~text
Admin permitted:
    tenant-blue, revoke_user_grant

Request:
    targetTenant = tenant-green

Result:
    DENY, even though admin can view tenant-blue UI
~~~

**Never accept request JSON containing `isSuperAdmin=true` or `approved=true` as proof of elevated authority.**

## 7. How Does RFC 7009 Token Revocation Differ from Admin Revocation?

**RFC 7009** defines the OAuth 2.0 revocation endpoint for **clients** to ask the AS to revoke tokens.

Example:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.test
Authorization: Basic EXAMPLE_REGISTERED_CLIENT_AUTH
Content-Type: application/x-www-form-urlencoded

token=EXAMPLE_REFRESH_TOKEN&token_type_hint=refresh_token
~~~

Illustrative request; must use HTTPS and registered client authentication. Never log bodies containing tokens.

Key takeaways:

1. **`token`** is required; **`token_type_hint`** only helps AS optimize lookup, never proving token type.
2. AS authenticates/authorizes the client requesting revocation.
3. **HTTP 200** is used for revoked tokens or invalid/non-existent tokens, curbing token enumeration.
4. **`unsupported_token_type`** may be returned if the AS does not support the specified token type per RFC.
5. Revoking an RT may cascade to invalidate related ATs per policy/implementation; revoking an AT does not automatically close RTs/grants/sessions.
6. Understand the **specific AS's** rules to know cascading effects.

### Administrative Revocation APIs Are Not Uniformly Standardized by RFC 7009

Security admins often need to revoke by:

~~~text
user_id
tenant_id
client_id
grant_id
session_id
device_id
refresh_token_family_id
signing_key_id
~~~

That is a **management-plane** action designed by the system/vendor, not a universal OAuth standard "admin revoke everything" endpoint.

If an admin API uses RFC 7009 under the hood, the backend must still check **role/tenant/approval**, verify token ownership mappings, and audit. Never grant a privileged backend blanket power to pass arbitrary raw tokens to the AS without policy checks.

### HTTP Success Does Not Mean RSs Blocked It

HTTP 200 only confirms the AS processed the request per contract—**not that offline JWTs, gateways, or introspection caches updated**. Separate validation/acknowledgement is needed.

## 8. Revoking an Exposed Access Token

Illustrative JWT AT claims:

~~~json
{
  "iss": "https://identity.example.test",
  "aud": "https://orders.example.test/api",
  "client_id": "dashboard-web",
  "sub": "user-42",
  "scope": "orders:read",
  "jti": "example-token-123",
  "iat": 1730000000,
  "exp": 1730000900
}
~~~

Dummy payload, not a signed or currently valid token.

**Steps to consider:**

1. Identify issuer, `aud`, client/grant, token identifier, and expiry from **trusted metadata**.
2. Determine whether Orders RS checks JWTs offline, uses introspection, or relies on a gateway.
3. Persist revoked token ID/state at the AS or authoritative status store.
4. Emit events / invalidate caches / update RS denylists as needed.
5. Confirm APIs reject the AT within SLO; if RSs cannot update in time, execute emergency policy blocks per runbook.
6. Audit requests executed while the token was exposed, record impact, and remediate data if needed.
7. Fix the leak vector and strengthen redaction.

Never ask a user to paste the raw AT into a ticket for testing; use token IDs, fingerprints, or controlled canaries.

### Revoking Only the AT May Fall Short

If an attacker still holds the related **RT, client credential, or OP session**, they can obtain new tokens. Triage must evaluate whether the **token source** itself was compromised rather than stopping at a single token string.

## 9. Stolen Refresh Tokens or Reuse Detection

Refresh tokens usually have the power to mint new access tokens via the token endpoint. Thus **revoking one AT does not stop an attacker from getting more ATs while the RT remains usable**.

### Rotation Families and Reuse Detection

In many implementations, refresh token rotation is structured as:

~~~text
RT-1 --refresh--> RT-2 --refresh--> RT-3

Same grant_id and family_id.
Each old RT is single-use per policy.
~~~

If RT-2 is presented again after already being replaced by RT-3, the system can treat it as a **reuse signal**. Not every reuse proves an attacker holds the RT; networks/retries/races can duplicate requests. Yet when the legitimate party cannot be distinguished, a safe policy **revokes the entire family** and requires reauthentication.

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant X as Attacker
    participant AS as Authorization Server

    C->>AS: Refresh RT-2
    AS->>AS: Verify ACTIVE and atomically rotate
    AS-->>C: AT-3 + RT-3
    X->>AS: Try using rotated RT-2
    AS->>AS: Detect reuse / policy
    AS->>AS: Revoke family, block new AT issuance
    AS-->>X: invalid_grant
    C->>AS: Try using RT-3
    AS-->>C: invalid_grant post-family revocation
~~~

### Admin Actions When RT Compromise Is Suspected

1. Identify **issuer, client, `grant_id`, `family_id`, principal, and device** from trusted data.
2. Revoke the **family or grant** if risk policy demands, not just the currently visible RT.
3. Handle **ATs issued from the family**: revoke explicitly, denylist, or accept TTL per defined SLO.
4. Block old grant/token issuance and force the user to re-login.
5. Check for device malware, browser XSS, tokens in logs/backups, or session hijacking.
6. Audit refresh attempts by token identifier/fingerprint, never logging raw RTs.

### Race Between Refresh and Revocation

Dangerous situation:

~~~text
Thread A: checks family ACTIVE.
Thread B: admin sets family REVOKED.
Thread A: still creates and commits RT-NEW + AT-NEW.
~~~

**Revocation must win or serialize with new token issuance** via transactional/version rules.

One modeling approach:

~~~text
REFRESH:
    lock grant/family row
    VERIFY family.status == ACTIVE
    VERIFY client/session/grant allowed
    ROTATE old RT atomically
    ISSUE new token record tied to same current grant generation
    COMMIT
~~~

Admin revoke:

~~~text
BEGIN TRANSACTION
  LOCK grant/family row
  SET status = REVOKED
  INCREMENT generation
  PERSIST audit/outbox
COMMIT
~~~

If an in-flight refresh runs concurrently, it must observe the new generation/status or hit a conflict and reject. Locking, isolation, issuance commits, and token signing must guarantee **no usable token issues after revocation wins**. Any AT issued prior to revocation commit still needs data-plane enforcement.

### Never Confuse Legitimate Retries with Token Reuse

Refresh clients need single-flight and sensible retry/idempotency strategies; yet the AS **must not use "network retry" as an excuse to accept rotated RTs indefinitely**. Any grace window must be risk-bounded, sender-proven, and governed by an audited policy.

## 10. Account Takeover, SSO, and Application Sessions

A single user may hold:

~~~text
OP/SSO session cookie
    ├── OAuth grant for dashboard-web
    │     ├── RT family for browser/device A
    │     └── ATs for Orders API
    └── OAuth grant for mobile-app
          ├── RT family for device B
          └── ATs for Reports API

Dashboard app session cookie
Mobile app local session
~~~

If the account is compromised, **revoking only the Orders AT** fails to block the attacker's other sessions/RTs.

### Layers to Evaluate

| Layer | Possible Required Action | Limitation |
| --- | --- | --- |
| **RP application session** | Terminate specific or all account sessions/cookies. | Does not by default revoke ATs/RTs stored on other clients. |
| **OP/SSO session** | Terminate session at OP per supported protocol. | RPs with separate sessions may not receive logout yet. |
| **OAuth grants** | Revoke affected grants/clients/devices. | Offline ATs need extra enforcement. |
| **Refresh-token families** | Stop further token exchanges. | Does not block prior ATs until RSs update. |
| **User credentials/factors** | Reset password, lock recovery factors, rotate security factors if needed. | Does not automatically end all issued tokens/credentials. |
| **RS permissions** | Lock account/tenant actions per risk policy. | Must propagate to RSs and permission caches. |

**OIDC logout** (front-channel/back-channel or RP-Initiated Logout where deployed) assists session termination, yet **is not RFC 7009 token revocation**. Verify whether your AS revokes tokens on logout under specific policy.

### Reauthentication After Containment

Post-revocation, legitimate users need a safe recovery path:

- Verify identity via an uncompromised channel.
- Reset leaked credentials/factors; log out old sessions.
- Issue fresh grants/tokens/sessions per policy.
- Prevent attackers from using compromised **recovery channels** to mint new sessions.
- Notify about anomalous activity without exposing sensitive incident details.

Never reopen a revoked RT family simply to clear a user's login error.

## 11. Client Secret, Private Key, and Workload Compromise

With the **`client_credentials` grant**, an attacker holding a workload's client secret or private key can mint **many new access tokens** while the AS still trusts the credential.

Service setup:

~~~text
client_id = payments-batch-worker
grant = client_credentials
allowed_resource = payments-api
scope = payments:reconcile
~~~

If the secret leaks, revoking current ATs alone is insufficient.

### Minimum Playbook

1. Identify the **exact** leaked credential: client secret version, `private_key_jwt` key, mTLS certificate, or cloud workload identity.
2. **Disable/revoke the old credential**, potentially locking the client grant too if scope is unclear.
3. Issue and deploy new credentials via secret manager/certificate lifecycle **once the runtime is clean**.
4. Audit token issuance by client, key/certificate, timeframe, and audience; revoke affected ATs per risk policy.
5. Inspect API usage, accessed data, mutations performed, and token forwarding.
6. Test that the old client credential cannot mint new tokens; new credentials hold minimal scope/resources.
7. Verify logs and deployment artifacts no longer leak the old secret.

### Rotate Does Not Mean Revoke

If a system supports **two concurrent client secrets** during cutover, **creating a new secret** does not automatically deactivate the old one. Know the exact time you **disable the old secret** and confirm the AS rejects authentication with it.

### Avoid Uncontrolled Downtime

Critical services need credential-rollout failover plans. Never keep an exposed secret alive just to avoid errors. Pause the workload, restrict scope/issuer/audience, or execute approved break-glass procedures.

## 12. AS Signing Key Compromise: Completely Different Scope from AT/RT Theft

When an AS's private signing key leaks, attackers can sign **forged JWTs** that RSs accept as long as they trust the corresponding public key.

**This is a root-of-trust incident**, unlike stealing a single JWT.

~~~text
AS trusted signing key K-old
    -> many valid issued JWTs
    -> RS trusts K-old in JWKS/cache

Attacker holds K-old:
    -> can forge new JWTs with dangerous claims
    -> RS may trust signature while K-old stays trusted
~~~

### Why Denylisting `jti` Is Not Enough

Attackers can generate fresh `jti`s on forged JWTs. Blocking only known exposed `jti`s lets other forged tokens pass right through.

### High-Level Playbook

1. **Isolate signing infrastructure** and halt further signing with the suspected key.
2. **Rotate to a clean key** generated/managed in a trusted environment.
3. **Remove the compromised key from trust sets**, update JWKS/verification configs, and flush RS caches per emergency SLO.
4. **Assess impact on legitimate tokens** signed with the old key; force clients to re-acquire tokens if necessary.
5. Use stateful/introspection/emergency-deny controls if JWKS propagation is too slow and risk policy allows.
6. Audit issuer/algorithm allowlists, token type/audience validation, key ID handling, and signs of forged JWTs.
7. Document the key-lifecycle incident, audit, and ensure the old key is never reused.

### JWKS Cache as a Source of Lag

An RS may cache public key K-old for hours. Simply deleting the key from the JWKS endpoint **does not make RSs forget it immediately**. Manage cache invalidation, proper refreshes/restarts, metrics, and per-RS verification.

**Never let RSs fetch keys from self-declared URLs inside JWT headers** to "quickly fix" an incident; that opens a major trust-boundary vulnerability.

## 13. Opaque Tokens via Introspection and Revocation

With opaque ATs:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant RS as Orders RS
    participant AS as AS Token Store
    participant ADM as Admin

    C->>RS: Bearer opaque-T
    RS->>AS: Introspect opaque-T
    AS-->>RS: active=true, aud=Orders, scope=orders:read
    ADM->>AS: Revoke opaque-T / grant
    AS->>AS: Mark inactive
    C->>RS: Bearer opaque-T again
    RS->>AS: Re-introspect on cache miss/TTL expiry
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
~~~

The advantage is centralized state updates at the AS. Yet RSs may cache results:

~~~text
10:00:00 introspection active=true
10:00:30 admin revokes at AS
10:01:00 RS still has cached active=true
10:02:00 cache expires; RS receives active=false
~~~

Maximum **revocation latency** must be evaluated against cache TTLs, distributed data lag, and API state.

### Checking Common Mistakes

Never do:

~~~text
if response.active == true:
    allowEverything()
~~~

RSs still check:

- Token type is **access token**, not RT/ID token.
- Issuer and audience match the RS.
- Scope and business permissions.
- Time constraints if required by contract.
- Principal/service identity, tenant/ownership.
- Sender proof for DPoP/mTLS-bound tokens.

On introspection timeout/HTTP 503, **never auto-accept tokens because the AS is down**. Use still-valid cached entries only if pre-designed by policy; never retain expired caches arbitrarily.

## 14. Offline JWTs: Denylists, Revocation Versions, and TTLs

An RS checking JWTs solely via **signature + claims** misses AS state changes. Supplemental strategies:

| Mechanism | How It Works | Limitations |
| --- | --- | --- |
| **Short AT TTL** | Tokens expire sooner naturally. | No immediate cutoff before `exp`. |
| **Token-identifier denylist** | RS checks revoked `jti`/fingerprint. | Needs state distribution, storage/lookup limits. |
| **Grant/session version/generation** | Token carries version; RS compares against current state. | Needs lookup/cached versions and consistent protocol. |
| **Token introspection** | RS asks AS for token state. | Latency/availability/caching. |
| **Emergency permission block** | RS blocks client/principal/tenant/route for incident. | Can impact legitimate users; scope narrowly. |
| **Signing key trust removal** | RS stops trusting JWTs signed by exposed key. | Invalidates large batches of legitimate tokens. |

### Denylist Keys Must Be Unambiguous

Never use `jti` alone if multiple issuers could emit colliding identifiers. Structure keys like:

~~~text
denyKey = (trustedIssuer, jti, expectedTokenProfile)
expiresAt = token.exp + boundedClockSkew
~~~

Or use an evaluated HMAC/token fingerprint contract. Trust `jti` **only after verifying the JWT**; never derive authority from unverified payloads.

### Avoid Storing Denylist Entries Forever Unnecessarily

Once a token passes `exp`, its denylist entry can be pruned per `exp + skew`/retention policy. Manage long-lived grant/session revocation states separately rather than keeping every `jti` forever.

### Grant Versions Are Not Global Client Token Versions

One user holds multiple devices/grants. To revoke only device A, bind keys/generations to the **grant/session/device**. Using a user-wide version for every incident causes broad disruption, whereas during widespread account compromise, a user-wide block may be warranted. Pick the approved scope.

## 15. Propagating State to Multiple Resource Servers

After an admin revokes at the AS, you may need to update:

~~~text
Authorization Server / Revocation Store
    |
    | durable outbox event
    v
Message Broker / Control Channel
    |
    +--> Orders RS denylist/cache invalidation
    +--> Payments RS denylist/cache invalidation
    +--> API Gateway token cache invalidation
    +--> Authz policy service version update
    +--> Session management / RP logout handler (if applicable)
~~~

### Minimum Event

Illustrative event containing no raw tokens:

~~~json
{
  "event_id": "evt-example-105",
  "incident_id": "inc-example-874",
  "issuer": "https://identity.example.test",
  "target_kind": "REFRESH_TOKEN_FAMILY",
  "target_id": "family-example-72",
  "revocation_generation": 16,
  "effective_at": "2026-11-23T00:00:00Z",
  "reason_code": "SUSPECTED_CREDENTIAL_THEFT"
}
~~~

IDs are dummy data. **Internal event schemas are not RFC 7009.**

### Delivery and Ordering

- Use a **transactional outbox** or equivalent so revocation state and events never diverge.
- Consumers must be **idempotent** because brokers may redeliver events.
- Compare **generation/version**, preventing stale events from overwriting newer revocations.
- Support replay/backfill or snapshots when RSs were offline.
- Monitor dead-letter queues, event lag, and RSs missing updates.
- If events can drop, run **periodic reconciliation** against the authoritative store.
- Never declare RS enforcement solely from broker publish success.

### Defining Completion Points

Completion can be tracked across stages:

~~~text
ACCEPTED:
    Admin request validly received.

COMMITTED:
    Authoritative revocation state persisted.

PROPAGATING:
    Being delivered to enforcement points.

ENFORCED:
    Required RSs confirmed or probes passed.

PARTIALLY_ENFORCED:
    Some RSs not yet updated.

FAILED:
    Unable to commit or verify within SLO.
~~~

These statuses are an illustrative model. **Never mark Completed prematurely** while a critical API still accepts the credential.

## 16. Revocation Must Be Atomic, Monotonic, and Idempotent

Security admins may click revoke twice, apps retry on timeouts, or message brokers redeliver events. The right outcome is that **the credential stays revoked**; retries never reactivate grants or introduce contradictory state.

Desired properties:

1. **Monotonic:** REVOKED state never reverts to ACTIVE from stale late events/responses.
2. **Idempotent:** retrying with the same actor, target, action, and idempotency key yields the same outcome.
3. **Atomic:** grant/token state updates, audit logs, and outbox records commit in the same transaction or equivalent consistency boundary.
4. **Versioned:** bumps generation/version so consumers ignore stale events.
5. **Durable:** AS remembers revocations across restarts.
6. **Least-scoped:** never accidentally disables other tenants or clients.
7. **Auditable:** preserves approver, incident, and execution timestamps.

### Usable State Transitions

~~~text
ACTIVE -> REVOKING -> REVOKED

Never allow:
REVOKED -> ACTIVE from stale event replay

Restoring legitimate access:
    issue fresh grant/token/credential under controls
    never reopen a compromised RT family
~~~

**REVOKED at AS** and **ENFORCED at RS** are two distinct milestones. A single boolean cannot express propagation state.

### Race with Token Refresh

Suppose refresh-token family F has generation=12:

~~~text
A: uses family F's RT to request new AT
B: admin revokes family F

If A checks ACTIVE outside a transaction,
B commits REVOKED,
and A still issues new AT+RT,
the issuance barrier was bypassed.
~~~

Revoke and refresh must share the **same consistent state source**, e.g., row locking, serializable transactions, generation compare-and-swap, or equivalent.

One model:

~~~text
REFRESH:
    lock F
    require F.status == ACTIVE
    require correct RT rotation generation
    atomically mark old RT spent and persist new RT state
    commit issuance outcome consistently

REVOKE:
    lock F
    set F.status = REVOKED
    increment F.generation
    persist operation, audit and outbox
    commit

Any refresh with stale generation:
    DENY
~~~

Never sign/emit usable credentials outside a transaction assuming they are immune to concurrent revocation. Any AT issued before revocation still needs blocking at RSs.

## 17. Data Model and Audit Records

An illustrative PostgreSQL schema, not a complete production design:

~~~sql
CREATE TABLE oauth_grant_state (
    grant_id              UUID PRIMARY KEY,
    issuer_id             TEXT NOT NULL,
    tenant_id             TEXT NOT NULL,
    client_id             TEXT NOT NULL,
    principal_id          TEXT,
    refresh_family_id     UUID,
    status                TEXT NOT NULL,
    generation            BIGINT NOT NULL DEFAULT 0,
    revoked_at            TIMESTAMPTZ
);

CREATE TABLE admin_revocation_operation (
    operation_id          UUID PRIMARY KEY,
    incident_id           TEXT NOT NULL,
    actor_id              TEXT NOT NULL,
    issuer_id             TEXT NOT NULL,
    tenant_id             TEXT NOT NULL,
    target_kind           TEXT NOT NULL,
    target_id             TEXT NOT NULL,
    idempotency_key       TEXT NOT NULL,
    command_fingerprint   TEXT NOT NULL,
    status                TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    committed_at          TIMESTAMPTZ,
    UNIQUE (tenant_id, actor_id, idempotency_key)
);

CREATE TABLE revocation_outbox (
    event_id              UUID PRIMARY KEY,
    operation_id          UUID NOT NULL,
    issuer_id             TEXT NOT NULL,
    target_kind           TEXT NOT NULL,
    target_id             TEXT NOT NULL,
    generation            BIGINT NOT NULL,
    occurred_at           TIMESTAMPTZ NOT NULL,
    published_at          TIMESTAMPTZ
);
~~~

Real systems need foreign keys, indexes, audit immutability, retention, uniqueness, constraints, encryption, and access controls. Avoid storing **raw bearer/refresh tokens** unless genuinely required and security-reviewed.

### One Incident, Many Operations

~~~text
Incident: suspected account takeover

Operation 1: revoke RT family device A
Operation 2: revoke RT family device B
Operation 3: terminate OP session
Operation 4: terminate application sessions
Operation 5: emergency deny high-risk actions at RS
~~~

Each operation tracks its own **status and evidence**. Never conclude the entire incident is done merely because one operation committed.

### Protecting Idempotency Keys

Idempotency keys must bind to **actor, tenant, issuer, target, action, and payload fingerprint**. Reusing the same key with a different payload must return a conflict error per contract rather than switching targets.

Two concurrent requests sharing a key require **unique constraints/locking**, not just `SELECT` then `INSERT`, which still races.

## 18. HTTP Admin Revoke Is a Custom API, Not the RFC 7009 Endpoint

Illustrative management-plane API design:

~~~http
POST /admin/security/revocations HTTP/1.1
Host: admin.identity.example.test
Authorization: Bearer EXAMPLE_ADMIN_ACCESS_TOKEN
Content-Type: application/json
Idempotency-Key: INC-EXAMPLE-874-family-72

{
  "incident_id": "INC-EXAMPLE-874",
  "target": {
    "kind": "REFRESH_TOKEN_FAMILY",
    "issuer": "https://identity.example.test",
    "tenant_id": "tenant-blue",
    "family_id": "family-example-72"
  },
  "reason_code": "SUSPECTED_REFRESH_TOKEN_THEFT",
  "requested_effect": "BLOCK_NEW_ISSUANCE_AND_REVOKE_DESCENDANTS"
}
~~~

**This endpoint is a custom example**, not defined by RFC 7009. The admin bearer token must carry administrative rights scoped to that issuer/tenant, and the backend must enforce strong auth, risk-based approvals, and CSRF protection if cookies are used.

### Accepted Status Is Not Completed Status

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /admin/security/revocations/operation-example-23

{
  "operation_id": "operation-example-23",
  "status": "PROPAGATING",
  "authoritative_revocation_committed": true,
  "enforcement": {
    "required_targets": 3,
    "confirmed_targets": 1
  }
}
~~~

Populate **`committed=true` only after the authoritative transaction genuinely commits**. **`202`** alone never proves all RSs/gateways updated.

### Checking Operation Status

~~~http
GET /admin/security/revocations/operation-example-23 HTTP/1.1
Host: admin.identity.example.test
Authorization: Bearer EXAMPLE_ADMIN_ACCESS_TOKEN
~~~

Illustrative response:

~~~json
{
  "operation_id": "operation-example-23",
  "status": "ENFORCED",
  "issuer": "https://identity.example.test",
  "target_kind": "REFRESH_TOKEN_FAMILY",
  "target_id": "family-example-72",
  "confirmed_targets": [
    "token-endpoint",
    "orders-api",
    "api-gateway"
  ]
}
~~~

Only authorized admins may read operation metadata. **Location/operation IDs are not proof of authorization.**

### Error Cases

| Status | Meaning |
| --- | --- |
| **401** | Admin is not properly authenticated. |
| **403** | Admin lacks role, tenant, approval, or policy eligibility. |
| **409** | Idempotency key reused with a different payload, or conflict detected. |
| **202 PROPAGATING** | State committed / currently propagating per contract. |
| **PARTIALLY_ENFORCED** | Only a subset of RSs confirmed. |
| **FAILED** | Failed to commit or verify enforcement; requires incident intervention. |

Never report **ENFORCED** while a critical RS still accepts the token or lacks verification evidence.

## 19. Java / Spring: Service Structure for Admin Revocation

The Java code below illustrates **backend authorization, transactions, and transactional outboxes**. Interfaces such as `GrantRepository`, `AdminPolicy`, `OperationRepository`, and `OutboxRepository` are system abstractions left unimplemented in the example.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AdminRevocationService {

    private final GrantRepository grants;
    private final AdminPolicy adminPolicy;
    private final OperationRepository operations;
    private final OutboxRepository outbox;
    private final Clock clock;

    public AdminRevocationService(
            GrantRepository grants,
            AdminPolicy adminPolicy,
            OperationRepository operations,
            OutboxRepository outbox,
            Clock clock) {
        this.grants = grants;
        this.adminPolicy = adminPolicy;
        this.operations = operations;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public UUID revokeRefreshFamily(
            VerifiedAdminContext admin,
            RevokeFamilyCommand command) {

        // Context constructed by backend from trusted authentication.
        // Verify RBAC/ABAC, tenant, issuer, and approval.
        adminPolicy.requireMayRevoke(admin, command);

        // Look up matching issuer + tenant + family, locking the record.
        RefreshGrant grant = grants.lockForUpdate(
                command.issuer(),
                command.tenantId(),
                command.familyId()
        );

        adminPolicy.requireMayInspect(admin, grant);

        // Idempotency protected by unique constraint in DB.
        UUID existing = operations.findSameCommand(
                admin.principalId(),
                command.tenantId(),
                command.idempotencyKey(),
                command.commandFingerprint()
        );

        if (existing != null) {
            return existing;
        }

        // Reusing key for different payload must fail.
        operations.requireNoConflictingKey(
                admin.principalId(),
                command.tenantId(),
                command.idempotencyKey(),
                command.commandFingerprint()
        );

        Instant now = Instant.now(clock);
        grant.revokeAndIncrementGeneration(now);

        UUID operationId = UUID.randomUUID();
        operations.recordCommitted(
                operationId,
                admin.principalId(),
                command,
                now
        );

        outbox.recordRefreshFamilyRevoked(
                UUID.randomUUID(),
                operationId,
                command.issuer(),
                command.familyId(),
                grant.generation(),
                now
        );

        return operationId;
    }
}
~~~

### Conditions Required to Make This Safe in Implementation

- **VerifiedAdminContext** must be derived from verified backend authentication; never accept raw browser JSON.
- **AdminPolicy** verifies both revocation authority and target-metadata read authority, issuer/tenant, approvers, and admin session status.
- **lockForUpdate** serializes concurrency against refreshes and other revocations. Handle non-existent targets per anti-enumeration policy.
- **findSameCommand and requireNoConflictingKey** are insufficient without DB unique constraints and conflict handling; two concurrent requests can pass both checks before `INSERT`.
- **revokeAndIncrementGeneration** must not re-enable status if already revoked; preserve idempotent results.
- **recordCommitted** reflects local transaction success only; it **does not** mean all RSs applied it.
- **outbox** must persist in the same transaction, dispatch with safe retries, and support reconciliation.
- **Client refresh token issuance** must check status/generation under the same consistency contract; this service alone cannot prevent races if the token endpoint ignores it.
- **Secrets/tokens** must never enter exceptions, logs, or audit records.
- If the target was previously revoked, the service should return an appropriate idempotent result instead of arbitrarily bumping new generations.

**This is a structural example, not standalone compilable source code.** Never replace production libraries/AS implementations with it or skip transaction isolation, permissions, and tests.

## 20. Event Consumers: Prevent Stale State from Overwriting Revocation

RSs/gateways receive events from the outbox; message brokers commonly deliver **at least once**, so consumers must tolerate duplicate events.

Pseudocode:

~~~text
function applyRevocationEvent(event):
    verifyEventOriginAndSchema(event)
    requireAuthorizedIssuerAndTargetScope(event)

    current = localRevocationState[event.targetKey]

    if current exists
       AND event.generation <= current.generation:
        ACK_DUPLICATE_OR_STALE()
        return

    ATOMICALLY:
        localRevocationState[event.targetKey] = {
            generation: event.generation,
            status: "REVOKED",
            effective_at: event.effective_at
        }
        invalidateAffectedAuthenticationCaches(event.targetKey)

    ACK_APPLIED_VERSION(event.generation)
~~~

### Broker ACK Differs from Enforcement ACK

A broker confirming **message delivered** does not prove the RS installed the deny rule. If the RS must load extra state or flush caches, emit an **applied generation** ACK only once updates finish.

When an RS is offline:

- Replay from a trusted offset or load a snapshot from the authoritative source.
- Block/restrict tokens whose state cannot be properly verified if risk forbids stale state.
- Confirm the new generation before reporting synchronized.
- Track event lag, consumer failures, and dead-letter queues.
- Run periodic reconciliation since event transports can suffer unexpected faults.

### Cache Race

An introspection callback returning `active=true` that started before a revoke event yet finished afterward can **write `active=true` back over the revoked state** unless versions are compared.

Enforce a rule:

~~~text
If local grant/token revocation generation
    is newer than introspection/cache snapshot,
then do not install active=true cache entry.

If response lacks a generation:
    either invalidate and requery with ordering guarantees,
    or use policy that prioritizes local revoked state.
~~~

**Revoke state must take precedence with measured consistency**, never depending on thread completion luck.

## 21. Confirming Enforcement Against Measurable SLOs

Milestones to separate:

~~~text
T_detect        = incident detected
T_commit        = AS commits authoritative revocation state
T_issue_blocked = token endpoint rejects old RTs/client credentials
T_rs_enforced   = required RSs stop accepting in-scope ATs
T_verified      = evidence and tests confirm containment
~~~

**SLOs are set by the organization per risk**, not fixed numbers in RFC 7009. A payment API needs faster propagation than a low-sensitivity public data API.

Verification steps:

1. **AS state:** status, generation, operation ID, and commit timestamp.
2. **Issuance:** token endpoint rejects old RTs/grants/client credentials via authorized test or trusted status checks.
3. **Opaque ATs:** introspection returns `active=false` per contract and RS caches never outlive TTLs.
4. **Offline JWTs:** denylists/versions/emergency policies installed on every required RS.
5. **Gateway:** internal caches invalidated and client-forged headers like `X-Token-Active` rejected.
6. **RP/OP sessions:** logout/termination confirmed if in scope.
7. **Coverage:** list of required RSs—acked, unacked, and reasons.
8. **Safe probes:** use test tokens/canaries or permitted probes; never scatter raw stolen tokens across servers to "test."

### Never Confuse Partial Success with Full Success

An incident status showing:

~~~text
AS: committed
Token endpoint: blocked
Orders RS: enforced
Payments RS: enforced
Analytics RS: unreachable
~~~

If Analytics RS is inside mandatory revocation scope, the operation must read **PARTIALLY_ENFORCED or PROPAGATING**, never DONE. Operations needs secondary containment and tracking until requirements pass.

## 22. Monitoring, Auditing, and Post-Incident Decisions

Useful metrics/events:

~~~text
ADMIN_REVOKE_REQUEST_COUNT
ADMIN_REVOKE_DENIED
ADMIN_REVOKE_COMMIT_LATENCY_MS
ADMIN_REVOKE_PROPAGATION_LATENCY_MS
ADMIN_REVOKE_RS_ACK_LAG
ADMIN_REVOKE_PARTIAL_ENFORCEMENT
REFRESH_TOKEN_REUSE_DETECTED
REVOKED_TOKEN_REPLAY_ATTEMPT
REVOKE_OUTBOX_DLQ_COUNT
REVOCATION_CACHE_STALE_HIT
CLIENT_CREDENTIAL_DISABLED
SIGNING_KEY_EMERGENCY_ROTATION
~~~

These names are **internal suggestions**, not RFC standard names.

### Minimum Audit Record

| Field | Content |
| --- | --- |
| **incident_id / operation_id** | Links decision and action. |
| **actor and approval** | Who requested, who approved, admin rights at that time. |
| **reason_code** | Suspected theft, reuse, key compromise, policy overgrant, etc. |
| **target scope** | Issuer, tenant, client, grant/family/token/key/session identifiers. |
| **state changes** | Previous state, new state, generation, and commit timestamp. |
| **enforcement evidence** | RS ack/version, authorized probes, timing, and outcomes. |
| **exceptions** | Unupdated RSs, AS outages, manual overrides, escalations. |
| **recovery** | New credentials/grants, minimal rights, recovery timestamp. |

**Audits must be tamper-resistant per policy**, with retention limits and read access control. Never log raw ATs/RTs, signing private keys, client secrets, passwords, or unneeded PII.

### Detecting Post-Revocation Replay

An RS still seeing revoked tokens may indicate:

- An attacker continuing to replay the token.
- A legitimate client not handling 401 and retrying the old token.
- A gateway/RS serving a stale cache.
- An instance missing events or still trusting an old signing key.
- Misconfigured issuer/audience/revocation validators.

Never automatically label every replay an attacker; correlate using safe metadata and investigate.

### Post-Incident Review

After containment, review:

1. Where the token leaked and how to prevent recurrence.
2. Which grants/credentials were genuinely impacted.
3. Whether any new tokens issued in races or post-revocation.
4. Whether any API accepted JWTs/opaque tokens beyond SLO.
5. Whether client/session/user recovery was secure.
6. Whether to shrink TTLs, add sender constraints, split signing keys, or tighten cache policies.
7. Whether negative tests and runbooks were updated from the real incident.

## 23. Incident Scenarios and Revocation Decisions

### Case A — Access Token Appears in Orders API Logs

**Context:** Debug logs captured a Bearer AT sent from frontend to Orders. Token has `aud=Orders`, 12 minutes left on `exp`, and RS checks JWTs offline.

**Risk:** Anyone reading logs can replay the token at Orders until expiration or RS enforcement.

**Response:**

1. Create incident ID, restrict log access, stop logging `Authorization` headers.
2. Identify AT `jti`/fingerprint, client, issuer, audience, and accessed endpoints via trusted audits.
3. Revoke AT and push `jti` denylist to **all Orders RS instances/gateways** if supported.
4. Without a denylist, evaluate emergency user/client blocks or other approved containment per risk.
5. Confirm RSs reject the revoked AT, including newly scaled instances.
6. Audit data accessed prior to containment and fix the logging leak.
7. Never assume RT/SSO are safe if evidence shows the client runtime was compromised.

**Desired outcome:** AT cannot be used at its intended audience within SLO; log pipeline stops leaking tokens.

### Case B — Refresh Token Reuse After Rotation

**Context:** RT-1 was exchanged for RT-2; RT-1 is re-presented from a different network. Cause could be an attacker or a retry/race.

**Response:**

1. Inspect evidence and identify family/grant, client, and device.
2. Apply **refresh reuse policy**, typically revoking the family when legitimate party cannot be isolated.
3. Revoke/deny ATs issued from the family per risk policy.
4. Require reauthentication from a trusted source; protect recovery/MFA.
5. Review client single-flight, retry logic, and AS atomic rotation to distinguish concurrency bugs.
6. Monitor post-revocation events; alert if any valid issuance still occurs from the family.

**Desired outcome:** No client can use RTs from the revoked family to get new ATs; RS handles old ATs per published SLO.

### Case C — Client Secret of `payments-batch-worker` Accidentally Committed

**Context:** A secret with `client_credentials` rights leaked in a repository commit.

**Common mistake:** Rotating the secret in secret manager while **leaving the old secret active** in the AS.

**Response:**

1. Disable the old secret version or lock the client credential per policy.
2. Deploy new credentials from a clean environment, verifying the workload uses the new secret with least privilege.
3. Audit token issuance by client, resource, time, and key identifier.
4. Revoke related ATs/permissions as needed.
5. Verify the old secret **cannot** mint new tokens, even with the right `client_id`.
6. Analyze API usage, affected data, and scrub repository/log artifacts.

**Desired outcome:** Attacker can no longer use the old secret; legitimate workloads run solely on minimally scoped new credentials.

### Case D — AS Private Signing Key Suspected Compromised

**Context:** K-old signed many JWT access tokens. A private key backup file leaked to an unauthorized location.

**Response:**

1. Escalate severity and stop signing new tokens with K-old.
2. Generate a new key via approved HSM/KMS/secret-management procedures.
3. Force RSs to drop trust in K-old; verify JWKS/key caches and algorithm allowlists.
4. Assess **which legitimate K-old tokens will break**, plan re-issuance, and communicate operationally.
5. Hunt for signs of forged tokens, not just observed `jti`s.
6. Measure coverage across all RSs, including offline services, mobile gateways, and edge caches.
7. Report ENFORCED only once trust mechanisms actually stop accepting K-old signatures within scope.

**Desired outcome:** Attacker-forged JWTs signed with K-old are rejected by RSs. Note that distrusting an RSA/ECDSA key invalidates batches of legitimate JWTs signed with it.

### Case E — Revoking the Wrong Tenant in Admin Console

**Context:** An admin authorized for `tenant-blue` accidentally targets `tenant-green` in a bulk revocation.

**A sound system must:**

- Verify **target issuer/tenant on the backend**, never trusting the UI.
- Reject if the admin lacks rights to `tenant-green`.
- Require approvals for wide-scope actions.
- Log audit reason, scope, and outcome without exposing `tenant-green` tokens.
- Support recovery by **issuing fresh credentials/grants via a valid workflow**, never reviving revoked RTs or altering old audit logs.

### Case F — Revoked Event Arrives After Cached `active=true`

**Context:** RS starts introspection; simultaneously an admin revokes and the event arrives; the older request's `active=true` response lands last.

**Requirement:** RS must not install the `active=true` cache entry when local revocation state/version is newer. Without versioning, contract logic must prioritize revoked state or safe revalidation.

**Desired outcome:** No race lets a revoked token turn valid again.

## 24. Table Distinguishing Revocation Outcomes and Operational Errors

| State | Meaning | How to Handle |
| --- | --- | --- |
| **RFC 7009 returns 200** | AS processed revoke per contract, even for non-existent tokens. | Do not infer RSs blocked all copies. |
| **Admin API 202** | Operation accepted; propagation may be underway. | Track operation ID and SLO. |
| **AS commit succeeded, RS unacked** | Authoritative state changed, enforcement unconfirmed. | Keep PROPAGATING/PARTIAL; escalate if past SLO. |
| **RT family revoked, refresh still issues AT** | Issuance barrier failed or state propagation broken. | Critical incident; block token endpoint path and fix atomicity. |
| **JWT still accepted by RS** | Offline validation/denylist/key cache unupdated. | Emergency containment, reconcile RSs, inspect key trust. |
| **Opaque AT introspection `active=false`** | AS does not confirm token is active. | RS rejects credential. |
| **Introspection HTTP 401/403** | RS caller authentication/authorization failed. | Fail closed, fix credentials/config; never claim evidence of inactive token. |
| **Introspection HTTP 503/timeout** | Unable to verify token status. | Fail closed per policy; operational error is never allow. |
| **Scope/aud mismatch** | Token may be active yet unusable at this endpoint/RS. | RS rejects per type/audience/authorization. |
| **New credential active, old token still accepted** | Rotating credentials does not auto-revoke old ATs. | Handle ATs/grants per approved scope. |
| **Audit lost while DB revoked** | Control-plane state may be right yet forensic evidence is missing. | Recover audit per policy, inspect log pipeline; never fabricate evidence. |
| **Newly scaled RS missing denylist** | New replica lacks revocation state. | Bootstrap snapshot/reconciliation prior to serving sensitive traffic. |

### Beware False Confidence

Several signals are insufficient on their own:

- Database shows `revoked=true`.
- Admin console shows a green "Success" badge.
- Broker returns publish ACK.
- One single RS returns 401.
- Legitimate client stops sending requests.
- Token stops showing up on dashboard metrics.

To conclude containment, verify **full RS coverage, blocked issuance, and enforcement proof** per incident policy.

## 25. Negative Tests for Admin Revocation

Run test tables with **test tokens in authorized environments**, never scattering real credentials.

| Test | Setup | Expected |
| --- | --- | --- |
| **Revoke valid AT** | Unexpired AT with `jti`. | State revoked; RS blocks within SLO. |
| **Revoke AT twice** | Same operation/idempotency key. | Does not undo or duplicate side effects. |
| **Concurrent identical revokes** | Two admin requests with same key/target. | One consistent state; audit/idempotency intact. |
| **Same key, different payload** | Same idempotency key, different family. | Conflict; never revokes wrong target. |
| **Expired target** | AT `exp` in past. | Contract-idempotent result; never resurrects token. |
| **Non-existent target** | Random ID. | Leaks no token/tenant metadata to unauthorized admin. |
| **Admin lacks role** | Support user calls revoke endpoint. | 403, no state change. |
| **Admin wrong tenant** | `tenant-blue` permission, `tenant-green` target. | Rejected at backend. |
| **Admin lacks approval** | User/issuer-wide bulk revoke past threshold. | Refused without mandatory controls. |
| **Expired admin session** | Expired admin JWT/cookie. | 401/reauth per policy. |
| **Admin CSRF** | Browser cookie, request lacks CSRF protection. | Rejected when profile uses CSRF. |
| **Audit write fails** | Cannot commit audit/outbox. | Never reports COMMITTED; proper transaction rollback/compensation. |
| **Outbox publish fails** | Revoke commits, broker down. | Retries/reconciles; never reports ENFORCED early. |
| **Duplicate event** | Same event redelivered. | Idempotent consumer; generation never regresses. |
| **Out-of-order event** | Generation 14 arrives after 15. | Never overwrites newer revocation version. |
| **New RS replica** | Instance boots post-revoke. | Loads state before accepting affected tokens. |
| **Stale `active=true` cache** | Old response returns after revoke event. | Does not overwrite revoked state with `active=true`. |
| **Offline JWT without state lookup** | Revoked AT still within `exp`. | Test flags RS still accepts; config must satisfy SLO. |
| **Opaque `active=false`** | AS revoked. | RS rejects. |
| **Opaque AS 503** | Introspection unavailable. | Never bypasses authentication. |
| **Opaque cache post-revocation** | RS holds cached `active=true`. | Behavior within approved TTL/SLO; measure propagation lag. |
| **RT family revoked** | Try exchanging latest RT. | `invalid_grant` or equivalent; issues no AT. |
| **Old RT reused** | Present rotated RT. | Reuse detection/family policy triggers. |
| **Refresh/revoke race** | Two transactions on same family. | No usable token issued after revocation wins. |
| **AT issued before revoke** | AT issued prior to RT family revocation. | RS blocks per token propagation policy. |
| **Client secret disabled** | Old secret version used for AT. | AS rejects client authentication. |
| **Rotated secret with old still active** | Dual-secret rollout. | Test warns compromise containment incomplete. |
| **Signing key K-old revoked** | Unexpired JWT signed with K-old. | All RSs reject within emergency SLO. |
| **Stale JWKS cache** | One RS keeps K-old. | Check flags noncompliance; never reports ENFORCED. |
| **Wrong audience** | Orders AT sent to Payments. | Payments rejects even while unrevoked. |
| **Missing scope** | Active read-only token calls POST approve. | RS rejects authorization. |
| **Service principal spoofs user** | Client credentials token on user-only endpoint. | RS rejects per principal policy. |
| **Cross-tenant revoke request** | Only JSON tenant modified. | Backend never trusts self-declared scope. |
| **Exposed admin token** | Attacker holds token lacking privilege/step-up. | Cannot execute unauthorized revocation. |
| **Missing incident reference** | High-risk revoke lacks incident ID. | Rejected or routed through audited break-glass policy. |
| **Bad propagation ack** | RS reports delivered before applying. | Not counted as enforcement ack. |
| **Partial outage** | Analytics RS unreachable. | Operation does not reach overall ENFORCED. |
| **Post-revocation recovery** | User logs in again with new grant. | New credentials work; old family stays revoked. |
| **Raw tokens in logs** | Inspect request/response traces. | Sensitive data redacted. |
| **Repeated token replay** | RS receives revoked token repeatedly. | Rejected, metadata audited, raw token unexposed. |

### Five Minimum Checks After a Revocation Command

~~~text
1. Authoritative store: status=REVOKED, generation incremented.
2. Token endpoint: revoked RT/client credential cannot obtain new ATs.
3. Introspection/RS: in-scope tokens rejected.
4. Propagation: all required RSs show applied version/validation evidence.
5. Audit: incident, actor, approval, target, outcome, timestamps intact.
~~~

## 26. Production Operations Checklist

1. **Scope:** Identified exact issuer, tenant, client, subject, grant, family, token, session, or key to revoke?
2. **Incident ID:** Ticket/correlation ID, reason code, severity, and detection time recorded?
3. **Evidence:** Using safe token IDs/fingerprints without pasting raw credentials into logs/tickets?
4. **Privilege:** Admin holds exact RBAC/ABAC, tenant scope, MFA/JIT, and operation rights?
5. **Approval:** Mass/signing-key revocations enforce dual approval/break-glass audit per policy?
6. **RFC 7009:** Client-driven revocation separated from internal administrative APIs?
7. **Idempotency:** Retries never shift targets/scopes or undo state?
8. **Atomicity:** Grant/family state, audit, and outbox commit consistently?
9. **Refresh race:** Token endpoint checks state/generation and rotates atomically?
10. **RT family:** When RT leaks/reuses, is the whole family/grant revoked per risk?
11. **Collateral ATs:** Evaluated ATs issued prior to RT/grant revocation?
12. **Sessions:** RP sessions, OP/SSO sessions, and token grants evaluated independently?
13. **Client credentials:** Old credentials disabled, not merely adding a new secret?
14. **Signing keys:** Playbook exists for emergency rotation/distrust and JWKS cache flushing?
15. **Opaque:** RS introspection returns `active=false` post-revoke; cache TTL fits SLO?
16. **Offline JWT:** Denylist/version/emergency policy exists, or approved TTL accepted?
17. **Audience/type:** RS still validates AT type, issuer, audience, scope, and principal?
18. **Tenant/permissions:** RS enforces resource policies, not just token status?
19. **Events:** Outbox/consumers idempotent, versions monotonic, with replay/reconciliation?
20. **Replica bootstrap:** New/offline RSs load revocation state before taking sensitive traffic?
21. **Cache ordering:** Stale `active=true` cannot overwrite newer revoked state?
22. **Issuance SLO:** Confirmed old grants/credentials issue no new tokens?
23. **Enforcement SLO:** Coverage confirmed across all required RSs/gateways, not just one API?
24. **Partial failures:** Operation status reports PARTIAL/FAILED rather than false DONE?
25. **Monitoring:** Alerts exist for propagation lag, refresh reuse, revoked-token replay, and RS ack gaps?
26. **Log hygiene:** Zero raw AT/RT/ID tokens, private keys, client secrets, or full admin credentials logged?
27. **Recovery:** Path exists to issue new grants/credentials after fixing root cause?
28. **Postmortem:** Negative tests, runbooks, TTLs, secret management, and controls updated?

## Conclusion

**Admin revocation after an incident is an end-to-end security workflow spanning token issuance, grant state, authentication sessions, and Resource Server enforcement**, rather than a single "Revoke" button or database statement.

When an incident involves an **access token**, block the token at its valid audiences; when it involves a **refresh token**, address the **family/grant** and new tokens; when **client credentials** leak, stop ongoing client authentication; and when a **signing key** is compromised, strip that root of trust across every RS via an emergency playbook.

**RFC 7009** standardizes how clients request token revocation, not the entire admin incident workflow. A strong implementation requires **least-privilege admin rights, approvals, transactions/idempotency, outboxes/reconciliation, separating offline JWTs from opaque introspection, cache/revocation SLOs, enforcement verification, and comprehensive audits**.

Final principle: **Successful AS revocation is not successful containment if an attacker can still mint new access tokens or Resource Servers still accept old credentials.**

### References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7009 — Section 2.1 Revocation Request](https://www.rfc-editor.org/rfc/rfc7009#section-2.1)
- [RFC 7009 — Section 2.2 Revocation Response](https://www.rfc-editor.org/rfc/rfc7009#section-2.2)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8705 — OAuth 2.0 Mutual TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Session Management 1.0](https://openid.net/specs/openid-connect-session-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final)
