# Incremental Authorization: Granting Permissions Step by Step on Demand

A task management application offers a "Sign in with organization account" button. At sign-in, the app only needs to know who the user is, so it requests `openid profile`. Days later, the user clicks "Connect calendar"; only then does the app request `calendar:read`. When the user actively clicks "Create meeting from task", the app finally needs `calendar:write`. Rather than demanding a huge bundle of permissions on the first screen, the app **requests extra permissions right at the moment the user needs the feature**.

That is **incremental authorization** (*progressive permission elevation* or *step-by-step authorization*). The idea is to **start with minimal permissions**, then open a new authorization request when an action requires extra rights. The authorization server (AS) verifies client, user, grant, scope, resource, and policy; if needed, it displays consent for the user to decide. The outcome can be a new token, an updated grant, or a denied request.

This topic belongs to the **Consent** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The lesson connects OAuth 2.0/OIDC with trust models, JWT/opaque tokens, access/refresh tokens, issuer, audience, scope, issuance, verification, storage, revocation, and defending against stolen or replayed tokens.

> **Core Principle:** **A user consenting once does not mean the client holds all rights forever.** Additional permissions must go through a fresh authorization decision or permitted grant policy; *requested* scopes, *consented* scopes, *token-granted* scopes, and actual resource permissions are distinct concepts.

## 1. Distinguishing Incremental Authorization, Consent, and Scope

In OAuth 2.0:

- **Authorization** is the decision allowing a client to access resources under a grant and AS/resource-owner policies.
- **Consent** is the user's action or state approving a data-sharing or operation request when policy requires a user decision.
- **Scope** is a representation of requested/granted access breadth; scope string meanings are agreed upon between the AS and resource server (RS).
- **Access token** is the credential presented to the RS to verify appropriate permissions; tokens carry their own audience, scope, lifetime, type, and state.
- **Incremental authorization** is the strategy of **requesting permissions per feature need**, typically via consecutive authorization requests with extra scopes/resources.

**This is not a standalone OAuth grant type named `incremental_authorization`.** OAuth 2.0 provides building blocks like the authorization code flow, scopes, and grants; the AS/OP and product decide whether to persist consent, merge granted permissions, or let subsequent authorizations expand a grant.

### 1.1. Example of Three Requests

| Moment | What Does the User Do? | Permissions App Needs | New Request? |
| --- | --- | --- | --- |
| First time | Sign in and view task board | `openid profile` | Initial OIDC Authentication Request |
| Later | Click "View calendar" | `calendar:read` | New authorization request if no suitable grant/token exists |
| When needed | Click "Create event" | `calendar:write` | Permission-expansion request; subject/resource checked |

On the third request, **never assume `calendar:write` was already granted just because `calendar:read` was granted earlier**. Write rights may require different consent, policy, or be denied by the AS/RS.

### 1.2. Incremental Authorization Differs from Progressive Profiling

**Progressive profiling** usually means collecting additional *profile attributes* over time, e.g., asking for a phone number or address. **Incremental authorization** means requesting **additional access permissions**, such as reading a calendar, creating events, or exporting reports.

Both may appear in similar UX flows yet are not equivalent: requesting `email` retrieves an OIDC claim; requesting `calendar:write` grants an API write capability. An app must never disguise a sensitive permission request inside a "profile update" consent prompt.

### 1.3. Incremental Authorization Differs from Step-Up Authentication

**Step-up authentication** requires proving identity at a **higher or fresher assurance level**, e.g., reauthenticating or completing MFA, often tied to `max_age`, `auth_time`, `acr`, `amr` in OIDC.

**Incremental authorization** requests **new permissions** like `payments:write`. A sensitive operation may require **both**: strong/fresh user authentication **and** the proper client scope/grant. Passing MFA **does not grant** `payments:write`; consenting to a scope **does not prove** recent MFA.

## 2. Trust Model and Roles

| Role | Responsibility in Permission Elevation |
| --- | --- |
| **Resource owner / End-User** | Approves or denies requests within rights they genuinely hold, per policy |
| **Client / Relying Party (RP)** | Detects feature needing extra rights; initiates authorization request with right scope, resource, client, and session |
| **Authorization Server (AS) / OpenID Provider (OP)** | Verifies registration, grant, user, consent, policy; issues tokens without exceeding bounds |
| **Resource Server (RS)** | Validates token issuer/audience/type/time/scope and authorization on actual resources |

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client Application
    participant B as Browser
    participant AS as Authorization Server / OP
    participant RS as calendar-api

    U->>C: Sign in, not using calendar yet
    C->>AS: OIDC code + PKCE: scope=openid profile
    AS-->>C: Tokens and ID token per grant
    C-->>U: Display task board
    U->>C: Click "View calendar"
    C->>C: Check existing rights by audience/scope/expiry
    C-->>B: Redirect /authorize asking calendar:read + state + PKCE
    B->>AS: New authorization request
    AS->>AS: Validate client, user, scope, resource, policy
    AS->>U: Show consent if needed
    U-->>AS: Allow or Deny
    alt Allowed
        AS-->>B: Authorization code + state
        B->>C: Callback
        C->>AS: Exchange code + code_verifier
        AS-->>C: New access token for calendar-api
        C->>RS: GET /events + access token
        RS->>RS: Verify token and event read rights
        RS-->>C: Permitted data
    else Denied
        AS-->>B: error=access_denied + state
        B->>C: Error callback
        C-->>U: Keep calendar feature off, retain prior features
    end
```

**Never pass client-declared scopes to the RS inside an arbitrary privileged header.** The RS must rely on a **verified access token**, introspection, or trusted authorization context plus actual resource permissions. A token issued for `tasks-api` is not valid at `calendar-api` merely because they share an issuer.

## 3. Why Authorize Incrementally?

### 3.1. Least Privilege from the Start

If at initial login an application requests:

```text
openid profile email calendar:read calendar:write
contacts:read drive:write payments:write
```

when the user only wants to view a task board, the user must make a sweeping decision before seeing product value. Unnecessary permissions also widen the **blast radius** if access tokens, refresh tokens, clients, or partner systems are compromised.

With incremental authorization, the client can ask:

```text
At login:          openid profile
When viewing cal:  calendar:read
When creating evt: calendar:write
```

Never assume `calendar:write` implies `calendar:read`, unless API scope semantics explicitly define it that way.

### 3.2. Consent Is Clearer When Tied to an Action

A consent prompt appearing right when the user clicks "Create event" provides far clearer context than asking "Allow editing calendar?" during initial sign-in before the user understands why. The AS/RP should state **who is asking, which data is shared, which actions may occur, and how to disconnect**.

### 3.3. Better Permission Governance and Revocation

Separating scopes and audiences by feature helps:

- Track which data categories were granted to each client/user.
- Revoke one permission without necessarily tearing down the whole login session.
- Restrict new tokens strictly to the needed RS.
- Separate everyday features from rarely needed privileges.
- Re-evaluate sensitive permissions or require fresh consent per policy.

**Limitation:** incremental authorization does not erase data the client already downloaded. **Token revocation** and **handling previously disclosed data** are separate problems.

## 4. Five Permission Sets to Keep Separate

A common architectural bug is stuffing everything into one `scopes` variable. In practice, separate:

1. **Requested scopes:** what the client *asks for* in the current authorization request.
2. **Registered/allowed scopes:** what the AS permits the client registration to request.
3. **User/subject entitlements:** what the user or service principal **is actually authorized to do** in the business system.
4. **Consented/approved scopes:** scopes approved by the resource owner or policy for the client/grant in a specific context.
5. **Token granted scopes:** scopes **actually present in the access token** or introspection response targeting a specific RS.

Example:

```text
Client requested:        calendar:read calendar:write
Registered allowed:      calendar:read calendar:write
User entitled:           calendar:read calendar:write
Approved in this step:   calendar:read
Access token issued:     calendar:read
```

**`calendar:write` must not appear in the output token** despite the client requesting both, because write permission was not approved under policy. If the AS does not support subset issuance, it can deny or follow its contract; the client **must never assume** all requested scopes were granted.

### 4.1. Illustrative Permission-Bounding Model

```text
GrantEligibleScopes =
    RequestedScopes
    ∩ ClientAllowedScopes
    ∩ SubjectAllowedScopes
    ∩ ResourcePolicyScopes
    ∩ ApprovedScopesOrPolicyExemptions

GrantedScopes ⊆ GrantEligibleScopes
```

This is a **teaching model**, not a mandatory standard algorithm for all ASs: scopes may be mapped, resource-dependent, action-based, or governed by consent versions, delegation, or other policies. When requests omit `scope`, the AS may apply defaults. What stays invariant is that the AS **never grants effective permissions beyond what the client, principal, and resource policy allow**.

### 4.2. Consented Permissions Do Not Always Equal the Current Token's Scopes

A client may have been granted `calendar:read` previously, while a new request asks only for `calendar:write`. After the second step:

- **Consent/grant record** may hold both scopes **if the AS supports cumulative persistence per policy**.
- **New access token** may contain only `calendar:write` since that was requested/issued for the current flow.
- **Old access token** contains only `calendar:read` with its own expiration.
- **Existing refresh token** carries the permissions authorized for its associated grant, never auto-expanding to cover every new consent.

**Never assume "cumulative consent" means every subsequent token holds the union of all previously approved scopes.** Core OAuth does not mandate how scopes merge across authorization transactions; read the exact AS/OP contract.

## 5. A Complete Incremental Authorization Flow

Suppose RP `planner-web` initially signs users in via OP `https://login.example.test` and later connects `calendar-api`.

### 5.1. Step 1: Minimal Sign-In

The RP generates a random transaction and sends the browser to the OP:

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20profile&state=<state-A>&nonce=<nonce-A>&code_challenge=<challenge-A>&code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

Illustrative URL; placeholders must be randomly generated and properly URL-encoded. The RP:

- Stores `state-A`, `nonce-A`, and `code_verifier-A` in a session-bound authorization transaction.
- Verifies callback `state`/issuer and exchanges the authorization code using `code_verifier-A`.
- Verifies the **ID token** for issuer, `aud=planner-web`, signature, `exp`, `nonce` if sent, and OIDC rules.
- Establishes a login session solely for the verified subject, never assuming `calendar:read` yet.

**The OP's ID token logs the user into the RP; it must never be presented as a `calendar-api` access token.**

### 5.2. Step 2: User Actively Chooses to Connect Calendar

When the user clicks "Connect calendar", the RP checks whether it already holds a **valid calendar-targeted access token** with scope `calendar:read`. If not, it starts a new authorization request:

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20calendar%3Aread&resource=https%3A%2F%2Fapi.example.test%2Fcalendar&state=<state-B>&nonce=<nonce-B>&code_challenge=<challenge-B>&code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

The `resource` parameter follows **RFC 8707 Resource Indicators** **where supported by the OP/AS**; the actual value must be accepted by the AS and mapped to the `calendar-api` audience per contract. Not every OP supports this parameter, and `resource` must never point to arbitrary URLs to receive tokens.

**`state-B`, `nonce-B`, and PKCE challenge B are fresh values for a new transaction**; never reuse A's values. The RP can request `openid` to receive an ID token confirming the current user during privilege elevation. If a flow omits OIDC, another strong mechanism is required to bind the grant/token to the exact logged-in user.

### 5.3. Step 3: OP Evaluates and Shows Consent If Needed

The OP checks:

1. `client_id` belongs to a trusted registration and `redirect_uri` matches.
2. Client is permitted `authorization_code`, PKCE, requested scopes, and resource.
3. User is authenticated and is genuinely an authorized resource owner within policy bounds.
4. Whether prior consent remains valid or new permissions need an approval screen.
5. Whether granted scopes or authorization details exceed user/AS/resource policy.
6. Whether fresher authentication assurance (`max_age`/`acr`) or separate transaction confirmation is required.

If consent is needed, the UI should clarify that **Planner wants to read your calendar**, not "allow all data". If the user denies, the OP returns an appropriate error; the RP **keeps the calendar feature off**.

### 5.4. Step 4: Exchange Code and Verify New Token

If approved, the OP redirects to the callback:

```http
HTTP/1.1 302 Found
Location: https://planner.example.test/oidc/callback?code=<code-B>&state=<state-B>
Cache-Control: no-store
```

The RP verifies state/issuer B and sends code B with `code_verifier-B` strictly to **OP B's configured token endpoint**. Illustrative token response:

```json
{
  "access_token": "<access-token-for-calendar-api>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "calendar:read",
  "id_token": "<signed-oidc-id-token>"
}
```

The AS may issue a `refresh_token` per policy, though it is **not mandatory**. If an ID token is returned, the RP validates it and **matches `(iss, sub)` against the currently logged-in subject**, preventing an account switch at the OP during consent from misassigning tokens into the old session.

The `calendar:read` token must have audience/resource binding for `calendar-api`. The client must not call `payments-api` with it or locally append `calendar:write` in metadata.

### 5.5. Step 5: Use Only Actually Granted Permissions

```http
GET /events HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-for-calendar-api>
```

`calendar-api` verifies issuer, audience, lifetime, scope, and each event's owner/tenant. If the user lacks permission to view a shared calendar, scope `calendar:read` **does not magically grant them read access**.

### 5.6. Step 6: Request Write Permission When Needed

When the user clicks "Create event", the client requests `calendar:write` in a **new authorization transaction**, optionally requesting `calendar:read calendar:write` if a new token should carry both scopes and the AS permits it.

If the user denies write permission, the RP can still **retain calendar reading** within valid read tokens/grants. Never destroy the user's current login just because an expansion request was denied, unless product policy dictates it with proper CSRF protection.

## 6. Does Incremental Consent Always Accumulate Permissions?

**There is no universal rule forcing every AS to merge scopes automatically.** Common implementation models include:

| Model | How Does the AS Store/Issue Permissions? | What Clients Must Note |
| --- | --- | --- |
| **Cumulative consent** | User approved A, then B; AS may remember A+B in consent/grant context | New token might still hold only requested scopes or a subset |
| **Per-request grant** | Each authorization request creates or updates a grant per contract | Never assume old tokens/refresh grants automatically widen |
| **Resource-specific grant** | Permissions partitioned by RS/resource and client/user | Token A for RS1 cannot call RS2 |
| **Time-bounded consent** | Consent expires or requires periodic reconfirmation for sensitive rights | Active consent record does not mean permanent validity |
| **Policy-exempt first-party** | OP may omit consent UI in permitted contexts | Still must enforce scope, user, resource, and authorization checks |

Many vendors offer **provider-specific** parameters/SDK flags to request accumulated scopes. **Never treat a vendor parameter like `include_granted_scopes` as standard across every OAuth 2.0/OIDC server.** Switching providers can change scope-merging and refresh-token behavior.

### 6.1. Examples That Must Never Be Inferred

```text
Grant/consent A:
    calendar:read
Token A:
    scope=calendar:read

Request B:
    scope=calendar:write
Token B:
    scope=calendar:write

Wrong:
    "Token B definitely includes calendar:read calendar:write"
    "Refresh token from A definitely refreshes into calendar:write"
    "Write definitely implies Read"
```

To hold a token covering both read and write, the client must **request the appropriate scopes and inspect the actually granted scopes**, or hold separate tokens if the AS/RS allows. **Never splice raw JWTs**, nor alter `scope`/`aud` and re-sign locally.

### 6.2. Previously Granted Consent Might Have Been Revoked

If the user granted `calendar:read` earlier yet disconnected it, the AS must not reuse the old consent as active. When the user re-enables the feature, evaluate the **latest grant/consent state**, requiring fresh approval if needed.

## 7. `prompt=consent` in OpenID Connect

OIDC defines the `prompt` parameter; among its values:

- `prompt=consent` asks the OP to present the consent mechanism per OIDC semantics.
- `prompt=login` asks for reauthentication per profile.
- `prompt=none` asks for no UI; if unable to complete, the OP returns errors like `login_required` or `consent_required`.

Example in a new Authentication Request:

```text
response_type=code
scope=openid calendar:write
prompt=consent
state=<new-state>
nonce=<new-nonce>
code_challenge=<new-challenge>
code_challenge_method=S256
```

**`prompt=consent` does not automatically grant scopes.** The OP still checks client registration, user permissions, grants, and resource policies; users may still deny. Not every non-OIDC OAuth authorization server understands `prompt`. Never use `prompt=consent` as an "unlock code" bypassing authorization logic.

### 7.1. Is `prompt=consent` Required for Every Permission Increase?

**Not necessarily.** Upon seeing a new scope, the OP may detect it has not been approved and display consent per policy even without `prompt=consent`. Conversely, an OP might skip UI for an already-valid grant under policy.

Clients should **distinguish wanting consent UI from wanting an additional scope**, as they are not equivalent. To force explicit confirmation of a high-stakes operation, you may need dedicated **transaction authorization** or step-up authentication rather than just sending `prompt=consent`.

### 7.2. `prompt=none` When Requesting Extra Scopes

If a client tries requesting `calendar:write` silently with `prompt=none` while the OP requires user consent, the OP must not assume agreement; it returns `consent_required` or an appropriate OIDC code. The RP should transition to a **user-initiated** interactive flow rather than looping silent authorizations forever.

**Silent authorization also depends on browser cookies and anti-tracking rules**; browsers blocking third-party cookies do not permit clients to drop state, CSRF protections, or bypass OP consent.

## 8. Additional Scopes Differ from Authentication Assurance Requirements

An app may encounter three distinct requirements:

| Requirement | Related Mechanism | What Must Be Checked |
| --- | --- | --- |
| "Allow reading calendar" | Scope `calendar:read`, consent/grant | Access token scope and audience, RS authorization |
| "Allow creating events" | Scope `calendar:write`, new consent/grant | Actually granted write rights, object policy |
| "Reauthenticate before paying" | OIDC `max_age`, `prompt=login`, `acr_values`, or step-up profile | `auth_time`, `acr`/`amr`, actual assurance policy |

**Step-up authentication creates no new scopes**, and **incremental consent raises no `acr`**.

### 8.1. Combining Both Policies

A refund operation may require:

```text
access_token.scope contains "payments:refund"
AND access_token.aud == "payments-api"
AND user.role permits refund
AND resource.owner/tenant/limit policy passes
AND current authentication assurance meets step-up policy
```

The client may need an authorization request asking for `payments:refund` alongside fresh authentication using `max_age`/`acr_values`. The OP/AS protects consent while the RS checks permissions on the real transaction. Never let frontends assert `mfa=true` or `consented=true` as self-declared proof.

### 8.2. `insufficient_scope` Errors at the Resource Server

An RS using bearer tokens may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="calendar:write"
```

This is a **missing-permission signal**, not permission for the client to immediately acquire the scope. The client can use it **together with feature/registration policy** to offer the user a fresh authorization flow.

**Never loop mechanically** requesting broader permissions on every `403`. The error might stem from owner/tenant/role/resource state, or the client may never be permitted that scope. Distinguish errors carefully and prevent **consent spam**.

## 9. Fine-Grained Consent: Scopes May Be Insufficient to Express Permissions

A scope `payments:write` may be too broad when the user only intends to authorize **one specific payment up to a capped amount**. OAuth can pair with mechanisms like **Rich Authorization Requests (RAR, RFC 9396)** to express structured authorization details.

Example `authorization_details` JSON before form encoding:

```json
[
  {
    "type": "example_payment",
    "actions": ["initiate"],
    "locations": ["https://api.example.test/payments"],
    "amount": {
      "currency": "VND",
      "value": "250000"
    },
    "payment_id": "pay-123"
  }
]
```

**`example_payment`, `amount`, and `payment_id` are an AS-specific illustrative schema**, not universal mandatory fields across all RFC 9396 implementations. The AS/RS must agree on types, validation, canonicalization, limits, and transaction binding.

### 9.1. Incremental Authorization Combined with RAR

When the user selects "Pay 250,000 VND":

1. The client requests exact authorization details for that transaction, rather than boundless `payments:*`.
2. The AS checks client, user, request type, and permitted scopes/authorization details.
3. The UI presents **action, amount, recipient, and expiration** clearly enough for an informed choice.
4. The AS issues bound permissions/tokens per profile; the RS verifies the **current transaction** matches the granted rights.

RAR **does not replace** issuer, audience, token lifetime, or resource permissions. A client must not alter `amount` or `payment_id` after consent and replay the old token for a different transaction.

### 9.2. Object-Bound or Resource-Bound Consent

A product may implement:

- Scope `calendar:read` restricted to calendar `C-123`.
- Scope `files:read` restricted to one chosen folder.
- Payment permission for a single order/payment intent.
- Access expiring after 24 hours.

When such constraints are not captured in scopes, use **authorization details, token claims/resource bindings, or RS policy state**. Holding `scope=files:read` alone must not open all user files to the client.

## 10. Audience and Multiple Resources in Incremental Authorization

An app may progressively connect **calendar-api**, **contacts-api**, and **files-api**. Do not turn an initial `calendar-api` access token into a catch-all token just because the user added contacts permissions.

| Feature | Resource/Audience | Example Scope | Where Token Should Be Presented |
| --- | --- | --- | --- |
| Read calendar | `calendar-api` | `calendar:read` | Calendar resource only |
| Create event | `calendar-api` | `calendar:write` | Calendar resource only |
| Read contacts | `contacts-api` | `contacts:read` | Contacts resource only |
| Export report | `reports-api` | `reports:export` | Reports resource only |

**Resource Indicators (RFC 8707)** let clients name the desired resource when the AS supports it. **Token Exchange (RFC 8693)** can issue downstream-audience tokens under policy, yet **never allows arbitrary hopping to any resource merely by holding a source access token**.

### 10.1. Why Not Use One Multi-Audience Token for Convenience?

Multi-audience tokens can be valid when the AS and RSs are explicitly designed for them. Yet if a bearer token leaks at the calendar service, it can be replayed against every other listed audience. **Narrow audiences** reduce blast radius and avoid colliding scope names meaning different things at different RSs.

### 10.2. ID Tokens Do Not Participate in API Authorization

An RP may receive an ID token on every OIDC Authentication Request, yet the ID token's `aud=client_id` **is not `calendar-api`'s audience**. **Never put an ID token into `Authorization: Bearer` when calling APIs**, and never read `email`/`name` from an ID token to infer rights over another user's calendar data.

## 11. Does a Refresh Token Automatically Expand After New Consent?

**Never assume so.** Refresh tokens bind to client, grant, lifetime, permitted scope, and server-side AS state. A new authorization request may:

- Issue a **new access token** carrying the newly approved scope.
- Issue a **new refresh token** if the AS allows.
- Update an existing grant without issuing a new refresh token.
- Create a separate grant/token family for the new resource/scope.
- Refuse offline access for public or third-party clients per policy.

OAuth 2.0 **does not guarantee** that an older refresh token from authorization A can immediately mint access tokens containing scope B approved in a different authorization request. Depending on the provider, B may belong to a **new grant** or follow cumulative policy rules.

### 11.1. Refresh Grants Are Not a Shortcut for New Scopes

In a refresh token grant, a client may request scopes within the **already granted scope of that refresh grant**, never broader. Example:

```text
Refresh token R1 bound to grant:
    calendar:read

Wrong:
    POST /token grant_type=refresh_token
        refresh_token=R1
        scope=calendar:read calendar:write

    => assuming AS will grant calendar:write just because scope was sent
```

If the grant does not allow write, the AS must reject/constrain per policy. The client must take the user through an **appropriate authorization request** to seek new rights, never tampering with refresh token JSON or looping refreshes.

### 11.2. Refresh Token Rotation, Expiry, and Revocation

When issuing refresh tokens, account for:

- **Absolute expiry:** maximum lifespan of the refresh grant/token family.
- **Inactivity expiry:** idle timeout per policy.
- **Refresh token rotation:** old refresh token is consumed, a new one issued; reuse/replay detected.
- **Sender constraint/client binding:** token bound to client and optionally keys where supported.
- **Grant revocation:** when user/admin revokes access, the AS stops accepting refreshes violating policy.

**Changing permissions must not silently reset absolute deadlines** or wipe refresh token reuse trails. If a refresh token was stolen, incremental authorization demands even stricter client/user binding, replay protection, and grant checks before expanding access.

## 12. Do Previously Issued Tokens Change When Users Grant New Permissions?

**Not by default.** An earlier access token A has:

```json
{
  "iss": "https://login.example.test",
  "sub": "user-123",
  "aud": "calendar-api",
  "scope": "calendar:read",
  "iat": 1893456000,
  "exp": 1893456600
}
```

After the user approves `calendar:write`, token A **does not mutate its payload into** `calendar:read calendar:write`. A new token B may be issued per policy.

| Token/State | When User Approves New Scope | Key Takeaway |
| --- | --- | --- |
| Access JWT A | Payload/signature unchanged | Offline RS may keep accepting A until `exp` unless blocked |
| Opaque access token A | AS manages metadata/token state | RS learns of changes via introspection/cache per contract |
| New access token B | AS issues with actually granted scope/audience | Client must inspect B, never inferring from requested scopes |
| Refresh token R1 | Depends on grant/AS policy | Never assumed to expand automatically |
| Consent/grant record | May add/adjust permissions per policy | Does not automatically equate to every stored token |
| OIDC session | May keep existing login or require reauth | Login state differs from delegated API grants |

**Never modify JWT A on the client** to add `calendar:write`. Editing payloads breaks signatures; re-signing with a different key does not make the client a trusted AS. **Issuer, signature, audience, type, and expiry** must be verified by the RS.

## 13. Consent Withdrawal and Partial Permission Revocation

A user may want to **revoke event creation** while still letting the app **read their calendar**. This is a **partial revocation / grant management** problem, not merely clearing a login cookie.

### 13.1. Illustrative State Model

```mermaid
stateDiagram-v2
    [*] --> NoCalendarGrant: Freshly signed in
    NoCalendarGrant --> ReadRequested: User chooses view calendar
    ReadRequested --> ReadApproved: Consent calendar:read
    ReadRequested --> NoCalendarGrant: User denies
    ReadApproved --> WriteRequested: User chooses create event
    WriteRequested --> ReadWriteApproved: Consent calendar:write per policy
    WriteRequested --> ReadApproved: User denies write
    ReadWriteApproved --> ReadApproved: Revoke write, keep read if AS supports
    ReadApproved --> NoCalendarGrant: Revoke read/grant
    ReadWriteApproved --> NoCalendarGrant: Revoke entire calendar grant
```

This is an **illustrative business model**, not a mandatory OAuth state machine. An AS may support revoking only the whole grant/token rather than individual scopes. Where partial revocation is required, the architecture must specify **which scopes are removed, which tokens invalidated, which refresh grants changed, RS propagation latency, and which UI updates**.

### 13.2. Revocation Does Not Invalidate Old JWTs Instantly Everywhere

RFC 7009 defines OAuth 2.0 Token Revocation. Yet when a user withdraws `calendar:write`:

- **The AS** must update related grant/refresh-token status and reject new token issuance violating the withdrawn right.
- **An RS using opaque tokens/introspection** may see `active=false` or updated info, depending on cache/freshness.
- **An RS verifying JWTs offline** may keep accepting old access tokens until `exp` without denylists/events/online authorization checks.
- The client must stop sending stale tokens and update its UI, though **UI is not the enforcement point**.

To revoke sensitive permissions **near-instantaneously**, design TTLs, revocation propagation, cache invalidation, and dynamic authorization explicitly; never just set `consent.active=false` in a database and claim all JWTs are dead.

### 13.3. Revoking Consent Differs from Logout

| Action | Typical Impact | What Must Not Be Assumed |
| --- | --- | --- |
| RP logout | Ends current application session | Does not necessarily revoke all grants/tokens at the OP |
| OP/SSO logout | Ends authentication session at the OP | Does not necessarily revoke all issued access tokens |
| Revoke calendar grant | Cuts delegated calendar access per contract | Does not erase already-copied calendar data |
| Revoke refresh token | Stops further refreshes when AS enforces | Does not automatically block unexpired JWT access tokens |
| Revoke write scope | Cuts write rights if AS supports partial revoke | Does not guarantee read survives if grant isn't partitioned |

## 14. Storing Consent Safely at the AS and Application

A system implementing incremental consent must know **which grants are active**, which **permissions** were approved for which **client**, and for which **subject/resource**. Never store a single global boolean `consented=true` covering everything.

### 14.1. Illustrative Data Model

```text
ConsentGrant {
  grant_id,
  issuer,
  client_id,
  subject_id,
  resource_id_or_audience,
  approved_scopes,
  approved_authorization_details,
  grant_version,
  approval_source,
  approved_at,
  expires_at,
  revoked_at,
  policy_version,
  assurance_context_if_needed
}

OAuthAuthorization {
  authorization_id,
  grant_id,
  requested_scopes,
  issued_scopes,
  access_token_ids_or_jti,
  refresh_token_family_id_if_any,
  issued_at,
  expires_at
}
```

This **is not an RFC schema**. It merely separates consent/grants from token issuance. Real systems may partition permissions per resource/object, use grant IDs instead of storing raw PII, and maintain immutable audit events.

### 14.2. Why Include `client_id`, `sub`, and Resource in the Grant Key?

A consent:

```text
user-123 allows client A to read calendar-api
```

must never auto-apply to:

```text
user-123 allows client B to read calendar-api
user-456 allows client A to read calendar-api
user-123 allows client A to read payments-api
```

If consent is cached solely by `user_id` or `scope`, another client can inherit wrongful privileges. Consent must bind to the **exact issuer/tenant, subject, client, resource, scope, and authorization details per policy**.

### 14.3. A Minimal SQL Schema

The following PostgreSQL-style example is purely illustrative, not a drop-in migration for every AS:

```sql
CREATE TABLE oauth_consent_grant (
    grant_id UUID PRIMARY KEY,
    issuer TEXT NOT NULL,
    client_id TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    approved_scopes TEXT[] NOT NULL,
    policy_version BIGINT NOT NULL,
    grant_version BIGINT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);

CREATE INDEX idx_oauth_grant_subject_client
ON oauth_consent_grant (issuer, subject_id, client_id, resource_id);
```

Production needs uniqueness constraints per grant context, access controls, encryption, retention, concurrent update handling, transaction isolation, event audits, and authorization details binding. **Never store raw access/refresh tokens in the consent table** just for query convenience.

### 14.4. Concurrent Grant Updates and Lost Updates

A user can open two tabs: tab A requests `calendar:read`, tab B requests `contacts:read`. If both overwrite a scope field without versioning/transactions, the last write may wipe out the other tab's permissions or create unintended scope unions.

A system **with cumulative consent policy** can:

1. Lock/read the consent grant by exact key inside a transaction.
2. Check **grant_version** and revocation/expiry status.
3. Merge only **AS-approved permissions**, never arbitrary client-supplied scopes.
4. Write the new version and audit event in the same transaction.
5. Prevent an older tab holding a stale snapshot from resurrecting a recently revoked consent.

If each authorization request creates its own separate grant, set merging may be unnecessary; what matters is **consistency with the AS contract and actual consent decisions**.

## 15. Java Pseudocode: RP Checking Permissions Before Requesting More

Clients should not demand sensitive permissions as soon as a page loads; only when the user selects an action genuinely needing that scope. The Java pseudocode below illustrates the RP/BFF:

```java
AuthorizationStart ensureCalendarWrite(
    BrowserSession session,
    CalendarAction action
) {
    VerifiedLogin login = sessions.requireSignedIn(session);
    if (!action.isExplicitlyInitiatedByUser()) {
        throw forbidden("incremental_auth_requires_user_action");
    }

    String expectedResource = "calendar-api";
    String requiredScope = "calendar:write";

    // Do not just check "consented before"; require a usable token
    // matching issuer, audience, scope, expiry, and status.
    Optional<VerifiedTokenHandle> existing =
        tokenStore.findUsableToken(
            login.issuer(), login.subject(), "planner-web",
            expectedResource, requiredScope
        );
    if (existing.isPresent()) {
        return AuthorizationStart.useExisting(existing.get());
    }

    // Create a NEW transaction, never reusing state/nonce/PKCE.
    String state = entropy.randomUrlSafe(32);
    String nonce = entropy.randomUrlSafe(32);
    String verifier = pkce.newVerifier();

    AuthorizationTransaction tx = new AuthorizationTransaction(
        session.binding(),
        login.issuer(),
        login.subject(),
        "planner-web",
        "calendar-api",
        Set.of("openid", "calendar:write"),
        stateDigest(state),
        nonce,
        verifier,
        clock.instant().plus(Duration.ofMinutes(5))
    );
    authTransactions.store(tx);

    return AuthorizationStart.redirect(
        oidcRequestBuilder.fromTrustedRegistration(tx)
            .responseType("code")
            .state(state)
            .nonce(nonce)
            .codeChallenge(pkce.s256(verifier))
            .build()
    );
}
```

This is **pseudocode, not an out-of-the-box library API**. When implementing:

- `login.issuer()`/OP metadata must come from trusted sources, not browser-supplied URLs.
- `isExplicitlyInitiatedByUser` is a UX/product signal, **not a replacement for AS consent**.
- `findUsableToken` must inspect expiry, audience, and actual granted scopes; if tokens can be revoked while the RS runs offline JWT validation, enforce freshness/permission policies.
- Each transaction gets its own state, nonce, PKCE verifier, and deadline.
- Redirect URI, `client_id`, requested resource, and scopes must come from **route/feature policies**, not raw user-supplied queries.
- Clients must never mint access tokens or alter `scope` claims.

### 15.1. Remember the Exact Target Safely After Redirect

An RP can store **feature intent** like "return to event creation screen" inside the authorization transaction, yet must never take `return_to` from the browser and redirect arbitrarily to attacker hosts on callback success. Return targets must be allowlisted/local routes and **never carry raw codes/tokens in URLs**.

## 16. Java Pseudocode: Handling the Permission-Elevation Callback

Pseudocode for an authorization request including `openid`, where receiving a new ID token verifies it is the same user:

```java
IncrementalResult finishIncrementalConsent(
    BrowserSession session,
    OAuthCallback callback
) {
    callbackValidator.rejectAmbiguousOrDuplicateParams(callback);

    String returnedState = callback.requireSingle("state");
    AuthorizationTransaction tx =
        authTransactions.requireActiveForSession(
            session.binding(), returnedState
        );

    if (tx.expired(clock.instant()) || tx.consumed()) {
        throw invalidCallback("Unknown or expired authorization transaction");
    }
    issuerResponseCheck.requireExpectedIssuerIfConfigured(
        callback.optionalSingle("iss"), tx.expectedIssuer()
    );

    boolean hasError = callback.hasSingle("error");
    boolean hasCode = callback.hasSingle("code");
    if (hasError == hasCode) {
        throw invalidCallback("Code/error response ambiguous");
    }
    authTransactions.consumeAtomically(tx.id());

    if (hasError) {
        // Do not wipe older grants just because the extra request was denied.
        return IncrementalResult.notGranted(
            safeErrorMapper.map(callback.requireSingle("error"))
        );
    }

    TokenResponse response = tokenClient.exchangeCode(
        tx.expectedIssuer(),
        callback.requireSingle("code"),
        tx.clientId(),
        tx.registeredRedirectUri(),
        tx.pkceVerifier()
    );

    VerifiedIdToken idToken = oidcValidator.verifyIdToken(
        response.idToken(),
        tx.expectedIssuer(),
        tx.clientId(),
        tx.nonce()
    );
    if (!idToken.subject().equals(tx.expectedSubject())) {
        // Browser may have switched to another account at the OP.
        throw securityError("Different user approved incremental grant");
    }

    VerifiedAccessTokenMetadata token =
        tokenResponseValidator.requireResourceAndScope(
            response,
            tx.expectedResource(),
            "calendar:write"
        );

    // Store token strictly under matching issuer/subject/client/resource.
    tokenStore.storeForContext(
        tx.expectedIssuer(),
        tx.expectedSubject(),
        tx.clientId(),
        tx.expectedResource(),
        token,
        response
    );
    return IncrementalResult.granted("calendar:write");
}
```

**Critical architectural note:** OAuth access tokens **may be opaque**, so the RP must not self-decode JWTs assuming every token exposes `aud` and `scope` claims. `tokenResponseValidator` must rely on **trusted token response scopes, grant context, AS contract, and resource binding** to decide token usage. The RS performs the final access token verification (signature/JWKS or introspection).

If the authorization flow omits `openid`, the callback might carry **no ID token**; another AS/app-designed mechanism is needed to verify the subject and prevent storing user B's token under session A. The pseudocode above **intentionally applies only to OIDC flows returning an ID token**.

### 16.1. A Dangerous Callback Bug: Account Switch

Suppose user A is logged into the RP. During the `calendar:write` request, the browser holds user B's OP session. If the RP blindly checks that the new token has the right scope and saves it under account A, A could read or modify B's data.

**Always bind authorization results to the expected subject.** In OIDC, verify `(iss, sub)` on the validated ID token; in plain OAuth, use an equivalent trusted contract preventing account mix-up.

## 17. Java Pseudocode: AS Deciding Scope Expansion

The AS must not blindly issue all client-sent scopes just because the user consented once before. Pseudocode below models the **AS side**:

```java
GrantDecision evaluateIncrementalGrant(
    VerifiedAuthorizationRequest request,
    AuthenticatedEndUser user
) {
    RegisteredClient client =
        clientRegistry.requireEnabled(request.clientId());
    clientPolicy.requireAuthorizationCodeGrant(client);
    redirectUriPolicy.requireRegistered(client, request.redirectUri());
    pkcePolicy.requireValidChallenge(client, request);

    Resource target = resourceRegistry.requireAllowed(
        client, request.resourceIndicatorOrDefault()
    );
    Set<String> asked = request.requestedScopes();

    if (!client.allowedScopesFor(target).containsAll(asked)) {
        throw invalidScope();
    }
    Set<String> allowedForUser = entitlementService.allowedScopes(
        user, target
    );
    Set<String> candidate = intersection(
        asked, client.allowedScopesFor(target), allowedForUser
    );

    // Active consent must bind subject + client + resource,
    // never a global boolean per user.
    ApprovedGrant previous = consentStore.findActive(
        user.subject(), client.id(), target.id()
    );
    ConsentDecision consent = consentEngine.evaluate(
        user, client, target, candidate, previous
    );

    if (consent.denied()) {
        return GrantDecision.denied("access_denied");
    }

    Set<String> granted = consent.approvedScopes();
    if (!candidate.containsAll(granted)) {
        throw securityError("Consent cannot exceed eligible rights");
    }

    // Persist consent/grant with concurrency control and audit.
    consentStore.persistAuthorizedChange(
        user, client, target, previous, consent
    );

    // Authorization code binds to client, redirect,
    // subject, granted scope, PKCE, and single-use lifetime.
    return GrantDecision.issueCode(
        authorizationCodes.issueOnce(
            client, user, target, granted, request.pkceChallenge()
        )
    );
}
```

In production, use a tested AS implementation persisting full context (authorization request state, session, nonce if OIDC, consent UI, redirect, grants, policy, response mode). The snippet above **does not implement full OAuth/OIDC**. If the AS supports **cumulative grants**, `persistAuthorizedChange` may retain earlier rights without placing every scope into each new token; if using per-request grants, a separate grant may be created.

### 17.1. Defending Against "Consent Laundering"

Attackers or malicious clients may try displaying a consent UI claiming scope A means "View calendar" while the issued token contains A+B. **Permission descriptions in the UI and token issuance policies must rest on the exact same decision.** Never use client-supplied scope labels from query strings as official screen text.

The AS can map scopes to vetted registry descriptions and display **client identity, resource, action, sensitivity, and current account**. Even verified third-party clients are not exempt when policy requires consent.

## 18. When Should Consent Be Re-Prompted?

Consent can **exist** and **remain valid** over a period, yet the AS may require user re-confirmation when:

- The client requests **new scopes** or a different resource.
- New permissions are more sensitive than prior ones.
- Client operator or data-processing purpose changes significantly.
- User withdrew old permissions or consent expired.
- Privacy policies/terms changed materially per assessment.
- A specific transaction requires the user to review and confirm **recipient/amount**.
- The system needs fresher/stronger authentication for the action.

**Consent does not mean showing a popup on every single request.** First-party clients may be exempted under policy for certain features, or existing consent can be reused when permissions haven't changed. Yet that **never permits the AS to issue unregistered, unowned, or policy-violating permissions**.

### 18.1. Consent Fatigue and Dark Patterns

If an app repeatedly demands previously denied permissions, hides the "Deny" button, or locks out unrelated features until the user agrees, users click Allow out of habit. Good UX should:

1. Ask at the moment the feature needs the permission.
2. Explain user benefit and accessed data/actions.
3. Request minimal scopes.
4. Let users decline while keeping features that don't need that scope working.
5. Provide a clear place to review and disconnect granted permissions.

This is practical security engineering: **informed consent is far stronger than coerced clicks**.

## 19. Error Handling: Never Turn Errors into Permission-Prompt Loops

| Situation | Who Detects? | Proper Handling |
| --- | --- | --- |
| User denies extra permission | AS/OP at authorization endpoint | Return `access_denied` with state if callback is valid; RP preserves old features per policy |
| Unregistered scope | AS | `invalid_scope`/reject per profile; never loop requests infinitely |
| Client disallowed flow | AS | `unauthorized_client` |
| Login needed under `prompt=none` | OP | `login_required` or matching OIDC code |
| Consent needed under `prompt=none` | OP | `consent_required` or matching OIDC code |
| Missing scope at API | RS | `403`/`insufficient_scope` when appropriate; client may offer new flow |
| Wrong audience | RS | `401`/`invalid_token` per bearer token policy; **never** treat as missing consent |
| Expired code or bad PKCE | AS token endpoint | `invalid_grant`; restart flow upon user intent, never bypass PKCE |
| Bad client authentication | AS token endpoint | `invalid_client`; fix credentials/registration |
| Expired JWT | RS | `invalid_token`; refresh if grant allows or request new token |
| User lost resource permission | RS | Deny authorization, despite scope presence |
| Consent revoked | AS/RS per freshness | Halt new token issuance and enforce revocation propagation per policy |

### 19.1. Error Callback Example

```http
HTTP/1.1 302 Found
Location: https://planner.example.test/oidc/callback?error=access_denied&state=<state-B>
Cache-Control: no-store
```

The RP **must verify `state`/issuer and transaction** before processing errors. Callback URLs are front-channel input; attackers can craft URLs containing `error=access_denied`—never let them wipe grants/sessions or switch accounts.

### 19.2. Errors Must Not Silently Erase Older Permissions

A user declining new `calendar:write` **does not by default** revoke previously approved `calendar:read`. However, if an AS specifies that a new grant **replaces the entire** old grant, behavior follows that policy. Clients must rely on **actual AS state and valid tokens**, never guessing behavior from error names.

## 20. Protecting Incremental Authorization Against Attacks

### 20.1. Scope Escalation via Client-Side Input

**Wrong:**

```java
// WRONG: browser chooses scope and AS trusts request automatically.
String scope = httpRequest.query("scope");
return beginAuthorization(scope);
```

Attackers can swap `calendar:read` for `payments:refund`. **Right:** server/feature policies map allowed actions to registered scopes/resources; the AS validates client/user/consent; the RS enforces resource permissions.

### 20.2. Login CSRF and Code Substitution

Every incremental permission request is a **new authorization transaction** with its own `state` and PKCE; if OIDC uses nonce, generate a fresh nonce. Never reuse initial login's `state`/`code_verifier`. Reject callbacks lacking matching sessions, including `access_denied` callbacks.

### 20.3. Account Mix-Up

User A at the RP may hold account B at the OP. Upon elevating permissions, the client must verify **the new grant/token's subject matches the expected account**. If mismatched, deny or offer explicit account linking/switching, never silently saving B's token into A's store.

### 20.4. OAuth Authorization Server Mix-Up

With multiple ASs/OPs, the RP stores **expected issuer and endpoints** per transaction. Where RFC 9207 is supported, validate `iss` in authorization responses per profile. **Never pick token endpoints from browser-supplied callback parameters**, preventing sending authorization codes/client credentials to the wrong AS.

### 20.5. Redirect URIs and Open Redirects

The AS must match registered redirect URIs; when client/redirect URI is invalid, **never redirect to untrusted URIs even to report errors**. Client callbacks must also avoid redirecting onwards to attacker hosts with codes/states attached.

### 20.6. Token Laundering Through Gateways and Microservices

A client holding `aud=calendar-api` must not use `X-Scope=payments:refund` or `X-Audience=payments-api` headers to call payment services. If another audience is needed, use proper grants/flows like RFC 8707 resource indicators or RFC 8693 token exchange per policy.

### 20.7. Client Credentials vs. User Consent

The `client_credentials` grant represents **client/service principal rights**, not an active user consent. Clients holding service rights must never impersonate users to grab delegated scopes. On-behalf-of flows require dedicated delegation/token-exchange policies.

### 20.8. Consent Reused for Unauthorized Purposes

If a user allowed a client to read calendars for display, the client cannot treat that consent as license to **export all calendars and sell the data**. OAuth enforces API access per grant; **data-processing purposes** require separate governance/contracts and policies, especially for third parties.

### 20.9. Stolen or Replayed Tokens

Incremental authorization lowers initial privilege yet **does not inherently prevent replay**:

- Exposed bearer access tokens remain usable at the target audience until expiry.
- Exposed refresh tokens can mint new access tokens within grant bounds; AS needs rotation/sender constraints and revocation.
- DPoP (RFC 9449) or mTLS-bound tokens (RFC 8705) mitigate token-string theft replay, requiring proof validation at every hop.
- Never write tokens to URLs/logs, and never keep refresh tokens in unprotected frontend storage.
- The RS still enforces object-level authorization, limits, tenants, and current rights.

### 20.10. Cached Consent and Stale Permissions

If the AS caches consent A+B yet the user withdrew B, a stale AS/RS cache can keep issuing/accepting over-privileged tokens. Define TTLs, invalidation, policy versions, and **maximum revocation latency** based on risk. Never cache `consent=true` forever keyed only by `user_id`.

## 21. Case Study: Calendar and Payments App

A SaaS platform involves three clients/resources:

```text
OP/AS:       https://login.example.test
Client:      planner-web
RP:          https://planner.example.test
Resources:   calendar-api, payments-api
User:        user-123
```

### 21.1. Phase 1 – Sign-In

`planner-web` requests `openid profile` and builds a session from the verified ID token. The UI lets users view tasks stored **inside Planner's own database**; no external calendar access exists yet.

### 21.2. Phase 2 – Connecting Calendar

User clicks "View calendar". The RP requests `calendar:read` with the calendar audience/resource. The AS shows "Planner can read your events" if policy requires. User agrees. New token `aud=calendar-api, scope=calendar:read` is issued. RS verifies the token and filters data by owner/tenant.

### 21.3. Phase 3 – Creating Events

User clicks "Add task to calendar". The RP requests `calendar:write`. User denies. The RP records **write permission ungranted** while letting the user keep viewing calendars under the read grant. It never creates events using the read token or privileged service principal calls.

### 21.4. Phase 4 – Enabling Payments

User wants to buy a paid plan. Existing `calendar:read` consent has zero relation to `payments:write`. The app must invoke a **dedicated payment workflow** with proper authentication, transaction details, and payment permissions—never assuming "user already consented to the app once". Any payment API token issued must carry `aud=payments-api` and proper permissions; the RS still enforces amounts/orders/limits.

### 21.5. Phase 5 – Disconnecting

User revokes calendar access. The AS updates grant/consent and revokes tokens/families per architecture; the RP discards or stops using calendar tokens. With offline JWT RSs, TTLs/denylists or authorization checks ensure revocation freshness requirements are met. Paid entitlements or the RP login session **do not necessarily** get deleted simultaneously.

**Lesson:** signing in, connecting a calendar, and making a payment are **distinct decisions**. UX can unify the journey, yet backends must maintain boundaries around scopes, audiences, subjects, and token lifecycles.

## 22. Incremental Authorization Test Matrix

| Test Case | Scenario | Expected Result |
| --- | --- | --- |
| Minimal-scope sign-in | RP requests `openid profile` | Does not gain `calendar:read` automatically |
| User selects view calendar | Feature needs `calendar:read` | Creates new transaction with state/PKCE |
| No user action | Background code requests `calendar:write` | Blocked by feature/consent policy |
| Scope outside registration | Disallowed `payments:refund` | AS rejects |
| Registered scope, user lacks rights | User lacks write entitlement | AS/RS denies effective permission |
| User approves read scope | `calendar:read` allowed | New token contains only actually granted scope |
| User denies write scope | `access_denied` | Does not grant write; preserves read per policy |
| Old consent revoked | Client requests token from stale consent | AS does not treat old rights as active |
| Token B has write only | Request B asks only `calendar:write` | Never infers B has read |
| Token A has read only | Client calls write endpoint with A | 403/insufficient_scope |
| Write defined without implying read | API lacks implicit inclusion | Client must request read separately |
| Multiple resources | Calendar token sent to contacts | Contacts RS rejects wrong audience |
| Unsupported resource indicator | AS ignores/disallows `resource` | Handled per AS contract; no unauthorized audience shift |
| Client asks cumulative scopes | Provider uses specific policy | Check granted scopes; never trust vendor params blindly |
| Refresh R1 issued before write | R1 covers read only | Refresh never mints write |
| AS issues refresh R2 after new consent | R2 has own grant/lifetime | Client stores/protects exact token family |
| JWT A before write consent | JWT payload has read only | Payload unchanged after consent |
| Grant revokes write scope | AS updates grant | New tokens lack write; RS freshness per SLA |
| Old JWT unexpired after revoke | RS verifies offline | Verify promised revocation propagation/TTL behavior |
| Inactive opaque token | Introspection `active=false` | RS rejects |
| User A at RP, user B at OP | B approves scope | RP refuses to attach B's token to A |
| Wrong callback state | Response mismatches transaction | RP rejects |
| Replayed callback state | Transaction already consumed | RP rejects |
| Wrong PKCE verifier | Code redeemed by another party | Token endpoint rejects, typically `invalid_grant` |
| Wrong callback issuer | Multiple OPs supported | RP rejects mix-up |
| Callback has both code and error | Ambiguous response | RP rejects |
| Expired OAuth code | Token endpoint returns `invalid_grant` | Never bypasses PKCE/consent |
| `prompt=none` needs consent | OP lacks matching consent | `consent_required`/appropriate error |
| `prompt=consent` yet user denies | Consent UI shown | No new scope issued |
| `prompt=login` yet low assurance | Step-up unmet | Blocks sensitive operations |
| `max_age` required yet `auth_time` missing | ID token lacks claims | RP rejects reauth condition |
| RAR amount tampered after consent | Transaction amount differs | RS/AS rejects per binding |
| Unregistered custom RAR type | Unknown `authorization_details` type | AS rejects per schema/policy |
| Consent cached by user, missing client | Client B uses A's rights | Cross-client sharing forbidden |
| Multi-tab concurrent consent updates | Two simultaneous requests | No lost updates or resurrected revoked scopes |
| Arbitrary client scope from query | Browser swaps `scope=admin:*` | RP/AS enforces allowlist; no escalation |
| Invalid redirect URI | Attacker host callback | AS refuses redirecting to untrusted URI |
| Access token used as ID token | `aud=calendar-api` sent to RP | RP rejects wrong type/audience |
| ID token used as access token | `aud=planner-web` sent to calendar RS | RS rejects |
| RP logout without grant revocation | Session cleared | Never assume all tokens were revoked |
| Raw token in logs/query | OAuth debug request | Redact tokens/codes/secrets, minimize PII |
| Client credentials grant | Service principal requests scope | Never defaults to representing a user |
| Token exchange to another audience | Client requests downstream token | AS checks delegation; never clones arbitrary rights |
| Spoofed consent dialog label | UI displays "read" while asking "write" | Validate UI labels against trusted scope registry |

**Test end-to-end across AS, client callback, and RS**, using genuinely signed JWTs with test keys or opaque introspection per contract. Use test clocks, concurrent requests, and grant/revocation mutations to measure **actual effective lifetimes**; never just inspect UI scope strings.

## 23. Common Anti-Patterns

| Anti-Pattern | Problem | Proper Practice |
| --- | --- | --- |
| Requesting all scopes at login | Scope creep, consent fatigue | Ask minimally, grow per feature |
| Assuming "logged in" = "consented to all APIs" | Confuses identity with authorization | Separate login, grants, and per-resource policies |
| Treating `prompt=consent` as auto-granting scope | Policy bypass | AS checks user/client/scope; user can still deny |
| Using refresh tokens to request arbitrary scopes | Exceeds original grant | Start new authorization when scopes exceed grant |
| Cumulative consent = cumulative tokens | Tokens carry unintended rights | Check actual granted scopes/tokens per response |
| Read consent auto-upgrading to write | Broken permission model | Separate scopes and action enforcement |
| Same issuer means token fits every RS | Audience confusion | Issue audience-bound tokens and check at every RS |
| Trusting `X-Granted-Scopes` from browser | Header spoofing | Use verified claims/introspection |
| Mid-flow account switch unchecked by RP | Account mix-up | Match new grant's issuer+subject against login |
| Reusing state/nonce/PKCE | Callback injection/replay | Fresh values per authorization transaction |
| Consent denied yet UI loops forever | Dark pattern, bad UX and AS load | Respect decision, gracefully degrade features |
| Treating every `403` as needing higher scope | Consent spam, masks owner/tenant errors | Distinguish `insufficient_scope` from resource policies |
| Client freely picking scopes and resource URLs | Privilege escalation, SSRF/confused deputy | Feature mapping/AS resource allowlists |
| Consent cache keyed only by user ID | Cross-client/cross-tenant privilege leaks | Full cache keys: subject/client/issuer/resource |
| Expecting consent revoke to kill offline JWTs | False security assumptions | TTLs/denylists/introspection/event propagation |
| RP logout erasing all AS grants | Conflates session and token lifecycles | Separate logout and revocation designs |
| Sending ID tokens to APIs | Token type/audience confusion | Send RS-targeted access tokens |
| Unbound RAR JSON transactions | Altering amount/recipient post-consent | AS/RS match authorization details against real requests |
| Skipping all consent checks for first-party | Overbroad internal privileges | Documented policies and least privilege |
| Partner consent pages using self-declared text | Phishing/laundering | Trusted scope-description registry |
| Putting refresh tokens in logs/unprotected browser storage | Token theft/replay | BFF/secure storage, rotation, and revocation |
| Service tokens acting as user permissions | Wrong subject/grant | Keep client credentials and delegated rights separate |

## 24. Production Implementation Checklist

1. **Feature mapping:** Does each feature know its exact needed scope and resource, avoiding overbroad or client-supplied asks?
2. **Client registration:** Are `client_id`, grant types, redirect URIs, PKCE, confidential/public type, and allowed scopes/resources enforced by the AS?
3. **Grant semantics:** Does the AS use cumulative consent, per-request grants, or per-resource grants? Are old scopes/refresh token behaviors documented?
4. **Consent UX:** Are app, resource, data, actions, deadlines, and subject clear? Can users decline without breaking unrelated features?
5. **State/PKCE:** Does every new authorization request generate fresh `state`, `nonce` (if OIDC uses it), and `code_verifier`; are callbacks session-bound and single-use?
6. **Issuer and subject binding:** Does the RP check exact OP/issuer and current user, refusing to accept user B's grant into user A's session?
7. **OIDC correctness:** Proper `openid`, ID token validation, `prompt=consent`/`prompt=none`, `max_age`/`acr` when used; never conflating step-up with scopes?
8. **Scope enforcement:** Are actual granted scopes checked; avoiding assuming token B holds the union of all prior consents?
9. **Audience enforcement:** Are access tokens targeted to the exact RS; API A tokens rejected at B; ID tokens never used as API bearers?
10. **Refresh lifecycle:** Refreshes never widen rights; storage, binding, rotation, idle/absolute expiry, and revocation enforced per AS policy?
11. **Partial revocation:** If supported, does revoking a single scope propagate to token issuance, introspection/caches, and RS permissions within clear SLAs?
12. **Consent persistence:** Grant state bound to subject/client/issuer/resource with audits, expiry, and concurrency controls; preventing stale snapshots from reviving revoked rights?
13. **RAR/fine-grained:** When using `authorization_details`, trusted schemas, resource/amount/object binding, and RS enforcement rather than broad scopes alone?
14. **Error handling:** `access_denied` preserves older features; `insufficient_scope` avoids consent spam; unknown errors fail closed?
15. **Transport & storage:** HTTPS, secrets kept out of URLs/logs, CSRF/SameSite/XSS defenses, BFF/secure token storage per architecture?
16. **Token theft/replay:** Narrow audiences, TTLs, sender-constrained tokens where suitable, reuse detection, and response/revocation workflows?
17. **End-to-end tests:** Covering positive/negative paths, denied consent, partial grants, identity switching, wrong audience, stale/revoked grants, and concurrent updates?

## Summary

**Incremental authorization** is the strategy of **requesting new permissions only when users actually need a feature**, rather than asking for broad scope sets upfront at login. It upholds **least privilege**, gives users clear context for consent, and limits blast radius if tokens or clients are compromised. However, **it is not a standalone grant type**, does not automatically accumulate scopes into every token, and **does not automatically endow old refresh tokens with new permissions**.

The AS must enforce **client, subject, scope, audience/resource, consent, and grant policies**; the RP must start fresh authorization transactions with **state/PKCE/issuer/subject binding** and use only actually granted scopes; the RS must verify **access token issuer/audience/lifetime/scope** plus object permissions. OIDC `prompt=consent` only requests interaction, while `max_age`/`acr` govern authentication recency/strength and **do not replace API permissions**. When users revoke consent, token/grant lifecycles and revocation latency must be explicitly managed.

**References:** RFC 6749 (OAuth 2.0, scope, authorization code, and refresh token grants); RFC 7636 (PKCE); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6750 (Bearer Token Usage); RFC 8707 (Resource Indicators); RFC 9396 (Rich Authorization Requests); RFC 8693 (Token Exchange); RFC 9207 (Authorization Server Issuer Identification); RFC 7009 (Token Revocation); RFC 7662 (Token Introspection); RFC 9068 (JWT Profile for Access Tokens); RFC 8705 (OAuth mTLS); RFC 9449 (DPoP); OpenID Connect Core 1.0 (scopes, prompt, max_age, ID tokens, and consent).
