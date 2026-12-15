# Device authorization endpoint

## 1. What problem does this endpoint solve?

In the **Device authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, the **device authorization endpoint** is the starting point of the **OAuth 2.0 Device Authorization Grant (RFC 8628)**. It allows a client on a device with **constrained input or browser capabilities** — such as a TV, media player, printer, conference room device, or a CLI running on a machine without a browser — to ask the authorization server (AS) to create **an out-of-band authorization transaction via another device**.

For example, Alice wants to sign in to the `living-room-tv` application to view her private video library. The TV has network connectivity, but typing a username, password, or MFA code with a remote control is cumbersome. The TV should not ask Alice to enter her password directly into the TV app or send her password to a custom endpoint. Instead:

1. The TV (OAuth client) calls the **device authorization endpoint** of the AS `https://auth.example.test`.
2. The AS issues a secret `device_code` for the TV, an easy-to-enter `user_code`, and a `verification_uri` for the user to open on a phone or laptop.
3. The TV displays instructions: "Open the specified page and enter this code".
4. Alice uses a **browser on a second device**, signs in directly with the AS, reviews the exact requested client/permissions, and approves or denies.
5. The TV does not receive tokens from the device authorization endpoint; the TV uses `device_code` to **poll the token endpoint** at the interval specified by the AS. Only after the AS records a valid grant can the token endpoint issue an access token.

> **Core distinction:** **The device authorization endpoint initiates the transaction and returns codes/instructions**, **the verification URI serves the user**, and **the token endpoint is what issues tokens**. Do not use `user_code` or `device_code` directly as an access token when calling a resource server.

In the module on trust models and token lifecycles, this choice connects three security layers: **the AS** authenticates the user and makes the authorization decision; **the OAuth client** only uses the flow's credentials; **the resource server (RS)** validates the access token after issuance (JWT or opaque), checking issuer, audience, scope, expiration, and resource permissions.

### Learning objectives

After this lesson, you will be able to:

- Determine when to use the Device Authorization Grant instead of Authorization Code + PKCE or Client Credentials.
- Send proper HTTP requests to the **device authorization endpoint** and interpret all response fields according to RFC 8628.
- Distinguish `device_code`, `user_code`, `verification_uri`, `verification_uri_complete`, `expires_in`, and `interval`.
- Implement and test polling at the **token endpoint** without violating rate limits or accidentally duplicating requests.
- Design an AS that stores transactions, binds clients, limits code attempts, enforces expiry, and mitigates device-code phishing and replay.
- Bind granted permissions to the client, user, scope, audience, and access/refresh token lifecycle; apply Java/Spring and a security test suite.

## 2. Four OAuth roles and three endpoints that must stay separated

The Device Authorization Grant **does not replace** the four OAuth roles:

| Role | Responsibility in the example |
| --- | --- |
| **Resource Owner** | Alice decides whether to allow the TV to access her data, within the permissions Alice currently holds |
| **Client** | The `living-room-tv` application sends the request to start the flow, displays the code, and polls for tokens |
| **Authorization Server (AS)** | Authenticates Alice at the verification URI, evaluates client/scope/resource/consent, and issues tokens at the token endpoint |
| **Resource Server (RS)** | `media-api` receives the access token from the TV, validates the token, and enforces read permissions on content |

Three primary endpoints/URIs:

| Location | Who accesses it? | Purpose | Does it issue access tokens here? |
| --- | --- | --- | --- |
| **Device authorization endpoint** | Device client calls via HTTPS POST | Creates transaction, returns `device_code`, `user_code`, `verification_uri`, lifetime/poll interval | **No** |
| **Verification URI** | Alice opens in a browser on another device | Signs in, enters/confirms code, reviews client/permissions, and approves/denies | **Does not send tokens to the TV from this page** |
| **Token endpoint** | TV calls periodically via HTTPS POST with `device_code` | Checks pending/approved/denied/expired state, issues AT if eligible | **Yes, when the grant is valid** |

For an AS using OAuth Authorization Server Metadata (RFC 8414), metadata can advertise the dedicated endpoint via the `device_authorization_endpoint` key. It is **not synonymous** with `authorization_endpoint` of the Authorization Code flow and is **not** `token_endpoint`.

### 2.1. Complete flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant TV as TV / OAuth Client
    participant AS as Authorization Server
    participant BR as Phone Browser
    participant RS as media-api / RS
    TV->>AS: POST device_authorization (client_id, scope)
    AS->>AS: Validate client, policy; create transaction
    AS-->>TV: device_code, user_code, verification_uri, expires_in, interval
    TV-->>U: Display URL and user_code
    TV->>AS: POST /token (device_code, grant type)
    AS-->>TV: authorization_pending
    U->>BR: Open verification_uri from AS
    BR->>AS: Enter user_code; login/MFA if needed
    AS->>U: Display client, permissions, device confirmation
    U-->>AS: Approve or deny
    TV->>AS: POST /token after interval
    alt User approves, grant valid
        AS-->>TV: access_token (+ refresh_token if policy allows)
        TV->>RS: Authorization: Bearer access_token
        RS->>RS: Verify iss, aud, exp, scope, domain ACL
        RS-->>TV: Permitted data
    else User denies or code expired
        AS-->>TV: access_denied / expired_token
        TV->>TV: Stop polling, discard transaction
    end
~~~

**Note:** The TV can poll **before** Alice opens the page; `authorization_pending` at that point is a normal response. The TV must not poll continuously without limit just because it has not yet received a token.

### 2.2. Device flow does not itself prove device identity

A `client_id` of a public client is typically not secret and is insufficient to prove that the software/physical device is a "genuine TV". The Device Authorization Grant creates an association between **the transaction on the device** and **the user's action at the AS**. If the application needs registered device management, attestation, mTLS, or workload identity, those are **additional layers with separate policies**, not built-in properties of `device_code`.

At the same time, Alice's approval on her phone does not prove the TV is allowed to access every API. The AS still must decide **scope and audience**, and the RS continues to enforce authorization.

## 3. When should you use the device authorization endpoint?

| Scenario | Suitable option to evaluate | Why |
| --- | --- | --- |
| TV with a remote control, no full-input browser | **Device Authorization Grant** if the AS supports it | User completes login on another device |
| CLI from an SSH/headless session, with an active user logging in | **Device Authorization Grant** or Authorization Code via browser/loopback if available | Does not collect passwords on the CLI |
| Mobile/desktop with an external system browser | **Authorization Code + PKCE** is usually more appropriate | Has a user-agent and redirect to receive the code |
| Web backend/BFF with a browser and session | **Authorization Code + PKCE**, OIDC if login is needed | Backend holds tokens, user logs in at the AS |
| Pure browser SPA | **Authorization Code + PKCE** | Public clients can still use the code flow |
| Batch job with no end-user involvement | **Client Credentials** or workload federation | Service permissions, no user code entry required |
| Service A wants to call service B on behalf of Alice | **Token Exchange/OBO** if the AS supports it | Preserves delegation subject/actor/audience policies |

**Do not choose the device flow** just to bypass MFA, consent, redirect validation, or client registration. The Device Grant fits the device's input capabilities, **not a less-checked flow**.

### 3.1. Is a device client public or confidential?

A TV/desktop app distributed to users is usually a **public client**: a secret hardcoded in firmware/binary can be extracted. In that case, the initiation request uses a public `client_id` and the token endpoint must verify flow binding, **without assuming a confidential secret**.

A client running on a backend that can protect credentials can be confidential and authenticate the client according to registration/AS policy. RFC 8628 allows capable clients to perform OAuth client authentication; however, it **does not require every device client to have a client secret** and does not use a public `client_id` in place of confidential client authentication.

### 3.2. Minimum prerequisites from the authorization server

Before implementing, verify:

1. The AS supports the **Device Authorization Grant (RFC 8628)** and has enabled the corresponding grant for the client.
2. The AS advertises/configures a trusted **device authorization endpoint**, `token_endpoint`, and `verification_uri`.
3. The client is permitted to request the appropriate scopes/resources; the AS enforces consent, user authentication, and device risk policies.
4. TLS, certificate/hostname validation, retry/rate-limiting, and transaction state are implemented.
5. The resource server performs independent validation (JWT/JWKS or opaque introspection), expected audience checks, and user/tenant/object authorization.

## 4. Identifying a trusted device authorization endpoint

An AS can advertise metadata at:

~~~text
https://auth.example.test/.well-known/oauth-authorization-server
~~~

An illustrative metadata response:

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/oauth2/authorize",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "device_authorization_endpoint": "https://auth.example.test/oauth2/device_authorization",
  "jwks_uri": "https://auth.example.test/oauth2/jwks",
  "grant_types_supported": [
    "authorization_code",
    "urn:ietf:params:oauth:grant-type:device_code"
  ]
}
~~~

This is an **example**, not a real AS or a mandatory path in the RFC. An OpenID Provider may advertise information via OIDC Discovery using its own mechanism; appropriate discovery and trust policies must be applied.

### 4.1. Metadata must be tied to an approved issuer

- **The Issuer URL** comes from client registration or trusted administrative configuration, not a user-supplied query parameter.
- The client fetches metadata over **HTTPS with certificate and hostname validation**, verifying that `issuer` matches the expected issuer.
- The device authorization endpoint and token endpoint are obtained from **trusted metadata**, not an arbitrary URL inside a device response/QR code.
- Do not automatically forward `client_secret`, `device_code`, or access tokens on redirects to an unknown host.
- In multi-tenant/multi-AS deployments, bind each transaction to **that exact AS's issuer, client registration, requested scope/resource, and endpoints** to prevent mix-up.

An HTTPS endpoint with a valid certificate on an **attacker-owned host** is not automatically an AS authorized to receive client credentials. TLS authenticates the destination host, while issuer configuration determines **which host is permitted to receive them**.

### 4.2. Do not confuse `verification_uri` with `device_authorization_endpoint`

`verification_uri` is returned by the AS after starting the flow for **the user to open in a browser**. The TV does not send device authorization requests to the verification URI. Conversely, the user does not need to type the token endpoint URL or enter `device_code`; they only interact with the official page and `user_code`.

If the device displays a QR code, the QR code must encode **`verification_uri` or `verification_uri_complete` verified from a trusted AS**, not point to a third-party site.

## 5. Initiating HTTP POST at the device authorization endpoint

Per RFC 8628 (Device Authorization Request section), the client sends an **HTTP POST** request with an `application/x-www-form-urlencoded` entity body, UTF-8 encoded. Core parameters:

| Parameter | Requirement per RFC 8628 | Meaning |
| --- | --- | --- |
| `client_id` | **REQUIRED** | Registered OAuth client identifier |
| `scope` | **OPTIONAL** | List of scopes requested by the client, evaluated by the AS per policy |
| Extensions such as `resource` | If the AS supports the corresponding profile | Does not take effect merely because the client sent it |

Example:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=living-room-tv&scope=openid%20media.read
~~~

In form encoding, spaces between scopes are properly encoded; do not use a JSON body if the AS follows RFC 8628 form requests and has no separate JSON profile.

### 5.1. Client authentication when required

RFC 8628 allows capable clients to perform client authentication according to their registered OAuth method. For a confidential client, `client_secret_basic` for example can use `Authorization: Basic ...`, or the AS may support `private_key_jwt`, mTLS/another registered method. A public client **must not send a secret hardcoded in the app** and expect it to be confidential.

The AS must validate client registration, grant types, scopes, and audience/resource policy. It must not grant `media.admin` just because the request passes `scope=media.admin` or the client sends a known `client_id`.

### 5.2. The request is neither consent nor token issuance

Even when the device authorization request is valid, the AS is only confirming that **the client can initiate an authorization transaction**. The user has not been authenticated or approved at this step. The AS must not return an access token/refresh token in the initiation response and must not automatically grant all scopes before evaluating the grant.

### 5.3. Preventing initiation abuse

The device authorization endpoint can be called in bulk by bots to generate device/user codes. The AS should implement:

- Rate limiting by client, network source, risk, and tenant; bounding record creation cost.
- Quotas on the number of pending transactions per client/device/user-context as appropriate.
- Short `expires_in`, cleanup of expired records, and preventing indefinite code storage.
- Restricting scopes/resources and client registrations permitted to use the device flow.
- Telemetry to detect abnormal code-issuance spikes, while **never logging raw `device_code`**.

If the client is rate-limited or the endpoint errors, the TV should respond sensibly and back off; do not fire a new request every 100 ms just because no code has arrived yet.

## 6. Response from the device authorization endpoint

Example successful HTTP response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "example-device-code-high-entropy",
  "user_code": "K7PD-3HFX",
  "verification_uri": "https://auth.example.test/activate",
  "verification_uri_complete": "https://auth.example.test/activate?user_code=K7PD-3HFX",
  "expires_in": 900,
  "interval": 5
}
~~~

The codes and domain above are **for learning only** and have no authentication value. In production, `device_code` must be generated by a CSPRNG with sufficient entropy and unpredictability; `user_code` can be shorter for human typing but must be protected by anti-guessing, rate limiting, and expiration.

| Field | RFC 8628 | Who uses it? | Meaning / notes |
| --- | --- | --- | --- |
| `device_code` | **REQUIRED** | **Device client → token endpoint** | Secret credential used to identify the transaction when polling; not shown to the user |
| `user_code` | **REQUIRED** | **User → verification URI** | Short, easy-to-enter code mapping to the pending transaction; not an access token |
| `verification_uri` | **REQUIRED** | User opens in a browser | AS page for entering/confirming the code, using HTTPS and a trusted origin |
| `verification_uri_complete` | **OPTIONAL** | QR/link/shortcut opened in a browser | URI already containing the code or equivalent info; still needs clear code display/confirmation |
| `expires_in` | **REQUIRED** | Device calculates expiry, AS enforces | Number of seconds `device_code` and `user_code` remain valid, not the access token TTL |
| `interval` | **OPTIONAL** | Device polling the token endpoint | Minimum interval in seconds between polls; **defaults to 5 seconds** if omitted |

### 6.1. `device_code` is different from `user_code`

**`device_code`** is a credential with value at the token endpoint, requiring high entropy and secrecy similar to a sensitive handle. **`user_code`** is intentionally displayed for the user to enter; because it is typically shorter and easier to remember, the AS must limit attempts, attempt rate, and lifetime.

**Do not swap their roles:**

~~~text
TV stores:       device_code (secret for polling)
TV displays:     verification_uri and user_code
User enters:     user_code on AS page
TV sends /token: device_code, not user_code
~~~

A critical bug is displaying the long `device_code` on screen or putting it in a QR/link that can be photographed, and then letting the token endpoint accept `user_code` as a device credential.

### 6.2. `verification_uri_complete` is a convenience, not proof of consent

The AS may provide `verification_uri_complete` so the user can scan a QR code without manually typing the code. However, the user should still be shown **the code and device/client information** to recognize whether it matches the session they initiated. When a QR points to a URI with a pre-filled code, the AS must enforce **anti-phishing/session-swapping policies and explicit confirmation**, rather than silently approving just because the user has an SSO login.

Do not send `device_code` inside `verification_uri_complete`. This field exists to pass **the user code or equivalent information to the browser**, not the device poller's secret credential.

### 6.3. Timing semantics

Suppose the AS returns `expires_in=900` and `interval=5` at 10:00:

~~~text
10:00:00  TV receives response, sets a fallback local expiry deadline of 15 minutes
10:00:05  First poll (following the 5-second interval)
10:00:10  Next poll if no result yet
...       AS may return authorization_pending or slow_down
10:15:00  Do not use an expired device_code/user_code
~~~

This is an illustrative timeline, not a guarantee the AS will issue a token within 15 minutes. `expires_in` in the **device authorization response** differs from `expires_in` in the **access token response**, and differs from `exp` in a JWT. The device client must rely on both its local deadline **and** the AS response: if it receives `expired_token`, stop immediately.

## 7. On the user's device: verification_uri and the authorization decision

The device client should only display clear instructions and keep the screen in a waiting state. **The user does not authenticate to the TV app using a password**; the user opens **the trusted AS page** on a phone/laptop, and the AS performs authentication/consent steps according to policy.

### 7.1. Device-side UI

Safe content:

~~~text
Connect your account on TV

1. Use your phone or laptop.
2. Open: https://auth.example.test/activate
3. Enter code: K7PD-3HFX
4. Review the "Living Room TV" app and the requested permissions.
5. Only select Allow if you are actively signing in to this TV.

The code expires in about 15 minutes.
Waiting for confirmation...
~~~

The prompt must be clear enough that the user **does not give their password to the TV**, does not enter the code on a fake site, and does not share the code with strangers. If a QR code is present, still display the official domain and code for the user to cross-check.

### 7.2. AS verification UI

When the user opens the verification URI:

1. The AS verifies the URL/method is its valid page and enforces CSRF/XSS and clickjacking defenses as required.
2. The AS requires **sign-in** if the user does not already have a valid SSO session; it may require MFA/step-up for sensitive permissions.
3. The user enters `user_code` (or the page receives the code via `verification_uri_complete`), and the AS looks up the **unexpired transaction**.
4. The AS displays the **app/client**, device type and verifiable relevant details, and appropriate scopes/resources/warnings for the user to decide.
5. The user selects **Allow** or **Deny**; do not auto-approve merely because the user is already signed in.
6. The AS records the decision on the corresponding `device_code` transaction, matching the exact client and grant policy.

No step here requires the AS to deliver the access token to the browser used for verification. The browser only handles authentication/approval; **the TV** later receives the token via the **token endpoint** and the `device_code` the TV holds.

### 7.3. Consent does not exceed the user's permissions

Suppose the device client requests `media.read media.admin`, but the client registration only permits `media.read`. Even if Alice clicks "Allow" on the verification page, the AS **must not grant** `media.admin` against policy. Similarly, if Alice can only view tenant A's library, the `media.read` scope does not open access to tenant B. The final decision on specific objects still belongs to the **RS**.

The AS must determine precisely:

~~~text
requested_scope    = "media.read"
allowed_client     = living-room-tv
resource/audience  = media-api
authenticated_user = Alice (if user-delegated)
approved_scope     = policy-approved subset or an error
grant_state        = APPROVED / DENIED
~~~

`user_code` is not an authorization pass in itself. **The right code only selects the right transaction**; user authentication, client verification, and consent/policy create the grant.

## 8. Token endpoint: poll with device_code, do not use user_code

After successful initiation, the device calls the trusted **token endpoint**. The device code grant has a standard identifier:

~~~text
urn:ietf:params:oauth:grant-type:device_code
~~~

### 8.1. Token request of a public device client

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<opaque-device-code>&client_id=living-room-tv
~~~

`client_id` is the public client identifier; per RFC 8628, when the client is not authenticated via another method, the token request must identify the client. If the AS/client uses client authentication, it must use the registered method.

For confidential clients, client authentication remains an independent requirement — having `device_code` does not mean the client has been authenticated with a secret/private key. The AS must bind `device_code` to the **exact initiating client** and grant policy.

### 8.2. Responses during the pending phase

Before the user verifies, the AS may return:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"authorization_pending"}
~~~

If the client polls too fast:

~~~json
{"error":"slow_down"}
~~~

Meaningful errors per RFC 8628:

| `error` at token endpoint | Meaning | What the device must do |
| --- | --- | --- |
| `authorization_pending` | User has not completed authentication/approval | Continue polling **at the proper interval** |
| `slow_down` | Polling too fast, AS asks to slow down | **Increase interval by at least 5 seconds** for subsequent polls |
| `access_denied` | User denied the request | **Stop polling** and clean up the transaction |
| `expired_token` | Device code expired | **Stop polling**, do not reuse the old code |
| `invalid_client` | Invalid client authentication | Stop/fix configuration; do not drop client auth |
| `invalid_grant` or `invalid_request` | Invalid binding, code, or request per profile | Do not treat as pending; report error safely |
| `temporarily_unavailable`, network timeout, `5xx` | AS unavailable/unclear outcome | Back off, cap retries and respect expiry; do not flood endpoint |

Not all RFC 6749 OAuth errors necessarily appear in every device flow implementation; **handle errors accurately based on the token endpoint contract**, while the four standard errors `authorization_pending`, `slow_down`, `access_denied`, and `expired_token` each have distinct critical semantics.

### 8.3. Proper polling interval per RFC 8628

If the AS returns `interval` in the initial response, the client must wait at least that duration between token requests. **If `interval` is absent, it defaults to 5 seconds.** Upon receiving `slow_down`, increase the interval by at least **5 seconds** for the next poll and all subsequent polls in that transaction.

Example:

~~~text
T0:   Device authorization response: interval = 5s.
T+5:  POST /token → authorization_pending.
T+10: POST /token → slow_down.
      New interval >= 10s.
T+20: POST /token → authorization_pending.
T+30: POST /token → success, if the user has approved and the grant is valid.
      Stop polling.
~~~

The schedule above is an example without jitter or failures; if the AS returns `slow_down` multiple times, keep increasing incrementally as required. On network timeouts, RFC 8628 recommends reducing polling frequency, e.g., exponential backoff; do not speed up to "catch up".

**Do not send multiple token requests in parallel for the same `device_code`.** Running multiple threads/pods on the client does not speed up user approval and only complicates races, rate limits, and token issuance.

### 8.4. When the user approves

The token endpoint may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<bearer-access-token-for-media-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "media.read",
  "refresh_token": "<optional-refresh-token>"
}
~~~

This is an illustrative token response. `refresh_token` is present only when the AS **actually issues one** per grant/client/user policy, not as a mandatory field. If OIDC is supported and `openid` is granted, the response may include an `id_token` per profile. **An ID token is not an access token** to send to `media-api`.

### 8.5. Issued tokens must match the resource

The TV calls the API:

~~~http
GET /v1/library HTTP/1.1
Host: media.example.test
Authorization: Bearer <access-token>
~~~

The RS needs to verify:

1. The token is the right **access-token type/profile**, not `device_code`, `user_code`, ID token, or refresh token.
2. The JWT signature and trusted issuer/JWKS verify, or an opaque token has a trusted `active` introspection result.
3. `aud` contains the expected audience of **`media-api`**, not `client_id=living-room-tv` if the token contract specifies an API audience.
4. `exp`/`nbf`, scopes, and user/service/tenant/object permissions match.
5. If the token is sender-constrained, verify the DPoP/mTLS proof/binding per profile.

**The device flow does not replace API authorization.** A TV approved by Alice for `media.read` still cannot access another user's content or take a media token to the payments API.

## 9. AS state machine: transactions must have a deterministic lifecycle

The device authorization endpoint initializes state that **both the verification URI and the token endpoint reference**. One logical model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Valid device authorization request
    PENDING --> PENDING: Valid poll interval / authorization_pending
    PENDING --> APPROVED: User authenticated + consent/policy approved
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: expires_in passed
    APPROVED --> EXPIRED: Deadline passed before redemption
    APPROVED --> CONSUMED: Token endpoint redeems atomically
    DENIED --> [*]
    EXPIRED --> [*]
    CONSUMED --> [*]
~~~

State names are implementation examples only; RFC 8628 does not require a database to use this exact enum. Every branch must prevent **token issuance after DENIED/EXPIRED** and prevent the same `device_code` from issuing multiple token sets due to races. Whether the AS allows one-time token redemption and how it handles lost responses must be explicitly defined.

### 9.1. Information to bind together

A transaction model might contain:

~~~json
{
  "id": "<internal-transaction-reference>",
  "device_code_hash": "<hash-or-secure-lookup>",
  "user_code_lookup": "<protected-index>",
  "client_id": "living-room-tv",
  "requested_scope": ["media.read"],
  "resource": "media-api",
  "status": "PENDING",
  "created_at": "2026-11-23T09:00:00Z",
  "expires_at": "2026-11-23T09:15:00Z",
  "interval_seconds": 5,
  "last_poll_at": null,
  "approved_subject": null,
  "approved_scope": null
}
~~~

This is an **illustration** of internal data, not a standard JSON response. Credential-like values should be protected at rest: restrict read access, consider hash/HMAC for lookup, and do not log raw device codes. **Hashing the user code does not replace rate limiting** because user codes have lower entropy for typing convenience.

The AS needs enough data to bind:

| Field/binding | Failure if missing |
| --- | --- |
| Client ID and client authentication method | Client A's device code is used by Client B |
| User code ↔ exact transaction | User approves the wrong device or approval attaches to the wrong code |
| Requested/granted scopes and audience | After approval the AS issues a broader token than client/user was allowed |
| Expiry and state | Expired, denied, or consumed codes remain usable |
| Poll interval/rate state | Token endpoint flooding or brute force |
| User/tenant/consent context | Client receives another user's/tenant's permissions |
| Atomic consume/issuance | Two concurrent polls both mint tokens |

### 9.2. Marking consumed atomically

The AS can use a DB transaction or compare-and-swap:

~~~text
BEGIN TRANSACTION
  row = loadByDeviceCodeForUpdate(deviceCode)
  require row.clientId matches authenticated/requesting client
  require row.status == APPROVED and now < row.expiresAt
  require approved grant and subject still eligible
  update row.status from APPROVED to CONSUMED
  persist issued-token/grant record consistently
COMMIT
return token response if successful
~~~

Do not hold locks without timeouts/deadlock protection; do not mark consumed only after already returning the token to the client. The AS must handle crashes/unknown outcomes while preserving **single-winner** semantics and never allowing a code to be reused indefinitely.

**Distinction:** A device client **polling multiple times while PENDING** is normal protocol behavior. By contrast, concurrent requests when the transaction is already APPROVED/CONSUMED must be handled via state/atomicity to avoid duplicate issuance.

### 9.3. Multiple nodes and caching

If the AS is deployed across multiple instances, all nodes serving:

- `/device_authorization` (creates records).
- `/activate` (user authenticates and approves/denies).
- `/token` (polls state and issues tokens).

...must observe **consistent state**, including expiry and the consumed flag. Storing transactions only in the RAM of the node that generated the code can cause user verification on another node not to find the code. If using a distributed cache, atomic operations or sufficiently strong coordination are needed for approved/consumed outcomes, not a naive "read cache then write back" under race conditions.

### 9.4. TTL must not be arbitrarily extended by polling

For a transaction created at `t0`:

~~~text
expiresAt = t0 + expires_in
~~~

Each time the token endpoint returns `authorization_pending`, it **does not** automatically extend `expiresAt`. If `device_code` expires, the client starts a **new** device authorization request with a new user code. Users should not be asked to enter a code the AS has already expired.

## 10. Threats tied to the device authorization endpoint

### 10.1. Remote phishing: tricking a user into approving the attacker's device

An attacker can **initiate a device flow themselves** for an attacker-controlled client/device, obtain a `user_code`, and message Alice: "This is your company security code, go to the AS page and enter it immediately." If Alice enters the code and clicks approve unknowingly, **the attacker-controlled device** can retrieve an AT via the `device_code` the attacker still holds.

~~~mermaid
sequenceDiagram
    autonumber
    participant X as Attacker's device
    participant AS as Authorization Server
    actor U as Alice
    X->>AS: Device authorization for attacker-controlled client
    AS-->>X: device_code-X, user_code-X
    X-->>U: Trick into entering user_code-X
    U->>AS: Visit real verification_uri and enter code-X
    AS->>U: Clearly show client/device/scopes and warning
    alt Alice spots unfamiliar session
        U-->>AS: Deny
        AS-->>X: access_denied on next poll
    else Alice mistakenly approves
        U-->>AS: Approve
        AS-->>X: AT per tricked grant
    end
~~~

This is not phishing that only happens on **fake websites**. The user can be led to **the real AS page** yet enter **the attacker's device code**. Therefore, mandatory protection on the **authorization confirmation page** is helping the user recognize the client/device and action, and not approve a session they did not actively start.

### 10.2. Anti-phishing measures

1. The verification page clearly displays **client name, device type**, and requested scopes/resources; it can show verified registered identity info.
2. The user must **explicitly select Approve**; do not auto-approve merely because an SSO session exists.
3. The device screen displays the code for the user to **cross-check** with the confirmation page.
4. User codes have short lifetimes; the verification endpoint limits wrong attempts, rate, and brute force.
5. For sensitive scopes, the AS can require MFA, step-up, admin approval, or additional policies.
6. Detect unusual volumes of device transactions, multiple users entering one client's codes, and fraudulent activity.

Showing a QR code is a UX improvement, **not a guarantee against phishing**. If a full link goes to the AS page and pre-fills the code, the AS should still require explicit device/grant confirmation. Do not trust that "the user scanned a QR" equals consent.

### 10.3. Leaked `device_code`

If an attacker obtains `device_code` while Alice has approved the transaction, they can try polling the token endpoint in place of the TV. For public clients, `client_id` is not secret. Therefore:

- `device_code` must have sufficient entropy, be stored securely, and **never displayed to the user** or exposed in QR/links.
- The client/AS must bind the code to the exact client; confidential clients require valid client authentication.
- The AS must enforce expiry, polling rate limits, atomic consumed state, and monitor abnormal reuse.
- When stronger assurance is required, consider sender constraints, proof-of-possession, or separate device registration/attestation per profile.

A leaked device code can cause **token theft after user approval**; making the user code hard to guess cannot fix it once the attacker has acquired the device code.

### 10.4. User code guessing

Because user codes are easy to enter, they cannot have the same entropy as long device codes in every design. Attackers can brute-force user codes to attach approval to another transaction or cause DoS if the verification endpoint lacks controls.

The AS needs to combine:

- A code generator with entropy appropriate to user-code length and threat model, avoiding heavily biased distributions.
- Short lifetimes and limits on pending transactions.
- Rate limiting by IP/user/client and risk signals; locking/throttling after repeated wrong entries.
- Transaction binding, clear consent, and not leaking unnecessary user/client details on wrong code entry.
- Never mapping a single `user_code` to two active transactions simultaneously.

Do not generate codes from date/time or incrementing IDs, or use fixed 4-digit codes for a system with many users without evaluating entropy and guessing defenses.

### 10.5. Trust boundary and SSRF/redirect

The TV should not accept `device_authorization_endpoint` or `token_endpoint` from a user- or attacker-supplied URL. An HTTPS endpoint with a valid cert can still belong to an attacker; if the client sends client credentials or device codes there, credentials will be leaked.

When a gateway, proxy, or service mesh is involved:

- Every hop carrying `device_code`, bearer AT, RT, or client secret must have TLS and proper trust boundaries.
- Strip/redact `Authorization` and form bodies in gateway/HTTP logs.
- Do not automatically follow HTTP redirects from the token endpoint to another host with credentials attached.
- Do not trust client-sent `X-Client-Id`/`X-User` headers in place of authentication/grant validation.

## 11. Java 17: client initiating Device Authorization Grant

This example uses **Java `HttpClient`** and **Jackson `ObjectMapper`** to send a form request and read the JSON response. In real applications, prefer a maintained OAuth SDK supporting Device Grant; this example clearly illustrates **proper endpoint, content type, response fields, URL trust, and deadline**.

### 11.1. DTO that does not print credentials to logs

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.Optional;

public record DeviceAuthorization(
        String deviceCode,
        String userCode,
        URI verificationUri,
        Optional<URI> verificationUriComplete,
        Duration expiresIn,
        Duration pollingInterval) {

    @Override
    public String toString() {
        // Avoid default record.toString() exposing deviceCode.
        return "DeviceAuthorization[userCode=<redacted>, deviceCode=<redacted>]";
    }
}
~~~

`deviceCode` still resides in JVM memory; overriding `toString` only closes one logging vector and does not replace protecting process memory, telemetry, dumps, or access permissions. `userCode` is intentionally displayed to the user via UI, but should not be emitted in logs.

### 11.2. POST request and response validation

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Optional;

public final class DeviceAuthorizationClient {
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    // URL obtained from trusted issuer metadata, not from user input.
    private final URI endpoint = URI.create(
            "https://auth.example.test/oauth2/device_authorization");

    public DeviceAuthorization start(String clientId, String scope)
            throws Exception {

        String form = "client_id=" + encode(clientId)
                + "&scope=" + encode(scope);

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            // Do not log raw body: AS/proxy may echo credentials.
            throw new IllegalStateException(
                    "Device authorization failed, HTTP "
                    + response.statusCode());
        }

        JsonNode json = mapper.readTree(response.body());
        String deviceCode = requiredText(json, "device_code");
        String userCode = requiredText(json, "user_code");
        URI verificationUri =
                requireHttps(URI.create(requiredText(
                        json, "verification_uri")));

        Optional<URI> complete = json.hasNonNull(
                "verification_uri_complete")
                ? Optional.of(requireHttps(
                        URI.create(requiredText(
                                json, "verification_uri_complete"))))
                : Optional.empty();

        long seconds = requiredPositiveLong(json, "expires_in");
        long interval = json.has("interval")
                ? requiredPositiveLong(json, "interval") : 5L;

        // Additional policy: prevent overly long transaction lifetimes,
        // oversized fields, or overly frequent polling.
        if (seconds > 3600 || interval > 300
                || deviceCode.length() > 4096
                || userCode.length() > 128) {
            throw new IllegalArgumentException(
                    "Device authorization response exceeds local policy");
        }

        return new DeviceAuthorization(
                deviceCode, userCode, verificationUri, complete,
                Duration.ofSeconds(seconds),
                Duration.ofSeconds(interval));
    }

    private static String encode(String text) {
        return URLEncoder.encode(text, StandardCharsets.UTF_8);
    }

    private static String requiredText(JsonNode json, String key) {
        JsonNode node = json.get(key);
        if (node == null || !node.isTextual()
                || node.textValue().isBlank()) {
            throw new IllegalArgumentException("Missing " + key);
        }
        return node.textValue();
    }

    private static long requiredPositiveLong(JsonNode json, String key) {
        JsonNode node = json.get(key);
        if (node == null || !node.isIntegralNumber()
                || !node.canConvertToLong()
                || node.longValue() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid positive integer: " + key);
        }
        return node.longValue();
    }

    private static URI requireHttps(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException(
                    "Unsupported verification URI");
        }
        return uri;
    }
}
~~~

**Checks needed before production:**

- The endpoint is taken from **approved issuer metadata**, and the client must still verify certificates/hostnames on connection.
- `HttpClient.Redirect.NEVER` blocks automatically forwarding credentials/transactions to another URL. If the AS requires changing endpoints, trusted metadata/configuration must be updated.
- A `200` response does not mean the user has approved; this code only models **transaction initiation**.
- `requiredPositiveLong` and size limits are **client-side additional policies**, not mandatory RFC thresholds. The 3600-second lifetime and 300-second interval are fault-prevention examples; applications must align with the AS contract.
- The client needs to cap **response body size** at the HTTP layer/proxy to defend against DoS from large JSON payloads; this minimal example omits that mechanism.
- `scope` can be omitted if not requested; this code always sends the field for simplicity. The AS decides granted scopes and does not trust client-asserted scopes.
- For confidential clients, add the proper **client authentication method**; the public client code above **cannot** replace confidential client authentication.
- Do not use `verification_uri_complete` to read responses from another device; it is a URL for the **user browser**, not a token callback.

### 11.3. Displaying the URL and code

~~~java
DeviceAuthorization challenge =
        new DeviceAuthorizationClient().start(
                "living-room-tv", "openid media.read");

System.out.println("Sign in to TV with your phone:");
System.out.println("Open: " + challenge.verificationUri());
System.out.println("Enter code: " + challenge.userCode());
System.out.println("Expires in: "
        + challenge.expiresIn().toMinutes() + " minutes (approx.)");
// Do not println(challenge.deviceCode()).
// Do not start parallel token polling across multiple workers.
~~~

The CLI/TV should use a UI capable of showing a QR code, clear code, and accurate status messages. `device_code` is a secret not meant for the user, not a debug line printed on screen.

## 12. Java: polling at the proper interval and handling errors per RFC 8628

A polling loop running on a **worker thread** (without blocking the UI thread) must obey:

1. Only one polling operation per **device authorization transaction**.
2. Wait at least `interval` seconds before the next poll.
3. If `authorization_pending` is received, continue at the current rate.
4. If `slow_down` is received, add **at least 5 seconds** to the interval.
5. On network drop/timeout, increase bounded backoff; do not continuously fire new requests.
6. On local expiry, `expired_token`, `access_denied`, or success, **stop**.

### 12.1. Flow pseudocode

~~~text
challenge = POST trusted device_authorization_endpoint
deadline = monotonicNow() + challenge.expires_in
interval = challenge.interval or 5 seconds

while monotonicNow() < deadline:
    sleepAtLeast(interval)
    if local transaction canceled or deadline reached:
        stop

    response = POST trusted token_endpoint(
        grant_type = device_code,
        device_code = challenge.device_code,
        client_id = registered_client_id)

    if response is successful token issuance:
        store AT/RT safely; clear challenge; stop
    else if response.error == authorization_pending:
        continue
    else if response.error == slow_down:
        interval = interval + atLeast(5 seconds)
        continue
    else if response.error in (access_denied, expired_token):
        clear challenge; stop
    else if network timeout / temporarily unavailable:
        interval = boundedBackoff(interval)
        continue only while code remains valid and policy allows
    else:
        clear or quarantine transaction; do not retry indefinitely
~~~

In event-loop or Java reactive-stack applications, use a scheduler/asynchronous I/O instead of `Thread.sleep`. **Do not run polling on the UI main thread** as it will freeze the interface.

### 12.2. Java single-poll worker

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class DeviceTokenPoller {
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    private final URI tokenEndpoint = URI.create(
            "https://auth.example.test/oauth2/token");

    public PollResult pollOnce(String deviceCode, String clientId)
            throws Exception {
        String form = "grant_type=" + encode(
                "urn:ietf:params:oauth:grant-type:device_code")
                + "&device_code=" + encode(deviceCode)
                + "&client_id=" + encode(clientId);

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
                .header("Content-Type",
                        "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .timeout(Duration.ofSeconds(10))
                .POST(HttpRequest.BodyPublishers.ofString(form))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        JsonNode body = mapper.readTree(response.body());

        if (response.statusCode() == 200
                && body.hasNonNull("access_token")) {
            // Do not log response body/tokens.
            return new PollResult("SUCCESS", body);
        }

        if (body.hasNonNull("error")) {
            return new PollResult(
                    body.get("error").asText(), null);
        }
        throw new IllegalStateException(
                "Unrecognized token response, HTTP "
                + response.statusCode());
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    public record PollResult(String status, JsonNode tokenBody) {
        @Override
        public String toString() {
            // Do not print tokenBody if result is SUCCESS.
            return "PollResult[" + status + "]";
        }
    }
}
~~~

**Intentional limitations:** The `pollOnce` method only executes **once** and returns the status; it **does not manage the interval itself**. An outer scheduler loop must call it on the schedule mandated by the AS. The illustrative code does not yet bound JSON body size, support registered confidential-client authentication, or normalize all OAuth errors/statuses; these details must be added for production. **Do not** pass the entire `tokenBody` into logs or HTTP responses sent to a browser.

### 12.3. Scheduler using a monotonic clock

The local deadline should be measured from when the client receives the device authorization response using a **monotonic clock** (such as `System.nanoTime()`) to avoid NTP clock adjustments unintentionally extending polling.

~~~java
Duration interval = challenge.pollingInterval();
long deadline = System.nanoTime()
        + challenge.expiresIn().toNanos();

while (System.nanoTime() < deadline) {
    // Runs on a worker thread; production can use a Scheduler.
    Thread.sleep(interval.toMillis());

    if (Thread.currentThread().isInterrupted()
            || System.nanoTime() >= deadline) {
        break;
    }

    var result = poller.pollOnce(
            challenge.deviceCode(), "living-room-tv");

    if ("SUCCESS".equals(result.status())) {
        // Validate token response, store tokens securely, and exit.
        break;
    }
    if ("authorization_pending".equals(result.status())) {
        continue;
    }
    if ("slow_down".equals(result.status())) {
        interval = interval.plusSeconds(5);
        continue;
    }
    // access_denied/expired_token and other errors:
    // stop or handle per error table; do not poll indefinitely.
    break;
}
~~~

This scheduler snippet is a **conditional illustration**, not a complete production service. You must verify `Duration` stays within reasonable bounds to avoid overflow, handle `InterruptedException` properly (restore the interrupt flag), support cancellation, apply `Retry-After`/backoff on 429/5xx errors, add appropriate jitter, and include client credentials if used. The AS controls actual expiry; the local deadline only helps stop early, without granting extra authority.

### 12.4. Why not poll with a system-wide cron?

If 10,000 TVs receive `interval=5` and all poll on exact multiples of 5 seconds, the token endpoint can suffer a **thundering herd**. You can add positive jitter when scheduling polls and apply rate limiting/connection pooling, as long as you **never poll earlier than the interval**. Do not apply a system-wide cron that automatically submits every device's device code in a loggable batch; each transaction must have its own isolation and secret handling.

## 13. Spring Authorization Server: endpoint support and client registration

With Java/Spring, use **Spring Authorization Server** or an AS/IAM supporting RFC 8628 instead of building code-issuance endpoints with custom controllers lacking security checks. Spring Authorization Server versions supporting the Device Authorization Grant can configure the **device authorization endpoint**, **device verification endpoint**, **token endpoint**, registered clients, and associated authentication providers.

### 13.1. Example public device RegisteredClient

~~~java
RegisteredClient tvClient = RegisteredClient.withId(
                UUID.randomUUID().toString())
        .clientId("living-room-tv")
        .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
        .authorizationGrantType(AuthorizationGrantType.DEVICE_CODE)
        .scope("media.read")
        .clientSettings(ClientSettings.builder()
                .requireAuthorizationConsent(true)
                .build())
        .build();
~~~

The example assumes imports, `RegisteredClientRepository`, and AS beans are already configured. **Check your Spring Authorization Server version**: API names, default endpoints, verification steps, and UI flows may vary by release. `ClientAuthenticationMethod.NONE` suits a public client without a secret; **do not** apply it to a confidential client if the AS has registered separate client authentication.

### 13.2. AS components to configure

1. **Device authorization endpoint:** validate `client_id`, `device_code` grant registration, scope/resource/client policy, code generation, and response metadata.
2. **Device verification endpoint:** code-entry screen, user login/MFA/consent and anti-phishing UX, CSRF/session verification, and client/device details.
3. **Token endpoint:** accept `device_code` grant, handle pending/slow_down/denied/expired/success, authenticate client appropriately, and atomically consume the code.
4. **Grant/authorization storage:** keep user code ↔ device code ↔ client ↔ subject ↔ scopes ↔ expiry ↔ consumed state consistent across all nodes.
5. **Token generation:** sign JWTs or issue opaque ATs per AS policy, narrow audience, TTL, and refresh rotation/revocation when issuing RTs.
6. **SecurityFilterChain:** protect verification browser sessions, login CSRF, rate limits, and prevent gateways/clients from spoofing principals.

Do not assume adding `authorizationGrantType(DEVICE_CODE)` automatically solves **phishing, approval UX, rate limiting, key management, or object-level authorization**. Verify endpoint rules with actual integration tests.

### 13.3. Separating user verification and token issuance

Suppose the verification page controller receives a POST:

~~~text
POST /activate
  user_code = "K7PD-3HFX"
  decision  = "approve"
~~~

It must not return AT/RT in the HTML body or redirect URL. Instead, the AS:

~~~text
require browser user authenticated with trusted session
require valid CSRF/session + verification transaction
lookup user_code; enforce rate limit and expiry
show/verify client and requested scope/resource
if user explicitly approves and AS policy allows:
    atomically set transaction APPROVED
    bind approved user, scopes and audience
else:
    mark DENIED (or allow retry under defined policy)

show "You can return to your device."
~~~

The above is **logical pseudocode**, not a complete Spring MVC endpoint. If the verification page only uses GET and auto-approves without explicit action, an attacker can trick the user into opening a link and triggering a grant via CSRF or prefetching; protect it per AS architecture and risk policy.

### 13.4. APIs must not accept device_code in place of an access token

Spring Resource Server configured for JWT:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

The AS publishes a trusted issuer/JWKS, and `media-api` must configure the expected audience and scope:

~~~java
@Bean
SecurityFilterChain mediaApiChain(HttpSecurity http) throws Exception {
    http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/library/**")
                .hasAuthority("SCOPE_media.read")
            .anyRequest().denyAll());
    http.oauth2ResourceServer(oauth ->
            oauth.jwt(Customizer.withDefaults()));
    return http.build();
}
~~~

The example does not yet add an **audience validator** to `JwtDecoder`; production must add `aud=media-api` (plus issuer/signature/time/token profile checks) per the AS contract. Route scope does not automatically verify whether the user has access to each video/order or tenant. **JWT access tokens** can be validated offline by the RS, **opaque access tokens** via trusted introspection; the Device Grant does not dictate the token format.

## 14. Operational failures and uncertain outcomes

### 14.1. Device authorization request timeout

The client sends `POST /device_authorization`, the AS creates the transaction, but the response is lost. The client does not yet know `device_code`/`user_code` and cannot display the right code to the user. It may request **a new transaction** with policy-based backoff, without assuming the old transaction vanished from the database; the AS should clean up expired pending records.

Do not retry dozens of requests per second, since each request can create a new user code and exhaust quotas.

### 14.2. Poll succeeds but response is lost

The TV sends `POST /token` for an APPROVED `device_code`. The AS consumes the code and issues an AT, but the HTTP response never reaches the TV. Retrying the same code may yield `expired_token` or `invalid_grant` per AS semantics because the code is already consumed.

**Do not ask the AS to drop atomic single-use** just so the client can retry blindly. Recovery must be designed per the AS contract: it may require the user to start a new flow if the result cannot be recovered safely.

### 14.3. AS outage during polling

The user may be completing login while the token endpoint is temporarily down. The client must respect expiry and backoff, without opening multiple concurrent pollers for the same code. If it expires before the AS recovers, stop and create a new transaction when the user actively retries.

### 14.4. User closes the verification page or denies

Closing the page before approving can leave the transaction **PENDING** until expiry; selecting Deny must cause the token endpoint to return `access_denied`. The client should show clear restart instructions; do not fall back to the password grant or issue an app-only token to "work around the denial".

### 14.5. Controlling clocks and lifetimes

The AS is the source of authority for `expires_in` and expired state. Client clocks can drift; use a monotonic deadline on the client, bound timeouts, and stop when the AS returns `expired_token`. The access token TTL after issuance is **different** from the device code TTL. If the AS issues a refresh token, it has its own lifetime/rotation and revocation policy.

### 14.6. Distinguishing device endpoint errors from token endpoint errors

| Where | Example error | What to fix |
| --- | --- | --- |
| Device authorization endpoint | `invalid_client` | Invalid client authentication/registration |
| Device authorization endpoint | `unauthorized_client` | Client is not permitted to use Device Grant per AS policy |
| Device authorization endpoint | `invalid_scope` | Scope outside allowlist or invalid |
| Device authorization endpoint | HTTP 429/5xx | Rate limit/AS outage; back off, do not flood |
| Token endpoint | `authorization_pending` | Wait for user; poll at interval |
| Token endpoint | `slow_down` | Increase interval by at least 5s |
| Token endpoint | `access_denied` | Stop, user did not approve |
| Token endpoint | `expired_token` | Stop, initiate new transaction if needed |
| Resource server | `invalid_token` | AT has wrong issuer/audience/expiry/signature/introspection |
| Resource server | `insufficient_scope` | AT lacks sufficient scope; AS policy/consent |

Do not call `/device_authorization` again just because the token endpoint returned `authorization_pending`. The two endpoints have different roles; **the polling loop only calls the token endpoint** with the received `device_code`.

## 15. Protecting access tokens, refresh tokens, and permissions after user approval

Once the Device Grant completes, the AS may issue:

- **Access token (AT):** credential sent to the **resource server**, typically short-lived; JWT or opaque is a choice of the AS/RS.
- **Refresh token (RT):** credential sent to the **token endpoint** if the AS allows the client to receive an RT to obtain new ATs. For devices with weak storage or high theft risk, the AS may **omit RT issuance** or require rotation/sender constraint and an absolute lifetime.
- **ID token** when OIDC is used and the profile issues an ID token: the client validates the OIDC authentication assertion and does not use the ID token in place of an AT at the RS.

### 15.1. Do not mix code/token types

| Value | Valid recipient | When it becomes invalid | Must not be used as |
| --- | --- | --- | --- |
| `user_code` | AS verification page | Device transaction expires/is processed per policy | Bearer AT, refresh token, password |
| `device_code` | AS token endpoint | Transaction expires/is consumed/revoked | Authorization header to RS or publicly displayed code |
| `access_token` | Resource server matching audience | `exp`, revocation, or RS policy | Credential sent to device authorization endpoint |
| `refresh_token` | AS token endpoint | Expiry, rotation, revocation, or binding policy | AT calling a resource API |
| `id_token` (OIDC) | OIDC client matching audience | OIDC token claims/session policy | OAuth access token at an API |

An issued access token can still be leaked at **the endpoint**, even when every device authorization and token polling request properly used TLS. Short TTLs shrink the replay window; DPoP/mTLS-bound ATs, if supported, reduce the value of a copied token string without the key. However, they **do not** replace `aud`, scope, and object ACLs.

### 15.2. Lost TV and logout

If Alice loses her device:

1. The application/AS must support **revoking that device's session/RT/grant** per scope policy, rather than revoking all of Alice's devices by default.
2. Delete local credentials on logout if the device is still accessible; do not assume local deletion invalidates a previously stolen copy of the RT.
3. For offline-verified JWT ATs, unexpired ATs may continue to be accepted if the RS has no revocation state; set a logout SLA based on risk.
4. For opaque ATs via introspection, the AS can return `active=false`; `active=true` caching at the RS can introduce revocation delay.
5. Device enrollment/remote wipe or attestation, if required, are **separate device-management mechanisms** and do not arise automatically from RFC 8628.

### 15.3. Refresh token rotation differs from device authorization

A Device Authorization transaction enables **initial token issuance**:

~~~text
Device request -> user approve -> device_code -> AT-1 (+ RT-1 if issued)
~~~

Afterward, if the AS issues an RT and uses rotation:

~~~text
RT-1 --refresh--> AT-2 + RT-2
RT-2 --refresh--> AT-3 + RT-3
~~~

Do not force the TV to display `user_code` again on **every AT refresh** while the grant/RT remains valid under policy. Conversely, if the RT is revoked/expired, the client must not self-mint an AT; it must execute a new authorization flow, potentially again via the device authorization endpoint.

### 15.4. Client credentials are not a way to bypass user consent

Some TV vendors have a backend with app-only service credentials. That backend can perform independent system tasks with service permissions, but **must not** use powerful client credentials to read Alice's library when Alice has not authorized it. If sensitive operations are performed **on behalf of Alice**, the AS/RS must preserve clear user grant/subject/actor semantics to avoid **confused deputy**.

## 16. Functional and security test matrix (45 cases)

The test suite should use a **dedicated test AS/IdP**, multiple client registrations, simulated browser/device, token endpoint, and at least one mock RS. It should control the clock, transaction state, and barriers between requests to catch races. Never put production codes or tokens in test/CI logs.

| ID | Case | Expected result |
| --- | --- | --- |
| D01 | Public client registered for Device Grant POSTs valid `client_id` | AS returns 200 response with required fields |
| D02 | Request uses `application/json` instead of form encoding when AS does not support extension | Reject or report contract error; do not silently parse arbitrarily |
| D03 | Missing `client_id` | Reject device authorization request |
| D04 | Unregistered `client_id` | Reject; do not issue codes |
| D05 | Client exists but is not permitted Device Grant | Reject with `unauthorized_client` or appropriate error |
| D06 | Confidential client lacks valid authentication | Reject with `invalid_client` |
| D07 | Public client has no client secret but registration permits it | Can initiate with `client_id`, does not demand a fake secret |
| D08 | Request `scope=media.admin` outside allowlist | AS rejects or applies scope policy, does not grant unauthorized permissions |
| D09 | Valid scope request before user approval | Response contains only codes/URI, **no AT/RT** |
| D10 | Response missing `device_code` | Client rejects invalid response |
| D11 | Response missing `user_code` | Client rejects |
| D12 | Response missing `verification_uri` | Client rejects |
| D13 | Response missing `expires_in` or value 0/negative/wrong type | Client rejects |
| D14 | Response omits `interval` | Client uses default **5 seconds** |
| D15 | Response has `interval=10` | Client waits at least 10 seconds between polls |
| D16 | Response has valid `verification_uri_complete` | Client can generate QR, still displays code/confirmation UX |
| D17 | Verification URI uses HTTP or untrusted host | Client does not encourage opening/does not display as trusted URI |
| D18 | Device code generated by CSPRNG with sufficient entropy and no active collision | AS stores mapping properly, avoids predictable handles |
| D19 | Two concurrent transactions for one client | Separate codes and states, no overwrite |
| D20 | AS receives code-generation requests exceeding quota | Rate limit/backoff; no storage exhaustion |
| D21 | Wrong or bulk-guessed user codes at verification URI | Throttle/rate limit/anti-enumeration |
| D22 | Valid but expired user code | Do not approve or issue tokens |
| D23 | User logs in on browser but has not selected approve | Token endpoint still returns `authorization_pending` |
| D24 | User enters valid code then Denies | Token endpoint returns `access_denied`; no token issued |
| D25 | User approves, scope permitted by policy | Token endpoint can issue AT with proper scope/audience |
| D26 | User approves scope but lacks object/tenant permission | RS denies unauthorized object access |
| D27 | Device polls before user completes | AS returns `authorization_pending`, issues no token |
| D28 | Device polls faster than `interval` | AS returns `slow_down` or appropriate rate response |
| D29 | After `slow_down`, client increases by at least 5 seconds | Proper polling rate, does not continue flooding |
| D30 | Device polls after `expired_token` | Client stops, does not retry same code indefinitely |
| D31 | Device code belongs to client A but token request comes from client B | AS rejects binding mismatch |
| D32 | Token request uses `user_code` instead of `device_code` | AS rejects |
| D33 | Two concurrent polls when APPROVED | **At most one successful issuance** per state/AS contract |
| D34 | Token endpoint success response lost after AS commit | Do not mint a second AT via uncontrolled replay |
| D35 | One node handles device request, another handles verification/poll | Transaction state consistent across cluster |
| D36 | Device code leaked, attacker tries polling from wrong client | Blocked by client binding; abnormal activity detected |
| D37 | Attacker has device_code and public client_id, user approves | Threat model test proving code secrecy alone is critical; protect code |
| D38 | Attacker gives victim a foreign device's user_code | Verification UI displays client/device and requires explicit approval |
| D39 | User scans QR with prefilled code | No auto-consent solely from GET/QR, still confirms grant |
| D40 | JWKS/introspection TLS fails when TV calls API | RS does not accept unverified AT |
| D41 | Token with `aud=media-api` sent to payments API | Payments rejects wrong audience |
| D42 | TV refresh token revoked while AT is still unexpired | RS enforces actual TTL/revocation SLA, does not falsely assume instant block |
| D43 | Client mistakes ID token/device_code for bearer access token | RS rejects wrong token purpose |
| D44 | Device client automatically follows /token redirect to unknown host | Does not forward code/secret to untrusted host |
| D45 | Gateway/tracing enabled logging form `device_code` or AT | Redaction test catches it; no raw credentials in logs |

### 16.1. Positive and negative tests must verify the true cause

If test D31 is rejected because **the device code expired**, you cannot conclude the AS is checking **cross-client binding**. Create two fresh transactions under identical time, scope, and grant conditions, differing only by client ID:

~~~text
Client A initiates code-A.
Client A polls code-A before approval -> authorization_pending.
Client B polls code-A                -> rejected for binding mismatch.
Alice approves code-A.
Client A polls code-A                -> can receive valid tokens.
~~~

Similarly when testing RS audience: there must be at least **one** valid AT accepted at the target API, and a similar AT with another API's `aud` rejected. If both requests fail due to a wrong JWKS URL, audience validation has not been proven.

### 16.2. Testing interval boundaries with a fake clock

Do not use real multi-minute `Thread.sleep` calls in tests. Use a fake scheduler/clock to simulate:

~~~text
T0:      AS returns expires_in=900, interval=5.
T0+4s:   Client does NOT send poll.
T0+5s:   Poll #1, AS returns authorization_pending.
T0+10s:  Poll #2, AS returns slow_down.
T0+19s:  Client does NOT send poll (interval now >=10s).
T0+20s:  Poll #3.
T0+900s: Transaction expires, no further polls.
~~~

This is an ideal timeline; scheduler tests may add **positive** jitter or latency, but must never shorten the minimum interval. Test consecutive `slow_down` responses to ensure the interval does not reset to 5 seconds after each `authorization_pending`.

### 16.3. Testing races with a barrier

Create an APPROVED transaction, then pause two token requests right before the consume operation:

~~~text
Thread A: lookup APPROVED, wait barrier
Thread B: lookup APPROVED, wait barrier
Release barrier:
    only one atomic compare-and-consume succeeds
    the other receives a non-success response
Assert: number of issued grants/access tokens does not exceed policy
~~~

Do not rely solely on a `synchronized` lock within one test JVM to simulate a multi-node AS. Test against the same database/Redis/state store that production will use. If the winner's response is lost, ensure it does not cause the loser to mint a second token.

## 17. Three operational incidents to handle

### Scenario A: TV shows QR but user is tricked into approving a strange device

Alice receives a message "Sign in to TV with code X". Alice is at home and **did not start a flow on any TV**, yet she sees the real `auth.example.test` page and enters the code. The page displays client "Unknown Device", but Alice clicks Approve following the attacker's instructions.

**Issue:** This is **device authorization phishing**. A genuine website and valid TLS do not mean Alice initiated the transaction. The attacker can hold `device_code` and obtain an AT once the user approves.

**Resolution:** Verification UI clearly shows client, device, scope, and a warning "only allow if you just started signing in on your own device", requires interactive confirmation, rate-limits codes, and uses risk-based MFA when appropriate. Users should cross-check the code on the real TV; never approve just because a code was sent via chat.

### Scenario B: 50,000 devices polling every second

A buggy firmware release calls `POST /token` every 200 ms upon receiving `authorization_pending`. The token endpoint is overloaded, user verification slows down, and other clients cannot sign in either.

**Issue:** The device client violates `interval` and does not increase the interval on `slow_down`. This is a **polling policy** bug, not a reason to increase JWT TTL or drop AS authentication.

**Resolution:** Clients use a scheduler with one poller per transaction, minimum spacing from `interval` or 5 seconds, `slow_down` adding at least 5 seconds, backoff on network errors, and stopping after expiry. The AS enforces per-client/transaction rate limits, monitors pending/slow_down ratios, and enforces quotas on device authorization requests.

### Scenario C: User approves but TV never gets a token

Alice confirms on the activation page and sees "Success", yet the TV still shows waiting. Two AS service instances use inconsistent storage: the node handling verification writes APPROVED to RAM, while the node handling token polling only sees PENDING. When the transaction expires, the TV fails.

**Issue:** Endpoints deployed as three independent services fail to share transaction state properly. User approval cannot substitute for **token endpoint binding**.

**Resolution:** Shared consistent transaction state, atomic state transitions, expiry, and multi-node verified device/user code mappings; measure latency from user approval to token issuance, with monitoring and safe retry on AS outages. Do not "fix" this by delivering the AT directly from the verification page to the TV via QR/URL.

## 18. Pre-production checklist

### 18.1. Transaction initiation

1. **Right flow:** Is the device genuinely browser/input-constrained? If an external browser is available, was Authorization Code + PKCE evaluated?
2. **Right issuer:** Are trusted `device_authorization_endpoint` and `token_endpoint` taken from approved metadata/config over HTTPS with cert/hostname validation?
3. **Right client:** Does the AS verify `client_id`, registered grant type, client auth if confidential, and scope/resource allowlist?
4. **Right request:** HTTP POST `application/x-www-form-urlencoded` UTF-8, `client_id` required, `scope` optional?
5. **Right response:** `device_code`, `user_code`, `verification_uri`, `expires_in` required; `interval` optional defaulting to 5 seconds?
6. **Secret code:** Is `device_code` high-entropy, excluded from UI/QR/logs, bound to client and expiry; is `user_code` easy to enter yet rate-limited?

### 18.2. User verification and polling

7. **User page:** Does the browser hit the real AS with clear login/MFA/consent, exact client/device/scopes, and no auto-approve from URL?
8. **QR:** Does `verification_uri_complete` contain only user-facing info without `device_code`; does the user still verify the session?
9. **Polling:** Polls only the token endpoint with exact grant type and device_code, never sending user_code as a token credential?
10. **Interval:** Never faster than `interval`, defaulting to 5 seconds if absent; `slow_down` adds at least 5 seconds?
11. **Stop conditions:** Do `access_denied`, `expired_token`, user cancellation, local expiry, and success all terminate polling?
12. **AS cluster:** Are pending/approved/denied/expired/consumed states and expiry consistent across nodes, with atomic single-winner issuance?
13. **Errors:** Do timeout/5xx have backoff without retry storms; do unknown outcomes avoid policy-violating duplicate token issuance?

### 18.3. After token issuance

14. **Purpose-built tokens:** Only AT sent to RS, RT used at token endpoint, ID token used by OIDC client; device/user codes never used to call APIs?
15. **RS verification:** JWT/JWKS or opaque introspection from trusted AS, checking `iss`, `aud`, `exp`, scope, tenant, and object-level ACL?
16. **Lifecycle:** Short risk-based AT TTL, RT rotation/sender constraint/expiry/revocation if RT is issued?
17. **Lost device:** Mechanism to revoke device sessions/grants and handle unexpired ATs per SLA?
18. **Logging:** Are device codes, AT/RT/client secrets, and login cookies excluded from logs/traces/debug output?
19. **Abuse defense:** Rate limits on device authorization/user-code entry/token polling; detection of device-code phishing and anomalies?
20. **Tests:** Positive/negative cases, fake clock, multi-AS issuer, multi-node state, races, and quota/incident-response drills?

## 19. Self-check questions

**Question 1. Does the device authorization endpoint return an access token?**

No. This endpoint creates the transaction and returns `device_code`, `user_code`, `verification_uri`, `expires_in`, and optional `interval`. Tokens are issued **only after approval and valid grant checks** at the token endpoint.

**Question 2. How do `device_code` and `user_code` differ?**

`device_code` is the secret credential the device sends to the token endpoint to poll. `user_code` is the easy-to-enter code for the user to identify the transaction at the verification URI. Never display `device_code` to the user and never use `user_code` in place of an access token.

**Question 3. If the response omits `interval`, how often does the device poll?**

Default **5 seconds** per RFC 8628. If `slow_down` is received, increase the interval by at least **5 more seconds** for subsequent polls.

**Question 4. Why does `authorization_pending` occur even after the user sees the login screen?**

Merely **displaying** the login page does not mean the user has authenticated and approved. The AS keeps the transaction pending until verification/consent and policy checks complete.

**Question 5. Can a user scan a QR code from a stranger and approve because it is the real AS page?**

They should not. This is a device-code phishing path: an attacker can create a transaction and give the code to the user to obtain an AT on the attacker's device. Users should only approve sessions they initiated themselves, after verifying client/device/scopes.

**Question 6. Does the Device Authorization Grant replace Authorization Code + PKCE for all mobile apps?**

No. Native mobile apps with an external browser typically fit Authorization Code + PKCE. The Device Grant is meant for input-constrained/browserless devices where the user is on a separate device.

**Question 7. Once the user approves, can the AS let the same `device_code` receive multiple tokens from two concurrent polls?**

It should not. The AS must enforce state and atomic consume/issuance to prevent duplicate redemption/races. Repeated polling while pending is normal, but approved redemption must follow single-use policy.

**Question 8. The TV receives a validly signed JWT access token from the AS; does the API still need to check `aud`?**

Yes. A valid JWT from the issuer differs from a token **intended for that specific resource API**. The RS must check expected audience, scope, time, and object/tenant permissions.

**Question 9. Does logging out on the TV immediately invalidate all previously copied bearer ATs?**

Not by default. Revoking the RT/grant prevents getting new ATs, while offline-verified JWT ATs may still be accepted until `exp` if the RS has no revocation state. Practical revocation mechanisms and SLAs are needed.

**Question 10. Does the device flow use `grant_type=client_credentials` when polling?**

No. The token endpoint uses `urn:ietf:params:oauth:grant-type:device_code` and `device_code`. Client credentials is a different grant for a service acting under its own authority, not representing a user who just approved a device.

**Question 11. If the token endpoint times out after user approval, should we launch 10 concurrent pollers to get the token faster?**

No. Respect interval/backoff and avoid concurrency; the AS may have consumed the code even if the response was lost. Multiple pollers cause races, unnecessary load, and cannot bypass issuance policy.

**Question 12. Is `verification_uri_complete` always required or safe for auto-approval?**

No. It is an **optional** field that passes the code via QR/link; the AS still must display details and require an explicit authorization decision, never auto-approving solely because the user opened the link.

## 20. Standard reference materials

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): device authorization endpoint, request/response fields, user verification, polling/errors, and security considerations.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, token endpoint, client authentication, scopes, and access/refresh tokens.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery metadata and issuer/endpoints.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh tokens, replay mitigation, scopes, and OAuth security BCP.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting access tokens to RS and bearer token risks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token claims, issuer, audience, expiry.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque access-token validation and credential revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for a resource/audience when AS supports it.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens when replay reduction is needed.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid` scope, ID token, and client authentication.
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html): device authorization/verification/token endpoints and customization.
- [Spring Authorization Server — Core Model Components](https://docs.spring.io/spring-authorization-server/reference/core-model-components.html): registered client, grant types, token/authorization settings.
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): validating access tokens at the API.

**Key takeaway:** **The device authorization endpoint only initiates an authorization transaction for an input/browser-constrained device.** It accepts `client_id` and optional `scope` via HTTPS form POST, returning a **secret** `device_code`, a **user-entered** `user_code`, `verification_uri`, `expires_in`, and optional `interval`/`verification_uri_complete`. The user authenticates/consents **at the AS via a second device**, while the device **polls the token endpoint at the proper interval** and increases it by at least 5 seconds after `slow_down`. Only after the AS verifies the client, code, expiry, user, scope/audience, and consumed state does the token endpoint issue an AT. Real-world security also requires defense against device-code phishing, rate limiting, credential protection, atomic issuance, refresh-token lifecycle management, and issuer/audience/scope/ACL validation at the resource server.
