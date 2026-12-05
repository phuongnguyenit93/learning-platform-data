# Client-Disabled State

In OAuth 2.0, a **client** is an application or service registered with an **Authorization Server (AS)** to request access to resources. An administrator may **disable** a client, such as when an application is decommissioned, credentials are leaked, anomalous behavior is detected, or a customer terminates a contract. However, this raises an important question: **can opaque access tokens already issued to that client continue to be used?**

The answer depends on the **Authorization Server's token lifecycle policy**. OAuth 2.0 does not standardize a registration field named `client_disabled`, nor does it imply by default that moving a client to disabled will instantaneously revoke all old tokens. A secure system must clearly define how client state affects **issuing new access tokens, refresh tokens, authorization grants, token introspection, revocation, and caching**.

This lesson focuses on the **client-disabled** state as a component of **token state** in systems using **opaque access tokens**: distinguishing state types, policy choices, how Resource Servers observe tokens becoming invalid via RFC 7662, handling consistency in distributed systems, and how to test disable/re-enable workflows.

## 1. What is client disabled?

Suppose the application `sales-portal` is issued `client_id=sales-portal`, using Authorization Code + PKCE to receive opaque access tokens for `Orders API`. While the client is active, the AS allows authorization flows matching its configuration and grants. When the client is disabled, **the AS marks the client registration as no longer permitted to perform some or all OAuth operations**.

An internal client registration state model might be:

| Internal state | Operational meaning | Common action |
|---|---|---|
| `ENABLED` | Client is permitted to use registered grants and endpoints | Evaluate requests per normal policy |
| `DISABLED` | Client disabled by admin, incident, or policy | Block new authorization/token requests; handle issued tokens per policy |
| `SUSPENDED` | Client temporarily paused for investigation, if distinguished by system | May block issuance and restrict access immediately |
| `DELETED` / `DECOMMISSIONED` | Client registration permanently removed or retired | Revoke grants/tokens, destroy credentials, and record appropriate audit |

**These are illustrative states of a product, not an enum mandated by RFC 6749.** An AS might simply have an `enabled=false` flag, lock a service account, or use other internal states. Naming matters less than a **verifiable validity contract**.

### 1.1. Which states differ from disabled client?

| State | Affected target | Automatically invalidates all access tokens? |
|---|---|---|
| **Client disabled** | Client registration, grant and token endpoint usage rights | **Not automatically per standard**; decided by AS policy |
| **User disabled** | User account at IdP/AS | Not automatically, without state sync and token policy |
| **Authorization grant revoked** | Approval/delegation between client and subject | Blocks grant-dependent operations; old ATs need explicit revocation policy |
| **Refresh token revoked** | Credential for requesting new access tokens | Can no longer refresh with that RT; issued ATs may remain valid |
| **Access token revoked** | A specific access token | AS may report `active:false`; API positive cache may still lag |
| **Access token expired** | Token past `exp` | Rejected regardless of client state |
| **Resource Server disabled** | API/Resource Server or introspection permission | May cause verification/API-call errors, not proving user token revoked |

This distinction prevents confusing **policy toward the client** with **credential state**. A client can be disabled while issued access tokens still have remaining lifetime; if the AS does not apply additional invalidation logic, APIs may still accept old tokens.

## 2. Why disable a client?

Common reasons include:

1. **Client credentials exposed:** client secret, private key, or CI/CD system holding credentials is compromised.
2. **Application compromised:** an attacker controls the backend or release build and can use existing access/refresh tokens.
3. **Offboarding:** a partner, tenant, or application is no longer permitted to connect.
4. **Policy change:** the application fails PKCE, MFA, redirect URI, sender constraint, or risk criteria.
5. **Decommissioning:** the client is no longer maintained and must be removed from the system.
6. **Temporary investigation:** security needs to block new issuance while scoping an incident.

**Response severity is not identical across cases.** Pausing an application for maintenance may require a different policy from a credential leak incident. In a compromise scenario, blocking only the token endpoint while letting all issued bearer access tokens work until expiration may fail incident-response requirements.

## 3. Distinguishing three control points

To design the `client disabled` state accurately, separate:

**A. Before issuing an authorization grant or authorization code.** Should the AS allow the client to initiate `/authorize`?

**B. When the client calls the token endpoint.** Should the AS issue new access tokens from an authorization code, refresh token, client credentials, or extension grant?

**C. When the Resource Server receives an already-issued access token.** Does introspection consider the token `active`? Does the Resource Server cache stale data?

```mermaid
flowchart TD
    O[Quản trị viên disable client] --> C[Client registry: DISABLED]
    C --> A[Authorization endpoint]
    C --> T[Token endpoint]
    C --> I[Introspection / token state]
    A -->|Chặn authorization request mới| X[Không cấp authorization code mới]
    T -->|Chặn token mới theo policy| Y[Không cấp AT hoặc RT mới]
    I --> P{Policy đối với AT đã phát hành?}
    P -->|Thu hồi / client-state gating| N[Introspection active=false]
    P -->|Chỉ chặn issuance mới| V[AT cũ có thể còn active đến khi exp/revoke]
    N --> R[Resource Server kiểm tra và từ chối]
    V --> R2[Resource Server có thể tiếp tục chấp nhận]
```

Central rule: **disabling a client and invalidating access tokens are not synonymous operations unless the system explicitly links them**.

## 4. Which policy applies to already-issued tokens?

There are at least three design approaches; do not mix them without stating the consequences.

### 4.1. Block new token issuance only

When `client.status=DISABLED`:

- The AS denies new authorization and token issuance requests.
- Refresh tokens cannot continue being exchanged for access tokens when the AS properly checks client status.
- **Old opaque access tokens may still be `active:true`** until `exp` or a separate revocation event.

**Advantage:** minimal disruption to in-use access tokens, convenient for planned service shutdowns.

**Risk:** old tokens held by the client or an attacker can continue calling APIs. For bearer tokens with long TTLs, the risk window may be unacceptable.

### 4.2. Client-state gating at introspection

When introspection checks a token, the AS also evaluates the owning client's status:

```text
active =
    token.exists
    AND token.status == ACTIVE
    AND now < token.expires_at
    AND token.grant_is_valid
    AND client.status == ENABLED
    AND other_policy_checks_pass
```

If the client is disabled, the AS can return `{"active":false}` as soon as that state is observed. **There is no need to modify every access token record** if policy relies on client status at introspection time.

However, this model has a dangerous consequence: **if the client is re-enabled without revoking issued tokens, unexpired tokens can return to `active:true`**. Therefore a rule preventing token resurrection is needed, such as an issuance epoch/version or revocation watermark.

### 4.3. Irreversible revocation of issued tokens/grants

For security incidents or offboarding, the AS can:

- Transition the client to `DISABLED`.
- Revoke all related refresh tokens and authorization grants.
- Revoke active access tokens, or use an **invalidation checkpoint** to disqualify tokens issued before the event.
- Record an audit event; only allow creating new tokens after the client is re-enabled and goes through proper authorization/registration workflows.

This is the right approach when **re-enabling must not resurrect old tokens**. Revocation must be deployed consistently across multiple instances and reflected by Resource Servers via introspection/caching.

### Quick comparison

| Policy | Blocks new access tokens | Old access tokens | Risk on re-enable |
|---|---|---|---|
| Block issuance only | Yes | May remain active until expiry or separate revoke | Old tokens were never inactive |
| Dynamic gating on `client.status` | Yes | Inactive when AS sees client disabled | May **reactivate** without tombstone/version |
| Disable + revoke/grant invalidation | Yes | Invalidated per revocation state | Old tokens should not reactivate |

**There is no single universal mandatory policy across all cases under RFC 6749/7662.** Designers must choose based on risk, recovery requirements, and revocation latency targets.

## 5. Effects on OAuth endpoints

### 5.1. Authorization endpoint

When a disabled client sends an authorization request:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=<random-state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

The AS should refuse issuing **new authorization codes** to a client not permitted to use the authorization flow. Error display/redirect methods must obey redirect URI validation and authorization endpoint safety rules; never freely redirect to an untrusted URI just to report "client disabled".

### 5.2. Token endpoint with Authorization Code + PKCE

A client holding an authorization code issued **before disabling** still must not be allowed to exchange the code if policy specifies client status at token issuance must be enabled.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=sales-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

The AS checks the client, code, client binding, PKCE, redirect URI, grant, and current state. A cryptographically valid code **does not bypass** the client-disabled policy.

### 5.3. Token endpoint with refresh token

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

Even if the refresh token has not expired, the AS must verify the client is allowed to use the grant/credential and RT constraints. If the client is disabled, policy may:

- Deny refresh immediately.
- Revoke the RT family or grant if the event is a compromise response.
- Refuse issuing new scopes or audiences using the disabled client's old RT.

**Refresh tokens are only used at the token endpoint, never sent to Resource Servers.** If the AS uses rotation, disabling and RT consumption operations must be consistent so no additional valid tokens are created during the state transition.

### 5.4. Client Credentials grant

For a client `warehouse-sync` calling APIs under a service identity:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <warehouse-sync-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

The AS may only issue tokens if the client is eligible, authenticated, and authorized for the requested scope/resource. When `warehouse-sync` is disabled, the AS must block token issuance per policy. **The Client Credentials grant typically does not need refresh tokens**, because a confidential client can authenticate itself to request a new access token when permitted.

### 5.5. OAuth error codes at the token endpoint

There is no mandatory OAuth error code named `client_disabled`. Responses must reflect the **actual protocol error** and AS policy:

| Situation | Potentially appropriate response | Must not infer |
|---|---|---|
| Confidential client cannot authenticate because credentials were disabled | `invalid_client` per OAuth rules | "All users' opaque tokens are inactive" |
| Client identified but not permitted to use grant | `unauthorized_client` in appropriate context | "Authorization code has invalid syntax" |
| Authorization code/refresh token revoked, expired, wrong client | `invalid_grant` when appropriate | "System is experiencing an outage" |
| Token endpoint or token store failure | Service error (e.g., `5xx`) | "Client is definitely disabled" |

**Do not enforce a single error code across all implementations.** Different ASes may represent disabled policies through different valid responses; clients must handle denials safely without infinite retries or downgrading to weaker grants.

## 6. Client-disabled state in token introspection

This is the direct link to **opaque access tokens**. A Resource Server typically sends the token to the introspection endpoint and receives:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

When AS policy makes a disabled client's tokens inactive, the response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Under RFC 7662, `active:false` is the verification result that the token is inactive or not disclosed as active.** It is not required to specify why: the token may be expired, revoked, nonexistent, or subject to an AS client-disabled policy. The Resource Server should not need internal reasons to reject the credential.

### 6.1. If the AS only blocks new issuance

When the AS **does not** bind old access token state to client disabled, it may still return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

This **does not conflict with RFC 7662 structure** if that is the AS's token-state policy; however, it might fail system security requirements. Decide the policy upfront, especially for compromised-client incidents.

### 6.2. What else must the Resource Server check?

After receiving `active:true`, Orders API must:

1. Trust the right Authorization Server/introspection endpoint and validate response structure.
2. `active` must be exact boolean `true`.
3. Token must target `orders-api` via `aud` or a designed trusted audience mechanism.
4. Scope must contain `orders:read` for the read endpoint.
5. Token must still be within lifetime matching `exp` and policy.
6. Subject/tenant must have permission to access the **specific order**.
7. If the token is DPoP/mTLS-bound, verify sender proof/certificate when required.

If organizational policy requires APIs to know client state directly, this info can be provided through a separate trusted mechanism. However, **do not let every API directly query the client registry database** or guess from `client_id`; the AS needs a consistent state contract, and APIs themselves retain business permission checks.

### 6.3. Do not confuse introspection errors with client disabled

| AS response on introspection | Meaning | Resource Server handling |
|---|---|---|
| HTTP `200`, `{"active":false}` | Token inactive/not disclosed as active | Deny token, usually `401` |
| HTTP `200`, `{"active":true,...}` | Token still active per AS | Continue checking audience/scope/permissions |
| HTTP `401` from introspection | Resource Server calling AS failed to authenticate properly | **Integration error**, do not conclude user token was revoked |
| HTTP `429`, `5xx`, or timeout | No reliable fresh check result | Unexpired positive cache if policy permits; otherwise fail closed |
| HTTP `200` but malformed response schema | AS/integration returned non-contract data | Do not accept token; log contract error |

A system has a **separate registered client for the Resource Server to call introspection**. If **the Resource Server's introspection credentials** are disabled, the API can receive HTTP 401 at the introspection endpoint even though user access tokens belonging to other clients remain valid. These two clients **must not be conflated**.

## 7. Time window: disable does not necessarily take effect immediately

Even when the AS has a `client_disabled → active:false` policy, state may reach Resource Servers **non-simultaneously** due to caches and distributed architecture.

```mermaid
sequenceDiagram
    autonumber
    participant O as Quản trị viên
    participant A as Authorization Server
    participant R as Orders API
    participant K as Cache introspection
    R->>A: Introspect AT1
    A-->>R: active=true
    R->>K: Cache positive trong 20 giây
    O->>A: Disable client sales-portal
    A->>A: Đổi trạng thái và vô hiệu token theo policy
    R->>K: Request tiếp theo dùng AT1
    K-->>R: active=true còn TTL
    Note over R: Có thể cho qua trước khi cache hết hạn
    R->>A: Introspect sau TTL / invalidation
    A-->>R: active=false
    R-->>R: Từ chối credential
```

### 7.1. Sources of delay

- **Positive introspection cache:** API stored `active:true` for the token before disabling.
- **Client registry replication:** an AS instance still reads stale state.
- **Token store / grant store:** revocation or epoch updates have not propagated across nodes.
- **Intermediate layers:** API Gateway or sidecar holds its own cache.
- **In-flight requests:** a request verified prior to disabling may already be executing business logic.

A goal like "when a client is disabled, all requests are blocked within 5 seconds" must be designed as a **measurable SLO** covering all delay sources above, not merely the time to update one database row.

### 7.2. Cache TTL and token expiration bounds

A positive cache bound is typically designed as:

```text
ttl_cache = min(policy_ttl, max(0, token_exp - now))
```

When `exp` is absent, APIs need a tight contract TTL or must deny if `exp` is mandatory. If the system requires fast reaction to client disabled, one can:

- Reduce positive introspection cache TTL.
- Emit **invalidation** events to gateways and trusted Resource Servers.
- Re-check state on high-risk operations.
- Limit access token lifetimes and explicitly design revocation bounds.

**Do not** auto-extend caches when AS loses connectivity just to preserve availability. Unverified tokens and expired caches must lead to **fail closed** per policy.

## 8. Designing a state machine for client and token

A secure model should distinguish **client state**, **grant state**, **access token state**, and **refresh token state**:

```mermaid
stateDiagram-v2
    [*] --> ENABLED: Đăng ký client thành công
    ENABLED --> DISABLED: Admin / security disable
    DISABLED --> ENABLED: Re-enable có kiểm soát
    DISABLED --> DECOMMISSIONED: Offboarding vĩnh viễn
    ENABLED --> DECOMMISSIONED: Ngừng sử dụng
    DECOMMISSIONED --> [*]
```

This state machine **only illustrates the client lifecycle**. It does not mean access tokens change state simultaneously.

Tokens/grants can have their own states:

```text
Client:        ENABLED -> DISABLED -> ENABLED
Grant:         ACTIVE  -> REVOKED  (không tự phục hồi)
Refresh token: ACTIVE  -> REVOKED / CONSUMED
Access token:  ACTIVE  -> REVOKED / EXPIRED
```

### 8.1. Re-enable rule: preventing old tokens from "resurrecting"

Suppose a token has `exp` 30 minutes away. The AS uses a dynamic `client.enabled` check on introspection, so when the client is disabled the token becomes inactive. If an admin re-enables after 10 minutes, `client.enabled=true` could make the old token active again.

To prevent this in security incidents, the AS can use:

- **Irreversible revocation:** mark old grants/ATs/RTs revoked; never set them back to `ACTIVE` upon re-enable.
- **Security epoch/version:** increment `client_token_epoch` on every security disable; tokens store `issued_epoch`. On introspection, require `token.issued_epoch == client.current_epoch` (or compare per specific policy).
- **Revocation watermark:** store the earliest accepted issuance timestamp after a disable event, using a trusted clock and exact time-boundary handling.

**Epoch example:** token AT1 is issued at epoch 7. When the client is disabled, the AS increments epoch to 8 and blocks issuance. Upon re-enable, AT1 still carries epoch 7 so it **does not reactivate**. Only new tokens validly issued at epoch 8 can be accepted. This approach also requires checking client `ENABLED` state at issuance and introspection per policy.

## 9. State storage design on the Authorization Server side

An illustrative metadata model:

| Record | Field | Meaning |
|---|---|---|
| Client registration | `client_id` | Client identifier |
| Client registration | `status` | `ENABLED` or `DISABLED` per policy |
| Client registration | `security_epoch` | Version invalidating old tokens/grants |
| Client registration | `disabled_at`, `disabled_reason` | Timestamp and reason for auditing |
| Authorization grant | `grant_id`, `client_id`, `status` | Links grant to client and revocation state |
| Opaque access token | `token_fingerprint`, `client_id`, `grant_id` | Token lookup and issuance source identification |
| Opaque access token | `aud`, `scope`, `exp`, `status` | Introspection/permission data |
| Opaque access token | `issued_epoch` | Detects tokens from invalidated client generations |
| Refresh token | `family_id`, `status`, `absolute_exp` | Refresh and replay management |

This **is not an RFC-mandated schema**, only an implementable architecture. Opaque tokens should have sufficiently high entropy and can store fingerprint/HMAC instead of raw bearer tokens to reduce impact if the token store is exposed.

### 9.1. Illustrative record example

```json
{
  "client_id": "sales-portal",
  "status": "DISABLED",
  "security_epoch": 8,
  "disabled_reason": "suspected_credential_compromise",
  "disabled_at": "2026-12-05T03:00:00Z"
}
```

An issued opaque access token:

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "client_id": "sales-portal",
  "grant_id": "grant-123",
  "issued_epoch": 7,
  "aud": "orders-api",
  "scope": "orders:read",
  "status": "ACTIVE",
  "exp": 1796440200
}
```

Under an epoch policy, the AS returns `active:false` because **epoch 7 does not match epoch 8** even though the AT record still has `status=ACTIVE` and has not reached `exp`. Effective state is **the result of multiple conditions**, not a single `status` field.

## 10. Pseudocode: blocking issuance and introspecting tokens

The following snippets are **architectural pseudocode**, not replacing full OAuth logic (client authentication, PKCE, transactions, error mapping, secret management).

### 10.1. Checking client before issuing tokens

```text
issue_access_token(request):
    client = authenticate_or_identify_client(request)
    if not client.exists:
        return oauth_error_for_invalid_client

    if client.status != ENABLED:
        audit_denied_issuance(client.id, "client_disabled")
        return oauth_denial_per_endpoint_and_client_auth_policy

    grant = validate_grant_for_client(request, client)
    if not grant.valid or grant.revoked:
        return invalid_grant_or_protocol_error

    permissions = enforce_scope_and_audience(grant, client, request)
    if not permissions.allowed:
        return invalid_scope_or_target_as_applicable

    BEGIN_TRANSACTION
        lock_or_check_client_status_and_epoch_consistently(client.id)
        if client.status != ENABLED:
            ABORT_AND_DENY
        consume_one_time_grant_material_if_required(request)
        secret = secure_random_opaque_token()
        save_token(
            protected_hash(secret),
            client.id,
            client.security_epoch,
            grant.id,
            permissions,
            expiry,
            status=ACTIVE
        )
    COMMIT

    return access_token_response_with_no_store(secret)
```

**Why check twice?** Between reading client at request start and committing token issuance, an administrator may disable the client. The AS needs **a reliable serialization point** so tokens are not issued after disabling per contract. In real implementations, one can use transactions/locks, compare-and-swap, version checks, or equivalent synchronization mechanisms.

### 10.2. Checking validity when introspecting opaque access tokens

```text
introspect(request):
    caller = authenticate_and_authorize_introspection_caller(request)
    if not caller.allowed:
        return endpoint_authentication_or_authorization_error

    token = find_token_by_protected_fingerprint(request.token)
    if token missing:
        return {"active": false}

    client = load_client(token.client_id)
    grant = load_grant(token.grant_id)

    effective_active =
        token.status == ACTIVE
        AND now < token.exp
        AND grant is valid_for_token
        AND client.status == ENABLED
        AND token.issued_epoch == client.security_epoch
        AND other_token_policy_conditions

    if not effective_active:
        return {"active": false}

    if not caller_may_learn_metadata_for_token(caller, token):
        return {"active": false}

    return {
      "active": true,
      "client_id": token.client_id,
      "aud": token.audience,
      "scope": token.scope,
      "exp": token.exp,
      "sub": token.subject_if_applicable
    }
```

The pseudocode illustrates **a policy invalidating old access tokens based on client state + epoch**. If a product intentionally chooses a "block new issuance only" policy, introspection conditions will differ; do not take the pseudocode above to mean RFC 7662 mandates epochs for every AS.

Note that **metadata return policy** depends on caller permissions. Tokens unsuitable for the caller may receive `active:false`, helping prevent leaking info about others' tokens.

## 11. Consistency when disabling in distributed systems

When an AS runs multiple instances or has client registry replicas/caches, disabling a client must be an **observable and policy-enforced operation**, not just an admin UI update.

### 11.1. Race conditions to prevent

| Race | Risk | Mitigation |
|---|---|---|
| Disable occurs concurrently with issuing authorization code | New code may be issued after lock time | Check status at authorization endpoint and control operation ordering |
| Disable occurs concurrently with exchanging code at token endpoint | Access token issued after disable | Transaction/version check at commit time |
| Disable occurs concurrently with refresh token rotation | RT family can spawn new tokens outside policy | Atomic state check, grant/client version |
| Introspection reads replica with stale client state | Token continues reporting `active:true` | Appropriate read consistency, propagation/invalidation |
| Re-enable before revocation completes | Old tokens may be accepted again | Irreversible epoch/tombstone, controlled transitional states |
| Gateway and API cache introspection differently | Each request path has different lock latency | Multi-layer TTL/invalidation and end-to-end testing |

### 11.2. Ordering the disable procedure

An incident-response procedure can:

1. Write the disable event and increment security epoch **atomically**.
2. Block authorization and token endpoints for the client under the new state.
3. Mark or revoke related grants/RTs/ATs, if policy requires irreversible revocation.
4. Emit invalidation notices to trusted cache/gateway layers if present.
5. Verify introspection across AS instances yields expected results and measure latency.
6. Audit, revoke client credentials, investigate token exposure, and prepare a separate recovery workflow.

Do not treat "status updated in dashboard" as proof that all Resource Servers have rejected the token. Verify with real requests across scopes, audiences, and critical access paths.

## 12. Client disabled and other token types

### 12.1. Opaque access token

The AS can reflect client-disabled state directly in introspection, **if token-state policy is defined that way**. Resource Servers can receive `active:false` on re-check; however, positive caches may still cause lag.

### 12.2. Self-contained JWT access token

A Resource Server verifying only **JWT signature, issuer, audience, and `exp`** locally usually **does not automatically know a client was just disabled**. To revoke before `exp`, the system needs extra mechanisms such as:

- Short TTLs and accepting that expiration window.
- Central status checks, revocation lists, epoch checks, or token introspection if supported.
- Gateway/sidecar design verifying state from a trusted source.

Do not assume turning off a client in the AS automatically causes previously signed JWTs to fail validation at every API.

### 12.3. Refresh token

Refresh tokens must be sent to the **token endpoint**, bound to client/grant and rotation/sender-constraint policies. The AS must refuse refreshes when the client is ineligible, optionally revoking the RT family to prevent re-enable from reusing old credentials.

### 12.4. ID token in OpenID Connect

An ID token serves **user authentication to the client**, not as an access token for calling Resource Servers. A disabled client does not automatically make an old ID token "vanish" from an already-created application session; logout, session invalidation, and incident response workflows must be designed separately.

## 13. Fail-closed policy and resilience

When the AS cannot verify client/token state due to a database or registry failure:

- **At the token endpoint:** must not issue new tokens based on unverified client state; return appropriate service error and monitor.
- **At the introspection endpoint:** must not automatically return `active:true` when required data is missing. Also should not equate backend failures with nonexistent tokens by returning `active:false` if doing so causes misinterpretation and abnormal client behavior.
- **At the Resource Server:** if introspection times out/`5xx` and no unexpired positive cache is permitted by policy, deny safely (for instance returning HTTP `503` per contract).
- **When cache exists:** use only until approved TTL expires; never extend caches merely because of an AS outage.

### Monitoring signals

| Metric/event | Operational value |
|---|---|
| Client disabled events by reason, tenant, and environment | Audit permission changes, incident response |
| Token issuance attempts from disabled client | Detect clients still running or behaving anomalously |
| Refresh attempts and replay events after disable | Assess risk of old credentials |
| Introspection `active:false` for tokens linked to disabled client | Verify policy effectiveness |
| Replication lag and cache hit/miss | Measure window where tokens remain accepted |
| Revocation-to-denial latency (p95/p99, max per SLO) | Verify real-world revocation requirements |
| Re-enable/re-registration events | Detect out-of-process unlocks |

**Do not log raw bearer tokens, refresh tokens, or client secrets** for monitoring. Use event IDs or secure fingerprints/HMACs; restrict view permissions for disable reasons as they may contain sensitive investigation details.

## 14. Practical scenario: disabling a sales partner's client

An integration partner `partner-orders-app` calls `Orders API` using an opaque access token, with `scope=orders:read`, `aud=orders-api`. The active token has 15 minutes remaining. After detecting the partner's credentials were exposed, security disables the client and requires **preventing old tokens from reactivating**.

Chosen policy: **block issuance + increment security epoch + revoke related grants/RTs + introspection checks client state and epoch**.

| Time | Event | Correct result |
|---|---|---|
| 10:00:00 | AS issued opaque AT1 at epoch 4 | API can accept AT1 when aud/scope/permissions hold |
| 10:01:00 | API introspects AT1 and caches `active:true` 15 seconds | Cache valid until at most 10:01:15 |
| 10:01:03 | Admin disables client, increments epoch 5 | AS blocks new issuance and renders AT1 inactive on re-introspect |
| 10:01:04 | Partner uses old RT to request AT2 | Token endpoint denies |
| 10:01:05 | Request to API hits unexpired `active:true` cache | **May still be accepted** depending on cache policy |
| 10:01:15 | Cache expires, API re-introspects | AS returns `active:false`; API denies |
| 10:10:00 | Client re-enabled after credential remediation | Epoch-4 AT1 **does not reactivate** |
| 10:12:00 | Client executes new grant after valid recovery | Only new epoch-5 tokens with valid scope/audience are considered |

**Lesson from scenario:** disabling a client requires coordinating **client state, token metadata, refresh tokens/grants, introspection, and caching**. If blocking access within under 5 seconds is required, a 15-second cache TTL like in the example **does not meet it**, unless invalidation/another verification path guarantees the target.

## 15. Functional and security testing

Test cases should derive from **the published policy**, avoiding testing only the disable button on the admin UI.

| Test case | Condition | Expectation |
|---|---|---|
| Disable client before authorization request | Client already DISABLED | No new authorization code issued |
| Disable client when code already issued | Code unexpired yet client disabled | Token endpoint does not issue new access token |
| Disable client before refresh | RT unexpired | Refresh denied per policy |
| Disable client on Client Credentials grant | Confidential client credentials still match | Do not issue token because client not permitted |
| Old opaque AT and strong revocation policy | AT unexpired, client disabled | New introspection returns `active:false` |
| AS blocks new issuance only | Old AT unexpired | Introspection may remain `active:true`: test chosen policy accurately |
| Wrong audience | Token active but meant for another API | Resource Server denies |
| Insufficient scope | Token active, insufficient permissions | Resource Server denies, usually 403 |
| Separate introspection client disabled | RS fails to authenticate to AS | HTTP 401 from introspection, not attributed to user AT state |
| Positive cache before disable event | 15-second TTL | Measure lag; do not exceed accepted target |
| AS outage | No valid cache | Fail closed, never allow by guesswork |
| Disable concurrent with refresh rotation | Two AS instances and RT1 | No RT/AT issued contrary to policy |
| Re-enable after incident | Old token lower epoch | Old token does not auto-reactivate |
| Re-enable after issuance-only block | Token unrevoked | Behavior matches policy; do not assume revoked |
| Client status replication error | One replica holds stale state | Monitor and bound state lag |
| Permanent offboarding | Client decommissioned | Block new issuance, invalidate tokens/grants, and destroy credentials per policy |

Tests must run across **multiple AS instances, gateways, and Resource Servers**, because the outcome of a single introspection call does not reflect a full system with caches/replicas.

## 16. Common misconceptions

**"Disabling a client means all tokens immediately become `active:false`."** Not always true. RFC 6749 and RFC 7662 do not impose one universal policy; the AS must actively define how issued tokens are invalidated.

**"Blocking only the token endpoint is enough to handle exposed credentials."** Not certain. Issued access tokens can continue being used until expiration; serious incidents may require revocation or client-state gating.

**"`client_id` disabled means the user is also disabled."** False. A client is an application, while a user is a subject who may use many different clients; the two lifecycles are separate.

**"When a refresh token expires, old access tokens immediately become invalid."** Not by default. Policy linking grants/tokens and introspection state is needed.

**"Resource Server receiving HTTP 401 from introspection means the user's token was revoked."** False. The **Resource Server** itself might be using invalid introspection credentials.

**"As soon as AS returns `active:false`, every API cache updates immediately."** False. Positive caches can continue operating during their TTL; invalidation or appropriate TTLs are needed.

**"Re-enabling a client only affects new tokens."** Uncertain if the AS uses dynamic client status checks without epochs/revocation tombstones; unexpired old tokens could reactivate.

**"JWTs also automatically know the client was just disabled via their signature."** False. A JWT signature verifies integrity and issuer, not the latest client status.

**"When AS loses connection, tokens with old `client_id` can be temporarily accepted."** False. Without valid trusted verification evidence, it must **fail closed** per policy.

## 17. Checklist for implementing client-disabled policy

1. Clearly define **the meaning of DISABLED** in the product: block issuance, render old ATs inactive, revoke grants/RTs, or combine them.
2. Identify **disable reasons** (maintenance, incident, offboarding) and policies matching risk level.
3. Check client status at `/authorize` and `/token`, including codes/RTs issued before the disable event.
4. Ensure token issuance and disable have consistent **transaction/version checks**, preventing race conditions.
5. If old ATs must be revoked, implement **client-state gating**, revocation, or auditable epochs/watermarks.
6. Prevent old tokens from resurrecting upon re-enable if policy requires irreversible revocation.
7. Bind opaque tokens to client, grant, scope, audience, expiration, and state in a secure token store.
8. Introspection must return true effective state per policy; Resource Servers still check aud/scope/business permissions.
9. Separate **the client owning access tokens** from **the Resource Server client/credentials used for introspection**.
10. Protect endpoints/credentials with TLS, authorization, rate limits, and never log raw tokens.
11. Set introspection cache TTLs and invalidation mechanisms per **revocation SLO**; measure multi-instance lag.
12. Define how token endpoint and introspection errors are handled; never turn outages into guessed `active:true` or `active:false`.
13. Revoke RT families/grants during incident response, applying rotation/sender constraints per respective policies.
14. Test disable/re-enable with active ATs, RTs, authorization codes, Client Credentials, and cached APIs.
15. Audit client state changes, actor, reason, post-event token issuance, and validity check results.

## 18. Conclusion

**Client disabled** is an administrative/security state of an **application registration**, not a single standard state automatically mapped by OAuth 2.0 onto every access token. Blocking new token issuance, revoking grants/refresh tokens, and making **old opaque access tokens return `active:false`** are distinct policy decisions the Authorization Server must implement consistently.

A secure design must connect **client registry → token issuance → token/grant state → introspection → Resource Server cache and authorization**. When emergency access locking is needed, **issued tokens**, cache/replication lag, and **re-enable** behavior must all be controlled to avoid old credentials reactivating. Resource Servers continue checking audience, scope, expiration, and business permissions even when the AS confirms the token is active.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (OAuth 2.0 Token Introspection), RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP), and RFC 9700 (OAuth 2.0 Security Best Current Practice).
