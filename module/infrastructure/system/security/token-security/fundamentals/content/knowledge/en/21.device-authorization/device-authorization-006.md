# User completes authentication on another device

## 1. Scenario: signing in to a TV using a phone

A video streaming app runs on a TV whose remote control has only a few buttons. The user wants to sign in to watch purchased content, yet entering a password or MFA code with the remote is cumbersome. An unsafe technique is asking the user to type their username, password, and OTP directly on the TV, where the browser, system software, or hardware may not support a secure authentication interface.

**OAuth 2.0 Device Authorization Grant (RFC 8628)** solves this by **separating where the user authenticates from the device needing access**:

1. **The TV** calls the authorization server (AS) to start a device authorization transaction.
2. The AS returns a secret **`device_code`**, a **`user_code` for the user to see/enter**, and a verification URL `verification_uri`.
3. The TV displays: "On your phone or computer, open `https://auth.example.com/activate` and enter code `WDJB-MJHT`."
4. **The user** opens the valid URL on a phone, signs in at the AS using an appropriate method (password/passkey/MFA if required), sees which app/permissions are requested, and **approves or denies**.
5. Meanwhile, the TV **polls the token endpoint** with `device_code`. Only after the AS confirms the request was granted is the TV issued an access token.
6. The TV uses the access token to call the resource server (RS) subject to defined **audience, scope, lifetime, and security checks**.

The phone screen **does not send the access token directly to the TV**; the AS binds the authentication/authorization result to the device transaction initiated by the TV.

> **Principle:** The user performs authentication/authorization on **another device**; **the input-constrained device** receives tokens via back-channel polling. `user_code` is neither an access token nor a password, and `device_code` is not a code for the user to share publicly.

The **"User completes authentication on another device"** lesson belongs to the **Device authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It connects OAuth 2.0/OIDC, JWT/opaque tokens, access/refresh tokens, scope, audience, issuance–validation–storage–revocation, and defense against credential theft or replay.

## 2. Learning objectives

After studying this lesson, you will be able to:

- Explain when the Device Authorization Grant fits TVs, consoles, CLIs, or IoT devices with constrained UIs.
- Distinguish **device authorization endpoint**, **verification URI**, **token endpoint**, and **resource server endpoint**.
- Understand the full semantics of `device_code`, `user_code`, `verification_uri`, `verification_uri_complete`, `expires_in`, and `interval`.
- Describe how **a user signs in/consents on another device** without sharing passwords with the TV.
- Implement a non-overlapping polling algorithm honoring `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- Analyze attacks involving **remote phishing, device misbinding, user-code guessing, token theft/replay**.
- Build policies for public/shared devices: least privilege, token storage, logout, revocation, and data erasure.
- Distinguish **OAuth issuing access tokens** from **OIDC authenticating user identity**.
- Design tests for exact transaction binding, token audience, and resource permissions.

## 3. Who does what in the Device Authorization Grant?

| Role | Example | Responsibility |
| --- | --- | --- |
| **Resource owner/end-user** | Video account holder | Authenticates and decides whether to grant permissions to the client |
| **OAuth client / device** | TV app with `client_id=stream-tv` | Starts transaction, displays code, polls, and uses tokens |
| **Authorization server (AS)** | `https://auth.example.com` | Issues codes, authenticates user in browser, records consent, issues tokens |
| **User agent on another device** | Phone/laptop browser | Renders AS page for user to authenticate/approve |
| **Resource server (RS)** | `https://video-api.example.com` | Verifies access token, scope/audience, and content viewing rights |

**The two devices have distinct roles:**

- **TV**: needs the access token; may lack a capable browser or keyboard; holds `device_code` during polling.
- **Phone**: used solely to **interact with the AS** in a separate session. No Bluetooth, QR scanner, local network, or direct connection to the TV is required for tokens to be issued.

There is no rule stating "the phone must be the user's personal device" in every case, yet users should use a **trusted device/browser** and know clearly which client they are approving.

### 3.1. Why not use Authorization Code + PKCE on the TV?

If a device can use a **system browser/external user-agent** and a trusted callback, Authorization Code + PKCE can still fit. The Device Authorization Grant is especially helpful when the device is **input-constrained** or browser/redirect callbacks are awkward.

Never pick the device flow to skip security steps:

- The user still needs authentication/consent when policy requires.
- The AS still verifies client registration/grant and restricts scopes/resources.
- The token endpoint still enforces codes, expiration, rate limiting, and anti-replay.
- The RS still validates JWT/opaque tokens, audience, lifetime, and business permissions.

### 3.2. Not the Client Credentials Grant

The **Client Credentials Grant** issues tokens based on a **workload/client's** own authority; there is no end-user interaction. The Device Authorization Grant typically requires **a user on another device to authenticate and approve**.

Example:

```text
TV needs to read the content list of a user's account:
  -> Device Authorization Grant, user approves on phone

Background server needs to read configuration of the service itself:
  -> Client Credentials Grant if confidential client/grant applies
```

Do not use client credentials tokens holding broad access to user accounts to "skip" phone authentication.

## 4. End-to-end diagram: phone authenticates, TV receives token

```mermaid
sequenceDiagram
    actor U as User
    participant TV as TV / Device client
    participant AS as Authorization Server
    participant Phone as Phone Browser
    participant API as Video API

    TV->>AS: POST device_authorization_endpoint (client_id, scope)
    AS-->>TV: device_code, user_code, verification_uri, expires_in, interval
    TV-->>U: Display URL + user_code (or QR)

    loop Polling per interval
        TV->>AS: POST /token: device_code grant
        AS-->>TV: authorization_pending (before user confirms)
    end

    U->>Phone: Open verification_uri on another device
    Phone->>AS: GET verification page
    AS-->>Phone: UI to enter/review user_code
    U->>Phone: Enter code and login/MFA if needed
    Phone->>AS: Confirm client + permissions or deny
    AS->>AS: Bind decision to device authorization transaction
    AS-->>Phone: Completion notice on phone

    TV->>AS: POST /token with device_code on valid poll
    AS-->>TV: access_token, token_type, expires_in...
    TV->>API: Authorization: Bearer access_token
    API->>API: Validate iss/aud/exp/scope + resource policy
    API-->>TV: Content if authorized
```

**Key point:** When the phone reports "success", it does not necessarily control the TV directly. The TV must **keep polling the exact token endpoint** to receive the response. If the TV loses connectivity or `device_code` expires, the user may have to start a new request.

## 5. Device authorization endpoint: where the transaction begins

RFC 8628 defines a **device authorization endpoint** advertised by the AS. It differs from the regular authorization endpoint (commonly `/authorize`) that browsers use for the Authorization Code flow.

Simplified discovery metadata example:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/token",
  "device_authorization_endpoint": "https://auth.example.com/device_authorization",
  "grant_types_supported": [
    "authorization_code",
    "urn:ietf:params:oauth:grant-type:device_code"
  ]
}
```

This is an **example**, not the full path/metadata layout of every AS. OAuth 2.0 Authorization Server Metadata (RFC 8414) and related extensions can advertise endpoints/capabilities. Applications **must obtain URLs from a trusted issuer/configuration**, never following arbitrary URLs sent to the TV by users or attackers.

### 5.1. Initiating HTTP request

With an example public device client:

```http
POST /device_authorization HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=stream-tv&scope=video%3Aread
```

Per RFC 8628:

- `client_id` identifies the client; **required if the client does not authenticate via another client authentication mechanism** supported by the AS.
- `scope` is **optional** per standard; the AS controls default/allowed scopes.
- The request goes to the **device authorization endpoint**, not `/authorize` or `/token`.
- The form body must be properly encoded as `application/x-www-form-urlencoded`.
- The endpoint requires HTTPS/TLS and input/abuse protection.

A client can be public or confidential depending on credential-protection capability and AS policy. **A TV app shipping a baked-in client secret inside firmware/app should not be assumed confidential by default**.

### 5.2. What must the AS verify?

1. Does the client ID/registration exist, is it active, and is it permitted to use the Device Authorization Grant?
2. If client authentication is required/registered, is the authentication method valid?
3. Are the requested scopes/resources within the client's policy?
4. Are rate limits, pending device session quotas, and lifetimes enforced?
5. Does the new device transaction have sufficient-entropy IDs/codes with **no collision**?
6. Is the mapping among `device_code`, `user_code`, client, scope/resource, and expiry stored securely?
7. Does `verification_uri` belong to the trusted, configured AS origin?
8. Is logging of sensitive codes/token request bodies prevented?

The AS does not grant access at this step. **The device authorization response only opens a request awaiting user confirmation**; it does not imply a valid user identity or consent yet exists.

## 6. Device authorization response: six essential fields

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<high_entropy_device_code>",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://auth.example.com/activate",
  "verification_uri_complete":
      "https://auth.example.com/activate?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

These are **illustrative values**; real responses may vary in format/code/URI by AS. `verification_uri_complete` is **optional**; `interval` is also **optional**, defaulting to 5 seconds if omitted by the AS.

| Field | Purpose | Who uses it? |
| --- | --- | --- |
| `device_code` | High-entropy credential/handle for client to **poll the token endpoint** | **TV**; never shown to user |
| `user_code` | Easy-to-enter code for user to link action to device request | **User** on verification page |
| `verification_uri` | Official page where user enters the code | **Phone browser** |
| `verification_uri_complete` | Full URL containing user code info for simplification/QR | **Phone browser**, if AS supports |
| `expires_in` | Seconds before device code/user code expire | TV computes deadline and AS enforces |
| `interval` | Minimum seconds between polls per AS | TV polling scheduler |

### 6.1. `device_code` is not `user_code`

**`device_code`** is the value used **at the token endpoint** to retrieve access tokens after user approval. It must be unpredictable, kept secret inside the device client, and absent from QR codes or public UI. The AS must bind the device code to the exact client and transaction.

**`user_code`** is designed for **the user to see and enter**. It is typically short and easy to read/type, giving it lower entropy than the device code. The AS must guard the code-entry endpoint with short lifetimes, rate limiting, and anti-guessing controls.

Never write:

```text
Wrong:
  Display device_code on the TV for the user to type.

Wrong:
  TV sends user_code to /token as the grant credential.

Right:
  TV holds device_code and polls /token.
  User uses user_code at the AS's verification_uri.
```

### 6.2. `verification_uri_complete` and QR codes

A QR code can contain `verification_uri_complete` so the user scans it, opens the AS page, and **auto-fills the user code**.

However:

- The URL must still be a **trusted AS origin** over HTTPS.
- Pre-filling the code **must not automatically imply user agreement**.
- The AS must display the right client/permissions and require the user's **intentional confirmation**; high-sensitivity use cases should include a device/code cross-check step.
- The user can type the code manually at `verification_uri` if QR is not used.
- QR codes must never contain `device_code`, access tokens, refresh tokens, or client secrets.

A QR code whose URL points to a domain looking like the AS yet actually hitting another site could be **phishing**. The TV should use the URL from the **verified AS's** response/config, never a user-supplied URL.

### 6.3. `expires_in` differs from `interval`

```text
expires_in = 600:
  Device authorization transaction expires after about 10 minutes.

interval = 5:
  Client must not poll continuously; initially must wait at least 5 seconds between requests.
```

The two values serve different purposes. Never treat `expires_in=600` as the polling period, and never treat `interval=5` as the lifetime of the access token issued later.

## 7. What does the TV display to the user?

A good interface is concise, clear, and easy to read:

```text
┌─────────────────────────────────────────┐
│ Connect Video Account                   │
│                                         │
│ 1. Open on your phone or computer:      │
│    https://auth.example.com/activate    │
│                                         │
│ 2. Enter code:                          │
│               WDJB-MJHT                 │
│                                         │
│ 3. Check app name and allow only if     │
│    you are signing in to this TV.       │
│                                         │
│ Code expires in 10 minutes.             │
│ [New code]          [Cancel]            │
└─────────────────────────────────────────┘
```

**Note:** Address, code, and duration in the box are examples. Never display `<device_code>` or JSON token responses.

### 7.1. Guiding the user to verify the right device

If the user stands in front of the TV, clicks "Sign in", and sees the code on the TV, they have clear context to confirm. The phone UI should help the user answer:

- Did I **just request connecting** this TV/console/CLI?
- Does the code I enter **match the code on the screen**?
- Is the AS page on the **right domain and HTTPS**?
- Does the client shown by the AS match the **expected app**?
- Are the requested scopes/permissions appropriate?
- Is the account signed in on my phone the account I want on the TV?

If they **did not initiate the request themselves**, they must **deny**. That is a crucial defense against **device-code phishing**.

### 7.2. Never ask the user to enter a password on the TV

In the standard device grant flow, the TV **never needs the user's password, OTP, passkey secret, or AS session cookie**. The user completes authentication in another device's browser directly with the AS.

If a TV app asks the user to type their IdP password onto the TV to "sync to phone", that is **not the described device authorization flow** and must be assessed for credential collection/phishing risk.

## 8. On the phone, what does the user actually do?

This phase is the core topic of this lesson: **User completes authentication on another device**.

### 8.1. Opening the AS's verification page

The user opens:

```text
https://auth.example.com/activate
```

or scans a QR leading to the AS-provided complete URL.

The browser establishes an HTTPS connection to the AS. If the browser already holds an SSO session with the AS, the AS **may** leverage that session; otherwise, the AS prompts the user to sign in using a supported method.

**Signing in on the phone is authenticating with the AS**, not sending a password to the TV. The user agent only exchanges forms/challenges between the browser and the AS per the AS's login protocol.

### 8.2. Entering `user_code`

The AS page may prompt:

```text
Enter the code shown on your device:

[ W D J B - M J H T ]

[Continue]
```

The AS checks the code:

- Does it exist and is it unexpired?
- Has it exceeded wrong-attempt limits?
- Is it bound to a registered client, active transaction, and pending state?
- Was it previously approved/denied or consumed?
- Does it match the published format and canonicalization policy?

The AS must not permit brute-forcing user codes with thousands of rapid guesses. Depending on design, hyphens/case sensitivity may be relaxed in **the code-entry UI**, yet normalization must be **consistent and must not meaningfully weaken entropy/anti-guessing**.

### 8.3. User authentication

If no valid session exists or re-authentication is required, the AS may require:

- Passkey/WebAuthn.
- Username/password per policy.
- MFA/OTP or additional verification.
- Properly linked enterprise SSO.
- Risk checks/step-up for sensitive permissions.

**Device grant does not mandate a specific login method.** It defines how to connect user authorization outcomes to the device transaction; the AS enforces its own authentication policy.

### 8.4. Showing confirmation before approving

The AS should show enough detail for the user to evaluate:

```text
Application "Video TV" wants to connect to your account.

Requesting device: Living Room TV (if info is verified)
Requested permissions:
  - View list of purchased content
  - Stream video per subscription plan

Did you just enter code WDJB-MJHT from your TV?

[No, deny]               [Yes, allow]
```

**Do not blindly trust a client-supplied device name.** An attacker can send the string "Living Room TV" if the AS lacks an independent verification source. Display the client name from **trusted registration** and present device metadata at its corresponding assurance level.

Specifically, if `verification_uri_complete` pre-fills `user_code`, the AS still requires **intentional confirmation**, never auto-approving simply because the user opened the URL.

### 8.5. AS records the decision and the TV is notified indirectly

If the user chooses **Allow**, the AS:

1. Verifies the user session and authentication context are valid.
2. Confirms `user_code` maps to the exact unexpired device authorization transaction.
3. Checks client registration, scopes/resources, and consent/policy.
4. Binds the **user subject/authorization grant** to that transaction.
5. Transitions state to **approved/authorized** atomically.
6. Displays a "You can return to your TV" message on the phone.

**The AS does not push the raw access token to the phone browser.** The TV will receive the token on **the next valid token endpoint poll**.

If the user chooses **Deny**, the transaction moves to denied and the TV receives `access_denied` when polling.

### 8.6. Phone account may differ from expected user account

If the phone browser is signed into a relative's account, the user could inadvertently let the TV use **the wrong account**. The confirmation screen must display **the identity/account being authorized**, allowing the user to switch accounts or deny.

Never assume "this phone belongs to user A so the AS session is definitely user A". Authorization binds to the **browser's verified session**, not the physical device name.

## 9. How does the AS bind user-code and device-code?

A logical record:

```text
transaction_id: tx-901
client_id: stream-tv
device_code_digest: HMAC(server_key, raw_device_code)
user_code_lookup: protected mapping for "WDJB-MJHT"
status: PENDING
created_at: T0
expires_at: T0 + 600 s
poll_interval: 5 s
requested_scope: video:read
requested_resource: https://video-api.example.com
authorized_subject: null
grant: null
```

After the user confirms:

```text
transaction_id: tx-901
status: AUTHORIZED
authorized_subject: user-123
granted_scope: video:read
granted_resource: https://video-api.example.com
authorized_at: T1
```

When the TV polls successfully:

```text
transaction_id: tx-901
status: CONSUMED
access_token: issued according to grant/policy
```

This is solely an **illustrative data model**, not a mandatory structure in RFC 8628.

### 9.1. Crucial AS invariants

The AS must ensure:

- `user_code` maps to **exactly one active transaction** under allowed policy.
- `device_code` is validated as a high-entropy credential, **not solely via `client_id`**.
- Token requests are valid only for the **client** for which the device transaction was created (plus client auth if applicable).
- User approval applies to **the exact requested/granted scope/resource**.
- Transactions expire and cannot be approved after expiry.
- Once tokens are issued, the device code cannot keep issuing multiple independent tokens.
- Denial/revocation/timeout blocks token issuance.
- Across multiple AS nodes, approval/consumption states maintain proper **atomicity/consistency**.

### 9.2. A short displayed code cannot be a high-entropy secret

`user_code` is designed for easy entry, so guessing it is more practical than guessing `device_code`. Protecting user-code verification requires:

- Short lifetimes and keeping active code counts small where possible.
- Multi-signal rate limiting.
- Blocking uncontrolled bulk attempts.
- Anti-enumeration and abuse-prevention policies.
- Avoiding excessive disclosure of account details or client metadata for unverified codes.
- Requiring real authentication/consent before approval.

**Knowing only the user code is insufficient to poll the token endpoint and obtain an access token.** The AS must demand the matching `device_code`, client binding, and approved state. If a server lets someone knowing the user code fetch tokens directly, it breaks the RFC 8628 model.

## 10. Polling the token endpoint: standard request

The TV calls the token endpoint via **form-encoded HTTP POST**:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<device_code>&client_id=stream-tv
```

Form-decoded grant type value:

```text
urn:ietf:params:oauth:grant-type:device_code
```

For a public client like the TV in the example:

- `grant_type`: **required** and must be the Device Authorization Grant URN.
- `device_code`: **required** and must match the AS-issued code.
- `client_id`: required when the client does not authenticate via another method, per RFC 8628.
- Do not send `user_code` in the token request.
- Do not send user password, browser session cookie, or MFA secret to the TV.
- If a confidential client has a registered authentication method, the AS verifies it accordingly.

### 10.1. Why not poll with GET?

This is a credential-bearing request. `device_code` must be protected and never placed in a URL/query string:

```text
Wrong:
  GET /token?device_code=<secret>&grant_type=...

Right:
  POST /token
  Content-Type: application/x-www-form-urlencoded
  body: grant_type=...&device_code=...&client_id=...
```

Query strings can appear in access logs, proxies, and monitoring systems. HTTPS/TLS, log masking, and request limits are also essential.

### 10.2. A poll before the user approves

The AS returns an OAuth error:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_pending"
}
```

**This is a normal flow state**, not a sign of a wrong password or AS failure. The TV should keep waiting and poll at the proper interval.

Never recreate the device authorization transaction after **every** `authorization_pending`, because the user entering the old code will never match the new transaction.

## 11. Four critical polling errors per RFC 8628

| `error` | Meaning | TV behavior |
| --- | --- | --- |
| `authorization_pending` | User has not finished authorization | **Keep polling**, no faster than interval |
| `slow_down` | Client polling too fast or AS asks to slow down | **Increase interval by at least 5 seconds for this and subsequent polls** |
| `access_denied` | User/AS denied authorization | **Stop polling**, display denial |
| `expired_token` | Device code expired or request no longer valid | **Stop polling**, invite user to start a new flow |

Other errors such as `invalid_client`, `invalid_request`, `unauthorized_client`, `invalid_grant`, network errors, or server errors can occur per OAuth/profile/AS. Never lump all errors into `authorization_pending` and poll forever.

### 11.1. `authorization_pending`

Flow:

```text
t0: TV receives interval = 5
t5:  poll -> authorization_pending
t10: poll -> authorization_pending
t15: user approves on phone
t15+: TV valid poll -> can receive token
```

Timings are illustrative. In practice, enforce deadlines and avoid multiple concurrent requests.

### 11.2. `slow_down`

If the AS returns:

```json
{"error":"slow_down"}
```

per RFC 8628, the client must **increase the polling interval by 5 seconds** over its current interval **for this and all subsequent polls**. For example:

```text
Initial interval = 5 s
AS returns slow_down
New interval >= 10 s
Next slow_down
New interval >= 15 s
```

Do not handle `slow_down` by simply "sleeping 5 seconds once and reverting to the old interval". Never spawn two parallel polling timers.

### 11.3. `access_denied`

When the user denies on the phone, the TV must **stop polling** and display a safe message:

```text
Connection request was denied.
You can try again with a new code if this is your device.
```

Do not immediately auto-create another authorization request, spam user approvals, or try escalating scopes until approved.

### 11.4. `expired_token`

When the device authorization expires:

```text
Code has expired.
Select "Get new code" if you still want to sign in.
```

The TV must **clear old state** and use a new device code only after intentionally creating a new transaction. The AS must enforce expiry even if a client keeps polling due to a skewed clock.

### 11.5. Connection errors or request timeouts

RFC 8628 recommends that on connection timeouts, the client **reduce polling frequency**, moving toward exponential backoff rather than overloading the server. A practical scheduler:

- Waits at least the AS-requested `interval`.
- On timeout/5xx/429, applies backoff/jitter per policy and `Retry-After` when present.
- Never retries `device_code` endlessly past the deadline.
- While a poll request is running, **never send another concurrent poll request**.
- Never guess the user approved simply because no response arrived.

**Note:** `slow_down` has the specific rule **increase interval by at least 5 seconds**; network-error backoff is an additional policy and must never poll faster than the minimum interval.

## 12. Polling state machine on the TV

A client can manage states:

```text
IDLE
  -> REQUESTING_DEVICE_CODE
  -> WAITING_FOR_USER
  -> POLLING
      -> AUTHORIZATION_PENDING  -> WAITING -> POLLING
      -> SLOW_DOWN              -> WAITING_LONGER -> POLLING
      -> TOKEN_RECEIVED         -> AUTHENTICATED
      -> ACCESS_DENIED          -> STOPPED
      -> EXPIRED                -> STOPPED
      -> NETWORK_ERROR          -> BACKOFF or STOPPED
  -> USER_CANCELLED             -> STOPPED
```

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> REQUESTING: User selects Sign in
    REQUESTING --> WAITING: Receive device_code + user_code
    WAITING --> POLLING: Poll time reached
    POLLING --> WAITING: authorization_pending
    POLLING --> SLOW: slow_down
    SLOW --> WAITING: Increase interval >= 5s
    POLLING --> AUTHENTICATED: Valid AT issued
    POLLING --> DENIED: access_denied
    POLLING --> EXPIRED: expired_token / deadline
    WAITING --> CANCELLED: User cancels
    AUTHENTICATED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Real implementations can store deadline, interval, transaction ID, request-in-flight flag, cancellation token, and network-change events. The goal is **each transaction has one owner and one controlled polling loop**.

### 12.1. Why not use a naive `setInterval`?

An anti-pattern:

```javascript
// Anti-pattern: requests can overlap if network is slow.
setInterval(async () => {
  await pollTokenEndpoint(deviceCode);
}, 1000);
```

Risks:

- Polls faster than the AS-provided `interval`.
- Previous request has not finished when the next request fires.
- One request gets the token while another keeps polling the consumed device code.
- Violates `slow_down`.
- Increases AS load and triggers hard-to-diagnose errors.

Use a **sequential loop**: wait, send **one** request, process response, update delay and deadline, and only then schedule the next one.

### 12.2. Using monotonic time where appropriate

On the device client, `deadline = monotonic_now + expires_in` measures elapsed time largely unaffected by user clock changes. Still, **the AS is the final arbiter of expiry**; any code expired at the AS must be rejected even if the device clock calculates otherwise.

## 13. Basic correct polling pseudocode

```text
function waitForDeviceAuthorization(deviceResponse):
    require deviceResponse.device_code is nonempty
    require deviceResponse.expires_in > 0

    deviceCode = deviceResponse.device_code
    deadline = monotonicNow() + deviceResponse.expires_in
    pollInterval = max(allowedMinimum, deviceResponse.interval or 5s)

    while not cancelled:
        if monotonicNow() >= deadline:
            return EXPIRED

        sleepUntilNextAllowedPoll(pollInterval, deadline)
        if monotonicNow() >= deadline:
            return EXPIRED

        response = POST trustedTokenEndpoint with:
            grant_type = "urn:ietf:params:oauth:grant-type:device_code"
            device_code = deviceCode
            client_id = registeredClientId

        if response is valid token success:
            stopPolling()
            securelyAcceptAndStoreToken(response)
            return SUCCESS

        switch response.error:
            case "authorization_pending":
                continue

            case "slow_down":
                pollInterval = pollInterval + atLeast(5 seconds)
                continue

            case "access_denied":
                return DENIED

            case "expired_token":
                return EXPIRED

            case network_timeout:
                pollInterval = applyExponentialBackoffAtLeastCurrent(pollInterval)
                continueIfBeforeDeadline()

            default:
                return FAILED_SAFELY

    return CANCELLED
```

This is **educational pseudocode**, not a production OAuth client. Real implementations must bound response size, HTTP timeouts, TLS, classify other errors, handle state cancellation, clock skew, and store tokens per profile. **Never send `device_code` to business APIs.**

## 14. Java 17 example: device request and polling

The example below uses `java.net.http.HttpClient` and Jackson Databind for readability. It illustrates a **public device client** with a trusted configured AS, without a client secret bundled on the TV. In production, prefer a suitable OAuth/OIDC SDK and add full configuration, safe telemetry, retry policies, and storage protection.

### 14.1. Example code

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class DeviceAuthorizationExample {
    private static final String CLIENT_ID = "stream-tv";
    private static final URI DEVICE_ENDPOINT =
            URI.create("https://auth.example.com/device_authorization");
    private static final URI TOKEN_ENDPOINT =
            URI.create("https://auth.example.com/token");
    private static final String GRANT_TYPE =
            "urn:ietf:params:oauth:grant-type:device_code";

    private static final ObjectMapper JSON = new ObjectMapper();
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static JsonNode postForm(URI endpoint, String formBody)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        formBody, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = HTTP.send(request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        // Example parses JSON for both success/error; never log raw response body.
        if (response.statusCode() != 200 && response.statusCode() != 400) {
            throw new IllegalStateException(
                    "Unexpected AS response status: " + response.statusCode());
        }
        return JSON.readTree(response.body());
    }

    private static JsonNode beginAuthorization() throws Exception {
        return postForm(
                DEVICE_ENDPOINT,
                "client_id=" + form(CLIENT_ID)
                        + "&scope=" + form("video:read"));
    }

    private static JsonNode pollOnce(String deviceCode) throws Exception {
        String body = "grant_type=" + form(GRANT_TYPE)
                + "&device_code=" + form(deviceCode)
                + "&client_id=" + form(CLIENT_ID);
        return postForm(TOKEN_ENDPOINT, body);
    }

    public static void main(String[] args) throws Exception {
        JsonNode device = beginAuthorization();

        String deviceCode = device.path("device_code").asText();
        String userCode = device.path("user_code").asText();
        String verificationUri = device.path("verification_uri").asText();
        long expiresIn = device.path("expires_in").asLong();
        long interval = device.has("interval")
                ? device.path("interval").asLong()
                : 5L;

        if (deviceCode.isEmpty() || userCode.isEmpty()
                || expiresIn <= 0 || interval < 0) {
            throw new IllegalStateException("Invalid device response");
        }

        // Display only user code + verification URI from trusted AS.
        // Production: check HTTPS and origin of verification URI.
        System.out.println("Open: " + verificationUri);
        System.out.println("Enter user code: " + userCode);
        // Never print deviceCode or access token.

        long deadline = System.nanoTime()
                + Duration.ofSeconds(expiresIn).toNanos();
        long currentInterval = Math.max(1L, interval);

        while (System.nanoTime() < deadline) {
            Thread.sleep(Duration.ofSeconds(currentInterval).toMillis());

            if (System.nanoTime() >= deadline) {
                break;
            }

            JsonNode response = pollOnce(deviceCode);
            if (response.hasNonNull("access_token")) {
                // Production: verify token_type, expires_in,
                // scope/resource, store token safely, do not log.
                System.out.println("Authorization completed.");
                return;
            }

            String error = response.path("error").asText();
            switch (error) {
                case "authorization_pending" -> {
                    // Keep waiting.
                }
                case "slow_down" -> currentInterval += 5L;
                case "access_denied" -> {
                    System.out.println("User denied authorization.");
                    return;
                }
                case "expired_token" -> {
                    System.out.println("Device code expired.");
                    return;
                }
                default -> throw new IllegalStateException(
                        "Device authorization cannot continue; error=" + error);
            }
        }

        System.out.println("Device authorization expired locally.");
    }
}
```

### 14.2. Security limitations of the example

The code intentionally focuses on **the mechanics of two-device interaction** and **polling**; it is insufficient for production:

1. **Never hardcode a client secret** in the TV app. If the client uses an AS-supported authentication method, follow registration strictly.
2. Validate device response fields by **schema, size limits, numeric types**, and reject URIs outside the configured AS origin. The example only comments on this without verifying `verification_uri`.
3. HTTP error statuses can differ from 200/400 depending on AS/profile. Real clients must parse bodies/schemas properly, limit content length, and avoid treating fake 200 replies as tokens.
4. Do not blindly accept any JSON containing `access_token` when `token_type` or other conditions fail; this example **does not verify the token response**.
5. Handle timeouts, cancellation, connection failures, `Retry-After`, exponential backoff, and overflow-safe monotonic clocks.
6. If the AS returns `interval=0` or an unreasonable value, real behavior must follow **protocol/metadata/policy**, never dropping all limits to hammer the token endpoint. The illustrative floor of one second is not an RFC requirement.
7. Never conclude the AS rejected the user solely from a network error. Classify ambiguous failures.
8. Once tokens are issued, real deployments must **store access/refresh tokens securely**, protect APIs, and refresh per policy; the example just prints "completed".
9. Never automatically follow token endpoint HTTP redirects to unknown hosts that could leak `device_code`.
10. Never run multiple instances of the polling loop for the same `device_code`.
11. Never send raw device code, user code, access token, or JSON response to logs/crash reports.
12. Never disable HTTPS certificate verification just because a device has an outdated trust store.

### 14.3. Running without writing new classes?

When using an OAuth/OIDC framework for Java/Spring, prefer a **verified client library/authorized-client manager** supporting the device flow per library/version, instead of hand-rolling HTTP parsers and polling loops. Even when using a library, implementers still need to understand **`slow_down` handling, deadline calculation, and cancellation**.

## 15. When tokens are issued, what does the TV receive?

A response after the user has approved:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access_token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "video:read"
}
```

Some AS/grants **may** also issue `refresh_token` or, with valid OIDC, identity tokens/metadata per profile. Never assume every device response includes a refresh token or ID token.

### 15.1. `device_code` does not become an access token

The token endpoint must:

- Verify the device transaction is valid and belongs to the right client.
- Verify the user validly approved and which scopes/resources are granted.
- Mark the transaction **consumed** atomically.
- Issue a **fresh access token** per policy.
- Reject reusing the device code after a successful token response.
- Never issue tokens for denied/expired transactions.

The device code is a temporary credential for **the token issuance flow**; it is not a token for calling the Video API.

### 15.2. The RS still must validate the access token

TV calls:

```http
GET /library HTTP/1.1
Host: video-api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

Video API validates:

1. Access token matches expected profile/type (reject ID tokens or device codes).
2. JWT signature or trusted opaque token introspection.
3. `iss` matches the trusted AS.
4. `aud` matches Video API.
5. `exp`, `nbf`, and time conditions.
6. `scope` is sufficient for the endpoint, e.g., `video:read`.
7. User/tenant/current subscription entitlement permissions.
8. DPoP/mTLS sender binding if the token is sender-constrained.

**Having authenticated on the phone does not mean the user can watch every piece of content on the TV.** The RS must check subscription tier, age ratings, and content distribution rights per policy.

### 15.3. JWT and opaque access tokens

| Type | How does the RS validate? | Trade-off |
| --- | --- | --- |
| **Signed JWT access token** | Verify signature, issuer, audience, expiration, scope, and profile | Locally verifiable, yet permissions/revocation can lag |
| **Opaque access token** | Introspection/lookup against authoritative AS | Easier to hide claims from clients, yet adds latency/AS dependency |
| **Sender-constrained token** | In addition to token, verify proof/key binding | Limits replay of a standalone copied token while keys stay protected |

Token format is not proof the user entered a code on their phone; **AS issuance and RS validation** form the full trust boundary that must be implemented.

## 16. OIDC: when the real goal is identity login

RFC 8628's Device Authorization Grant is **an OAuth 2.0 authorization grant**, not automatically a full OIDC flow. If an app needs to confirm **who signed in**, the AS/OP and client must support the corresponding OIDC profile.

If the client requests `scope=openid` and the system supports device authorization for OIDC, the token endpoint may return an **ID token** per profile.

### 16.1. Distinguishing ID token and access token

| Token | Intended recipient | Purpose |
| --- | --- | --- |
| `device_code` | AS token endpoint | Look up approved device transaction |
| `user_code` | AS verification page | Link user action to transaction |
| **Access token** | Video API/RS with matching audience | Access protected resources |
| **ID token** | OIDC client, typically `aud=client_id` | Verify authentication event details |
| **Refresh token** | AS token endpoint | Request new ATs if grant/policy allows |

**An ID token is not an access token for the Video API**, even if both are JWTs signed by the same issuer.

### 16.2. Additional OIDC checks still needed

When receiving an ID token, the OIDC client verifies:

- Signature/JWKS and allowed algorithms.
- Issuer and audience targeting the exact client.
- Expiration and required claims.
- `nonce` if used or required by the profile/request.
- `auth_time`, `acr`/`amr`, or authentication freshness conditions if needed by the app.

Never "trust the display name" from the TV screen, user code, or unverified response body as the user's identity.

### 16.3. Do not automatically conflate account linking with login

A product may use the device flow to **link an account** on a device, or to grant API access. The UI must make clear:

- Which **client** is the user signing into/authorizing?
- What will the device be able to access?
- Which account is granting permission?
- How long does access last?
- How can the user **revoke linked devices**?

If a TV app retains long-lived sessions, manage **device sessions/account linking records** on the backend rather than trusting a single past user-code entry forever.

## 17. Refresh tokens and maintaining sessions on the TV

Some TVs need sessions lasting weeks or months. If the AS issues a refresh token in the device authorization grant, it must be protected per **client type, grant, and threat model**.

### 17.1. Why not issue refresh tokens by default?

RTs can outlive ATs significantly. For TVs:

- Devices can be stolen, resold, or shared.
- Disk and app data may be accessible if the device is rooted/jailbroken.
- Vulnerable firmware/apps can leak tokens.
- Users may forget to log out before checking out of a hotel or selling the TV.

The AS must weigh whether to issue RTs, TTLs, inactivity/absolute lifetimes, and revocation support. **The `offline_access` scope does not force the AS to issue refresh tokens in every deployment.**

### 17.2. Rotation or sender-constraining

When public clients receive RTs, the OAuth Security BCP (RFC 9700) requires appropriate anti-replay mechanisms, such as:

- **Refresh token rotation**: each successful refresh issues a new RT and invalidates the old RT; reuse detection/family revocation per policy.
- **Sender-constrained RT**: binds the RT to a key/certificate the caller must prove per profile.

Especially on devices with multiple threads/services, enforce **single-flight refresh** so two legitimate requests never present RT0 simultaneously and trigger reuse detection.

### 17.3. Storing tokens on the device

Never store AT/RT in unprotected plaintext just because "only one person uses this TV". Consider:

- Secure storage/keystore/TPM where supported by the platform.
- App-isolated OS permissions.
- Separating credentials by device user profile.
- Encrypting data at rest with proper key management.
- Never leaking tokens via logs, analytics, screenshots, or error messages.
- Never storing the user's password/MFA secret on the TV to auto-login on their behalf.

**Local encryption does not defeat every compromise**: an attacker taking over the app or device can still invoke the app's use of tokens/keys. TTLs, revocation, least privilege, and software updates remain essential.

## 18. Shared devices, hotel TVs, and privacy

Device authorization is especially sensitive when the client device **is not owned long-term by the user**.

### 18.1. Hotel TV scenario

A user signs in to Video TV in a hotel room using their phone. At checkout, they forget to log out. The TV retains the access token or refresh token and the next guest can keep using the session.

**Mitigations:**

1. UI clearly states **"You are connecting your account to this TV"**.
2. AS/resource owner has a portal to manage **authorized devices** and revoke remotely.
3. TV provides an easy-to-find logout/"Remove account and data" action.
4. Guest/public sessions use short TTLs or require re-authentication per risk policy.
5. On logout, delete AT/RT from the device and request token/grant revocation at the AS if supported.
6. Avoid excessive local caching of watch history, billing, or sensitive profile data.
7. Device reset must wipe state/tokens or protect keys so prior data cannot be reused.

**Merely removing a profile icon from the screen does not mean credentials were deleted or revoked.** Test that old state can no longer call APIs.

### 18.2. Deletion and remote revocation from the phone

After completing the device flow, the user should be able to visit the AS/account security page and revoke the TV's session/device grant. Upon revocation:

- The AS disallows refreshing or using tokens if the RS uses introspection/denylists appropriately.
- Already-issued JWT ATs may **remain valid until `exp`** if the RS does not check extra state.
- The TV app should react to `401 invalid_token` by clearing the old session rather than looping to obtain new codes automatically and bypassing policy.

Design a target **access cut-off time** and measure propagation capability; never promise "clicking revoke instantly kills every JWT across the network" if the architecture does not guarantee it.

## 19. Specific phishing: attacker gives their own `user_code` to the victim

This is the top risk when **the user completes authentication on another device**.

### 19.1. Device-code phishing scenario

1. The attacker initiates a device authorization request on an **attacker-controlled device/app**, receiving `user_code=A1B2-C3D4` and a corresponding `device_code`.
2. The attacker messages the victim: "To verify your account, open the official AS page and enter code A1B2-C3D4."
3. The victim genuinely opens **the real AS page** and signs in to their account.
4. If the victim approves without realizing they never requested connecting that device, the AS marks **the attacker's** transaction authorized.
5. The attacker polls with their `device_code` and may receive access tokens for the grant.

**Notable point:** The AS page can be on the **real domain** with valid TLS. The vulnerability is **the user being tricked into authorizing a device transaction they did not initiate**.

### 19.2. Defenses

**At the AS/verification UI:**

- Emphasize: **only enter a code if you just started a request on a device you are using**.
- Show client name, requested permissions, account, and verifiable device details.
- Explicitly ask **whether the user recognizes this device/application**.
- Never auto-approve merely upon opening a QR URL or having an SSO session.
- Require intentional confirmation, optionally stepping up for sensitive permissions.
- Monitor abuse campaigns and rate-limit device authorization requests.
- Maintain alerting, revocation, and investigation workflows when discrepancies arise.

**On the TV:**

- Display codes only when the user actively initiates sign-in.
- Never treat codes received via external email/chat as an authentication prompt.
- Let the user compare the displayed code with what is entered or confirmed in the browser.
- Explain that if the user does not recognize the request, they must deny it.

**For the user:** If you receive a code from someone else to "verify your account" without **starting it yourself on your TV/CLI**, do not enter or approve that code.

### 19.3. Why doesn't MFA automatically stop this phishing?

MFA proves **the real user** signed in at the AS. Yet the attacker wants the real user to **approve a grant for the attacker's device**. If the UI lacks context and the user is deceived, successful MFA can still accompany **authorizing the wrong device**.

Therefore, **user intent/device binding** must be protected, not merely user authentication.

### 19.4. `verification_uri_complete` must not skip comparison/consent

Scanning a QR to pre-fill the user code speeds up UX, yet can cause the user to overlook which code is being processed. RFC 8628 notes **remote phishing** considerations; a safe implementation must avoid "scan QR = auto-issue token".

The UI should present the client/permissions and require the user to confirm they are authorizing **the exact session shown on their device**. In high-risk systems, add secure device/code cross-checking mechanisms.

## 20. User-code guessing and brute-force risks

`user_code` must be easy to type, so it is typically shorter than `device_code`. If the AS lacks rate limiting, attackers can probe active codes in bulk.

### 20.1. Server-side guessing defenses

- Generate codes randomly enough for active transaction counts and lifetimes.
- Use a legible alphabet avoiding `0/O` or `1/I` confusion if chosen by the profile.
- Expire codes after a reasonable period.
- Limit wrong attempts by IP/session/device/account and appropriate abuse signals.
- Block/throttle bulk code probing.
- Never publish active user codes or grant details before valid user authentication.
- Never use sequential codes like `00000001`, `00000002`...
- Ensure a user code is never assigned to two active transactions simultaneously under policy.

### 20.2. Do not require identical entropy for both code types

`device_code` must be unpredictable like a strong credential because it is used directly at the token endpoint. `user_code` balances entropy and usability, backed by rate limiting and expiry.

**Never let `user_code` alone exchange for tokens.** Lower user-code entropy is no excuse to turn it into a bearer grant.

## 21. Client binding and preventing token theft/replay

### 21.1. Device-code theft

If an attacker obtains a TV's **device_code** from logs or memory, they can attempt to poll the token endpoint. Risk severity depends on **client binding/client authentication**, approval state, and AS transaction management.

Controls:

- Never log raw device codes.
- Never transmit device codes to phones/QR codes.
- Bind to client ID and client authentication where applicable.
- Prevent device code reuse after token issuance.
- Short lifetimes, capped active transactions.
- If the client is public, never treat knowing `client_id` as proof the caller is the genuine device; evaluate the device-code exposure threat model.

**PKCE does not apply to the device-code grant in the same way as the Authorization Code Grant.** Never tack on a random `code_verifier` and assume it replaces RFC 8628 client binding when the AS does not support such a profile.

### 21.2. Access-token theft after issuance

Once the TV holds a bearer access token, an attacker obtaining a copy can attempt API calls unless sender-constrained. Keep three layers distinct:

1. **User approval**: user agreed to authorize the transaction.
2. **Token issuance**: AS issued tokens after validating `device_code` and policy.
3. **Token presentation**: RS validates token and caller proof if required by profile.

Refresh token rotation **does not itself stop access-token replay**. Narrow scopes, exact audience, short TTLs, and revocation/PoP limit impact if an AT leaks.

### 21.3. DPoP and mTLS when appropriate

- **DPoP (RFC 9449)** can bind tokens to a public key and require signed per-request proofs. AS/RS must enforce binding/proofs per profile.
- **mTLS-bound tokens (RFC 8705)** can help enterprise/device setups with proper certificate management.
- Not every TV has a trustworthy keystore, clock, or certificate lifecycle.
- If an attacker compromises the device itself and can invoke its keys, sender-constraining cannot prevent all abuse.

**Do not describe DPoP/mTLS as mandatory parts of RFC 8628**; they are optional hardening layers depending on client/AS/RS and architecture.

## 22. Scope, resource/audience, and current entitlements

A client requests scope:

```text
video:read
```

The AS may issue this exact scope or a narrower subset per policy. The token targets:

```text
aud = https://video-api.example.com
```

The Video API **must reject** a token meant for the Payments API, even when issuer and signature are valid.

### 22.1. Resource Indicators if supported by the AS

If the AS supports **RFC 8707**, the device authorization request or token steps can include resource indication per capability/profile. When allowed by the AS, it must bind the approved request/resource to token issuance.

Never assume `resource` is always supported on the device authorization endpoint just because OAuth Core has a token endpoint; verify **AS metadata and policy**.

### 22.2. Content entitlements can change

After the user approves `video:read` on their phone, their subscription may expire. A JWT access token with `video:read` does not guarantee continued access to **paid content** afterward.

The RS must:

- Check permission to view specific content.
- Consult subscription/tenant/resource policy as needed.
- Respect revocation/lifecycle.
- Never treat stale claims as "always fresh".
- Never escalate scopes just because the TV displays "Signed in".

## 23. Handling common UX situations

### 23.1. User opens URL but hasn't entered the code yet

The TV keeps displaying the code and waits. Polling returns `authorization_pending` until the user completes or the transaction expires.

### 23.2. User enters the wrong code

The AS displays an appropriate error and lets them retry within rate/security policy limits. **Do not** say a wrong code means the TV was logged out. The TV can keep waiting on the active device transaction.

### 23.3. User signs in on the phone with the wrong account

The AS should display the authorizing account before approval, letting them switch accounts or cancel. If the user approved accidentally, provide a way to **revoke the device grant/log out the TV** and restart with the right account.

### 23.4. User approves after the code expired

The AS must reject late approvals; never issue tokens for an expired device transaction. The phone browser displays "Code expired, please generate a new code on your device". The TV stops polling the old code.

### 23.5. TV loses connectivity while the user is confirming

The AS may have moved the transaction to authorized. When connectivity returns **before expiry**, the TV can resume polling per rules and receive tokens if the AS still permits. If past the deadline or the AS discarded state, restart with a new code.

**Never conclude the user did not approve just because the TV missed a response.**

### 23.6. TV powers off mid-flow

When the TV restarts, depending on design, it can resume an unexpired transaction from protected storage or cancel and start a fresh request. Never store plaintext `device_code` long-term; never re-display `user_code` after it has expired.

### 23.7. Two people try signing in to the same TV

The app needs a clear policy:

- Only **one active login transaction** at a time, or
- Multiple isolated profiles/user slots with separate bindings.

Avoid user A approving an old transaction just after the UI switched to user B's code; the TV must match token responses to the right transaction and profile without overwriting another user's session.

### 23.8. User clicks "Cancel" on the TV

The TV stops polling and clears local device code/UI. If the AS exposes a cancel/revoke device transaction mechanism, notify it so the AS invalidates immediately. Otherwise, the AS must let state expire; a late user approval must never cause a cancelled app to **automatically sign back in**.

## 24. Diagnostics and safe logging

A system involves multiple endpoints/hops:

```text
TV -> AS device_authorization endpoint
Phone -> AS verification URI / login / consent
TV -> AS token endpoint (polling)
TV -> Video API
```

When a user reports "I entered the code yet the TV didn't sign in", distinguish:

- Did the AS receive the device authorization request?
- Is `user_code` unexpired and mapped to the right transaction?
- Did the phone authenticate the right account and consent?
- Did the AS transition state to approved/denied?
- Did the TV poll with the right `device_code`/client?
- Did the TV respect `interval` and handle `slow_down`?
- Did the token endpoint issue an AT and mark the code consumed?
- Did the RS reject the AT due to `aud`/scope/token type/expiry?
- Did the TV fail to store the token/session or lose power?

### 24.1. Minimum audit event

```json
{
  "event": "device_authorization_approved",
  "client_id": "stream-tv",
  "device_transaction_ref": "tx-901",
  "result": "approved",
  "grant_scope": "video:read",
  "request_id": "req-sample-32",
  "occurred_at": "2026-11-23T03:00:00Z"
}
```

This is illustrative metadata. Never log raw `device_code`, `user_code` unless necessary and protected, Authorization headers, access/refresh tokens, user passwords, OTPs, session cookies, or verification URLs containing codes.

### 24.2. Measurable metrics

- Completion/denial/expiration rate of device requests.
- Time from start to user approval.
- Ratios of `authorization_pending`, `slow_down`, and token issuance success.
- Polling requests per transaction, 429/5xx/timeouts.
- Wrong user-code entry rate and brute-force alerts.
- Unusual approvals by client, risky regions/devices.
- Logout/revocation count for linked devices.
- RS access token rejections for audience/scope/expiry.
- Transactions recreated due to TV reloads/drops.

**Never place codes/tokens in metric labels**, because they have huge cardinality and are sensitive data.

## 25. Common anti-patterns

| Mistake | Why dangerous / non-compliant | Right approach |
| --- | --- | --- |
| Asking for IdP password on TV | Credential exposure/phishing, poor UX | Sign in at AS via another device's browser |
| Showing `device_code` on TV | Leaks secret used to poll/get tokens | Show only `user_code` and verification URI |
| TV polling with `user_code` | Confuses roles of the two codes | Poll with `device_code` |
| QR containing access token/refresh token | Leaks directly usable credentials | QR only holds appropriate verification URI |
| Opening QR URL auto-approves | Lacks user intent/consent | Explicit confirmation of client/permissions |
| User enters code sent by stranger | Phishing issuing tokens to attacker | Only enter codes just displayed on your own device |
| Treating `client_id` as a client secret | Public client IDs can be copied | Proper binding and authentication when needed |
| Not checking device code client binding | Another client can poll the transaction | Bind transaction to client |
| Sequential user codes, no rate limit | Brute force/enumeration | Random codes, TTL, throttling |
| Non-expiring device codes | Widens token theft window | Short TTL and AS expiry enforcement |
| Polling every 100 ms | Floods token endpoint | Honor `interval`, `slow_down` |
| On `slow_down`, sleeping extra only once | Subsequent polls remain too fast | Increase interval ≥ 5 seconds for remainder |
| Creating new codes on `authorization_pending` | Code user is typing stops matching | Keep current transaction |
| Ignoring `expired_token` | Unbounded polling | Stop, prompt to generate new code |
| Multiple concurrent poll requests | Code race/token issuance confusion | One sequential polling loop |
| Issuing multiple tokens from same device code | Token issuance replay | One-time code consumption |
| User denies yet TV auto-requests new code | Consent spam/phishing UX | Stop and require new user action |
| TV stores refresh token in plaintext | Credential theft on shared devices | Secure storage/rotation/revoke |
| API accepts device code as AT | Token-type confusion | RS accepts only profile-valid access tokens |
| RS checks signature without `aud` | Cross-resource token use | Audience validation |
| Phone sends token directly to TV | Opens risky token-transfer channel | TV fetches tokens from AS token endpoint |
| Codes leaked in telemetry/QR screenshots | Credential/transaction abuse | Minimize logs and limit code image retention |
| AS trusts client-sent device name | Attackers spoof device info | Verified registration/device metadata |
| Treating MFA as sufficient against device phishing | Real users can still approve attacker devices | Protect user intent and device recognition |
| Logout only removes profile icon | Credentials remain active | Clear token state and revoke per policy |
| Trusting phone SSO session always matches user | Account mix-up | Display authorizing account |
| Allowing scope escalation post-approval | Privilege escalation | Grant-specific scope/resource policy |

## 26. Security test matrix

Assume trusted AS `https://auth.example.com`, TV client `stream-tv` allowed Device Authorization Grant, scope `video:read`, and resource Video API.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | Valid device authorization POST | Returns `device_code`, `user_code`, `verification_uri`, `expires_in` |
| 2 | Missing `client_id` for unauthenticated public client | Rejected per RFC/policy |
| 3 | Unregistered Client ID | No transaction created |
| 4 | Client not permitted Device Grant | Rejected |
| 5 | Scope outside registration | No privileges granted beyond policy |
| 6 | Payments resource requested by Video-only TV | Rejected or narrowed per policy |
| 7 | Response omits `verification_uri_complete` | UI still works via manual code |
| 8 | Response omits `interval` | Client defaults to 5 seconds |
| 9 | Invalid `expires_in` response | Client rejects response safely |
| 10 | Verification URI outside trusted AS | Client does not display as trusted URL |
| 11 | Device code logged | Test fails, must redact |
| 12 | Low-entropy/sequential user code | Caught by security test |
| 13 | Repeated wrong user codes entered | AS rate-limits/throttles |
| 14 | Valid user code entered while not logged in | AS requires valid authentication |
| 15 | Phone browser already has SSO session | AS checks right user/consent, no blind auto-approve |
| 16 | QR pre-fills user code | User confirmation step remains |
| 17 | Stranger-sent code delivered to victim | UI warns/confirms user intent |
| 18 | User denies on phone | TV receives `access_denied` and stops |
| 19 | User approves while code is unexpired | TV receives tokens on next poll |
| 20 | User approves past deadline | AS issues no tokens |
| 21 | Poll before approval | `authorization_pending` |
| 22 | Poll faster than interval | `slow_down` per policy/AS |
| 23 | Consecutive `slow_down`s received | Interval rises ≥ 5 seconds each time |
| 24 | Token request uses `user_code` instead of device code | Rejected |
| 25 | Wrong/random device code | Rejected, no transaction data leaked |
| 26 | Client B polls Client A's device code | Rejected |
| 27 | Confidential client omits required authentication | Rejected |
| 28 | One device code polled successfully twice | Only one token issuance succeeds |
| 29 | Two AS nodes receive concurrent polls after approval | Atomic code consumption; no duplicate issuance |
| 30 | Expired device code | `expired_token`/profile error; no AT issued |
| 31 | TV UI cancelled followed by late approval | Never auto-logs back into cancelled transaction |
| 32 | TV loses network before approval | Polls/backs off properly, never spawns rapid codes |
| 33 | TV loses network after approval, before token response | Policy recovery behavior, no duplicate token issuance |
| 34 | Continuous network timeouts | Backoff grows, stops at deadline |
| 35 | User uses wrong account on phone | Displays account, allows switching/cancelling |
| 36 | Two users share one TV | Never overwrites wrong profile/transaction session |
| 37 | AT has right issuer yet wrong audience | RS rejects |
| 38 | AT has right audience yet lacks scope | RS rejects |
| 39 | Expired AT | RS rejects |
| 40 | ID token sent to Video API | RS rejects token-type confusion |
| 41 | `device_code` sent to Video API as Bearer | RS rejects |
| 42 | Opaque AT introspection `active=false` | RS rejects |
| 43 | JWT AT signed with untrusted issuer key | RS rejects |
| 44 | User loses content rights after approval | RS enforces current policy properly |
| 45 | DPoP-bound AT lacks proof | RS rejects |
| 46 | mTLS-bound AT uses different cert | RS rejects |
| 47 | RT re-presented after rotation | AS detects reuse/revokes per policy |
| 48 | Hotel TV logout | Clears credentials; revokes grant if supported |
| 49 | User revokes TV from account security | Cannot continue refreshing; RS honors revocation contract |
| 50 | Refresh token copied from stolen device | Rotation/sender-binding limits abuse |
| 51 | Fake email asking to enter code to "verify account" | User education and consent UI curb phishing |
| 52 | AS flooded with thousands of device requests | Rate limits, TTL, quotas |
| 53 | 1,000 clients polling simultaneously | AS handles load; clients honor interval/backoff |
| 54 | Token response body logged verbatim | Test fails |
| 55 | User code and verification URI sent to analytics | Privacy/log minimization review |
| 56 | TV restarts while transaction unexpired | Safe resume/cancel per design |
| 57 | Device flow proxied to downgrade HTTP URL | Never downgrades TLS, verifies issuer/origin |
| 58 | QR link leads to AS-lookalike hostname | Not treated as trusted origin |
| 59 | User approves scope different from initial scope | Never grants beyond grant/policy |
| 60 | Device grant finishes yet account linking UI shows wrong user | Test catches session confusion |

### 26.1. Two-device integration testing

An integration test must exercise both **the TV client and the verification browser**:

```text
TV: beginDeviceAuthorization()
  -> AS: creates PENDING transaction
  -> TV: displays user_code + verification_uri

Phone browser:
  -> opens verification_uri
  -> enters user_code
  -> login/MFA (if needed)
  -> reviews client name + scopes + account
  -> approves/denies

TV:
  -> polls at proper interval
  -> handles pending/slow_down
  -> receives AT or error
  -> API request
  -> RS verifies token + permissions
```

**Testing only "AS returns device_code" is not enough.** A bug in user-code mapping, approval sessions, token polling, audience, or device logout can render the system insecure.

## 27. Two analysis case studies

### 27.1. Case study A: signing in to a home TV app

**Context:** User opens the Video TV app and selects connect. TV displays `WDJB-MJHT`. The user uses a phone with an AS session, enters the exact code, and chooses "Allow viewing library".

**Expectations:**

1. AS binds the authenticated user to that TV's exact device transaction.
2. AS issues only scope `video:read` and an access token intended for the Video API.
3. TV polls at proper interval, never sending user code to the token endpoint.
4. Video API validates `aud` and subscription content entitlements.
5. TV stores tokens per secure storage policy, with a logout button and remote revocation page.
6. If the user fails to approve in time, TV discards the old code and creates a new code upon user request.

**Security checks:** Phone browser shows exact account and client, TV keeps `device_code` secret, and one user cannot use another tenant's/account's token.

### 27.2. Case study B: attacker sends `user_code` over chat

**Context:** Attacker opens a device flow on their own device, messaging the victim: "Your account is about to be locked, go to the official auth page and enter code A1B2-C3D4."

**Risk:** The victim genuinely visits the AS, completes login/MFA, and **approves for the attacker's device**. This is device-code phishing without necessarily needing a fake website.

**Mitigations:**

- AS clearly asks "Are you trying to sign in on a TV/another device?".
- Approve only when the user confirms intentionality and recognizes the exact client/device.
- Restrict sensitive scopes/permissions and keep codes short-lived.
- Rate-limit attempts/monitor abusive clients.
- Users can revoke device grants from their account.
- Reject the assumption that "successful MFA login means any request is legitimate".

**Lesson:** **Which transaction** a security token is issued for matters just as much as **who** the user is.

## 28. Design review checklist

1. **Client suitability:** Is the device truly input/browser-constrained so RFC 8628 fits?
2. **AS discovery:** Do `device_authorization_endpoint`, `token_endpoint`, and issuer come from trusted configuration?
3. **Client registration:** Is the client allowed device grant, with policy-compliant scopes/resources/TTLs?
4. **Device request:** Form-encoded POST, `client_id`/client authentication matching client type?
5. **Code roles:** `device_code` only for token endpoint, `user_code` only for user verification?
6. **Origin:** `verification_uri` over HTTPS and within the allowed AS origin?
7. **QR:** QR contains only appropriate `verification_uri_complete`; never device tokens or access tokens?
8. **User authentication:** User authenticates at the AS in another browser, never typing passwords into the TV?
9. **User intent:** Consent UI requires user confirmation of the right device/client, no auto-approve via SSO or QR?
10. **Account:** AS shows the right account before authorizing, avoiding account misbinding?
11. **Short codes:** User code has sufficient entropy, no collisions, and rate limiting/brute-force protection?
12. **Expiry:** AS enforces device transaction lifetime and rejects late approvals?
13. **Polling:** One loop/in-flight request only; default 5s interval when AS omits it?
14. **Slowdown:** `slow_down` increases interval by at least 5 seconds for all subsequent polls?
15. **Errors:** Pending continues; denied/expired stop; network timeouts back off without infinite polling?
16. **Atomicity:** Token endpoint consumes device code once even across multiple AS nodes?
17. **Binding:** Device code bound to exact client, scope/resource, and user approval?
18. **OAuth/OIDC:** Access token and ID token never mixed; OIDC validation if login identity is used?
19. **RS:** API checks issuer, audience, expiry, scope, data rights, and token type?
20. **Storage:** TV uses secure storage where available, never logs raw tokens/codes?
21. **Refresh:** RT issued only per policy, rotation/sender-constraining where applicable, logout/revocation?
22. **Shared device:** Guest mode, account removal, remote revoke, and data wipe on ownership transfer?
23. **Threats:** Tested device-code theft, user-code phishing, token replay, brute force, DNS/origin, and compromised TV?
24. **Monitoring:** Audits/metrics without exposing codes/tokens/PII?
25. **Tests:** Executed polling matrix, two-device integration, code expiry, `slow_down`, concurrent polls, denials, and revoked sessions?

## 29. Summary

**User completes authentication on another device** is the core trait of the **OAuth 2.0 Device Authorization Grant (RFC 8628)**. A TV/CLI/console never needs the user's password. It starts a device transaction and gets a **secret `device_code` for polling**, while the user sees **`user_code` and `verification_uri`**, opens the AS page on a phone or computer, signs in, and confirms permissions. Once the AS binds the approval outcome to the right transaction, **the original device** retrieves the access token from the token endpoint and uses it at the resource server.

A proper implementation protects **both sides**: confirmation UX in the other browser and machine polling protocol. `authorization_pending` is a normal waiting state; `slow_down` forces interval increases; `access_denied`/`expired_token` force stopping. The AS needs random codes, TTLs, rate limits, client/transaction binding, and atomic one-time issuance.

The standout risk is **device-code phishing**: users can be tricked into signing in on the real AS page while approving an attacker-initiated device transaction. Thus protecting **user intent, device recognition, and consent** matters just as much as MFA. Finally, issued access tokens must still satisfy **issuer, audience, scope, lifetime, and current entitlements**; shared TVs need secure storage, logout, and remote revocation, never confusing device code, ID token, or refresh token with an access token.

## Reference standards for further study

- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** device authorization endpoint, user code, device code, user verification, polling, and remote phishing security.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, access/refresh tokens, client registration, and OAuth error handling.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth grants, token replay, refresh tokens, and client security.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer, token endpoint, and discovery; device endpoint advertised when extension is supported.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** specifying resource/audience when supported by the AS.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting access tokens at APIs and bearer replay risks.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp` claims.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token type, claims, and validation at RS.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying status of opaque tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens/grants on logout or suspected compromise.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens via proof of possession.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound tokens per profile.
- **OpenID Connect Core:** ID token, `openid` scope, validating issuer/audience, and OIDC authentication conditions.
- **OWASP OAuth2 Cheat Sheet / Authentication Cheat Sheet:** guidance on anti-phishing, session management, and token protection.
