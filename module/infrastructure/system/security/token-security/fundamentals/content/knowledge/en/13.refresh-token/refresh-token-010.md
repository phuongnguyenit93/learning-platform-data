# Replacing Refresh Tokens on Logout

## 1. On logout, should a refresh token be rotated or revoked?

In the **Refresh token** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, the question "**Replacing refresh tokens on logout**" requires distinguishing two operations that look similar yet serve opposite security purposes:

- **Refresh-token rotation**: during valid use of a refresh token at the token endpoint, the authorization server (AS) may issue a **new** refresh token and invalidate the **old** refresh token, helping sustain an authorized session and detect reuse of old tokens.
- **Refresh-token revocation**: on logout, authorization withdrawal, device loss, or detected credential exposure, the system **invalidates** the refresh token/grant so it can no longer request new access tokens. **Never issue a replacement refresh token for a session that just logged out.**

Therefore, if "replace" means minting a new token to continue using, **that is not the desired logout action**. If "replace" aims to strip validity from the old token, the proper way is normally to **revoke** the token/grant, close the application session, and delete credential copies controlled by the client.

> **Quick rule of thumb:** *Valid refresh to continue a session → may rotate. Logout to end a session → revoke and delete credentials; do not mint a new refresh token for that session.*

Suppose Alice logs into app `sales-dashboard`. The AS `https://auth.example.test` issued:

~~~text
Access token  AT-1: aud=orders-api; scope=orders.read; expires in 5 minutes
Refresh token RT-1: bound to client, Alice, grant/session per AS policy
~~~

Alice clicks **Log out**. If the app deletes only `AT-1` while leaving `RT-1` usable, another process or someone who copied the refresh token can request `AT-2` and keep accessing `orders-api`. Conversely, if the AS merely swaps `RT-1` for `RT-2` and hands it back to the client, the session in effect **continues**, rather than terminating.

This lesson focuses on **logout semantics**, coordinating revocation/rotation and token families, multi-device handling, concurrent-refresh races, differences between JWT and opaque tokens, OIDC logout, and safe implementation with Java/Spring.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **rotate**, **revoke**, **delete local token**, **terminate session**, and **identity-provider logout**.
2. Explain why logout must stop **minting new access tokens**, yet does not automatically invalidate all unexpired access tokens.
3. Design revocation flows per RFC 7009 and scoped to individual sessions/devices or all sessions.
4. Handle refresh-token rotation, token-family reuse, in-flight refresh requests, and network failures during logout.
5. Apply solutions in Java/Spring Security applications and build positive/negative test suites for logout.

## 2. Access token, refresh token, and login session lifecycles

Three entities must be managed independently:

| Entity | Where is it used? | When does it lose validity? | What must logout consider? |
| --- | --- | --- | --- |
| **Access token (AT)** | Client presents to resource server, e.g., `orders-api` | Per `exp`/TTL, revocation, or RS policy | Unexpired ATs may remain usable post-logout if RS only verifies JWTs offline |
| **Refresh token (RT)** | Client presents to **AS token endpoint** to request new ATs | Expiry, revocation, rotation, binding mismatch, or grant policy | Must block the logged-out session's RT from obtaining new ATs |
| **Application session** | BFF/backend or browser cookie/session | Logout, idle/absolute timeout, session invalidation | Must close session and prevent the system from reusing stored RTs |
| **OP/SSO session (OIDC)** | Session at OpenID Provider/identity provider | OIDC logout, SSO and IdP policies | Closing an app session does not necessarily close the SSO session; SSO logout does not imply revoking all tokens |
| **OAuth grant/consent** | AS records approved permission relationships | Grant/consent revocation or AS policy | Logging out one device does not necessarily erase consent or grants shared across devices |

**Access tokens and refresh tokens differ in more than TTL.** ATs call APIs; RTs are sensitive credentials to **mint new ATs**. For JWT ATs, RSes can verify signature, issuer, audience, `exp`, and scope without asking the AS. For opaque ATs, RSes typically use AS introspection. Both AT types can carry **bearer** semantics and be replayed if exposed.

### 2.1. Why deleting cookies or access tokens alone is insufficient

Suppose at 10:00:

~~~text
09:59:00  Client holds AT-1, RT-1.
10:00:00  Alice clicks Logout.
10:00:01  App deletes AT-1 and the browser session cookie.
10:01:00  An actor still possessing RT-1 sends POST /token.
10:01:01  AS is unaware of logout/revocation, issues AT-2.
~~~

While an RT remains usable and a client/actor qualifies at the token endpoint, access can still be sustained. Logout must terminate **renewal capability**, not merely erase displayed values on the device.

Conversely, if RT is revoked at 10:00 while AT-1 has `exp=10:04`, an RS validating JWTs offline may still accept AT-1 until expiration (unless extra revocation/state checks exist). Hence, designs must state **effective logout latency per API** and never promise logout "instantly blocks every request" if architecture cannot achieve it.

### 2.2. A logically secure model

~~~mermaid
flowchart TD
    A["Active login session"] --> B{"User requests Logout?"}
    B -->|"No"| C["Access token nears expiry"]
    C --> D["Client uses RT to request new AT"]
    D --> E{"AS allows refresh and rotation?"}
    E -->|"Yes"| F["Store new AT/RT under same session"]
    F --> A
    E -->|"No"| G["Require re-authentication/re-authorization"]
    B -->|"Yes"| H["Mark session no longer refreshable"]
    H --> I["Revoke related RT / grant at AS"]
    I --> J["Invalidate session and clear local credentials"]
    J --> K["RS rejects old AT upon expiry or when revocation mechanism takes effect"]
~~~

The diagram depicts **security goals**, not a rule that all steps succeed in one transaction. The AS may be remote; if a revocation call times out, the app must record an **uncertain state** and run recovery procedures rather than reporting that the AS revoked successfully without evidence.

## 3. Rotation during refresh vs. revocation on logout

### 3.1. Rotation: sustaining sessions while detecting RT reuse

A rotation-enabled refresh-token family can be illustrated as:

~~~text
RT-1 --valid refresh--> RT-2 --valid refresh--> RT-3
       RT-1 invalid            RT-2 invalid
~~~

RT-1 and RT-2 become invalid after proper use, while `RT-3` is the **active** credential continuing the session. If `RT-1` is re-sent after rotation, the AS can treat it as a **refresh-token replay** signal, then act per policy by rejecting the request and potentially revoking the token family.

Note: refresh-token rotation is a widely adopted replay-detection mechanism, particularly for public clients. **Not every AS rotates**, nor do all ASes share identical tolerance windows or reuse detection. Clients must know the provider's contract.

### 3.2. Revocation: ending credential usability

When Alice logs out, the system's objective is typically:

~~~text
Currently active: RT-3
Logout:           revoke RT-3 and corresponding grant/session
Post-logout:      RT-3 cannot obtain AT-4
                  Do not issue RT-4 to sustain the logged-out session
~~~

If the AS keeps an `ACTIVE/CONSUMED/REVOKED` state table and token families, it must act on the **latest** token. Revoking only a long-ago rotated RT-1 **does not guarantee** active RT-3 is invalidated—this depends on whether the AS revokes single tokens or grants/families. Do not assume every AS revokes the entire family upon receiving an ancestor token.

### 3.3. Comparing design decisions

| Question | During a normal refresh | On logout |
| --- | --- | --- |
| Should the session continue? | Yes, if grant and policy remain valid | No |
| Can a new access token be minted? | Yes | No new minting for the logged-out session |
| Is a new refresh token issued? | Possibly, when rotation is enabled | Not for sustaining the logged-out session |
| Is the old RT invalidated? | Yes under rotation; AS-dependent if RT is reusable | Must revoke matching RT/grant |
| Must local client credentials be cleared? | Usually update AT/RT pair safely | Yes, along with session and token cache |
| How are unexpired ATs handled? | Continue per RS policy | Require dedicated revocation/TTL policy |
| What issue do network errors cause? | Unknown whether rotation committed | Unknown whether AS revocation succeeded |

**Never use "replace refresh token" as an umbrella action name for both refresh and logout.** Clearer API names like `rotateOnRefresh`, `revokeOnLogout`, and `terminateSession` prevent business-logic bugs.

## 4. OAuth 2.0 Token Revocation (RFC 7009)

RFC 7009 defines the **token revocation endpoint**: the client asks the AS to invalidate an issued token. For logout, the typical target is the refresh token, since it allows continuing to obtain new access tokens.

### 4.1. Refresh token revocation request

A confidential client can call the AS:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=<urlencoded-refresh-token>&token_type_hint=refresh_token
~~~

Explanation:

- `token` is the credential value **to be revoked**, properly form-encoded.
- `token_type_hint=refresh_token` is a **lookup hint** for the AS, not a field changing token semantics. The AS must still verify the token and appropriate client permissions.
- Confidential clients must authenticate via their registered **client authentication method**; not every client uses Basic. Public clients have their own client-identification contracts and must not fake secrets in browsers.
- HTTPS/TLS is mandatory so RTs do not leak in transit; never use URL query parameters or log raw request bodies.

Example response:

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

Under RFC 7009, the AS **returns HTTP 200 when a revocation request is processed successfully, even if the submitted token was already invalid**. Clients must not infer from 200 that "the token definitely existed," nor ask the AS which user owned it. Client authentication failures or unsupported revocation may return error responses; apps must classify errors and never report remote success without AS confirmation.

### 4.2. Does revoking RT cancel related access tokens?

RFC 7009 requires ASes to support revoking **refresh tokens** (when revocation is supported) and permits revoking access tokens; revoking an RT **may** invalidate access tokens of the same grant per AS policy/capability. However:

- Never assume **every issued JWT AT is rejected immediately**: RSes validating JWTs offline may remain unaware of revocation.
- If immediate blocking is required, introspection/denylists, session-state lookups, token versions, event-driven invalidation, or equivalent mechanisms aligned with SLAs are needed.
- When opaque access tokens are checked at the AS, `active:false` can reflect revocation quickly, yet **introspection caches** still introduce a delay window.

Logout must not rely on assuming "revoking RT ends every API request." Concrete behavior must be designed per token type and each RS.

### 4.3. Can revocation requests be retried?

Resending a revocation request for the **same token** is generally safe toward the goal of "token unusable": the AS treats an already-invalidated token as invalid and returns 200 per RFC 7009. However, retries must still:

1. Respect quotas/rate limits, timeouts, and backoff; avoid retry storms.
2. Protect refresh tokens held for retries; avoid writing plaintext carelessly into logs/queues.
3. Bind requests to the **right client and session**; never accidentally revoke another user's/device's grant.
4. Recognize that if the session rotated, **revoking an old RT might not revoke the new RT** unless the AS supports family/grant revocation.

Thus, "revocation has idempotent effect" **does not automatically resolve** refresh-token rotation races during logout. Clients and ASes must ensure they terminate the right grant/session/family per contract.

## 5. Secure logout flow: block refresh, revoke, delete, and confirm

For backend-for-frontend (BFF) apps or web backends storing refresh tokens server-side, **two goals** can be separated:

1. **Local logout:** stop using sessions/tokens in your own app even if the AS is temporarily unreachable.
2. **AS revocation:** attempt to revoke the refresh token/grant from the AS so the credential cannot continue to be used elsewhere.

An illustrative sequence:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant B as Browser
    participant APP as BFF / Application
    participant DB as Session + Token Store
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>B: Select Log out
    B->>APP: POST /session/logout (CSRF/session checks)
    APP->>DB: Mark session LOGGING_OUT, block new refreshes
    APP->>DB: Read active RT for session/grant
    APP->>AS: POST /revoke (matching RT + client auth)
    alt AS confirms
        AS-->>APP: 200 OK
        APP->>DB: Mark revoked/closed, delete stored token
    else AS error/timeout
        AS-->>APP: Error or unknown outcome
        APP->>DB: Close local session; save safe retry state if needed
    end
    APP-->>B: Clear local cookie/session and return local logout result
    Note over RS: Unexpired AT follows separate revocation/TTL policy
~~~

**Exact ordering depends on architecture**: calling the AS is a network operation outside local database transactions; one cannot assume all steps form a single ACID transaction. What matters is that no thread continues refreshing once logout is decided, and local state is clean even before AS revocation is confirmed.

### 5.1. Minimum required steps

1. **Authenticate the logout request and protect against CSRF** for auto-sent browser session cookies; prevent user A from logging out user B via arbitrary session IDs.
2. **Atomically mark the session/grant as closing** and reject new refresh operations.
3. **Coordinate with in-flight refreshes** to identify the current refresh token; avoid mistakenly revoking an ancestor token and missing the new one.
4. **Call the revocation endpoint** with the registered client authentication method; bound timeouts and protect credentials.
5. **Invalidate local sessions, clear token caches/records**, and destroy cookies or client credentials per design.
6. **Record remote revocation confirmation status**. Without a reliable 200, never record "revoked at AS"; establish retry/reconciliation or alerting per risk.
7. **Apply policy for unexpired ATs**: short TTLs, introspection/denylists, or session/ACL checks when immediate logout is required.

For browser apps, never equate closing tabs, clearing localStorage, clearing frontend cookies, and revoking credentials at the AS. With a BFF, RTs should stay on the protected backend; the browser holds only an app session via `HttpOnly`, `Secure`, and appropriate `SameSite` cookies alongside CSRF defenses.

## 6. Race condition: refresh token rotated right during logout

The easiest bug to trigger occurs when two operations arrive close together:

- **Request A:** refreshes access token using `RT-1`; AS issues `RT-2`.
- **Request B:** user clicks logout; app holds stored `RT-1` and sends revoke for `RT-1`.

If revoking an old RT does not cascade revocation across the entire grant/family, `RT-2` may remain usable. The app reports "logout succeeded," yet a **living new refresh token** exists unrevoked.

~~~mermaid
sequenceDiagram
    autonumber
    participant F as Refresh worker
    participant L as Logout handler
    participant S as Session/token store
    participant AS as Authorization Server
    F->>S: Read RT-1 while session ACTIVE
    F->>AS: POST /token refresh_token=RT-1
    L->>S: Read RT-1
    L->>AS: POST /revoke token=RT-1
    AS-->>F: Issues AT-2, RT-2 (order depends on race)
    F->>S: Write RT-2?
    Note over F,L: If logout does not block writing and revoke RT-2, session retains live credential
~~~

### 6.1. Four necessary invariants

1. **Once a session enters logout state, no new refreshes may start.**
2. **In-flight refresh results must never "resurrect" a closed session.** Refresh workers must check version/status before writing new AT/RT.
3. **Logout must resolve the current RT token**, or revoke the **grant/family** via AS-supported mechanisms rather than sending only an ancestor token and assuming it suffices.
4. **If a refresh completes after local logout decided to close the session, the newly received RT must be handled safely** (e.g., revoked in reliable cleanup), never saved for further use.

These invariants must hold under multi-threaded/multi-pod execution. A `synchronized` block in one JVM does not protect workers running in another JVM.

### 6.2. Session state model

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> REFRESHING: Claim refresh lock
    ACTIVE --> LOGGING_OUT: User logout
    REFRESHING --> ACTIVE: Save new AT/RT if session still valid
    REFRESHING --> LOGGING_OUT: Logout recorded
    LOGGING_OUT --> REVOKING: Identify final RT/grant and request revoke
    REVOKING --> CLOSED: Remote revoke confirmed + local cleanup
    REVOKING --> CLOSED_PENDING_REVOKE: AS timeout/error
    CLOSED_PENDING_REVOKE --> CLOSED: Reconciliation confirmed or expired
    CLOSED --> [*]
~~~

State names are implementation examples, not standard OAuth enums. **`CLOSED_PENDING_REVOKE` means the client logged out locally while remote revocation remains unconfirmed**, not a promise the RT is invalid at the AS. Keep minimal metadata for reconciliation; if an RT must be kept for retries, protect the credential in restricted-access storage and delete immediately upon completion.

### 6.3. Coordinating with locks/leases or a token broker

In a multi-instance BFF, coordinate on the **same grant/session key**:

~~~text
logout(session):
    atomically mark session as LOGGING_OUT
    block new refresh requests
    wait for / coordinate with already-running refresh
    read currently active RT or grant identifier
    revoke RT or grant at AS
    clear session and token cache
    if revocation outcome unknown:
        register secure reconciliation; never report remote success
~~~

If the AS supports **grant/session/family revocation**, that mechanism handles continuously rotating RTs much better than revoking individual tokens. If only RFC 7009 token revocation exists, the app needs strict rules around the final RT and in-flight refresh calls.

Holding a database transaction open across HTTP calls to an AS can lock resources for too long and is unsuitable for many systems. Instead, use a state machine + version/CAS, a serialized token broker, leases/fencing, and post-refresh cleanup. Every option must handle crashes, lease timeouts, and retries so no new RT slips through.

### 6.4. Lost update: new RT overwrites after logout

Suppose the token store holds:

~~~json
{
  "session_id": "sess-alice-device-1",
  "status": "ACTIVE",
  "version": 20,
  "refresh_token": "<encrypted-RT-1>"
}
~~~

A refresh worker reads version 20; concurrently, logout flips status to `LOGGING_OUT`, version 21. When the worker receives RT-2 and tries to write, the CAS statement must require:

~~~text
UPDATE session_token_store
SET access_token = :newAT,
    refresh_token = :newRT,
    version = version + 1
WHERE session_id = :session
  AND status = 'ACTIVE'
  AND version = :oldVersion;
~~~

If the update matches zero rows, the worker **must not write RT-2 and treat the session as ACTIVE**. Yet CAS alone does not guarantee RT-2 was revoked at the AS; cleanup/grant revocation is still required. Conversely, logout must wait for or observe any running refresh worker before deciding the final credential to revoke.

### 6.5. Never "fix" races by disabling rotation

Some systems provide a short reuse grace period for refresh token rotation. That is an AS-specific choice, not a reason for apps to skip synchronization or allow old RTs to be reused indefinitely. An overly long grace period can let someone holding an old RT keep obtaining tokens after the user logged out.

**Proper defense:** coordinate refresh/logout, identify the right session/grant, and keep AS and local state consistent—never weaken replay detection to hide race bugs.

## 7. Single-device logout, all-device logout, or full grant revocation?

"Log out" is a business requirement requiring explicit **scope**. Alice may use the same OAuth client on her laptop and phone, or have multiple browser sessions; those sessions may or may not share one grant/refresh-token family depending on the AS.

| Action | Goal | Required controls | Risk if wrong |
| --- | --- | --- | --- |
| **Log out current session** | Close one browser/app session | Destroy local session and that session's specific RT/grant | Revoking a shared token logs out every device |
| **Log out one device** | Block a lost device or user-selected device removal | Bind device/session ID to RT family, revoke exact family | Clearing cookies on another device does not block stolen RT |
| **Log out all devices** | Terminate all related user/client sessions | AS session/grant management, session version/denylist, revoke matching RT families | Revoking only one visible RT and claiming all devices are blocked |
| **Revoke app authorization** | Stop client from reusing approved grant | Revocation/consent management at AS | Local logout leaves app auto-authorized when user returns |
| **Lock account / incident response** | Block unauthorized activity across the account | Invalidate sessions/grants per policy, update RS/ACLs, and audit | Revoking only RT leaves long-lived ATs usable |

OAuth 2.0 does not define a universal "logout all devices" API across providers. RFC 7009 revokes the **supplied token** per AS relationships and policy; per-device, per-user, or grant-wide revocation requires a **specific contract with the AS/IdP**.

### 7.1. Never infer from `sub` or `client_id` alone

A JWT access token with `sub=alice` and `client_id=sales-dashboard` does not reveal all active RTs belonging to Alice. Session IDs, device bindings, RT family IDs, and grant IDs are usually **internal AS state**, not automatically present in JWTs.

To support "log out all devices," the AS or session management system must store session/grant relationships securely and verify the caller is authorized to execute the action. Never let a browser supply an arbitrary `user_id` to revoke everyone else's tokens.

### 7.2. Multi-tenant and machine identities

If user Alice belongs to tenant A and tenant B, logging out within tenant A may have a different policy from logging out of her account across all tenants. Revocation must enforce an explicit **user/client/tenant/resource scope**.

For machine-to-machine `client_credentials`, there is normally no end-user login session and **refresh tokens are not recommended**. "Service logout" might mean halting the workload, revoking grants/tokens if supported by the AS, rotating client secrets/certificates, or terminating workload identity. **Never apply user logout and RT rotation models to every service account.**

## 8. OIDC logout, SSO logout, and OAuth revocation are different mechanisms

In OpenID Connect (OIDC), a **Relying Party (RP)** is an application using login via an OpenID Provider (OP). A user may hold:

1. A session/cookie **at the RP application**.
2. A login session **at the OP/Identity Provider** for SSO.
3. Access tokens and refresh tokens issued to the RP under OAuth/OIDC.

Closing one of the three layers does not automatically close the other two.

### 8.1. RP-Initiated Logout

OIDC RP-Initiated Logout 1.0 describes how an RP asks an OP to log out an end user via `end_session_endpoint`, with supported parameters such as `id_token_hint`, `post_logout_redirect_uri`, and `state`. Redirecting to the OP to close an SSO session is **different from an RFC 7009 POST revocation**.

Illustrative flow:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant RP as Application / Relying Party
    participant OP as OpenID Provider
    U->>RP: Logout
    RP->>RP: Lock refresh, close local session
    RP->>OP: Revoke refresh token/grant via AS (if policy requires)
    RP-->>U: Redirect to end_session_endpoint
    U->>OP: Request SSO session termination
    OP-->>U: Redirect back to RP per policy
~~~

This is a conceptual flow. When revocation is called, conditions for OP logout acceptance, `id_token_hint`, allowed post-logout URIs, and session coupling depend on the IdP and OIDC profile. **Never assume `end_session_endpoint` always revokes refresh tokens** or immediately expires active ATs at every RS.

### 8.2. Front-channel and back-channel logout

OIDC Front-Channel Logout and Back-Channel Logout specs describe how an OP notifies RPs of logout events. Back-channel logout uses a **logout token** with its own claims/profile for the RP to process; **a logout token is neither an access token nor a refresh token**.

An RP receiving a logout notification must verify the token/message per profile, issuer, audience, session ID/subject, and replay requirements, then invalidate matching sessions. If the RP must revoke stored refresh tokens, a **dedicated step/token policy** is required, not merely deleting UI sessions.

### 8.3. Logging out of RP while still logged into SSO

Alice logs out of `sales-dashboard`; the RP deletes its session cookie and revokes the RT. If the OP session stays active, the next time Alice visits the app she may be silently signed back in via the OIDC authorization flow, depending on `prompt`, OP policy, and existing consent. That **does not prove** the prior logout failed: the old RP session closed, while SSO stayed alive.

If the product requirement is "full SSO logout," support is needed at both the OP and RPs alongside token/grant management. Never promise logging out across all apps solely by deleting a local cookie.

## 9. JWTs, opaque tokens, and logout effectiveness at resource servers

On logout, the AS can invalidate RTs/grants; however, unexpired **bearer access tokens** still require separate control.

| Access token model | How RS verifies | What happens post-logout | What is needed to block fast |
| --- | --- | --- | --- |
| **Self-contained JWT AT** | Signature/JWKS, `iss`, `aud`, `exp`, scope | May remain valid until `exp` if checked offline only | Denylist, session-version check, introspection, or equivalent state policy |
| **Opaque AT** | AS introspection or trusted state mechanism | AS can return `active:false` if token/grant was revoked | Short cache TTLs and ensuring revocation takes effect at AS |
| **Sender-constrained AT** | JWT/opaque validation + DPoP/mTLS proof | Copying token string alone cannot call API; unexpired token still exists per policy | Combine revocation, expiry, audience/scope, and private-key protection |

### 9.1. Why not arbitrarily rotate signing keys when a user logs out?

JWT signing keys are typically shared across **many** tokens, clients, and users. Deleting a public key from JWKS or rotating signing keys every time one person logs out rejects valid tokens of other users and destabilizes the system. **Revoking one session** needs a mechanism at the right granularity: token ID, grant/family/session, or server-side policy.

Key rotation serves lifecycle management and incident response when a **signing key is compromised**, not routine user logout.

### 9.2. An example of the AT survival window

~~~text
10:00  AS issues AT-1 (exp=10:05) and RT-1.
10:01  Alice logs out; AS revokes RT-1.
10:02  Someone holding stolen AT-1 calls orders-api.
10:05  AT-1 expires.
~~~

- If `orders-api` only verifies JWTs offline, the 10:02 request **may** succeed if the token is otherwise valid, authorized, and lacks logout-state checks.
- If `orders-api` has an accurate, up-to-date session revocation lookup, the 10:02 request is rejected.
- If it is an opaque AT and introspection returns `active:false`, the RS can reject; if a stale `active:true` cache entry remains valid, there may be latency.

**Product requirements must specify:** Does logout block refreshing immediately once revocation confirms, or must it also block **all current access tokens** within at most N seconds? Those two assurance levels demand different architectures.

## 10. When AS revocation cannot complete: network failures and uncertain outcomes

A logout request can fail because:

- AS times out before/after processing revocation.
- Network is down between BFF and AS.
- Client authentication to the revocation endpoint fails.
- AS returns 5xx, 429, or does not support the endpoint per configuration.
- Browser closes the page before frontend receives a response.

**One cannot infer "AS did not revoke" from a timeout alone**, nor can one infer "AS definitely revoked." Outcomes must be classified:

| State | What does the client/app know? | Appropriate action |
| --- | --- | --- |
| Revocation returns 200 from trusted AS | AS processed request per protocol | Close local session, delete tokens; monitor AT policy |
| AS returns `invalid_client` | AS rejected client authentication | Close local session, fix credentials/config; never mark remote revoked |
| Timeout or connection reset | Remote outcome unknown | Close local session and record pending state for safe reconciliation |
| AS lacks expected endpoint | No RFC 7009 revocation guarantee | Need another IdP API, TTL/RS state policy, or redesign |
| Refresh/rotation race still running | Final RT may differ from the one just revoked | Coordinate workers, revoke exact RT/grant, never mark completed prematurely |

### 10.1. Choosing accurate UX

You can complete **local logout** and return the user to a logged-out screen even if remote revocation fails, because keeping the user logged in just to wait for the AS can be dangerous. However, the system **must not claim** all refresh tokens were revoked at the AS or all API sessions were terminated.

In sensitive apps, display a clear message that the session on this device ended while terminating linked sessions on remote systems could not be confirmed, along with guidance to change passwords or revoke devices if needed. UX design must follow the threat model and product requirements.

### 10.2. Safe revocation retries

If the app needs to retry, protect the data used for retries:

1. Use an encrypted state queue or short-TTL secure secret reference with restricted read access.
2. Bind jobs to a specific issuer/client/grant/session; never mix users or tenants.
3. Use bounded retries/backoff/jitter; respect `Retry-After` if applicable.
4. Delete raw RTs/secret references immediately once revocation is confirmed or tokens expire per policy.
5. Monitor failures with correlation IDs **containing no raw tokens**, and alert on growing backlogs.

With many ASes, retaining RTs for retries creates extra storage risk; a better choice may be **revoking grants using a non-credential handle** if the IdP offers a suitable API. Never build broad RT storage solely to polish UX.

## 11. Java/Spring Security: integrating logout and refresh-token revocation

In a Spring Boot application using Spring Security OAuth2 Client, an `OAuth2AuthorizedClient` may contain an access token and a refresh token. Deleting the authorized client record **affects only where the app stores tokens**; it does not automatically call the authorization server's revocation endpoint.

### 11.1. Local logout with Spring Security

Example of a servlet app using session cookies:

~~~java
@Configuration
@EnableWebSecurity
class ApplicationSecurity {

    @Bean
    SecurityFilterChain filterChain(
            HttpSecurity http,
            LogoutHandler refreshTokenLogoutHandler) throws Exception {

        http.logout(logout -> logout
                .logoutUrl("/logout")
                .addLogoutHandler(refreshTokenLogoutHandler)
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

This example illustrates Spring Security's logout layer: ensure CSRF configuration, session storage, and cookie names match your app. Never disable CSRF just to make POST `/logout` easier to test. If the app is a stateless API using bearer tokens only, there will be no servlet session to destroy; instead, design revoke/grant endpoints at the proper authorization layer.

### 11.2. Reading the refresh token of the right authorized client

An illustrative `LogoutHandler`:

~~~java
@Component
class RefreshTokenLogoutHandler implements LogoutHandler {

    private final OAuth2AuthorizedClientService authorizedClients;
    private final LogoutCoordinator logoutCoordinator;

    RefreshTokenLogoutHandler(
            OAuth2AuthorizedClientService authorizedClients,
            LogoutCoordinator logoutCoordinator) {
        this.authorizedClients = authorizedClients;
        this.logoutCoordinator = logoutCoordinator;
    }

    @Override
    public void logout(
            HttpServletRequest request,
            HttpServletResponse response,
            Authentication authentication) {

        if (authentication == null) {
            return;
        }

        String registrationId = "sales-dashboard";
        String principalName = authentication.getName();

        // Coordinate per exact session/grant before revoking.
        logoutCoordinator.freezeAndRevokeOrSchedule(
                registrationId, principalName, request.getSession(false));

        // Deletes only local authorized-client record; this is
        // NOT OAuth token revocation at the authorization server.
        authorizedClients.removeAuthorizedClient(
                registrationId, principalName);
    }
}
~~~

**Important:** `LogoutCoordinator` is an **application interface/abstraction** not provided out of the box by Spring Security and not defined in the snippet; `freezeAndRevokeOrSchedule` must be implemented by developers per policy:

- Lock/mark the logging-out session before workers start refreshing.
- Locate the newest RT and any in-flight refresh operations, synchronizing across nodes.
- Call AS revocation (or family/grant API if supported) with proper client authentication.
- Store confirmed or pending state, handling timeouts/retries safely.
- Ensure other users' or devices' sessions are unaffected.

The snippet is not a complete production solution: `registrationId + principalName` **may not distinguish multiple browser sessions** of the same user/client if storage shares authorized clients; apps need a session/grant key matching their storage model. Calling a method before `removeAuthorizedClient` also **does not create a transactional guarantee** between the local database and remote AS.

If the app uses an `OAuth2AuthorizedClientRepository` binding tokens to the HTTP session instead of `OAuth2AuthorizedClientService`, retrieve and delete credentials via that matching repository/session; never assume all setups share the same store.

### 11.3. Calling the revocation endpoint over HTTP

A server-side revocation client can use Spring `RestClient` with a form body:

~~~java
MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("token", currentRefreshToken);
form.add("token_type_hint", "refresh_token");

ResponseEntity<Void> response = restClient.post()
        .uri("https://auth.example.test/oauth2/revoke")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .headers(headers -> headers.setBasicAuth(
                registeredClientId, protectedClientSecret))
        .body(form)
        .retrieve()
        .toBodilessEntity();
~~~

In the example, `restClient`, `currentRefreshToken`, `registeredClientId`, and `protectedClientSecret` are securely managed/configured values; never hardcode real secrets or RTs. Use **HTTP Basic** only when the AS registered `client_secret_basic`; if using `private_key_jwt`, mTLS, or another method, configure the right client authentication.

`RestClient.retrieve()` may throw exceptions on HTTP error statuses per configuration. Production code needs timeouts, token masking in logs, redirect limits, `200`/`4xx`/`5xx` classification, and **unknown outcome** handling. Never read `currentRefreshToken` from browser-supplied request parameters when the backend owns the session/RT; logout requests should identify the session via protected authentication/cookies.

### 11.4. Do not let logout handlers leave room to mint new RTs

A clean organization uses **dedicated coordination**:

~~~text
LogoutCoordinator.freezeAndRevokeOrSchedule(grantKey):
    atomically:
        mark grantKey as LOGGING_OUT
        reject any new refresh acquisitions for this grantKey

    await/coordinate any in-flight refresh with a bounded deadline
    finalGrant = read current AS grant/family handle (if supported)
    finalRt    = read newest protected RT for this grantKey

    if finalGrant is available:
        revoke grant/family using AS-specific authorized API
    else if finalRt is available:
        POST /revoke with finalRt and correct client authentication

    if remote outcome is confirmed:
        mark revoked/closed
    else:
        mark local closed + remote revocation pending

    remove local token references and invalidate application session
    ensure any late refresh result cannot restore session
~~~

This is **pseudocode**, not an actual Spring API. Availability and syntax of `grant/family handle` depend on the IdP. When only RFC 7009 token revocation exists, resolve races via the token manager/AS semantics rather than assuming the endpoint revokes the entire family.

### 11.5. Using OIDC logout handlers differs from RT revocation

In OIDC apps supporting RP-Initiated Logout, Spring Security provides logout utilities such as `OidcClientInitiatedLogoutSuccessHandler` (depending on version). It can redirect the browser to the OP's logout endpoint. **It does not automatically guarantee the refresh token was revoked via RFC 7009**, does not ensure every RS blocks unexpired ATs, and does not replace RT/grant revocation logic when policy requires it.

Therefore, in combined OIDC + OAuth logout designs, specify clearly:

~~~text
Local application session cleanup
    + Refresh token/grant revocation at AS
    + OIDC OP session logout if user requests it
    + Access-token invalidation strategy at resource servers
~~~

Each step can fail independently; the system must compute state and user messaging accordingly.

## 12. Storage practices, theft detection, and credential protection

Because an RT can outlive an AT, it often carries higher value to attackers. If an RT leaks before logout, an attacker might try refreshing for new ATs or rotating the RT, causing the legitimate client to hit `invalid_grant`. Proper logout must therefore be backed by **protection from issuance onward**:

| Defense layer | Example | Role |
| --- | --- | --- |
| **Storage** | BFF keeps RT in encrypted token store, least privilege; native apps use appropriate secure storage | Reduces ability to extract RT |
| **Transport** | HTTPS/TLS, proper client authentication, never forward RT to RS | Prevents credential leaks in transit |
| **Rotation/replay** | RT rotation and old-RT reuse detection; token family tracking | Detects competing use of copied RTs |
| **Sender constraint** | Sender-constrained refresh tokens when AS and client support | Makes copied token strings hard to use alone |
| **Lifetimes** | Idle/absolute expiry, revoke on grant closure | Limits ability to sustain sessions indefinitely |
| **Authentication & authorization** | Check client binding, grant/consent, and tenant on refresh | Prevents using RT for wrong client or permissions |
| **Revocation** | RFC 7009 or AS grant/family revocation | Blocks obtaining new ATs post-logout |
| **Monitoring** | Refresh reuse events, failed revocations, anomalous token issuance | Detects and responds to compromise |

### 12.1. Refresh-token rotation is not absolute theft prevention

If an attacker copies RT-1 and uses it **before** the legitimate client, the AS may issue RT-2 to the attacker. Later when the client uses old RT-1, the AS detects reuse and may revoke the family. Rotation helps **detect anomalies**, yet ATs may already have been issued to the attacker prior to detection.

When a user logs out, check logs/telemetry for abnormal RT rotations rather than blindly trusting the last locally seen RT as the sole remaining credential. AS policies on family revocation and incident response govern broader handling.

### 12.2. Never log RTs when logout fails

A common logging mistake:

~~~text
ERROR Revoke failed: POST /revoke body=token=RT-SECRET-123...
~~~

This creates a **second RT leak**, exploitable even when the original failure was merely a timeout. Instead, log:

~~~text
WARN oauth_revocation_pending
     client=sales-dashboard
     session_ref=<non-secret-reference>
     error_class=TIMEOUT
     correlation_id=<request-id>
~~~

`session_ref` must be a non-secret reference that grants no bearer-style access and is not exposed to unauthorized parties. If event correlation by token is needed, use a safely managed fingerprint/HMAC instead of the raw token. Never log private keys, client secrets, PKCE verifiers, bearer ATs, or RTs into audit trails.

### 12.3. XSS, CSRF, and logout endpoints

In browsers:

- XSS can trigger requests with existing session privileges even when JavaScript cannot read `HttpOnly` cookies. XSS prevention remains essential.
- Logout POSTs using auto-sent session cookies need appropriate CSRF defense so third parties cannot force users to log out or trigger unintended state changes.
- `SameSite` helps mitigate some CSRF, yet must never be treated as the sole defense in all architectures.
- If a refresh token sits in localStorage, malicious scripts can steal it before logout. Clearing localStorage post-logout cannot erase **already-stolen copies**; AS revocation is required.

On backends, protect revocation endpoints against SSRF/redirects, configure AS URLs from trusted sources, and secure gateway–service links. Never send RTs to resource servers "to ask the API to log out": RTs belong only at authoritative AS token/revocation endpoints per contract.

## 13. Positive/negative test suite for logout and refresh tokens

Tests should use a test AS/IdP, dummy high-entropy tokens, simulated clocks, and multiple workers to catch races. Never put real RTs in test files, CI logs, or screenshots.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| L01 | User logs out while RT is active | Local session closes; RT/grant revoked at requested scope |
| L02 | Post-logout, try using revoked RT at `/token` | AS refuses to issue new AT per contract (typically `invalid_grant`) |
| L03 | Second logout on already-closed session | Does not resurrect session; safe local logout, no token leaked |
| L04 | RFC 7009 revoke a nonexistent token | AS returns 200 per standard semantics if request is valid |
| L05 | Wrong or missing `token_type_hint=refresh_token` | AS handles per spec/contract without relying purely on the hint |
| L06 | Client A tries revoking Client B's token | AS blocks cross-binding grant interference |
| L07 | User A logs out, User B stays logged in | Does not delete B's tokens/sessions |
| L08 | Log out one device; same user's other device stays active | Outcome matches AS-supported per-device scope |
| L09 | Choose log out all devices | All related grants/sessions revoked per IdP API, not just current RT |
| L10 | Refresh RT-1 to RT-2 then log out | Revokes RT-2/family, not merely ancestor RT-1 |
| L11 | Refresh in flight when logout starts | Refresh result cannot be written to resurrect session |
| L12 | Two pods refresh/log out concurrently | Atomic coordination, no missed new RT; test multiple interleavings |
| L13 | CAS update of new RT fails because session is `LOGGING_OUT` | Worker does not save new token; cleanup handles newly received credential |
| L14 | Revocation response times out after AS committed | Local logout still closes; records unknown outcome, safe reconciliation |
| L15 | AS returns `invalid_client` on revoke | Never marks remote revoked; safe log, config recovery |
| L16 | AS outage during logout | Does not keep local session open; pending state/bounded retries if appropriate |
| L17 | AS returns 200 when RT was already invalid | Does not restore RT or expose prior token state |
| L18 | Unexpired JWT AT after RT revoked | RS follows TTL/denylist/session-state policy; does not assume instant cutoff |
| L19 | Opaque AT `active:false` after revoke | RS rejects; verify caching and real SLA |
| L20 | Stale opaque introspection cache `active:true` | Measure revocation latency; stays within committed policy |
| L21 | User logs out of RP while OP SSO session remains | RP session stays closed; SSO may allow re-login per policy |
| L22 | Valid OP front-/back-channel logout notification | RP verifies notification and closes matching session |
| L23 | Forged/wrong-issuer or wrong-audience logout notification | RP rejects without closing another user's session |
| L24 | Client credentials job without RT | Does not try rotating nonexistent RT; manages service credentials and AT per policy |
| L25 | RT stolen and rotated before real client | Reuse detection/incident response per token-family policy |
| L26 | BFF logout form POST from unpermitted origin | CSRF/session check blocks request per policy |
| L27 | Backend logs revoke request on error | Verify raw AT/RT/client secret never appear in logs |
| L28 | Correct RT revocation, yet wrong-audience AT sent to another API | RS still rejects wrong-audience AT independently of logout |
| L29 | Logout due to lost device knowing only session ID | Only authorized actor can revoke that exact session/device |
| L30 | Lost response on revoke and secure retry re-runs | Creates no new grant/token; leaks no credentials |

### 13.1. Meaningful tests must verify both remote and local state

Testing "browser has no cookie left" **does not prove** the RT was revoked at the AS. To test logout:

1. Create a test session and RT; verify before logout that a valid refresh yields an AT.
2. Call logout; verify local session/token store closed per policy.
3. Attempt to refresh with the **revoked RT** using the appropriate test client/AS and inspect the AS response.
4. Check all active RTs in the family/session within valid AS observability.
5. If immediate AT blocking is required, call the resource server with an unexpired AT and verify rejection; if policy blocks only after `exp`, verify that exact timing.

During step 3, never generate replay requests against production. In test environments, reusing RTs may trigger family revocations/incident alerts; isolate and account for these events.

### 13.2. Testing races by fixing pause points

Instead of relying on random sleeps, use test barriers/fake ASes to control timing:

~~~text
T0  Refresh worker reads RT-1.
T1  Refresh request is at the token endpoint before response returns.
T2  Logout transitions session ACTIVE -> LOGGING_OUT.
T3  AS returns RT-2 to refresh worker.
T4  Worker attempts to save RT-2; CAS must fail due to logout.
T5  System revokes RT-2 or grant/family per policy.
T6  Confirm no local session remains refreshable.
~~~

Swap T2/T3 ordering and add AS timeout, node crash, and retry cases to cover interleavings. Sequential-only tests miss the exact race that leaves a "live RT after logout."

## 14. Three architectural scenarios

### Scenario A: "Logout succeeded," yet the refresh token still works

An SPA stores `AT-1` and `RT-1` in the browser. When the user clicks logout, the frontend clears storage and redirects to the login page. An attacker who captured `RT-1` earlier keeps calling `/token` and receiving `AT-2`.

**Diagnosis:** The app completed only local logout. The AS still honors the RT because no revocation occurred. When an RT is stolen, browser deletion never deletes the attacker's copy.

**Solution:** Integrate the AS revocation endpoint using appropriate client type and authentication; consider a BFF to keep RTs server-side; enforce rotation/sender constraints, TTL limits, and issued-AT handling. Never issue a new refresh token at logout to "replace" an exposed RT.

### Scenario B: Logout during refresh leaves a rogue token

`sales-dashboard` uses RT-1. Tab A starts a refresh; Tab B clicks logout. Tab B revokes RT-1. Tab A receives RT-2 and writes it into the token store; next visit, the app silently signs in using RT-2.

**Diagnosis:** Logout and refresh were uncoordinated. The AS rotated before processing RT-1 revocation, leaving RT-2 active depending on policy.

**Solution:** A session state machine blocking new refreshes during logout, coordinating in-flight requests, CAS/versioning preventing post-logout writes, and cleanup of new RTs; prefer grant/family revocation when the AS supports those semantics.

### Scenario C: Logged out of SSO yet API still accepts JWT

Alice logs out of the OIDC provider and app; the RT is revoked at the AS. Earlier, a JWT access token with `aud=orders-api`, `scope=orders.read`, and 4 minutes left on `exp` was copied. `orders-api` only verifies signatures/JWKS offline.

**Diagnosis:** The AS/OP session closed, yet the RS lacks a mechanism to know that specific token was invalidated before `exp`. This is not a JWT signature failure, but the **propagation gap between logout and self-contained token verification**.

**Solution:** Define explicit logout SLAs. If up to four minutes is acceptable, keep TTLs short, restrict audience/scope, protect tokens, and communicate transparently. If immediate blocking is required, add token/session revocation state at the RS, denylists, introspection, or token-version lookups per system capability.

## 15. Logout design checklist for refresh tokens

Before going to production, verify:

1. **Concepts:** Are we *rotating RTs on refresh* or *revoking RTs/grants on logout*? Do APIs, variable names, and docs distinguish them clearly?
2. **Right credential types:** Never send RTs to resource APIs; never use ID tokens or logout tokens as access tokens.
3. **Right issuer and client:** Fixed revocation endpoint from a trusted AS; client authenticates with registered method over TLS while protecting tokens in requests.
4. **Right scope:** Current session, current device, all devices, or full consent revocation? Does the system clearly identify sessions/grants and authorization to act?
5. **Right final token:** Are in-flight refreshes and rotated RTs handled? Are new RTs blocked from saving after session closure?
6. **Right AS semantics:** How does RFC 7009 handle already-invalid tokens; does the AS revoke related ATs, token families, sessions/grants, or only a single RT?
7. **Right local state:** Are sessions and authorized-client stores cleared/locked; can refreshes never restart after logout?
8. **Right network error handling:** Distinguish local logout success from unconfirmed remote revocation; are retries/reconciliation protected and bounded?
9. **Right OIDC logout:** Are local RP sessions, OP SSO sessions, refresh tokens/grants, and resource-server ATs handled as distinct layers?
10. **Right AT policy:** How long are unexpired JWT/opaque ATs accepted post-logout; has actual revocation SLA been measured?
11. **Right defenses:** BFF/secure storage where appropriate, TLS, CSRF/XSS defenses, refresh rotation/sender constraints, and private-key protection?
12. **Right testing:** Covered multi-device, multi-instance, logout-refresh races, RT families, unknown network outcomes, replay detection, and zero token leaks in logs?

### Self-check questions

**Question 1.** When Alice clicks Logout, should the AS issue `RT-2` to replace `RT-1` as a "secure token swap"?

**Answer:** No, if the goal is ending the session. Revoke the appropriate RT/grant; never mint replacement credentials for a logged-out session. Rotation happens while a session **continues** on a valid refresh request.

**Question 2.** Does deleting an RT from a BFF database guarantee an earlier stolen RT can no longer be used?

**Answer:** No. Revocation/expiry at the AS and replay-detection policies are needed. Deleting local records does not destroy external copies.

**Question 3.** A client receives HTTP 200 after `POST /revoke`. Does it learn whether the token existed or which user owned it?

**Answer:** No. Under RFC 7009, the AS can return 200 for already-invalid tokens so credential existence is not leaked.

**Question 4.** Does revoking an RT at the AS guarantee `orders-api` immediately rejects an unexpired JWT access token?

**Answer:** Not by default. If the RS validates JWTs offline without checking revocation state/denylists, the AT can still be used until `exp`.

**Question 5.** Two pods concurrently refresh and log out; logout revokes RT-1 while refresh receives RT-2. Can logout be considered safely complete?

**Answer:** Not necessarily. Check RT-2/grant/family per AS semantics, block saving new credentials post-logout, and clean up/revoke late refresh outcomes.

**Question 6.** Is OIDC RP-Initiated Logout automatically equivalent to RFC 7009 refresh-token revocation?

**Answer:** No. OP/SSO logout, closing RP sessions, and revoking OAuth RTs are independent mechanisms that can be coordinated per IdP/app policy.

**Question 7.** If the revocation endpoint times out, should the app keep the user's session active until the AS responds?

**Answer:** Not necessarily, and normally you should not keep a local session alive merely because remote revocation is unconfirmed. Log out locally immediately, record remote outcome as **unknown/pending**, protect retries/reconciliation, and do not claim the AS token was revoked.

**Question 8.** If an app uses only `client_credentials` and receives no refresh token, should it "rotate RTs on service logout"?

**Answer:** No. Manage machine credential lifecycles, access tokens, workload identity, and revocation under the service model; never invent RTs for a grant that does not use them.

## 16. Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, refresh grants, client binding, and client credentials.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, `token`, `token_type_hint`, and handling invalid tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` status and metadata for resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation/sender constraints, replay detection, and token protection.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing ATs, bearer replay risk, and error responses.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims, issuer, audience, and AT lifetimes.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `iss`, `aud`, and `jti`.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): requesting session termination at an OpenID Provider.
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html) and [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout notifications from OP to RPs.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): managing authorized clients and OAuth2 integration.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): local logout handlers, session invalidation, and cookie cleanup.

**Key takeaway:** Regarding "replacing refresh tokens on logout," **the right action is typically revoking refresh tokens/grants rather than rotating to issue a new token**. Rotation belongs to refreshing to keep a session alive and detect reused credentials; logout aims to close the session and stop further AT issuance. Designs must resolve **races between refresh and logout**, separate single-device/grant-wide scopes, coordinate OAuth revocation with OIDC logout, and define how unexpired ATs are handled at JWT or opaque resource servers. Only when AS state, local sessions, and RS policies align can a system deliver logout promises matching real security assurance.
