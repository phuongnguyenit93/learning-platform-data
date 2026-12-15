# Single-Device vs. All-Device Logout

## 1. Opening scenario: log out of the laptop or cut off the entire account?

An employee logs into the `orders-web` application across three devices:

- **Company laptop** — actively working, holding its own app session and refresh token.
- **Phone** — using the native app, with an active session.
- **Public workstation** — logged in earlier to handle an urgent task.

The user clicks **"Log out of this device"** on the public workstation. They expect that machine to lose access to orders, while **the laptop and phone keep working**.

Later, the employee notices signs of account compromise. They choose **"Log out of all devices"** on the account security page. Now the expectation is different: all application sessions within that scope must be terminated, associated refresh tokens must no longer obtain new access tokens, and already-issued access tokens must be invalidated per security policy.

Four design errors are easy to make:

1. Deleting only the cookie in the currently open browser without **revoking the refresh token at the authorization server**.
2. Accidentally revoking a single refresh token and assuming **all devices were disconnected**.
3. Revoking the entire account when the user only wanted to log out **one session**, disrupting other devices.
4. Immediately reporting "logged out of all devices" while **old JWT access tokens are still accepted by resource servers** until expiry.

Therefore, a system with secure logout must answer precisely: **which entities are severed, who has authority to sever them, which states are updated, and how long before each service stops accepting access?**

> **Principle:** "Logout" is an action with **scope and multiple state layers**. Clearing local sessions, ending SSO sessions at the OpenID Provider, revoking OAuth grants/refresh-token families, and invalidating access tokens at APIs are related yet **distinct** operations. "One device" requires per-session identification; "all devices" requires a well-defined set of sessions/grants and organizational boundaries.

The lesson **"Single-Device vs. All-Device Logout"** belongs to the **Logout** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It uses the trust model and security token lifecycle to connect OAuth 2.0/OpenID Connect with JWT/opaque access tokens, refresh token rotation, scopes, audiences, storage, revocation, and protection against token theft/replay.

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish **local logout**, **single-device logout**, **single-app global logout**, **OP SSO logout**, and **cross-application/global account termination**.
2. Explain the differences between an **RP session**, **OP session**, **OAuth authorization grant**, **refresh-token family**, and **access token**.
3. Determine how to map a "Log out of this device" button to the **exact session/grant/family**, without confusing physical hardware with browser sessions.
4. Design "Log out of all devices" within a predefined scope, grounded on a verified subject and caller permissions.
5. Coordinate **RFC 7009 Token Revocation**, OIDC RP-Initiated Logout, and Front-Channel/Back-Channel Logout when supported.
6. Explain why revoking a refresh token **does not automatically invalidate already-issued JWT access tokens at every resource server**.
7. Design refresh-vs-logout race handling, multi-tab/pod coordination, session generations, and durable revocation events.
8. Handle network loss, temporary AS unavailability, and delayed remote logout propagation.
9. Design transparent UX for device management pages, account locks, step-up authentication, CSRF, session fixation defense, and token theft response.
10. Write comprehensive tests for single-device/global logout, mixed OIDC/OAuth sessions, multi-issuer/tenant setups, shared devices, and auditing.

## 3. Terminology: what exactly is being "logged out"?

| Object | Where it is managed | Function | Cleared when browser deletes cookies? |
| --- | --- | --- | --- |
| **Application session** | Relying Party (RP)/application | Binds browser/app client to authenticated user | Only client-side cookie; server-side session needs invalidation |
| **OP/SSO session** | OpenID Provider (OP) | Tracks user login at the IdP | **Not necessarily** |
| **OAuth authorization grant** | Authorization Server (AS) | Permission granted to client to obtain/use tokens | **Not necessarily** |
| **Refresh token (RT)** | AS + client storage | Obtains new access tokens, optionally rotating | **Not necessarily** |
| **Refresh-token family** | AS by design | Chain of successor RTs linked to the same grant/session | **Not necessarily** |
| **Access token (AT)** | Issued by AS, validated by resource server (RS) | Accesses protected APIs | **Not necessarily** |
| **OIDC ID token** | Issued by OP to RP | Assertion about authentication | Not an API credential; expires at `exp` |
| **Device/session registry entry** | App/AS/account security service | Enables listing/revoking sessions or connections | Must be updated from an authoritative source |

### 3.1. Example of one person having layered sessions

```text
Identity: (issuer=https://login.example.com, sub=user-123)

OP SSO session: OP-S1
  |
  +-- RP orders-web
  |     +-- Browser laptop: RP-S1 -> OAuth grant G1 -> RT family F1
  |     +-- Browser desktop: RP-S2 -> OAuth grant G2 -> RT family F2
  |
  +-- RP reporting-web
  |     +-- Browser laptop: RP-S3 -> OAuth grant G3 -> RT family F3
  |
  +-- Native mobile app
        +-- App session N-S1 -> OAuth grant G4 -> RT family F4
```

Clicking "Log out desktop from orders-web" might only touch **RP-S2/G2/F2**. Clicking "Log out all orders-web sessions" might touch **RP-S1/RP-S2/G1/G2/F1/F2** without automatically breaking Reporting or Native. "Log out all apps at the OP" is a different scope requiring additional protocols, coordination, and coverage limits.

**The diagram is an illustrative model**: not every app creates a separate OAuth grant per session or always receives a refresh token. Your design must reflect the reality of your AS/RP.

### 3.2. User identity is not an email address

With multiple issuers, **`sub=user-123` at Issuer A is not by default the same person as `sub=user-123` at Issuer B**. Identity mapping should use the **`(iss, sub)`** pair or a securely linked internal user ID.

Never run:

```text
DELETE sessions WHERE email = request.email
```

with a client-supplied email. That can cause unauthorized global logouts or affect the wrong person, especially if emails change or multiple IdPs exist.

## 4. Single device vs. all devices: defining the exact scope

| User action | Specific scope to describe | Things that do not happen automatically |
| --- | --- | --- |
| **Log out in current tab** | Local/tab session depending on how the app manages it | Not guaranteed to cut other browser tabs or AS grants |
| **Log out this device** | Authenticated session/client installation or device session | Does not automatically log out other devices |
| **Log out a device remotely** | Session/grant/family of the selected device in the registry | Does not automatically wipe tokens sitting on an offline device |
| **Log out all devices for this app** | All sessions/grants belonging to that RP/app and user | Does not automatically log out other apps or OP SSO |
| **Log out account at login provider** | OP SSO session(s) per OP contract | Does not guarantee all RPs receive notices or ATs are revoked |
| **Revoke third-party app connection** | OAuth grant(s) for that client integration | Does not always wipe app cookies or locally copied data |
| **Log out everywhere after incident** | Sessions/grants/token families within defined issuer/tenant/account scope | Does not cross to other ASs/IdPs without federation contracts |

**Users must know what "all" encompasses.** UI labels should specifically state "Log out all devices from Order Management" or "Log out of all apps using your company account" if the system actually enforces that scope.

### 4.1. "Device" is a logical concept, not an absolute hardware ID

A single laptop can hold:

- Two browsers with separate cookies.
- A normal browser profile and an incognito profile.
- A native desktop app.
- Multiple OS user accounts.
- Login sessions across different RPs/OPs.

Systems generally track **session IDs, installation IDs, OAuth grant IDs, or token family IDs**; a device label like "An's MacBook" cannot serve as exact proof that only one session exists on that physical machine.

**Device fingerprints** based on IP/User-Agent are not trustworthy identities: they change, can be spoofed, and introduce user-tracking risks. Use **server-issued opaque session identifiers**, treat device metadata as UX signals, and enforce crisp revocation boundaries.

### 4.2. One refresh-token family per session: a helpful option

If the AS creates **one family per session/device**, revoking a single session stays clean:

```text
Session A -> Family A: RT-A0 -> RT-A1 -> RT-A2
Session B -> Family B: RT-B0 -> RT-B1
Session C -> Family C: RT-C0

Revoke Session B:
  Family B = REVOKED
  Families A, C remain ACTIVE (unless broader global/security policy applies)
```

If every session shares a single refresh token family, supporting "log out one device only" without disrupting the rest is hard. Your registration/grant model must make this choice upfront.

## 5. Diagram: single-device logout

```mermaid
sequenceDiagram
    actor U as User on Laptop A
    participant RP as Orders Web/BFF
    participant AS as Authorization Server
    participant RS as Orders API
    participant P as Phone B Session

    U->>RP: POST /logout-this-session (session cookie + CSRF)
    RP->>RP: Verify session; mark Session A REVOKING
    RP->>AS: POST /revoke RT-family A, auth as client
    AS->>AS: Revoke family/grant A, prevent future refresh
    AS-->>RP: HTTP 200 per RFC 7009
    RP->>RP: Invalidate Session A, clear AT/RT cache, expire cookie
    RP-->>U: Logged out on this session
    P->>RS: API request with Session B token
    RS-->>P: Remains valid since B scope was not revoked
    Note over RP,AS: Issued AT A may remain valid until exp if RS does not check revocation
```

**Logging out the current device** must not delete another user's sessions just because they share `sub` (or another session of the same user). The AS must bind revocation requests to tokens owned by the right client/grant, never allowing a client to supply an arbitrary `family_id`.

### 5.1. "Log out one tab" does not always equal "one device"

If tabs share the **same-origin cookie/session**, server-side invalidation logs out **every tab using that session**. That matches "log out current session"; never promise "this tab only" unless the architecture genuinely isolates tab state.

### 5.2. When the machine is stolen

Users cannot remotely run JavaScript to delete cookies/RTs on a lost machine. **Remote logout must sever permissions at the backend/AS/RS**, rather than expecting the lost device to be online and obey a "please delete tokens" push.

An offline device may retain the **bytes of RT/AT** on disk, yet the AS/RS must reject them per the revocation/status contract once it reconnects.

## 6. Diagram: all-device logout within one application

```mermaid
sequenceDiagram
    actor U as User
    participant PORTAL as Account Security Page
    participant STORE as Session/Grant Registry
    participant AS as Authorization Server
    participant RP as Orders Web Instances
    participant RS as Orders API

    U->>PORTAL: POST /sessions/revoke-all (authenticated + step-up)
    PORTAL->>PORTAL: Verify subject, tenant, CSRF, permissions
    PORTAL->>STORE: Find all sessions/grants of subject for Orders
    STORE-->>PORTAL: Session IDs + grant/family IDs
    PORTAL->>STORE: Mark sessions REVOKED, advance logout epoch
    PORTAL->>AS: Revoke corresponding grants/families (authorized admin API)
    AS->>AS: Block refresh; persist revocation state
    AS-->>PORTAL: Outcomes/acknowledgments by grant
    PORTAL->>RP: Durable invalidation events for session caches
    PORTAL->>RS: AT invalidation via introspection/denylist/policy as designed
    PORTAL-->>U: Report scope, completion/pending by system
```

This is an **illustrative architecture**, not a standard RFC specifying a universal `/sessions/revoke-all` HTTP endpoint. Administrative endpoints must be protected and permission-bound. RFC 7009 revokes a client-presented token, whereas **"revoke all user sessions" normally needs a dedicated AS/admin session management API** or privileged server-side logic.

### 6.1. Never revoke by client-supplied `email`

Wrong:

```http
POST /revoke-all HTTP/1.1
Content-Type: application/json

{"email":"other-person@example.com"}
```

and the backend deletes all sessions for that email.

Right:

1. Authenticate the user via a valid session/identity token at a **trusted authorization layer**.
2. Resolve the internal user from verified `(iss, sub)`.
3. Verify user/admin permissions, tenant, and permitted scope.
4. For sensitive remote/global actions, require **re-auth/step-up** per risk policy.
5. Fetch sessions/grants from the backend registry, never from an arbitrary client-supplied list.
6. Persist revocation state durably and propagate to AS/RS.

### 6.2. "All devices" of one app ≠ all apps in SSO

Logging out all Orders sessions does not necessarily log out Reporting or internal Chat. Even with the same OP, revoking Orders authorization grants **does not mean** OP SSO cookies or other RPs' grants were invalidated.

Enterprise-wide sign-out requires **SSO logout scope, token revocation, and cross-RP fan-out**, agreed upon and supported by each component.

## 7. Five state layers to distinguish

A logout workflow can affect these states:

```text
A. Local presentation state
   - UI, in-memory AT, storage, tab state

B. Application/RP session state
   - session cookie handle, session store, CSRF state

C. OP/SSO session state
   - IdP login session, OP sid, SSO cookie

D. OAuth grant/token state at AS
   - RT family, grant status, consent, client authorization

E. Resource server acceptance state
   - AT (JWT/opaque), introspection cache, denylist/version, policy
```

### 7.1. Effectiveness table

| Action | A | B | C | D | E |
| --- | --- | --- | --- | --- | --- |
| Clear UI/localStorage | Possible | Not guaranteed | No | No | No |
| Invalidate server-side RP session | Yes for current session when client updates | Yes | No | Not by default | Old AT still usable |
| RP-initiated logout at OP | UI redirect/logout | RP depends on flow | Yes per OP policy | Not by default | Not by default |
| RFC 7009 revoke RT | Separate client cleanup | Not automatic | No | Yes per AS policy | Old AT needs state/TTL |
| Admin revoke all grants | UI/clients eventual | Depends on registry/invalidation | Not always | Yes within admin scope | Depends on AT invalidation |
| Resource server denylist AT | Not directly | No | No | Not necessarily | Yes at enforcing RS |

**There is no magical "logout()" call** that instantaneously synchronizes all layers across every system.

### 7.2. "Logged out" needs defined completion criteria

Example internal SLOs:

```text
Single-session logout:
  - RP session invalidated before UI confirms success
  - AS family cannot mint new AT after revocation commit
  - ATs from session rejected within configured security window

Global app logout:
  - all RP sessions of subject invalidated
  - all corresponding grants/families denied renewal
  - all application APIs reject affected ATs within SLO
```

Timings have no universal standard value. Products should communicate when **remote revocation is still pending** rather than claiming all layers completed.

## 8. OAuth 2.0 RFC 7009: revoking refresh tokens

A **confidential client** such as a BFF can call the token revocation endpoint:

```http
POST /revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered_client_authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh_token>&token_type_hint=refresh_token
```

Per RFC 7009:

- Uses **POST** and form body.
- `token` is **required**; `token_type_hint` is only a hint.
- The AS **MUST** support revocation of refresh tokens and **SHOULD** support access-token revocation.
- Client auth and client/grant binding checks must run per registration/profile.
- For validly processed requests, the AS returns **HTTP 200** even when the token does not exist or is already revoked, avoiding a token status oracle.
- Revoking an RT can affect related ATs. When the AS supports access-token revocation, RFC 7009 **SHOULD** invalidate ATs belonging to the same authorization grant; whether the RS actually rejects ATs still depends on the architecture.

### 8.1. HTTP 200 does not prove all sessions were revoked

```http
HTTP/1.1 200 OK
Content-Length: 0
Cache-Control: no-store
```

This only indicates **the token revocation request was processed per contract**. It does not prove the token existed, nor does it prove **all other user grants or the OP SSO session have ended**.

### 8.2. Refresh token rotation and family scope

```text
Session A:
  RT0 -> RT1 -> RT2 (active)

Session B:
  RB0 -> RB1 (active)
```

When logging out Session A:

- The AS must identify **Session A's family/grant**.
- Consumed RT0/RT1 can no longer refresh.
- Active RT2 and any successors must be blocked.
- Session B's family is affected only if this is "logout all" or a broader security policy.
- If a logout request carries consumed RT1 from a stale client, the AS must not merely mark RT1 while leaving RT2 alive if the product promises family revocation.

**Never use raw RTs as the sole identifier in session tables** without storing RT→family/grant mappings sufficient for rotation and remote logout.

### 8.3. Client credentials differ from user sessions

With `client_credentials`, the AS normally **does not issue a refresh token** (RFC 6749: response **SHOULD NOT** include an RT). A "log out user" button does not apply directly to a service workload grant. To lock a workload, manage client credentials, issued ATs, grants/policies, and workload identities within the right scope.

## 9. OIDC: OP session and RP session are two distinct entities

**OpenID Connect** layers **authentication** onto OAuth 2.0. The RP receives an **ID token** to verify the OP authenticated the user, then typically creates its own **application session**.

Example:

```text
User enters orders-web
  -> redirect to OpenID Provider
  -> OP authenticates user (creates OP SSO session)
  -> RP verifies ID token iss/sub/aud/exp/nonce...
  -> RP creates RP app session cookie
```

When the user logs out of Orders:

- The RP can clear its session cookie and server-side session.
- The OP SSO session remains unless OP logout is executed.
- Next time the user visits Orders, the RP redirects to the OP and may receive **fast SSO login** without re-entering a password.

This is not necessarily a "failed logout" if UX genuinely means **log out of this application**, yet it must be clear to the user.

### 9.1. Three common OIDC logout mechanisms

| Mechanism | Initiator / channel | Effect |
| --- | --- | --- |
| **RP-Initiated Logout** | RP asks OP to end session via browser | OP executes logout per policy, optionally returning to RP |
| **Front-Channel Logout** | OP notifies RPs via user-agent/browser | RPs clear sessions if notification is received/verified |
| **Back-Channel Logout** | OP calls RP's server-side endpoint with a **Logout Token** | RP identifies and ends matching sessions without needing open tabs |

These are **OIDC logout profiles/extensions**, not the same as an RFC 7009 RT revocation request. Never assume every OP/RP supports all three.

### 9.2. RP-Initiated Logout

An RP holding a verified ID token that wants the user logged out of the OP can navigate to the **OP-published `end_session_endpoint`**. Parameters can include:

```text
id_token_hint = ID token from the prior session
post_logout_redirect_uri = registered URI to return to RP
state = value for RP to match logout response/return
client_id = per profile and applicable conditions
logout_hint = hint info when permitted by profile
```

Illustrative URL (shortened/percent-encoded where appropriate):

```http
GET /logout?id_token_hint=<encoded_id_token_hint>&post_logout_redirect_uri=https%3A%2F%2Forders.example.com%2Flogged-out&state=<random_state> HTTP/1.1
Host: login.example.com
```

**Security notes:**

- Use only a **trusted OP end-session endpoint**, never taking URLs from untrusted token claims/redirect parameters.
- `post_logout_redirect_uri` must be verified by the OP against registration; never turn it into an **open redirect**.
- `state`, if used, must be validated by the RP; it does not replace app CSRF/session protections.
- `id_token_hint` can be a JWT holding sensitive claims; avoid careless logging in redirects/proxies/analytics.
- OP logout does not prove **all RTs and ATs of all clients** were revoked.
- The RP must still terminate **the RP's own session**.

### 9.3. Front-Channel Logout

The OP can use the browser to invoke RPs' `frontchannel_logout_uri`. However, browsers may:

- Block third-party cookies.
- Restrict iframes/storage partitioning.
- Have no open tab for an RP.
- Lose network before hitting the RP.
- Drop session context when cookies are restricted.

Therefore, **never promise immediate global logout solely from front-channel notifications**. Test across browsers/profiles and implement server-side session revocation when security requirements are high.

### 9.4. Back-Channel Logout

When RP/OP support **OpenID Connect Back-Channel Logout**, the OP sends a **Logout Token** to the RP's back-channel endpoint. A Logout Token is a **dedicated-purpose** JWT with its own claims and validation.

Illustrative payload example:

```json
{
  "iss": "https://login.example.com",
  "aud": "orders-web",
  "iat": 1900000000,
  "jti": "logout-event-unique-id",
  "sub": "user-123",
  "sid": "op-session-abc",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

A validator must check per profile, including:

- Signature/JWKS and trusted issuer, allowed algorithms.
- Audience containing **the exact RP client ID**.
- `iat`, `jti`, and timing/replay policies.
- `events` containing the exact logout event member, with no contract-violating messages.
- At least `sub` or `sid` per profile.
- **Logout Tokens must not contain `nonce`** per the Back-Channel Logout specification.
- Locating the exact RP session(s) bound to OP `sid`/`sub` and client/issuer.

**Never accept a Logout Token as a login ID token**, never accept self-declared emails/client IDs as a "delete all sessions" command, and never decode JWTs without verification.

### 9.5. OP `sid` differs from local session ID

An OP may issue `sid` in an ID token per OIDC session/logout profiles. The RP can map:

```text
(issuer, client_id, OP sid) -> RP local session IDs
```

- OP `sid` is not the RP's HTTP cookie session ID.
- Do not assume `sid` appears in every ID token; it depends on OP/profile and registration.
- If a Logout Token carries only `sub`, policy may require logging out multiple RP sessions of that subject.
- If `sid` is present, target that exact session context where permitted by profile.
- Never use an `sid` from an unverified token/caller to delete sessions.

## 10. Back-channel single session vs. all sessions

Two profile-compliant Logout Tokens can carry different meanings:

```json
{
  "iss": "https://login.example.com",
  "aud": "orders-web",
  "iat": 1900000000,
  "jti": "evt-1",
  "sid": "op-session-A",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

When the RP has the proper mapping, it can terminate sessions **linked to OP session A**.

A Logout Token with `sub` and no `sid` can ask the RP to handle **all sessions of the subject** per the Back-Channel Logout specification and RP policy:

```json
{
  "iss": "https://login.example.com",
  "aud": "orders-web",
  "iat": 1900000010,
  "jti": "evt-2",
  "sub": "user-123",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

**Never arbitrarily broaden scope**: when a Logout Token has `sid` and `sub`, the RP must honor profile semantics rather than treating a `sid`-targeted event as global unless policy dictates. Conversely, do not clear only the "current tab" if the OP requested terminating subject sessions per profile.

### 10.1. Back-channel only reaches registered and reachable RPs

If the Reporting RP never registered back-channel logout or its endpoint is down, the OP cannot unilaterally invalidate Reporting's sessions. Systems need **retries/event delivery and fail-safe local session controls** per contract, or a shared central session validity service with clear SLOs.

### 10.2. Browser logout and back-channel can arrive out of order

Example:

```text
T0: RP local user clicks logout
T1: RP invalidates session
T2: OP sends back-channel logout event later
T3: RP receives event again due to retry
```

The handler must be **idempotent**: finding an already-expired/revoked session is a no-op, creating no new session and returning no sensitive user data.

## 11. Already-issued access tokens: the hardest part of global logout

ATs are sent to **resource servers** and can keep working independently of RP/OP cookies.

### 11.1. Offline-verified JWT access tokens

Suppose:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://orders-api.example.com",
  "scope": "orders:read",
  "iat": 1900000000,
  "exp": 1900003600
}
```

This AT is an **illustrative payload only**, without a real signature. If the RS only verifies JWT signature, issuer, audience, scope, and timestamps, it may **keep accepting the token until `exp`** even after all RTs are revoked.

Ways to close the gap:

1. **Short AT TTLs** aligned with risk/SLO.
2. Introspection or state lookup at the RS when fresher state is needed.
3. Denylist by `jti` or **grant/session version**.
4. Event-driven invalidation, caches with bounded TTLs.
5. Current user/client/tenant policy checks for sensitive operations.
6. Sender-constrained tokens like DPoP/mTLS where appropriate to curb replay of copied ATs.

### 11.2. Opaque access tokens and introspection

The RS can use **RFC 7662 introspection**:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource_server_auth>
Content-Type: application/x-www-form-urlencoded

token=<access_token>&token_type_hint=access_token
```

After logout/revocation, the AS can return:

```json
{"active":false}
```

yet if the RS caches `active:true` for 60 seconds, the user can still call the API during that window. **Revocation SLOs must include caching and replication**, not just DB flags at the AS.

### 11.3. Three logout timing milestones

| Milestone | Meaning | How to quantify? |
| --- | --- | --- |
| **T1: RP session invalidated** | Browser/session no longer accepted by RP | Session store/epoch check |
| **T2: refresh denied** | AS stops minting new AT/RTs from revoked grants | Durable AS grant/family state |
| **T3: AT rejected by RS** | Protected APIs stop accepting prior ATs | JWT/opaque validation + state propagation |

If T1 and T2 are done while T3 is not, the system **cannot say "all access was cut immediately"**. Separate UI messaging from backend security SLOs.

### 11.4. Cache TTL and revocation time

An illustrative policy:

```text
Security target:
  revoke-to-deny <= 30 seconds for high-risk API

RS positive introspection cache:
  TTL <= 15 seconds

AS/RS propagation:
  measured p99 <= 10 seconds

Clock skew/network/retries:
  additional bounded allowance
```

Values are examples only; there is no "mandatory 30 seconds" in OAuth/OIDC. **Never configure a 5-minute positive cache if the product promises global logout within 30 seconds**, unless reliable push invalidation exists.

## 12. Data model: which sessions/grants to manage?

A **session registry** should provide stable identifiers for revocable sessions:

```text
Account identity:
  issuer = https://login.example.com
  subject = user-123
  tenant  = tenant-alpha

RP client:
  client_id = orders-web

Session record:
  session_id = random opaque internal ID
  op_sid = optional, from verified OIDC context
  device_installation_id = optional, server-registered handle
  device_label = optional untrusted display data
  grant_id = AS-managed reference (if supported)
  refresh_family_id = AS-managed reference (if supported)
  issued_at / last_seen_at / expires_at
  revoked_at / revocation_reason
  session_generation / user_logout_epoch
```

**Not every RP gets grant/family IDs exposed by the AS.** If the AS keeps its own mapping, the RP can store an **opaque token reference/session ID** and call the AS via a privileged admin API, rather than extracting `family_id` from an unverified JWT payload.

### 12.1. Illustrative database schema

```sql
CREATE TABLE rp_sessions (
    session_id       VARCHAR(128) PRIMARY KEY,
    issuer_id        VARCHAR(255) NOT NULL,
    subject_id       VARCHAR(128) NOT NULL,
    client_id        VARCHAR(128) NOT NULL,
    tenant_id        VARCHAR(128),
    op_sid           VARCHAR(128),
    device_label     VARCHAR(255),
    token_vault_ref  VARCHAR(128),
    grant_ref        VARCHAR(128),
    family_ref       VARCHAR(128),
    generation       BIGINT NOT NULL DEFAULT 1,
    state            VARCHAR(24) NOT NULL,
    created_at       TIMESTAMP NOT NULL,
    last_seen_at     TIMESTAMP,
    expires_at       TIMESTAMP NOT NULL,
    revoked_at       TIMESTAMP
);

CREATE TABLE account_logout_epochs (
    issuer_id        VARCHAR(255) NOT NULL,
    subject_id       VARCHAR(128) NOT NULL,
    client_id        VARCHAR(128) NOT NULL,
    tenant_id        VARCHAR(128),
    logout_epoch     BIGINT NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    PRIMARY KEY (issuer_id, subject_id, client_id)
);
```

**This is a conceptual schema; do not deploy verbatim to production.** With tenants, unique keys/indexes/nullable tenants must be designed to **prevent cross-tenant collisions**; this sample does not fully solve that. Add foreign keys, unique indexes, TTL/retention, session ID hashing, row-level access controls, encryption, and transaction isolation per your real DB.

### 12.2. One session may hold multiple token references

A BFF may hold AT/RTs for multiple resource audiences and client registrations. One `session_id` can point to **multiple grants**:

```text
RP session S1
  -> grant G_orders / family F_orders
  -> grant G_calendar / family F_calendar
```

If logout must cut **all resource access** of S1, the workflow must revoke **all grants belonging to S1** within the communicated scope. Never assume there is only one RT.

### 12.3. Never use `device_label` as a security key

Device labels are displayed to help users recognize sessions:

```text
"Chrome on Windows"
"My iPhone"
"Living Room TV"
```

Labels can be self-reported by user agents/clients, and IP/geo can be inaccurate or spoofed. Use an **opaque session ID** as the key, optionally adding key-bound device identity when supported by the product and truly needed for high assurance.

## 13. "Manage sessions/devices" UI

An account security page should help the user choose:

```text
Signed-in sessions for Order Management

[This is the current device] Chrome · Windows
  Recent activity: Today
  [Log out this session]

Safari · iPhone
  Recent activity: Yesterday
  [Log out this session]

Living Room TV
  Recent activity: 3 days ago
  [Log out this session]

[Log out all sessions of this application]
```

### 13.1. Information that can be displayed

- Application/client and environment/issuer.
- Browser/OS type if collected under privacy policy.
- Login time and recent activity.
- **Current** session indicator.
- Approximate location if user consents and signals are reliable; **never treat IP geo as proof**.
- Statuses like "revoked", "pending sync", "expired".
- Buttons to revoke individual sessions or the full scope.

### 13.2. Avoid exposing sensitive data in the session list

Never display/store:

- Raw session cookies.
- Refresh/access tokens.
- Client secrets, private keys.
- Unnecessarily detailed device fingerprints.
- Exact IP history to users lacking authorization.
- Full browser headers/PII not serving security.

The session management page requires **authentication and authorization**, CSRF protection, XSS protection, action auditing, and step-up consideration for broad revocations.

## 14. Remote single-device logout: targeting sessions and permissions

An illustrative RP API:

```http
POST /account/sessions/sess-opaque-42/revoke HTTP/1.1
Host: orders.example.com
Cookie: rp_session=<current_session_cookie>
X-CSRF-Token: <csrf_value>
Content-Type: application/json

{"reason":"user_selected_device"}
```

The backend must:

1. Authenticate the caller's session/identity.
2. Determine the **owner/tenant** of the target session server-side.
3. Verify the caller has permission to revoke the target, including admin/step-up rights if required.
4. Never let the caller control arbitrary `subject_id`/`grant_id` outside their authority.
5. Transition the target session to `REVOKED/REVOKING` durably.
6. Revoke associated RT/families/grants per AS policy.
7. Emit invalidation events to affected apps/nodes.
8. Return a response **that leaks no information** about other users' sessions.

### 14.1. BOLA/IDOR on the revoke endpoint

Wrong:

```java
// Anti-pattern: does not check whom this session belongs to.
sessionRepository.deleteById(requestedSessionId);
```

An attacker can probe someone else's session ID and trigger **forced logout** (availability attack) or enumerate sessions.

Right:

```text
target = findSessionByOpaqueId(requestedId)
require target.issuer == authenticatedUser.issuer
require target.subject == authenticatedUser.subject
require target.tenant == authorizedTenant
require permission to revoke target
then revoke
```

When administrators assist other users, enforce **admin roles/tenant scopes, audits, and dedicated policies**. Never bypass via client ID or email.

### 14.2. Revoked sessions retain audit records for an appropriate window

Avoid immediately deleting every row, because:

- You need proof the session was revoked.
- Back-channel logout may re-deliver events.
- You must prevent session ID reuse/session fixation.
- Incident investigation needs to know which grants/ATs were affected.

However, enforce bounded retention, privacy controls, and store no raw credentials.

## 15. Global app logout: avoid uncontrolled scanning of all tokens

Suppose a user has 1,000 historical sessions and 30 active sessions across multiple regions. Looping RFC 7009 calls per RT inside an HTTP request can:

- Time out.
- Partially revoke while UI returns "all done".
- Miss mobile/native app grants due to out-of-sync session records.
- Miss recently rotated refresh tokens.
- Trigger deadlocks/rate limits.

A good design uses an **account/client logout epoch or grant-state marker** as a boundary—"from this point onward older sessions are rejected"—followed by asynchronous cleanup/invalidation fan-out.

### 15.1. Logout epoch/version

Example:

```text
subject = (issuer, sub)
scope   = orders-web client
logout_epoch = 18

Session S1 created with generation/epoch 17
Session S2 created with generation/epoch 17
Session S3 created after new login with epoch 18

Rule:
  accept session iff session.active
    AND session.epoch == currentAccountClientEpoch
```

When the user selects logout-all, a transaction bumps the epoch 17→18. Old sessions are rejected by the RP as soon as middleware reads the **new authoritative epoch**. Old grants/RTs also require AS revocation or matching version/grant policies; **never bump the epoch only at the RP** while letting old raw RTs keep refreshing.

### 15.2. Separating cutover from cleanup

```text
Phase 1: security cutover
  - authenticate/authorize logout-all request
  - atomically bump applicable logout epoch / mark grants revoked
  - commit authoritative state before success semantics

Phase 2: propagation/cleanup
  - invalidate RP sessions/caches
  - revoke/finalize RT families/grants
  - notify RPs/RS, clear stale AT caches
  - audit retries/partial failures

Phase 3: new login
  - new session/grant gets epoch after cutover
  - old tokens cannot impersonate this new session
```

If the AS does not share epochs with the RP, build a workflow guaranteeing **AS AT/RT issuance is also blocked**; an RP-only epoch has no effect on an attacker calling the token endpoint directly.

### 15.3. Global admin APIs are not part of RFC 7009

An endpoint like `POST /account/sessions/revoke-all` is an **application-specific/admin API** requiring authN/authZ, auditing, CSRF protection if cookie-authenticated, rate limits, idempotency, and explicit semantics. RFC 7009 only specifies how to **present a token** for revocation; it **does not standardize** a "revoke all sessions by sub" HTTP operation.

## 16. Race: refresh succeeds right during logout

Scenario:

```text
T0: Session A holds RT5.
T1: Request R: /token refresh RT5 starts.
T2: Request L: logout session A starts.
T3: L marks RT5 revoked and returns success.
T4: R issues RT6 based on stale read.
T5: Client stores RT6 and resumes authenticated state.
```

Without transactional consistency at the AS, "logout" can be **resurrected** by the successor RT.

### 16.1. Ordering refresh and revocation per family

A design using DB transactions/row locks/CAS:

```text
refresh(rt):
    begin transaction
      family = lockFamily(lookupFamily(rt))
      require family.state == ACTIVE
      require rt == family.currentRT and rt.state == ACTIVE
      require client/grant/binding/time valid
      mark rt CONSUMED
      create successor RT6 in same family
      update family.currentRT
    commit
    return AT + RT6

revokeFamily(familyId):
    begin transaction
      family = lockFamily(familyId)
      family.state = REVOKED
      family.revokedAt = now
      invalidateCurrentRTAndSuccessors()
      persist AT invalidation marker/outbox if required
    commit
    return committed
```

- If refresh commits **before** revoke, revoke blocks the family containing RT6.
- If revoke commits **before** refresh, subsequent refresh sees `REVOKED` and rejects.
- No successor RT becomes **active after the revocation commit** per consistency contract.
- Other AS nodes must never mint RT6 off a stale replica.

### 16.2. Late refresh response at the client

Even if the AS revoked, an AT/RT response from an earlier refresh request may reach the client **after** logout. The client must neither store those tokens nor recreate the session.

Use **session generation/epoch**:

```text
refresh:
   capturedGeneration = localSession.generation
   response = await tokenEndpoint.refresh(rt)
   if localSession.revoked or
      localSession.generation != capturedGeneration:
       discard response
       do not persist RT/AT
       do not restore session

logout:
   localSession.revoked = true
   localSession.generation += 1
   cancel or isolate in-flight refresh operations
   revoke family/grant at AS
   clear local credentials and session
```

**Client epoch only prevents reviving the local session**; it does not replace server-side AS revocation. If an attacker holds a valid RT, the AS must still block refreshes.

### 16.3. Multi-tab, multi-pod, and RT rotation

- **Browser tabs** may share the same session/RT. Use single-flight refresh and avoid tab B sending consumed RT0 after tab A got RT1.
- **BFF pods** need locks/transactions on the shared token store or coordination by session/grant.
- **Mobile background tasks** must stop refreshing on logout.
- **Refresh token reuse detection** may revoke the entire family when an old RT is re-presented, even from client concurrency rather than an attacker.

**Never "fix" races by letting consumed RTs exchange endlessly**, as that weakens replay detection. If the AS implements a grace window, evaluate the threat model thoroughly.

## 17. Race: logout-all and new login

Another scenario:

```text
T0: User clicks "logout all".
T1: Revoke-all transaction begins scanning active sessions.
T2: User/attacker creates a new login S_new.
T3: Revoke-all keeps scanning and accidentally revokes S_new.
```

Define explicit **cutoff semantics**:

- "Log out all sessions existing **before time T**", allowing new logins **after** the cutoff.
- Or "Lock account **forbidding new logins** until unlocked/step-up" (stronger, suited for incidents).
- Or "Terminate all active grants, requiring re-authentication after a security action".

An implementation can use a **monotonic account logout epoch/version** assigning new generations to post-cutoff sessions, or an **account suspension** policy blocking new sessions too.

### 17.1. Logout-all is not equivalent to account lock

| Action | Old sessions | New login |
| --- | --- | --- |
| Cutoff-based logout-all | Revoked | May be permitted |
| Account locked/disabled | Rejected per policy | Must be blocked until unlocked |
| Password changed | Depends on security policy | May be permitted with new credential |
| MFA reset | May require revoking sessions | Needs step-up/re-enrollment per policy |

Never claim "changing password always logs out everywhere" unless the AS/OP actually implements that policy.

## 18. Cannot rely solely on session cookie expiry

Cookie:

```http
Set-Cookie: __Host-rp_session=<opaque_value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

When the browser deletes the cookie, the current browser stops sending the session handle. However:

- The **server-side session record** can remain active if un-invalidated.
- An attacker holding a copy of the old cookie can keep trying it until the server rejects it.
- Server-side or other-device RTs keep working.
- API ATs already issued may stay unexpired.
- OP SSO cookies on another domain are not deleted automatically.

### 18.1. Session fixation and session ID rotation

After user login, privilege elevation, or account recovery, the RP should **rotate the session identifier** per session-management policy. On logout, the server must invalidate issued session IDs; never reuse old IDs for new users.

A logout-all implementation must prevent:

```text
old_cookie_sid -> old session
logout_all() -> mark old session revoked
attacker reuses cookie -> server must reject
```

Do not rely on client-side `document.cookie = ...` for `HttpOnly` cookies; browsers forbid JS from reading or directly manipulating HttpOnly values. The server must return an expired `Set-Cookie` with matching Name/Path/Domain and invalidate the backend.

### 18.2. Logout CSRF: not just clearing state

When the RP authenticates via cookies, **the logout endpoint mutates state** and can be hit by CSRF to force users out, disrupting UX or enabling login-CSRF/session confusion chains.

Defenses:

- Use **POST** (or suitable state-changing actions), never auto-logging out via cross-site GET.
- CSRF token/Origin/Referer checks per threat model.
- Appropriate `SameSite`, `Secure`, `HttpOnly` cookies.
- Protect account-security revoke-all with re-auth/step-up when risk is high.
- Never use `?session_id=...&revoke=true` URLs vulnerable to clickjacking/phishing.

**SameSite does not replace all CSRF controls**; pay special attention to same-site different-origin scenarios, browser support, and subdomain trust.

### 18.3. Logout XSS

XSS can steal tokens from storage, call APIs through open sessions, or drive logout UI. Clearing `localStorage` on logout does not invalidate **already-copied tokens**. AS/RS revocation and app defenses via output encoding, CSP/Trusted Types where appropriate, input controls, and dependency security are required.

## 19. BFF, SPA, and native apps: logout differs by client

No single token/session storage model fits all OAuth clients. **Where refresh tokens live and who the caller is** determine who can safely revoke tokens.

### 19.1. Backend for Frontend (BFF)

With a **BFF**, the browser usually holds only a **session cookie**; OAuth access/refresh tokens stay on the BFF server.

```mermaid
flowchart LR
    B["Browser<br/>HttpOnly session cookie"] --> F["BFF<br/>session store + token vault"]
    F --> A["Authorization Server<br/>RT family/grant"]
    F --> API["Resource Server<br/>accepts AT"]
    U["Logout click"] --> B
```

Typical single-session logout flow:

1. Browser sends `POST /logout` with session cookie and CSRF protection.
2. BFF authenticates session, flips state to `REVOKING/REVOKED` to block new requests.
3. BFF blocks in-flight refreshes from reviving the session.
4. BFF calls **RFC 7009** with the RT from the token vault per registration/client authentication.
5. BFF clears AT/RT cache and invalidates the session store.
6. BFF sends expired `Set-Cookie` with exact Name/Path/Domain and renders logout status.
7. If ending the OP SSO session is desired, perform RP-Initiated Logout properly.
8. RS stops accepting old ATs per its own revocation SLO.

**Strengths:** RTs/client credentials stay out of JavaScript; easy to coordinate refreshes and revocations by session ID.

**Limitations:** Cookies still carry CSRF/XSS/session fixation risks; the BFF's token vault, session store, and logout fan-out are security-sensitive. The BFF does not automatically revoke AS tokens merely by deleting a cookie.

### 19.2. Pure browser SPA

An SPA using Authorization Code + PKCE is a **public client**. If issued a refresh token, it must account for rotation/sender-constraining per RFC 9700 and XSS/storage threats.

SPA logout may require:

- Stopping API calls/refresh tasks for the current session.
- Calling the revocation endpoint if the AS supports **public-client revocation** and proper CORS/registration.
- Deleting AT/RT from chosen memory/storage.
- Signaling **same-origin** tabs to clear state synchronously.
- Preventing late refresh responses from writing tokens to storage.
- Navigating through a trusted OP end-session endpoint if OP logout is needed.
- UI distinguishing **local sign-out** from confirmed remote revocation.

**CORS is not a client authentication mechanism.** Allowing cross-origin requests does not make a public SPA confidential, nor does it stop XSS scripts from reading or using tokens.

#### Multi-tab logout coordination

```text
Tab A                        Tab B
-----                        -----
User clicks Logout
increment local epoch
clear local tokens
BroadcastChannel:
  { type: "LOGOUT", epoch: 12 }
                             receive LOGOUT
                             abort refresh in flight
                             invalidate shared state
                             clear in-memory AT
                             redirect/show login

Both:
  server-side RT family/grant must already be or become revoked
```

**BroadcastChannel is a same-origin messaging channel, not a security guarantee**. Malicious scripts in same-origin tabs can inject fake messages; server-side session/grant checks decide real authority.

Never broadcast raw access/refresh tokens or client secrets to "sync state". If a tab misses a message because it was sleeping/offline, it must detect the invalid session upon resuming interaction.

### 19.3. Native/mobile app

Native apps can use OS **Keychain/Keystore/Secure Enclave** or equivalents to protect refresh tokens/key bindings.

Current-device logout should:

1. Invalidate app session state.
2. Stop background refreshes, scheduled requests, and sensitive push notifications.
3. Revoke associated RT/grant at the AS.
4. Delete tokens and app-specific cached data per privacy policy.
5. Clear/deregister device push tokens if account-tied notifications are used.
6. Prevent automatic re-login using old credentials on app launch.
7. Ensure OS backups/restores do not resurrect revoked credentials into valid sessions.

A mobile app can support **multiple accounts**. Logging out account A must not delete account B's tokens/keys if the user only chose A.

### 19.4. TVs, consoles, IoT, or public devices

Devices using the **Device Authorization Grant** receive access/refresh tokens after the user authenticates on a phone. When leaving a hotel TV:

- Remote logout must block RTs at the AS; **do not expect the TV to be online for immediate deletion**.
- If the TV holds JWT ATs, the RS must handle them per revocation/TTL policy.
- When the TV reconnects, the app should handle `401 invalid_token` by clearing the local session, rather than blindly refreshing with a revoked RT.
- The app must offer "Remove account from this device", and users need a remote-revocation portal.
- Cached user information must follow privacy/retention policies.

### 19.5. Shared browsers and profile switching

If two users take turns on the same browser, strictly isolate sessions/tokens. Logging out User A must never accidentally establish a User B session from a leftover OP SSO session or wrong-subject cached ID token.

When the RP receives tokens after a new login:

- Verify `iss/sub/aud/nonce/state` per OIDC flow.
- Map the user by **(issuer, subject)**, never email/username.
- Rotate session identifier.
- Never revive account A using token caches belonging to account B.

## 20. System-wide OIDC logout: limits of "log out everywhere"

An organization might have:

```text
Corporate OP (login.corp.example)
  |
  +-- Orders RP
  +-- Reports RP
  +-- Support RP

Partner OP (login.partner.example)
  |
  +-- Partner Dashboard RP

Native Mobile App
  |
  +-- AS tokens and local session
```

A user can link both corporate and partner OPs. **No single standard OIDC logout call guarantees cutting every account across all issuers, RPs, and devices on the Internet.**

### 20.1. OP logout is a state change at the OP

RP-Initiated Logout can end the **OP session** identified per OIDC profile. The OP can dispatch Front-/Back-Channel Logout to registered supporting RPs.

However:

- Unreachable RP → event may fail/stay pending.
- Another RP didn't implement logout profiles → session stays alive.
- Native apps don't use browser RP cookies → require separate grant/RT handling.
- ATs issued across multiple ASs/RSs → require revocation/state propagation.
- One user may have multiple OP sessions → logout scope follows OP policies.

### 20.2. Enterprise-wide sign-out is an orchestration problem

A **central account security service** can orchestrate:

1. Verify internal identity and current permissions/assurance level.
2. Set account/session revocation epoch or account suspended state.
3. Revoke matching OP sessions.
4. Revoke OAuth grants/RT families at ASs the service is authorized to manage.
5. Dispatch signed, authenticated logout/revocation events to RPs.
6. Update caches/denylists/introspection at RSs.
7. Track completion/partial failures for each integration.
8. Clearly show the user which apps are out of scope or lack remote sign-out support.

This is an **organization-engineered system**, not an out-of-the-box feature obtained merely by adding `scope=openid`.

### 20.3. Multiple account/tenant boundaries

User A has access to tenants Alpha and Beta. When choosing "Log out all devices for tenant Alpha":

- The security action must only touch Alpha sessions/grants if the registration/identity model separates them.
- If a single RT bundles permissions for multiple tenants in one grant, the AS needs appropriate downscoping/revocation; revoking the grant could impact Beta too.
- UX must state the blast radius accurately; never promise tenant isolation if the token architecture does not separate them.
- Never merge identical `sub` values across two issuers as one internal account without secure linking.

This is why **token scope/audience and grant boundary design** upfront directly dictates how accurately you can log out later.

## 21. When logout hits network errors: communicate state truthfully

Consider three cases:

| Scenario | What is certain? | How to handle |
| --- | --- | --- |
| RP session invalidation succeeds, AS revoke times out | Current browser no longer has RP session, remote RT grant unconfirmed | Local logout done, remote revoke pending/unknown; retry/incident policy |
| AS family revoke succeeds, RP session store unavailable | RTs cannot refresh new tokens, RP session/cached AT may persist | Fail closed at RP/RS and retry session invalidation |
| OP Back-Channel Logout to RP returns 5xx | OP logged out per policy; RP hasn't confirmed event processing | Durable retry/delivery, RP session TTL/state checks |

### 21.1. Reporting success per layer

An appropriate UX message:

```text
You have logged out of the current session.

Remote revocation across your other devices is being finalized.
You can view status under Account Security.
```

Use this message only if the system **actually tracks pending workflows**. Without monitoring/outbox/retries, never promise the process will finish automatically.

### 21.2. Remote logout cannot depend 100% on the device receiving a push

If a phone is offline, a "please delete session" push may arrive late or never. **AS/RP/RS** must reject tokens/sessions when the phone reconnects. Pushes only help clients refresh UI and purge local data faster.

### 21.3. Retrying revocation requests

RFC 7009 responses are idempotent: valid requests for already-revoked/unknown RTs usually return HTTP 200. If an HTTP response is dropped after AS commit, the client can retry the same RT with backoff/rate limits.

However:

- Never log RTs in retry queues.
- Never auto-redirect RTs to another host.
- Never infinitely retry `invalid_client` errors.
- Never apply the same retry policy to **refresh-token rotation**: resending a consumed RT can trigger reuse detection.
- If the local session already deleted the raw RT, the system needs a **secure outbox/revocation reference** if post-error retries are required.

### 21.4. Partial failures and idempotent fan-out

Global logout may need to revoke 50 sessions and 5 integrations. If a few fail:

- Mark **partially completed** and keep an idempotency key/security event ID.
- Place an **authoritative logout epoch** as a fence across integrated systems.
- Retry pending targets without accidentally rolling back already-revoked sessions.
- Never return 200 "all done" if the contract requires all targets completed and some haven't.
- Audit per-system outcomes while minimizing PII.

## 22. Security controls for global logout

### 22.1. Step-up authentication

Logging out all devices is often used after compromise and has wide impact. For high-risk models, the RP may require:

- Password/passkey/MFA re-authentication via the OP.
- OIDC `max_age` and `auth_time` checks ensuring recent authentication.
- `acr`/`amr` per assurance contract with the OP.
- Device possession/approval per product.
- Recovery paths when the MFA device itself was lost.

**Never substitute a new ID token's `iat` for `auth_time`**. A fresh ID token from SSO/refresh does not prove the user just performed step-up.

### 22.2. Preventing forced logout

An attacker may try to **log out other users** as an availability attack or to aid phishing/login-CSRF:

- Never let one user revoke another user's session solely by opaque session ID.
- Protect endpoints with authorization/RBAC/ABAC.
- Rate-limit global logout and log security events.
- Consider user confirmation before global actions.
- Never disclose session owners or device lists to unauthorized callers.

### 22.3. Defending against session hijacking

If an attacker stole the session cookie/RT, they can submit valid requests as the user. For "logout all" used in security recovery, trusting only the potentially compromised session to approve high-risk actions may be insufficient.

Consider **step-up from a trusted method**, alternate recovery, risk flagging, account locking, or requiring re-enrollment during severe incidents. Never treat "logged out everywhere" as proof that malware/XSS was removed from devices.

### 22.4. CSRF/XSS/redirects

- Cookie-authenticated logout/revoke-all APIs require proper CSRF protection.
- SameSite, Secure, HttpOnly, and session fixation controls.
- OP `post_logout_redirect_uri` must match registration.
- Never trust `returnTo=https://attacker.example` to redirect users after logout.
- Never place raw ID tokens/ATs/RTs into query/URL fragments of external sites.
- Prevent clickjacking of security action pages via CSP frame-ancestors and UI safeguards where appropriate.
- XSS defense and token vault protection remain essential; logout does not patch origin vulnerabilities.

### 22.5. Never expose target session identifiers

Opaque session IDs and family IDs may appear in backend audits yet **must not serve as public bearer credentials for other actions**. If an API accepts a target session ID in the URL, enforce ownership checks and prevent enumerating other users' sessions.

### 22.6. Rate limiting and account lockout

An attacker might spam revoke-all after guessing an account identity. Rate limiting/abuse detection should differentiate:

- Authentication failures.
- Sensitive account-security actions.
- Token revocation operations.
- OP logout events.
- Repeated invalid session IDs.

Never let rate limits block an **urgent, verified security revocation event**; design quotas/admin overrides per risk policy.

## 23. Sender-constrained tokens and logout capabilities

### 23.1. Bearer tokens

If AT/RTs are bearer tokens, anyone holding the string can present it to the matching endpoint/audience. Logout causes AS/RS to reject stolen tokens going forward per the revocation SLO, yet it **cannot undo data already read by the attacker earlier**.

### 23.2. DPoP

DPoP (RFC 9449) binds tokens to a public key per profile and requires signed proofs on token usage. When tokens are revoked:

- AS must still block refreshes/token issuance on revoked RTs/grants.
- RS must still verify DPoP proofs on every HTTP request, even if AT metadata is cached.
- `jti`/nonce/freshness and `htm`/`htu`/`ath` are validated per profile.
- An attacker compromising the host/app and accessing the key can still abuse the session until revoked.

**PoP does not replace revocation**.

### 23.3. mTLS certificate-bound tokens

With OAuth mTLS-bound tokens (RFC 8705):

- Clients must present the matching certificate when using AT/RTs per profile.
- AS/RS check certificate bindings and client/grant status.
- Revoking RTs/grants is still needed on user logout or certificate/key compromise.
- Never trust self-declared certificate identity headers from the Internet if a gateway terminated TLS.

### 23.4. Revoking key-bound single sessions vs. all sessions

If one keypair is **shared across multiple devices**, revoking by key affects more than one session. If each installation has its own keypair, revocation scope stays narrower. Key management design must align with **"single device"** UX.

## 24. Java 17: calling RFC 7009 from a BFF

Example using `java.net.http.HttpClient`. It demonstrates a **confidential** client holding RTs in a server-side token vault and using `client_secret_basic`, **not a complete logout service**.

```java
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class OAuthRefreshTokenRevoker {
    private final URI endpoint;
    private final HttpClient http;
    private final String clientId;
    private final String clientSecret;

    public OAuthRefreshTokenRevoker(
            URI trustedRevocationEndpoint,
            String clientId,
            String clientSecret) {

        if (!"https".equalsIgnoreCase(trustedRevocationEndpoint.getScheme())) {
            throw new IllegalArgumentException("HTTPS endpoint required");
        }
        if (clientId == null || clientId.isBlank()
                || clientSecret == null || clientSecret.isBlank()) {
            throw new IllegalStateException("OAuth client credential missing");
        }

        // Production also requires fixed issuer/host allowlists and registration binding.
        this.endpoint = trustedRevocationEndpoint;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
        this.http = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private String basic() {
        // RFC 6749: form-encode ID and secret SEPARATELY before joining with ':'.
        String pair = form(clientId) + ":" + form(clientSecret);
        return "Basic " + Base64.getEncoder().encodeToString(
                pair.getBytes(StandardCharsets.UTF_8));
    }

    public void revoke(String rawRefreshToken) throws Exception {
        if (rawRefreshToken == null || rawRefreshToken.isBlank()) {
            throw new IllegalArgumentException("Refresh token missing");
        }

        String body = "token=" + form(rawRefreshToken)
                + "&token_type_hint=refresh_token";

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", basic())
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<Void> response = http.send(
                request, HttpResponse.BodyHandlers.discarding());

        if (response.statusCode() == 200) {
            // Request processed; does not disclose whether RT existed.
            return;
        }

        if (response.statusCode() == 401 ||
                response.statusCode() == 403) {
            throw new SecurityException(
                    "Revocation client not authenticated/authorized");
        }

        if (response.statusCode() >= 500 ||
                response.statusCode() == 429) {
            throw new IllegalStateException(
                    "Revocation dependency unavailable, HTTP "
                    + response.statusCode());
        }

        throw new IllegalStateException(
                "Unexpected revocation response, HTTP "
                + response.statusCode());
    }
}
```

### 24.1. What this example gets right

- Uses **HTTP POST** with form body and token hint.
- Uses registered client Basic authentication.
- Does not print tokens/credentials in the example.
- Never follows redirects to external hosts.
- Distinguishes **200** from 401/caller auth failures and 5xx/dependency failures.
- Does not infer from 200 that the token existed.

### 24.2. What this example does **not** do yet

1. Lacks full **issuer/host allowlist** checks; constructor only checks HTTPS scheme.
2. Lacks response size/content limits, HTTP redirect loop guards, or system-wide trace filters.
3. Does not use secret manager/KMS/`private_key_jwt`/mTLS.
4. Lacks retry/backoff, circuit breakers, durable outbox, and rate limits.
5. Does not check whether the RT belongs to the **right session/family**; that is the session store/AS's job.
6. Does not implement **global logout**; a single revoke call does not represent all sessions.
7. Does not handle CSRF, local cookie invalidation, OP logout, or RS token invalidation.
8. Does not coordinate concurrent refreshes and late responses.
9. Does not wipe client secret/RT from JVM memory; Java `String` has zeroization limits.
10. Does not guarantee the AS committed grant revocation or handle RS propagation.
11. Does not support public clients/cross-origin CORS.
12. Cannot test full OAuth/OIDC profiles without AS/RS integration tests.

**Prefer vetted OAuth/OIDC client libraries** supporting RFC 7009 and AS configuration. This code illustrates just one network operation inside a logout workflow.

## 25. Java 17: structuring the logout service at the application layer

To clarify the difference between single-session and logout-all, we can define ports/interfaces and a coordinator. The pattern below is an **architectural skeleton/simulation**; store methods must be backed by **real DB transactions, row locks/CAS, or state services** across nodes.

### 25.1. Interfaces managing sessions/grants

```java
import java.util.List;
import java.util.Optional;

record UserIdentity(String issuer, String subject, String tenantId) {}

record SessionRecord(
        String sessionId,
        UserIdentity owner,
        String clientId,
        String grantRef,
        String refreshFamilyRef,
        long generation,
        boolean revoked) {}

interface SessionRepository {
    Optional<SessionRecord> findById(String sessionId);

    // Implementation: enforce owner/client/tenant and atomic state update.
    boolean revokeOwnedSession(
            String sessionId,
            UserIdentity authenticatedOwner,
            String expectedClientId);

    // Logout-all must atomically fence older sessions with account epoch.
    long advanceClientLogoutEpoch(
            UserIdentity authenticatedOwner,
            String clientId);

    List<SessionRecord> findSessionsBeforeEpoch(
            UserIdentity owner,
            String clientId,
            long newEpoch);
}

interface AuthorizationServerGrantAdmin {
    // AS must authorize caller and durably mark related grants/families.
    void revokeGrantForSession(SessionRecord session);
}

interface SessionEventPublisher {
    // Should use durable outbox or equivalent.
    void publishRevoked(String sessionId, long epoch);
}
```

### 25.2. Single-session coordinator

```java
public final class LogoutCoordinator {
    private final SessionRepository sessions;
    private final AuthorizationServerGrantAdmin grants;
    private final SessionEventPublisher events;

    public LogoutCoordinator(
            SessionRepository sessions,
            AuthorizationServerGrantAdmin grants,
            SessionEventPublisher events) {
        this.sessions = sessions;
        this.grants = grants;
        this.events = events;
    }

    public void logoutOne(
            UserIdentity authenticatedOwner,
            String clientId,
            String targetSessionId) {

        SessionRecord session = sessions.findById(targetSessionId)
                .orElseThrow(() -> new SecurityException(
                        "Session not available"));

        // Do NOT trust subject from request body.
        if (!session.owner().equals(authenticatedOwner)
                || !session.clientId().equals(clientId)) {
            throw new SecurityException("Session not available");
        }

        boolean updated = sessions.revokeOwnedSession(
                targetSessionId, authenticatedOwner, clientId);
        if (!updated) {
            // Idempotent: already revoked / concurrent action.
            return;
        }

        // Real implementation: do not expose raw RT/grant refs to callers.
        // Persist secure outbox for AS revoke before reporting fully complete.
        grants.revokeGrantForSession(session);
        events.publishRevoked(targetSessionId, session.generation());
    }
}
```

**Warning:** This code is intentionally simplified and could leave **partial success** if the DB revoked the local session while the AS call failed. Production requires stateful outboxes/workflows, idempotency, retries, rate limits, and "pending" outcomes to prevent false reporting. Also distinguish authorized admins from users revoking their own sessions.

### 25.3. Logout-all needs a stronger primitive than a loop

```text
function logoutAllForCurrentApp(authenticatedIdentity, clientId):
    verify step-up, CSRF, app/tenant scope
    newEpoch = sessionStore.atomicAdvanceEpoch(identity, clientId)
    persist durable session revocation/outbox for all older sessions
    require AS grant/family revoke through authorized mechanism
    invalidate caches and notify RPs/RS by event
    return status(complete | pending | partially_failed)
```

Never implement production using only:

```java
// Anti-pattern: lacks account epoch/fence,
// easily misses sessions rotating RTs or appearing during scan.
for (SessionRecord s : sessions.findSessionsBeforeEpoch(
        owner, clientId, Long.MAX_VALUE)) {
    grants.revokeGrantForSession(s);
}
```

**Note:** This illustrates an architectural flaw. A system may still iterate grants as a cleanup step, yet needs an authoritative cutoff/epoch and AS-side issuance constraints.

## 26. Caching, distributed systems, and propagation

### 26.1. There are at least three cache layers

```text
RP cache:
  session_id -> active user session

AS cache:
  grant/family -> active refresh permission

RS cache:
  access_token -> active:true metadata or verified JWT claims
```

Invalidating only RP caches still lets RTs refresh at the AS. Invalidating only AS still lets RP cookies work. Invalidating both RP/AS still lets issued ATs work at the RS until `exp`.

### 26.2. Invalidation requires ordering and durability

One design:

```text
T0 authenticated logout request accepted
T1 RP session/state fenced and committed
T2 AS RT family/grant revoke committed
T3 event published via durable outbox
T4 RS denies affected AT (per SLO)
T5 all RP caches observe invalidation
```

Ordering depends on architecture and cross-system transactional capabilities. **There is no atomic distributed transaction across all nodes** unless explicitly engineered. Avoid claiming "every system finished" at T1.

### 26.3. Retries and event idempotency

- Each security event has a unique ID, trusted source, and target scope.
- Consumers reject unauthenticated/unsigned events per transport/profile.
- Duplicate events never create sessions or flip REVOKED→ACTIVE.
- Out-of-order events can never decrement the epoch.
- Old logout events must not kill **new logins** after cutoff if the contract protects new sessions.
- When a service is unreachable, retry durably and alert past SLO.
- Event metadata on tokens/groups must be minimal, containing no raw RTs/ATs.

### 26.4. Check epoch on every request or cache?

Options:

- Middleware queries authoritative epoch per request.
- Short-TTL epoch cache aligned with security SLO, with push invalidation.
- Signed/versioned session artifacts paired with introspection/state checks.

**With a 30-minute epoch cache, global logout can leave a 30-minute acceptance window**, even though the DB already bumped the epoch. This is the same trade-off as introspection caching.

### 26.5. Open connections and long-running jobs

When a session is revoked, not only new HTTP requests must be blocked:

- WebSocket connections.
- Server-Sent Events (SSE).
- GraphQL subscriptions.
- Long polling.
- Streaming API sessions.
- Background export/download jobs.
- Scheduled tasks using refresh tokens.
- Push messaging subscriptions.

Once-authenticated connections can keep running without **reauthorization/event checks/close-on-revoke**. Designs must specify how revocation affects **in-flight operations and continuous channels**.

### 26.6. Signed session cookies / stateless RP sessions

If an RP uses signed JWT cookies with no server-side state, they remain valid until `exp` after logout, much like AT JWTs. Fast remote/global logout requires:

- A server-side session registry/denylist/epoch.
- Short cookie TTLs.
- Cookie key rotation per policy (usually too blunt for single-device revocation).
- Checking session generation/account state per request or with tiny cache TTLs.

**Stateless sessions do not eliminate revocation requirements**; they shift the complexity to revocation state.

## 27. Observability, auditing, and privacy

Global logout is a sensitive security action requiring **outcome traceability**, without logging raw tokens.

### 27.1. Illustrative audit event

```json
{
  "event": "account_sessions_revocation_requested",
  "issuer_ref": "corporate-op",
  "subject_ref": "internal-user-123",
  "client_ref": "orders-web",
  "scope": "all_sessions_for_application",
  "initiator_type": "authenticated_user",
  "step_up_verified": true,
  "revocation_operation_id": "revoke-op-9a42",
  "affected_session_count": 3,
  "result": "pending_remote_grants",
  "request_id": "req-7d80",
  "occurred_at": "2026-11-23T03:00:00Z"
}
```

Required fields in a deployment depend on security/privacy policies. Never log:

- Raw session cookies, access/refresh/ID tokens.
- Client secrets, private keys, DPoP proof material.
- OAuth `Authorization` headers or raw revocation request bodies.
- Full `sid`/`sub` or PII identifiers unnecessarily, especially in public logs.
- MFA codes, passwords, passkeys, or recovery secrets.
- Detailed location histories without proper purpose/authorization.

### 27.2. Metrics to track

1. Single-session logout success rate.
2. Rate of global logouts completing across all targets.
3. Count of targets remaining `pending` or `partially_failed`.
4. Delay from RP revoke until **session middleware rejects old cookies**.
5. Delay from AS revoke until **refresh token grants are rejected**.
6. **Revoke-to-deny latency** per RS/audience for issued ATs.
7. Rate of discarded late refresh responses.
8. Count of post-logout RT reuse events, distinguishing concurrency vs. suspicion.
9. Back-Channel Logout propagation time to RPs.
10. Count of replayed/duplicate/invalid OIDC logout events.
11. Rate of incomplete logouts due to AS/network failures.
12. Rate of tokens accepted after revocation cutoff (must stay within security SLO).
13. Count of forced-logout attempts or session ID enumerations.
14. Rate of WebSocket/long-lived connections closed after revocation.
15. Count of missing/inconsistent events between session registry and AS grant registry.

**Metric labels must be low-cardinality**; never use raw tokens or individual session IDs as metric labels.

### 27.3. Privacy of "recent devices"

Device lists contain behavioral signals: login times, browsers, IPs, regions. You must:

- Display only when properly authenticated as that account.
- Retain data strictly per retention policy.
- Avoid inferring "exact physical location" from IPs.
- Prevent leaking one user/tenant's sessions to another user/tenant.
- Let users review and report unfamiliar sessions.
- Avoid invasive device fingerprinting solely to power a logout button.

## 28. Three case studies

### 28.1. Case study A — laptop lost, phone still needed

**Context:** User owns laptop A and phone B. Laptop is stolen; user opens "Signed-in devices" on phone B to revoke only A.

**Flawed design:**

```text
POST /logout
  -> delete cookie on Phone B
  -> display "Laptop A logged out"
```

This only affects phone B while laptop A keeps its session/RT. Another bug is the backend wiping **all user grants** when the user picked only A, cutting off phone B too.

**Sound design:**

1. Phone B authenticates with RP/AS, performing step-up if policy requires.
2. Backend looks up **laptop A's session ID** from the registry for the verified subject/issuer.
3. Marks session A revoked.
4. Revokes RT family/grant A at AS; leaves B untouched absent account-wide compromise suspicion.
5. Sends invalidations to RP nodes and RSs per AT revocation SLO.
6. Returns "Laptop A revoked" only once committed/tracked properly.
7. Monitors access attempts from session/grant A after revocation.
8. If broad credential leakage appears, recommend global logout/credential recovery rather than silently forcing it.

**Lesson:** Remote logout is a **server-side security action** against verified sessions/grants, not a command telling a lost device to delete its own cookie.

### 28.2. Case study B — enterprise clicks "Sign out everywhere" after an incident

**Context:** Employee discovers SSO account compromise. Organization operates Orders, Reports, Support, mobile app, and API gateway.

**Flawed design:**

- Frontend calls `/logout` on Orders.
- Browser redirects to OP logout.
- System displays "Signed out of all apps".
- Reports retains its server-side session cookie, mobile app keeps refreshing RTs, RS accepts old JWT ATs.

**Sound design:**

1. Authenticate user or admin via a **trusted recovery/step-up process**.
2. Trigger an **account security operation** with explicitly enumerated issuer/tenant/clients scope.
3. Apply an account lock or logout epoch per risk policy.
4. Revoke OP SSO sessions, participating apps' RP sessions, and AS grants/RT families.
5. Use Back-Channel Logout/events for supporting RPs; handle non-supporting RPs via central state/TTLs/other coordination.
6. Ensure RSs verify state/introspection/denylists within SLO; never equate valid JWT signatures with active tokens.
7. Track pending targets and surface remaining scope exceptions.
8. Require credential resets, MFA re-enrollment, or compromised-device remediation if needed.

**Lesson:** Enterprise-wide sign-out is **distributed security orchestration** with trust contracts and measurable latency, not a single HTTP redirect.

### 28.3. Case study C — forgot to log out of a hotel TV

**Context:** User uses Device Authorization Grant to link a movie account to a hotel TV. After checking out, they select "Disconnect this TV" on their phone.

**Flawed design:** Account-security page only deletes the device label record. The TV keeps its RT and continues minting access tokens.

**Sound design:**

1. User selects the exact TV session/grant in the registry and confirms.
2. AS revokes the **grant/RT family** belonging to the TV.
3. The TV may be offline, yet every refresh post-revocation must be rejected.
4. Already-issued ATs are rejected per resource-server revocation policy.
5. Once the TV comes online, the client gets `401 invalid_token` or refresh `invalid_grant`, wiping local credentials and profile caches.
6. Account portal does not show "data deleted on TV" without TV confirmation; accurately displays "access revoked".
7. The TV includes factory-reset/session-cleanup mechanisms per platform policy.

**Lesson:** Revoking access **does not physically erase bytes on an offline device**; yet it must stop tokens from being used in the future.

## 29. Anti-patterns to avoid

| Anti-pattern | Risk | Replace with |
| --- | --- | --- |
| `localStorage.clear()` as full logout | Token copies stay with attacker/AS | Server-side revocation, local cleanup, and RS checks |
| Deleting cookie while session store stays active | Stolen cookie remains usable | Invalidate server-side session |
| "Log out one device" revokes all user RTs | Unnecessary disruption | Separate session/grant/family mappings |
| "Log out all devices" deletes only current RT | Other devices keep refreshing | Global scope/epoch + revoke grants |
| Using `email` as logout-all key | Collisions across accounts/issuers | Trusted internal user or `(iss, sub)` |
| Trusting client-supplied `user_id` to revoke | BOLA/IDOR, forced logout | Resolve identity server-side |
| Using device name/IP alone as key | Collisions, spoofing, volatility | Opaque session ID/AS grant reference |
| Removing device from UI while token family stays active | Fake remote logout | AS family/grant revocation |
| Revoking consumed RT while successor RT stays alive | Race/rotation bypass | Revoke entire intended family |
| AS refresh and revoke without shared transaction/fence | New RT issued post-revocation | Lock/CAS/version on family |
| Late refresh response saves tokens post-logout | Session resurrection | Client epoch/generation |
| Loop-based logout-all without cutoff | Misses or kills new sessions | Atomic epoch/fence + cleanup |
| Only clearing OP SSO cookie | RP/native grants/ATs remain | RP session + OAuth grant + RS revocation |
| Relying solely on front-channel iframes | Blocked by browsers/unreliable | Back-channel/central state where needed |
| Parsing Back-Channel Logout Token unverified | Attacker forces other users out | Verify issuer/signature/aud/events/jti/sid/sub |
| Accepting Logout Token as ID token | Token-type confusion | Separate validation pipelines |
| Treating OP `sid` as local HTTP cookie ID | Mapping errors | Map verified OP sid → RP sessions |
| Assuming RT revocation kills JWT ATs immediately | Offline RS still permits them | TTL/state checks/revocation SLO |
| Global logout ignoring WebSockets | Existing connections keep running | Close/re-auth continuous channels |
| Stateless JWT cookies without revocation state | Old cookies valid until `exp` | Epoch/denylist/state lookup |
| Changing `session_id` client-side on logout | Attacker still uses old ID | Server invalidation |
| GET /logout causing arbitrary side effects | Logout CSRF | POST + CSRF/Origin guards |
| Taking trusted OP end-session URI from untrusted query | Open redirect/credential leak | Metadata/registered redirect URIs |
| Putting ID token hint/RT in third-party URLs | Credential/PII exposure | Strict endpoint/redirect handling |
| Embedding OAuth client secret in SPA for revoke | Public secret exposure | Public-client flows or BFF |
| Reporting "logged out everywhere" on AS timeout | False claim on remote state | Track pending/partial + retries |
| Not restricting revoke permissions by tenant | Cross-tenant forced logout | AuthZ and tenant isolation |
| Retrying revoked RT on API 401 after logout | Loops/reuse incidents | Stop, clear tokens, re-auth |
| Unaudited revoke actions | Hard to investigate compromise | Privacy-minimized security audits |
| Logging RT/AT/cookies on logout errors | Credential theft | Redaction/minimal logging |
| Global logout wiping pending security audits | Breaks forensics/replay protection | Durable events and retention |
| Relying on User-Agent/IP to claim "my session" | Caller can spoof | Verified session ownership |
| Logout all devices silently disabling account | Wrong UX/policy | Separate logout-all from account lock |
| Assuming every RP supports OP logout without registration | Interoperability assumptions | Capability detection/contract tests |
| Treating CSRF logout as harmless | Forced logout/session confusion | Explicit CSRF threat model |
| Assuming HttpOnly cookies stop all XSS | XSS still calls APIs via session | CSP/output encoding + server protections |

## 30. Test matrix: single device vs. all devices?

Assumptions:

- Primary OP/AS: `https://login.example.com`, trusted OAuth issuer profile.
- RP client: `orders-web` with BFF server-side sessions.
- User A: internal user from verified `(iss, sub)`.
- Sessions: `A-laptop` (S1/F1), `A-phone` (S2/F2), `A-TV` (S3/F3).
- User B has S4/F4; another tenant has isolated data.
- Orders API checks access token audience/scope and current authorization.
- AS supports RFC 7009; OP logout features are tested only when registered/supported.
- "Logout all" defaults here to **all sessions of user A in Orders**, unless cases explicitly specify OP/cross-app.

### 30.1. Subject verification, permissions, and scope

| # | Scenario | Expected result |
| --- | --- | --- |
| 1 | User A logs out current session S1 | S1 invalid, S2/S3 stay active per scope |
| 2 | User A remotely revokes S3 | S3/F3 revoked, S1/S2 unaffected |
| 3 | User A logs out all Orders sessions | S1/S2/S3 revoked; B/S4 unaffected |
| 4 | User A tries revoking B's session ID | Rejected, leaks no existence |
| 5 | User A passes `sub=userB` in body | Backend ignores/guards, never revokes B |
| 6 | User A selects out-of-authority tenant target | Rejected |
| 7 | Properly scoped admin revokes another user's session | Permitted after authZ, audited properly |
| 8 | Tenant Alpha admin tries revoking tenant Beta | Rejected |
| 9 | Non-existent opaque session ID | Non-disclosing/idempotent policy, never lists users |
| 10 | Already-revoked session revoked again | Idempotent, never revives |
| 11 | Two issuers share identical `sub` | Never merges two identities |
| 12 | Identical email across two OPs | Never cross-links/revokes |
| 13 | One laptop has two browser profiles | Revokes per session scope, never assumes single hardware |
| 14 | Single-device logout on browser with 3 tabs sharing cookie | All 3 tabs lose server-side session |
| 15 | Logout all performed on Orders only | Reporting RP keeps session if out of scope |
| 16 | Explicit global enterprise logout requested | All integrated targets handled per contract |
| 17 | Client instance unauthorized for global revoke API | Rejected |
| 18 | Client-entered device label matches another device | Does not hit wrong target on revoke |
| 19 | Revoked session remains in audit list per retention | Displays revoked status, not active |
| 20 | User only requests current-session logout | Does not lock whole account |

### 30.2. RP/OP OIDC logout profiles

| # | Scenario | Expected result |
| --- | --- | --- |
| 21 | RP cookie deleted while DB session active | Test exposes stale server session; must invalidate |
| 22 | Server invalidates RP session, OP SSO remains | UI specifies app logout; never claims OP logout |
| 23 | RP-Initiated Logout to trusted end-session endpoint | OP processes per registration/profile |
| 24 | `post_logout_redirect_uri` differs from registration | OP rejects/skips redirect per policy |
| 25 | RP gets logout endpoint from untrusted URL | Never sends user to attacker origin |
| 26 | Front-Channel Logout runs in browser blocking third-party cookies | Never treats propagation as guaranteed |
| 27 | Back-Channel Logout Token invalid signature | RP rejects |
| 28 | Back-Channel Logout Token wrong `iss` | RP rejects |
| 29 | Logout Token `aud` for another client | RP rejects |
| 30 | Logout Token `events` missing logout event | RP rejects |
| 31 | Logout Token contains `nonce` violating profile | RP rejects |
| 32 | Logout Token missing both `sub` and `sid` | RP rejects |
| 33 | Logout Token `jti` replay | Idempotent/rejected per replay policy |
| 34 | Logout Token with verified `sid=S_OP1` only | Revokes RP sessions mapped to that OP session |
| 35 | Logout Token with verified `sub=userA` only | Revokes relevant RP subject sessions per profile |
| 36 | OP `sid` confused with local session cookie ID | Test catches mapping bug |
| 37 | Back-channel event arrives while RP is down | Durable retry/alert, never claims full system done |
| 38 | Front- and Back-Channel Logout both hit RP | Idempotent, creates/restores no session |
| 39 | OP SSO logged out while native RT remains unrevoked | Test highlights scope gap |
| 40 | OIDC ID token sent to call Orders API | Orders API rejects token type/audience |

### 30.3. OAuth grants, RT rotation, and ATs

| # | Scenario | Expected result |
| --- | --- | --- |
| 41 | RFC 7009 POST S1 RT with valid client auth | AS revokes RT/family per policy |
| 42 | Revoke non-existent RT | HTTP 200; does not disclose existence |
| 43 | Revoke expired RT | HTTP 200 per RFC 7009 |
| 44 | Wrong revocation client secret | AS rejects caller, never assumes RT revoked |
| 45 | Public client embeds fixed secret in JS | Test flags flawed client auth model |
| 46 | Client A sends Client B's RT | Denies cross-client revoke/leaks no owner |
| 47 | Wrong `token_type_hint` | AS does not trust hint as proof |
| 48 | RT family F1 has RT0→RT1→RT2 | Revoking F1 blocks RT2 and successors |
| 49 | Revoking consumed RT0 of family F1 | Family mapping still revokes right scope |
| 50 | Revoke F1 while F2 belongs to another device | F2 stays active under single-device scope |
| 51 | Logout all Orders | F1/F2/F3 stop issuing RT successors |
| 52 | Reuse consumed RT after logout | AS rejects; security signal per policy |
| 53 | Revoked RT calls /token | `invalid_grant` or matching error |
| 54 | Old JWT AT unexpired after RT revocation | RS behavior matches security SLO, never assumes auto-invalid |
| 55 | Opaque AT introspection after AS revoke | `active:false` per grant/revocation policy |
| 56 | RS caches `active:true` longer than revoke SLO | Test fails; needs invalidation/TTL |
| 57 | AT with wrong issuer | RS rejects |
| 58 | AT right issuer yet wrong Orders audience | RS rejects |
| 59 | AT right scope yet user lacks permission on order 42 | RS rejects |
| 60 | RT sent to Orders API instead of AT | RS rejects token-type confusion |

### 30.4. Races, new sessions, caches, and distributed systems

| # | Scenario | Expected result |
| --- | --- | --- |
| 61 | Refresh RT5 commits **before** revoke | Revokes family containing RT6 |
| 62 | Revoke family commits **before** refresh | Subsequent refresh rejected |
| 63 | AS node B reads stale replica post-revoke | Never mints successor violating authoritative state |
| 64 | Two tabs refresh same RT | Client single-flight; AS reuse detection per policy |
| 65 | Late refresh response after logout | Client discards response, never revives session |
| 66 | Background client refresh job runs post-logout | Job stops/fails to refresh |
| 67 | Logout all bumps epoch while RP session cache stale | Middleware blocks within SLO |
| 68 | User re-logs in after logout-all cutoff | New session gets valid epoch, unaffected by old events |
| 69 | Account locked while attacker starts new login | New login blocked per account lock policy |
| 70 | Duplicate revocation event hits two pods | Idempotent; never flips state |
| 71 | Out-of-order revocation event arrives | Never decrements epoch or reactivates session |
| 72 | Event broker outage after DB commit | Durable outbox retries, security state preserved |
| 73 | RP server down while AS revoked | Old session cannot bypass policy on recovery |
| 74 | AS 503 during user local logout | Local session ends; remote outcome pending/unknown |
| 75 | AS response lost after successful revoke | Safe retry per RFC 7009 |
| 76 | RT refresh response lost | Never infinitely retries consumed RT |
| 77 | Open WebSocket during user logout all | Closed/revalidated within security SLO |
| 78 | SSE/subscription running post-revocation | Stops pushing unauthorized data |
| 79 | Long-running export job on revoked session | Paused/cancelled/revalidated per policy |
| 80 | Unexpired JWT-signed RP session cookie post-logout | Rejected by state/epoch/denylist checks |

### 30.5. Endpoint security and privacy

| # | Scenario | Expected result |
| --- | --- | --- |
| 81 | Cross-site GET triggers /logout | Does not log out user unexpectedly |
| 82 | POST /logout missing CSRF token in cookie-auth app | Rejected per CSRF policy |
| 83 | Misconfigured SameSite cookie | Caught by security review |
| 84 | Attacker embeds user B's session ID in URL | Never revokes B |
| 85 | User without step-up calls sensitive logout-all | Prompts step-up per policy |
| 86 | Session has fresh ID token `iat` yet stale `auth_time` | Not treated as recent authentication |
| 87 | Return-to URL points to attacker domain | No open redirect |
| 88 | OP logout event with unverified signature | RP rejects |
| 89 | Session list leaks another user's IP/location | Privacy/authZ test fails |
| 90 | Raw RT/AT/cookie logged on logout failure | Test fails; must redact |
| 91 | Spoofed device label "CEO Laptop" | Never treated as proof of ownership |
| 92 | API response says "user B's session exists" | Information disclosure test fails |
| 93 | Logout-all lacks rate limiting/abuse monitoring | Caught by security review |
| 94 | XSS captures RT copy before logout | RT blocked by AS after revocation |
| 95 | DPoP-bound AT yet RS skips proof on cache hit | RS rejects/verifies proof on every request |
| 96 | mTLS-bound AT presented with wrong cert | RS rejects |
| 97 | Client secret embedded in SPA for revoke | Flagged as secret exposure |
| 98 | Browser deletes cookie while attacker keeps stolen cookie | Backend session invalidation rejects |
| 99 | Offline TV after remote revocation | AT/RT rejected on reconnect per SLO |
| 100 | "Logout all" UI reports complete while 2 RPs pending | Test fails or UI clearly shows partial status |

### 30.6. End-to-end integration test

A combined test:

```text
T0  User A logs in on laptop, phone, TV.
T1  Verify S1/F1, S2/F2, S3/F3 active.
T2  User remotely revokes TV S3:
      - S3 loses RP session rights
      - RT family F3 cannot mint new AT
      - S1/F1, S2/F2 remain active
      - AT S3 rejected by RS within policy SLO
T3  User selects logout all Orders:
      - account/client logout epoch increments
      - old S1/S2 rejected by middleware
      - F1/F2 cannot refresh
      - existing ATs rejected by RS per SLO
T4  User logs in freshly after cutoff:
      - new session/grant gets new epoch
      - not accidentally killed by late logout events
T5  Replay old RP cookies/RTs/ATs:
      - rejected per policy
```

Run across **multiple pods/regions**, not just one mocked instance. For OIDC global/enterprise logout, include other RPs and OP Back-Channel Logout delivery tests.

## 31. Self-check questions

### Q1: Does logging out of the current browser end the SSO session at the OP?

**Not automatically.** RP local sessions and OP SSO sessions are distinct. RP-Initiated Logout or a supported OP logout mechanism may be needed to end the OP session.

### Q2: Does revoking one device's refresh token log out all devices?

**Depends on scope.** If each device has its own grant/family, revoking one family targets only that device. "Logout all" must handle all sessions/grants in the defined scope.

### Q3: Why is a server-side session registry needed?

To accurately track owner, client, issuer, tenant, device/session scope, and grant/token families; supporting remote revocation, auditing, and independence from local browser cookies.

### Q4: Can Back-Channel Logout replace RFC 7009?

**Not by default.** Back-Channel Logout lets the OP ask RPs to end sessions; RFC 7009 revokes OAuth tokens/grants. The two protocols have different objectives and must be coordinated per architecture.

### Q5: Is a Logout Token with `sid` but no `sub` valid?

In the Back-Channel Logout profile, the token must contain at least one of `sub` or `sid`. The RP must fully validate issuer/aud/signature/events/jti/timestamps and locate sessions via verified `sid`, rather than reading raw `sid` strings.

### Q6: Does logging out of all devices guarantee nobody can use old JWT ATs?

No, unless the RS enforces **AT state/revocation checks or TTL/cache/SLOs** tight enough to block them. JWT signatures can remain valid until `exp`.

### Q7: Why must logout defend against CSRF?

Because logout/revocation is a **state-changing** action; attackers could force users out or induce account/session confusion if side-effecting endpoints lack protection.

### Q8: If a phone is lost and offline, does remote revocation work?

It can sever **token usability at the AS/RS** without waiting for the phone to come online. It does not mean data/token bytes are immediately wiped from the phone's storage.

### Q9: Should a logout-all button allow subsequent logins?

Depends on **cutoff policy**: ordinary logout-all typically permits new sessions after cutoff, whereas account lock/suspension must block new logins until unlocked/stepped up.

### Q10: If the AS returns 503 after a revoke request, what should the app communicate?

Local RP logout may have finished, yet remote revocation **is unconfirmed**. Retry/monitoring is needed, accurately displaying pending/partial status if the product has tracking workflows.

## 32. Pre-deployment checklist

1. **Scope:** Are "one device", "all devices of app", and "all apps via OP" clearly defined and displayed?
2. **Principal:** Is user mapping based on verified `(iss, sub)`/internal IDs rather than client-supplied emails?
3. **Device identity:** Are session IDs/grant refs opaque rather than relying on IP/User-Agent/device labels as proof?
4. **Ownership:** Do session revoke APIs enforce user/admin/tenant ownership and prevent IDOR?
5. **Step-up:** Do sensitive logout-all actions require recent authentication/assurance per risk?
6. **CSRF:** Do cookie-authenticated endpoints have proper POST/CSRF/Origin guards?
7. **Cookies:** Are Secure/HttpOnly/SameSite, server invalidation, and exact Path/Domain used when expiring cookies?
8. **Session fixation:** Are session IDs rotated after login/privilege changes, and old IDs rejected post-logout?
9. **Registry:** Does the session store map RP sessions → AS grants/RT families accurately?
10. **One-device scope:** Does revoking session A leave B/C untouched per policy?
11. **Global scope:** Does logout-all use an authoritative cutoff/epoch, handling concurrently created sessions?
12. **RT family:** Does the AS revoke the current RT and successors even if the request sent a consumed stale RT?
13. **Refresh race:** Do refresh/revoke share atomic family state across all AS nodes?
14. **Client race:** Do late refresh responses avoid saving RT/ATs and reviving logged-out sessions?
15. **OAuth revoke:** RFC 7009 POST form `token`; client authentication matches registration?
16. **AS errors:** Are 200 vs. caller auth failures/5xx handled distinctly without assuming token existence was confirmed?
17. **OIDC OP:** Is RP-Initiated Logout needed? Are endpoints and redirects trusted?
18. **OIDC notifications:** Are Front-/Back-Channel Logout used only when supported, with delivery/retries meeting SLO?
19. **Logout Token:** JOSE validation + iss/aud/iat/jti/events/sid-or-sub, rejecting `nonce`?
20. **Session mapping:** Is OP `sid` never confused with RP local session IDs?
21. **Existing ATs:** Are JWT/opaque AT revocation/TTL/introspection behaviors handled properly?
22. **RS audience:** Does Orders API accept only access tokens with right issuer/audience/scope, never ID/RTs?
23. **PoP:** Are DPoP/mTLS proofs verified on every request when token-bound?
24. **Caches:** Do RP session epochs, AS families, and RS introspection caches stay within SLO?
25. **Long-lived connections:** Are WebSockets/SSE/jobs closed/revalidated on revocation?
26. **Outbox:** Does global logout handle partial failures, durable events, retries, and idempotency?
27. **New logins:** Are new sessions post-cutoff protected from accidental revocation by late events?
28. **Account lock:** Is logout-all separated from disabling/locking accounts?
29. **Multi-issuer:** Never promise cross-IdP sign-out without a federation/orchestration contract?
30. **Shared devices:** Do TV/native apps clear local data, with remote revocation independent of online pushes?
31. **Privacy:** Do device lists/audits avoid leaking PII, location, or raw tokens/cookies?
32. **Monitoring:** Are revoked-session acceptance and revoke-to-deny latency measured against SLOs?
33. **UX:** Are local/AS/RS/OP statuses communicated accurately without false completion claims?
34. **Tests:** Was the 100-case matrix executed across multiple tabs, devices, pods, AS/RS regions, and OP profiles?

## 33. Conclusion

**Single-device logout** is a narrowly scoped operation: pinpoint the exact **RP session/device installation, OAuth grant, and refresh-token family** of one session and revoke them at authoritative components without accidentally cutting other sessions.

**All-device logout** is broader, requiring you to define what "all" covers—**application, client, issuer, tenant, or entire SSO ecosystem**. A reliable design normally uses an **authoritative session registry, account/client logout epochs, AS-side grant/RT family revocation, and cache/event propagation**. It must guard against refresh/logout races and distinguish fresh logins after cutoff from revoked old sessions.

OIDC provides **RP-Initiated, Front-Channel, and Back-Channel Logout** to coordinate **OP ↔ RP** sessions, while OAuth RFC 7009 revokes **tokens/grants**. These protocols **do not replace one another**. Issued access tokens—especially **offline JWTs**—require dedicated TTL/introspection/denylist/revocation policies at resource servers if rapid access cut-off is required.

Ultimately, secure logout is not merely a UI change: it is an **authenticated, authorized, appropriately atomic security state transition with measurable effective latency and auditable outcomes**. The system must report exact scope and completion status to users while protecting tokens from theft and replay.

## Standards for further reading

- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, `token`/`token_type_hint`, idempotent HTTP 200, and related token effects.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** OAuth roles, grants, access/refresh tokens, client authentication.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh-token replay protection, rotation, sender-constraining, and token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active status, AS/RS trust boundaries, and revocation visibility.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting access tokens, token theft, and resource-server error handling.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** trusted issuer/endpoints and discovery.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access-token claims/profile/audience.
- **RFC 7519 — JSON Web Token (JWT):** `iss`/`sub`/`aud`/`exp` and NumericDate.
- **RFC 8725 — JSON Web Token Best Current Practices:** preventing JWT algorithm confusion and cross-JWT confusion.
- **RFC 9449 — OAuth 2.0 DPoP:** sender-constrained access/refresh tokens and replay defense.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client certs and proof binding.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** input-constrained device logins and token lifecycle.
- **OpenID Connect Core 1.0:** ID token, OP/RP authentication model, `sid` in session profiles.
- **OpenID Connect RP-Initiated Logout 1.0:** end-session endpoint, hints, and post-logout redirect semantics.
- **OpenID Connect Front-Channel Logout 1.0:** browser-mediated OP-to-RP logout notifications.
- **OpenID Connect Back-Channel Logout 1.0:** Logout Token, `sid`/`sub`, event JWT validation, and RP session invalidation.
- **OWASP Session Management Cheat Sheet:** session fixation, cookie management, expiration, and server-side logout.
- **OWASP OAuth2 Cheat Sheet / CSRF Prevention Cheat Sheet / Secrets Management Cheat Sheet:** OAuth token handling, CSRF, secure storage, and revocation.
