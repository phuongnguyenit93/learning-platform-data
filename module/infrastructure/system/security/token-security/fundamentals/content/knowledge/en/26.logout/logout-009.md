# Logout on Suspected Token Exposure

An employee notices a debug path containing an **access token** was written to a widely readable logging system. Or a mobile app reports a lost device that is still logged in and holds a **refresh token**. The user clicks **Log out** in a different browser. Has that blocked whoever holds the copied token?

**You cannot assume it is blocked.** Local logout normally only terminates the session and credentials held by **the active device**. An attacker can keep using a copied **Bearer access token** for as long as the token remains valid and within scope. With a **refresh token**, the holder can request new access tokens until the refresh token or grant is invalidated. If the system uses self-contained JWTs without checking revocation state, even after the authorization server (AS) records logout, resource servers (RS) may still accept the old access token until `exp`.

Therefore, **logout on suspected token exposure** is part of a **credential compromise response process**, not merely clearing UI state. The objective is to **contain damage, block continued use, restore sessions safely, verify revocation effectiveness, and investigate root cause**, without overly disrupting unrelated sessions or accounts.

This lesson belongs to the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects the trust model and lifecycle of **JWTs, opaque tokens, access tokens, refresh tokens, and ID tokens**, claims `iss`, `aud`, `scope`, `jti`, OAuth 2.0/OIDC flows, token storage, revocation, replay defense, Java/Spring Security, operational scenarios, and testing.

## 1. Distinguishing "suspected exposure" from "confirmed misuse"

**Suspected compromise:** Indicators show a token/secret may have entered an unsafe place, though unauthorized use is not yet confirmed.

Examples:

- A token appeared in logs, error reports, or a support chat thread.
- A device with an active session was lost.
- An unfamiliar browser extension or script had access to read storage tokens.
- A repository or CI artifact once contained credentials.
- Refresh token rotation detected an older token being reused.
- An API observed a bearer token from an unusual location/device.

**Confirmed misuse:** Evidence shows the token was used without authorization—such as API calls, token refreshes, or data mutations not performed by the legitimate owner.

Do not wait until money or data loss is confirmed before acting. **Containment actions can be triggered according to risk**, provided scope is clearly defined and broad unnecessary outages are avoided.

### Three initial principles

1. **Assume copies of the token may still exist outside the client.** Clearing current storage does not delete copies in logs, attacker memory, or proxies.
2. **Cut off token re-issuance**, especially refresh token families/grants and sessions enabling silent login.
3. **Verify protected resources actually reject the exposed token**, rather than just confirming the Logout button returned HTTP 200.

## 2. Trust model and parties that must coordinate

| Component | Responsibility on suspected exposure |
|---|---|
| **Client / Relying Party (RP)** | Stop using credentials, invalidate local sessions, clear storage/caches, cancel refresh jobs, require reauthentication. |
| **Authorization Server (AS)** | Locate tokens/grants, revoke refresh/access tokens as supported, lock reuse, emit audits, and manage client/subject sessions. |
| **OpenID Provider (OP)** | Manage SSO sessions; terminate OP sessions via OIDC logout flow if risk involves the authentication session. |
| **Resource Server (RS)** | Enforce revocation/status, `aud`/`scope`/token type, reject expired or blocked tokens, check data access. |
| **Security/operations** | Verify leak vector, scope, timeframe, linked tokens/grants, update policies, and notify appropriately. |
| **User/admin** | Initiate reports, confirm security actions, or reauthenticate through a trusted channel when needed. |

```mermaid
flowchart TD
    SIGNAL[Suspected token exposure detected] --> TRIAGE{Credential type and blast radius?}
    TRIAGE --> LOCAL[Invalidate local session / device state]
    TRIAGE --> AS[AS: revoke token / refresh family / grant]
    TRIAGE --> OP[OP: terminate SSO session if needed]
    AS --> RS[RS: enforce denylist / introspection / status]
    LOCAL --> REAUTH[Require safe reauthentication]
    OP --> REAUTH
    RS --> VERIFY[Test old token is rejected]
    REAUTH --> VERIFY
    VERIFY --> ROOT[Investigate leak vector, audit, remediate]
    ROOT --> CLOSE{Critical risks verified mitigated?}
    CLOSE -- No --> TRIAGE
    CLOSE -- Yes --> DONE[Close incident per policy]
```

**Not every access token leak requires logging out the user's entire SSO**, yet if token exposure accompanies session hijacking, malware, or multiple leaked credentials, handling only one access token is insufficient.

## 3. Classify the credential before choosing actions

| Suspected exposed credential | How it can be abused | Priority handling |
|---|---|---|
| **Bearer access token** | Call RS within `aud`/`scope` while token remains valid. | Revoke/block token at AS/RS; determine `exp` and blast radius. |
| **Refresh token** | Mint new access tokens, potentially extending access. | Revoke refresh token **and linked family/grant per policy**, prevent rotation races; handle already-issued tokens. |
| **RP session cookie** | Impersonate app session if server still accepts it. | Invalidate **server-side session**, clear cookies, prevent session fixation; review session-bound refresh/access tokens. |
| **OP/SSO session** | Initiate fresh authentications without a password per OP policy. | Terminate OP session(s), SLO if needed; do not assume tokens are revoked. |
| **OIDC ID token** | Leak identity claims, aid token/login confusion if RP validation is flawed. | Assess PII/transaction impact; block token substitution; log out RP/OP if session is implicated; **never treat ID token as an API access token**. |
| **Client secret** | Authenticate confidential client, potentially minting tokens per permitted grants. | Rotate/revoke secret, audit all client grants, roll out to workloads; user logout alone will not fix this. |
| **DPoP private key / mTLS private key** | Enables using key-bound tokens if attacker also holds the token. | Revoke/rotate keys, certificates, and bound tokens; check proof/cert at RS. |
| **Authorization code / device code** | Complete an unfinished transaction under matching conditions. | Cancel transaction, enforce PKCE/client binding/TTL/one-time; do not only delete access tokens. |

**The token type and compromised entity dictate logout scope.** A token owned by a `client_credentials` grant does not represent a user session; revoking a client credential does not mean logging out all users.

## 4. Which signals suffice as evidence for containment?

Do not rely solely on IP address changes, because VPNs/mobile/NAT create false positives. Combine signals:

| Signal | Value | Limitation |
|---|---|---|
| Raw token written to logs outside trust boundary. | Concrete credential exposure path. | Does not prove anyone read the log yet. |
| Refresh token reused after rotation. | Can indicate an old token was replayed. | Legitimate client races/retries must also be distinguished. |
| Same token appears from two anomalous environments close together. | Increases suspicion of token copying. | NAT, shared proxies, or roaming introduce noise. |
| User reports a lost logged-in device. | Exposes possible local sessions/tokens/keys. | Storage encryption and device locks affect exposure likelihood. |
| Token appears in URL/Referer. | May leak via analytics, web servers, third parties. | Defines log/tracing scope to investigate. |
| Client secret committed to repository. | Clear trace of credential exposure. | Must check repo visibility, forks, CI logs, artifacts. |
| Unusual API operations after leak timestamp. | May indicate misuse already occurred. | Compare against legitimate business activity. |

**Proportionate response:** a short-lived token copied inside an internal controlled zone differs from a long-lived refresh token published publicly. Even so, **never use "no strange API calls seen yet" to conclude a token wasn't stolen**.

## 5. Four distinct goals in logout on suspected exposure

1. **Stop using the current session** — local logout and cleanup.
2. **Stop creating new sessions via SSO** — OP session logout/reauthentication when needed.
3. **Stop issuing new access tokens** — revoke refresh tokens/grants/credentials.
4. **Stop RSs from accepting old access tokens** — enforce revocation/status/denylist/expiration.

| Control | Local session | OP SSO | Refresh/access issuance | Already-issued access tokens |
|---|---|---|---|---|
| Local logout | Yes | Not by default | Not by default | Not by default |
| OIDC RP-Initiated Logout | RP should clean up | Yes per OP policy | Not by default | Not by default |
| Revoke refresh token/grant | Not automatic | Not automatic | Yes per revocation policy | Needs separate handling |
| Revoke access token at AS | Not automatic | Not automatic | Only processed token | Requires RS enforcement |
| RS denylist/status | Not automatic | Not automatic | Does not replace issuance block | Yes at configured RSs |
| Coordinated global logout | Per goal | Per goal | Per goal | Depends on enforcement mechanism |

**Never assign a single global `"LOGGED_OUT"` status across all layers**, because one part may succeed while another times out or lacks integration.

## 6. Recommended response sequence: contain first, investigate second

An exposure runbook can begin with:

1. **Intake signal** and create an incident ID; avoid asking users to paste raw tokens.
2. **Classify credential** and identify issuer/client/grant/token references from trusted internal sources.
3. **Select the smallest safe containment scope**: single token, grant/family, one device, one user, one client, or entire tenant.
4. **Block issuance/replay:** revoke grants/refresh families, invalidate sessions, and apply RS denylists/status where needed.
5. **Stop local credential usage:** cancel refresh jobs, clear state, log out app.
6. **Terminate OP SSO session** if signs suggest the SSO session itself is untrusted.
7. **Verify results at RS/token endpoints**, not only in the UI.
8. **Reauthenticate through a trusted channel**; issue fresh sessions/credentials with key/secret rotation if needed.
9. **Isolate and patch the leak vector**, audit accessed resources, and notify per policy.
10. **Close incident** once major replay channels are verified contained.

Do not delay containment just to finish gathering all forensics. At the same time, **preserve minimal sanitized evidence** before wiping leak sources per investigation and retention policies.

### Sample path: exposed refresh token on mobile

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant APP as Mobile client
    participant AS as Authorization Server
    participant RS as Resource Server
    participant SOC as Security / Incident Service
    U->>APP: Report lost device / suspected token leak
    APP->>SOC: Send incident reference, never log raw token
    SOC->>AS: Revoke refresh family / grant per policy
    AS->>AS: Mark revoked, block refresh reuse
    SOC->>RS: Sync denylist/grant status if early access revoke needed
    APP->>APP: Clear local credentials, cancel jobs, invalidate app session
    SOC->>AS: Evaluate OP SSO logout / global sessions
    SOC->>RS: Verify exposed token can no longer access resources
    SOC-->>U: Require reauthentication and report completed scope
```

This flow **does not require the lost mobile app to send the revocation request itself**; the owner can use another safe device while backend/AS handle grant/session management.

## 7. Local logout: necessary yet insufficient

At the RP, local logout includes:

- Invalidating the active server session.
- Clearing authentication/SecurityContext.
- Deleting local cookies with matching Domain/Path and removing owned token entries.
- Cancelling outstanding requests, background refreshes/syncs, and UI authenticated state.
- Deleting or blocking session-scoped credential caches.
- Bumping **generation/version** so stale responses cannot recreate the session.
- Avoiding putting raw credentials into redirect URLs, logs, or telemetry.

**Deleting cookies does not replace invalidating the server session.** If an attacker already holds the old cookie and the backend still accepts it, browser logout is insufficient.

### If the leaked token exists elsewhere

```text
T0: Access token T issued, exp = T0 + 15 minutes.
T1: Copy of T written to logs/read by attacker.
T2: User performs local logout: client deletes T from memory.
T3: Attacker uses copy of T at Orders API.
T4: If RS is unaware of revocation, request may still succeed.
```

Preventing T3 requires **RS token validation and revocation enforcement**; never rely on the RP's UI state.

## 8. When is OP/AS SSO logout necessary?

If an **SSO session cookie**, session fixation, browser compromise, or re-authentication via an active OP session is suspected, local RP logout is insufficient.

OIDC **RP-Initiated Logout 1.0** lets the RP ask the OP to end the authentication session via `end_session_endpoint` (if supported by the OP) with parameters like `id_token_hint`, `post_logout_redirect_uri`, and `state` per contract.

```http
GET /connect/logout?id_token_hint=ID_TOKEN_HINT_PLACEHOLDER&post_logout_redirect_uri=https%3A%2F%2Fapp.example.test%2Flogged-out&state=LOGOUT_STATE_PLACEHOLDER HTTP/1.1
Host: id.example.test
```

**Only send hints to a trusted OP.** OP logout can affect multiple RPs sharing SSO, yet **does not by default invalidate already-issued access/refresh tokens**. In token leak incidents, combining token/grant revocation is usually necessary.

**OP logout is not a universal standard "log out all devices".** Terminating all OP sessions of a subject requires provider-specific session management capabilities.

## 9. Suspected compromised access tokens: JWTs vs. opaque tokens

### Opaque access token

The RS can call **RFC 7662 Token Introspection**. After the AS revokes the token, the response can be:

```json
{"active": false}
```

However, an **introspection cache** at the RS might still hold `active=true` for a period. Account for the **revocation latency budget**.

### Self-contained JWT access token

An illustrative JWT access token payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "jti": "reference-abc",
  "iat": 1795410000,
  "exp": 1795410900
}
```

This is a sample payload, **not a signed JWT**. The RS can verify signature, issuer, expiry, audience, and scope **without calling the AS**. If an unexpired token leaked, revoking at the AS **does not automatically make the RS reject it**.

Options for early blocking depending on design:

- **`jti` denylist** (or token reference safely recognized by RS) retained until `exp`.
- **Grant/session version** or grant revocation status fetched by RS over a trusted channel.
- **Issued-before cutoff** scoped accurately by issuer/subject/client/grant when blocking groups of tokens.
- **Introspection/status check** against AS with a tight cache TTL.
- **Short access-token TTL** to bound the risk window when instant revocation is unsupported.

**Never rotate the global signing key just to revoke one token** unless key/signature compromise occurred and system-wide impact was evaluated. Global key rotation can break every active session and is not routine revocation.

## 10. Revocation latency: "revoked" must be measurable

Consider:

```text
T=00s: AS issues opaque token; RS introspects active=true and caches 60s.
T=10s: Token suspected exposed; user requests logout.
T=12s: AS marks token revoked.
T=20s: RS still uses cached active=true, may continue allowing access.
T=60s: Cache expires; RS calls introspection -> active=false.
```

**When AS marks revoked ≠ when all RSs reject the token.** With stateless local JWT verification, this lag can stretch all the way to expiry.

### Variables to record in an incident

| Variable | What to measure/know |
|---|---|
| `token.exp` | Upper bound when the token expires naturally. |
| `revoked_at` | When the AS recorded revocation. |
| `rs_enforcement_at` | When RS/gateway actually began rejecting. |
| Introspection positive cache TTL | How long stale `active=true` persists. |
| Denylist propagation lag | Sync time across nodes/regions. |
| Clock skew | Time drift between AS and RS. |
| In-flight API requests | Whether requests authorized pre-revoke still complete side effects. |

**Define a revocation SLO**, such as "suspected exposed tokens must be rejected by sensitive APIs within time X per policy", rather than promising "instant invalidation" when architecture cannot deliver it.

## 11. Suspected exposed refresh token: prioritize cutting re-issuance

A refresh token can mint new access tokens **without user interaction**. That is normally a bigger hazard than a short-lived access token.

Response:

1. Identify the associated **grant and refresh-token family** (if rotated).
2. Transition the grant/family to **REVOKED/COMPROMISED** per AS policy.
3. Reject all refreshes from the flagged family, including tokens minted during a race.
4. Revoke related access tokens within the required revocation latency.
5. Stop background jobs and clear client credentials.
6. Require reauthentication from a trusted session/device upon recovery.
7. Issue an independent new family after verifying the leak vector is closed.

### Refresh token rotation and reuse detection

```text
Initial refresh token: R1
R1 validly used -> AS issues R2; R1 invalidated.
R1 reappears -> suspected reuse.

If reuse policy flags family compromised:
    R1: invalid
    R2: revoked
    R3 or tokens issued in race: handled per grant policy
    Client: must log in again
```

**Reuse detection does not always prove an attacker.** It can stem from client timeout retries, two browser tabs, or unsynchronized workers sharing a token. Yet **from a security standpoint you cannot tell who holds the legitimate token**, so many ASs revoke the whole family and force reauthentication; investigate client sync bugs after containment.

## 12. RFC 7009 Token Revocation and response limits

OAuth 2.0 Token Revocation (RFC 7009) lets clients ask the AS to revoke tokens:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_AUTH>

token=REFRESH_TOKEN_PLACEHOLDER&token_type_hint=refresh_token
```

**Notes:**

- Request uses TLS; `token` goes in the form body, never the URL.
- `token_type_hint` is a **hint**, not proof of token type.
- Client authentication/authorization follows AS and client type rules.
- Per RFC 7009, the AS can return **HTTP 200** even for non-existent tokens to prevent enumeration.
- Never use HTTP 200 as proof that all linked access JWTs are rejected by RSs.
- Know whether revoking a token cascades to **grants/families** and related access tokens per AS policy.
- An access token leaked in logs must never be sent to untrusted endpoints outside the trusted AS/RS just to "check" it.

In compromise workflows, use an **incident service/backend** coordinating revocation by grant reference rather than asking users to paste raw tokens into helpdesk chats.

## 13. Log out all sessions, revoke one grant, or full account?

Containment scope varies:

| Scenario | Minimal scope that may suffice | When to broaden |
|---|---|---|
| One access token exposed in logs with identifiable `jti`. | Block that token at RS, clean logs, review issued access rights. | Signs refresh/session also leaked or token was abused. |
| Refresh token of one lost mobile device. | Revoke that device's family/grant, revoke linked access, clear app state. | Malware/account takeover or inability to isolate family. |
| RP session cookie exposed. | Invalidate session ID, clear cookie, cancel session-owned authorized clients. | OP session also hijacked or cookies stolen across devices. |
| User reports account takeover. | Revoke multiple grants/SSO sessions, reauthentication, credential recovery. | Multiple clients/sessions compromised. |
| Client secret made public. | Rotate/revoke client credentials and audit grants. | Additional token/signing key compromise or mass impersonation risk. |
| AS signing key suspected exposed. | Dedicated trust-anchor/JWKS and token-validity incident. | May need key rotation, mass token invalidation, full RS coordination. |

**Never automatically log out every user in a tenant because of one exposed token**, unless the threat model forces it. Yet never pick an overly narrow scope when evidence points to whole-grant or endpoint compromise.

## 14. Global logout across multiple devices and tenants

A user may have:

```text
Desktop Orders:
    RP session S-WEB
    OP session O-WEB
    Refresh family F-WEB

Mobile Orders:
    App session S-MOB
    OP/browser session O-MOB
    Refresh family F-MOB

Reports:
    RP session S-REPORT
    Grant G-REPORT
```

When a token from `F-WEB` is suspected exposed, policy may revoke only `G/F-WEB`. When **full account compromise** is suspected, act more broadly: OP session invalidation, multiple RPs, refresh families, and active access token validation.

### Identity constraints

Every global revocation must pinpoint:

- **Issuer** (`iss`).
- **Subject ID** (`sub`) within the issuer namespace.
- **Tenant/organization** in multi-tenant systems.
- **Client ID**, grant ID, device/session ID if narrowly scoped.
- **Principal type**: end user, service account, workload.

**Never delete sessions by a bare `sub` string** since it can collide across issuers; never trust a client-supplied `tenant_id` header to choose grants to revoke.

## 15. OP logout and Front-/Back-Channel Logout do not replace revocation

When the user clicks "Log out account across all apps", ending the OP SSO session and notifying RPs may be necessary.

| Mechanism | Role | Limit |
|---|---|---|
| **OIDC RP-Initiated Logout** | RP asks OP to end SSO session via `end_session_endpoint`. | Does not automatically revoke access/refresh tokens. |
| **OIDC Front-Channel Logout** | OP notifies RP of logout via browser. | Subject to cookie/iframe/browser restrictions. |
| **OIDC Back-Channel Logout** | OP sends **Logout Token** to RP server-to-server. | Must verify event JWT and invalidate exact session; does not auto-revoke access tokens. |
| **RFC 7009 Revocation** | Client/AS handles token/grant revocation. | Does not automatically delete browser sessions across RPs/OP. |

**A Back-Channel Logout Token is neither an access token nor an ordinary ID token**. RPs must check issuer, audience, signature, `events`, `iat`, `jti`, `sid`/`sub` per profile, handling replays and idempotency.

In a token leak incident, using SLO to stop session-based re-login makes sense **when evidence indicates SSO/sessions are compromised**. However, RSs must still reject already-issued tokens.

## 16. When is reauthentication required?

After invalidating compromised credentials, the user may need **a new authentication flow** to obtain new tokens.

Safe reauthentication requires:

1. Never use an old refresh token to "restore" a session considered compromised.
2. Never reuse an old browser session if that session itself is untrusted.
3. Handle active OP SSO: if fresh authentication is needed, use OP-supported `prompt=login` or `max_age`/`auth_time` policy, not merely a new nonce.
4. Require step-up/MFA when aligned with risk and policy.
5. Issue a new RP session ID to prevent session fixation.
6. Issue fresh grants/token families with least-privilege scopes and reasonable lifetimes.
7. Block async responses from the old session from overwriting new credentials.
8. Inform the user which sessions/devices were terminated.

**An OIDC nonce binds the ID token to the request; it does not prove the user re-entered a password.** Authentication freshness requires separate conditions.

If the attacker is suspected to still control the browser or device, reauthentication **in that same environment** can re-expose new credentials. Remediate the device, malware/XSS, and session integrity before issuing new tokens.

## 17. Threat model: tokens leaked via URLs, Referer, and logs

Bearer access tokens **must not be placed in URL queries/fragments treated as general credentials**, because URLs leak via:

- Browser history and bookmarks.
- Reverse proxy/access logs.
- Referrer headers to external pages or third-party resources.
- Analytics/session-replay tools.
- Support tickets and screenshots.
- Crash reporting/APM traces.

Flawed design example:

```http
GET /api/orders?access_token=REAL_TOKEN_VALUE HTTP/1.1
Host: api.example.test
```

Proper bearer token transmission:

```http
GET /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
```

**Even Authorization headers must be redacted from logs/traces**. Once a token leaks into logs, deleting the log line is hygiene, **not a substitute for revoking the token** because it may already be copied, shipped to a SIEM, or backed up.

### Log leak remediation steps

- Revoke/restrict read access to the affected log source.
- Reference tokens/grants using safe IDs; never paste tokens into tickets.
- Revoke/block within the right scope.
- Purge/redact copies in logs, queues, analytics, and backups where feasible and permitted by retention.
- Fix logger/proxy/APM configurations to prevent recurrence.
- Audit log access history during the exposure window.
- Never leak the token a second time by emailing it in incident notices.

## 18. XSS, browser extensions, and storage compromise

In an SPA, tokens in `localStorage` or JS-accessible memory can be read by same-origin scripts during XSS. Over-privileged browser extensions can also compromise security.

**Simply calling `localStorage.clear()` and closing the incident is wrong**, because:

- Token copies may have already left the browser.
- Refresh tokens may have been copied.
- Malicious scripts may keep running and steal fresh tokens right after reauth.
- Multiple tabs/service workers/background jobs may retain state.

### Appropriate actions

1. Invalidate suspected affected tokens/grants via AS/RS.
2. Stop app/refresh jobs and invalidate sessions.
3. Patch XSS and review third-party scripts/dependencies/extensions.
4. Check CSP, HTML sanitization, and origin isolation; never treat a single header as a complete fix.
5. Prefer **Backend-for-Frontend (BFF)** with server-side tokens where suitable; browser holds an HttpOnly/Secure session cookie with CSRF controls.
6. Reauthenticate only after reducing the chance malicious scripts keep grabbing credentials.

**BFF is not immune to session cookie theft, CSRF, or server-side token leaks**; it shifts token storage location and attack surface.

## 19. Lost mobile devices and token storage

iOS/Android provide **Keychain/Keystore** and OS-protected secret stores. If a device is lost:

| Condition | Action |
|---|---|
| Device is locked, OS storage protected | Risk may be lower, yet never assume zero. |
| App keeps active session and background sync | Revoke linked grant/family from another trusted device. |
| App holds offline refresh token | Block refresh at AS rather than merely "signing out" on the lost device. |
| OP browser session stays active | Consider revoking/terminating OP session/device per provider capabilities. |
| Token sender-constrained to device key | Evaluate whether key can be used or extracted; revoke bound grant per policy. |
| User signs in on a new phone | Issue fresh grants/tokens; old device must not resume refreshing. |

**An app on another device cannot wipe the lost phone's Keychain/Keystore via a local logout button.** Server-side AS grant/session management and device admin portals are needed if available.

### App lifecycle and background tasks

Apps can be suspended, receive delayed network callbacks, or retry queues. Use generation/session guards so late tokens from pre-logout refreshes are never saved post-logout.

## 20. Service-to-service tokens and suspected exposed client credentials

Not every token leak involves end users.

For example, a `billing-worker` service uses **`client_credentials`** to obtain access tokens for Orders API. The service's secret gets committed into CI logs.

**Do not try to solve this by calling OP logout for a user**, because `client_credentials` grants have no user SSO session.

Containment:

- Disable/rotate the client secret, private key, or mTLS certificate per trust policy.
- Revoke access tokens issued under the affected credential/client grant if needed.
- Review scopes/audiences and enforce least-privilege service permissions.
- Use short-lived credentials, workload identity, and secret managers where supported.
- Audit token issuance/service API calls during the exposure window.
- Roll out new secrets securely to workloads; keep secrets out of env dumps and logs.
- If an AS signing key is compromised, handle separately since blast radius spans multiple clients/RSs.

**Client credentials and user credentials are two separate boundaries.** Global user logout does not revoke an exposed client secret.

## 21. Sender-constrained tokens: mitigate replay, do not waive revocation

A stolen **Bearer access token** can be used by anyone holding the string until blocked. With **sender-constrained tokens**, the RS demands proof the caller possesses a key:

- **DPoP** (RFC 9449): signed DPoP proof JWT bound to HTTP method/URI, time/replay, and the access token.
- **mTLS-bound access tokens** (RFC 8705): token bound to a client certificate.

If an attacker steals the token **without stealing the private key**, replay is curtailed. Yet if the attacker compromises the runtime or key, sender constraints no longer suffice.

| Scenario | Action |
|---|---|
| Only bearer access token leaked | Revoke/block token and limit API scope. |
| DPoP-bound token leaked, key protected | Assess key containment; still revoke per policy/risk. |
| DPoP private key suspected exposed | Revoke bound tokens/grants, rotate key, and reauthenticate. |
| mTLS certificate/private key suspected exposed | Revoke/rotate certificate, invalidate bound credentials. |
| RS skips checking DPoP/mTLS proofs | Treat as a validation bug; token can be abused as Bearer. |

**Having a `cnf` claim in the JWT/introspection is insufficient** if the RS fails to verify the proof/certificate on every request.

## 22. API defenses: issuer, audience, and scope must still be checked

Example suspected exposed access JWT:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "client_id": "orders-web",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900,
  "jti": "token-ref-123"
}
```

This is an illustrative payload only.

- **Payments API** must reject because `aud` is not Payments.
- **Orders approve endpoint** must reject for lacking `orders.approve`.
- **Orders read endpoint** might allow if unblocked and object-authorized.
- If the token is on the denylist, **Orders read must reject despite valid signature and `exp`**.
- For multi-tenant users, read scope does not permit viewing another tenant's orders.

**Least privilege shrinks the blast radius on exposure, yet never replaces revocation.** Checking only JWT signatures while skipping `aud`/`scope`/token type worsens token-leak impact.

## 23. Designing incident states and per-layer outcomes

A logical state table prevents promising "safely protected" when revocation is only partial.

| State | Condition |
|---|---|
| `DETECTED` | Report/detection signal received. |
| `TRIAGED` | Classified token/principal/trust domain and preliminary scope. |
| `CONTAINMENT_REQUESTED` | Local/grant/RS/OP actions initiated. |
| `REFRESH_BLOCKED` | AS confirms grant/family cannot refresh. |
| `ACCESS_BLOCKED` | Required RSs confirm old tokens are rejected or expired. |
| `SESSION_INVALIDATED` | Scoped RP/OP sessions invalidated. |
| `REAUTH_REQUIRED` | Device/user must re-login via secure flow. |
| `EVIDENCE_REVIEWED` | Event correlation audited and leak source fixed. |
| `CLOSED` | Incident security/technical criteria met. |
| `PARTIAL/FAILED` | Incomplete steps remain; must track/retry/escalate. |

States are not strictly linear and **must never collapse into one boolean**. For example, `REFRESH_BLOCKED=true` while `ACCESS_BLOCKED=pending` is a realistic, meaningful security state.

### Resolving compromise differs from closing a ticket

An HTTP 200 from `POST /logout` or `POST /revoke` is a **single-step result**, not proof all APIs stopped accepting tokens. Incident closure criteria must rest on RS behavior, token family state, user session scope, and evidence review.

## 24. Java/Spring Security: basic local logout

In Spring Security 6.x (Servlet stack), local logout can use standard configuration:

```java
@Configuration
@EnableWebSecurity
public class WebLogoutSecurity {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/", "/logged-out", "/health").permitAll()
            .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        http.logout(logout -> logout
            .logoutUrl("/logout")
            .invalidateHttpSession(true)
            .clearAuthentication(true)
            .deleteCookies("JSESSIONID")
            .logoutSuccessUrl("/logged-out"));

        return http.build();
    }
}
```

**This is local logout**, not full token-compromise handling. When the app uses cookies/sessions with CSRF enabled, use **POST /logout with a CSRF token**. Never expose a state-mutating GET /logout just for convenient testing.

With `OAuth2AuthorizedClientService` persisting tokens in a database, invalidating the session **does not automatically delete all authorized-client records**. Clean up by owner/session/grant with scope controls so other devices' sessions are preserved.

### Suspected exposed session cookie

Beyond clearing browser cookies, **invalidate the server-side session ID** in the distributed session store. Test replaying old session cookies across every node, not only the node that handled logout.

## 25. Java: Incident Logout Coordinator (pseudocode)

A "Report suspected token exposure" feature should invoke a **backend incident coordinator** with secure access to the AS/session registry. Never allow clients to send arbitrary user IDs or grant IDs to revoke someone else.

```java
// Pseudocode: interfaces, services, and exceptions are system-defined.
record CredentialExposureReport(
    String reporterSessionRef,
    String reason,
    String targetDeviceRef
) {}

record ContainmentResult(
    boolean localSessionInvalidated,
    boolean refreshGrantBlocked,
    boolean accessTokenEnforcementConfirmed,
    boolean providerSessionTerminated,
    String incidentReference
) {}

ContainmentResult reportAndContain(
        VerifiedPrincipal actor,
        CredentialExposureReport report) {

    // 1) Actor authenticated or verified via secure recovery channel.
    requireAuthorizedReporter(actor, report);
    requireStepUpForHighRiskActions(actor);

    Incident incident = incidentStore.create(
        actor.issuer(), actor.subject(), actor.tenant(),
        report.reason());

    // 2) Target/grant IDs resolved by backend via ownership,
    // never trusting browser-supplied strings.
    CompromiseScope scope =
        ownedGrantResolver.resolve(actor, report.targetDeviceRef());

    // 3) Block refreshes before client can reuse.
    grantService.markCompromisedAtomically(scope.grantIds());
    refreshFamilyService.revokeFamilies(scope.familyIds());

    // 4) Block access tokens at RS by jti/grant status.
    revocationPublisher.publish(scope.accessTokenRefs());

    // 5) Invalidate exact session(s) per requested scope.
    sessionRegistry.invalidate(scope.rpSessionIds());

    // 6) OP SSO logout: depends on incident, OP capabilities, and policy.
    boolean opRequested = scope.shouldTerminateOpSessions();
    if (opRequested) {
        opSessionService.requestTermination(scope.opSessionRefs());
    }

    // 7) Do not report access enforcement confirmed without evidence.
    boolean rsConfirmed =
        enforcementMonitor.hasConfirmed(scope.accessTokenRefs());

    auditWithoutCredentials(incident, scope, rsConfirmed);

    return new ContainmentResult(
        true, true, rsConfirmed, opRequested && 
            opSessionService.isConfirmed(scope.opSessionRefs()),
        incident.safeReference());
}
```

**Pseudocode**, not a built-in Spring Security/Spring Authorization Server API. Real systems must handle transaction boundaries, idempotency, outboxes/retries, partial failures, authorization to revoke, atomic status, distributed caches, and data retention.

### Invariant rules

- An actor must never be able to revoke another user's grants via `targetDeviceRef`.
- Scope all lookups by issuer + subject + tenant + client for the verified owner.
- Refresh/grant revocation must be **atomic**, preventing new tokens from being issued after flagging compromised.
- Never write plaintext tokens to incident DBs, message queues, or audits.
- If denylist publication fails, stay in **`PARTIAL`** state and alert.
- Only establish new authenticated sessions after recovery flows; never reuse suspected exposed tokens.

## 26. Spring Resource Server: blocking revoked JWTs

The RS validates JWTs against trusted issuer/JWKS, and can then add a revocation-status check.

Java example using an application-defined `TokenRevocationRegistry`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtRevocationSecurity {

    @Bean
    JwtDecoder jwtDecoder(TokenRevocationRegistry registry) {
        String issuer = "https://id.example.test";
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> revokedJti = jwt -> {
            String jti = jwt.getId();
            String actualIssuer = jwt.getIssuer() == null
                ? "" : jwt.getIssuer().toString();

            // In this system, every revocable access JWT must have a jti.
            if (jti == null || jti.isBlank()) {
                return invalid("Missing jti");
            }

            // Registry keyed by issuer+jti; production needs TTL until exp,
            // fault tolerance, fail-closed rules, and stale-cache defense.
            if (registry.isRevoked(actualIssuer, jti)) {
                return invalid("Revoked access token");
            }

            return OAuth2TokenValidatorResult.success();
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                revokedJti));

        return decoder;
    }

    private static OAuth2TokenValidatorResult invalid(String reason) {
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", reason, null));
    }
}

// Application-defined interface:
interface TokenRevocationRegistry {
    boolean isRevoked(String trustedIssuer, String jti);
}
```

**This is an additional layer, not a complete production solution.** You still need to check:

- JWT token type/profile, allowed algorithms, `aud` = this API, scopes/authorities.
- Registry fail-closed behavior suited to sensitive API requirements when unreachable.
- Denylist TTL **no shorter than token expiry** plus reasonable clock skew.
- Propagation across nodes/regions and gateway cache effects.
- Preventing the same `jti` from issuer A from affecting issuer B.
- If tokens lack `jti` or whole-grant revocation is needed, design **grant/session status** or data-backed cutoffs rather than silently skipping revocation checks.
- No raw JWTs in logs/exceptions.

### Why not check only `jti`?

One grant can mint many access tokens before compromise is suspected. Revoking one `jti` does not block other tokens from that grant if the attacker holds copies. For refresh family compromises, **grant-wide revocation** and matching RS enforcement are required.

## 27. Spring Security: OIDC logout does not replace token revocation

When the AS is also the OP, Spring Security offers `OidcClientInitiatedLogoutSuccessHandler` for **RP-Initiated Logout**.

```java
@Bean
SecurityFilterChain oidcLogoutChain(
        HttpSecurity http,
        ClientRegistrationRepository registrations)
        throws Exception {

    OidcClientInitiatedLogoutSuccessHandler opLogout =
        new OidcClientInitiatedLogoutSuccessHandler(registrations);
    opLogout.setPostLogoutRedirectUri("{baseUrl}/logged-out");

    http.authorizeHttpRequests(auth -> auth
        .requestMatchers("/", "/logged-out").permitAll()
        .anyRequest().authenticated());

    http.oauth2Login(Customizer.withDefaults());

    http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .logoutSuccessHandler(opLogout));

    return http.build();
}
```

**Do not add this code and declare a token compromise resolved.** The handler mainly requests OP logout via `end_session_endpoint` when supported. Revoking refresh/access tokens, invalidating other sessions, revoking grants, and auditing live in independent mechanisms.

During an exposure incident, if revoking tokens from the backend, capture credentials/secure handles **before deleting the token store**, and handle timeouts and partial failures. Never store raw refresh tokens in unprotected queues/logs for retries.

## 28. Race condition: refresh started before logout

A realistic scenario:

```text
T0: Background worker sends R1 to AS to refresh.
T1: User clicks "Token may be exposed"; client deletes local R1.
T2: AS returns access token A2 + refresh token R2.
T3: Worker writes A2/R2 into store and flips session back on.    // WRONG
```

**Block on both sides:**

**Client**

- Increment session generation immediately when logout starts.
- Cancel HTTP jobs if possible.
- When the response arrives, compare against current generation; if mismatched, **do not store**.
- Never auto-relogin via OP SSO while the user is in security recovery.
- If the response carries newly minted tokens from a race, revoke them additionally per policy.

**AS**

- Use atomic grant/family state to block refreshes once marked compromised.
- Refresh rotation and family revocation must have concurrency control.
- If refresh succeeded just before revocation committed, newly issued tokens fall under the revocation/grant status to enforce.
- Audit issuance events during race windows without printing raw tokens.

### Do not promise atomicity across three systems

Client logout, AS revocation, and RS denylisting **are not a single database transaction**. Intermediate states, outboxes/retries, reconciliation, and propagation latency tracking are required.

## 29. When must passwords, MFA, and devices be handled?

**Not every leaked access token demands a password reset**, because an access token may leak into logs while the user's password/MFA remain safe. Yet when signs indicate **account takeover**:

- Attacker altered email/recovery methods.
- Anomalous OP/SSO sessions or credential phishing occurred.
- Device has malware/keyloggers.
- MFA factors/recovery codes were copied.
- Sustained unauthorized business actions took place.

Coordinate measures per policy:

1. Revoke affected sessions/grants/tokens.
2. Require credential recovery and step-up over a **trusted independent channel**.
3. Reset/re-enroll MFA or recovery methods if evidence suggests exposure.
4. Audit devices, recovery email/phone, and third-party integrations.
5. Temporarily apply high-risk locks per policy; never let an attacker holding a live session approve unlocking.
6. Verify the compromise source is fixed before issuing fresh tokens.

**Never send "enter password/MFA at this link" from an unverified email.** Incident notices must steer users to official domains/apps and designed recovery flows.

## 30. Auditing and forensics without leaking tokens a second time

Credential leak incidents often start from **logs holding credentials**. Incident audits must therefore never store more raw tokens.

| Event | Data to store |
|---|---|
| `TOKEN_EXPOSURE_REPORTED` | Incident ID, source category, issuer/client/tenant reference, timestamp. |
| `CREDENTIAL_KIND_IDENTIFIED` | ACCESS/REFRESH/SESSION/CLIENT_KEY, no raw credentials. |
| `GRANT_MARKED_COMPROMISED` | Grant/family reference, policy version, atomic update outcome. |
| `REFRESH_REVOKED` | Family/grant reference, AS outcome. |
| `ACCESS_DENYLIST_PUBLISHED` | `jti` digest/reference, audience, propagation status. |
| `RS_ENFORCEMENT_CONFIRMED` | RS ID, check timestamp, outcome, safe test-token reference. |
| `LOCAL_SESSION_INVALIDATED` | Session reference/HMAC, device reference. |
| `OP_SESSION_TERMINATION_REQUESTED` | Issuer, subject/sid reference, provider status. |
| `REAUTH_REQUIRED` | Subject/tenant, reason class, deadline if policy defines one. |
| `INCIDENT_CLOSED` | Evidence summary, residual risk, approved remediation. |

**Never log** Authorization headers, raw access/refresh/ID tokens, session cookies, client secrets, DPoP private keys, or full URLs containing tokens. Need to correlate tokens without exposing values? Use internal references/keyed HMACs with retention/access controls rather than weak hashes easily reversed for low-entropy secrets.

### Evidence to collect

- Issuance `iat` and expiration `exp`.
- Issuer, token/client/grant references, scope, and audience from trusted sources.
- Credential and issuer/session states at each milestone.
- Set of API resources accessed during the exposure window.
- Access logs from suspected sources, sanitized and privacy-compliant.
- Cache/denylist status across RS nodes.
- Containment timestamp and the timestamp RS enforcement actually took effect.

Never claim "no data was exfiltrated" merely because logs show nothing: sampling, missing traces, or unlogged access paths can make that conclusion overconfident.

## 31. Communicating with users: be accurate about scope

A helpful message when a user reports suspected exposure:

> "We have ended the login session on the selected device and requested revocation of the associated access permissions. Some previously issued tokens may still be subject to revocation processing windows; we are verifying enforcement across services. Please sign in again via the official app."

Wording must **reflect actual state**; never display this if the system hasn't sent a revocation request.

### Three UX states to separate

| State | Appropriate display |
|---|---|
| Local logout completed, revoke pending | "Logged out of the application; access revocation is being processed." |
| AS confirmed revoke, RS propagation unverified | "Token revocation requested; some APIs are updating state." |
| Containment verified per target | "Sessions/permissions within incident scope have been blocked; sign in again." |

Avoid stating:

- "All tokens across the Internet have been deleted."
- "All devices are safe" when only one browser was handled.
- "No data was accessed" without sufficient audit backing.
- "Changing your password is enough" while refresh tokens, AS client credentials, or session cookies stay valid.

## 32. Quick operational decision table

| Indicator | Urgent containment | Post-handling verification |
|---|---|---|
| Access JWT leaked, `jti` known | Denylist/`jti` or grant status; clean storage/logs. | RS rejects old token before `exp` per SLO. |
| Opaque access token leaked | AS revoke, introspection cache policy. | `active=false` or actual RS 401. |
| Refresh token leaked | Revoke family/grant, lock refresh reuse. | Token endpoint issues no new access tokens from old family. |
| Session cookie leaked | Invalidate server session, cookie cleanup, session rotation. | Old cookie rejected across all nodes. |
| OP SSO hijacked | OP session termination, SLO per support. | Old OP session cannot spawn invalid new logins. |
| Client secret leaked | Rotate/revoke secret, evaluate grants/tokens. | Old credential rejected by AS. |
| DPoP/mTLS key leaked | Rotate key/cert, revoke bound grants/tokens. | Old proof/cert no longer accepted. |
| AS signing key suspected exposed | Coordinated key incident response. | RS trusts right key set/new issuer policy; forged tokens rejected. |
| Unknown credential type | Temporarily constrain sessions/grants across suspected scope, investigate. | Never close incident on guesswork. |

## 33. Test matrix for "Logout on suspected token exposure"

Assume AS `https://id.example.test` issues JWT/opaque tokens, Orders API requires `aud=orders-api`, primary scopes are `orders.read` and `orders.approve`. BFF manages sessions, AS supports refresh rotation/revocation, and RS has a denylist or introspection per profile.

| ID | Scenario | Required result |
|---|---|---|
| S01 | Access JWT copied, user performs local logout. | RP session invalidated; test does **not** assume old JWT auto-revoked. |
| S02 | Access JWT jti added to denylist. | RS rejects token even before `exp`. |
| S03 | Denylist out of sync with one RS node. | Test detects revocation propagation gap. |
| S04 | Denylist record expires before JWT `exp`. | Security test fails; wrong TTL. |
| S05 | JWT has right issuer yet `aud=payments-api`. | Orders RS rejects. |
| S06 | JWT right aud yet missing action scope. | RS rejects 403 per policy. |
| S07 | JWT sufficient scope yet order belongs to another tenant. | RS rejects object-level access. |
| S08 | Token valid signature yet wrong type/profile. | RS rejects token confusion. |
| S09 | Opaque token revoked by AS. | Introspection switches to `active=false` per policy. |
| S10 | RS caches `active=true` post-revoke. | Test measures revocation latency, never claims instant. |
| S11 | AS outage when RS must check state. | Fails closed or uses valid cache per policy, never default-allows. |
| S12 | Refresh token leaked, AS revokes single token while family stays active against policy. | Security test fails. |
| S13 | Rotated refresh token R1 reused. | AS detects per policy, revokes appropriate family. |
| S14 | Two legitimate refresh requests race. | Safe concurrency handling; never equate every race with attackers yet contain per policy. |
| S15 | Refresh response arrives after logout. | Client generation guard skips saving new token. |
| S16 | AS marks grant compromised concurrently with refresh. | Atomic state blocks new issuance per contract. |
| S17 | Token issued right before revoke commit. | Grant-wide RS policy blocks within scope. |
| S18 | Revoke endpoint returns HTTP 200 for unknown token. | Client never uses response to infer token existence. |
| S19 | Revoke endpoint returns 401 invalid_client. | Never reports revocation success. |
| S20 | Wrong client token issuer/endpoint. | Never sends tokens to untrusted endpoints. |
| S21 | RP session cookie leaked, local logout only deletes browser cookie. | Test reveals server session still active. |
| S22 | Session invalidated on node A while node B still accepts. | Test reveals distributed session invalidation failure. |
| S23 | Multi-tab browser, tab A logs out, tab B keeps requesting. | Old session blocked, UI updates. |
| S24 | SPA deletes localStorage when access JWT leaked. | Never considers revocation complete automatically. |
| S25 | Browser still has XSS after reauth. | Test reveals new tokens can be stolen; fix XSS before recovery. |
| S26 | Token appears in proxy access log. | Incident event + redaction + revocation + log access review. |
| S27 | Raw token appears in incident audit. | Security/redaction test fails. |
| S28 | User reports lost phone unable to remote-logout app. | AS server-side revokes device grant/family. |
| S29 | Lost phone, OP browser SSO stays active. | Handle provider session policy and accurate scope UX. |
| S30 | Local logout yet OP SSO auto-relogins. | Test separates new RP session from old session. |
| S31 | OP logout requested without official endpoint. | Local fallback; never guess logout URL. |
| S32 | OP logout succeeds yet refresh grant stays active. | Never report all credentials revoked. |
| S33 | OIDC Back-Channel Logout Token invalid signature/audience. | RP rejects without invalidating sessions. |
| S34 | Back-Channel `sid` belongs to another issuer. | Never deletes sessions cross-issuer. |
| S35 | User requests global logout lacking step-up when policy demands. | Rejects/executes safe recovery flow. |
| S36 | Tenant A user sends `targetDeviceRef` belonging to tenant B. | Backend never revokes another user. |
| S37 | Service client secret leaked; user logs out locally. | Incident stays open; rotate client secret. |
| S38 | Old client secret post-rotation. | AS rejects old credential. |
| S39 | DPoP-bound token leaked without proof. | RS rejects token if proof mandatory. |
| S40 | DPoP key leaked alongside token. | Revoke bound tokens/grants and rotate key. |
| S41 | mTLS-bound token uses different certificate. | RS rejects. |
| S42 | RS checks only `cnf` without checking proof. | Security test detects flaw. |
| S43 | AS signing key suspected compromised. | Key incident plan, not just revoking one user grant. |
| S44 | Leaked token has only `orders.read` yet attacker calls approve. | RS blocks; scope limits blast radius. |
| S45 | User reauths with old session ID. | Session fixation test fails; rotation required. |
| S46 | Reauth on a device still infected with malware. | Security plan flags ongoing exposure risk. |
| S47 | Logout request uses GET in cookie-based app without CSRF. | Security test fails. |
| S48 | Old browser refresh callback overwrites new token post-reauth. | Generation isolation blocks stale writes. |
| S49 | AS revoke succeeds while RS in another region still accepts token. | Propagation test and alert. |
| S50 | Cache key keyed only by token, shared across two issuers. | Test catches cross-issuer contamination. |
| S51 | Expired token presented to RS by actor. | RS rejects per `exp`. |
| S52 | Incident status is boolean "done" while access enforcement unverified. | Test demands PARTIAL/pending state. |
| S53 | User gets "all devices logged out" when only one session invalidated. | UX/security test flags wrong scope. |
| S54 | Third-party consent stays active after OP logout. | Never assume grant was revoked. |
| S55 | Third party downloaded data prior to revoke. | Never claim data deleted automatically. |
| S56 | Helpdesk asks user to paste raw token in chat. | Process flagged insecure. |
| S57 | During investigation, security agent calls unknown endpoint to "check token". | Never transmit credentials to untrusted sources. |
| S58 | Incomplete audit logs, no misuse observed. | Report states uncertainty rather than claiming 0 exposure. |
| S59 | Global logout requested from a session suspected hijacked. | Requires authority/step-up via trusted channel; prevent arbitrary DoS against others. |
| S60 | AS revocation times out while RP logged out locally. | Local cleanup preserved; incident PARTIAL and safe retry. |

### Test layers to separate

- **Unit tests:** token classification, grant ownership, session generation, idempotency, denylist TTL, PARTIAL states, and scope matching.
- **OAuth/AS integration tests:** RFC 7009, refresh family rotation/reuse, atomic grant compromise, and issuer/client binding.
- **RS integration tests:** JWT signature/issuer/aud/scope, denylists, opaque introspection, cache TTLs, and object authorization.
- **OIDC tests:** OP session logout, RP-Initiated Logout, SLO, reauthentication freshness, and Logout Token validation.
- **Browser/mobile tests:** session cookie invalidation, CSRF, multi-tab, background refresh, OS secure storage, and lost-device flows.
- **Resilience/security tests:** AS/RS outages, cache propagation, slow revocations, XSS, log/URL token leakage, DPoP/mTLS proofs.
- **Forensics/UX tests:** metadata-only incident logs, accurate exposure wording, and evidence of RS enforcement.

**A mock unit test asserting "POST /logout returns 200" does not prove an exposed token was blocked.** End-to-end testing must confirm the token endpoint stops refreshing and RSs actually reject old tokens within the revocation latency SLO.

## 34. Applied scenarios

### Scenario A — Token appears in logs, yet no one seen using it

An access JWT with 10 minutes remaining sits in centralized logs readable by 100 people. Operations sees no abnormal API calls.

**Question:** Should we just delete the log line and close the incident?

> **No.** Signs show the token crossed its intended boundary. Containment per policy (denylist/AS revoke), log access review, copy cleanup, and RS rejection verification are required. Observing no misuse **does not prove it wasn't copied**.

### Scenario B — Refresh token reuse after rotation

AS issues R2 replacing R1. Later R1 is reused from another request.

**Question:** Is revoking R1 alone enough?

> **Uncertain.** Who holds the legitimate token cannot be decided from the reuse event alone; ASs typically apply family-level compromise policies, revoking R2/family and forcing reauthentication. Meanwhile investigate legitimate client races/retries to fix the client.

### Scenario C — User clicks global logout, yet JWT still runs

AS revoked the refresh family and OP logged out SSO, yet Orders API still accepts a self-contained JWT with 6 minutes until `exp`.

**Question:** Is this a contradiction?

> No. OP sessions, refresh grants, and access JWTs are independent layers. If global logout must stop API tokens early, RSs need denylists/grant status or appropriate TTLs/contracts. Clearly report the **revocation latency window**.

### Scenario D — Device lost, user is on another machine

The user cannot touch the lost phone to wipe Keychain/Keystore. They open their account on a safe laptop.

**Question:** Does the logout button on the laptop block the lost phone?

> Only if backend/AS support **revoking that device's grant/refresh family or global sessions**. Clearing the laptop's session cannot remotely erase the phone's storage. Server-side device and token-issuance management are required.

### Scenario E — Service client secret leaked

A scheduled worker uses `client_credentials`, and its secret is committed to a public repository.

**Question:** Must every user change their password?

> Not by default. Prioritize rotating/revoking the **client credential**, revoking linked tokens/grants, auditing workload permissions, and closing the leak vector. Expand to user reauthentication only if evidence shows user identities/sessions were impacted.

### Scenario F — Unpatched XSS, user re-logs in

The user is prompted to log back in right away while XSS still runs inside the SPA.

**Question:** Is issuing a new refresh token safe?

> It risks **immediate re-theft**. Close the leak vector (XSS/dependencies/extensions), invalidate old tokens, and ensure reauthentication occurs in a trustworthy environment before minting new credentials.

### Scenario G — RS checks DPoP insufficiently

Access token contains `cnf.jkt` and AS states it is sender-constrained. RS only checks `active=true`, skipping HTTP request DPoP proof checks.

**Question:** Can someone holding a token copy use it?

> At risk. A key-binding claim alone is insufficient; the RS must validate the DPoP proof for exact key/method/URI/timestamp/replay on every request. When token/key compromise is suspected, containment per policy is still needed.

### Scenario H — User reports the wrong device

A tenant A user sends a "revoke device" request with an ID belonging to tenant B.

**Question:** Can the backend trust this ID?

> **No.** Backend must verify ownership from verified issuer/subject/tenant/session/grant. Logout security features must never introduce a **cross-user revocation DoS** vulnerability.

### Self-assessment questions

1. Why can local logout not immediately block a copied Bearer token?
2. Which signals suffice to treat a token as **suspected exposed** even before misuse is observed?
3. How must access tokens, refresh tokens, session cookies, OP sessions, and client secrets be distinguished?
4. Why does a refresh token compromise usually require handling the whole family/grant?
5. What does RFC 7009 HTTP 200 say—and not say—about RS enforcement?
6. For self-contained access JWTs, what options enable revocation before `exp`?
7. With opaque tokens, how do introspection caches impact token blocking?
8. How do grant revocation and OIDC RP-Initiated Logout relate?
9. Why should a bare `sub` never be used to log out all devices?
10. What risk does a refresh response arriving after logout pose? How do generation guards solve it?
11. Why should users not re-login on a browser with unpatched XSS?
12. When are password/MFA resets needed vs. token revocation alone?
13. Under what conditions do DPoP/mTLS reduce replay?
14. Which references belong in incident logs, and why must raw tokens be excluded?
15. Which tests prove the RS actually blocked tokens rather than just the AS returning revoke success?
16. When can "all devices protected" be accurately reported?

## 35. Takeaways

- **Logout on suspected token exposure is a multi-layer containment process**, not merely clearing localStorage or cookies.
- **Deleting local sessions does not erase copies of Bearer access tokens** outside the device.
- **Refresh tokens/grants take priority** when suspected exposed; rotation/reuse detection may require revoking the whole family and forcing reauthentication.
- **RFC 7009 revocation and OIDC RP/OP logout address different objects**. Ending SSO does not automatically revoke all access/refresh tokens.
- **Self-contained JWTs need denylists/grant state or tight TTLs** to be blocked before `exp`; **opaque tokens** can use introspection, though caches add delay.
- **Resource servers are the true enforcement point**: `iss`, token type, `aud`, `scope`, `exp`, tenant/owner, and revocation enforcement.
- **Incident scope must be keyed by issuer + subject + client + grant + tenant + device/session**, avoiding both over-broad revocation and overly narrow containment.
- **OP SSO sessions, RP sessions, and other devices are independent**; global logout requires multi-system coordination.
- **Sender-constrained tokens curb replay only if keys are protected and RS verifies proofs**.
- **Fix the leak source before issuing new tokens**, especially XSS, logs, malware, client secrets, and signing key compromises.
- **Use `PARTIAL` states and measure revocation latency**; HTTP 200 from logout/revoke is insufficient proof of blocking.
- **Audits and user notices must protect credentials and accurately reflect handling progress**, never stating conclusions unsupported by evidence.

### Reference standards

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): requests and responses for revoking access/refresh tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): token state, `active`, and cache latency.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token theft, refresh-token rotation/sender constraints, and security hardening.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS, RS, client, grants, token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token exposure/replay, API errors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT claims, access token validation, audience, and type.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT alg/key confusion and validation hardening.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof replay protection.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound access tokens.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html), and [Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html): session logout in OIDC.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, authentication session, nonce/reauthentication.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html) and [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): token/session hardening.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html), [OIDC Logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html), and [JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): session invalidation, OP logout, and JWT validation.
