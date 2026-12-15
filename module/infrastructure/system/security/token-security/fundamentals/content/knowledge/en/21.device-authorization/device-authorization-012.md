# Protecting display codes from others

You are signing in to an app on a TV. The TV shows a short code, e.g. **ABCD-EFGH**, along with instructions to open the identity provider's verification page on your phone and enter the code. Someone sitting nearby also sees that code. Is the code a password giving access to your account? **No.** Yet letting uninvolved people use the code can still cause **wrong-account device linking**, and attackers can exploit the code-entry mechanism itself to **trick users into authorizing another device controlled by the attacker**.

In the **OAuth 2.0 Device Authorization Grant (RFC 8628)**, the short code displayed for the user to enter on the second device is called **`user_code`**, often referred to in UI as a *display code* or *device login code*. Its purpose is to help the Authorization Server locate **the pending authorization request of that exact device**. It is **not an access token, refresh token, ID token, or password**. However, the code remains part of a **time-sensitive authorization transaction**: it must be shown to the right person, in the right context, avoiding unnecessary broadcast.

This lesson belongs to the **Device authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It situates display-code protection within the trust model and token lifecycle: OAuth 2.0/OIDC, Authorization Server, Resource Server, JWT/opaque access tokens, refresh tokens, claims, scope, audience, storage, revocation, and preventing credential theft or replay.

After this lesson, you will be able to distinguish the code types in the device flow, explain attacks tied to display codes, design trustworthy verification UIs, minimize code capture/exposure, prevent code guessing and replay, build negative tests, and respond to incidents when codes or related tokens leak.

## 1. Why does the Device Authorization Grant need a display code?

Many devices cannot easily open a full browser or accept password entry: TVs, game consoles, printers, small-screen IoT devices, and CLI tools running in terminals. The **Device Authorization Grant** splits sign-in across two channels:

1. **The device needing access (device client)** contacts the Authorization Server's (AS) **device authorization endpoint**, requesting a transaction awaiting approval.
2. The AS issues **`device_code`**, **`user_code`**, **`verification_uri`**, and expiration/polling details.
3. The device displays **`user_code`** and the trusted verification address; it may also display a QR code if supported by the AS.
4. **The user** opens the verification URI on a **login-capable device**, enters or confirms `user_code`, authenticates, and reviews authorization details.
5. The AS records the user's **approve/deny** decision for the corresponding transaction.
6. The device client **polls the token endpoint using `device_code`** at the AS-specified cadence. Once approved and conditions remain valid, the AS can issue an access token.

~~~mermaid
sequenceDiagram
    actor U as User
    participant D as TV / Device client
    participant AS as Authorization Server
    participant B as Phone Browser
    participant RS as Resource Server
    D->>AS: POST device_authorization_endpoint
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display user_code and verification_uri
    U->>B: Open trusted verification address
    B->>AS: Enter user_code or confirm pre-filled code
    AS->>U: Display client, requested permissions, linking state
    U->>AS: Authenticate + approve/deny
    D->>AS: Poll token endpoint with device_code
    AS-->>D: pending or access token when approved
    D->>RS: Bearer access token intended for RS
    RS-->>D: Data per audience, scope, and policy
~~~

**`user_code` bridges the two channels**, not a credential for calling APIs. Users do not enter passwords on the TV just because it shows a code; they interact only with **the AS's official verification page** on their chosen device.

## 2. Four easily confused values in the device flow

The response from the device authorization endpoint may contain:

~~~json
{
  "device_code": "<opaque-device-code>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://auth.example.org/device",
  "verification_uri_complete": "https://auth.example.org/device?user_code=ABCD-EFGH",
  "expires_in": 600,
  "interval": 5
}
~~~

This is **mock data**, not a response from any specific service. `verification_uri_complete` is an **optional** field; lifetime and interval values are illustrative only. RFC 8628 defines the response structure and polling behavior; not every AS provides QR codes or pre-filled URIs.

| Value | Who uses it? | Role | Should it be displayed publicly? |
|---|---|---|---|
| **user_code / display code** | User enters or cross-checks at verification URI | Locates the exact pending authorization request | Show to the person pairing the device; **do not broadcast widely** |
| **device_code** | Device client sends to token endpoint | Identifier/proof of pending request during polling | **Never display**; keep on client, exclude from QR/logs |
| **verification_uri** | User opens in browser | AS verification/authorization page | Can display as official address, must come from trusted AS |
| **verification_uri_complete** | Browser/QR on second device | Convenient URI that may carry `user_code` | Use only in current flow; avoid leaking URL and query via logs/analytics |
| **access_token** | Device client uses with Resource Server | Calls API per audience/scope | **Never** display on login screen |
| **refresh_token** | Device client uses at token endpoint if issued | Requests fresh access tokens while grant remains valid | **Never** display; store safely and apply revocation policies |
| **OIDC ID token** | Client verifies identity when OIDC flow issues one | Authentication result for client | **Never** use in place of `user_code` or access token |

**Distinguish secrecy levels:** `user_code` is built for the user to read and type, so it cannot be treated like a private key that is never shown. Yet the code is a **pointer to an authorization transaction**: anyone knowing the code can attempt to interact with that transaction. Meanwhile, **`device_code` must be strictly protected** because the device client sends it to the token endpoint to retrieve the outcome once approved.

**Knowing only `user_code` does not grant an access token to whoever sees it.** To receive tokens under the standard flow, the device client must also hold the matching `device_code` and satisfy AS conditions. Still, an outsider using `user_code` can cause **wrong-account linking, denial of service, or manipulation of the approval decision** depending on the scenario.

## 3. Two dangerous scenarios with opposite attack directions

### Scenario A — Someone else sees the code on your device

Your TV shows `ABCD-EFGH`. A bystander snaps a photo of the screen, opens **`verification_uri`**, and types the code before you do. If the AS lets them authenticate with their own account and approve, **your TV can become linked to their account**.

The typical result is **account confusion/account misbinding**: the TV pulls data from an unintended account, and subsequent behavior or users face confusion or unexpected side effects. Depending on policy, the AS may lock the transaction after one decision, forcing the legitimate user to start over.

This **does not mean the person who photographed the code obtained your account's access token**. Which permissions are issued depends on **who signed in, who approved, transaction state, and who holds `device_code`**. Never conflate "display code leaked" with "entire account compromised".

### Scenario B — An attacker hands **their device's code** to the victim

The attacker initiates a device flow on a device or client they control and gets **`user_code` X + `device_code` X**. They then send `user_code` X via email/chat or impersonate support, asking the victim:

> "To verify your account, go to this official page and enter code X."

The victim may open **the genuine AS login website**, authenticate with their own account, and unwittingly **approve the attacker's device**. The attacker still holds **`device_code` X**, keeps polling, and can obtain **the access token for the grant the victim just approved**.

~~~mermaid
sequenceDiagram
    participant X as Attacker's device
    participant AS as Authorization Server
    actor U as Victim
    X->>AS: Initiate device grant
    AS-->>X: device_code X + user_code X
    X-->>U: Trick into entering user_code X via chat/email
    U->>AS: Visit real verification URI and enter X
    AS->>U: Prompt to approve client/device
    U->>AS: Approves due to misunderstanding
    X->>AS: Poll with device_code X
    AS-->>X: Access token if grant approved
~~~

This is **device-code phishing / device authorization grant abuse**. It is dangerous because the login URL can be on **the real domain**: seeing HTTPS and a valid login page is **not enough** to conclude you initiated the transaction yourself.

**Core lesson:** Only enter or confirm codes from **a device you are actively connecting**, and on the verification screen check the app, device (if verifiable), requested permissions, and active account. An unexpected code sent over chat/email **is not a legitimate sign-in request just because the verification page is genuine**.

## 4. Threat model for display codes

| Actor / situation | Capability | Goal or consequence | Mitigation layer |
|---|---|---|---|
| Bystander looking at TV screen | Reads/photographs `user_code` | Wrong-device linking, disrupting transaction | Short-lived codes, cancel/refresh code, clear confirmation |
| Viewer of a livestream/screenshot | Sees an active code | Enters code before device owner | Avoid streaming codes; replace code if exposure suspected |
| Automated code guesser | Tries many `user_code`s | Hijacks/collides with pending requests | Sufficient entropy, rate limiting, appropriate lockout/challenge |
| Attacker holding their own `device_code` | Tricks others into entering matching `user_code` | Victim grants access to attacker's device | Anti-phishing UX, confirming client/device/scope, user education |
| Attacker holding both `device_code` and victim's code | Polls in place of device/client when approved | Steals tokens if bindings bypassed | Keep `device_code` secret, client binding, TLS, and expiry |
| Analytics SDK, APM, or QR scanner | Captures URL carrying `user_code` | Broadcasts transaction via telemetry | Never log sensitive URLs, Referrer-Policy, and SDK hygiene |
| Operator or support system | Asks users to paste codes | Increases exposure and social engineering risk | Never ask for `user_code` via support unless approved exception process |
| User on a public device | Leaves device on waiting screen | Next person continues flow | Auto-timeout, cancel pending grant, reset UI |

**The main danger is not merely "someone saw the code", but a user or system mistaking a code for stronger authority than it carries.** The displayed code must bind to **one specific transaction**, and token-issuance decisions must occur inside an **authenticated user context with a clear approval screen**.

## 5. Designing a display-code screen for real users

A TV UI might display:

~~~text
CONNECT ACCOUNT

1. On your phone or computer, open:
   https://auth.example.org/device

2. Enter the code displayed:
   ABCD-EFGH

3. Only approve if you are connecting this TV yourself.
   Check the app, account, and permissions on the verification page.

The code will expire in: [countdown timer]
[Cancel]  [Get new code]
~~~

This is an **illustrative UI**, not an RFC-mandated design. Useful decisions:

1. **Show the official verification address clearly**, easy to read and verify; avoid confusing domain abbreviations.
2. **Show the code legibly** with characters/grouping matching AS policy; never alter the AS-issued code.
3. **State clearly that users may only approve devices they are directly connecting**; never forward codes to others over messages.
4. **Show expiration**, cancellation, and fresh-code generation where AS/client support it; old codes must stop working after their window.
5. **Hide/clear the code from the screen once the flow ends**, cancels, or expires; especially on shared TVs and kiosks.
6. **Never display `device_code`, `access_token`, `refresh_token`, or ID tokens** in the UI.
7. **Do not capture automatic screenshots/logs** containing the code in diagnostics or screen recorders; if the app supports screen sharing, warn or mask appropriately.

**Do not mask the entire `user_code` so legitimate users cannot read it.** The code needs to be visible at the right moment to the right person; shrink **display duration and visibility scope** without breaking usability.

### Shared devices

For TVs in meeting rooms, hotels, libraries, or public kiosks, consider:

- Waiting screens auto-expire and return to the unlinked state.
- Never silently resume an old transaction when someone else walks up to the device.
- Clear pending pairing state on cancel, sign-out, or reset.
- Control subsequent access to linked accounts; **display codes are the initial linking step**, not a substitute for logout and token deletion policies.

## 6. Verification URI must be trusted, not an arbitrary URL

The device client must use the **device authorization endpoint, verification URI, and token endpoint** from its trusted configured Authorization Server. Never let an arbitrary HTTP response, strange QR scanner, or external parameter change the issuer/target of the flow.

Example:

~~~text
Configured Authorization Server:
  issuer: https://auth.example.org

Device authorization response:
  verification_uri: https://auth.example.org/device
  verification_uri_complete:
    https://auth.example.org/device?user_code=ABCD-EFGH
~~~

**`verification_uri_complete`** can be encoded into a QR code so users avoid typing the code, provided:

- The QR leads to **an address belonging to the trusted AS**, never a URL shortener or third-party domain substituted by someone else.
- When the URL already includes `user_code`, the user should **compare the code shown in the browser with the code on the device** where the AS experience supports it.
- Never click unexpected QR/links sent in email/chat merely because they contain the official domain; **verify who initiated the transaction**.
- Avoid sending `user_code` parameters and OAuth data into analytics, `Referer` headers, browser history, or automated collectors unnecessarily.
- When QR is supported, keep a **manual code-entry path** so users can check the domain themselves and still proceed if QR fails or seems unsafe.

**Domain validation alone does not stop device-code phishing.** An attacker can point a victim to **the real AS** so the victim approves the attacker's grant. Both **trusted URIs** and **transaction-specific user confirmation** are essential.

## 7. The verification screen must tell users what they are approving

Once `user_code` is identified, the AS must not treat that code as a command to "sign in now". The verification page must:

1. Direct the user through an **appropriate authentication flow** or use an existing signed-in session with necessary protections.
2. Identify the **pending client/device grant** from `user_code` and trusted AS-side state.
3. Show the **registered app/client name**, never solely an arbitrary self-declared request string.
4. Show requested **permissions/scopes and resources** clearly; sensitive actions may warrant step-up or stronger confirmation.
5. If the AS holds **verifiable device-identification data**, help the user cross-check the waiting device; never assert exact device name/type purely from an attacker-sent string.
6. Provide separate **Approve** and **Deny** controls; never auto-approve merely upon code entry or hitting `verification_uri_complete`.
7. Bind the decision to the **authenticated account**, current grant, client, scope, resource, lifetime, and pending state.
8. After approve/deny, **never allow reusing `user_code`** to trigger another decision or switch permissions to a different account.

Sample UI:

~~~text
Are you connecting this device?

Application: Example TV (registered)
Transaction code: ABCD-EFGH
Active account: <account-visible-to-user>
Requested access: View your content list

Only continue if this code is displayed on your device.
Never approve codes sent by strangers or support staff.

[Deny]       [Approve]
~~~

This example is a UX illustration only. **An app or device name is not proof of entitlement** if the display source is untrusted; the AS must bind to client registration and grant. Avoid leaking unneeded sensitive details to someone merely probing an invalid code.

### Multi-account scenarios

A user may be signed into multiple accounts in their browser. Before approving, the screen must show **which account will be linked to the device**. If it is the wrong account, they must have a way to switch accounts or deny and start over. This curbs **account misbinding**, not just external attackers.

## 8. Codes must be short enough to type yet hard to guess

In RFC 8628, **`user_code` is entered by humans**, so designs balance three factors:

- **Usability:** short, legible, grouped cleanly on large and small screens.
- **Entropy:** hard to guess while the transaction remains valid.
- **Server defense:** attempt rate limiting and abuse monitoring at the verification endpoint.

A code like **ABCD-EFGH** looks like eight characters, yet actual entropy depends on **the alphabet, generation method, and exclusion constraints**, not character count alone. Never generate `user_code` from timestamps, sequence numbers, or incrementing counters.

### Code-space estimation model

Suppose a code uses independent, uniform draws from an alphabet of size \(A\) with \(L\) random characters:

\[
N = A^L,\qquad H = L\log_2 A
\]

Where \(N\) is the number of possible codes and \(H\) is ideal entropy in bits. Grouping hyphens like **-** may aid readability without adding entropy if fixed in position.

**Illustrative example:** with a 20-character alphabet and 8 random characters:

\[
N = 20^8 = 25{,}600{,}000{,}000
\]

Do not misinterpret this number as "100% secure": servers still have many concurrent pending transactions, guessing speeds, code lifetimes, distribution properties, and CSPRNG quality to account for. Even a large code space falls if the verification endpoint allows millions of unthrottled guesses.

### Rate limiting matters as much as entropy

The Authorization Server should:

- Enforce **throttling/rate limiting** on `user_code` entry by account/session, request source, and appropriate risk signals.
- Cap guess attempts, avoiding disclosing too much to attackers about **which codes exist**.
- Use a CSPRNG and uniform code distribution to minimize guessing hits; handle `user_code` collisions across pending grants.
- Expire pending requests promptly and clean up associated state.
- Consider challenges/additional protections when guessing looks abnormal; avoid locking out broad sets of legitimate users via attacker-induced DoS.
- Never allow valid `user_code` entry to **skip authentication and consent**.

**Holding `user_code` confers no ability to call a Resource Server**, yet lets someone probe for pending grants. Protect both **code entry** and **approval**.

## 9. `user_code` and `device_code` must have separate lifecycles

The device authorization endpoint returns a code pair and TTL. Conceptual lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: AS creates device grant
    PENDING --> APPROVED: User authenticates and approves
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: Exceeded expires_in
    PENDING --> CANCELLED: AS/client cancels if supported
    APPROVED --> REDEEMED: Device polls validly and receives token
    APPROVED --> EXPIRED: Grant expired before completion
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REDEEMED --> [*]
~~~

This diagram is a **design model**, not enum names forced on storage. The AS must keep state transitions **consistent** when multiple people submit codes or multiple pollers run, preventing one transaction from being approved for two accounts or creating multiple policy-violating token branches.

| Stage | Display code | Device code and token issuance authority |
|---|---|---|
| Newly issued | Displayed for user to locate transaction | Kept secret by device client and polled per interval |
| Not yet entered | Valid within TTL | AS returns `authorization_pending` when token endpoint is polled |
| User approves | No longer needs display; AS binds decision to grant | Device can receive tokens on valid poll |
| User denies | Cannot be reused for consent | Token endpoint returns `access_denied` |
| Code expires | Remove from screen or prompt to get a new code | Token endpoint returns `expired_token` per context |
| Completed | Never reuse `user_code` for another transaction | Device grant consumed; tokens managed in their own lifecycle |

**Never reuse a recently expired or terminated `user_code` as though it still represents the old session.** If an AS ever recycles code values after a long cooldown, it must ensure zero confusion with pending grants and preserve transaction integrity.

## 10. Protocol correctness: device authorization response and token polling

### 10.1. Device requests codes

An illustrative **public device client** sends:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

client_id=example-tv&scope=content%3Aread
~~~

**This is not a password login request.** The AS verifies client, allowed permissions, device grant registration, and creates codes. For client types/profiles requiring client authentication, the AS enforces the corresponding method; never treat a public client's `client_id` as a shared secret.

### 10.2. Device client polls the token endpoint using `device_code`

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<opaque-device-code>&client_id=example-tv
~~~

**Never put `user_code` in the `device_code` parameter.** `user_code` belongs at the **user-facing verification URI**; `device_code` travels from **device client to token endpoint**. The grant type is:

~~~text
urn:ietf:params:oauth:grant-type:device_code
~~~

### 10.3. Before the user approves

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "authorization_pending"
}
~~~

When polling needs to slow down, the AS may return:

~~~json
{
  "error": "slow_down"
}
~~~

Per RFC 8628, the client must respect the AS-supplied **interval**; if omitted, default polling is **5 seconds**. Upon receiving **`slow_down`**, the client must increase polling spacing per RFC rules, including adding **at least 5 seconds** to the active interval. Upon `access_denied` or `expired_token`, terminate handling of the old transaction per protocol.

**Never poll rapidly in a tight loop** hoping to "see the token sooner". Polling hits the token endpoint, generates load, and can trigger anti-abuse blocks; it never speeds up user approval.

### 10.4. Success does not turn the display code into an access token

A successful response may look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-for-resource-server>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "content:read"
}
~~~

Only after the AS issues an **access token** does the device client hold a credential to call APIs. That `user_code` was displayed and validly entered **never permits an API to accept `user_code` directly**.

## 11. Avoid authenticating the wrong account or approving the wrong device

A common pitfall on shared TVs:

1. Person A opens the login flow; TV shows `ABCD-EFGH`.
2. A steps away; Person B walks up, sees the code, and enters it on B's phone.
3. AS authenticates B and approves.
4. TV receives tokens **for B's account**, not A's.
5. A returns, assumes the TV signed into A's account, and acts under the wrong account.

To mitigate:

- Verification page shows the user **which account will be used** and **which client/device is being linked**.
- Device shows clear status screens (**waiting / connected / connected to which account**) within safe data-exposure bounds.
- When idle/abandoned, **cancel pending authorization** or let codes expire; never leave a code screen up indefinitely.
- On public devices, offer clear **sign-out/reset** and local token wiping.
- For multi-account/multi-tenant apps, verify account/tenant rights rather than assuming entering a code means the user picked the right account.

Never ask users to type their **password or refresh token into the TV** just to "prove" the code is theirs. The device flow exists specifically to keep interactive user credentials off constrained or less-trusted devices.

## 12. Stopping device-code phishing via transaction confirmation

The rule "only open the official URL" is **necessary yet insufficient**. Attackers can start a flow with a legitimate or lookalike-named client and get a victim to sign in on the real website and approve.

### Red flags on the user side

- Receiving a code from a stranger, unverified support rep, or bot via **email, chat, SMS, or call**.
- Being asked to enter a code when **none of your own devices is awaiting pairing**.
- Consent screen mentions **an unexpected app, account, or permission**.
- Urgent claims like "enter code to avoid account lock", "confirm payroll", or "restore login" unrelated to setting up a device.
- QR or short link bouncing through an unfamiliar domain, even if landing on the real AS.

### Defensive design at the Authorization Server

The AS can improve confirmation quality by:

1. Showing the **trusted client name from registration** and warning not to approve codes that did not originate on your own device.
2. Showing the exact **scope/resource** and account; avoiding contextless one-click "Allow" screens.
3. Requiring stronger **step-up/authentication freshness** for sensitive permissions per policy.
4. Capping pending grants, code creation rate, code entry rate, and abuse signals per client.
5. Monitoring anomalies such as many different users approving device grants for the same client rapidly, without over-collecting sensitive data.
6. Letting users **deny** and inspect/revoke authorized apps/devices.

**No self-asserted `device_name` field suffices as accurate proof the user is connecting a specific TV.** If the AS chooses to display device info, verify its trusted source and assurance level. UX must not make security promises beyond what the system enforces.

## 13. QR codes and `verification_uri_complete`: convenient yet easily forwarded

A QR code can embed `verification_uri_complete` so the browser pre-fills `user_code`. That reduces typing mistakes, yet can make users **less aware of which transaction is being authorized**.

Risks to note:

- QR images captured in livestreams, screenshots, or support logs; others can open the URI carrying `user_code`.
- Physical QR stickers **pasted over** kiosks/TVs or embedded in fake notices sending users to bad URLs.
- Browser/session-replay/analytics tools recording URLs containing the `user_code` query.
- Third-party links opened from the verification page receiving URL parameters via **`Referer`** if misconfigured.
- Attackers sending a QR for **a transaction they started**, pressuring victims to approve.

Mitigations:

- Display the **official hostname** beside the QR, along with the text code for user comparison.
- With `verification_uri_complete`, the AS page must display **the code, app, and permissions being approved**, never auto-approving solely because the query is valid.
- Set an appropriate **`Referrer-Policy`** on code-bearing pages, avoid unnecessary third-party scripts, and restrict telemetry.
- Never distribute QRs/`user_code` over email or social media outside controlled workflows.
- Support **manual code entry** alongside QR so users can navigate to the trusted address themselves.

**QR is neither encryption nor identity verification.** It simply encodes a URL; scanners must guard users against arbitrary URLs, and the AS must validate the authorization transaction before granting access.

## 14. Application defenses: never leak `user_code` into logs

During development, snippets like these easily leak live transactions:

~~~java
// WRONG: never log raw responses or URLs containing pairing codes.
log.info("device authorization response={}", responseBody);
log.debug("verification link={}", verificationUriComplete);
log.info("user_code={}", userCode);
~~~

Replace with **structured audit metadata** omitting `user_code` and `device_code`:

~~~json
{
  "event": "device_authorization_started",
  "request_id": "req-example-401",
  "client_id": "example-tv",
  "result": "pending",
  "expires_in_bucket": "5-15m"
}
~~~

Completion audit:

~~~json
{
  "event": "device_authorization_finished",
  "request_id": "req-example-401",
  "result": "denied",
  "reason_code": "USER_DENIED"
}
~~~

This schema is illustrative, not standard OpenTelemetry or RFC 8628 fields. **`client_id`** should come from trusted registration/verification rather than treating an unverified request string as proven identity. Request IDs must be safe server/app-controlled values, never derived from raw tokens or display codes.

Places to audit:

| Layer | Commonly leaked fields | Mitigation |
|---|---|---|
| **TV/CLI app** | `user_code` in console, screenshots, crash dumps | Never log; display only in time-limited UI |
| **AS device endpoint** | Response containing `device_code`/`user_code` | Never log raw response; allowlist audit fields |
| **AS verification page** | Query containing `user_code` | Exclude raw URL queries from analytics/access logs |
| **AS token endpoint** | Request body with `device_code`; response with tokens | Never log request/response bodies or Authorization headers |
| **API gateway / reverse proxy** | Device-flow URIs, headers, bodies | Redact/strip at source, restrict debug traffic capture |
| **APM/RUM/session replay** | QR/links, verification UI screens | Mask/disable sensitive capture, inspect exported payloads |
| **Support tools** | Code photos, tickets, chats | Never ask users to share codes; instruct to cancel and get new code |

Even though `user_code` is not an access token, logging it creates a path to **correlate authorization sessions** and raises out-of-context abuse risk while the code remains live. **You do not need raw codes in logs to debug the device flow.**

## 15. Java: cleanly separating display code and polling credential

Typed **pseudocode** design example for a device client:

~~~java
// Illustrative model; not a complete OAuth SDK.
record DeviceAuthorizationView(
        String verificationUri,
        String userCode,
        long expiresInSeconds
) {}

record DevicePollState(
        String deviceCode,
        String clientId,
        long intervalSeconds
) {}

final class DeviceFlowCoordinator {
    // Returns only display-safe fields.
    DeviceAuthorizationView toUserView(DeviceAuthResponse r) {
        return new DeviceAuthorizationView(
                r.verificationUri(),
                r.userCode(),
                r.expiresInSeconds()
        );
    }

    // Only the polling component accesses deviceCode.
    DevicePollState toPollState(DeviceAuthResponse r, String clientId) {
        return new DevicePollState(
                r.deviceCode(),
                clientId,
                r.intervalSeconds()
        );
    }

    // Audit receives no userCode, deviceCode, or accessToken.
    void auditResult(String requestId, String safeResultCode) {
        // Log requestId and controlled safeResultCode.
    }
}
~~~

**Never pass `DevicePollState` to UI rendering, analytics serializers, exceptions, or logs.** Java record types in this example **do not guarantee secrecy by themselves**: records auto-generate `toString()`, so **never log the whole record**. In real apps, use dedicated credential types with safe serialization/`toString` policies and restricted access.

On the AS side, pending/approved/redeemed states must be stored **atomically** so concurrent polling or confirmation requests cannot issue multiple tokens outside policy. Never build OAuth state using just an in-memory `Map` if the AS runs multiple instances.

### Pseudocode for time-limited code display

~~~text
startDeviceFlow():
    response = requestDeviceAuthorizationAtTrustedAS()
    verifyResponseShapeAndExpectedVerificationUri(response)
    state = storeDeviceCodePrivately(response.device_code)

    showToUser(
        officialVerificationUri = response.verification_uri,
        displayCode = response.user_code,
        expiresAt = now + response.expires_in
    )

    while not expiredOrCancelled(state):
        pollTokenEndpoint(state.device_code, respectingInterval)
        if approved:
            hideDisplayCodeAndErasePendingCode()
            storeIssuedTokensSafely()
            return
        if deniedOrExpired:
            hideDisplayCodeAndErasePendingCode()
            showSafeFailureMessage()
            return

    hideDisplayCodeAndErasePendingCode()
    offerExplicitRestart()
~~~

This is conceptual logic: real requests must handle HTTP, TLS, OAuth errors, timeouts, client authentication per client type, trusted clocks, and polling synchronization. **Never include `user_code` in token polling requests.**

## 16. After user agrees: access tokens must also match their purpose

The Authorization Server may issue an access token once the device flow succeeds. Yet **a valid, approved display code does not itself prove subsequent API requests are valid**.

| Element | Intended recipient | What must be checked |
|---|---|---|
| **user_code** | AS verification page | Pending grant exists, lifetime, state; user consent |
| **device_code** | AS token endpoint | Exact device grant/client, state, TTL, polling, single-exchange per policy |
| **JWT access token** | Resource Server matching `aud` | Signature/key/issuer, `aud`, `exp`, type/profile, scope, resource policy |
| **Opaque access token** | Resource Server per AS contract | Introspection or trusted state mechanism, exact token type/audience/scope |
| **Refresh token** | AS token endpoint | Client binding, grant, rotation/replay/revocation per policy |
| **OIDC ID token** | OIDC client | Signature, issuer, client audience, expiry, and nonce/flow if applicable |

Example JWT access token issued for Content API:

~~~json
{
  "iss": "https://auth.example.org",
  "sub": "user-42",
  "aud": "content-api",
  "client_id": "example-tv",
  "scope": "content:read",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "access-example-107"
}
~~~

These are **mock claims**, not a signed JWT. JWT access tokens must have profile/signature/claims validated by the Resource Server; opaque tokens need a trusted introspection source. APIs **must never** accept `user_code`, `device_code`, ID tokens, or refresh tokens as Bearer access tokens.

If the AS already issued an access token and the user later discovers they approved an unfamiliar device, **dismissing the code screen is insufficient to revoke issued tokens**. Revoke the grant/tokens and evaluate unexpired access tokens per system policy. Self-contained JWTs may remain valid at APIs until `exp` without extra revocation mechanisms.

## 17. Test matrix: ensuring display codes cannot be misused

A solid test suite covers **UI, Authorization Server, token endpoint, and telemetry**, not just HTTP status codes.

| ID | Scenario | Expected outcome |
|---|---|---|
| **S01** | Permitted device client requests code | AS returns valid `user_code`/`device_code`/`verification_uri`/TTL |
| **S02** | User actively opens official URI, enters right code, authenticates, and approves | Device receives access token matching grant/scope |
| **S03** | User selects deny | Device polling terminates with `access_denied`; no token issued |
| **F01** | Wrong `user_code` entered | Finds/approves no grant; returns safe message |
| **F02** | Expired transaction's `user_code` entered | Refuses approval/token issuance from old grant |
| **F03** | Already approved or consumed `user_code` entered | Does not trigger another authorization |
| **F04** | Same `user_code` probed automatically many times | Rate limiting/throttling and abuse monitoring engage |
| **F05** | Two user sessions try approving the same pending code | One consistent decision, never linking two accounts |
| **F06** | User signed into account B thinking they are connecting account A | Verification page shows actual account, allows deny/switch |
| **F07** | Unauthenticated verification request holding only `user_code` | Does not auto-approve; requires auth/consent per policy |
| **F08** | QR points to domain outside trusted issuer | Device/app or user warned; never treated as valid verification URI |
| **F09** | `verification_uri_complete` carries `user_code` yet browser hasn't approved | Does not auto-issue tokens merely from opening URL |
| **F10** | `user_code` sent via chat and someone else approves | Flow clearly shows client/account/scope and warnings; supports denial/revocation |
| **F11** | Display code sent to error logs, analytics, or tracing | Test fails; telemetry payloads must exclude raw codes |
| **F12** | `device_code` accidentally lands in view model/QR | Test catches bug; never expose polling credentials |
| **F13** | Poll token endpoint using **`user_code`** instead of `device_code` | Rejected |
| **F14** | Poll with unapproved `device_code` | `authorization_pending`, no token |
| **F15** | Poll faster than interval or receive `slow_down` | Client adjusts cadence, stops flooding token endpoint |
| **F16** | Poll expired `device_code` | `expired_token` or profile-valid error; no token issued |
| **F17** | Two concurrent poll requests for an approved grant | Never creates policy-violating multiple issuance branches |
| **F18** | User cancels pending flow in UI (if supported) | AS/client handles cancel cleanly, refuses approving invalidated grant |
| **F19** | Token issued for `content-api` sent to `orders-api` | Resource Server rejects wrong audience |
| **F20** | Refresh token sent as Bearer to Resource Server | API rejects wrong credential type |
| **F21** | Shared device logged out | No lingering access/refresh tokens or local session per policy |
| **F22** | Victim approved strange device, then revokes | AS halts grant/tokens per capability; RS enforces revocation policy |
| **F23** | Gateway/APM debug mode enabled during flow | Zero raw `user_code`, `device_code`, access/refresh tokens in logs |
| **F24** | Multi-AS/multi-issuer system | Device client hits exact trusted issuer endpoints, never mixing grants |

**Tests must inspect actual backend outcomes**: token issuance counts, grant state, linked user account, API access rights, and log copies. A **400** error response alone does not prove no token was issued if a race condition or side effect occurred beforehand.

### Test simulating two users entering one code

~~~text
Given:
  Device D receives user_code U1 and device_code D1.
  U1 is unexpired, pending, and has no approving account yet.

When:
  Browser sessions A and B confirm U1 almost simultaneously.

Then:
  AS enforces consistent/atomic grant state.
  Never records two accounts approving the same device grant.
  Never issues multiple token families outside policy.
  Audit contains only safe metadata, never raw U1/D1.
~~~

This is an architectural test, not a rule that both callers must always be rejected. Policy may pick one winner or require starting a fresh flow on conflict; **what is mandatory is zero conflicting permission states**.

## 18. Incident response when a display code or `device_code` leaks

**If only a displayed `user_code` was photographed**, assess whether the transaction is still pending, whether anyone approved it, and whether the device actually linked to the right account. Users can **cancel/refresh the code** and check link status. Do not jump to concluding the access token was stolen based solely on `user_code` exposure.

**If `device_code` or a token polling request leaked**, risk is higher: another party can try polling the same grant or snatching the result unless prevented by bindings. Inspect logs, token issuance, client binding, and grant state; consider invalidating the pending grant or revoking issued tokens.

**If a user was tricked into approving an attacker's device flow**:

1. Identify the newly approved client/device grant and granted permissions/scopes.
2. Revoke the grant, access/refresh tokens, or associated session via AS mechanisms if available.
3. Check the Resource Server for anomalous access within the window tokens could have remained valid.
4. Prompt the user to review authorized apps/devices and re-authenticate where appropriate.
5. Investigate social engineering vectors, unclear consent UX, rate limiting, or missing security controls.
6. Never ask the user to paste raw `user_code`, `device_code`, or access tokens into support tickets to "verify".

**Revoking a refresh token does not automatically invalidate every already-issued JWT access token immediately.** The Resource Server needs early-revocation support or an accepted remaining-validity window. Even for introspected opaque access tokens, introspection caching can introduce latency.

When evidence involves only a single device grant's display code, **do not automatically conclude the Authorization Server's private signing key was compromised**. Key/issuer revocation is a root-of-trust response appropriate only when evidence or policy indicates corresponding compromise.

## 19. Pre-production checklist for the device flow

1. **Right purpose:** Do you genuinely need the Device Authorization Grant for an input-constrained device instead of forcing users to enter passwords on TV?
2. **Trusted sources:** Does the device client take issuer, device authorization endpoint, verification URI, and token endpoint from authorized AS config?
3. **Code separation:** `user_code` only on screen and verification URI; `device_code` never displayed, never logged, used only for polling?
4. **Unpredictable codes:** `user_code` generated with sufficient entropy, avoiding sequential codes and active-grant collisions?
5. **Rate limiting:** Verification endpoint defends against brute force, bulk code guessing, and abuse?
6. **TTL:** Pending grants, `user_code`, and `device_code` have finite lifetimes, cleanup/cancellation, and no out-of-context reuse?
7. **Device UI:** Shows official address, readable code, countdown, cancel/restart, and never shows real tokens?
8. **Consent:** AS page displays exact client, account, and scope/resource; requires explicit approve, no link-based auto-approve?
9. **Anti-phishing:** Warns against entering codes from chat/email and approving unfamiliar devices?
10. **QR:** QR relies on trusted AS URI; pre-filled codes never bypass auth/consent and never leak queries to third parties?
11. **Account binding:** Tested two users/two tabs submitting the same code and unintended-account scenarios?
12. **Polling:** Exact grant type, uses `device_code`, honors `interval`/`slow_down`, stops on denial/expiry?
13. **Atomicity:** AS guarantees only one valid final approval can exchange for tokens per policy?
14. **Token validation:** APIs accept only access tokens matching issuer, audience, expiry, scope, and resource permissions; reject `user_code`/`device_code`?
15. **Token storage:** Post-success access/refresh/ID tokens stored per client type and policy; never placed in UI or analytics?
16. **Logout/revocation:** Way to wipe sessions on shared devices, revoke grants, and address unexpired access tokens?
17. **Observability:** Proxies, AS, apps, APM, QR/session replay, and support tools never log raw codes/credentials?
18. **Tests:** Positive flows and negative tests covering wrong codes, expiry, guessing, approval races, polling, QR, and phishing UX?
19. **Incident response:** Ability to invalidate pending grants, investigate token issuance, and respond when users mistakenly authorize strange devices?

## 20. Self-assessment questions

**1. Which field in RFC 8628 is typically the display code?** It is **`user_code`**, helping the user locate the exact pending device authorization transaction at the verification URI.

**2. Does knowing `user_code` mean you can retrieve an access token?** No. The device client also needs the matching `device_code`; the Authorization Server must authenticate the user, validate the grant, and decide issuance. Still, exposing `user_code` can cause wrong-account linking or approval manipulation.

**3. Why can a genuine official login website still appear in device-code phishing?** Because an attacker can initiate a device grant themselves and trick a victim into entering **the attacker's code** on the real verification page, then poll using their own `device_code`.

**4. If a TV displays a code while the user is not actively connecting any device, should they enter a code sent by a stranger?** No. Only use codes from a device you are directly connecting, checking client/account/scope before approving.

**5. Can `user_code` and `device_code` be swapped at the token endpoint?** No. `user_code` is entered on the verification page; `device_code` is the credential for the device client to poll the token endpoint under the `device_code` grant type.

**6. Does QR eliminate phishing risk?** No. QR merely encodes a URL for convenience; it can hold an attacker's code or point to a fake domain. The AS page must still authenticate and require contextual approval.

**7. Why must a short code be rate-limited?** Because `user_code` is built for typing and cannot be as long as a private key; capping guesses protects the code space and pending grants from brute force.

**8. Once the user approves, should the display code stay on screen?** No need. Hide it and clear related UI state so others cannot misuse it; the AS must also block reusing completed transactions.

**9. When polling receives `slow_down`, may the client keep the old interval?** No. The client must increase polling spacing per protocol rules and stop when the grant is denied/expired.

**10. Can an access token issued after a device flow be used against any API?** No. A Resource Server accepts only verified access tokens intended for its audience and granted scopes, still unexpired and meeting resource policy.

**11. If someone photographs a TV screen showing `user_code`, must the Authorization Server's signing key be rotated immediately?** Not by default. Assess the pending grant/account binding and cancel/refresh the code or revoke issued tokens; rotate signing keys only when evidence shows key compromise.

**Remember:** **A display code (`user_code`) is neither a password nor an access token, yet it is the sensitive bridge between a waiting device and a user's authorization decision.** Protect it with **short lifetimes, entropy and rate limiting, controlled display, verification of exact device/client/account/scope, anti-phishing, zero code logging, and consistent cancellation/revocation**. Keep **`device_code`** dedicated to token polling and **`access/refresh tokens`** within credential lifecycles; Resource Servers must always validate tokens and permissions instead of trusting a code once shown on a screen.
