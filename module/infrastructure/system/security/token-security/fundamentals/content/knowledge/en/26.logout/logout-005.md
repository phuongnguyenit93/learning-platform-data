# Front-Channel and Back-Channel Logout

Suppose An logs in with OpenID Connect (OIDC) to **Invoice Web**, then opens **Report Portal** in the same browser. Both applications share a Single Sign-On (SSO) session at an **OpenID Provider (OP)**. When An clicks **Log out at the OP**, how does the OP notify both applications so they invalidate their internal login sessions? If the browser blocks iframes or one application has lost connectivity, do those sessions remain alive?

**Front-channel logout** and **back-channel logout** are two OpenID Connect mechanisms for **delivering session termination signals from the OP to Relying Parties (RPs)**:

- **Front-channel logout:** the OP asks **the user's browser** to load the RPs' logout URIs, typically via iframes. Signal delivery depends on the user agent, cookies, and browser policies.
- **Back-channel logout:** the OP sends a **direct HTTP POST from the OP backend to the RP backend** carrying a **Logout Token** JWT. The RP verifies the event and invalidates matching sessions without relying on the browser opening iframes.

Neither mechanism **is automatically synonymous with OAuth 2.0 token revocation**. An RP deleting session cookies, the OP ending SSO, the Authorization Server (AS) revoking refresh/access tokens, and the Resource Server (RS) stopping acceptance of bearer access tokens are **related yet distinct states**.

The lesson **"Front-Channel and Back-Channel Logout"** belongs to the **Logout** chapter of the **Security Token Security Fundamentals** module. We will examine OIDC logout signaling within the token trust model, `iss`/`sid`/`sub`/`jti`, Logout Token validity, delivery limits, XSS/CSRF/replay, relationships to RFC 7009 and JWT/opaque access tokens, along with Java/Spring Security designs, a test matrix, and operational scenarios.

## 1. Which sessions must end on logout?

Distinguish **login sessions** from **credentials/tokens**:

| Entity | Example | Managing party | Ends automatically when one RP deletes its cookie? |
|---|---|---|---|
| **RP A session** | Cookie `invoice_session=S1` at Invoice Web | RP A and browser | **Yes**, if server invalidates properly |
| **RP B session** | Cookie `report_session=S2` at Report Portal | RP B and browser | **No** |
| **OP SSO session** | SSO cookie at `login.example.test` | OP and browser | **No** |
| **Access token** | JWT A1 for `invoice-api` | Issued by AS, verified by RS | **Not automatically** |
| **Refresh token** | R1 held by RP/BFF to request access tokens | Grant managed by AS, stored by client | **Not automatically** |
| **Grant/authorization** | Consent/permissions delegated to client | AS | **Not by default** |

The OP can use **front-channel** or **back-channel** to signal "terminate the RP session associated with this OP session/subject". The RP must **distinguish** having processed the logout event from access tokens becoming invalid across all APIs.

### Roles

- **OP (OpenID Provider):** authenticates users, manages SSO, and emits logout events.
- **RP (Relying Party):** OIDC application registered to receive logout notifications and maintaining its own sessions.
- **AS (Authorization Server):** often the same system as the OP, though OAuth token/grant lifecycles follow a separate contract.
- **RS (Resource Server):** APIs consuming access tokens; must validate tokens and data permissions independently.
- **User agent/browser:** transport path for **front-channel**, absent from the **back-channel** path.

## 2. Comparing front-channel and back-channel by trust boundaries

| Criterion | **Front-channel logout** | **Back-channel logout** |
|---|---|---|
| **Transport path** | OP → browser → RP | OP backend → RP backend |
| **Typical request** | Browser **GET** `frontchannel_logout_uri` (often in iframe) | OP **POST** `backchannel_logout_uri` as form with `logout_token` |
| **Standard event proof** | URI invoked, optionally with `iss`/`sid`; **no mandatory signed JWT** | Signed **Logout Token** JWT issued by OP, RP must verify |
| **Session identification** | Browser cookies when available, plus `iss`/`sid` per profile with scope checks | `iss` + `sid` and/or `sub`, mapped to RP sessions |
| **Depends on third-party cookies/iframes?** | **Can depend heavily** | **No** |
| **Requires RP backend public endpoint?** | Browser must be able to load logout URI | OP backend must be able to reach RP endpoint |
| **Anti-forgery** | Requires caution since GET and query `iss/sid` can be self-asserted | Verify JWT signature, issuer, audience, events, replay, and session binding |
| **Retry/delivery** | Browser-dependent, no strict delivery guarantee from iframes alone | Can support server-to-server retry/idempotency/monitoring |
| **Ends access tokens at RS?** | **Not by default** | **Not by default** |

**Practical takeaway:** Back-channel is usually preferable when authenticated logout signals and controlled server-infrastructure delivery are needed. Front-channel can supplement browser logout UX, but **should not be the sole control** when sessions are long-lived or high-risk.

## 3. Two complete flows

### 3.1. Front-channel: browser executes logout notifications

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant B as An's Browser
    participant OP as OpenID Provider
    participant A as Invoice Web (RP A)
    participant R as Report Portal (RP B)
    U->>B: Select log out at OP
    B->>OP: Request SSO termination
    OP->>OP: End OP session per policy
    OP-->>B: Logout page with front-channel notifications
    par Send to RP A
        B->>A: GET frontchannel_logout_uri?iss=...&sid=...
        A->>A: Check context and invalidate matching session if identifiable
    and Send to RP B
        B->>R: GET frontchannel_logout_uri?iss=...&sid=...
        R->>R: Check context and invalidate matching session if identifiable
    end
    Note over B,R: An iframe/cookie/request may be blocked by the browser
~~~

The OP **does not directly POST** logout events to RPs in this flow; the OP only renders content/navigation for the **browser to load the URIs**. Therefore, whether An's browser **actually loads** the URI, sends session cookies, allows iframes, and receives responses heavily affects reliability.

### 3.2. Back-channel: server emits JWT logout event

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User An
    participant OP as OpenID Provider
    participant A as Invoice Web (RP A)
    participant R as Report Portal (RP B)
    U->>OP: Log out at OP
    OP->>OP: Identify involved RP sessions
    par OP sends to RP A
        OP->>A: POST /oidc/backchannel-logout (logout_token JWT)
        A->>A: Verify JWT and find session by issuer/sub/sid
        A->>A: Invalidate exact session + audit
        A-->>OP: HTTP acknowledgement
    and OP sends to RP B
        OP->>R: POST /oidc/backchannel-logout (logout_token JWT)
        R->>R: Verify JWT and find session by issuer/sub/sid
        R->>R: Invalidate exact session + audit
        R-->>OP: HTTP acknowledgement
    end
    Note over OP,R: Retry/idempotency/availability require operational design
~~~

In back-channel, the browser may already be closed and the RP still receives the signal. However, **both OP and RP must support the profile**; if the RP experiences downtime, delivery can still fail, and retry rules cannot rely on the browser.

## 4. Client/metadata registration to receive logout notifications

Do not infer logout endpoints solely from an application's domain name. OIDC uses distinct metadata/registration fields for each profile.

### Front-channel metadata

Per **OpenID Connect Front-Channel Logout 1.0**, RP registration may supply:

~~~json
{
  "client_id": "invoice-web",
  "frontchannel_logout_uri": "https://invoice.example.test/oidc/frontchannel-logout",
  "frontchannel_logout_session_required": true
}
~~~

- `frontchannel_logout_uri`: URI for the browser to load when the OP sends a logout notification.
- `frontchannel_logout_session_required`: RP requires the OP to include **`iss` and `sid`** in the front-channel logout request so the RP can identify the matching session, when supported by OP/profile.
- OP has metadata regarding front-channel support and session requirements; inspect actual discovery/registration rather than assuming every OP supports it.

Browser request example:

~~~http
GET /oidc/frontchannel-logout?iss=https%3A%2F%2Flogin.example.test&sid=op-session-789 HTTP/1.1
Host: invoice.example.test
~~~

**`iss` and `sid` in query strings are unsigned by default.** Any HTTP caller can fabricate them; the RP must not treat those two values as an **authenticated command** to delete any server session. Build proper scope and trust boundaries, especially when the browser omits session cookies.

### Back-channel metadata

Per **OpenID Connect Back-Channel Logout 1.0**, an RP can register:

~~~json
{
  "client_id": "invoice-web",
  "backchannel_logout_uri": "https://invoice.example.test/oidc/backchannel-logout",
  "backchannel_logout_session_required": true
}
~~~

- `backchannel_logout_uri`: backend endpoint where the OP sends Logout Tokens.
- `backchannel_logout_session_required`: RP requires **`sid`** in the Logout Token to distinguish individual sessions. OP and RP must agree on capabilities; if the OP does not provide the session identifier the RP requires, do not consider the integration successful.
- The OP publishes metadata indicating back-channel logout support per profile. Registration fields do not substitute for validating the **actual Logout Token**.

**`client_id` in registration is the RP's identifier**, not a password authenticating HTTP POSTs. The back-channel proof is the Logout Token issued by the OP and verified by the RP against its profile/trusted keys.

### URI scope and safety

Both URIs must be controlled by the RP, preferably HTTPS, carry no tokens/credentials in query parameters, and never point to an open redirect. Do not use user-supplied URLs for automated OP callbacks; if using dynamic onboarding, the OP needs explicit URI registration policies and SSRF/redirect abuse defenses.

## 5. `sid`, `sub`, `iss`: identifying sessions with exact semantics

Similar-looking names are not interchangeable:

| Field | Source and meaning | What not to do |
|---|---|---|
| **`iss`** | Issuer of the OP that authenticated the user/emitted the event | Trust a self-declared issuer in a query string as sufficient proof |
| **`sub`** | User subject scoped to the **issuer**; not globally unique | Apply `sub=user:an` from OP A to OP B |
| **`sid`** | Session ID used by the OP to identify a login session per OIDC profile | Treat it as the RP's internal cookie/session ID |
| **`jti`** | Unique identifier of the **Logout Token event**, for replay prevention/audit | Treat it as an access-token `jti` or RP session ID |
| **RP session ID** | Session handle created and managed by the RP | Expose directly in public URLs or publish as `sid` |

### Store session mappings immediately at login

The RP should bind verified authentication data from the validated ID token to the **internal session**:

~~~text
RpSessionRecord {
  rpSessionHandle = "internal-session-opaque-412"
  verifiedIssuer  = "https://login.example.test"
  verifiedSubject = "user:an"
  opSid           = "op-session-789"   // if OP issues sid
  clientId        = "invoice-web"
  active          = true
  createdAt       = trusted timestamp
  expiresAt       = RP session deadline
}
~~~

When the RP receives a Logout Token with `sid=op-session-789`, it looks up **`issuer + sid`** (and subject/client if required by profile and mapping), then invalidates the **exact matching RP sessions**. If the OP sends **`sub` only**, the RP may have to invalidate **multiple sessions** of that subject at the RP per profile/policy; never apply bare `sub` across all issuers.

### One user can have multiple OP and RP sessions

~~~text
An on laptop: OP sid=O1, RP session=S1
An on mobile: OP sid=O2, RP session=S2
Binh on laptop: OP sid=O3, RP session=S3

Logout Token:
  iss=OP-A, sub=An, sid=O1

Expected:
  Invalidate S1 (if mapping and policy match).
  Do NOT automatically delete S2 or S3.
~~~

If a Logout Token carries only `sub=An` without `sid` and the RP allows subject-based logout, the scope may be broader—typically RP sessions matching `issuer + subject`. That is why session-specific logout requirements must be decided **at registration time** using `backchannel_logout_session_required` and how the RP manages state.

## 6. Front-channel logout URI: GET, iframes, and session cookies

An OP may return an HTML page containing iframes loading RP logout URIs. This shows the **flow concept**, not mandatory HTML markup:

~~~html
<iframe
  src="https://invoice.example.test/oidc/frontchannel-logout?iss=https%3A%2F%2Flogin.example.test&amp;sid=op-session-789"
  title="Invoice logout"
  style="display:none"></iframe>
<iframe
  src="https://reports.example.test/oidc/frontchannel-logout?iss=https%3A%2F%2Flogin.example.test&amp;sid=op-session-789"
  title="Reports logout"
  style="display:none"></iframe>
~~~

The iframes live inside an OP-served document and the browser attempts to load them from different RP origins. Do not treat **CORS** as security proof: iframe navigation/resource loading differs from JavaScript `fetch` reading responses; **CORS does not authenticate logout notifications**.

### How browsers can cause requests to fail

1. **Third-party cookies blocked:** RP cookies are omitted inside cross-site iframes, leaving the RP unaware of the current session.
2. **SameSite policy:** `SameSite=Lax` or `Strict` cookies are generally not sent inside cross-site iframes. `SameSite=None; Secure` is a technical prerequisite in some browsers, yet **does not bypass all third-party cookie blocking**.
3. **Frame blocking:** `Content-Security-Policy: frame-ancestors` and `X-Frame-Options` on the endpoint can stop the OP from embedding the iframe; never disable CSP site-wide just to fix one endpoint.
4. **Ad/tracking blockers, network, or navigation:** URIs may never be called; tabs can close mid-load.
5. **Timing:** an RP may respond slowly or be mid-deploy; browsers have no reliable "reached all RPs" guarantee solely from rendering the page.

**Never infer an RP logged out just because the OP displays "You are signed out."** The OP may have ended SSO while the iframe to the RP never loaded.

### Without a cookie, use the `sid` query to delete sessions?

**Never do this blindly.** Because `sid` is a self-submitted query value, any attacker who learns/guesses a session identifier can invoke the endpoint and cause **logout CSRF or session-targeted DoS**. Front-channel carries no standard signed JWT; restrict handling to trusted browser session context, notification-source policies, and supplementary controls if needed. If the exact session cannot be safely identified, **do not bulk-delete sessions via self-asserted queries**.

Architectures requiring reliable logout when browsers block cookies should prefer **back-channel** with signed Logout Tokens or managed session timeouts/reauthentication, instead of disabling authentication on a GET endpoint.

## 7. Front-channel and the special CSRF problem

In ordinary local logout, apps should use **POST + CSRF token** with session cookies. However, front-channel logout is designed for the browser to **GET a logout URI from the OP's context**—a cross-site protocol flow by nature.

Reusing a single `GET /logout` endpoint for both users and OP front-channel easily leads to:

~~~text
Attacker places:
  <img src="https://invoice.example.test/logout">

Victim browser loads image:
  GET /logout

If app deletes every session on GET:
  Victim gets logged out unexpectedly (logout CSRF).
~~~

**Separate the two endpoints:**

~~~text
POST /logout
  User-initiated RP local logout, checks CSRF/session.

GET /oidc/frontchannel-logout
  Dedicated endpoint for OIDC signals, performs bounded
  session mapping and does not assume every GET is valid.
~~~

The `iss`/`sid` signals in front-channel can assist correlation, yet **do not replace signatures**. Do not assume `Referer`/`Origin` HTTP headers are always present or sufficient for protection since they may be absent, stripped by policy, or fail to prove end-user intent; if used, treat them only as supporting signals in your threat model.

### Front-channel status: what suffices to say "logged out"?

An RP may return HTTP 200/204 after handling the logout URI, yet that HTTP response **does not prove** all other browser tabs/tokens/grants were invalidated. Inspect the session store to confirm the exact RP session was invalidated. Front-channel should be paired with **session TTLs** and OP state checks when needed, never relying solely on a one-shot iframe.

## 8. Back-channel Logout Token: JWT structure and POST protocol

Per **OpenID Connect Back-Channel Logout 1.0**, the OP calls the RP's registered endpoint via **HTTP POST** with form parameter `logout_token`. This is an **event notification JWT**, not a cookie, access token, authorization code, or ordinary OIDC ID token.

~~~http
POST /oidc/backchannel-logout HTTP/1.1
Host: invoice.example.test
Content-Type: application/x-www-form-urlencoded
Accept: */*

logout_token=<url-encoded-signed-jwt>
~~~

The RP must extract **exactly one** `logout_token` parameter, parse per HTTP form encoding, enforce request size limits, and validate the token. Never accept the token from query strings/URLs or custom headers unless an extension protocol was explicitly registered and fully validated by both parties.

### Illustrative Logout Token payload

~~~json
{
  "iss": "https://login.example.test",
  "aud": "invoice-web",
  "iat": 1800000000,
  "jti": "logout-event-random-001",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  },
  "sub": "user:an",
  "sid": "op-session-789"
}
~~~

This is **an illustrative JSON payload only**, without a JWS signature. A real Logout Token must be processed as a JWT per OP/RP configuration, with cryptographic verification and claim checks; **never** read the payload and blindly trust it as a logout event.

| Claim | Required/conditional | Must validate |
|---|---|---|
| **`iss`** | Required | Issuer string **exact-matches** registered OP |
| **`aud`** | Required | Contains this RP's `client_id` in audience |
| **`iat`** | Required | NumericDate event issuance time, within acceptable time/replay window |
| **`jti`** | Required | Unique event ID; prevent duplicate/replay processing in controlled storage |
| **`events`** | Required | Contains member `http://schemas.openid.net/event/backchannel-logout` with empty JSON object per profile |
| **`sub`** | Optional; **at least one of `sub` or `sid` required** | Subject under issuer; bind to right user/session |
| **`sid`** | Optional, yet required if RP registered session-required | OP session identifier; map to exact RP session |
| **`nonce`** | **Must NOT be present** | A Logout Token with `nonce` violates the OIDC Back-Channel Logout profile |
| `exp` | Optional per profile | If present, check expiration per JWT/policy; reject expired events |

### Why is a Logout Token not an ID token?

An ID token proves an **authentication event** to an RP under login protocols and dedicated validation. A Logout Token signals **session termination**, carrying a specific `events` claim, replay-preventing `jti`, and **no `nonce`**. It grants no API access; never store it as an access token or send `Authorization: Bearer <logout-token>` to call Resource Servers.

Conversely, an **old ID token** is not a Logout Token simply because it contains `iss`/`sub`/`sid`. The RP must verify **event type and token purpose** to prevent token substitution.

## 9. Mandatory Logout Token verification pipeline

A secure RP processes events in distinct steps, failing closed before touching the session store:

1. **Select OP from trusted registration/trust context**, never trusting a token-supplied `iss` to fetch JWKS from an arbitrary hostname.
2. **Parse JWT with size/complexity limits**, rejecting malformed tokens, `alg=none`, non-allowlisted keys/algorithms, or headers enabling SSRF/key substitution.
3. **Verify signature (or mutually configured JWT security processing)** against trusted OP keys from verified metadata/JWKS; support controlled rotation.
4. Check **`iss` exact match** and **`aud` contains RP client ID**; reject audiences of other RPs.
5. Check **reasonable `iat` and event acceptance window**, plus `exp` if present; reject overly stale notifications.
6. Check **nonempty/unique `jti`** and guard against duplicates/replays scoped to `issuer + audience + event ID`.
7. Check **`events`** contains `http://schemas.openid.net/event/backchannel-logout` with schema-valid value; **reject if `nonce` is present**.
8. Require **at least `sub` or `sid`**; if both exist, verify they **match the same session mapping**.
9. Identify exact RP session(s) for **`issuer + subject/sid + client`**; invalidate **atomically** per scope and policy.
10. Record processing outcome, idempotency, and audit; return HTTP response per profile **without** putting tokens/PII in the body.

### Invalid tokens must never become session-deletion commands

~~~text
UNSAFE:
  parseUnsignedJwtPayload(logout_token)
  sessionStore.deleteAllSessionsFor(payload.sub)

SAFE:
  verify Logout Token JWS and all OIDC logout claims
  bind verified issuer/client/sub/sid to RP session(s)
  invalidate only matched sessions, idempotently
~~~

If no RP session matches, the RP can treat it as a valid notification with **no sessions to delete** (per contract/idempotency); never pick "the most recent session" or "all sessions" just to make the event do something.

### Audience validation is critical in multi-RP setups

An OP might send Logout Token `aud=invoice-web` to RP A. If an attacker forwards that exact JWT to RP B, RP B **must reject it** because its client ID is `reports-web`. A valid OP signature **does not replace audience validation**.

### Where is event `jti` used?

`jti` identifies **one logout event**, not a revoked access token's ID. The RP can use a deduplication store with an appropriate TTL to remember processed `issuer/client/jti`. Retries of an event after timeouts should be **idempotent**, while preventing replays that skew audits, quotas, or multi-session states.

## 10. Back-channel session targeting: `sub`, `sid`, and consistency

**`sid`** is especially useful when a user holds multiple sessions for the same RP or multiple devices:

~~~text
RP session store:
  S1: issuer=OP-A, subject=An, opSid=O1, device=laptop
  S2: issuer=OP-A, subject=An, opSid=O2, device=phone
  S3: issuer=OP-A, subject=Binh, opSid=O3, device=laptop
  S4: issuer=OP-B, subject=An, opSid=O4, device=tablet
~~~

**Logout Token `iss=OP-A`, `sub=An`, `sid=O1`** → only matching session S1 (or the exact set of sessions sharing that OP sid per policy) is invalidated.

**Logout Token `iss=OP-A`, `sub=An` without `sid`** → per profile, the RP may end An's RP sessions authenticated by OP-A; if the app registered as requiring specific sessions, **missing sid** must be rejected per session-required contract.

**Logout Token with only `sid=O2`** → the RP can locate the exact session via issuer and sid if mapping is trustworthy, never inventing another subject. If both `sub` and `sid` exist and conflict with the session store, **reject** rather than using one field and ignoring the other.

### Why not use `sub` alone across multiple OPs?

`sub` is only unique within an **issuer context**, not across Identity Providers. `sub="12345"` at OP-A can be a completely different person from `sub="12345"` at OP-B.

~~~text
WRONG CACHE INDEX:
  subject -> all sessions

SAFER INDEX:
  issuer + client_id + subject -> eligible RP sessions
  issuer + client_id + sid -> eligible RP sessions
~~~

When receiving back-channel events after account switches, merged identities, or tenant changes, apply exact **subject mapping** and policies. An An logout in organization A must never log out Binh or a tenant B user merely due to a matching email/username.

## 11. Delivery: back-channel is better, yet not "100% guaranteed"

Because back-channel is server-to-server, the OP can observe HTTP statuses/timeouts and design retries/audits. Still, failure modes exist:

| Incident | Risk | Required design |
|---|---|---|
| RP logout endpoint downtime | OP fails to deliver notification | Bounded retries, durable delivery policy, alerts |
| OP timeout after RP already invalidated | OP thinks it failed and retries | Idempotency via `jti`/session state |
| RP receives two concurrent notifications | Race or double processing | Atomic state transitions/dedupe |
| Late event arrives after user re-logged in | Might wrongly delete new session | Map `sid`, issuer, session generation, and event timestamp |
| Event has `sub` but no `sid` | Affects all subject sessions if policy permits | Clear scope in registration/policy, avoid arbitrary fallback |
| OP signer key rotation | Verification fails if JWKS stale | Trusted JWKS refresh per policy, never fail-open |
| OP sends JWT with wrong audience | Another RP could misprocess | Strict `aud` check |
| Excessive OP retries | RP flooded | Rate limits, fast-path dedupe, bounded queues |
| RP already deleted session | No-op event treated as fatal error | Proper idempotent handling/ack |

### What does a success response confirm?

The RP returns HTTP **200** after validating the event and executing invalidation per contract. That is an **acknowledgement of notification processing**, not proof that:

- All other RP sessions are logged out.
- The OP revoked all access/refresh tokens.
- Self-contained JWTs are no longer accepted by offline RSs.
- The user cannot start a new login using another session/credential.

For transient errors, OP/RP need clear retry and monitoring processes. The logout spec does not automatically create a distributed transaction across the OP, every RP, and every Resource Server.

### Processing deadlines and late-arriving events

An event whose `iat` is older than the allowed window can be rejected by policy to curb replay. Yet if infrastructure has long retries, make an **explicit design decision**: support verifiable durable delivery queues, or session TTL/reconciliation approaches; never open an infinite JWT window just to accept arbitrarily late events.

## 12. Front-channel can be spoofed: threat model and defenses

A front-channel URI must be safe when called from **any browser**. Never code logic like:

~~~text
GET /oidc/frontchannel-logout?iss=OP-A&sid=O1

deleteEverySessionWhoseOpSidIs(O1)
return 200
~~~

The issue: any attacker can send GET with self-declared `iss` and `sid`. Even though session identifiers are hard to guess, they can leak in URL logs, analytics, or debugging. There is **no signature** as in back-channel for the RP to verify the OP truly sent the request.

### Defenses by requirement

- If using browser cookies: invalidate **only the validly identified browser session**, correlating/`iss`/`sid` against the mapping; note third-party cookies may be absent.
- If session-specific logout is mandatory while cookies are unreliable: use **back-channel signed Logout Tokens** instead of trusting query `sid`.
- If front-channel is used solely as a **hint signal**: mark client-side state for rechecking or navigate to a protected flow, never deleting other server sessions from unauthenticated queries.
- Rate-limit requests, avoid responses revealing which sessions exist, and return no PII or tokens.
- Separate request handlers from browser CSRF-protected local logout; configure endpoint-specific CSP/iframe policies without disabling protection headers domain-wide.

**Remember:** Even if `iss` looks like a valid HTTPS URL, it is still just a **string passed in the request**—it does not turn an HTTP GET into an OP-signed notification.

### There is no "use CORS" fix to authenticate the sender

CORS primarily governs whether JavaScript from one origin may read responses from another origin. It provides no signature or guarantee that a GET/iframe request truly originated from the OP. When strong authentication and precise session scoping are required, **back-channel signed Logout Tokens** are the right choice.

## 13. Comparing with RP-Initiated Logout and Session Management

**RP-Initiated Logout** answers: *"How does an RP ask the OP to end an SSO session?"* It usually starts with a browser redirect to `end_session_endpoint`.

**Front-Channel Logout** answers: *"How does the OP use the browser to notify RPs of a logout event?"*

**Back-Channel Logout** answers: *"How does the OP send an authenticated JWT event directly to an RP backend?"*

**OIDC Session Management** is a separate mechanism to monitor login state changes via session/user-agent signals per profile; do not confuse it with the OP sending Logout Tokens over back-channel.

~~~mermaid
flowchart TD
    U["User clicks logout at RP A"] --> RP["RP A invalidates local session"]
    RP --> RI["OP SSO logout requested?"]
    RI -- "Yes" --> OP["RP-Initiated Logout → OP end_session_endpoint"]
    RI -- "No" --> END["Logout RP A only"]
    OP --> F{"OP and RP chosen notification mechanism"}
    F -- "Front-channel" --> B["Browser loads RP logout URIs"]
    F -- "Back-channel" --> C["OP POSTs signed Logout Tokens to RP backends"]
    F -- "Both/other" --> M["Per actual registered profile"]
    B --> S["RPs invalidate matching sessions"]
    C --> S
    M --> S
    S --> G["If needed: separate AS token revocation and RS revocation enforcement"]
~~~

This diagram shows an **orchestration possibility**, not a guarantee that the OP always sends both notifications. Which mechanisms are supported depends on OP discovery, RP registration, and the logout trigger flow.

### `post_logout_redirect_uri` differs from logout notification URIs

`post_logout_redirect_uri` is where the OP can return the browser **after RP-Initiated Logout**; it is neither `frontchannel_logout_uri` nor `backchannel_logout_uri`. Configure all three per their profiles and never accept self-declared redirect URIs without registration checks.

## 14. Token revocation: a different step from logout notifications

Even after an RP receives front/back-channel logout and invalidates its RP session, **already-copied** bearer access tokens may still work. OAuth **RFC 7009** provides a revocation endpoint so authorized clients can ask the AS to invalidate tokens.

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.test
Authorization: Basic <redacted-authorized-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-refresh-token>&token_type_hint=refresh_token
~~~

| Action | Target of execution | Result |
|---|---|---|
| OP ends SSO cookie | OP | That OP SSO session is gone |
| OP triggers front-channel GET | Browser to RP | RP **may** invalidate session if safely identifiable |
| OP sends back-channel Logout Token | OP to RP backend | RP verifies and invalidates matching sessions |
| RP deletes session cookie/server state | RP | Client cannot use old RP session |
| RP revokes refresh token | AS | Refresh token/grant invalidated per AS policy |
| RS checks `active=false` or denylist | RS | Access token blocked once RS knows revoked state |

**RFC 7009 HTTP 200** may be returned even when a token does not exist, to avoid a token-validity oracle. It does not promise **every RS immediately stopped accepting JWTs**.

### Offline JWTs vs. opaque tokens

| Access token | How RS verifies | After logout/AS revoke |
|---|---|---|
| **Opaque/reference** | Introspection to AS (possibly cached) | Can reject early via `active=false`; delay equals cache/propagation |
| **Offline JWT validation** | Signature/JWKS, issuer, audience, `exp`, scope | Issued tokens may still be accepted until `exp` without revoke state |
| **JWT + denylist/introspection** | Combines signature and revocation state | Can block early if RS gets timely signal |
| **Sender-constrained (DPoP/mTLS)** | Token validation and sender proof/cert | Hard to reuse bare token copy, yet logout/revoke policy still needed |

**Never call an OIDC Logout Token an access token**, and never assume AS refresh-token revocation automatically kills active RP session cookies. Both coordination paths may be needed depending on policy.

## 15. Java 17: handling back-channel logout with verified events

The illustrative code below **processes business state only after a trusted OIDC/JWT library has cryptographically verified the JWT**. Never hand-roll JWT signature verification, and never fetch public keys from attacker-supplied `jku`/`jwk` headers.

Assume the RP has **one trusted OP and one client ID**, with a shared session store and idempotency/replay guard across replicas.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Set;

// Constructed ONLY after JOSE/OIDC library verifies the JWT.
record VerifiedLogoutEvent(
    String issuer,
    Set<String> audiences,
    Instant issuedAt,
    Instant expiresAt,
    String eventId,
    boolean correctBackchannelEvent,
    boolean hasNonce,
    String subject,
    String opSessionId
) {}

record BackchannelPolicy(
    String trustedIssuer,
    String rpClientId,
    Duration maximumEventAge,
    Duration allowedClockSkew,
    boolean requireSid
) {}

interface TrustedLogoutTokenVerifier {
    // Verify signature, allowed alg/key, issuer, audience,
    // required OIDC logout claims/types/events, and JWT format.
    VerifiedLogoutEvent verify(String signedLogoutToken);
}

interface LogoutSessionStore {
    // In ONE atomic transaction/operation:
    // - deduplicate issuer+RP+jti in a bounded replay window;
    // - map issuer+RP+sub/sid to the exact RP session(s);
    // - if both sub and sid exist, require consistency;
    // - invalidate valid session(s);
    // - mark event processed in the same transaction.
    //
    // DUPLICATE: already processed; idempotent no-op.
    // NO_MATCH: no valid session; do not delete broadly.
    ApplyResult applyAtomically(VerifiedLogoutEvent event);
}

enum ApplyResult { INVALIDATED, NO_MATCH, DUPLICATE }

final class BackchannelLogoutHandler {
    private final TrustedLogoutTokenVerifier verifier;
    private final LogoutSessionStore sessions;
    private final BackchannelPolicy policy;
    private final Clock clock;

    BackchannelLogoutHandler(
        TrustedLogoutTokenVerifier verifier,
        LogoutSessionStore sessions,
        BackchannelPolicy policy,
        Clock clock
    ) {
        this.verifier = verifier;
        this.sessions = sessions;
        this.policy = policy;
        this.clock = clock;
    }

    ApplyResult handle(String signedLogoutToken) {
        VerifiedLogoutEvent event = verifier.verify(signedLogoutToken);
        if (!policy.trustedIssuer().equals(event.issuer())) {
            throw new SecurityException("Unexpected logout issuer");
        }
        if (event.audiences() == null ||
            !event.audiences().contains(policy.rpClientId())) {
            throw new SecurityException("Wrong logout audience");
        }
        if (!event.correctBackchannelEvent() || event.hasNonce()) {
            throw new SecurityException("Invalid logout event claims");
        }
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new SecurityException("Missing jti");
        }
        if (event.subject() == null &&
            event.opSessionId() == null) {
            throw new SecurityException("Missing sub and sid");
        }
        if (policy.requireSid() && event.opSessionId() == null) {
            throw new SecurityException("Session ID required");
        }
        if (event.issuedAt() == null) {
            throw new SecurityException("Missing iat");
        }

        Instant now = clock.instant();
        Duration age = Duration.between(event.issuedAt(), now);
        if (age.compareTo(policy.allowedClockSkew().negated()) < 0 ||
            age.compareTo(policy.maximumEventAge()) > 0) {
            throw new SecurityException("Stale or future logout event");
        }
        if (event.expiresAt() != null &&
            !now.isBefore(event.expiresAt())) {
            throw new SecurityException("Expired logout token");
        }

        // Only mutate sessions after all checks above pass.
        return sessions.applyAtomically(event);
    }
}
~~~

### Production parts omitted from the snippet

- `TrustedLogoutTokenVerifier` must be backed by a **JOSE/OIDC library**, verifying JWS/JWE per trust contract, signatures, issuer/audience, JSON types, event objects, absent `nonce`, key rotation, and algorithm policy. `verify()` **must never** just Base64-decode.
- `BackchannelPolicy` must be initialized from **trusted issuer and RP registration** config, never read from JWTs or HTTP queries.
- `LogoutSessionStore.applyAtomically()` must validate **`issuer+client+sub/sid`** against real sessions; accept `sid` only for the matching issuer, reject or skip deletion if `sub`/`sid` conflict, and keep dedupe and invalidation atomic.
- `maximumEventAge`, `allowedClockSkew`, and dedupe TTL must be reviewed against retry/delivery policies—non-negative and reasonably bounded.
- The snippet lacks HTTP handlers, TLS/proxy config, rate limiting, storage cleanup, distributed tracing, privacy/auditing, and secure retries/cancellation. Do not deploy verbatim as a production API.

**Why must dedupe + session invalidation be atomic?**

~~~text
WRONG:
  mark jti=J1 processed
  crash before invalidating RP session S1
  OP retries J1
  handler sees processed -> ignores
  S1 remains active

RIGHT:
  transaction:
    verify jti not yet processed
    invalidate matching RP sessions
    record jti processed
  commit atomically
~~~

Across separate Redis + SQL stores, a single ACID transaction may be unavailable; in that case, design **idempotent state transitions, outbox/inbox, reconciliation**, and controlled retries instead of pretending atomicity spans two systems.

## 16. Spring Security: session configuration and logout endpoint integration

In a Spring Boot 3 / Spring Security 6 RP, the application normally already has a **`SecurityFilterChain`, OAuth2 Login/OIDC client registrations, and session handling**. Maintain clear boundaries:

1. **Local logout:** use Spring Security logout handlers to invalidate `HttpSession`/SecurityContext and delete matching cookies; enforce CSRF on browser POSTs.
2. **RP-Initiated Logout:** if OP SSO logout is needed, use `OidcClientInitiatedLogoutSuccessHandler` with `end_session_endpoint` metadata and registered `post_logout_redirect_uri`.
3. **Front-channel:** dedicated GET endpoint, never reopening `/logout` to arbitrary GETs; handle only RP sessions that the request can **safely** identify.
4. **Back-channel:** dedicated POST endpoint accepting form `logout_token`, fully verifying the Logout Token and invalidating the session store by `issuer/sub/sid`.
5. **AS token revocation:** separate adapter sending RFC 7009 requests over HTTPS with client authentication when required by policy.

### Illustrative wiring pseudocode for back-channel endpoint

This is a **Spring MVC interface illustration**, not a complete Spring Security back-channel configuration:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class OidcBackchannelController {
    private final BackchannelLogoutHandler handler;

    OidcBackchannelController(BackchannelLogoutHandler handler) {
        this.handler = handler;
    }

    @PostMapping(
        path = "/oidc/backchannel-logout",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    ResponseEntity<Void> logout(
            @RequestParam("logout_token") String logoutToken) {

        handler.handle(logoutToken);
        // Never log JWTs or sensitive session identifiers.
        return ResponseEntity.ok().build();
    }
}
~~~

**Security configuration warnings:**

- This endpoint is **server-to-server** and normally **has no browser CSRF token**; it may require a **narrowly scoped CSRF exception for this exact path/method**, never disabling CSRF across the entire app. How exceptions and auth apply depends on Spring version/profile.
- If the default filter chain requires a browser login session to reach the endpoint, the OP will be blocked. The endpoint must permit incoming HTTP requests **while validating the JWT before modifying any session**. "`permitAll()` at the network layer" does not mean trusting arbitrary POSTs.
- If your Spring Security version provides **supported built-in OIDC back-channel logout integration**, prefer the maintained framework/SDK over writing custom JWT verification. Verify the exact contract and version configuration in your deployment environment.
- Enforce request size limits, content types, rate/connection limits, and never leak subject/session info back to callers.
- With multiple replicas, the session store **must be shared** or invalidations broadcast to owning nodes; invalidating only in-memory on the node receiving the POST can leave sessions alive on other nodes.
- When supporting both local and back-channel logout, session termination logic should be idempotent, yet **never** allow front-channel GET to impersonate a JWT-backed back-channel POST.

### Front-channel handler must not accept `sid` as admin authority

~~~text
Bad:
  @GetMapping("/oidc/frontchannel-logout")
  deleteEverySessionFor(request.query.sid)

Better:
  establish trusted browser session context if available
  compare issuer/sid to that current session
  invalidate only when policy allows
  otherwise no broad delete; rely on signed back-channel
~~~

Having `permitAll()` on the GET endpoint in Spring Security is no proof the OP is behind the request. **The front-channel protocol provides no cryptographic authentication for URL queries by default.**

## 17. Synchronizing multiple tabs, multiple devices, and multiple issuers

### One browser, two tabs on the same RP

If tabs share an RP session cookie, once the server-side session is invalidated, **the next request** from either tab is rejected per the session store. Still, an inactive tab's UI may keep showing an old page in memory until a request runs.

The application can use browser **`BroadcastChannel`** or other client-side notifications to refresh UI across same-origin tabs. This is purely **UX synchronization**; API access must be enforced by the backend/RS regardless of whether a tab received the notification.

### Two devices with different OP `sid`s

~~~text
Laptop browser: OP sid=O1, RP session=S1
Phone browser:  OP sid=O2, RP session=S2

Logout Token with sid=O1:
  Invalidate S1.
  Keep S2 if policy is to log out session O1.

Logout Token with only sub=An:
  May invalidate both S1 and S2 per RP/OP profile,
  if RP accepts subject-wide logout.
~~~

Never claim "log out all devices" if the OP only emits an event for `sid=O1` and the RP has no handling for remaining sessions.

### Multiple issuers

~~~text
OP-A: issuer=https://login-a.example.test, sub=42, sid=A1
OP-B: issuer=https://login-b.example.test, sub=42, sid=B1

Logout Token signed by OP-A:
  RP only invalidates sessions linked to OP-A.
  OP-B session stays untouched absent separate legitimate policy.
~~~

**`sub` is not a global user ID.** Multi-tenant/multi-issuer RPs must manage trust policies, issuer mappings, key sets, and session indexes carefully. Compromising one OP registration or endpoint must never control sessions of another OP.

## 18. Metrics, auditing, and troubleshooting delivery issues

| Signal | Purpose | Security note |
|---|---|---|
| `oidc_frontchannel_request_total` | Whether browsers loaded the notification URI | Never log raw `sid`/sensitive queries |
| `oidc_frontchannel_session_match_total` | Whether trusted session context allowed invalidation | Do not equate request count with logged-out sessions |
| `oidc_backchannel_received_total` | OP delivered Logout Tokens to RP | Group by verified issuer/client registration |
| `oidc_logout_jwt_invalid_total` | Invalid signature/iss/aud/events/nonce | Never log raw JWTs |
| `oidc_logout_event_duplicate_total` | OP retries or event replays | Dedupe by `jti` in ACL-protected audit store |
| `oidc_backchannel_delivery_lag_seconds` | Latency from `iat` to processing | Apply clock-skew policy |
| `rp_sessions_invalidated_total` | Sessions actually invalidated | Never expose user/session IDs in metric labels |
| `oidc_logout_no_matching_session_total` | No session found to terminate | Normal if session already expired |
| `oauth_revoke_requested_total` | RFC 7009 requests sent to AS | Do not infer RS rejected tokens |
| `rs_revocation_propagation_seconds` | Time until APIs reject revoked tokens | Measure per API/AS/token profile |

### Two incidents to diagnose separately

**Incident A — OP logged out, yet an RP tab keeps using its session:**

- Check whether the RP registered the right logout URI.
- For front-channel, check if the browser loaded the iframe, SameSite/third-party cookie blocks, CSP frame policy, and network.
- For back-channel, inspect HTTP POSTs to the RP, JWT validation, issuer/sub/sid mapping, session store, and duplicate event handling.
- Check whether the RP invalidated **the session server-side**, not just sending Set-Cookie in one tab.

**Incident B — RP logout succeeded, yet an access token still calls APIs:**

- Check if the AS revoked the access/refresh token or grant per policy.
- Check whether the RS uses offline JWTs, introspection caches, or denylists; does measured revocation lag meet SLO?
- Verify whether tokens are Bearer or sender-constrained, whether audience/scope remain valid, and whether an attacker copied the token before logout.

Never use the success of **front/back-channel logout** to conclude that **token revocation** has been solved.

### Safe logging

~~~text
GOOD:
  event=oidc_backchannel_logout_processed
  issuer_alias=corporate-op
  rp_client=invoice-web
  result=invalidated
  affected_session_count=1
  correlation_id=<random-id>

BAD:
  logout_token=<raw-jwt>
  sid=<raw-op-session-id> in public metrics
  sub/email/tenant PII in tracing without ACLs
  refresh_token=<raw-token>
  Authorization: Bearer <raw-access-token>
~~~

## 19. Front-channel and back-channel test matrix

System assumptions:

~~~text
OP Issuer: https://login.example.test
RP A: invoice-web, https://invoice.example.test
RP B: reports-web, https://reports.example.test
RP session A: S1 (sub=An, OP sid=O1)
RP session B: S2 (sub=An, OP sid=O1)
Other user RP: S3 (sub=Binh, OP sid=O3)
Logout Token JWT: expected aud=invoice-web at RP A
Invoice API audience: invoice-api
~~~

| Test case | Setup | Expected result |
|---|---|---|
| **Valid front-channel with cookie** | Browser loads URI, RP identifies S1 properly | Invalidates S1, keeps S3 |
| **Front-channel missing cookie** | Browser blocks third-party cookie | Does not bulk-delete from self-asserted `sid` |
| **Front-channel SameSite=Lax** | Cross-site iframe omits cookie | Detects UX limit; does not claim guaranteed logout |
| **Frame blocked by CSP** | Browser refuses to load RP iframe | Detects delivery failure and triggers designed fallback |
| **Front-channel forged query** | Attacker sends `iss`/`sid` | Does not treat query as proof to delete other sessions |
| **Repeated front-channel GET** | Browser loads URI twice | Idempotent, leaves other sessions intact |
| **Front-channel logout CSRF** | External site embeds URI as image | Cannot wipe all sessions via unsigned query |
| **Front-channel wrong `iss`** | Issuer does not match session | Does not invalidate trusted session |
| **Front-channel wrong `sid`** | Session ID does not belong to cookie session | Does not invalidate other sessions |
| **Front-channel network outage** | RP A fails to answer iframe | RP A may keep session; needs proper fallback/SLO |
| **Back-channel valid JWS** | Signed Logout Token, valid claims | Invalidates matching RP session |
| **Missing `logout_token`** | POST form omits parameter | Rejects request, no state change |
| **Duplicate form token** | POST carries two `logout_token` params | Does not pick one arbitrarily; rejects ambiguous request |
| **Malformed JWT** | Invalid JWT/JWE structure | Rejects |
| **JWT alg=none** | Unsigned logout token | Rejects |
| **JWT signed with attacker key** | `kid` looks right yet untrusted key | Rejects; never fetches JWKS from token-supplied URL |
| **JWT OP key rotation** | Signed by new key in trusted JWKS | Performs trusted refresh/verify per policy |
| **Mismatched `iss`** | Logout Token from another issuer | Rejects |
| **`aud` targeting RP B** | RP A receives `aud=reports-web` token | Rejects despite valid signature |
| **Missing `iat`** | Logout Token lacks issuance time | Rejects |
| **Stale `iat`** | Replay past policy window | Rejects/reconciles per design |
| **Unusual future `iat`** | Exceeds clock skew | Rejects |
| **Missing `jti`** | No event identifier | Rejects |
| **Duplicate `jti`** | OP retries same token | Idempotent, no double-invalidation |
| **Missing `events`** | Lacks backchannel-logout marker | Rejects |
| **Wrong event URI** | `events` holds another event type | Rejects |
| **Wrong `events` value** | Value is not empty JSON object per profile | Rejects |
| **Contains `nonce`** | Logout Token includes nonce | Rejects per profile |
| **Missing both `sub` and `sid`** | Cannot identify user/session | Rejects |
| **`sid` only** | Valid session-specific event | Invalidates exact session O1 of issuer |
| **`sub` only** | OP sends subject-wide logout | Invalidates sessions matching issuer+subject per policy |
| **Session-required missing sid** | RP registration requires sid | Rejects under-specified event |
| **Conflicting `sub`/`sid`** | sid O1 belongs to An, sub=Binh | Invalidates no session; alerts |
| **Same sub across issuers** | OP-A and OP-B both use sub=42 | No cross-issuer invalidation |
| **No matching session** | RP session already expired | Safe no-op and audit per policy |
| **RP crashes after receiving event** | Invalidation uncommitted | Retry is not lost due to marking jti before session |
| **Two RP nodes process same event** | Concurrent delivery | Atomic idempotency, no out-of-scope session deletion |
| **JWT access token stays valid** | RP logs out, RS verifies signature offline | Documents acceptance window until expiry without revoke state |
| **Opaque access token revoked** | RS introspection active=false | RS rejects |
| **Bearer token replay** | Attacker copies access token before logout | Logout token does not stop bearer reuse if RS lacks revocation |
| **Logout vs. new login race** | OP sends late event after user gets new session | sid/generation mapping avoids deleting new session |
| **401 from AS introspection** | RS credential error | Fails closed; never lets RP logout make token active |
| **Logs/telemetry** | Inspect HTTP logs, APM, errors | Zero raw logout_token/access/refresh tokens |

### Concurrency tests missed by sequential unit tests

~~~text
T0: OP sends event J1 for session S1.
T1: RP-1 starts validating J1.
T2: RP-2 also receives J1 from OP retry.
T3: RP-1 invalidates S1, marks J1 consumed.
T4: RP-2 sees jti already processed, exits idempotently.

Assert:
  S1 inactive.
  S2/S3 unaffected unless same target scope.
  jti processed exactly once as a state transition.
  No path can mark J1 done while leaving S1 active after a crash.
~~~

## 20. Case exercises: browser blocks iframes, OP resends Logout Token

An uses the same OP to log into Invoice Web and Report Portal. The OP ends SSO and tries front-channel notification, yet Safari/a privacy-focused browser blocks third-party cookies in iframes. The OP then sends a back-channel notification to Invoice Web, whose first request times out.

**Q1. Once the OP logs out SSO, are Invoice Web and Report Portal guaranteed to log out too?**

**No.** The OP ends the OP session; RPs only log out when they receive and process notifications, or enforce separate session expiry/revalidation policies. Front-channel may fail to identify sessions due to blocked cookies.

**Q2. Can the RP read `sid` from the front-channel query, look up all sessions with that sid, and delete them?**

**Never trust arbitrary queries as authentication proof.** Without a valid browser session context, signed back-channel or other protections are needed; never turn a GET endpoint into a logout DoS tool.

**Q3. The first back-channel request invalidated S1, yet the OP timed out and retried the same `jti`. What now?**

The RP should return an idempotent outcome for the already-processed event, **not** delete extra out-of-scope sessions and not fail merely because the notification arrived twice.

**Q4. What if the RP saved "J1 processed" before updating the session and crashed in between?**

That is a bug: OP retries would be skipped while S1 stayed active. Deduplication and invalidation must be atomic or use a reliable retry/recovery pattern.

**Q5. RP A receives a JWT with a valid OP signature, yet `aud=reports-web`. Should it process it?**

No, because the Logout Token was issued for **RP B**, not RP A. Audience must be checked against the endpoint's exact client registration.

**Q6. An event has `sub=An` and `sid=O2`, yet session O2 belongs to Binh. Should it pick sub or sid to delete?**

No. The two identifiers conflict; the RP must reject/ignore the event to avoid deleting the wrong account and investigate the mapping.

**Q7. After RP A invalidates S1, can bearer token A1 copied by an attacker still work at Invoice API?**

Yes, especially if the RS verifies JWTs offline and `exp` has not passed. Logout notifications do not replace token revocation at the AS and revocation checks at the RS.

**Q8. What if Report Portal uses a `sub` from another issuer that collides with An's `sub`?**

Never merge them. Subjects must be scoped by **`issuer + sub`**; an OP-A event must never delete an OP-B session.

**Q9. Does front-channel require opening CORS `*` so the browser can load iframes?**

No. CORS does not authenticate logout URIs and does not solve third-party cookie blocking. Address browser navigation/embedding, cookie attributes, and frame policies properly.

**Q10. If a product promises "Immediate logout across all devices", are the two logout protocols alone sufficient?**

No. You must define OP/RP session scope, multi-device coverage, refresh/access grant revocation, RS ability to reject issued tokens, undelivered events, and **measurable SLOs**.

## 21. Production OIDC logout deployment checklist

1. **Distinguish scopes:** Does the system clearly separate local RP logout, OP SSO logout, federated RP notifications, and OAuth token revocation?
2. **Profile-matched registration:** Are `frontchannel_logout_uri`/`backchannel_logout_uri`/`*_session_required` agreed between OP/RP, and does discovery metadata match?
3. **HTTPS and trusted endpoints:** Are logout URIs RP-controlled, free of open redirects/SSRF, and immune to caller-supplied issuer/JWKS overrides?
4. **Front-channel limits documented:** Are browser iframes, third-party cookies, SameSite, and CSP accounted for as potentially dropping delivery or cookies?
5. **Front-channel never trusts queries as signatures:** Are GET `iss`/`sid` checked against context so forged values cannot delete other sessions?
6. **Separate local/notification endpoints:** `POST /logout` for users with CSRF protection; separate `GET frontchannel`; `POST backchannel` with JWT validation?
7. **Back-channel HTTP format:** Does the OP send form `logout_token` to the registered backend endpoint with size/content-type limits?
8. **Real JWT verification:** Signature/alg/keys from trusted OP, rejecting `alg=none` or token-chosen `jku`/JWKS?
9. **Required claims:** Validate `iss`, `aud`, `iat`, `jti`, and schema-compliant `events`?
10. **Session identity:** At least `sub` or `sid`; if registration requires `sid`, reject events missing it?
11. **No `nonce`:** Reject Logout Tokens containing nonce; never confuse with ID tokens or access tokens?
12. **`sub`/`sid` consistency:** When both appear, does the RP verify they point to the same verified session/subject?
13. **Issuer/tenant isolation:** Are subjects and OP sids indexed alongside issuer and RP client/tenant context, preventing cross-OP/user deletions?
14. **Dedupe and atomicity:** Does `jti` block duplicates/replays without losing session invalidation vs. event marking during crashes/races across replicas?
15. **Late events:** Do `iat` windows, `exp` if present, session generations, and `sid` mappings prevent newly logged-in users from being wrongly logged out?
16. **Delivery/availability:** Do OP/RP have retries, audits, monitoring, TTLs/fallbacks, and reconciliation when notifications fail?
17. **Sessions truly invalidated:** Does the backend RP session store reject old session handles rather than merely clearing UI/browser cookies?
18. **Token lifecycle handled separately:** Are refresh tokens/grants revoked per policy? Are access tokens rejected by RS within revocation SLO?
19. **JWT/opaque distinguished:** Offline RS JWTs may stay valid until `exp`; opaque/introspection depends on caches and AS availability?
20. **No tokens in logs:** Are raw `logout_token`, ID/access/refresh tokens, and sensitive `sid` excluded from URL logs, APM, metric labels, and tickets?
21. **Real browser testing:** Tested third-party cookie blocking, Safari/Firefox/Chrome privacy modes, CSP frame-ancestors, and SameSite in target environments?
22. **Failure-path testing:** Tested wrong issuer/audience, missing events, invalid signature, nonce, missing sid, replay, multi-device, concurrent logout, and AS outages?

**Takeaway:** **Front-channel logout delivers notifications via the browser, typically using GET/iframes, making it dependent on cookies and user-agent policies; `iss`/`sid` in URLs are not signatures. Back-channel logout uses an OP-issued Logout Token JWT sent via server-to-server POST, where the RP must verify `iss`/`aud`/`iat`/`jti`/`events`, at least one of `sub` or `sid`, and absence of `nonce` before invalidating exact sessions.** Both mechanisms primarily target **ending RP sessions**; **access/refresh token revocation, RS rejection of JWT/opaque tokens, and "log out all devices" scopes still require dedicated architecture, testing, and SLOs**.

### Standards and references

- **OpenID Connect Front-Channel Logout 1.0:** `frontchannel_logout_uri`, `frontchannel_logout_session_required`, browser/iframe notifications, and issuer/session correlation.
- **OpenID Connect Back-Channel Logout 1.0:** `backchannel_logout_uri`, `backchannel_logout_session_required`, Logout Token JWT, `events`, `iss`, `aud`, `iat`, `jti`, `sub`/`sid`, and `nonce` prohibition.
- **OpenID Connect RP-Initiated Logout 1.0:** `end_session_endpoint`, `id_token_hint`, `post_logout_redirect_uri`, and `state` when an RP asks the OP to log out.
- **OpenID Connect Session Management 1.0:** a distinct mechanism for monitoring session state between OP and RP.
- **OpenID Connect Core 1.0:** ID token/issuer/subject/audience validation and how an RP binds sessions to OP authentication.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation endpoint; distinct from OIDC logout signals, and HTTP 200 is not an RS revocation acknowledgement.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` status and revocation latency limits when Resource Servers cache introspection.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, OAuth clients, ASs, and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** risks of copied tokens being reused.
- **RFC 7519 — JSON Web Token (JWT):** JWT time/issuer/audience/id claims and related validation requirements.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** token theft/replay mitigation, refresh token protection, and security boundaries.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained access tokens distinct from OIDC logout signaling.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound access token enforcement.
- **Spring Security Reference — OAuth2 Login, Logout, OIDC Logout:** session invalidation, CSRF, and framework/version-supported logout integrations.
- **OWASP Session Management Cheat Sheet and OAuth 2.0 Cheat Sheet:** browser session/logout, cookie isolation, token storage, incident response, and least privilege.
