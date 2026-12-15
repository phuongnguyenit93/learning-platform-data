# User code and verification URI

## 1. The problem: signing in on input-constrained devices

In the **Device authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we examine how an application running on a **TV, game console, IoT device, or command-line interface** requests API access without requiring the user to type their password directly on that device. This approach is standardized in the **OAuth 2.0 Device Authorization Grant (RFC 8628)**.

For example, Alice opens the **Shop TV** app to view her orders. The TV is awkward for password entry and may lack a suitable browser. Shop TV displays:

~~~text
To connect Shop TV to your account:

1. On your phone or computer, open:
   https://login.example.com/activate

2. Enter the code:
   T8KQ-M7PL

3. Review the app and requested permissions before confirming.

The code expires after a short time.
~~~

Alice uses a **phone** with a browser to open the Authorization Server's address, signs in if needed, enters the code, and decides whether to grant permission to the app on the TV. Once the request is approved, the TV can receive an **access token** to call the API. The TV **never receives Alice's password** during this process.

Two key components appear here:

- **`user_code`**: a short, readable, easy-to-enter code used to **link an action on the second device to a pending authorization request**.
- **`verification_uri`**: the HTTPS address of the Authorization Server that Alice opens on her phone or computer to enter the code, sign in, and review the authorization decision.

**Core point:** entering the right `user_code` does not automatically turn the code into an access token or prove the user is signed in. The code helps **locate the right pairing request**. The Authorization Server still must authenticate the user per policy, display the app/permission context, and record **an approval or denial decision** before issuing tokens.

### Lesson objectives

After this lesson, you will be able to:

1. Distinguish `user_code`, `device_code`, `verification_uri`, `verification_uri_complete`, authorization code, access token, and refresh token.
2. Accurately explain the **device authorization → user verification → token endpoint polling** flow per RFC 8628.
3. Design codes that are easy to enter yet hard to guess, with TTL, rate limiting, single-use, and mapping to the exact request.
4. Explain why a QR/link that pre-fills the code still requires an intentional user confirmation step.
5. Identify **device-code phishing** and scenarios where an attacker tricks a user into authorizing a device that is not theirs.
6. Apply protections for issuer, client, scope, audience, grant state, token storage, and resource/action-level authorization.
7. Design negative tests for wrong codes, code guessing, multiple devices, expired requests, polling, and code replay.

## 2. Roles and values that are easily confused

A device flow typically involves four roles:

| Role | Responsibility in the example |
|---|---|
| **Resource owner** | Alice, who can review and grant access to her data |
| **Device client** | Shop TV, an OAuth client running on the TV with constrained input capabilities |
| **Authorization Server (AS)** | `login.example.com`, generates pairing codes, authenticates Alice, and issues tokens |
| **Resource Server (RS)** | Orders API, accepts only access tokens with the right audience/scope and enforces order permissions |

The phone/browser Alice uses is a **second device** for interacting with the AS, not necessarily the OAuth client receiving the tokens. In the device flow, **the device client is the party polling and receiving the access token**, not the phone browser entering the user code.

### 2.1. Comparing values on the wire

| Value | Who receives it? | Where is it used? | Sensitivity and characteristics |
|---|---|---|---|
| **`user_code`** | Returned by AS to device; device **displays it to user** | Code-entry page at the verification URI | Short, easy to type, at risk of guessing; must enforce attempt limits and expiry |
| **`verification_uri`** | Returned by AS to device | User opens in another browser | HTTPS URL of AS, contains no access token; source must be verified |
| **`verification_uri_complete`** | AS may return to device | Link/QR leading to verification page with pre-filled code or equivalent info | Optional, convenient, but carries the pairing code in URL; must prevent leakage |
| **`device_code`** | Returned by AS to device | Device sends to **token endpoint** when polling | High-entropy value, **never displayed as a user-entry code** |
| **Authorization code** | Another client in Authorization Code flow receives via redirect | Exchanged for code at token endpoint in a separate flow | Not `user_code`; Device Grant needs no browser code redirect back to TV |
| **Access token** | OAuth client after authorization completes | Accesses resource server with matching audience | API credential, JWT or opaque; never placed in URI |
| **Refresh token** | May be issued to client per policy | Requests new access tokens at AS | Potentially long-lived credential; must be protected against theft/replay |
| **ID token** (OIDC) | OIDC client when using appropriate profile | Verifies login info at client | Does not replace an API OAuth access token |

**`user_code` and `device_code` have different roles.** Specifically, `user_code` can be displayed openly on a TV screen for a human to type; `device_code` is a handle for **token endpoint polling**, not sent to the code-entry page as an ordinary UI parameter.

### 2.2. This is not logging in with an OTP on the TV

The user code is **not Alice's password, a login OTP, an MFA code, an account recovery code, or an access token**. Alice enters the user code on the AS page to identify *which request* is awaiting approval.

If a stranger sends Alice a code and tells her "enter this to verify your account", that is a suspicious sign: **the code may belong to a device authorization request initiated by that stranger**.

### 2.3. Device flow differs from Authorization Code + PKCE

| Criterion | Authorization Code + PKCE | Device Authorization Grant |
|---|---|---|
| Browser where user acts | Usually same experience as client/callback | Usually on a **second device** |
| Values seen by user | Login/consent and redirect | **Verification URI + user code** |
| Value client exchanges for token | Authorization code + verifier | **Device code** and client binding |
| How client awaits result | Receives browser callback code | **Polls token endpoint** |
| Notable risks | Code interception, redirect/mix-up, PKCE downgrade | User-code guessing, pairing phishing, polling too fast |
| Tokens received after completion | Access token; ID/refresh when profile permits | Access token; refresh/ID when profile/AS permits |

Never design a TV to simulate a PKCE flow by substituting `user_code` for `authorization_code` and sending it with `grant_type=authorization_code`. Each grant has its own endpoints, data, and rules.

## 3. End-to-end view with user code and verification URI

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant D as Shop TV
    participant AS as Authorization Server
    participant B as Phone Browser
    participant RS as Orders API

    D->>AS: POST /device_authorization (client_id, scope)
    AS->>AS: Generate device_code and user_code, TTL, state PENDING
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display https://login.example.com/activate and T8KQ-M7PL
    D->>AS: POST /token (device_code, grant_type=device_code)
    AS-->>D: authorization_pending

    U->>B: Open verification_uri on phone
    B->>AS: Visit user_code entry page
    U->>B: Enter T8KQ-M7PL
    AS->>AS: Lookup PENDING request, check code/TTL/rate limit
    AS-->>B: Sign in if needed and show Shop TV + requested permissions
    U->>B: Verify right TV and select Approve
    B->>AS: Confirm decision
    AS->>AS: Bind approval to subject, client, scope, and device transaction
    D->>AS: POST /token (poll again at proper interval)
    AS-->>D: Access token once approved
    D->>RS: Authorization: Bearer access_token
    RS->>RS: Validate issuer, audience, time, scope, resource permission
    RS-->>D: Permitted data
~~~

The diagram emphasizes that **the browser and TV do not transfer access tokens directly between each other**. The browser works with the Authorization Server to confirm the transaction; the TV uses `device_code` to obtain tokens from the Authorization Server once the status is approved.

If Alice denies, the request expires, or the code is wrong, the TV **must not be issued a token**. State is determined at the AS, not merely by the TV displaying a "paired" message.

## 4. Initiation step: client requests a user_code and device_code pair

First, the TV sends an HTTP POST to the AS's **device authorization endpoint**. This endpoint is distinct from the token endpoint used for polling.

Public client example:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=shop-tv&scope=orders%3Aread
~~~

Per RFC 8628, the client sends `client_id` if it is not using client authentication; `scope` is an OAuth parameter per the contract. If it is a confidential client with a registered authentication method, the AS must enforce appropriate client authentication. A public client's `client_id` is a **public identifier**, not a secret.

### 4.1. Sample AS response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<OPAQUE_HIGH_ENTROPY_DEVICE_CODE>",
  "user_code": "T8KQ-M7PL",
  "verification_uri": "https://login.example.com/activate",
  "verification_uri_complete": "https://login.example.com/activate?user_code=T8KQ-M7PL",
  "expires_in": 900,
  "interval": 5
}
~~~

Values are **illustrative**, not active tokens or codes. In RFC 8628:

| Response field | Required? | Meaning |
|---|---|---|
| `device_code` | Yes | Code for the client to use when polling the token endpoint |
| `user_code` | Yes | Code the human types on the verification page |
| `verification_uri` | Yes | AS URL the user must open to verify |
| `verification_uri_complete` | No | Optional link pre-populated with code/equivalent info, suited for QR or typing-free transfer |
| `expires_in` | Yes | Number of **seconds** before `device_code`/`user_code` expire |
| `interval` | No | Minimum time **in seconds** between client polls |

**Do not confuse `expires_in` with the access token lifetime**. In this response, it describes the lifetime of **the incomplete device authorization request**. The access token issued later has its own TTL.

### 4.2. Why must the AS generate two codes?

Their design goals differ:

- `user_code` must be short enough, easy to read, and easy to type with a remote control or mobile keyboard, while being protected against guessing.
- `device_code` is not for human entry, so it can be long and high-entropy to resist guessing; it is a handle that only the initiating device needs to hold for polling.

The AS stores a one-to-one binding per **active device authorization transaction**:

~~~text
device transaction:
    device_code_verifier -> transaction #D-104
    user_code_normalized -> transaction #D-104
    client_id            -> shop-tv
    requested_scopes     -> orders:read
    allowed_resources    -> https://orders.example.com
    created_at           -> issuance timestamp
    expires_at           -> expiration timestamp
    status               -> PENDING
~~~

This is **illustrative AS metadata**, not a mandatory JSON payload or standard schema. The AS must have a way to look up user codes accurately, avoid collisions with active codes, and keep state sufficiently consistent for both the verification page and token polling.

### 4.3. The device authorization endpoint does not issue access tokens

When receiving the initiation request, the AS **does not yet have Alice's decision** and must not treat `client_id=shop-tv` as authority to access Alice's account. The response only contains information to **start and pair** the transaction. If the AS immediately returned an access token to call the Orders API at this step, the device flow would lose its core user-control safeguard.

## 5. How to display user code and verification URI to the user

The device needs to display information clearly, actionably, and without confusing it with a login code or password.

### 5.1. Suggested screen

~~~text
Connect Shop TV

On your phone or computer:

  1. Open: login.example.com/activate
  2. Enter code: T8KQ-M7PL
  3. Review "Shop TV" and permission "View orders"
     before selecting Approve.

The code is valid for about 15 minutes.

[Cancel]               Waiting for confirmation...
~~~

The design should:

- Display the **full domain name** of the trusted AS; when needed, show the URL with the HTTPS scheme so users are not led to fake websites.
- Display the code in a large font with readable character grouping; do not mislead users into thinking they must enter their password into the TV.
- Clearly explain they must open the page themselves on a **trusted phone or computer**.
- Show waiting progress, expiration time, and a way to **cancel** if they do not wish to link.
- Provide a **manual URL + user code path** even when QR is supported.
- Avoid obscuring the code/URL with ads, banners, or untrusted messages.

If the verification URI is a page supporting multiple accounts or profiles, the AS must identify the signed-in user and **display the approving identity**, preventing accidental authorization under the wrong account.

### 5.2. Human-friendly user code formatting

The example code `T8KQ-M7PL` is split into two groups for readability. This is **a design choice**, not a fixed pattern mandated by RFC 8628. The AS may use digits, uppercase letters, or a curated alphabet avoiding ambiguous characters like `O/0`, `I/1`, depending on the product.

Upon receiving a code, the AS may normalize it according to an explicit policy:

~~~text
Displayed:   T8KQ-M7PL
User types:  t8kq m7pl
Normalized per contract: T8KQM7PL
Lookup PENDING code
~~~

That is an **AS UX policy**, not an OAuth rule forcing all codes to be case-insensitive. If ignoring hyphens, spaces, or letter case is allowed, apply it identically in both frontend and backend so different input variants never collapse onto the same identifier unexpectedly.

### 5.3. URI should be easy to type, yet its source must be trusted

`verification_uri` should be short and memorable, yet still be an HTTPS URL to a **trusted Authorization Server**. Users should not type a domain printed from a random email without verifying the source. The device should display the URL returned by the AS according to **a trusted configured issuer/metadata**; the client must not blindly treat any URL returned by an unverified server as safe.

If a device's firmware is tampered with or the client is configured against a fake AS, merely having a path resembling `/activate` does not prove the site is the official AS. TLS, issuer, client registration, and endpoint contracts must be checked.

## 6. `verification_uri_complete`: link and QR containing the code

In addition to `verification_uri`, the AS **may** return `verification_uri_complete`:

~~~json
{
  "verification_uri": "https://login.example.com/activate",
  "verification_uri_complete": "https://login.example.com/activate?user_code=T8KQ-M7PL",
  "user_code": "T8KQ-M7PL"
}
~~~

The full URL can be used to generate a QR code on the TV or provide a convenient link for devices supporting link transfer. When Alice opens the link:

1. The browser navigates to the real HTTPS page of the AS.
2. The AS may **pre-fill the code** or route directly to the verification page for that transaction.
3. Alice **still needs to review and confirm the exact authorization request**, never receiving tokens merely because the URL was opened.

**`verification_uri_complete` is optional.** Not every AS returns this field; the client needs a fallback to **display the verification URI and user code manually**.

### 6.1. QR reduces typing, does not replace consent

~~~mermaid
flowchart TD
    A[TV displays code and QR] --> B[User scans with phone]
    B --> C[Browser opens AS verification_uri_complete]
    C --> D{Matches trusted AS domain?}
    D -- No --> X[Stop, do not provide credentials]
    D -- Yes --> E[AS authenticates user if needed]
    E --> F[Display client, permissions, and request code]
    F --> G{Is user actively linking the right device?}
    G -- No --> H[Deny or cancel]
    G -- Yes --> I[Approve per policy]
    I --> J[TV polls and receives token from AS]
~~~

**Do not auto-approve** just because the code was populated by QR. A QR link could come from an attacker's device or a fake image/website. Opening the right AS domain does not prove **the requester is Alice's TV**.

### 6.2. Code leakage risks via the complete URL

`verification_uri_complete` may carry `user_code` in the query string. Unlike an OAuth bearer access token, this is a **short-lived pairing code** designed for humans to type/transfer, not a credential for calling APIs directly. Yet it remains sensitive in the pairing context:

- Browser history, clipboard, bookmarks, or screenshots can store the URL.
- Reverse proxies/CDNs, web access logs, analytics tools, APM, and crash reports can record the query.
- Sharing a QR or link with someone else lets them **locate the pending authorization request**.
- `Referer` header behavior depends on browser policy, origin, and navigation; never assume every request always transmits the entire query.

Mitigations on the verification page:

1. Use HTTPS and restrict third-party scripts/trackers on pages containing pairing codes.
2. Do not log raw queries containing `user_code`; log route templates and protected request IDs instead.
3. Apply an appropriate `Referrer-Policy` and manage caching; once the code in the URL is processed, redirect to a clean page after recording the transaction in secure session state.
4. Do not create open redirects that forward the pairing code to another domain.
5. Bind the user code to the exact transaction, TTL, state, and consent workflow.

**Never use `verification_uri_complete` to carry an access token, refresh token, `device_code`, or client secret.** That the RFC allows the URI to contain a user code does not legitimize putting bearer tokens in query parameters.

### 6.3. The user should still see the code on both screens

When the AS page pre-fills the code from a QR, it should display or prompt confirmation of the code/device name so Alice can **compare it against the TV screen in front of her**. If the two screens differ, stop.

Cross-checking the code is a **contextual signal**, not cryptographic proof of device ownership: an attacker can present a victim with a completely consistent code requested by the attacker. Hence the UI must also ask **whether Alice actively initiated linking this device** and what permissions the app is requesting.

## 7. Generating user codes: easy to enter yet impossible to guess arbitrarily

`user_code` is typically much shorter than `device_code` because users must type it manually. This creates **brute-force and collision risks**: if many codes can be tried, an attacker can find a pending request to cause confusion or trick a user into approving the wrong device.

### 7.1. Entropy and guessing surface

Suppose a code has `L` characters, each chosen independently from an alphabet of `N` values; the theoretical code space is:

\[
|\text{CodeSpace}| = N^L
\]

Increasing the length or alphabet size enlarges the code space, with a trade-off in readability/typing ease. **Practical security depends on the number of active codes, TTL, and how many attempts the AS permits**, not just code length.

For example, a readable code using only uppercase letters and digits with look-alike characters filtered out helps users type accurately; the AS must combine:

- CSPRNG when generating user codes, avoiding predictable incrementing numbers or timestamps.
- Never reusing the same code across two **active** transactions where ambiguity could occur.
- A TTL suited to user entry without being unnecessarily long.
- Rate limits by IP, account/session, client, or relevant signals; consider global limits to prevent distributed code guessing.
- Anti-enumeration and protecting backend lookups from leaking whether a code is active.

**There is no single user-code length that fits every system.** Design around entropy, UX, maximum guessing rate, and sensitivity of grantable permissions. RFC 8628 specifically highlights brute-force protection for user codes.

### 7.2. Separating user code and device code spaces

| Property | User code | Device code |
|---|---|---|
| Entered manually by user? | Yes, or QR/link assisted | No |
| Readability requirement? | High | No |
| Practical length | Typically short and grouped | Can be long, no UX optimization needed |
| Displayed on screen? | Yes | **No** |
| Sent to token endpoint when polling? | No | **Yes** |
| Security controls | Entropy, rate limit, TTL, uniqueness, binding | High entropy, TTL, client binding, state, anti-replay |

A serious mistake is using **the same string** for `user_code` and `device_code`. When that happens, the code shown publicly to the user becomes a credential allowing an attacker to poll the token endpoint. The two values must be designed independently for different purposes.

### 7.3. Storing and matching user codes

The AS can store the normalized form and a protected **verifier/lookup key**, for example:

~~~text
user_code_lookup      = HMAC(server_secret, normalized_user_code)
device_code_lookup    = HMAC(server_secret, raw_device_code)
transaction_id        = tx-104
client_id             = shop-tv
state                 = PENDING
requested_scopes      = orders:read
expires_at            = ...
failed_attempt_count  = 0
~~~

This is an **illustrative schema**, not an RFC-mandated storage algorithm. The HMAC key must be protected separately. Because user codes have **lower entropy than long random tokens**, using an arbitrary unkeyed hash can allow offline guessing if the DB is leaked. Storage design must consider post-DB-leak guessing resistance and lookup needs.

If the AS needs to look up by human-entered code, normalize **before computing the lookup** using the exact rules used at issuance. Do not accept Unicode variants or strip characters inconsistently, lest two valid codes become ambiguous.

### 7.4. Rate limiting must stop guessing without causing self-DoS

A limiter can examine multiple dimensions:

~~~text
verification_attempts:
    source network / IP (accounting for NAT)
    browser session / authenticated account
    client registration
    global requests per interval
    consecutive wrong code entries
~~~

Do not lock solely by a single IP because many real users may share NAT; do not lock solely by a single user account because an attacker may use multiple accounts or IPs. The system needs holistic controls, auditability, and reasonable response latency.

If an attacker deliberately enters wrong codes for a user to **lock out a legitimate transaction**, the AS should consider anti-DoS protections rather than letting a few bad entries from any source destroy the whole device flow request. The goal is curbing brute force without making it hard for legitimate users to sign in.

### 7.5. Expired codes and re-issuance

When a code expires:

1. The AS page must no longer approve the transaction based on the old user code.
2. Device polling must receive the expiration result per protocol and stop.
3. If Alice wishes to continue, the TV initiates a **new device authorization request** and displays a new code pair.
4. The AS must not reactivate the old transaction merely because the user refreshes the page.

Reusing a user code after old transactions have expired requires anti-confusion policies, retention rules, and guarantees that the mapping points to **only one active transaction**, never silently turning an old code into another device's new code inside an ambiguous window.

## 8. The verification URI page must authenticate and require approval

This is where a user code transitions from a "displayed code" into an **intentional authorization decision**.

### 8.1. Steps at the Authorization Server

1. The user visits the issuer's valid **verification URI** over HTTPS.
2. The AS authenticates the user if no session exists or re-authentication is required per policy.
3. The user enters the user code, or the AS processes the user code pre-filled from `verification_uri_complete`.
4. The AS normalizes and looks up the code, checking TTL, state, and attempt limits.
5. The AS fetches the **actual client registration and grant**, displaying which app is requesting permissions, the permissions, and relevant resources.
6. The user compares the context with **the device they are actively pairing**.
7. The user selects **Approve** or **Deny**.
8. The AS saves the decision bound to the authenticated user, client, scope/resource, and device transaction, with proper auditing.

**Insufficient:** "matching user code auto-sets APPROVED". Without user authentication/consent per policy, anyone guessing a code could produce an unauthorized grant or confusion.

### 8.2. Confirmation details to display

~~~text
Device connection request

Application: Shop TV
Code being verified: T8KQ-M7PL
Account: alice@example.com
Requested permissions: View order list

Are you setting up Shop TV on the device in front of you?

[Deny]          [Approve connection]
~~~

Showing an email is illustrative only; real apps must comply with personal data policies and never display account/email details to unauthenticated callers. The AS must verify the **registered and trust-checked client name**, never pulling the app name straight from an unverified request where an attacker could spoof it.

If the app requests sensitive scopes such as modifying payments, deleting data, or reading enterprise data, the AS may require additional authentication, specific user consent, or **forbid the Device Grant** for that client/scope per policy.

### 8.3. Do not allow auto-approval via GET

Opening a verification URI or QR link via HTTP GET must **not automatically transition state to APPROVED**. A link can be opened by a browser preview, security scanner, or third party. Approval must be an explicit action in an authenticated user session, with architectural CSRF/session protection.

After approval, the AS can display "You can return to your TV". The phone page **does not need to contain the TV's access token** and should not return `device_code` or refresh tokens to the browser.

### 8.4. Binding identity, scope, audience, and tenant

A request from `shop-tv` may ask for `orders:read`. When Alice approves, the AS must create a scoped grant:

~~~text
subject = alice-123
client = shop-tv
scope = orders:read
audience = https://orders.example.com
device_transaction = tx-104
status = APPROVED
~~~

Do not issue `orders:delete` or a token intended for the Billing API just because the TV was paired. If there is a specific tenant, organization, or role, enforce the corresponding policy. **The user code helps locate the transaction; it does not itself confer admin privileges or audience.**

## 9. Device polling: how does the device know the user verified?

Shop TV does not need to communicate directly with Alice's phone. Instead, the TV sends **`device_code`** to the AS's token endpoint at the AS-specified interval. The AS references the same device transaction that the verification URI page updated.

### 9.1. Token request using the device code grant

~~~http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<OPAQUE_DEVICE_CODE>&client_id=shop-tv
~~~

The official RFC 8628 grant type is:

~~~text
urn:ietf:params:oauth:grant-type:device_code
~~~

In an HTTP form body, `:` characters must be URL-encoded properly as shown above. For confidential clients, the AS requires client authentication per the registered method; the public client example includes `client_id` so the AS identifies the associated client. Do not send `user_code` in place of `device_code` in the token request.

### 9.2. Before Alice approves

The AS returns an error:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "authorization_pending"
}
~~~

This means the request is still waiting; it is **not proof of login failure** and not an instruction to issue a token. The client keeps polling within limits.

### 9.3. When the client polls too fast

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "slow_down"
}
~~~

Per RFC 8628, upon receiving `slow_down`, the client must **increase the polling interval by 5 seconds** over the previous interval for this and all subsequent calls. Never ignore `slow_down`, send burst requests, or reset the interval to 0 after an error.

### 9.4. When Alice approves and the AS issues a token

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN_FOR_ORDERS_API>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

The AS may issue a **refresh token** per grant/client/policy; do not assume every Device Authorization Grant includes a refresh token. In systems with an appropriate OIDC profile, an ID token may be present per OIDC rules; do not automatically request/expect an ID token just because the user visited the verification URI.

The TV uses the **audience-matched access token** to call the Orders API:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>
~~~

The Orders API validates issuer, audience, timestamps, scope, token type, and Alice's permissions on **the specific order**. An access token with `scope=orders:read` does not itself grant permission to read every user's orders.

### 9.5. Classifying key polling errors

| Result from token endpoint | What must the device do? |
|---|---|
| `authorization_pending` | Keep transaction and continue polling, without exceeding interval |
| `slow_down` | **Increase interval by 5 seconds**, poll again more slowly |
| `access_denied` | Stop polling; show that user denied or request was not approved |
| `expired_token` | Stop polling; to continue, request **a new device/user code pair** |
| HTTP 200 with valid token | Stop polling, store token securely; stop exchanging device code |
| `invalid_client` or other auth error | Stop/fix config, do not arbitrarily retry client secrets |
| Network/timeout error | Reduce frequency, controlled retry; do not generate a request burst |

At the token endpoint, both device and AS must verify **code, client binding, grant state, and TTL**. Never simply read a boolean flag from a cache and issue a token.

### 9.6. Initial polling interval

The AS returns `interval` in **seconds** if it wishes to specify the polling cadence. When `interval` is **omitted**, RFC 8628 mandates the client use a default of **5 seconds**. The device must not poll faster than the applicable interval.

~~~text
Example:
    initial interval = 5 seconds
    POST /token -> authorization_pending
    wait at least 5 seconds
    POST /token -> slow_down
    increase wait to 10 seconds
    wait at least 10 seconds
    POST /token -> authorization_pending
    continue at 10-second interval, do not revert to 5 seconds
~~~

On connection timeouts, the client should also **reduce polling frequency** to ease load on the AS; apply profile-appropriate backoff, never spinning rapidly because no response was seen.

### 9.7. User code is absent from polling requests

In the proper workflow:

- **AS web page:** receives `user_code` to locate the transaction the user needs to verify.
- **AS token endpoint:** receives `device_code` to locate the transaction for returning polling results.

An API allowing polling by `user_code` is a flawed design: a short code displayed publicly becomes a credential for retrieving access tokens. Never reuse `user_code` as a bearer token or API key.

## 10. State machine and single-use of device transactions

Server design must avoid vague "verified" states. There are at least three distinct terminal outcomes: **approved**, **denied**, **expired**. Once the TV successfully receives tokens, the transaction must transition to a state that cannot issue further tokens.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Issue user_code + device_code
    PENDING --> APPROVED: User signed in and approved
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: TTL elapsed
    APPROVED --> CONSUMED: Valid poll, single-use token issuance
    APPROVED --> EXPIRED: TTL elapsed before redemption
    DENIED --> [*]
    EXPIRED --> [*]
    CONSUMED --> [*]
~~~

This is an **illustrative implementation model**. Internal state names are not dictated by the RFC. The invariant is **no tokens before approval, no tokens after denial/expiration, and no unauthorized multiple token sets issued from one device transaction**.

### 10.1. Invariants to enforce

1. **Each active `user_code` maps to exactly one transaction.**
2. **Each `device_code` maps to exactly one transaction and the initiating client.**
3. `PENDING` cannot become `APPROVED` merely due to an HTTP GET to the verification URI.
4. Only an authenticated user, via an appropriate consent page/conditions, can move the request to `APPROVED`.
5. `DENIED` or `EXPIRED` cannot transition back to `APPROVED` via an old request.
6. The token endpoint issues tokens only when state and TTL are valid **at processing time**, never trusting a stale cache copy.
7. After successful token issuance, `device_code` must be consumed so tokens cannot be re-issued outside policy.
8. Scope, audience, client, and subject come from the AS-verified grant/transaction, not self-declared parameters during polling.

### 10.2. Why atomicity matters

Suppose the AS has two nodes and Shop TV sends two poll requests simultaneously:

~~~text
Node A: reads tx-104 = APPROVED
Node B: reads tx-104 = APPROVED
Node A: issues token A1, marks CONSUMED
Node B: issues token A2, marks CONSUMED
=> Two token issuances from the same device transaction.
~~~

The server should use **database transactions, row-level locks, compare-and-swap/versioning, or an equivalent mechanism** to ensure `APPROVED → CONSUMED` and token state persistence occur once per policy. This must hold consistently across all AS nodes/regions.

A client sending concurrent polls is an operational bug; the server must still **fail closed** under concurrency. A used `device_code` must not be "restored to APPROVED" just because a client reports a lost response.

### 10.3. User code only selects the transaction, it does not grant new privileges

After a user code is entered and confirmed, the AS must not copy approval to another transaction sharing the same client name or device. An attacker can open multiple concurrent device requests:

~~~text
Transaction A -> user_code A -> device_code A
Transaction B -> user_code B -> device_code B
~~~

If Alice approves **A**, only A moves to APPROVED. B must remain PENDING or expire. Do not approve based on `client_id` alone or a global "Shop TV is approved" flag shared across device requests.

### 10.4. User cancels on the TV

When the TV has a Cancel button, the UI must stop polling. If the AS exposes an appropriate transaction-cancellation API, it can update server state; **stopping the UI alone does not necessarily invalidate the device code on the AS**. Do not leave a transaction unexpectedly APPROVED/PENDING if the threat model requires immediate revocation.

When the TV requests a new code, define clearly whether the old code is cancelled/expired or may stay alive; ideally avoid displaying two user codes side by side so the user does not enter the wrong one.

## 11. Device-code phishing: a real domain alone does not prove a real device

A signature risk of the Device Authorization Grant is that an attacker can **initiate a device authorization request on the attacker's device**, then trick a victim into entering that request's `user_code` on **the real AS page**.

### 11.1. Attack progression

~~~mermaid
sequenceDiagram
    participant X as Attacker / fake device
    participant AS as Real Authorization Server
    actor U as Victim
    participant B as Victim Browser
    X->>AS: POST device_authorization using registered/spoofable client
    AS-->>X: device_code X + user_code X
    X-->>U: Message luring victim to open AS page and enter user_code X
    U->>B: Open real verification_uri
    B->>AS: Enter user_code X
    AS-->>B: Login page and approval prompt
    U->>B: Approves mistakenly thinking it is account verification
    B->>AS: Approve transaction X
    X->>AS: Poll with device_code X
    AS-->>X: Access token if policy permits
~~~

The danger is that **the verification URI may have the genuine official domain**, so advice to "just check for a valid URL" is **not enough**. An attacker does not need to spoof the AS page if they can trick the victim into approving an attacker-initiated device request.

A valid code on the AS page only proves it belongs to a pending request; it **does not prove the victim is actually holding the requesting device**.

### 11.2. Indicators

- An unexpected email/chat/call telling the user to visit a device activation page to "prevent account lock" or "verify a payment".
- The user **does not have a TV/CLI/device open awaiting pairing**, yet is asked to enter a code.
- The verification page shows a client, scope, or device that does not match what the user is doing.
- A caller sends a full QR/link with a code and urgently tells the user to click **Approve**.
- The application requests permissions larger than the expected functionality.

### 11.3. Controls at the Authorization Server

1. The verification UI explicitly states: **"Only approve if you just actively started signing in/connecting on a device you control."**
2. Display the registered client, publisher/developer if trusted, plain-language scopes, and the account being verified.
3. Cross-check the user code with the device screen; QR pre-filled codes should still be displayed for verification.
4. Use explicit consent; never auto-approve when a user opens a link or enters a code.
5. Enforce strict policies on public/device grant clients and sensitive scopes, requiring additional authentication or blocking the grant by risk.
6. Monitor anomalous patterns such as high initiated transaction counts, codes entered from disparate contexts, approval rates, and token issuance.
7. Give users a way to view and revoke linked devices/sessions.

**Do not rely solely on IP, geolocation, or device name as proof of ownership.** IPs change across mobile networks/NAT/VPNs; client names can mislead if uncontrolled; `user_code` is not proof-of-possession of the device.

### 11.4. Controls on the device and user side

Real device:

- Display only the verification URI returned by the **trusted AS** after TLS/issuer validation.
- Clearly display the code/QR and application name; never ask the user to give a password to the device.
- Provide a Cancel button, handle expiry, and request new codes transparently.
- Store tokens only after polling receives a valid success response; do not switch to a connected state as soon as the code is typed.

User:

- Enter a user code only when **they just triggered the flow on a device physically present**.
- Open the official AS page rather than relying blindly on strange links sent over chat/email.
- Check the application/permissions/account before approving.
- Deny any request of unknown origin or that does not match the device.

**A user code is a pairing signal, not a secret to send to support staff.** Legitimate support staff should never ask a customer to enter/approve a third-party device authorization code to "verify identity".

## 12. Java design pattern: client displays code and polls properly

The following Java examples focus on **client responsibilities**. Types like `DeviceAuthorizationClient`, `DeviceGrantResponse`, `PollResult`, and `TokenStore` are **application pseudocode**, not built-in Spring Security APIs. In real systems, use an OAuth client library supporting RFC 8628 rather than hand-rolling token endpoint calls and credential handling.

### 12.1. Temporary data to hold on the device

~~~java
// Illustrative DTO, not a class provided by RFC/Spring.
record DeviceGrantResponse(
        String deviceCode,
        String userCode,
        URI verificationUri,
        URI verificationUriComplete,
        long expiresInSeconds,
        Long intervalSeconds) {}
~~~

After calling the device authorization endpoint, the client must keep **deviceCode** in secure temporary storage and only display:

~~~text
Verification URI: https://login.example.com/activate
User code:       T8KQ-M7PL
Expires in:      900 seconds
Optional QR:     verification_uri_complete
~~~

Never print `deviceCode` alongside `userCode` in the UI; never send the full JSON response into crash reports. `verificationUriComplete` can be `null`, so always support the manual URI + user code path.

### 12.2. Client-side state machine

~~~java
// Pseudocode: scheduler/HTTP callbacks are application helpers.
void activateDevice(DeviceAuthorizationClient client,
                    DeviceUi ui,
                    Clock clock,
                    TokenStore tokenStore) {

    DeviceGrantResponse challenge =
        client.requestDeviceAuthorization("shop-tv", "orders:read");

    ui.showPairingCode(
        challenge.verificationUri(),
        challenge.userCode(),
        challenge.verificationUriComplete());

    Instant deadline = clock.instant()
        .plusSeconds(challenge.expiresInSeconds());

    long interval = challenge.intervalSeconds() != null
        ? challenge.intervalSeconds()
        : 5L; // RFC 8628: 5 seconds when server omits interval.

    while (clock.instant().isBefore(deadline) && !ui.isCancelled()) {
        scheduler.waitAtLeastSeconds(interval);

        PollResult result = client.pollTokenEndpoint(
            challenge.deviceCode(), "shop-tv");

        switch (result.kind()) {
            case AUTHORIZATION_PENDING -> {
                ui.showWaiting();
            }
            case SLOW_DOWN -> {
                interval += 5L;
                ui.showWaiting();
            }
            case ACCESS_DENIED -> {
                ui.showDenied();
                return;
            }
            case EXPIRED_TOKEN -> {
                ui.showExpired();
                return;
            }
            case SUCCESS -> {
                tokenStore.saveSecurely(result.credentials());
                ui.showConnected();
                return;
            }
            case FATAL_ERROR -> {
                ui.showError();
                return;
            }
            case NETWORK_TIMEOUT -> {
                interval = retryPolicy.increaseWait(interval);
            }
        }
    }

    ui.showExpiredOrCancelled();
}
~~~

**Do not use this code as an immediately compilable production client.** `scheduler`, `retryPolicy`, `ui`, and `PollResult` are assumed. Real implementations must handle HTTP error JSON, clocks, server rate limits, cancellation state, TLS, retry policies, secrets, concurrency, and lifecycle using trusted libraries.

### 12.3. Why not poll immediately in a zero-delay loop?

Wrong:

~~~java
// WRONG: continuous polling can cause overload and trigger slow_down.
while (!isAuthorized()) {
    pollTokenEndpoint(deviceCode);
}
~~~

Looping rapidly does not make the user approve any sooner. It only loads the AS, risks rate limiting, and can accidentally block legitimate clients. Enforce **interval**, `slow_down`, timeout backoff, and transaction lifetime; never try to bypass server throttling.

### 12.4. After receiving the token

The client sends only the **access token** to the Orders API:

~~~java
// Spring RestClient pseudocode; accessToken retrieved from protected store.
RestClient ordersClient = RestClient.builder()
    .baseUrl("https://orders.example.com")
    .build();

OrderDto order = ordersClient.get()
    .uri("/api/orders/{id}", orderId)
    .headers(h -> h.setBearerAuth(accessToken))
    .retrieve()
    .body(OrderDto.class);
~~~

Device code, user code, and verification URI **must not be used as bearer credentials for resource servers**. The Orders API must validate the JWT/opaque access token for exact issuer, audience, timestamps, and scope, and then apply authorization per owner/tenant/action.

## 13. Authorization Server processing pattern

The AS is where it is decided which transaction a user code belongs to, which user approved, and when a device code can be exchanged for tokens. The following snippets are **architectural pseudocode**; production needs an OAuth framework, full transactions, and policies.

### 13.1. Verifying user code on the AS page

~~~java
// Pseudocode: user already signed in per session/AS policy.
VerificationView openVerificationPage(
        AuthenticatedUser user,
        String enteredUserCode) {

    String normalized = userCodePolicy.normalize(enteredUserCode);
    rateLimiter.checkVerificationAttempt(user, normalized);

    DeviceTransaction tx =
        transactionStore.findPendingByUserCode(normalized);

    if (tx == null || tx.isExpired()) {
        // Do not reveal which client/user the code belongs to.
        return VerificationView.invalidOrExpired();
    }

    RegisteredClient registeredClient =
        clientRegistry.load(tx.clientId());

    return VerificationView.confirmation(
        tx.id(),
        registeredClient.verifiedDisplayName(),
        tx.requestedScopes(),
        tx.allowedResources(),
        user.displayAccountName());
}
~~~

**Display the confirmation view only; do not APPROVE yet.** Opening the page or entering the code is not an authorization decision. The backend needs session protection, CSRF defense, attempt limits, and sanitized/protected display data.

### 13.2. Approval must be a separate action

~~~java
// Pseudocode: example with CSRF/session protection and explicit consent.
void approveDevice(
        AuthenticatedUser user,
        VerificationTransactionId id,
        ConsentDecision decision) {

    transaction.run(() -> {
        DeviceTransaction tx =
            transactionStore.lockAndRead(id);

        require(tx.isPendingAndNotExpired());
        grantPolicy.verifyClientScopeAndResources(
            user, tx.clientId(), tx.requestedScopes(),
            tx.allowedResources());
        csrfAndConsent.verifyUserAction(user, decision);

        if (decision.isApproved()) {
            transactionStore.markApproved(
                tx.id(), user.subjectId(),
                grantPolicy.approvedScopes(user, tx));
        } else {
            transactionStore.markDenied(tx.id());
        }
    });
}
~~~

The AS must record the decision against **the exact transaction** found via the user code. Never let a client declare `subject=alice` or `approved=true` in the device authorization request and self-issue tokens.

### 13.3. When the device polls the token endpoint

~~~java
// Pseudocode illustrating conditions, not a complete OAuth endpoint.
PollOutcome pollDeviceCode(
        VerifiedOAuthClient client,
        String rawDeviceCode,
        Instant now) {

    DeviceTransaction tx =
        transactionStore.findBySecureDeviceCode(rawDeviceCode);
    if (tx == null) {
        return PollOutcome.invalidGrant();
    }

    return transaction.run(() -> {
        DeviceTransaction current =
            transactionStore.lockAndRead(tx.id());

        require(current.belongsTo(client));
        if (current.isExpiredAt(now)) {
            return PollOutcome.expiredToken();
        }
        if (current.isDenied()) {
            return PollOutcome.accessDenied();
        }
        if (pollingPolicy.isTooFrequent(current, now)) {
            pollingPolicy.recordSlowDown(current);
            return PollOutcome.slowDown();
        }
        if (current.isPending()) {
            return PollOutcome.authorizationPending();
        }
        if (!current.isApproved()) {
            return PollOutcome.invalidGrant();
        }

        // Single-use policy: cannot issue tokens twice for the same code.
        transactionStore.markConsumedExactlyOnce(current.id());
        return tokenIssuer.issueOnlyApprovedGrant(current);
    });
}
~~~

This is a functional outline. A real implementation must also **persist token/grant state consistently with the transaction**, compute the exact OAuth response, handle rollback/commit, token signing, client authentication, resource indicators, code expiry, rate limiting, and multi-node concurrency.

If a token-issuance failure rolls back the CONSUMED state, the AS must not accidentally reopen the door for two requests to exchange the same device code. If the AS needs to preserve revocation/audit state while returning an error, ensure security-critical changes **are committed** before an exception causes automatic rollback.

### 13.4. Do not keep a user code as a unique key forever

After APPROVED or EXPIRED, there must be a policy to:

- Stop accepting the old user code on the verification page.
- Retain sufficient metadata for audit/replay detection per retention policy, **without holding raw credentials arbitrarily**.
- Never map an old user code to a new live device code.
- Never allow two AS nodes to issue the same active user code for two transactions.
- Never allow a transaction to be mistakenly approved via a lookup against an inconsistent replica.

Human-friendly short codes are part of a **stateful authorization transaction**, not an indefinitely reusable string.

## 14. Spring Security and Spring Authorization Server in the device flow

In the Java ecosystem, distinguish between:

| Component | Role |
|---|---|
| **Spring Authorization Server** | Can provide device authorization/device verification and token endpoints per supported version/configuration |
| **Spring Security OAuth2 Client** | Executes OAuth client flows per library capabilities; not every SDK supports full device flow by default |
| **Spring Security OAuth2 Resource Server** | Validates JWT/opaque access tokens when the Orders API is called |

### 14.1. Registering clients permitted to use the Device Authorization Grant

Grant identifier per RFC 8628:

~~~text
urn:ietf:params:oauth:grant-type:device_code
~~~

When configuring an OAuth client like `shop-tv` at the AS, specify **which grants are allowed**, client type, scopes/resources, and client authentication method. Never let an arbitrary client request the device flow merely because it can reach `/device_authorization`.

**Internal illustrative** metadata example, not a mandatory Spring schema:

~~~yaml
client_id: shop-tv
client_type: public
allowed_grant_types:
  - urn:ietf:params:oauth:grant-type:device_code
allowed_scopes:
  - orders:read
allowed_resources:
  - https://orders.example.com
device_authorization:
  verification_uri: https://login.example.com/activate
  user_code_ttl_seconds: 900
  polling_interval_seconds: 5
  consent_required: true
~~~

The TTL/policy fields above are **AS design choices**. Actual configuration must follow your Spring Authorization Server version, metadata/discovery, and supported validators — do not copy this YAML assuming Spring parses it natively.

### 14.2. The verification page must be part of the Authorization Server

The page `https://login.example.com/activate` must have:

- Connection to the AS-protected transaction store.
- User authentication, code verification, and attempt limits.
- A consent screen showing the registered client and actual permissions.
- Architectural web defenses against CSRF/session fixation.
- Single-transaction approval/denial with secure audit logging.

Do not build a standalone frontend allowed to post `approved=true` to a public endpoint and have the AS trust that flag. Approval must occur across an **authenticated, protected trust boundary**.

### 14.3. The resource server does not validate user codes

Once Shop TV holds an access token, the Orders API typically configures JWT validation or opaque introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com
~~~

This is only the issuer configuration. The Orders API still must **verify expected audience, timestamps, scope, token type, and per-order permissions**, and maintain state/revocation mechanisms when required by the system. Never put a user code, device code, or OIDC ID token into the Orders API's Bearer header.

### 14.4. Framework configuration does not replace protocol testing

Even when the AS framework supports RFC 8628, verify in practice:

- Client registration permits only the right Device Grant and scopes.
- User verification URI uses HTTPS, with proper code mapping, TTL, rate limiting, and consent.
- Polling interval, `slow_down`, OAuth error codes, and terminal states.
- One `device_code` cannot yield multiple token sets across multiple AS nodes.
- Issued tokens carry the right issuer, audience, client, subject, and scope.
- Logging, QR codes, browser sessions, and redirects do not leak pairing codes or tokens.

**Do not enable the endpoint and consider security finished.** User verification UX and anti-phishing are integral to the Device Authorization Grant.

## 15. Threat model and common mistakes

### 15.1. Threat matrix by boundary

| Threat | What is attacked? | Appropriate controls |
|---|---|---|
| **User code guessing** | Verification URI page | CSPRNG codes, TTL, rate limit, anti-enumeration |
| **User code collision** | AS generating codes for multiple devices | Uniqueness checks among active codes, transaction binding |
| **Device-code phishing** | Victim tricked into approving attacker's code | Clear consent, code/device cross-check, scope/client limits, warnings |
| **QR phishing** | Links or QR from untrusted sources | HTTPS/domain check, context confirmation, no auto-approve |
| **Leaked verification_uri_complete** | URL history, logs, analytics | Redaction, referrer policy, TTL, and user verification |
| **Exposed device code** | TV temp storage, crash logs, debug traces | Secret storage, TTL, client binding, single-use |
| **Auto-approval via GET** | AS page handling verification URI | Intentional POST with CSRF/session protection, no link-based approval |
| **Unauthenticated user** | Verification UI/backend | User authentication and strict session checks |
| **Scope escalation** | AS issuing tokens post-approval | Scope/resource/tenant follow grant and policy, never self-elevated |
| **Polling too fast** | Token endpoint | `interval`, `slow_down`, rate limit/backoff |
| **Polling race** | Two AS nodes handling the same device code | Atomic transitions and consistent token issuance |
| **Using expired codes** | Lookup/approval/token endpoint | TTL, state machine, and terminal-state rejection |
| **Bypassed client authentication** | Confidential client polling | Authenticate client per registration, bind to device transaction |
| **Wrong audience/token type** | Orders API | JWT/opaque validation, issuer, audience, expiry, profile |
| **Refresh replay** | AS/token endpoint post-issuance | Refresh rotation/sender constraint, revocation, and TTL |
| **Internal info exposure** | Logs/responses/analytics | Redaction and least-privilege observability |

### 15.2. Distinguishing code phishing from token theft

**Device-code phishing** can occur **before an access token even exists on the user's device**: the attacker starts their own transaction, the victim mistakenly authorizes it, and the legitimate AS issues tokens to the attacker's device. By contrast, **token theft** is capturing an already-issued token and replaying it.

Both lead to unauthorized access, yet defenses differ:

- Pairing-time phishing requires **conscious consent, device/app verification, and blocking unfamiliar code entry**.
- Token theft requires **storage protection, short token lifetimes, sender constraints, revocation, and reuse monitoring**.

A system with post-issuance DPoP/mTLS still must prevent phishing at authorization time. If the user approves the attacker's own request, binding the token to a key on the attacker's device may not solve the problem.

### 15.3. When should you not use the Device Authorization Grant?

Not every small-UI app should use the device flow:

- If the client can use a **system browser and secure redirect URI**, Authorization Code + PKCE is usually a more natural fit.
- If a device has no way at all to display a URL/code or convey security context clearly, consider a dedicated enrollment protocol/channel with its own threat model.
- For sensitive scopes/apps, the AS may **disallow Device Grant** or require heightened verification/consent.
- For **machine-to-machine without a user**, Client Credentials Grant has a different model; do not fake a user code to authorize workloads.
- Do not use Device Grant as a workaround for MFA, organizational approvals, or access boundaries required for regular logins.

### 15.4. A "Connected" screen can be wrong

Unsafe example:

~~~text
TV displays user_code.
User types code on web page.
TV immediately shows "Connected successfully" upon detecting the code was entered.
~~~

Wrong because **code entry is neither approval nor proof an access token was issued**. The TV should report connected only after polling receives a **valid token response** from the AS, credentials are stored safely, and state is handled per contract.

### 15.5. Protecting logs and analytics data

Do not log raw:

~~~text
device_code = <SECRET>
user_code = T8KQ-M7PL
verification_uri_complete = https://login.example.com/activate?user_code=...
Authorization: Bearer <ACCESS_TOKEN>
refresh_token = <SECRET>
Cookie: session=<SECRET>
~~~

In test environments, logging sample user codes can be controlled via fixtures; production should prefer metadata that cannot be turned into credentials.

Controlled logging can include:

~~~text
traceId
clientId
deviceTransactionId (non-secret internal identifier)
grantType=urn:ietf:params:oauth:grant-type:device_code
verificationOutcome=APPROVED|DENIED|EXPIRED
pollErrorCategory=AUTH_PENDING|SLOW_DOWN|EXPIRED|...
scopeNames / resourceIds if policy permits
createdAt, completedAt, policyVersion
~~~

Even account IDs, device IDs, scopes, or IPs can be protected data. Restrict log access and retention, and avoid retaining codes after use.

## 16. Test matrix for user code, URI, polling, and authorization

### 16.1. Device authorization endpoint

| Scenario | Expectation |
|---|---|
| Client permitted Device Grant, valid scope | Issue `device_code` + `user_code` + `verification_uri` + `expires_in` |
| `client_id` unregistered or lacking grant permission | Reject per policy/OAuth error type |
| Confidential client fails proper authentication method | Reject, do not issue code pair |
| Client requests scope outside allowed scopes | Reject or constrain per policy; do not over-grant |
| Missing `verification_uri` in response | Contract test fails; client lacks info to start |
| Missing `verification_uri_complete` | Client still displays URI and manual user code |
| User code collides with active code | AS does not create an ambiguous transaction |
| Device code short/predictable | Test/security review fails |
| Response missing `expires_in` | Contract test fails |
| Response missing `interval` | Client defaults to 5 seconds |
| Verification URI points to untrusted/non-HTTPS host | Client/AS rejects per security design |

### 16.2. Verification URI and user code

| Scenario | Expectation |
|---|---|
| Alice enters valid unexpired user code | AS presents authentication/consent step, **does not auto-approve** |
| Non-existent code | Safe message, leaks no transaction details |
| Expired code | Reject; prompt to get a new code on TV |
| Valid code but transaction already DENIED/CONSUMED | Disallow re-approval |
| Bulk guessing of codes | Rate limiting/throttling and monitoring, preventing enumeration |
| Two active transactions receive same user code | Test fails; must enforce unique mapping |
| Code entered with hyphens/spaces/lowercase | Normalized per policy, no ambiguous collisions |
| User not logged in | Require authentication per policy before approving |
| User logged into wrong account | Clearly display account, prevent unintended authorization |
| User opens `verification_uri_complete` with pre-filled code | No auto-approve; explicit confirmation still required |
| Accessing `verification_uri` via HTTP GET | Does not transition transaction to APPROVED |
| Untrusted client display name | Prevent app/publisher impersonation |
| User denies | State DENIED, polling receives `access_denied` |
| User tries to approve after TTL expires | Reject, issue no token |

### 16.3. Token endpoint polling

| Scenario | Expectation |
|---|---|
| Valid device code, PENDING state | `authorization_pending`, no token |
| Client polls too fast | `slow_down`; client increases interval by 5 seconds |
| AS omits `interval` | Client uses 5-second default interval |
| User denies | `access_denied`; client stops polling |
| Device transaction expires | `expired_token`; client stops and requests new code if needed |
| User approves right client, scope, unexpired `device_code` | Can issue access token per grant |
| Client A's device code presented by Client B | Reject, check client binding |
| Non-existent/malformed device code | Issue no token, appropriate OAuth error |
| Public client sends only `client_id` | AS does not treat `client_id` as secret; still checks transaction |
| Confidential client fails to authenticate properly | Reject token request |
| Device code resent after SUCCESS | Do not issue token a second time outside policy |
| Two concurrent token requests after approval | At most one APPROVED → CONSUMED transition |
| Polling hits network timeout | Client backs off, does not burst requests |
| Client receives access token yet keeps polling | Test fails, must stop polling |

### 16.4. Access token and resource authorization

| Scenario | Expectation |
|---|---|
| JWT access token with valid issuer, audience, time, scope | Proceed to business permission checks |
| JWT access token with invalid signature or wrong issuer | Reject |
| Validly signed JWT with wrong Orders API audience | Reject |
| Expired access token or inactive opaque token | Reject |
| ID token sent in Orders API Bearer header | Reject wrong purpose |
| `user_code` or `device_code` sent as Bearer | Reject |
| `orders:read` access token requests Bob's order | Reject if Alice lacks specific permission |
| AS issues token with broader scope than grant/consent | Test catches issuance bug |
| Refresh token replayed | AS enforces rotation/sender constraint/revocation per policy |
| Device grant revoked while offline JWT remains unexpired | Verify actual revoke/TTL policy, do not assume instant invalidation |

### 16.5. User testing and QR safety

- After scanning QR, the AS page displays code/app name/permissions and requires explicit confirmation.
- Using an attacker's QR/link hitting **the real AS** still shows warnings and device permission review.
- If a QR opens a spoofed domain, browser/user have a chance to notice the difference.
- Strip the code from the AS page URL after reading when architecture supports it, reducing leakage via logs and scripts.
- Verification page does not invoke third-party analytics containing user code or account data.
- Approval page has CSRF/session protection; GET/prefetch never changes state.
- The same `verification_uri_complete` cannot be used to approve an EXPIRED or CONSUMED transaction.
- User can cancel the flow and clearly identify which device was linked after success.

**Never use real production credentials when testing URL or log leakage.** Tests must use fixtures and clean up state after execution.

## 17. Incident response when code exposure or mistaken approval is detected

If an organization discovers users entered a code sent by an attacker, do not just clear the code from the TV screen and declare it safe. Assess **grants/tokens already issued**.

1. **Identify the transaction:** client registration, creation time, protected user code identifier, approving account, granted scopes, and audience.
2. **Halt open transactions:** cancel/mark denied or expired any suspicious device transactions, blocking further code use.
3. **Revoke grants/refresh tokens:** apply OAuth token revocation and session/device management per AS capabilities.
4. **Assess issued access tokens:** offline JWTs may remain valid until `exp` if resource servers do not check additional state; consider denylist/introspection/session versioning per policy.
5. **Inspect API logs:** investigate anomalous resource actions, not just login events.
6. **Address phishing source:** take down phishing campaigns, tighten client registration/scope controls, update consent UI, and alert users.
7. **Audit logs containing codes:** request URLs, QR, APM, support tickets, crash reports, and access controls to them.
8. **Add tests and monitoring:** code guessing, anomalous approvals, early polling, unauthorized clients, and token reuse.

Do not claim every strange code entry inevitably led to account compromise: determine **whether approval occurred, whether tokens were issued, what scopes were granted, and whether APIs were called**.

### 17.1. Difference between revoking codes and revoking tokens

~~~text
Cancelling PENDING user_code/device_code:
    -> Prevents completing that device transaction.

Revoking refresh token/grant after APPROVED:
    -> Prevents obtaining new access tokens via the associated grant.

Revoking or blocking access tokens:
    -> Depends on JWT/opaque and resource server policy.

Investigating API actions already performed:
    -> Cannot "revoke" data already read merely by invalidating a token.
~~~

That is why the architecture must link **device transaction → authorization grant → token issuance → resource access** via metadata/audits **without storing raw credentials**, enabling responders to determine blast radius.

## 18. Reasoning scenarios

### Scenario A — Alice enters the code but the TV hasn't received a token

Shop TV displays `T8KQ-M7PL`. Alice enters the code on her phone, stopping on the "Shop TV wants to read orders" screen without choosing Approve. The TV is polling the token endpoint.

**Question:** Can the TV receive an access token yet?

**Answer:** Not yet. Entering the code only identifies the transaction. Until the AS records a valid APPROVED decision, polling must return `authorization_pending` or the corresponding status, issuing no token.

### Scenario B — QR link pre-fills the code

Shop TV displays a QR from `verification_uri_complete`. Alice scans it and is taken straight to the request details page.

**Question:** Can it auto-approve because the QR contains the right user code?

**Answer:** No. The AS page must still authenticate Alice per policy and require her to review the app, permissions, and device being linked before explicitly approving. QR only reduces typing the code.

### Scenario C — User receives a code via a strange email

Alice is not signing in to any TV, yet receives an email: "Go to the official account verification page and enter code ABCD-1234". The URL matches the AS domain.

**Question:** Is the official URL sufficient for safety?

**Answer:** No. This could be **device-code phishing**: the code belongs to an attacker's device, luring the victim into granting access. If Alice did not actively initiate connecting a device in front of her, she must refuse and never enter/approve the code.

### Scenario D — Two TVs get duplicate user codes

Due to a code-generation bug, two PENDING transactions for a living room TV and a hotel TV both display `T8KQ-M7PL`.

**Question:** Can the AS pick the first transaction and proceed?

**Answer:** No. A user code must locate one active request unambiguously. The AS needs uniqueness/atomic issuance and must reject/resolve collisions rather than arbitrarily picking the first or last device.

### Scenario E — Polling every 100 ms

The AS returns `interval=5`, yet the client calls the token endpoint every 100 ms because the user is impatient.

**Question:** Expected outcome?

**Answer:** The client is violating the interval. The AS may return `slow_down` and enforce throttling. The client must respect the minimum interval, add 5 seconds after `slow_down`, and never spam requests.

### Scenario F — No interval provided

The device authorization response has `expires_in=900` but no `interval`.

**Question:** May the TV poll continuously?

**Answer:** No. RFC 8628 mandates using a **default 5-second** interval when the `interval` field is absent.

### Scenario G — Orders API token used at Billing API

Alice approved scope `orders:read`. Shop TV receives a JWT access token with `aud=https://orders.example.com`, then sends that token to the Billing API.

**Question:** Should the Billing API accept it because it has the same issuer?

**Answer:** No. The Billing API must validate that the audience matches itself; an Orders API access token does not become a Billing API privilege merely via a valid issuer signature.

### Scenario H — Device code reused after success

The AS returned an access token to Shop TV after approval. Another request reuses the same device code.

**Question:** Should the AS issue another fresh token?

**Answer:** Not under a single-use model. The device transaction must move to CONSUMED after the successful exchange. To get a new token, use a refresh token issued per policy or start a new authorization flow; do not reuse the device code.

### Scenario I — Code expires while page is still open

Alice opens the verification URI before the code expires, waits too long, and then clicks Approve.

**Question:** Does the page-open time or decision time matter?

**Answer:** The AS must check TTL/state **at decision time**. Having opened the page earlier does not make an expired code valid. Prompt the TV to generate a new code pair.

### Scenario J — Wrong credential type

A developer sends `Authorization: Bearer T8KQ-M7PL` to the Orders API because Alice already entered the user code.

**Question:** What should the API do?

**Answer:** Reject it. `user_code` is only for identifying the request on the AS page, not an access token. Only tokens issued by the AS after valid approval and polling may be presented to the API matching the audience.

### Scenario K — Logged-in account is wrong

Alice opens the verification URI, but her phone is signed into Bob's corporate account. The AS page displays Bob's account, while Alice's TV wants Alice's data.

**Question:** Should the AS automatically switch to Alice using the TV's code?

**Answer:** No. The user code does not identify the account owner. The AS must authenticate the actual user, clearly display the granting account, allow switching accounts where appropriate, and issue grants only for the verified subject.

### Scenario L — Two AS instances issue tokens from one device code

The transaction is approved, and two nearly simultaneous poll requests hit two nodes; each node reads APPROVED from its local cache and both issue tokens.

**Question:** What needs fixing?

**Answer:** Use an atomic APPROVED → CONSUMED transition, storage with appropriate consistency, and check token issuance state within the transaction. Do not rely solely on client-side delays, as the server must remain correct under concurrency or malicious callers.

## 19. Operational checklist and summary

Before deploying the Device Authorization Grant to production, verify:

1. **Grant registration:** client is explicitly allowed the device grant, scopes/resources are constrained, and public/confidential classification is right.
2. **Device authorization endpoint:** HTTP POST over HTTPS, returns required RFC 8628 fields, and issues no access token prior to approval.
3. **User code:** random code, sufficient entropy for threat model, easy to enter, no active collisions, appropriate TTL, and rate limiting.
4. **Device code:** unpredictable value, never displayed, never logged, bound to exact client and transaction, single-use.
5. **Verification URI:** provided by trusted AS, HTTPS, easy to type, free of open redirects or scripts/trackers leaking pairing codes.
6. **Verification URI complete:** optional, used for QR/link code pre-fill; **never auto-approves** and still offers manual entry.
7. **Consent:** AS authenticates user, displays client/permissions/account, explicitly asks whether this is the device the user is actively connecting.
8. **Phishing:** test scenario where user receives an attacker-sent code and visits **the real AS page**; valid domain alone is insufficient.
9. **State:** PENDING, APPROVED, DENIED, EXPIRED, CONSUMED controlled with no illegal transitions or double issuance.
10. **Polling:** exact grant type `urn:ietf:params:oauth:grant-type:device_code`; default 5s interval when omitted, `slow_down` adds 5s, stops at termination.
11. **Token response:** issued for right client, subject, scope, audience, TTL; uses TLS and cache-prevention headers, no tokens logged.
12. **Resource server:** validates JWT/opaque tokens, issuer, audience, expiry, scope, and resource/tenant/action permissions.
13. **Refresh/lifecycle:** if issued, refresh tokens have appropriate replay protection, TTL, and revocation; never use user codes to refresh.
14. **Observability:** stores controlled event/transaction IDs, never logs raw user code, device code, complete URI with code, or access/refresh tokens.
15. **Incident response:** ability to revoke grants/device sessions, assess unexpired access tokens, and investigate anomalous API actions.

### Summary in a short diagram

~~~text
Shop TV requests device authorization
    |
    +--> device_code: kept on TV to poll the token endpoint
    |
    +--> user_code:   displayed to Alice
    |
    +--> verification_uri: AS page Alice opens on phone
                        |
                        v
               Alice authenticates and checks client/permissions
                        |
                 +------+------+
                 |             |
               Deny         Approve
                 |             |
           access_denied   APPROVED
                               |
                          TV polling
                               |
                        token endpoint
                               |
                 Audience-matched access token
                               |
                           Orders API
                    Checks token + resource
~~~

**Conclusion:** `user_code` enables a user to enter or verify **the exact pairing request** from an input-constrained device; `verification_uri` brings the user to a **trusted Authorization Server** to authenticate and review permissions. `verification_uri_complete` can reduce typing via QR but does not replace conscious approval. `device_code` is what the device uses to poll the token endpoint, and access tokens are issued only after the AS verifies **client, grant, code, TTL, state, user decision, and policy**. Securing the system requires protecting **both anti-phishing UX and backend defenses against code guessing, bad polling, replay, and over-scoped issuance**.

## References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): primary specification for device authorization endpoint, user code, verification URI, device code, token polling, and protocol security.
- [RFC 8628 §3.2 — Device Authorization Response](https://www.rfc-editor.org/rfc/rfc8628#section-3.2): required/optional fields `device_code`, `user_code`, `verification_uri`, `verification_uri_complete`, `expires_in`, and `interval`.
- [RFC 8628 §3.3 — User Interaction](https://www.rfc-editor.org/rfc/rfc8628#section-3.3): displaying user code, verification URI, QR, and user experience.
- [RFC 8628 §3.5 — Token Response](https://www.rfc-editor.org/rfc/rfc8628#section-3.5): polling, `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- [RFC 8628 §5 — Security Considerations](https://www.rfc-editor.org/rfc/rfc8628#section-5): user-code brute force, phishing, device protection, and device flow threats.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, grants, scopes, token endpoint, access/refresh tokens, and error responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating token leakage, replay, and OAuth trust boundaries.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): trusted issuer/endpoint metadata when discovery is supported.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer usage and resource server errors.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens with issuer, audience, and scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and active state.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants upon detecting abuse.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens when supported by the architecture.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing ID tokens from access tokens in OIDC profiles.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): implementing AS, OAuth2 device authorization/verification per supported version.
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): validating JWT/opaque access tokens at the API.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): practices for protecting OAuth flows, clients, tokens, and authorization.
