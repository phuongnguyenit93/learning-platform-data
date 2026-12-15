# Refresh Token Revocation on Logout

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, learners build trust models and understand secure token lifecycles: JWTs and opaque tokens, access tokens and refresh tokens, OAuth 2.0/OIDC, claim issuance and validation, scopes, audiences, storage, revocation, and defense against token theft or replay. In the **Logout** chapter, the lesson **"Refresh Token Revocation on Logout"** focuses on an essential requirement: **when a user logs out, how do we ensure the refresh token can no longer serve as a path to mint new access tokens for the ended session?**

After finishing, you will be able to:

- Distinguish **closing an application session**, **revoking a refresh token (RT)**, **revoking an RT family**, **revoking an authorization grant/consent**, **revoking an access token (AT)**, and **logging out at the OpenID Provider (OP)**.
- Understand why **deleting cookies/local storage is insufficient** if the AS still accepts issued RTs.
- Describe **OAuth 2.0 Token Revocation (RFC 7009)**: an endpoint receiving `token` and `token_type_hint=refresh_token`, client authentication/binding, `200 OK` even for unrecognized tokens, and the relationship between RT and AT.
- Design logout with the exact **scope**: current device/session, all user sessions for one client, one authorization grant, or the OP SSO session.
- Prevent refreshes concurrent with logout using **state machines, transactions/locking/CAS, grant/session binding**, and rotation/reuse detection strategies.
- Analyze the difference between **offline-verified AT JWTs** and **opaque AT introspection** after RT revocation; never promise immediate AT invalidation if the RS lacks revocation checks.
- Handle **lost RFC 7009 responses**, logout retries, stale RTs after rotation, network loss, multi-device races, logout CSRF, and token/session theft.
- Present architectures for **BFF, confidential web apps, SPA public clients, and native apps**, with HTTP/Java/Mermaid examples, tests, and a secure operations checklist.

> **Principle:** **Logging out of a session must invalidate that session's token-refresh path per policy.** With rotated RTs, you must usually handle the **refresh token family/session**, not just delete an RT string in the browser. **Revoking an RT does not automatically guarantee already-issued access tokens are rejected immediately by the Resource Server**; separate revocation/expiry mechanisms are needed for ATs.

## 1. The real-world problem: "Logged out", yet the refresh token still works

A web application uses OAuth Authorization Code + PKCE to log in, and the AS/OP returns:

```text
Resource Owner: user-42
OAuth Client:   portal-bff
Issuer/AS:      https://identity.example.com
Orders API:     aud = api://orders
Access Token:   AT1, ~10 minutes remaining
Refresh Token:  RT1, linked to Grant G1 and BFF session S1
Browser cookie: __Host-portal-session = opaque session reference
```

If the user clicks **"Log out"** and the BFF only deletes the browser session cookie while the AS still keeps `RT1=ACTIVE`, the system can enter this state:

```text
User sees UI: "You have logged out".
Browser cookie: deleted.
Server-side token vault: still holds RT1 or a backup copy of RT.
AS Token Endpoint: RT1 is still accepted if client/grant bindings match.

Anyone holding RT1 + required client authentication/binding
  -> can request AT2 after logout (depending on threat model).
```

**UI logout does not equal credential invalidation at the AS.** Proper logout must address **closing the session**, **deleting local tokens**, **revoking RT/family**, and **handling still-unexpired ATs**.

### 1.1. Role model

| Role | What does it do on logout? |
| --- | --- |
| **Resource Owner** | Requests ending a session or revoking authorization; must understand the action's scope. |
| **OAuth Client/Relying Party (RP)** | Closes application session, cleans token vault/local tokens, calls AS revocation endpoint if permitted, coordinates logout. |
| **Authorization Server (AS)** | Revokes RTs or families/grants per policy, rejects future refreshes, writes audits, and handles cascading revocation. |
| **OpenID Provider (OP)** | Manages separate SSO/Login sessions when OIDC is used; may offer OIDC logout protocols. |
| **Resource Server (RS)** | Validates ATs and API permissions; observes revoked AT status if the architecture provides a mechanism. |

**Client authentication differs from user authentication.** A confidential BFF authenticates with a secret/key at the token/revocation endpoint; the user authenticates with the OP. Public SPAs/mobile apps cannot protect a shared client secret merely by hiding it in a bundle.

## 2. Six states that must not be equated

| State/action | Direct effect | What is not yet guaranteed |
| --- | --- | --- |
| **Local logout** | Cookies/sessions at the RP are deleted or invalidated; user can no longer enter the app via that session. | RTs held at the AS are invalidated. |
| **Revoke one RT** | AS stops accepting the specified RT token. | Other successor/family RTs are blocked if AS does not link them. |
| **Revoke RT family/session** | No RT in that family/session can keep obtaining ATs per policy. | Already-issued ATs are blocked immediately by the RS. |
| **Revoke one AT** | Specific AT is rejected by RS if revocation-aware enforcement exists. | RT can still request another AT. |
| **Revoke consent/authorization grant** | AS withdraws authorization basis; blocks new issuance and handles linked RTs/ATs. | All OP SSO sessions or already-downloaded data are deleted. |
| **OIDC OP logout** | Ends OP/SSO session per profile, optionally notifying RPs. | OAuth grants and all RTs/ATs are automatically revoked across every AS/RS. |

A person may be logged in on both a **laptop** and a **phone**, both via the same OP but using different **RP sessions/RT families**. Logging out the laptop must not log out the phone if the UI promises **"Log out this device"**.

### 2.1. Logout types by scope

| User choice | Scope to handle |
| --- | --- |
| **Log out on this device** | Current RP session, RT family/token vault tied to that session, linked ATs per policy. |
| **Log out of all devices for this app** | All RP sessions/refresh families tied to that user and client; not automatically other clients. |
| **Disconnect app from account** | Revoke corresponding OAuth grant/consent, RT families, and handle unexpired ATs per AS/RS policy. |
| **Log out of SSO/Identity Provider** | End OP session and send logout to RPs per OIDC profile if supported; OAuth token revocation is an additional decision, not automatic. |
| **Handle suspected account compromise** | Broader: revoke all necessary sessions/grants, change credentials, inspect keys/ATs/RTs, and notify per incident policy. |

**Do not turn a "Log out" button into "Revoke all of the user's grants"** if that causes unintended session loss. Conversely, do not advertise "Log out everywhere" when only clearing one tab's cookies.

## 3. Correct logout flow: browser, BFF, AS, and RS

Example of a **Backend for Frontend** keeping RTs server-side while the browser holds only a session cookie:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as BFF / OIDC Client
    participant V as Session + Token Vault
    participant AS as AS / OP Token Revocation
    participant RS as Orders API
    U->>B: Click Log out
    B->>RP: POST /logout + session cookie + CSRF
    RP->>RP: Authenticate session and authorization to act
    RP->>V: Mark session LOGGING_OUT / block refresh
    RP->>AS: POST /revoke token=RT_current
    AS->>AS: Verify client binding + token/family policy
    AS-->>RP: 200 OK or appropriate error
    RP->>V: Commit session REVOKED, delete RT/AT from vault
    RP-->>B: Set-Cookie delete session, 204/safe redirect
    B->>B: Clear UI state/token caches for this session
    Note over AS,RS: Issued AT may still remain usable<br/>if RS does not check revocation
```

This is an **idealized flow**. In reality, calling the AS over the network and writing to the local DB cannot always sit inside one atomic transaction. The BFF must handle **network drops and retries** without letting the session revive or allowing RTs to refresh during logout.

### 3.1. What happens after the AS accepts revocation?

A refresh request with a revoked RT normally receives an error from the **token endpoint**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

`invalid_grant` can also occur due to an expired RT, rotated/reused RT, wrong client binding, or invalid grant; **never infer solely from this error that the user just logged out**.

### 3.2. AT remains valid before `exp`

If AT1 is a JWT and Orders API only verifies signature, issuer, audience, and `exp`, AT1 can still be accepted after the AS revokes the RT. If the system requires **"logout blocks APIs immediately"**, you must add:

- **AT denylist by `jti`/token reference**.
- **RS checking session/grant version or revoked session status**.
- **Opaque AT introspection `active=false`** via RFC 7662.
- **Revocation events with cache invalidation**, paired with bounded stale-state windows.
- Or **very short AT TTLs** if the business accepts non-instant blocking.

Never treat cookie deletion by the BFF as proof that **a copy of an AT stolen before logout** cannot call the RS directly.

## 4. RFC 7009: Revoking refresh tokens at the revocation endpoint

**RFC 7009 — OAuth 2.0 Token Revocation** defines an endpoint for clients to ask the AS to invalidate a presented token. The AS **MUST support refresh token revocation** and **SHOULD support access token revocation**.

### 4.1. Illustrative HTTP request for a confidential BFF

```http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Conditions:

1. The endpoint must come from a **trusted configured AS/issuer** over HTTPS; never take revoke URLs from callbacks/queries, preventing token exfiltration/SSRF.
2. `token` is a **sensitive credential**, sent in the **form request body**, never in URL queries, telemetry, or support tickets.
3. `token_type_hint=refresh_token` is only a **lookup hint**, not proof the token is of that type.
4. Confidential clients authenticate per registration (`client_secret_basic`, `private_key_jwt`, mTLS, etc. when supported). Public clients are identified/bound per profile; never hardcode static secrets in SPAs/mobile apps.
5. The AS must ensure a client cannot abuse this endpoint to revoke tokens/refresh families belonging to another client.
6. If the client wants to revoke an **entire family/grant**, it must use a capability the AS **actually supports** (policy, grant/session management endpoint, server-side mapping); **a standard request carrying a specific RT does not universally mandate revoking all families**.

### 4.2. Success response and unrecognized tokens

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Per RFC 7009, the AS returns **`200 OK` with an empty body even when a token is unrecognized/invalid**, preventing the revocation endpoint from becoming a *token-existence oracle*. Therefore:

- **`200` does not prove** that the RT ever existed, was active, belonged to which user, or was used by the client.
- **`200` does not prove** already-issued AT copies are immediately rejected by RSs.
- **`200` does not guarantee** logout wiped all sessions/RT families if the AS and RP only handled one token.

### 4.3. Relationship to access tokens

RFC 7009 describes how the AS may affect related tokens of the same authorization grant. When **revoking an RT**, the AS **SHOULD** also invalidate access tokens based on the same authorization grant if the AS supports AT revocation. However, **RS enforcement** still depends on the architecture, particularly when already-issued JWTs are verified offline or introspection caches are stale.

**Do not promise immediate AT impact solely because the RFC says the AS should support it.** Test every RS to confirm whether it observes revoked status.

### 4.4. When the revoke request fails

| Outcome at revocation endpoint | How to interpret | What BFF/client should do |
| --- | --- | --- |
| `200 OK` empty body. | Request processed per RFC 7009 contract. | Finish local cleanup; verify family/AT policy if needed. |
| Timeout/connection lost. | **Unknown** whether AS processed it. | Fail-closed local session, store safe pending revoke reference, retry with backoff where valid. |
| `invalid_client`/HTTP 401 per client auth profile. | Client authentication failed. | Do not skip client auth; flag operational intervention, never reuse RT from logged-out session. |
| `unsupported_token_type`. | AS does not support presented token type per profile. | Check registration/capabilities; for RT, investigate RFC 7009 incompatibility. |
| HTTP 503/5xx. | AS did not reliably confirm revocation. | Do not report all credentials revoked; execute appropriate retry/compensation. |
| Token already expired/rotated/unrecognized. | May still return 200. | Do not assume RT family is invalidated without family/session state checks. |

**Never expose raw internal error responses** containing credentials, client secrets, token fingerprints, or sensitive claims to the browser.

## 5. Refresh token rotation and why the entire family must be handled

With RT rotation, each successful refresh turns the current RT into a consumed RT and issues a new RT:

```text
Grant G1, BFF session S1, Refresh family F1
  RT0 (ROTATED) -> RT1 (ROTATED) -> RT2 (ACTIVE)

User logs out when server receives request carrying S1.

Goal:
  S1 = LOGGED_OUT
  F1 = REVOKED (per session logout policy)
  RT0 / RT1 / RT2 / any successor of F1 = NOT ACCEPTED
  refresh(S1, RT2) -> invalid_grant
  Old ATs -> per RS access-token revocation policy.
```

### 5.1. Is revoking an old RT enough?

Suppose RT2 rotated into RT3 right before the user logged out, yet the BFF node handling logout only sees stale RT2 in its cache:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant B as BFF Node B
    participant A as BFF Node A
    participant DB as Shared Token Vault
    participant AS as Authorization Server
    A->>AS: Refresh RT2
    AS-->>A: New RT3 + AT3
    A->>DB: Store current RT3
    U->>B: Logout session S1
    B->>DB: Read stale RT2 (race)
    B->>AS: Revoke RT2
    AS-->>B: 200 OK (RT2 already used/inactive)
    Note over AS,B: If AS only revokes token RT2<br/>then RT3 may remain ACTIVE
```

**This is a common vulnerability:** `200 OK` for RT2 does not guarantee RT3 was revoked. Session logout should target a **server-side session/family/grant reference**:

- Session S1 is marked **LOGGING_OUT/REVOKED** so no BFF node continues using S1's RTs.
- The AS can revoke **refresh family F1**, or an appropriate grant/session binding, rather than a single stale RT.
- If the AS only offers an RFC 7009 token-specific endpoint without family revocation, the client must explicitly document the limit, synchronize its token vault/transactions, and/or use another authorized grant-revocation mechanism.
- Token refresh responses arriving after logout **must not overwrite** the session's REVOKED state or restore RTs into the vault.

### 5.2. When the AS does not support refresh token rotation?

An AS may use **sender-constrained refresh tokens** or other profile policies. For public clients, **RFC 9700** requires RT replay protection such as **rotation or sender-constraining**. When RTs do not rotate, logout must still revoke the **current RT**; session/grant mapping is still needed to locate the exact credential.

Never design "logout only deletes local RT" merely because the RT is DPoP/mTLS-bound: a legitimate client or an attacker compromising the runtime/key could still refresh if the AS hasn't revoked it.

### 5.3. Reuse detection does not replace logout

An AS detecting **an old RT being reused** after rotation can revoke the family to block replay. That is a **suspected compromise signal**, not a user logout event. Conversely, intentional user logout must revoke the session/family **even when no reuse has occurred**.

Audits should distinguish:

```text
USER_LOGOUT_REQUESTED
REFRESH_FAMILY_REVOKED
REFRESH_REUSE_DETECTED
GRANT_REVOKED_BY_USER
OP_SSO_LOGOUT_COMPLETED
```

Collapsing everything into a single `LOGOUT` status can mislead incident investigations or trigger overly broad revocations.

## 6. Session states and safe decision points

A BFF design can use:

```mermaid
flowchart TD
    A["Session ACTIVE<br/>RT family F1 ACTIVE"] --> B{"User logout<br/>or security policy?"}
    B -- Yes --> C["LOGGING_OUT<br/>Block all new refreshes"]
    C --> D["Revoke RT family / grant<br/>per AS policy"]
    D --> E{"AS confirms<br/>per contract?"}
    E -- Yes --> F["LOGGED_OUT<br/>Clear token vault + cookie"]
    E -- Not yet / error --> P["PENDING_REVOCATION<br/>Local session stays locked"]
    P --> R["Retry/ops reconcile<br/>do not revive session"]
    R --> F
    A -->|"Expire / revoke for another reason"| X["Session INVALID<br/>Do not use RT"]
```

This is an **illustrative state machine**, not an OAuth RFC definition. An app may name enums differently, yet must ensure:

- **Once logout is recorded locally, no code path may refresh and re-establish that session.**
- Logout retries/lost responses must never revert `REVOKED` back to `ACTIVE`.
- AS token state is authoritative for whether an RT can exchange for tokens; BFF local state is authoritative for whether the app session may operate.
- If AS revocation fails, **keep the local session locked**, and maintain reliable **retry/reconciliation** without claiming AS revocation succeeded.
- In-flight token responses returning while the user logs out must never rebuild the vault/session.
- Family/device/user scope must be clear before marking other sessions.

### 6.1. "Logout succeeded" is a UX contract

If the BFF closed the session while the AS is temporarily unreachable, the UI can state **"You have signed out of this device; token invalidation at the authentication service is in progress"** if accurate and permitted by product policy. Never say **"All devices and tokens were invalidated immediately"** if the server has not confirmed or if RSs verify JWTs offline.

Keep technical truth in audits and backend state; browser responses should not leak raw RTs, sensitive family IDs, or token-store internals.

## 7. Race condition: refresh and logout happening concurrently

This is the central challenge of **"revoking refresh tokens on logout"** across multi-instance systems, retries, and token rotation.

### 7.1. Basic race between refresh and logout

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as BFF Logout Node
    participant A as BFF Refresh Node
    participant V as Shared Session/Token Vault
    participant AS as Authorization Server
    par Logout path
        U->>B: POST /logout, S1
        B->>V: Mark S1 LOGGING_OUT (CAS)
    and Refresh path
        A->>V: Read S1 ACTIVE, RT2
        A->>AS: POST /token refresh_token=RT2
        AS-->>A: AT3 + RT3 (rotation)
    end
    A->>V: Try store RT3 only if S1 ACTIVE + generation matches
    V-->>A: CAS rejected: S1 LOGGING_OUT
    B->>AS: Revoke family F1 / RT according to AS capabilities
    AS-->>B: Revocation result
    B->>V: Finalize session invalidation
    Note over A,B: Prevent RT3 or AT3<br/>from reviving session S1
```

**BFF-side invariant:** once `S1=LOGGING_OUT` commits, **no refresh response** may be written back to the token vault or flip the session ACTIVE. This requires comparing **session state and generation/version** at token-write time, not merely checking session at refresh start.

**AS-side invariant when logout requires revoking family/grant:** once the AS commits F1/G1 revoked, **no refresh under that family/grant may mint new AT/RTs**. If a refresh committed right before revocation, the newly minted AT falls under existing AT handling policies.

### 7.2. CAS and generation: preventing "refresh responses from reviving sessions"

```text
Shared session S1:
    state = ACTIVE
    version = 12
    current_refresh_ref = RT2

Refresh node reads S1 version 12.
Logout node commits S1 state LOGGING_OUT, version 13.
Refresh node receives RT3 and tries:
    UPDATE session SET RT=RT3, version=13
    WHERE id=S1 AND state=ACTIVE AND version=12

Result: 0 rows updated -> RT3 is not persisted to session.
```

Refusing to store RT3 in the BFF **does not automatically revoke RT3 at the AS**. If the AS just issued RT3, you need **AS-side family revocation** or compensation/reconciliation for that credential. That is why locking only the local session or calling revoke with **an older RT copy** is incomplete under rotation.

### 7.3. Refresh committed at the AS before logout

```text
T0  Refresh RT2 -> RT3 + AT3 commits at AS
T1  Local logout S1 -> LOGGING_OUT
T2  AS revokes F1 -> all RTs in F1 can no longer refresh
T3  AT3 remains unexpired -> per RS revoke policy
```

AT3 may have been issued **just prior to revocation** rather than "issued after logout" if the decision boundary is at T2. Still, if UX/security policy requires cutting access immediately, the RS must block AT3 via session/grant revocation or a token denylist.

### 7.4. Refresh after the AS has revoked

If a refresh request from another node **reaches the AS after family F1 is revoked**, the AS must reject it even if the RT string is well-formed/validly signed and before `exp`:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

Never adopt a strategy of **"if the RT's `exp` hasn't passed, mint AT"** while skipping family/grant state checks. For structured JWT RTs, signatures prove issuer origin and integrity, **not that the token hasn't been revoked**.

### 7.5. Lost responses, retries, and idempotency

Logout can encounter:

```text
BFF -> AS: revoke RT_current
AS: commits RT/Family REVOKED
Network: HTTP response dropped
BFF: sees timeout
```

The BFF **does not know** whether the AS committed. It must:

- Keep the local session **unusable**.
- Store a retry/compensation job with a **protected reference** and `PENDING_REVOCATION` state if needed. If the AS only supports token-based revocation, securely manage the credential needed for retries without leaking it in queues/logs.
- Retry with policy-based backoff. RFC 7009 returns 200 for already-invalid tokens, so duplicate requests can complete safely without extra effects; **never conclude the whole family is revoked** if only calling with a stale RT.
- Implement monitoring, dead-lettering, and reconciliation to avoid silent lingering pending jobs.
- Never revert the session to `ACTIVE` after a timeout just so the user can keep using the app.

**Idempotent business operations** can use an internal `logout_operation_id`/session ID. **RFC 7009 does not define a standard idempotency key for the entire logout workflow**; transactions/outboxes/retries are application implementation details.

## 8. Java pseudocode: Logout Service with sessions and RT families

The following example illustrates an **integrated BFF + AS** architecture capable of revoking a family via a **privileged internal API**. The family API **is not a standard RFC 7009 endpoint**. If using a third-party AS supporting only single-token `/revoke`, adapt to actual AS capabilities and address/document the limitations.

### 8.1. Business requirements

```text
Session S1: ACTIVE
Family F1: ACTIVE, linked to Grant G1
User U42: verified owner of S1

POST /logout:
  validate session + CSRF/Origin
  lock local S1, state ACTIVE -> LOGGING_OUT (commit)
  revoke F1 at AS (trusted server-to-server call)
  commit S1 LOGGED_OUT, erase local AT/RT vault references
  expire browser cookie

If AS unavailable:
  S1 stays invalid locally
  schedule secure retry / reconcile
  do not claim AS revocation confirmed.
```

### 8.2. Pseudocode for BFF logout

```java
LogoutOutcome logoutCurrentDevice(
        AuthenticatedBrowserSession browser,
        HttpRequest request) {

    requirePostWithCsrfOrEquivalentProtection(request);
    requireAuthenticatedSession(browser);

    // Short transaction: lock session at BFF, no remote AS call inside.
    LogoutTicket ticket = localTransaction.execute(() -> {
        AppSession session = sessions.lockById(browser.sessionId());
        requireSameAuthenticatedOwner(browser, session);

        if (session.state() == LOGGED_OUT ||
            session.state() == PENDING_REVOCATION) {
            return existingOrIdempotentLogoutTicket(session);
        }

        session.markLoggingOutAndIncrementVersion();
        sessions.save(session);

        // Store only secret references in restricted vault, never log raw RT.
        LogoutTicket created = logoutOutbox.create(
            session.id(),
            session.refreshFamilyRef(),
            session.issuer(),
            session.oauthClientRef()
        );
        return created;
    });

    // After LOGGING_OUT commits, all BFF nodes must block refresh/session use.
    RevocationAttempt attempt = trustedRevocationDispatcher.tryRevoke(ticket);

    if (attempt.confirmedByAs()) {
        localTransaction.execute(() -> {
            sessions.markLoggedOut(ticket.sessionId());
            tokenVault.eraseForSession(ticket.sessionId());
            logoutOutbox.markCompleted(ticket.id());
            return null;
        });
        clearProtectedBrowserSessionCookie();
        return LogoutOutcome.localAndAsConfirmed();
    }

    localTransaction.execute(() -> {
        sessions.markPendingRevocation(ticket.sessionId());
        logoutOutbox.scheduleRetry(ticket.id(), attempt.safeFailureClass());
        return null;
    });
    clearProtectedBrowserSessionCookie();
    return LogoutOutcome.localClosedAsRevocationPending();
}
```

**Illustrative limitations:**

- `trustedRevocationDispatcher` can call RFC 7009 **with the current RT** and/or a **family/grant revocation operation** supported/authorized by the AS. Clarify whether `attempt.confirmedByAs()` confirms the exact **desired revocation scope** or merely a single token request.
- Without a family-level API, **never fabricate a claim** of "all successor RTs revoked".
- The token vault may need to retain the **retry credential** inside an isolated/short-TTL zone. Do not destroy all retry ability before AS confirmation, while **never letting an ACTIVE session** use that credential again.
- `existingOrIdempotentLogoutTicket` must handle `LOGGING_OUT`, `PENDING_REVOCATION`, and `LOGGED_OUT` properly without spawning duplicate racing jobs.
- If there is no valid session (expired cookie), you can still clear the cookie/show login UI; never revoke other sessions based on a `user_id` in the request.
- Never write raw bearer tokens/secrets into `safeFailureClass`, audits, or queues.

### 8.3. AS handling family revocation

Example **internal admin API** custom-built by the AS; do not confuse with RFC 7009:

```java
FamilyRevocationResult revokeRefreshFamily(
        AuthorizedRevocationActor actor,
        String trustedFamilyRef) {

    return asTransaction.execute(() -> {
        RefreshFamily family = families.lockByRef(trustedFamilyRef)
            .orElseThrow(NotAuthorizedOrNotFoundException::new);

        requireActorCanRevokeFamily(actor, family);
        requireIssuerClientAndGrantBinding(actor, family);

        if (family.state() == REVOKED) {
            return FamilyRevocationResult.alreadyRevoked();
        }

        family.markRevoked(trustedClock.instant());
        refreshTokens.revokeAllActiveForFamily(family.id());

        // AS policy: linked ATs need RS awareness to enforce revocation.
        revocationOutbox.recordFamilyRevoked(
            family.safeReference(),
            family.grantSafeReference(),
            family.revocationVersion()
        );

        audit.recordSafeFamilyLogout(
            actor.safeReference(), family.safeReference());
        return FamilyRevocationResult.revoked();
    });
}
```

**Important:** every `grant_type=refresh_token` handler at the AS must verify the **family/grant is still ACTIVE** before issuance; a family-revoke API on one node is useless if another token endpoint node only verifies the RT signature.

### 8.4. AS token endpoint checking RT family on refresh

```java
TokenResponse refresh(RefreshRequest request,
                      AuthenticatedOAuthClient client) {
    return asTransaction.execute(() -> {
        RefreshRecord rt = refreshStore.lockAndFind(request.refreshToken())
            .orElseThrow(InvalidGrantException::new);

        requireTokenBoundToClient(rt, client);
        requireNotExpiredAndNotReused(rt);

        RefreshFamily family = families.lockById(rt.familyId());
        if (family.state() != ACTIVE) {
            throw new InvalidGrantException(); // Logout/revoke blocks refresh.
        }

        Grant grant = grants.lockById(rt.grantId());
        requireGrantActiveAndCorrectVersion(grant, rt);
        requireClientScopeAndResourcePolicy(grant, client);

        RefreshRecord successor = refreshStore.rotateOnce(rt);
        TokenResponse tokens = issuer.issueOnlyAuthorizedTokens(
            grant, client, successor);
        audit.outboxRefreshIssued(rt.safeReference(), grant.safeReference());
        return tokens;
    });
}
```

**Steps must be guaranteed by transactions/locks/CAS** across the entire AS cluster. Never rely on single-JVM `synchronized`. For refresh token reuse detection, account for `throw` rolling back family revocation changes: when detecting reuse and needing to commit revocation, **return an error result after commit** or use a separate transaction/outbox guaranteeing the event persists.

### 8.5. Race between logout outbox and refresh response

If logout moved session S1 to `LOGGING_OUT`, yet the AS had just minted RT3 and the client refresh handler receives the response afterward, **the refresh handler must verify S1's version before storing RT3**:

```java
boolean storeRefreshedTokensIfSessionActive(
        String sessionId,
        long versionAtRefreshStart,
        TokenResponse rotatedTokens) {
    return tokenVaultTransaction.execute(() -> {
        AppSession s = sessions.lockById(sessionId);
        if (s.state() != ACTIVE ||
            s.version() != versionAtRefreshStart) {
            return false; // Never revive the session.
        }
        tokenVault.replaceTokens(sessionId, rotatedTokens);
        s.incrementVersion();
        return true;
    });
}
```

If this returns `false`, the backend must **dispose/compensate the token response** per threat model, including ensuring family revocation at the AS workflow; never just drop AT/RT for garbage collection and assume the AS invalidated them.

## 9. Client architectures: BFF, SPA, mobile, and server-to-server

| Client/architecture | Where RT typically lives | Logout and revocation considerations |
| --- | --- | --- |
| **Confidential server-side web/BFF** | Server-side token vault; browser holds session cookie. | Lock session, revoke RT/family server-to-server, clear vault/cookie, protect CSRF, handle retries/AS outages. |
| **Browser-only SPA (public)** | If AS issues RT, token sits in JS runtime/storage. | Call revocation endpoint if AS supports CORS/client profile, clear local tokens, RT rotation/sender constraints, prevent XSS. |
| **Native/mobile public client** | Platform secure storage (keystore/keychain where suitable). | Revoke RT via AS when online, wipe secure storage, handle offline/pending revoke, never embed shared secrets. |
| **Desktop/CLI public client** | OS credential manager/keychain or protected store. | Revoke tokens per profile, delete local credentials/config, avoid logging tokens or restoring from cache. |
| **Confidential background service** | Server-side secret manager/token vault. | Do not use "user logout" for `client_credentials` grants; revoke credentials/grants per admin/service policy. |

### 9.1. Why does BFF reduce risk?

A BFF keeps refresh tokens **outside browser JavaScript**, reducing the risk of XSS simply reading an RT string from `localStorage`. The browser sends a cookie with appropriate `HttpOnly`, `Secure`, `SameSite` flags:

```http
Set-Cookie: __Host-portal-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

On logout:

```http
Set-Cookie: __Host-portal-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

`__Host-` cookies must satisfy `Secure`, `Path=/`, and no `Domain`. **Deleting the cookie in the response is not enough**: the server-side session ID must be invalidated first, especially when the cookie/session reference was stolen. XSS can still issue requests through an active session before logout, so XSS/CSRF defenses and API authorization remain required.

### 9.2. Browser SPAs and token storage

An SPA can perform Code + PKCE yet **never becomes a confidential client** by embedding a `client_secret` in a minified JavaScript bundle. If the AS issues an RT to an SPA:

- Protect tokens from XSS using CSP/Trusted Types, minimizing dependencies, strict token-storage policies, and short lifetimes.
- AS needs RT rotation or sender-constraining against replay for public clients (RFC 9700).
- On logout, **revoke at the AS** if the endpoint/profile supports it and then delete local tokens; do not merely clear `localStorage`.
- When the revocation request fails, clearing the local session still does not prove a stolen RT copy cannot be used.
- **CORS support is an AS choice**; never assume every revocation endpoint lets browsers call it directly. If unsupported, use an appropriate registered architecture/proxy/flow rather than sending RTs to arbitrary backends.

### 9.3. Mobile app offline logout

User taps logout while the phone has no network. The app can clear local credentials and close its session immediately, yet **the AS has not received the revocation request**:

- Record **pending revocation** safely if the product supports retries, protecting secrets/references in secure storage; prevent platform backups from restoring pending tokens.
- If the token cannot be kept for retry and every copy was deleted, clearly communicate remote revocation limits and consider AS-side session/grant management alternatives.
- When the device comes back online, retry/reconcile per profile; never auto-login merely because an auth SDK finds an RT from backup.
- If the user suspects the device was lost/stolen, offer **remote session revocation** from another device, prioritizing family/session revocation at the AS.

### 9.4. Client Credentials and "logout"

The `client_credentials` grant does not represent a user login session to log out like OIDC. When a workload/service needs access terminated, that is **revoking access tokens/client credentials/service grants per admin policy**, not "user logout" or a user's token family.

## 10. Logout and OpenID Connect (OIDC)

**OAuth RT revocation** and **OIDC OP session logout** are two independent dimensions. OIDC provides an ID Token for the RP to verify user authentication, yet the ID Token **is not an access token for calling RSs**, and there is no universal rule that "closing an OP session revokes all OAuth RTs".

### 10.1. RP-Initiated Logout

An RP can use **OpenID Connect RP-Initiated Logout 1.0** if supported by the OP, via `end_session_endpoint` from trusted OP metadata. Parameters may include `id_token_hint`, `post_logout_redirect_uri`, `state`, and `client_id` per profile:

```text
1. RP closes local session and coordinates RT revocation per policy.
2. RP directs browser to OP end_session_endpoint
   via configured URL from trusted issuer metadata.
3. OP handles ending SSO session per profile/policy.
4. OP redirects user to registered post_logout_redirect_uri.
5. RP matches logout state, never treating redirect as proof RT was revoked.
```

**Never put a refresh token into the OP logout URL.** `id_token_hint`, if used, is an ID Token used per profile as a session/user hint to the OP, **not a refresh token**. Because `id_token_hint` can appear on the front-channel, protect browser history/logs/referrers and follow the OP profile.

### 10.2. Front-Channel Logout

**OIDC Front-Channel Logout** can use browser iframes/navigation to tell RPs to end sessions. It relies on browser/cookie/privacy policies and may fail to load completely or lose cookies inside iframes.

Therefore, **never rely solely on front-channel signals to revoke RTs safely**. The RP still needs server-side session→RT family mappings and independent revocation/reconciliation mechanisms when required by security.

### 10.3. Back-Channel Logout

In **OIDC Back-Channel Logout**, the OP sends a **Logout Token** to the RP over a server-to-server channel. The RP must verify the Logout Token JWT per profile: issuer, audience, signature/algorithm, `iat`, `jti`/replay, `events` containing the logout event, and `sid` or `sub` per rules; the `nonce` claim must not be present per spec.

```mermaid
sequenceDiagram
    autonumber
    participant OP as OpenID Provider
    participant RP as BFF / Relying Party
    participant ST as RP Session Store
    participant AS as OAuth Authorization Server
    OP->>RP: POST backchannel_logout_uri<br/>logout_token=JWT
    RP->>RP: Verify Logout Token iss/aud/sig/events/sid/sub/jti
    RP->>ST: Find session(s) matching issuer + sid/sub
    ST-->>RP: Session S1 and RT family ref F1
    RP->>ST: Invalidate S1, block refresh/replay
    RP->>AS: Revoke F1/RT per logout policy
    AS-->>RP: Revocation outcome
    RP-->>OP: HTTP response per profile
```

**Special defenses:** never trust raw `sid`/`sub` from unauthenticated form requests, never revoke sessions of another issuer/client due to matching IDs, and never use Logout Tokens as access tokens. If back-channel signals arrive repeatedly, logout handling must be idempotent. **The OP sending a Logout Token does not automatically mean the AS revoked RTs**; RP/AS must coordinate per policy.

### 10.4. Is OP logout "log out all applications"?

Not by default. The OP can notify multiple RPs, yet each RP enforces its own session profiles/protections; RTs/ATs stored in another client or AS are not automatically revoked. Never claim **global logout** without testing **all** involved relying parties, ASs, and Resource Servers.

### 10.5. User logs out of RP yet stays logged into OP SSO

RP revoked the RT and cleared the local session. User reopens the app; OP still has an SSO session, so OIDC Authorization Code + PKCE may issue a new code/ID Token **without asking for a password again** (per policy). This is **a new session/authorization transaction**, not the old RT resurrecting. If the product needs to force re-entering credentials, use reauthentication policies (e.g., `prompt=login`/`max_age` per OIDC) and verify `auth_time`/assurance rather than relying on having deleted the RT.

## 11. Access tokens after logout: enforcement options at the Resource Server

Revoking refresh tokens aims to block **issuing new access tokens**. An AT issued before logout may still sit on a device, in a BFF, caches, leaked logs, or delegated token-exchange systems.

### 11.1. JWT access tokens with offline validation

Illustrative AT payload:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "portal-bff",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "at-8182",
  "sid": "rp-session-reference",
  "grant_ref": "grant-7c42"
}
```

`sid` and `grant_ref` here are **internal profile extension claims**, not present in every OAuth access token. **Do not equate OIDC ID Token `sid` with a JWT AT session reference** without explicitly defining the trust relationship.

An RS checking only `iss`, `aud`, `exp`, signature/alg, and scope **does not know** the BFF session logged out. The AT can still be accepted by the API until `exp` (plus allowed clock skew) even though the AS revoked the RT.

### 11.2. Opaque ATs and introspection (RFC 7662)

The RS can send opaque access tokens to the AS's **trusted introspection endpoint**:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Before logout:

```json
{
  "active": true,
  "client_id": "portal-bff",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

After the AS revokes RT/AT with the grant per policy, the AS can return:

```json
{"active":false}
```

**The RS must observe the fresh response**: if it caches `active=true` from before logout for 5 minutes, it may keep accepting the AT within that cache window. Introspection `active=false` also does not replace business permission checks, while `active=true` does not mean access to every order.

### 11.3. Strategies for handling already-issued ATs

| Approach | Post-logout effectiveness | Trade-off |
| --- | --- | --- |
| **Short-TTL JWT AT** | AT expires quickly; not blocked instantly. | Simple, scales easily; risk window up to remaining `exp`. |
| **AT `jti`/ref denylist** | RS rejects specific AT upon seeing revoked marker. | Needs shared store/cache, marker TTL past expiry+clock skew. |
| **Session/grant version check** | RS rejects ATs belonging to revoked session/grant. | Requires AT carrying trusted metadata and RS fetching current state. |
| **Opaque introspection `active=false`** | AS controls token activity; RS queries state. | Latency/availability and cache staleness. |
| **Revocation event + RS invalidation** | Narrows delay when events arrive on time. | Event loss, out-of-order, offline consumers; needs reconciliation. |
| **Sender-constrained AT (DPoP/mTLS)** | Reduces replay from bare token copy, does not revoke on user logout. | Still requires status revocation/expiry. |

**Depending on sensitivity**, systems combine short TTLs, session/grant revocation, and dynamic RS checks. For banking or admin privilege handling, accepting old ATs for many minutes post-logout may violate the threat model.

### 11.4. HTTP errors once a token is invalidated

An RS detecting an expired/revoked/invalid AT typically responds per **RFC 6750**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

A valid token lacking required scopes receives:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope"
```

If the RS **cannot verify revocation status** due to introspection backend failure and policy demands strict validation, **fail closed** with an appropriate infrastructure error (e.g., `503`), rather than permitting the request. **Logging out does not replace object authorization**: even when an AT is active, Orders API must still check `aud`, `scope`, tenant, owner/ACL, and policy per order.

### 11.5. Requests already authorized before logout

```text
10:00:00  Orders API receives PATCH /orders/101 + AT1
10:00:01  RS verifies AT1, permits processing
10:00:02  User logs out, AS revokes RT/AT per policy
10:00:03  API is committing order change
```

**Revocation does not automatically roll back an operation previously authorized by the API.** For highly sensitive actions, the business service may need to **revalidate authorization close to commit time** or use transactional authorization. This is an API consistency choice, not something RFC 7009 solves automatically.

## 12. Logout endpoint: CSRF, cookies, and session fixation

Logout is a **security-state-changing operation**: it can lock out sessions, discard unsaved work, or force reauthentication. Never treat browser logout requests as harmless.

### 12.1. Use POST and protect against CSRF

Example:

```http
POST /logout HTTP/1.1
Host: portal.example.com
Cookie: __Host-portal-session=<opaque-session-id>
Content-Type: application/x-www-form-urlencoded
X-CSRF-Token: <protected-csrf-token>

logout_scope=current_device
```

Conditions:

- **Authenticate the session** and bind the action to the real user/device; never trust `user_id` or `session_id` from the form as proof.
- **CSRF token, Origin/Referer validation**, and proper `SameSite` cookies; never use an unprotected `GET /logout` as a side-effecting API within your app.
- **CSRF protection** remains necessary for logout because attackers can repeatedly force users out, or even trigger multi-session revocation if scope is abused.
- **No open redirects** after logout. `returnUrl` values must come strictly from an internal allowlist or a `post_logout_redirect_uri` registered with the OP.
- Never implement logout solely via client-side `localStorage.clear()` while server sessions/RTs stay alive.
- Even after the request is sent, **the browser must not retain a usable local session** once the server commits logout.

### 12.2. Session fixation, hijacking, and cookie deletion

- **Login** should rotate the session ID, especially after step-up/privilege elevation, to prevent session fixation.
- **Logout** must invalidate the session ID in the **server-side store**, not just return `Set-Cookie Max-Age=0`.
- Cookies use `Secure`/`HttpOnly`/`SameSite` and consistent `Path`/`Domain` scopes when deleting; `__Host-` cookies have no `Domain`.
- If an attacker copied a session cookie before logout, server-side invalidation ensures the copied cookie stops authenticating.
- If APIs also accept ATs independent of cookies, RS revocation/expiry is needed to stop requests outside the RP.

### 12.3. Browser history, caches, and the Back button

After logout, the browser might redisplay prior screens from the **back/forward cache** or HTTP cache, yet must not be able to make authenticated API calls using the destroyed session. Endpoints serving sensitive data need appropriate cache policies, server-side session validity checks, and UI state cleanup when users press Back.

**Never treat the reappearance of the login page as proof that credentials were actually revoked**: verify AS/RS separately.

### 12.4. Logout in multi-tab environments

When two tabs share one BFF session:

```text
Tab A: POST /logout
BFF: S1 -> LOGGING_OUT -> LOGGED_OUT
Tab B: still has stale UI / in-flight API requests
Tab B: sends request with cookie S1 -> server rejects
Tab B: must clear user-state UI/caches
```

Browser broadcast/logout events help update UX quickly across tabs, **yet server-side session invalidation is the security source of truth**. Never let Tab B auto-refresh the RT and resurrect the session just because it missed Tab A's event.

## 13. Threat model: stolen or replayed RTs after logout

### 13.1. Compromised bearer refresh token

An RT is a credential capable of minting new access tokens if accepted by the AS. When an RT is exposed:

- **Deleting local tokens alone** does not invalidate the attacker's copy.
- Revoke the RT/family at the AS and ensure the token endpoint **checks state** before issuance.
- Assess whether the attacker already obtained ATs or access to the session/key/client authentication.
- Consider revoking **existing ATs** based on risk, not only the RT.
- Check for credential leaks in logs/APM/backups; never ask users to send tokens over chat/email for "testing".

### 13.2. RT rotation replay

```text
Valid client:   RT1 -> refresh -> RT2
Attacker:       resends RT1
AS:             detects RT1 already used, can revoke family F1
```

If logout occurs simultaneously, the AS must still manage **family state** atomically and audit `USER_LOGOUT` distinctly from `REUSE_DETECTED`. The BFF must not assume every `invalid_grant` means logout succeeded: it could be due to rotation/reuse/expiry/client binding.

### 13.3. Sender-constrained RTs: DPoP and mTLS

RFC 9700 requires replay protection for **public client** RTs via **rotation or sender-constraining**. DPoP (RFC 9449) and mTLS (RFC 8705) restrict an attacker holding only the RT string without the matching key/cert, when supported by the AS.

**Never assume "the RT is DPoP-bound so AS logout revocation is unnecessary".** A client holding the private key (or an attacker compromising the runtime) can still refresh while the family/grant stays ACTIVE. Sender-constraining does not override the user's decision to end the session.

### 13.4. Cross-device and session ID confusion

A subject may have multiple sessions/clients and issuers:

```text
Issuer A, Client portal-bff
  Laptop Session S1 -> RT family F1
  Mobile Session S2 -> RT family F2

Issuer A, Client reporting-app
  Grant G3 -> RT family F3

Issuer B, Client portal-bff
  Session S4 -> RT family F4
```

If the user logs out of **Laptop S1**, never revoke `F2/F3/F4` unless requested by the UI. The server must key off **trusted issuer + verified subject + registered client + session/family ref**, not just a bare `sid` string that can collide across providers.

Conversely, when the user selects **"Log out all devices of portal-bff"**, revoking only F1 misses F2. Match scope strictly to the UI contract.

### 13.5. Logout CSRF and DoS

An attacker can build a web page causing a browser with an active session to fire logout requests. Without CSRF/Origin/intent checks:

- Users get logged out unexpectedly or lose work.
- An unprotected "global logout" can revoke tokens across many devices.
- Systems can be spammed on the revocation endpoint, degrading availability.

Defenses: CSRF protection, safe HTTP methods only, session binding, rate limits, step-up for broad actions, and avoiding side-effecting GET hyperlinks.

### 13.6. Token-existence oracle

RFC 7009 returns `200 OK` for unrecognized tokens so callers cannot probe whether tokens exist. If an app wraps `/revoke` in a custom API returning:

```json
{"user":"user@example.com","refresh_token_exists":true}
```

it has **reintroduced the oracle and leaked PII**. Session management APIs may return detailed status **to authorized subjects/admins**, yet must enforce object authorization and never let unauthorized callers probe others' tokens.

### 13.7. An old AT copy remains

After RT revocation, an attacker may still hold an **access token issued before logout**. With offline JWT verification, it stays valid until `exp` absent state checks. A secure design defines an **access token revocation SLO** and communicates it to users/operators, especially during credential-exposure incidents.

## 14. Resilience: AS unavailability, retries, and secure queues

### 14.1. Logout is not a free distributed transaction

In a BFF + third-party AS system:

```text
1. BFF commits session LOGGING_OUT
2. BFF sends RT revoke over network
3. AS commits RT REVOKED
4. BFF receives response, cleans vault, commits LOGGED_OUT
```

These steps do not share **one ACID transaction**. If failures occur in steps 2–4, use a **state machine and reconciliation** rather than assuming all-or-nothing.

### 14.2. Transactional outbox and retry

```mermaid
flowchart LR
    U["User Logout POST"] --> B["BFF Session Service"]
    B --> S["Session Store<br/>LOGGING_OUT"]
    B --> O["Logout Outbox<br/>session/family ref"]
    O --> W["Revocation Worker<br/>retry/backoff"]
    W --> AS["Trusted AS<br/>revoke RT/family"]
    AS --> W
    W --> F["Finalize LOGGED_OUT<br/>token vault cleanup"]
    F --> M["Audit/metrics"]
    AS --> R["AS/RS revocation<br/>state propagation"]
```

The outbox must **never place raw RTs into a broadly accessible message queue**. If RFC 7009 requires the token string for retries, the dispatcher can retrieve the credential from an **encrypted, strictly scoped vault** solely for the revocation call, deleting it upon confirmation/cancellation per policy. If the AS offers an API to revoke families via an **authorized server-side reference**, prefer that for complex session logouts.

### 14.3. Bounded retries, never infinite

| Cause | Handling |
| --- | --- |
| Temporary timeout/network drop. | Retry with exponential backoff/jitter, keep local session locked, audit pending. |
| AS returns 200. | Mark confirmed **for the request's scope**; verify family semantics, clean local store. |
| Client auth fails. | Escalate to ops/security remediation; never drop auth or send RT to unknown endpoints. |
| Family reference unavailable due to rotation. | Reconcile via AS grant/session management if supported; do not assume stale RT revoke sufficed. |
| Outbox event lost, worker died. | Outbox retry/dead-letter, health alerts, periodic reconciliation. |
| AS revocation finished while BFF didn't commit final. | Idempotent retry; never invert state or reuse RT. |

For strict compliance/security needs, set an **SLO for post-logout RT revocation time** and alert on overdue pending jobs; never retain secrets indefinitely in retry vaults.

### 14.4. Cache/session invalidation across BFF nodes

If node A logs out while node B caches `S1=ACTIVE` for 5 minutes, node B may continue processing APIs/refreshes. Ensure:

- **Single shared authoritative** session state, or cache invalidation/TTL within SLO.
- Token refresh handlers reject stale ACTIVE when writing new RTs.
- Logout session events carry versions/sequences; consumers never overwrite REVOKED with older ACTIVE.
- Reject replay of logged-out session IDs; rotate session IDs on new logins.

Immediate logout guarantees are impossible if applications allow **offline/un-invalidated session caches** to stay valid for long periods. Document this risk explicitly.

## 15. Auditing and protecting sensitive info during logout

When investigating *"why did the app still get ATs after the user logged out?"*, the system must link **session, RT family, grant, and revocation attempt**, without logging raw credentials.

### 15.1. Sample audit event

```json
{
  "event_type": "REFRESH_FAMILY_REVOKED_ON_LOGOUT",
  "event_id": "evt-b9a1",
  "correlation_id": "logout-req-f21d",
  "issuer": "https://identity.example.com",
  "oauth_client_ref": "portal-bff",
  "session_ref": "session-hmac-04c7",
  "refresh_family_ref": "family-hmac-a5e1",
  "logout_scope": "CURRENT_DEVICE",
  "reason_code": "USER_REQUESTED",
  "as_revoke_outcome": "CONFIRMED",
  "access_token_effect": "BOUNDED_STALENESS",
  "occurred_at": "2027-02-10T10:00:00Z"
}
```

This is an **illustrative schema**; OAuth RFCs do not mandate these event/field names. `session_ref`/`family_ref` are non-bearer references requiring access control, retention, and issuer namespacing.

### 15.2. What data must never be logged?

| Data | Risk if logged | Replace with |
| --- | --- | --- |
| Raw refresh token/current RT successor | Can mint ATs while active. | HMAC family/token reference, generation/version, outcome. |
| JWT/opaque access token | Can call APIs until `exp` or revocation enforcement. | Verified `jti`/access-controlled opaque reference. |
| Client secret/private key/DPoP signing key | Can impersonate confidential client or forge proofs. | Authentication method and success/failure category. |
| Full `Authorization`, `Cookie`, `Set-Cookie` | Contains bearer/session credentials. | Route template, correlation ID, boolean token-present. |
| Authorization code, PKCE verifier | Can be abused before code is consumed. | Protected transaction reference. |
| Raw OIDC Logout Token/ID Token | Contains user/session claims, risks token-purpose confusion. | Verified issuer, trusted session ref, event ID. |
| Unnecessary email, account number, tenant PII | Leaks user info when logs/metrics are broadly shared. | Access-controlled pseudonymous subject/tenant refs. |

Redaction must apply across **gateways, reverse proxies, token/revocation client middleware, Java filters, APM/tracing, exception handlers, message queues, and support tooling**—not just avoiding `logger.info(refreshToken)` in one method.

### 15.3. Operational metrics

- **Logout session invalidation latency:** from user POST until session is unusable on all BFF nodes.
- **AS RT revocation latency:** from local logout state until AS confirms family/token revoked.
- **Pending revocation queue age:** incomplete/retrying revocations.
- **Refresh attempts after logout:** must be rejected; log client/session ref and failure class, never raw RT.
- **RT family active after logout:** invariant to monitor when AS exposes family state.
- **AT accepted after logout:** measure against RS policy and published SLO; do not label intentional until-expiry behavior a "violation".
- **Outbox/consumer lag, duplicate events, network errors:** reveal slow revocation propagation.
- **Repeated logout/CSRF failure signals:** distinguish double-clicks from forged requests or DoS.

### 15.4. Never trust external reason codes

`reason_code=USER_REQUESTED` is only valid after verifying user session/CSRF/intent. If an admin or security service revokes an RT due to compromise, log `ADMIN_POLICY` or `SECURITY_REPLAY_DETECTED` per policy rather than misattributing it to user logout.

## 16. Anti-patterns to avoid

| Anti-pattern | Consequence | Right design |
| --- | --- | --- |
| **Logout = deleting browser cookie**. | BFF session/RT at AS can stay active. | Server-side session invalidation + RT revocation. |
| Deleting RT in `localStorage` without AS revoke. | RT copy stolen before logout still refreshes. | AS-side revocation per client profile + local cleanup. |
| Revoking rotated RT0 while successor RT2 stays ACTIVE. | Logout bypassed because family wasn't revoked. | Revoke family/grant/session per AS capability, check races. |
| Receiving 200 from RFC 7009 and assuming **all RTs in family are dead**. | Unrecognized tokens also return 200; successors may live. | Verify AS family contract or use family API. |
| Flipping session back to ACTIVE after revocation timeout. | Credentials resurrect/continue working while pending. | Local session fail-closed, outbox/retries. |
| In-flight RT refresh writes successor RT to vault post-logout. | Logout nullified, BFF revives session. | CAS session state/version when persisting response. |
| AS checks RT JWT signature/`exp` without checking revoked family. | Old RT keeps minting ATs after logout. | State check in token endpoint. |
| User logs out laptop yet AS revokes all grants for all clients. | Broad disruption violating user's chosen scope. | Explicit session/client/family scoping. |
| "Log out all devices" revoking only one tab's RT. | Other devices keep refreshing. | Enumerate/revoke all scoped families/sessions. |
| Treating OP SSO logout as automatic RT revocation. | RP/AT/RT may stay ACTIVE depending on provider. | Coordinate OIDC logout and OAuth revocation separately. |
| Equating RT revocation with immediate JWT AT death at RS. | Issued ATs can still work until `exp`. | Revocation-aware RS or communicated bounded TTL. |
| Putting RT or bearer AT in logout URL/query. | Credentials leak in browser history, logs, redirects. | Token in request body only to trusted AS endpoint. |
| SPA embedding static client secret to call revoke. | Secret extractable, client impersonation. | Public client registration or confidential BFF. |
| Unprotected GET logout on web apps. | Logout CSRF, DoS, or unintended multi-session revocation. | POST + CSRF/Origin/session validation. |
| Using `user_id` from request to revoke family without owner check. | IDOR/BOLA: user A revokes user B's tokens. | Verified subject, tenant/client/family authorization. |
| Treating unverified OP `state`/`sid` as global session lookup. | Forged Logout Tokens log out other users. | Verify Logout Token issuer/aud/sig/sid/sub/jti/events and replay. |
| RS trusting all ATs as active when AS is unreachable. | Fail-open on tokens that should be revoked. | Strict fail-closed where policy requires. |
| Logging raw RTs in retry queues. | Creates broadly accessible bearer credential store. | Protected vault references, TTL/restrictions, redaction. |
| Retrying multiple old RTs on `invalid_grant`. | Triggers reuse detection, amplifies attack alerts and load. | Stop refresh flow, handle session/logout policy. |
| Skipping multi-node or lost-response tests. | Races surface only in production, resurrecting sessions. | Integration/concurrency tests with shared storage. |

## 17. Real-world scenarios: choosing the right revocation scope

### 17.1. Laptop logs out, phone stays logged in

```text
User-42 / portal-bff
Laptop S1 -> Refresh Family F1
Mobile S2 -> Refresh Family F2
Grant G1  -> Authorization for portal-bff per policy
```

User selects **"Log out of this laptop"**:

1. RP invalidates session S1, invalidating all cookies/session references of S1.
2. AS revokes F1/current RT of S1 per contract.
3. ATs issued for S1 are handled per RS policy (denylist/session state/introspection or TTL).
4. F2/S2 can continue if policy allows and the user didn't choose all devices.

Never revoke F2 solely because it shares the same subject/client, unless security response or UI demands it.

### 17.2. User selects "Log out all devices"

UI must confirm scope. AS/RP must identify **all sessions and refresh families belonging to the verified user/client**. When revoking:

- Do not just call `/revoke` with the RT in the current browser/session.
- Use AS-supported admin/session-management APIs or revoke the grant when semantics match; note grant revocation can drop consent and force future re-consent.
- Handle each session's ATs per RS policy and check all BFF nodes.
- Audit the list of **safe references** and count of affected sessions, never raw RTs.

### 17.3. User loses an offline device

You cannot rely on the lost device's app to send revocation. The user needs **remote revocation** from another session or account security portal:

1. Authenticate owner (plus step-up if high risk).
2. Locate the exact session/client/family of the lost device.
3. AS revokes family, RP invalidates session reference, RS handles unexpired ATs.
4. Investigate if token/key exposure is suspected; broaden revocation per incident policy.

**Never trust a self-asserted attacker-controlled device name** as identity proof; use system-managed device metadata and verified user authority.

### 17.4. BFF revokes RT successfully, yet user remains logged into another app

The OP session or another RP stays active. That can be **correct behavior** if the scope was a single RP session. Ask the product whether it needs:

- Local RP logout?
- OP/SSO logout?
- Back-Channel Logout to RPs?
- Revoking delegated OAuth grants across apps?

Do not arbitrarily widen scope just because another app still displays the user.

### 17.5. Unexpired AT attempted after logout

Attacker holds an AT copied before logout. After RT family revocation, they call Orders:

- If RS introspection returns `active=false` or denylist/grant state updated, return `401 invalid_token`.
- If offline RS JWT only verifies signature/aud/exp, AT may still be accepted until `exp`.
- DPoP/mTLS reduces replay if the attacker lacks the bound key/cert, yet does not replace RS revocation.
- Incident review must evaluate **API calls accepted both before and after revocation time** within log/retention bounds.

### 17.6. Logout and immediate re-login

User logs out S1 and successfully logs into S2:

```text
S1 LOGGED_OUT, F1 REVOKED
S2 ACTIVE,     F2 ACTIVE, grant/session per new authorization

Old RT F1 -> cannot refresh.
New RT F2 -> works strictly under new grant/policy.
```

Never revive S1 or F1 just because the same user/client logged back in. Keep session IDs and token family references separate; a delayed F1 outbox revoke must never wipe F2 if scoped properly to F1.

### 17.7. BFF deleted RT before sending revoke

Problem:

```text
1. logout handler deletes RT in vault
2. tries calling AS /revoke with deleted RT
3. no longer has credential/handle to identify family to revoke
```

Fix: **lock the session first**, retain a **protected reference** sufficient for revocation/retries per AS capabilities, and wipe the vault completely after confirmation or monitoring policy. Never retain tokens forever in queues just for retries, and never allow pending RTs to be used by any session.

### 17.8. Consent withdrawn while OP session persists

User clicks **"Disconnect portal-bff"**; AS revokes the grant and RT families. The SSO session at the OP may remain. If portal starts a new OIDC request, the AS must evaluate **authorization/consent** as a fresh transaction per policy, never reusing the old grant's RT.

**Successful OIDC login does not automatically grant API authorization.** New tokens must match issuer, audience, scope, and business authorization at the RS.

## 18. Test matrix for logout and refresh token revocation

Sample test environment:

```text
Issuer / AS:        https://identity.example.com
OIDC Client:        portal-bff (confidential)
User:              user-42
Orders API:        aud = api://orders
Laptop Session:    S1 (ACTIVE)
Refresh Family:    F1, RT0 -> RT1 -> RT2 (current)
Mobile Session:    S2, Family F2 (ACTIVE)
AT1:               10 minutes remaining
Logout policy:     CURRENT_DEVICE; revoke F1 and session S1
```

The values above are **synthetic fixtures only**. Never put raw production tokens or credentials into test reports.

| Scenario | Expected result |
| --- | --- |
| Browser S1 sends POST logout with valid CSRF/session. | BFF locks S1, revokes F1/RT per AS capability, clears token vault/cookie, writes audit. |
| Browser without session sends POST logout. | Never revokes someone else's RT; can clear invalid cookie and return safe state. |
| Logout request is GET lacking CSRF/session intent per policy. | Causes no unexpected revocation/logout. |
| User A tries revoking user B's S2/F2 via body parameter. | Rejected by object authorization/tenant binding; B's session untouched. |
| User logs out S1 while S2/F2 on same client stay active. | F1 revoked; F2 unaffected under current-device policy. |
| Authorized user selects "log out all devices". | All scoped user/client sessions/families revoked; other clients per policy. |
| User logs out while RT2 is refreshing at AS. | AS/BFF prevent RT successor from reviving session; family revocation consistent and token response cleaned. |
| Refresh RT2 issued RT3, logout node holds stale RT2. | Never claim F1 revoked just because RFC 7009 returned 200 for RT2; check family semantics. |
| Refresh response AT3/RT3 arrives after `S1=LOGGING_OUT`. | CAS/session version rejects storing RT3 or flipping S1 ACTIVE. |
| AS token endpoint receives F1 RT after F1 REVOKED commits. | Rejects `invalid_grant`, mints no AT/RT. |
| AS token endpoint checks only RT JWT signature/`exp` skipping family state. | **Security test FAIL**: token endpoint must check revocation/grant. |
| RFC 7009 called with active RT and valid client. | `200 OK` empty body; RT revoked per contract, safe audit. |
| RFC 7009 called with expired/unknown/rotated RT. | `200 OK` per RFC, **does not** prove successor family revoked. |
| Client A attempts to revoke Client B's RT. | AS enforces client binding; denies cross-client revoke without leaking owner. |
| Confidential client auth fails at revocation endpoint. | Never skips auth, never reports revoke succeeded; local session stays locked and alerts ops. |
| Revocation endpoint times out after AS committed. | Safe retry/idempotency, session never revives, state confirmed via contract/reconciliation. |
| Revocation endpoint returns 503 and AS did not commit. | BFF keeps local session invalid, pending outbox/retry, never claims AS revoke confirmed. |
| Logout outbox dispatched twice. | Idempotent, creates no new session/tokens, never accidentally revokes F2. |
| Newer logout event arrives before delayed stale ACTIVE event. | Consumer does not overwrite REVOKED/LOGGED_OUT with ACTIVE. |
| BFF node A logs out while node B caches local session S1 ACTIVE. | Cache invalidation or strict store check blocks node B; denies refresh. |
| Tab B unaware of Tab A logout sends API request with old cookie. | Server-side session invalidation rejects request; UI syncs to logged out. |
| Browser session cookie deleted while server-side S1 ACTIVE. | **Security test FAIL**: session store must be invalid. |
| Browser Back renders old UI from cache. | Cannot call authenticated APIs with S1; sensitive data has proper cache policy. |
| Unexpired JWT AT1 while Orders verifies offline. | May continue being accepted until `exp`; never advertise instant AT revoke. |
| AT1 denylisted and RS checks exact issuer/`jti`. | Orders returns `401 invalid_token` despite unexpired JWT. |
| Opaque AT introspection after logout returns `active=false`. | RS rejects `401 invalid_token`. |
| Introspection cache retains `active=true` post-logout. | Test measures stale window, invalidation, or bounded TTL meeting SLO. |
| Revocation backend unavailable under strict RS policy. | Fail-closed/appropriate infra error, never default-allow. |
| Active AT lacks `orders:write`. | Orders rejects `403 insufficient_scope`, distinct from revoked AT. |
| Active AT with right scope yet order in another tenant. | RS rejects per object-level policy, not solely OAuth login. |
| OP SSO logs out while RT family unrevoked at AS. | Test highlights two independent steps; policy coordinates if required. |
| Back-Channel Logout Token invalid signature/unknown issuer. | RP rejects, never revokes another user's session. |
| Valid Back-Channel Logout Token replayed with same `jti`. | RP handles idempotently/replay-safely without revoking new sessions. |
| Logout Token `sid` from another issuer matches local session ID. | Session lookup namespaced by expected issuer/client, never cross-issuer. |
| Front-channel OP logout iframe fails due to browser cookie policy. | Has reconciliation/back-channel or fallback; never relies solely on iframe. |
| SPA hardcodes `client_secret` to call revocation. | Architecture test FAIL; use public client profile or BFF. |
| Mobile offline logout clears local token before AS receives revoke. | Local session closed, pending remote state tracked, recovery/remote revoke per policy. |
| User re-logs into S2 right after S1 logout, delayed F1 outbox arrives. | F1 revoke does not kill S2 session/family due to distinct ref/version. |
| RT/AT appears in gateway logs, audit events, or queues. | Security test FAIL; enforce redaction and vault references. |
| Logout pending too long while UI claims "all tokens cut immediately". | Product/security contract FAIL; display accurate status and alert pending. |

### 18.1. Concurrency test with controlled barriers

```text
Setup:
  Shared session store: S1 ACTIVE, version=12, RT2 current
  AS refresh family F1 ACTIVE

Thread A (refresh):
  read S1 ACTIVE version 12
  send RT2 to AS; block before saving RT3

Thread B (logout):
  commit S1 LOGGING_OUT version 13
  revoke F1 at AS; commit F1 REVOKED

Release A:
  tries CAS save RT3 with expected version 12

Expected:
  CAS fails, session remains invalid
  RT3 cannot be used at AS after family revoke
  no AT minted after AS revoke commit
```

Run across **multiple BFF instances/AS nodes** and a shared transaction store. Never rely solely on single-JVM `synchronized` to declare races eliminated.

### 18.2. Java test pseudocode

```java
// Illustrative test doubles, not standalone compilable.
@Test
void logoutMakesCurrentRefreshFamilyUnusable() {
    logoutService.logoutCurrentDevice(browserS1, validCsrfRequest);
    assertEquals(LOGGED_OUT, sessions.get(S1).state());
    assertFamilyRevoked(F1);

    assertOAuthError("invalid_grant", () ->
        tokenEndpoint.refresh(RT2, portalBffClient));
}

@Test
void concurrentRefreshCannotRestoreLoggedOutSession() {
    RefreshAttempt attempt = refreshService.start(S1, RT2, 12L);
    logoutService.logoutCurrentDevice(browserS1, validCsrfRequest);

    assertFalse(refreshService.tryStore(
        attempt, successorRt3, newAccessToken));
    assertNotEquals(ACTIVE, sessions.get(S1).state());
}

@Test
void logoutOneDeviceDoesNotRevokeOtherDeviceByDefault() {
    logoutService.logoutCurrentDevice(browserS1, validCsrfRequest);
    assertFamilyRevoked(F1);
    assertFamilyActive(F2);
}

@Test
void revocationTimeoutDoesNotReactivateLocalSession() {
    asRevocation.simulateTimeout();
    LogoutOutcome outcome =
        logoutService.logoutCurrentDevice(browserS1, validCsrfRequest);

    assertFalse(sessions.get(S1).canAuthenticate());
    assertEquals(PENDING_REVOCATION, outcome.asRevocationState());
    assertTrue(logoutOutbox.hasRetryFor(S1));
}

@Test
void staleRefreshTokenRevocationDoesNotProveFamilyRevoked() {
    asRefresh.rotate(RT2, RT3);
    assertEquals(200, asRevocation.revokeToken(RT2).httpStatus());
    assertFamilyMayRemainActiveUntilExplicitlyRevoked(F1);
}

@Test
void oldJwtMaySurviveWithoutRsRevocationChecks() {
    logoutService.revokeRefreshFamily(F1);
    assertExpectedJwtExpiryWindowWhenRsIsOfflineValidator(AT1);
}
```

The final test **recognizes a limitation**, not recommending leaving ATs usable against policy. If business requires immediate AT revocation, tests must configure RS denylist/introspection/grant checks and assert `401 invalid_token`.

### 18.3. OIDC logout error tests

```text
1. Logout Token from untrusted issuer -> reject, do not revoke S1.
2. Logout Token aud missing RP client_id -> reject.
3. Logout Token invalid events / missing sid-sub per profile -> reject.
4. Logout Token nonce present when profile forbids -> reject.
5. Logout Token stale/replayed jti -> idempotent/deny per profile.
6. OP logout succeeds while AS RT revoke errors -> RP local stays invalid,
   record pending and do not claim all tokens revoked.
```

## 19. Self-check questions

1. Why is deleting the browser session cookie insufficient to stop a stolen refresh token from working?
2. Where does RFC 7009 accept the RT, and is `token_type_hint` proof of token type?
3. Why does RFC 7009 return `200 OK` for unrecognized tokens?
4. Does revoking an RT automatically invalidate all issued JWT ATs at the RS immediately?
5. When a user selects "Log out this device", how must RT family F1 be isolated from F2 on another device?
6. If a user selects "Disconnect app", is revoking only the current RT sufficient?
7. Rotation RT0 → RT1 → RT2: why doesn't revoking RT0 necessarily block RT2?
8. If a refresh request returns RT3 after the BFF session is already `LOGGING_OUT`, may RT3 be saved in the vault?
9. What must the AS verify upon receiving a new RT after logout?
10. Does `invalid_grant` from a refresh token guarantee the user just logged out?
11. When the AS revocation endpoint times out, can revocation be assumed completely failed or definitely succeeded?
12. If a local session is locked while AS revocation is pending, how should the client communicate status?
13. Are BFF logout and OIDC RP-Initiated Logout identical?
14. Does an OP Back-Channel Logout Token automatically revoke all of the RP's OAuth RTs?
15. Why must back-channel logout verify issuer, audience, signature, `events`, `sid`/`sub`, and `jti`?
16. During mobile offline logout, can a previously exposed RT still work at the AS?
17. Why do browser logout endpoints need CSRF protection?
18. Do DPoP/mTLS replace AS-side RT revocation?
19. For an unexpired AT, when does the RS return `401 invalid_token` vs. `403 insufficient_scope`?
20. Does logging out all devices automatically delete user data previously downloaded by a third party?

**Suggested answers:**

1. The RT is a credential at the AS/token vault; copies can still be used unless revoked by the AS.
2. RT in a `POST` form body to a trusted revocation endpoint; hint only aids lookup.
3. Avoids a token-existence oracle; does not prove the family was revoked.
4. No. Offline JWTs may remain accepted by RSs until `exp` without revocation-aware checks.
5. Sessions/families must bind issuer, client, subject, and device; current-device logout handles only F1.
6. Not necessarily. Revoke the grant/consent and linked RT families/ATs per policy.
7. RT0 may have rotated; AS returns 200 for the old token while successor RT2 stays active absent family policies.
8. No. CAS must verify state/version and never revive the local session.
9. Token/client binding, RT expiry/rotation/reuse, ACTIVE family/grant, and policy before minting AT.
10. No. Could be expired, rotated, wrong binding, revoked family, or grant.
11. No. Outcome is **uncertain**; require local fail-closed and retry/reconciliation.
12. Clearly state the local session closed while AS revocation is processing if true; never promise "all tokens are dead".
13. No. Local RP session/logout and OP SSO session are separate layers that can be coordinated.
14. Not automatically. RP/AS must map sessions and RT families and revoke proactively per policy.
15. Prevents forged logouts, cross-issuer/session confusion, and replays.
16. Yes. Local RT deletion doesn't immediately reach the AS offline, requiring remote revocation/retries per policy.
17. Prevents logout CSRF/DoS or unintended broad-scope revocations.
18. No. Sender constraints reduce bare-string replay, yet a legitimate client can still refresh if the RT/family is ACTIVE.
19. Invalid/revoked/expired AT → `401 invalid_token`; valid AT lacking scope → `403 insufficient_scope`.
20. No. OAuth logout/revocation blocks future access; it does not erase existing data copies.

## 20. Implementation checklist: Refresh token revocation on logout

### 20.1. Define logout semantics

- [ ] Separate **log out current session**, **log out all devices of client**, **disconnect grant/consent**, and **log out OP/SSO**.
- [ ] UI reports the **true scope**, never calling cookie deletion "revoked all tokens".
- [ ] Reliably map session ↔ verified issuer ↔ client registration ↔ subject ↔ grant ↔ RT family.
- [ ] For Client Credentials grants, use service credential/grant revocation rather than user logout semantics.
- [ ] If supporting remote device logout, authenticate subject/admin and verify object/tenant authorization before revoking families.

### 20.2. BFF/RP and browser sessions

- [ ] Browser logout uses **POST**, with CSRF/Origin/session validation and no open redirects.
- [ ] BFF invalidates **server-side session**; sending cookie expiry is only part of cleanup.
- [ ] Session state transitions `ACTIVE → LOGGING_OUT/PENDING_REVOCATION → LOGGED_OUT` (or equivalent) are monotonic; never revive on timeout.
- [ ] Shared session/token store uses CAS/versioning or transactions to block late RT successor writes post-logout.
- [ ] Token vault stops serving RTs for logging-out or logged-out sessions.
- [ ] Outbox/retry stores **safe references**; if raw RT is briefly needed for RFC 7009, keep in protected/short-retention vault, never in queues/logs.
- [ ] Clean local AT/RT and cookie/session references per policy after securing needed revocation/retry capability.
- [ ] Multiple browser tabs/Back caches cannot call APIs with invalidated sessions; never treat UI as the security source of truth.

### 20.3. Authorization Server and RFC 7009

- [ ] Trusted HTTPS revocation endpoint; send RT in `POST` form body with `token_type_hint=refresh_token` as hint only.
- [ ] Confidential client authentication per registration; public clients never embed shared client secrets.
- [ ] AS enforces token/client binding, issuer, grant, and revocation authority without leaking token existence.
- [ ] Follow `200 OK` for unknown/invalid tokens per RFC 7009, yet **never infer family revocation completed**.
- [ ] Verify whether AS supports **revoking RT families/grants**; if single-RT only, document limits under rotation.
- [ ] Every token endpoint refresh checks **ACTIVE family/grant**, token generation, and rotation/replay state before issuance.
- [ ] Concurrent family revocation/refresh uses transactions/locking/CAS across all AS nodes.
- [ ] On RT reuse handling, audits/revocations **commit durably** before returning errors, avoiding silent rollbacks via exceptions.
- [ ] During AS outages, local sessions stay invalid, pending revokes are retried/reconciled, and operations observe them.
- [ ] Revoking one session never arbitrarily drops other sessions/grants unless selected by the user.

### 20.4. Resource Server and unexpired ATs

- [ ] Explicitly define post-logout AT behavior: **until-expiry**, **bounded-staleness**, or **near-immediate revocation**.
- [ ] For JWTs, RS verifies `iss`, `aud`, signature/alg, token type, `exp`/`nbf`, scope, and policy; add denylist/session/grant state if early blocking is required.
- [ ] For opaque ATs, use trusted `active` introspection with caches/invalidations meeting the revocation SLO.
- [ ] If event-driven, include outbox, retries, idempotency, version ordering, TTL/reconciliation; never trust stale ACTIVE over REVOKED.
- [ ] Strict RS validation **never treats UNKNOWN as ACTIVE**; handle backend outages by fail-closed/appropriate infra errors.
- [ ] API returns `401 invalid_token` for revoked credentials; `403 insufficient_scope` for missing scopes; still enforces owner/tenant/object policies.
- [ ] Define handling for **in-flight sensitive operations**, optionally rechecking authorization before commit.
- [ ] Never accept ID Tokens, refresh tokens, authorization codes, or client assertions as access tokens at the RS.

### 20.5. OIDC logout and public clients

- [ ] RP-Initiated Logout uses trusted OP metadata, registered `post_logout_redirect_uri`, and proper `state`, never placing RTs in URLs.
- [ ] Front-Channel Logout is never relied upon as the sole reliable signal to revoke families when browser iframes/cookies can be blocked.
- [ ] Back-Channel Logout Tokens verify issuer, audience, signature, `events`, `sid`/`sub`, `jti`/replay, `iat`, and absence of `nonce`.
- [ ] Mapping OP `sid` → RP session/RT family is namespaced by issuer/client, preventing cross-user logouts.
- [ ] OP SSO logout does not automatically revoke RTs; execute separate policy steps if required.
- [ ] SPAs/native apps use public client profiles, RT rotation or sender-constraining against replay, and platform-appropriate secure storage/XSS defenses.
- [ ] Mobile offline logout has local invalidation, remote revoke/retry strategies, or session management from other devices.

### 20.6. Security QA, operations, and auditing

- [ ] Never log raw RTs/ATs, secrets, DPoP keys, `Authorization`/`Cookie` headers, code verifiers, or raw ID/Logout Tokens.
- [ ] Audits record verified actor, issuer/client/session/family references, outcome, logout scope, timestamp, and reason code with proper retention.
- [ ] Test stale RTs after rotation, two BFF nodes, late refresh responses, replayed/duplicate logouts, and CAS.
- [ ] Test AS revocation timeouts/503s, lost responses post-commit, outbox retries, token vault cleanup, and fail-closed sessions.
- [ ] Test S1 logout not revoking S2; global logout truly revoking all selected sessions/families.
- [ ] Test unexpired JWT ATs against offline RS vs. revocation-aware RS; never claim instant blocking if unsupported.
- [ ] Test CSRF, IDOR/BOLA on session/family refs, malicious OIDC Logout Tokens, and cross-issuer `sid` confusion.
- [ ] Define and measure **RT revoke SLO**, session invalidation lag, AT revocation lag, and overdue pending jobs.
- [ ] Maintain an incident runbook for leaked RTs or stolen devices: revoke, inspect existing ATs, check caches/keys, and notify appropriately.

## Foundational references

- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, `token`/`token_type_hint`, client authentication, `200 OK` for unrecognized tokens, relationship between revoking RTs and ATs.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS/client/RS, authorization grants, access/refresh tokens, `invalid_grant`, and token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token rotation/sender-constraining in public clients, replay defense, and modern OAuth controls.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, token metadata, and introspection cache consequences on revocation.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `401 invalid_token`/`403 insufficient_scope`.
- **RFC 7519 / RFC 9068:** JWT claims and JWT Profile for OAuth 2.0 Access Tokens, issuer, audience, expiry, token type, and limits of offline JWT validation.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting Authorization Codes during login/fresh sessions in OAuth/OIDC.
- **RFC 9449 / RFC 8705:** DPoP and mTLS sender-constrained tokens, mitigating replay without replacing token revocation.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** restricting audience/resources where supported by the AS.
- **OpenID Connect Core 1.0:** OP/RP, ID Token, authentication session, `prompt`, `max_age`, and `auth_time`.
- **OpenID Connect RP-Initiated Logout 1.0:** ending OP SSO sessions via `end_session_endpoint` and post-logout redirects.
- **OpenID Connect Front-Channel Logout 1.0:** browser-mediated notifications between OP and RP, noting browser cookie/iframe limitations.
- **OpenID Connect Back-Channel Logout 1.0:** Logout Token validation and server-to-server notifications to RPs.
- **OWASP OAuth 2.0 Cheat Sheet / OWASP Session Management Cheat Sheet:** token storage, logout session invalidation, CSRF, cookie attributes, least privilege, and credential leak prevention.

**Takeaway:** **Revoking refresh tokens on logout** is more than deleting the RT in the browser or clearing cookies. You must identify the exact **session and logout scope**, lock the session at the client/BFF, **revoke the active RT or RT family/grant at the Authorization Server per real capabilities**, and prevent **concurrent refreshes/lost responses** from reviving the session. **RFC 7009 returns `200 OK` even for unrecognized tokens**, so revoking a stale RT never proves successors died. Moreover, **already-issued access tokens have their own lifecycle**, especially offline-verified JWTs; if logout must cut API access immediately, you need a **revocation-aware Resource Server**. OIDC OP logout, consent/grant revocation, AT revocation, and session cleanup are **separate yet coordinated** steps in a workflow equipped with proper testing, auditing, CSRF protection, versioning, retries, and fail-closed design.
