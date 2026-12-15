# Device Authorization Grant

Imagine a movie streaming app running on a smart TV. The user wants to access their watchlist, but typing passwords, completing MFA, or navigating complex forms with a TV remote is cumbersome. The app can display a **short code** and a **verification URL**; the user opens that address on a trusted phone or computer to sign in and approve. The TV polls the authorization server at an allowed interval and receives an access token **only after** the request is approved.

That is the **OAuth 2.0 Device Authorization Grant** (RFC 8628), commonly called the *device flow*. It suits **input-constrained devices** or **browserless clients** incapable of full interactive authentication. It avoids forcing users to type passwords directly into those devices. However, **the code on the TV is not an access token**; an attacker who tricks a user into entering an attacker-generated code can still cause the user to **authorize the attacker's session** if the user isn't vigilant and the verification UI lacks controls.

This lesson belongs to the **OAuth2 flows** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on OAuth 2.0 token issuance and usage, the trust model among client, authorization server, and resource server; JWT/opaque access tokens, refresh tokens, claims/scope/audience, storage, revocation, leak prevention, and anti-replay. The Device Authorization Grant is a **way to obtain tokens**, and does not replace Resource Server verification of tokens and resource permissions.

After this lesson, you will be able to:

- Explain the purpose of the Device Authorization Grant and distinguish it from Authorization Code + PKCE and Client Credentials.
- Trace the interaction sequence among the device, secondary browser, authorization server, and API.
- Clearly distinguish `device_code`, `user_code`, `verification_uri`, and `verification_uri_complete`.
- Send requests to the **device authorization endpoint**, **poll the token endpoint** at the proper cadence, and handle `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- Recognize the security boundaries of public clients and protect user codes, device codes, and bearer tokens from guessing, phishing, and replay.
- Choose access/refresh token storage strategies for TVs, CLIs, and shared devices; enforce scope and audience authorization.
- Design test cases for expiration, denial, concurrent requests, wrong-device approval, overly fast polling, and network failures.

## 1. What problem does the Device Authorization Grant solve?

In a standard Authorization Code flow, the client sends the user to a browser to sign in and receives an authorization code via a redirect URI. On **smart TVs, gaming consoles, printers, small-screen IoT devices, or headless terminals without a browser**, navigating, filling out forms, and receiving redirects can be difficult or impossible.

RFC 8628 separates **two channels**:

1. **The device needing authorization (device client):** displays a code and URL while polling the token endpoint to check status.
2. **A browser-capable device (secondary device):** the user independently visits the **authorization server**, authenticates per policy, and decides whether to approve the first device's request.

The authorization server links both channels via a **time-bounded pending approval transaction**. The device client **must never receive a token merely because a code was displayed**; tokens are issued only after the relevant request has been approved by the user/AS and the client completes the token request.

### 1.1. Appropriate use cases

| Context | Why device flow helps | What to watch out for |
| --- | --- | --- |
| **Smart TV/console** | Avoids typing long passwords with a remote | Shared screens, persistent sessions, photographed codes |
| **CLI on a remote machine** | Terminal lacks a usable browser; user verifies on phone/laptop | Code leaks in terminal recordings/logs, shared hosts |
| **Printer with a small screen** | Entering a user code is easier than a full login screen | Who binds accounts to the printer; resetting on ownership transfer |
| **User-interactive IoT device** | Separates authentication from the device | Needs clear display channel and explicit user intent confirmation |
| **Kiosk with rotating users** | Can open a session for the current user | Auto-logout, session revocation, never retaining refresh tokens across users |

**Never use the device flow merely to avoid implementing redirect/PKCE** when the client has an adequate browser and Authorization Code + PKCE fits better. Nor is it an **automated headless login mechanism** for userless server jobs: service-to-service workloads should normally use Client Credentials or workload identity per contract.

## 2. OAuth 2.0 roles in the device flow

| Role | Illustrative entity | Responsibility |
| --- | --- | --- |
| **Resource owner** | User owning the movie account | Authenticates and grants/denies permissions per AS rules |
| **OAuth client** | App running on the smart TV | Initiates device authorization, displays code, polls token endpoint, stores tokens |
| **Authorization server (AS)** | `https://login.example.com` | Issues codes, manages pending transactions, authenticates user, decides token issuance |
| **Resource server (RS)** | `https://api.example.com/library` | Receives access token, verifies issuer/audience/scope and library permissions |
| **Secondary browser** | User's phone or laptop | Tool used by the user to reach the AS; **not the OAuth client receiving tokens on behalf of the TV** |

**Important distinction:** the phone used to enter the code does not necessarily receive the TV app's OAuth access token. Once the user approves in the browser, **the TV retrieves the token from the token endpoint**, not via a redirect from the phone browser to the TV.

### 2.1. Is the client public or confidential?

Most apps distributed inside TV firmware or CLI binaries that users can extract are **public clients**. `client_id` is an identifier, **not a secret**, and **does not authenticate the client by itself**. Never embed a shared `client_secret` inside a binary and call it confidential.

A specialized device/backend might hold properly protected credentials and perform AS-supported client authentication. If it is **truly a confidential client**, token endpoint requests must authenticate the client using its registered method. **The Device Authorization Grant does not exempt client authentication when required by OAuth policy**, nor does it automatically turn a public client into a confidential one.

## 3. Overall flow: two devices, one AS-managed transaction

```mermaid
sequenceDiagram
    participant U as User
    participant TV as TV / OAuth client
    participant AS as Authorization server
    participant PHONE as Phone browser
    participant API as Resource server
    TV->>AS: POST device_authorization (client_id, scope)
    AS-->>TV: device_code + user_code + verification_uri + expires_in + interval
    TV-->>U: Display URI and user_code
    TV->>AS: POST /token (device_code, grant_type)
    AS-->>TV: authorization_pending
    U->>PHONE: Open verification_uri on trusted AS
    PHONE->>AS: Enter user_code / authenticate
    AS-->>PHONE: Display requesting app, permissions, pending device
    U->>PHONE: Approve or deny
    PHONE->>AS: Submit decision to AS
    Note over TV,AS: TV continues polling at proper interval
    TV->>AS: POST /token (device_code, grant_type)
    AS-->>TV: Access token if approved (+ refresh token if issued)
    TV->>API: Authorization: Bearer access_token
    API->>API: Verify token + audience + scope + object policy
    API-->>TV: Permitted data
```

The diagram illustrates a successful session. When the user **denies** or the **code expires**, the token endpoint **never issues an access token**; the client must stop polling and handle the terminal state properly.

### 3.1. No "secret handoff" between the phone and TV

The phone helps the user interact with the AS verification page. It **does not send the access token via Bluetooth/QR/messaging to the TV** in the RFC 8628 protocol. The link between both sides is managed by the AS:

- **`user_code`:** short code that the user **sees and enters**.
- **`device_code`:** long, unpredictable credential that the TV **presents to the token endpoint**.
- **Authorization transaction:** server-side state record managed by the AS, bound to the exact client, codes, timestamps, and decision.

If an application builds a custom API where "the phone sends the access token to the TV via a 6-digit code," that is **no longer standard RFC 8628** and easily introduces credential-transfer flaws to unauthorized devices.

## 4. Prerequisites and discovery

Before starting, both the OAuth client and AS must support the **grant type** and **device authorization endpoint**.

- The client is **registered with the AS** (having at least a `client_id`).
- The AS publishes or provides a **device authorization endpoint** trusted by the client; if OAuth Authorization Server Metadata (RFC 8414) is supported, metadata may contain `device_authorization_endpoint` and `grant_types_supported`.
- The client knows the **token endpoint**, client authentication mechanism if any, allowed scopes, target audience/resource, and refresh token issuance policy.
- The device has a way to display `verification_uri` and `user_code` to the user (screen, terminal, or equivalent interface).
- HTTPS with certificate verification is enforced for connections to the AS.

Example **simplified metadata** — URLs and values are illustrative, not a live endpoint:

```json
{
  "issuer": "https://login.example.com",
  "device_authorization_endpoint": "https://login.example.com/oauth2/device_authorization",
  "token_endpoint": "https://login.example.com/oauth2/token",
  "grant_types_supported": [
    "authorization_code",
    "urn:ietf:params:oauth:grant-type:device_code"
  ]
}
```

**Never guess** URLs from a hostname or accept arbitrary endpoints supplied by users or tokens. The client must configure trusted issuer/metadata and manage configuration updates safely. Not all ASes support device flow; if unsupported, report clearly and choose another appropriate flow rather than mimicking it with an unguarded custom API.

## 5. Step 1: requesting `device_code` and `user_code`

The client sends an HTTP `POST` to the **device authorization endpoint** with content type `application/x-www-form-urlencoded`. For a public client, `client_id` is required; `scope` is optional per RFC 8628 and the AS contract.

```http
POST /oauth2/device_authorization HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=tv-player-client&scope=library.read%20playback.start
```

The AS validates the client/grant, requested scopes, policies, and session conditions, then issues temporary codes. If the AS supports **Resource Indicators (RFC 8707)**, the client may have a mechanism to specify the target resource per AS contract, such as `resource=https%3A%2F%2Fapi.example.com%2Flibrary`. **Do not assume `resource` is mandatory in RFC 8628**, and never let the client unilaterally choose `aud` in the token.

### 5.1. Client authentication at the device authorization endpoint

In the public client example, `client_id` identifies the app but **is not secret**. If the AS requires a confidential client to authenticate, it must use its registered mechanism such as private-key JWT or mTLS. The server must never treat knowledge of a client ID as proof that the caller owns a confidential client.

**Never send the user's username/password from the TV** to the device authorization endpoint. The user signs in via the **AS verification page** on a secondary browser without sharing their password with an input-constrained device.

## 6. Step 2: response from the device authorization endpoint

Example RFC 8628 response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "device_code": "dvc_Qr7tP2v6X8z4mN0-example-secret",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://login.example.com/activate",
  "verification_uri_complete": "https://login.example.com/activate?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

These values are for syntax illustration only. Never copy "example codes" into real applications. Codes must be generated by the AS using secure randomness and policy.

| Field | Required in RFC 8628? | Meaning | Who uses it? |
| --- | --- | --- | --- |
| `device_code` | **Yes** | Long, unpredictable code representing the pending transaction and sent to the token endpoint | **Client/device**, kept confidential |
| `user_code` | **Yes** | Easy-to-enter code linking the user to the pending transaction | **User**, entered at the AS |
| `verification_uri` | **Yes** | Address the user opens in a browser to verify and approve | **User/secondary browser** |
| `verification_uri_complete` | **No** | URI pre-populated with `user_code` for convenience, usable via QR/link | **Secondary browser**; domain and session confirmation still required |
| `expires_in` | **Yes** | Seconds during which `device_code` and `user_code` remain valid for the transaction | Client computes timeout; AS enforces expiry |
| `interval` | **No** | Minimum seconds between token endpoint polls | Client; **defaults to 5 seconds** if omitted |

### 6.1. `device_code` is not `user_code`

**`device_code`** is designed with high entropy and is never displayed for manual user entry. It is a credential allowing the **initiating client** to check status and obtain tokens after approval. If an attacker obtains `device_code` and satisfies token endpoint requirements, they can try redeeming the transaction; thus it must be protected as a temporary secret.

**`user_code`** is designed to be short, clear, readable, and easy to type. It is **not** an access token or refresh token. Because its keyspace is smaller than a long random secret, the AS must enforce **rate limiting, short lifetimes, and anti-guessing controls** on user code verification.

Never store codes inside user application URLs except `verification_uri_complete` **issued by the AS**; never send codes as credentials to unfamiliar domains.

### 6.2. `expires_in` is not `expires_at`

`expires_in=600` means lifetime **in seconds from the response**, not a Unix timestamp. The client should compute a **monotonic clock deadline** from receipt time minus a margin for latency; the AS remains the **authoritative source** deciding whether codes are still valid.

Upon expiration, the client must **stop polling** and start a **new device authorization request** only if the user chooses to retry. Never extend `expires_in` in the UI or keep showing an old user code for continued entry.

## 7. Step 3: displaying the code and guiding the user

Example TV screen:

```text
Connect your account to this TV

1. Using a trusted phone or computer, open:
   https://login.example.com/activate

2. Enter the code:
   WDJB-MJHT

3. Confirm that you want to connect
   this TV app to your account.

The code will expire; never share this code
if asked by someone you do not know.
```

**The device displays only the code returned by the authorization server for its own session.** It never invents a "similar-looking" code hoping the AS will accept it. When the user opens the genuine AS domain:

1. The AS prompts for sign-in if no valid session exists and enforces MFA/re-authentication per policy.
2. The user enters `user_code` or uses `verification_uri_complete`.
3. The AS looks up the matching **valid pending transaction** and displays the **application name, requested permissions, and device/session details if available**.
4. The user **confirms the exact device they intend to connect** and selects approve or deny.
5. The AS records the decision on the transaction; the TV learns the outcome only when polling.

### 7.1. Does a QR code skip confirmation?

**No.** `verification_uri_complete` and QR codes can pre-fill `user_code` for convenience. **Scanning a QR code must never be treated as consent.** The AS must still authenticate the user, display full relevant details, and obtain an explicit approval decision.

The device should **still display `user_code`** so the user can visually compare it on the AS page. Physical QR codes can be covered with malicious stickers leading to **phishing sites**. Users must verify the provider's real domain rather than blindly trusting a QR code or message.

### 7.2. Never trick users into approving "someone else's code"

A stranger can initiate a device authorization request using a public client account, send **their `user_code`** to a victim, and ask them to "enter the code to claim a prize / verify your account." If the victim signs in and approves, **tokens are issued to the client holding the attacker's `device_code`**, not the victim's device.

Therefore, the AS must clearly show **which application, which device, and which permissions** are being connected; the UI should warn users to **approve only if they personally just initiated the request on their own device**. Never use careless wording like "enter a code from any support agent."

## 8. Step 4: client polls the token endpoint

While the user acts on their phone, **the TV sends periodic token requests** to the AS rather than waiting for a redirect:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=dvc_Qr7tP2v6X8z4mN0-example-secret&client_id=tv-player-client
```

Key parameters:

| Parameter | Role |
| --- | --- |
| `grant_type=urn:ietf:params:oauth:grant-type:device_code` | **Standard grant type value**, required when redeeming a device code |
| `device_code` | **Secret code** from the device authorization response, binding the transaction |
| `client_id` | **Required if the client does not authenticate to the AS**; matched against the initiated transaction |
| Client authentication | If the client type requires authentication, AS verifies via registered method |

`grant_type` must decode to the **exact URN value** once form-decoded. URL-encoding in the request is simply HTTP form representation, not a different value.

**Never send `user_code` in the token request.** The user enters `user_code` **on the AS page**, whereas the client sends `device_code` to the token endpoint. Never let `user_code` serve as a secret substitute for `device_code`.

### 8.1. Response when the user has not yet approved

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_pending"
}
```

This is **not an error to display as "login failed."** It means the AS has not yet received a final decision. The client keeps the instructions visible, **waits at least `interval`**, and polls again as long as the deadline has not passed.

### 8.2. Response when polling too fast

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "slow_down"
}
```

Upon receiving `slow_down`, the client **must increase the polling interval by at least 5 seconds** over the current interval for the next poll **and all subsequent polls** in that transaction. For instance, if the interval was 5 seconds, increase it to at least 10 seconds; if `slow_down` arrives again, increase by at least another 5 seconds.

Never respond with a tight HTTP loop or immediate retry. The server may enforce additional rate limits, and the client must apply backoff on timeouts/network errors.

## 9. Polling status and outcome table

RFC 8628 defines error codes specific to the device flow. The client must inspect **`error` from the token endpoint** rather than treating every HTTP 400 as identical.

| `error` | Meaning | Client handling |
| --- | --- | --- |
| `authorization_pending` | User has not completed the decision yet | **Continue polling** after `interval` |
| `slow_down` | AS demands reduced polling frequency | **Increase interval by at least 5 seconds**, then continue |
| `access_denied` | User or AS denied authorization | **Stop polling**, show authorization denied |
| `expired_token` | Device code has expired | **Stop polling**, discard transaction, allow starting anew |
| Other OAuth errors like `invalid_client`, `invalid_grant`, `invalid_request` | Wrong client, wrong credentials, invalid token/grant, or malformed request | **No infinite loop**; handle per AS contract, stop when unrecoverable |
| Successful token response | AS approved and accepted the device code | **Stop polling**, store tokens securely, call API with right scope/audience |

### 9.1. Client-side state machine

```mermaid
stateDiagram-v2
    [*] --> Requesting: POST device_authorization
    Requesting --> Waiting: Receive device_code + user_code
    Requesting --> Failed: Request rejected
    Waiting --> Polling: Interval elapsed and before deadline
    Polling --> Waiting: authorization_pending
    Polling --> Waiting: slow_down + increase interval
    Polling --> Authorized: Successful token response
    Polling --> Denied: access_denied
    Polling --> Expired: expired_token
    Polling --> Failed: invalid_client / other fatal error
    Waiting --> Expired: expires_in elapsed
    Waiting --> Cancelled: User cancelled on device
    Authorized --> [*]
    Denied --> [*]
    Expired --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Once succeeded or terminated with an error, the client must **stop all polling goroutines/threads/jobs for the old transaction**. Never spawn multiple concurrent polling loops for the same device code, especially after UI reloads.

### 9.2. Error codes that must not be misinterpreted

- `authorization_pending` does not mean "token expired"; the client may continue within the deadline.
- `slow_down` does not allow keeping the old interval; the client must increase the wait cadence.
- `access_denied` is not a signal for the client to automatically request different scopes and keep polling the same code; retrying requires a brand-new transaction per policy.
- `expired_token` applies to the device authorization transaction; it cannot be fixed by extending a client-side timer.
- `invalid_client` may indicate misconfigured client authentication; never silently drop client authentication to "retry."

## 10. Standard polling algorithm: interval, timeout, and retries

Per RFC 8628, if the response omits `interval`, the client defaults to **5 seconds** as the initial interval. The client **must wait at least `interval` between token requests**, adjusting for `slow_down` or network errors.

Pseudocode:

```text
function runDeviceGrant(deviceAuthorizationResponse):
    deviceCode = deviceAuthorizationResponse.device_code
    interval = deviceAuthorizationResponse.interval ?? 5 seconds
    deadline = monotonicNow() + deviceAuthorizationResponse.expires_in

    while monotonicNow() < deadline:
        waitAtLeast(interval)
        if userCancelled():
            return CANCELLED
        if monotonicNow() >= deadline:
            return EXPIRED

        response = callTokenEndpoint(
            grant_type = "urn:ietf:params:oauth:grant-type:device_code",
            device_code = deviceCode,
            client_id = registeredClientId,
            clientAuthentication = ifRequiredByClientType
        )

        if response.isSuccessWithAccessToken():
            secureStore.saveTokens(response)
            return AUTHORIZED

        if response.error == "authorization_pending":
            continue
        if response.error == "slow_down":
            interval = interval + atLeast(5 seconds)
            continue
        if response.error == "access_denied":
            return DENIED
        if response.error == "expired_token":
            return EXPIRED

        if response.isTemporaryTransportFailure():
            interval = increaseWithBoundedBackoff(interval)
            continueOnlyWhileBeforeDeadline()

        return TERMINAL_ERROR

    return EXPIRED
```

This is **pseudocode**; production systems require HTTP timeouts, cancellation, application lifecycle handling, token response protection, and concurrency control. Never implement an unbounded `while(true)` loop, and never omit `interval` to "log in faster."

### 10.1. Network timeout issues

If the client sends a token request and the connection drops:

- The client **does not know** whether the AS completed a redemption.
- Do not retry immediately without bounds; RFC 8628 recommends **reducing frequency** on connection timeouts, such as via exponential backoff.
- If authorization succeeded and the token response was lost, the device code may **already be consumed** per AS policy. The client must handle failure/restart cleanly rather than assuming the code stays reusable forever.
- Polling must halt once the deadline expires, even if network errors persist.

### 10.2. When the user enters the code slowly

The UI can display an estimated remaining time, but **the AS decides** whether the code is still valid. Once expired, the client removes the old code from the UI and lets the user actively initiate a fresh attempt. Never turn a timeout into "user denied" if the AS never recorded a denial.

## 11. Step 5: token endpoint returns the access token

Once the user approves the right transaction, the AS can return an **OAuth access token**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-for-library-api>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "library.read playback.start",
  "refresh_token": "<optional-refresh-token>"
}
```

**A refresh token is optional**; the AS may decline to issue one for this client, device, or grant. `expires_in` in the token response normally describes the **access token lifetime**, distinct from `expires_in` in the device authorization response which describes the **device/user code lifetime**.

The client must:

1. Check HTTP status and token response schema per the chosen OAuth library/AS.
2. Check `token_type` and send the access token to APIs using the appropriate scheme.
3. Respect the **actually granted scope**: never assume the AS approved every requested scope.
4. Store access/refresh tokens in storage appropriate to the threat model; never log or render them in the UI.
5. Never send the access token to hosts outside the audience/AS-approved resource.
6. Stop polling for the device code and discard temporary transaction data upon completion.

**Never fetch the access token from the phone's verification page.** Tokens are returned to the device client from the **token endpoint** over a protected connection after the AS validates the transaction.

### 11.1. Distinguishing `device_code` from access tokens

| Artifact | Who issues it? | Where is it used? | May it be presented as Bearer to an API? |
| --- | --- | --- | --- |
| `user_code` | AS | Code entry form at `verification_uri` | **No** |
| `device_code` | AS | Token endpoint with device_code grant type | **No** |
| Access token | AS | Resource server with matching audience | **Yes**, if profile is Bearer and unexpired |
| Refresh token (if issued) | AS | Token endpoint, refresh grant | **No** |
| ID token (if OIDC issued) | OP/AS | OIDC client verifying login | **No**, never replaces an access token |

## 12. The resource server must still verify the token

The device flow only changes **how the access token is obtained**, not the API's verification obligations. Example client call:

```http
GET /v1/library/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token-for-library-api>
```

The Library API must verify:

- **Correct token type** (access token), rejecting `device_code`, `user_code`, ID tokens, refresh tokens, or authorization codes.
- **Trusted source:** JWT/JWS signature using configured keys/algorithms/issuer, or opaque token via trusted introspection/lookup.
- **Audience:** token is meant for the Library API; for RFC 9068 JWT access tokens, verify `aud` matches the API's resource identifier.
- **Validity/status:** `exp`, `nbf`, `active` on introspection, and revocation policy.
- **Scope:** `library.read` is sufficient for the endpoint; `playback.start` does not grant administrative access to every library.
- **Object-level authorization:** the user owns or is permitted to access that library/profile, blocking cross-account access via path manipulation.

**Illustrative** JWT payload:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/library",
  "client_id": "tv-player-client",
  "scope": "library.read playback.start",
  "iat": 1795000000,
  "exp": 1795000900
}
```

This payload is **not a verified JWT** and is not a mandatory format for all device flow tokens. JWTs must have signatures/claims verified; opaque tokens might not expose `aud` directly in the string. Obtaining a token via a TV never excuses the Library API from enforcing issuer/audience/scope/object policies.

## 13. The authorization server must manage transaction state securely

A proper device grant implementation needs a **time-bounded transaction record**:

```text
DeviceAuthorization {
    id: internal-transaction-id,
    client_id: "tv-player-client",
    device_code_digest: "<secure-digest>",
    user_code_lookup: "<protected-lookup-key>",
    requested_scopes: ["library.read"],
    requested_resources: ["https://api.example.com/library"],
    created_at: ...,
    expires_at: ...,
    poll_interval_seconds: 5,
    approval_status: PENDING | APPROVED | DENIED | EXPIRED,
    authorized_subject: null | trusted-user-id,
    consumed_at: null | timestamp
}
```

This is a conceptual model, not a mandatory RFC 8628 schema. The AS must:

1. **Generate an unpredictable `device_code`** using a CSPRNG, store it securely, and compare without leaking state/secrets.
2. **Generate a `user_code` that is easy to enter yet sufficiently unpredictable within its lifetime**, rate-limiting attempts and input velocity.
3. Bind the transaction to the **registered client ID**, requested scopes/resources, and timeout.
4. Transition to `APPROVED` only after authenticating the right user and recording an intentional policy-compliant decision.
5. Verify the `device_code` at the token endpoint: unexpired, unconsumed, matching client, and still-valid permissions.
6. **Issue tokens and consume `device_code` atomically**, preventing two concurrent token requests from both receiving unauthorized tokens.
7. Maintain cleanup strategies for state/secrets and audit metadata without writing raw tokens into logs.

### 13.1. AS-side state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Valid device authorization request
    PENDING --> APPROVED: User authenticated and approved
    PENDING --> DENIED: User denied / policy denied
    PENDING --> EXPIRED: Deadline reached
    APPROVED --> CONSUMED: Token endpoint verified and issued tokens
    APPROVED --> EXPIRED: Not redeemed before expiry
    DENIED --> [*]
    EXPIRED --> [*]
    CONSUMED --> [*]
```

If the user approved but **`device_code` expired before the next poll**, the AS must follow transaction validity rules and never issue tokens for an expired code simply because approval had been clicked earlier.

### 13.2. Code collisions and client binding

The AS must ensure `user_code` resolves uniquely to the right pending transaction within its scope/namespace. If two transactions share a `user_code` and lookup cannot disambiguate them, a user could approve the wrong device. The token endpoint cannot merely check that `device_code` exists; it must verify **which client was issued `device_code`** and enforce client authentication when required.

## 14. Threat model: user code guessing, phishing, and token theft

The device flow carries unique attacks because **the code and the authentication decision happen on two separate devices**.

### 14.1. Short user codes can be guessed

Short user codes improve UX but reduce entropy compared to `device_code`. If the verification page allows unlimited guesses, an attacker can guess **an active pending transaction** and approve or tamper with it.

AS defenses:

- Generate codes using a secure random source; never use sequential numbers or `Math.random()`.
- Rate-limit attempts per user code, session, client, and IP by design—avoiding reliance on IP alone due to NAT.
- Use **short lifetimes** and invalidate codes upon expiry, consumption, or denial.
- Avoid disclosing details that allow enumerating transactions/principals; consider returning uniform error messages.
- Monitor invalid entry rates, guessing patterns, and related anomalies.

**Rate limiting is an essential part of `user_code` security** and cannot be replaced simply by making the code "look long enough."

### 14.2. `device_code` must be unpredictable and kept secret

`device_code` **must never** be derived predictably from `user_code`, nor appear in user-facing QR codes/links. If an attacker obtains `device_code` and can impersonate the client per token endpoint policy, they can attempt to redeem the transaction once the victim approves.

The client must avoid writing `device_code` into debug consoles, URLs/queries, telemetry, crash reports, or HTTP client logs. The AS must bind the code to the client and transaction state, limit redemption attempts, and enforce single-use consumption per policy.

### 14.3. Device-code phishing

Scenario:

1. The attacker initiates a device flow using an OAuth client they control or impersonate.
2. The attacker receives `user_code` and instructs a victim to visit the legitimate AS verification page and enter that code.
3. Believing they are completing a "security verification" or "tech support login," the victim approves the request.
4. Tokens are issued to **the client holding the attacker's `device_code`**, granting the attacker the approved permissions.

This is a **social-engineering authorization attack** that works without a fake verification website. Therefore, **merely verifying the genuine AS domain is insufficient**. The verification UI must display the client name, scope of permissions, device/time context where available, and a clear warning: **approve only if you just initiated this request on a device in your possession**.

The AS should defend against client impersonation, misleading app names, overly broad consent requests, and anomalous approvals; users must have a clear way to **deny** and to review/revoke linked devices and sessions.

### 14.4. QR-code substitution and domain spoofing

A QR sticker placed over a public TV can lead to a phishing site even if its UI mimics the AS. Clients should display an **easily inspectable verification URL** alongside `user_code`, not just a QR code. Users must avoid entering passwords/OTPs at URLs received in unsolicited messages. AS/clients must enforce HTTPS and never transmit tokens to unauthorized hosts.

### 14.5. Token replay after issuance

Even when device authorization is executed flawlessly, a **leaked bearer access token** from a TV/CLI can still be used by anyone holding a copy while unexpired if there is no sender constraint. Defenses:

- Minimal scopes and audiences, appropriate access token TTLs.
- No token logging, encrypted credential storage at rest, and restricted runtime permissions.
- Refresh token rotation or sender constraints per client type and policy.
- Revocation, anomaly detection, and logout from shared devices.
- Consider DPoP/mTLS-bound access tokens when supported by the AS and RS; **device grant itself is not proof-of-possession**.

## 15. Safe user experience for screen-equipped devices

A bare "Enter code to sign in" screen is inadequate for shared devices. Good UI design includes:

1. **Display a readable `verification_uri`** under the trusted AS domain, not solely an unverifiable QR code.
2. **Display `user_code` clearly**, grouped to avoid character/digit confusion, with instructions for entering it on a phone.
3. **Warn not to share the code**, and to use it only when the user personally selected "Connect account" on that TV.
4. **Summarize requested permissions in plain language** and show which device access will attach to.
5. **Provide a Cancel button** on the device that stops polling and clears UI state; the AS cleans up pending transactions per policy.
6. **Display estimated remaining time**; stop showing expired codes once time runs out.
7. **Never auto-restart the device flow in an infinite loop** after denial or expiry.
8. **Provide a Logout/Unlink device button**, even after the flow finishes.

The AS browser UI should have the user **verify the application name and permissions**, confirm the code/device being approved, and then click Allow. Users should have a dashboard to manage and revoke authorized apps/devices.

## 16. Headless CLI example without a browser

A CLI running on a remote server needs to access an API under **user identity**. If it cannot open a local browser or receive callbacks, the device flow may be an option.

Console output might look like:

```text
$ example-cli login

Open https://login.example.com/activate
on a trusted browser and enter code: WDJB-MJHT

Waiting for approval...
Do not share this code with people you do not trust.

[After approval]
Login completed. Granted scope: reports.read
```

The CLI must never print `device_code` or access/refresh tokens. Especially in CI/CD or remote SSH environments:

- Terminal output may be captured by session recorders.
- Shell history/logs may be readable by other users.
- A CLI running under a shared OS account can cross-contaminate user credentials.
- Credentials should be stored in an appropriate **OS credential store/secret store** rather than plaintext `~/.config/credentials.json` whenever stronger protection exists.
- On user logout, purge local credentials and invoke revocation per AS policy.

**Never use the device flow to "log in CI/CD" by having an employee type codes for scheduled jobs.** When a workload acts as a service without representing an interactive user at execution time, evaluate Client Credentials or workload federation under the permission model.

## 17. How should a Java client structure the code?

You do not need to hand-roll OAuth cryptography. Prefer an SDK supporting RFC 8628. Still, understanding the minimal components helps avoid bugs:

```java
// Java-style PSEUDOCODE: class/method names are illustrative only.
DeviceAuthorizationResponse startDeviceLogin() {
    return trustedOAuthClient.requestDeviceAuthorization(
        configuredDeviceAuthorizationEndpoint,
        registeredClientId,
        Set.of("library.read", "playback.start")
    );
}

TokenResponse waitForUserApproval(DeviceAuthorizationResponse start) {
    long deadline = monotonicClock.now() + seconds(start.expiresIn());
    long intervalSeconds = start.intervalOrDefault(5);

    showVerificationUi(
        start.verificationUri(),
        start.userCode(),
        start.verificationUriCompleteIfPresent()
    );

    while (monotonicClock.now() < deadline && !userCancelled()) {
        safeWaitAtLeastSeconds(intervalSeconds);

        TokenPollResult result = trustedOAuthClient.pollDeviceGrant(
            configuredTokenEndpoint,
            registeredClientId,
            start.deviceCode()
        );

        switch (result.errorOrStatus()) {
            case AUTHORIZATION_PENDING:
                continue;
            case SLOW_DOWN:
                intervalSeconds += 5;
                continue;
            case ACCESS_DENIED:
                throw new AuthorizationDenied();
            case EXPIRED_TOKEN:
                throw new DeviceCodeExpired();
            case SUCCESS:
                return result.validatedTokenResponse();
            default:
                throw new DeviceLoginFailed();
        }
    }
    throw new DeviceLoginCancelledOrExpired();
}
```

This is **not directly runnable code**; `trustedOAuthClient`, `monotonicClock`, and the enums are hypothetical placeholders. Real implementations require:

- OAuth SDK and HTTP client with TLS validation, timeouts, bounded retries, cancellation, and safe JSON parsing.
- Interval backoff on network errors and avoiding spawning multiple pollers for the same code.
- Client authentication if the client is registered as confidential.
- Handling AS differences in token responses and actually granted scopes.
- Storing tokens in OS-backed storage/keystore per threat model.
- Logging only metadata such as correlation ID, transaction state, elapsed time, and error codes—**never logging codes or tokens**.

### 17.1. Warning about timeouts after AS approval

If the token request succeeds at the AS but the response is lost, the client might not receive the access token. Never try to "guess" an access token from `user_code` or keep reusing a consumed code indefinitely. After controlled retries per contract, the UI may ask the user to start a new transaction. The AS backend must handle token issuance and `device_code` consumption consistently.

## 18. OAuth Device Grant and OpenID Connect (OIDC)

**RFC 8628 defines an OAuth 2.0 authorization grant**, not automatically an OIDC login result. If an OpenID Provider supports the device flow alongside OIDC and the client requests `openid` scope per contract, the token response may include an **ID token** and access token per the OP's extension/profile rules. **Never assume every AS supporting device flow returns an ID token.**

When an ID token is issued:

- The OIDC client must verify **`iss`, `aud` (client ID), signature, timestamps, and profile requirements**.
- APIs/resource servers **must not accept an ID token as an access token**, even if `sub` matches.
- The UserInfo endpoint, if supported and permitted by granted scopes, takes the **access token** per OIDC contract—never `device_code` or `user_code`.
- An access token freshly issued at 12:00 **does not prove the user just completed MFA** without verified authentication context; `iat` differs from `auth_time`.

The device grant is also **not PKCE**. PKCE protects the Authorization Code flow; the device flow has its own transaction and code mechanisms. Do not arbitrarily attach `code_verifier` or `code_challenge` assuming the AS processes them under RFC 8628 unless a defined extension supports it.

## 19. Token storage and lifecycle on TVs/CLIs

Upon receiving tokens, the client must evaluate:

| Credential/artifact | Usually appropriate storage/persistence | Primary risk |
| --- | --- | --- |
| `user_code` | Displayed only while waiting; cleared upon completion | Phishing, user typo, screen photographs |
| `device_code` | Short-lived client memory for the polling session, protected as a secret | Theft/redemption by wrong client or replay |
| Access token | Memory or protected OS/device credential cache as needed | Bearer token copied and used at API |
| Refresh token (if issued) | Keystore/secure storage or appropriate server-side store | Enables extended renewal; long-term compromise |
| `client_id` | Client registration config | Not a secret; not proof of client authentication |
| Private key/cert (if client truly has one) | Secure element/keystore/HSM as appropriate | Key loss compromises client identity/sender constraint |

### 19.1. Shared TVs and logout

On hotel TVs, café screens, or resold devices, keeping long-lived refresh tokens risks leaking access to the next user. Requirements:

- Distinguish **personal devices from shared devices**.
- Provide an explicit **logout/unlink account** flow that deletes local tokens and revokes the grant/token whenever possible.
- Never display the previous user's identity, account list, `device_code`, or tokens after a session ends.
- Use TTL/idle expiration and re-authentication policies for sensitive services.
- Handle factory resets, ownership transfers, and backups/restores so tokens do not silently migrate to someone else.

### 19.2. Refresh tokens for public clients

Mass-distributed TV/CLI apps are usually **public clients**, so they cannot rely on a static client secret inside the software to protect refresh tokens. Per the OAuth Security BCP (RFC 9700), refresh tokens issued to public clients must be protected with **rotation or sender-constraining**, alongside appropriate expiry/revocation policies.

When rotation is enabled, the client must **atomically** replace the old refresh token with the new one, avoiding concurrent refresh threads that trigger false reuse detection at the AS. A stolen or reused refresh token must trigger incident handling per token family/grant policy.

**The AS is not required to issue a refresh token** after a device grant. Clients must support receiving only short-lived access tokens and prompting a fresh login upon session expiry.

## 20. Post-login authorization and privacy

A successful device flow **does not grant the client unlimited rights**. For example, when the user approves `library.read`:

- The TV can send the access token with the right audience to fetch that principal's library.
- It must not arbitrarily call `POST /admin/users` or inspect another user's library.
- The API must reject insufficient `scope`, wrong `aud`, expired tokens, or unauthorized account/tenant access.
- Sensitive actions like purchases, changing payment methods, or deleting data may require additional scopes and step-up/confirmation per policy.

**Phone consent does not replace resource server authorization.** The user may have approved OAuth scopes, but permissions on individual orders/movies/accounts must still be enforced by the resource server.

If the access token is a JWT, the RS must verify signature, issuer, audience, lifetime, token type, and permissions; if opaque, the RS requires trusted introspection/lookup and resource binding. Logout/refresh token revocation **does not automatically invalidate self-contained JWT access tokens** still within expiry if the RS validates offline, requiring short TTLs or revocation-aware checks per threat model.

## 21. Case study 1: family living-room TV

**Context:** A user opens the TV app and chooses "Connect Account." The TV requests `library.read playback.start`; the AS returns an 8-character code with a 10-minute lifetime. The user opens the activation page on their personal phone.

**Sound design:**

1. The TV displays a `verification_uri` **belonging to the genuine AS domain** and the `user_code`.
2. The TV polls the token endpoint **every 5 seconds or per issued `interval`**, without spamming.
3. The phone opens the AS; the user authenticates and verifies the **exact TV app** and requested scopes.
4. The AS issues tokens only when the user **approves**; the TV retrieves tokens at the token endpoint.
5. The TV stores tokens per device storage policy and calls the Library API; the API verifies audience, scope, and library permissions.
6. When the user chooses "Unlink," the TV deletes local credentials and performs AS revocation/unlinking as supported.

**Residual risk:** Anyone holding the physical TV remote can use the signed-in session unless screen locks, parental controls, or user confirmation for sensitive actions are enforced. Protecting bearer tokens does not replace physical user controls.

## 22. Case study 2: attacker sends an activation code via text message

**Context:** A user receives a message: "To verify your account, visit the official activation page and enter code `ABCD-EFGH`." This is a **code the attacker created from their own device authorization request**, not displayed on the victim's TV.

**If the user approves**, the AS may issue an access token to the client holding the attacker-controlled `device_code`. The verification page's domain is completely genuine; that is why **checking the URL alone is not enough**.

**Defenses:**

- Users must enter only codes **currently displayed on their own device** right after actively initiating a connection.
- The AS page clearly displays the app name, device, scopes, and requests intentional confirmation.
- The AS applies risk checks, anomalous approval detection, rate limits, and anti-client-branding-spoofing controls.
- Clients show anti-phishing warnings and provide ways to deny or revoke grants.

**Lesson:** `user_code` is a **transaction-binding code**, not a generic "safe login OTP" to enter at someone else's request.

## 23. Case study 3: CLI on a bastion host and uncontrolled polling

**Context:** A remote CLI runs across multiple SSH sessions; each session polls the token endpoint every 100 ms. The user hasn't entered the code yet, and the AS returns `slow_down`.

**Mistake:** The CLI keeps polling every 100 ms assuming HTTP 400 merely means "not logged in yet." Result: rate limiting, AS overload, operational errors, and abuse signals.

**Sound design:** The CLI starts at `interval` or the 5-second default, **adds at least 5 seconds after `slow_down`**, applies backoff on timeouts, stops at `expires_in`, and cancels pollers when the session exits. Never log `device_code` or tokens in SSH session recordings; on shared hosts, isolate credentials per OS user/session.

## 24. Common anti-patterns

| Anti-pattern | Consequence | Remediation |
| --- | --- | --- |
| Calling `device_code` the "code for the user to enter" | Leaks polling/redemption credential, breaks UI | Display only `user_code`; keep `device_code` secret |
| TV generates its own `user_code` or reuses codes forever | AS lacks transaction control; guessable/replayable | AS generates, binds, and enforces expiry |
| Sending only `user_code` to the token endpoint | Violates RFC 8628, collapses client/user boundary | Token request uses `device_code` and exact grant type |
| Waiting for a browser redirect callback to the TV | Contradicts device flow mechanics | Client polls the token endpoint |
| Polling continuously every 100 ms | Violates interval, DoS/rate limiting | Default to 5s if omitted; honor `slow_down` |
| Treating `authorization_pending` as login failure | Broken UX, aborts too early | Keep waiting until deadline |
| Treating `access_denied` like pending | Polls an already-denied code | Stop and require a new flow if user desires |
| Failing to stop upon expiration | Wastes resources and confuses transactions | Stop on `expires_in`/`expired_token` |
| Treating QR scan as automatic consent | User may approve wrong transaction | AS authenticates + displays permissions + confirms |
| AS page omits app/permissions/device details | Device-code phishing succeeds easily | Confirm exact client and device |
| Allowing unlimited `user_code` guesses | Guessing/hijacking pending transactions | CSPRNG, rate limits, entropy, and expiry |
| Embedding a fixed client secret in a TV app | Secret easily extracted; public client faking confidential | Register as public client or use truly protected keys if available |
| Sending `device_code` as Bearer to an API | Wrong token type, code exposure | APIs accept only profile-compliant access tokens |
| Storing refresh tokens in plaintext or logging to console | Long-term privilege takeover | Secure storage, rotation/revocation |
| Assuming `openid` guarantees an ID token | Incompatible across ASes/profiles | Check OIDC capability and actual token response |
| Skipping `aud`/`scope` checks because phone approved | API accepts wrong-resource/over-scoped tokens | RS verifies audience, scope, and object policy |
| Auto-retrying every HTTP 400 indefinitely | Conflates terminal and pending errors | Classify errors and halt when required |

## 25. Device Authorization Grant test matrix

Validating the flow thoroughly requires **integration tests against an AS**, unit tests for the state machine/poll interval, security tests for guessing/phishing, and fault injection for timeouts/retries.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Valid client calls device authorization endpoint | Receives all required fields; codes have expiry |
| 2 | AS response omits `interval` | Client defaults to **5 seconds** |
| 3 | `verification_uri_complete` omitted | Client still displays `verification_uri` and `user_code` |
| 4 | Unregistered public client or invalid client ID | AS rejects per policy |
| 5 | Client sends a grant type other than standard URN | Token endpoint rejects |
| 6 | Client polls with `user_code` instead of `device_code` | No token issued |
| 7 | User has not opened verification page yet | `authorization_pending` and client polls at right cadence |
| 8 | AS returns `slow_down` once | Increase interval by at least **5 seconds** |
| 9 | AS returns `slow_down` multiple times | Keep increasing interval; never revert to old cadence |
| 10 | Network timeout during polling | Backoff, no tight infinite retry |
| 11 | User denies | `access_denied`, client stops |
| 12 | `device_code` expired | `expired_token` or timeout, client stops |
| 13 | User approves before deadline | Token endpoint issues token matching client/scope/policy |
| 14 | User approves after deadline | No token issued for expired transaction |
| 15 | Attacker rapidly guesses user codes | Rate limit/lockout/risk controls curb success |
| 16 | Multiple transactions created concurrently with colliding user codes | AS does not approve the wrong transaction |
| 17 | Client B submits a `device_code` issued to Client A | AS rejects via client binding |
| 18 | Already-redeemed `device_code` submitted again | No extra tokens issued against policy |
| 19 | Two pollers concurrently send the same approved `device_code` | AS consumes atomically, no double issuance |
| 20 | User clicks Cancel while pending | Stop polling and clean UI/temporary credentials |
| 21 | AS grants narrower scopes than requested | Client respects granted scopes as actual authority |
| 22 | `device_code`/`user_code` appears in app logs/URLs | Redaction and leak detection tests catch it |
| 23 | Device-flow phishing: user enters attacker's code | AS UI clarifies client/permissions/device, offers deny and risk alerts |
| 24 | Shared TV logs out or resets | Clears credentials and revokes/unlinks per policy |
| 25 | Access token `aud=library-api` calls Billing API | Billing rejects due to wrong audience |
| 26 | User has `library.read` but accesses another user's data | RS blocks per owner/tenant policy |
| 27 | Public client's refresh token reused after rotation | AS triggers reuse detection and family policy |
| 28 | Token endpoint returns `invalid_client` | Client does not drop client authentication and retry |
| 29 | Old unexpired JWT access token used after logout | Behavior matches TTL/revocation design; never claim instant block if verifier is offline |
| 30 | OIDC ID token (if issued) sent as Bearer to API | RS rejects wrong token type/audience |

**Security testing note:** never run phishing/guessing tests against unauthorized production ASes; use controlled test environments and bounded request rates.

## 26. Pre-production checklist

1. **Is the use case right?** Is the client genuinely input/browser-constrained, or should Authorization Code + PKCE be used?
2. **Does the AS conform to standard?** Clear device authorization endpoint, grant type, token endpoint, registration, and metadata/trust?
3. **Is client classification accurate?** Public TV/CLI clients don't treat static client secrets as confidential; confidential clients authenticate properly?
4. **Are device authorization requests sound?** HTTPS, `client_id`, registered scopes/resources per AS contract?
5. **Are responses handled properly?** `device_code` kept secret, `user_code` displayed, `verification_uri` trusted, `verification_uri_complete` optional?
6. **Is the UI anti-phishing?** User sees the code on the device being connected; AS shows app/permissions/device and requires intentional consent?
7. **Does the AS prevent code guessing?** CSPRNG, entropy, rate limiting, expiry, and user-code collision checks?
8. **Is polling compliant?** Uses issued interval or 5s default, increases by at least 5s on `slow_down`, backs off on network errors?
9. **Does polling stop properly?** Handles `access_denied`, `expired_token`, UI cancellation, terminal HTTP errors, and poller cleanup?
10. **Is the token endpoint secure?** Exact device grant URN, `device_code`/client binding, client authentication if needed, atomic consumption?
11. **Are token responses checked?** Token type, actually granted scopes, TTL, optional refresh token, and threat-model-aligned storage?
12. **Does the RS protect itself?** Verifies JWT/opaque, issuer, audience, token type, expiry, scope, and object-level permissions?
13. **Is blast radius bounded?** Access token TTL/scope/audience, refresh rotation or sender constraints per client type?
14. **Is logout/unlink supported?** Shared devices, lost/resold devices, grant revocation, and policy for unexpired access tokens?
15. **Do monitoring/audits avoid secret leaks?** Correlation IDs, status, and error codes—no `device_code`, access/refresh tokens, or passwords?
16. **Have negative tests run?** Pending, slow down, denial, expiry, guessed codes, client mismatch, duplicate redemption, network timeouts, and phishing UI?

**Summary:** **The Device Authorization Grant is a delegation flow for input-constrained devices**, not a mechanism to send passwords or pass access tokens between a phone and a TV. **The AS issues two codes with distinct roles:** the user enters `user_code` on the verification page, while the client presents **`device_code` at the token endpoint** under bounded polling. The AS issues access tokens only to the exact client and approved transaction while still valid. Security depends on **unpredictable codes, short lifetimes, rate limiting, anti-phishing UI, token binding, proper storage/lifetimes, and resource server validation**. Completing the device flow **never removes the obligation to check audience, scope, data permissions, and token theft/replay defenses**.

## References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): defines device authorization request/response, user code, device code, token polling, error codes, and security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, access/refresh tokens, token endpoint, client authentication, and scopes.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery and `device_authorization_endpoint` metadata.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth controls, public clients, refresh token rotation/sender constraints, and replay defenses.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending access tokens via `Authorization: Bearer` and protecting bearer tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource selection as supported by the AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens on logout/unlink.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens at resource servers.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, `aud`, and RS validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and replay mitigation.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): distinguishing ID tokens/`openid` from access tokens and OIDC requirements.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): protecting OAuth clients, token handling, consent, and common pitfalls.
