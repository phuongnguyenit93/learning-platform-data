# Token request after approval

A smart TV app just displayed: "Visit the activation page on your phone and enter the code." The user signed in on their phone, verified the app name, and clicked **Allow**. However, the TV still shows "Waiting for confirmation." What must happen for the TV to actually receive an access token?

In the **OAuth 2.0 Device Authorization Grant** (RFC 8628), **approval on the second device does not push tokens directly to the TV**. After the user approves, **the device client still sends a token request to the token endpoint** with its previously issued `device_code`. The authorization server (AS) verifies that the transaction **is approved, unexpired, belongs to the exact OAuth client, and has not been consumed**, and only then issues an access token. The post-approval request **has the exact same structure** as the polling requests sent before approval; **there is no `approved=true` parameter or new authorization code**.

This is the **"Token request after approval"** lesson in the **Device authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It situates exchanging `device_code` for tokens within the trust model, token lifecycle, and access controls: JWT/opaque access tokens, refresh tokens, scope, audience, claims, storage, revocation, token theft, and replay. The focus is on **exactly what the client and AS must do from the moment of approval to token usage**, rather than repeating the full flow at a high level.

**After this lesson, you will be able to:**

- Write the exact HTTP `POST` to the token endpoint per RFC 8628, distinguishing `device_code`, `user_code`, and `client_id`.
- Explain why the client **keeps polling**, why approval is not a token response, and how to handle terminal states.
- Identify **the conditions the AS must verify before issuing tokens**: client binding, lifetime, consent/policy, scope/resource, and replay.
- Read the token response accurately, including `access_token`, `token_type`, `expires_in`, `scope`, and optional refresh token.
- Design polling with `interval`, `slow_down`, timeouts, backoff, cancellation, and concurrency.
- Handle lost HTTP responses after the AS has consumed the device code **without issuing tokens twice** or retrying infinitely.
- Connect the newly issued access token to JWT/opaque verification at the resource server, audience/scope scoping, and secure storage.
- Write integration tests, negative tests, and incident runbooks for TV/CLI/native devices.

## 1. What exactly does "after approval" mean?

In the Device Authorization Grant, the device needing access typically **lacks a browser or convenient input**. The AS issues two codes:

1. **`user_code`:** a short code displayed for the user to enter at the AS's `verification_uri` using a phone/laptop browser.
2. **`device_code`:** a high-entropy code held by **the device client**, used as a temporary credential at the token endpoint.

The user enters the user code, authenticates, and approves on the AS page. This step transitions **the AS-side transaction state** to **approved**; it does not automatically open a channel pushing tokens back to the TV.

Distinct moments:

| Point in time | AS-side transaction state | What does the device know? |
| --- | --- | --- |
| AS just issued device/user codes | Pending, no decision yet | Has codes to display and poll |
| Client polls before user decides | Pending | Receives `authorization_pending` |
| User just clicked Allow in browser | Approved, not necessarily redeemed yet | Client may **not know yet** until its next poll |
| Client sends a valid token request after approval | Approved and code unexpired | AS issues tokens if all checks pass |
| AS completes issuance and consumes code | Consumed/completed | Client receives tokens if HTTP response arrives |
| User denies or code expires | Denied/expired | Client gets terminal error or hits local deadline |

**Approval is necessary, not sufficient.** The AS must evaluate client identity, device-code binding, expiry, grant, scope/resource, and active policies right at the token request.

### 1.1. Device authorization is not an Authorization Code callback

The device flow **does not** deliver an authorization code via a redirect URI back to the TV like the Authorization Code flow. The TV **receives no `code` and `state` from a browser callback** per RFC 8628; it keeps polling with `device_code`.

Quick distinction:

| Flow | After user approves | How does the client obtain tokens? |
| --- | --- | --- |
| Authorization Code + PKCE | Browser redirects back to client with authorization `code` and `state` | Client checks callback then `POST /token` with `code` and `code_verifier` |
| **Device Authorization Grant** | AS marks device transaction approved | Client `POST /token` with **`device_code`**, using dedicated grant type |
| Client Credentials | No per-request user approval | Workload authenticates itself with AS, requesting tokens for client identity |

Never tack `code_verifier`, `redirect_uri`, or `authorization_code` onto a device token request and claim RFC 8628 requires them.

## 2. Context before sending the token request

To understand the post-approval step, suppose a **public OAuth client** named `tv-library` called the device authorization endpoint:

```http
POST /oauth2/device_authorization HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=tv-library&scope=library.read%20playback.start
```

The AS returned:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "device_code": "dvc_P4Qv57xeF2R9m0-example-secret",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://login.example.com/activate",
  "verification_uri_complete": "https://login.example.com/activate?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

These are **illustrative fake values**, not usable on any real system. `verification_uri_complete` is **optional**; if omitted, the client still displays the verification URI and user code normally.

The client retains:

- `device_code` — temporary secret sent to the **token endpoint**.
- Registered `client_id`, plus client authentication details if the client is genuinely confidential.
- **Deadline** based on `expires_in`; the AS remains authoritative on code validity.
- **Polling interval** from `interval`, or 5 seconds by default if omitted by the AS.
- Requested scopes/resources and trusted AS identity for interpreting the token response later.

The client **does not hold the user's password/OTP**, and does not expect the secondary browser to pass a JWT or access token directly to the TV.

## 3. Path of approval and token request

```mermaid
sequenceDiagram
    participant TV as Device client / TV
    participant AS as Authorization server
    participant PHONE as Phone Browser
    participant USER as User
    participant RS as Library resource server
    TV->>AS: POST /device_authorization (client_id, scope)
    AS-->>TV: device_code, user_code, verification_uri, expires_in, interval
    TV-->>USER: Display verification_uri and user_code
    TV->>AS: POST /token (device_code, grant_type, client_id)
    AS-->>TV: 400 authorization_pending
    USER->>PHONE: Open real AS verification_uri
    PHONE->>AS: Sign in, enter user_code
    AS-->>PHONE: Show requesting client/device/scopes
    USER->>PHONE: Approve
    PHONE->>AS: Confirm agreement for transaction
    AS->>AS: PENDING -> APPROVED; do not issue access token to TV yet
    Note over TV,AS: Wait at least interval before next token request
    TV->>AS: POST /token as before, with same device_code
    AS->>AS: Verify client, expiry, APPROVED, consent, one-time use
    AS-->>TV: 200 access_token, token_type, expires_in, scope if needed
    TV->>TV: Stop polling, store tokens per threat model
    TV->>RS: GET /library/me + Authorization Bearer access_token
    RS->>RS: Check issuer/audience/scope/object policy
    RS-->>TV: Permitted data
```

Decisive point: **the client has no separate "post-approval" token-request API.** The difference lies in **the transaction state persisted on the AS** when the request arrives.

### 3.1. Trust boundaries

- **Phone browser ↔ AS:** user authenticates and approves. Browser does not pass access tokens to the TV.
- **TV ↔ AS/token endpoint:** device client holds device code, uses HTTPS, and obeys interval/expiry.
- **AS ↔ transaction store:** code state, client, approved subject, scopes, resource, and consumed flag must be managed reliably.
- **TV ↔ resource server:** TV sends only the **API-matched access token**, never `user_code` or `device_code`.
- **Resource server ↔ policy:** API validates access token and data permissions; never grant access just because the TV showed "Signed in".

## 4. HTTP token request after the user approves

RFC 8628 §§3.4/3.5 use the standard OAuth 2.0 token endpoint. The client sends **`application/x-www-form-urlencoded`** over HTTPS:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=dvc_P4Qv57xeF2R9m0-example-secret&client_id=tv-library
```

| Parameter | Role | Rule |
| --- | --- | --- |
| **`grant_type`** | Identifies Device Authorization Grant | Exact value **`urn:ietf:params:oauth:grant-type:device_code`** |
| **`device_code`** | Credential for the initiated transaction | Taken from device authorization response, never from user code |
| **`client_id`** | Unauthenticated public client identifier | **Required when client does not authenticate** with AS, and must match binding |
| **Client authentication** | Proves confidential client identity if applicable | Per registration; never replaced by self-asserted client ID |

**Form URL encoding:** the URN string is encoded in the request as `urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code`. The AS URL-decodes the form and compares the raw grant type value. Never place unencoded URNs in disallowed HTTP positions, and never move `device_code` into the URL query string.

### 4.1. Things that do not belong in this token request

- **Never send `user_code`** — that is used on the AS verification UI.
- **Never send `verification_uri`** — the client does not report which URL the user opened.
- **Never send the resource owner's username/password/OTP** — the user already authenticated in the secondary browser.
- **Never send `approved=true` or `consent=yes`** — the client cannot self-declare user consent.
- **Never send an authorization `code` or `redirect_uri` from the Authorization Code flow** unless the AS supports a documented custom extension.
- **Never send a refresh token as `device_code`** — those are two distinct grant types.

If the code or grant type is wrong, the AS must **reject**, never guessing a "close enough" request is valid because the user previously approved.

### 4.2. Distinguishing public clients and confidential clients

TVs/mobile apps/CLIs distributed to end users are typically **public clients**: `client_id` **is not a secret**. If firmware contains a shared client secret, an attacker can extract it; that does not turn the app into a confidential client.

If a backend or dedicated appliance is registered with the AS as a **confidential client** and can protect credentials, the token request must authenticate the client via its registered method, such as `private_key_jwt` or mTLS, where applicable. **Knowing the right `client_id` is insufficient** to replace client authentication.

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Authorization: Basic <encoded-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<device-code>
```

The example above illustrates only one **confidential client authentication** method. In practice, the AS must enforce the registered mechanism and check client/device code binding; never let the token endpoint accept the same transaction under a different client identity.

## 5. After approval, is the request different from when pending?

**No.** To the token endpoint, both requests carry the **same grant type, device code, and client identity**. Only **the AS-side transaction state** changed.

| Timing of token request | Example response | What does the client do? |
| --- | --- | --- |
| User hasn't finished auth/consent | `authorization_pending` | Wait `interval` and try again |
| Client asking too fast | `slow_down` | Increase interval by at least 5 seconds |
| User denied | `access_denied` | Stop, never convert to approval |
| Code expired | `expired_token` | Stop, discard old code |
| User agreed, code unexpired, client valid | **HTTP 200 + token response** | Stop polling, store/validate tokens |
| Code already consumed/invalidly redeemed | OAuth error per AS policy | Never receive tokens again from old code |

### 5.1. Why must polling continue?

RFC 8628 does not require the AS to have a push connection to the device. A TV may sit behind a private network with no open inbound ports and no browser callback. The client polls itself, avoiding needing the AS to reach into the device.

**Proper UI behavior:** after the user clicks Allow on the phone, the TV may still show "Waiting" **until the next valid poll**. This does not mean approval failed. The UX should show a neutral status and avoid triggering extra parallel polls if the user taps a "Done" button.

### 5.2. There is no "approval token" passed via user code

`user_code` helps the AS look up the pending transaction for the user to approve. The client never exchanges `user_code` for tokens. A custom flow inventing "send user code to `/token`" in place of `device_code` breaks the entropy and client-binding properties of RFC 8628.

## 6. How does the authorization server decide whether to issue tokens?

A sound AS backend stores a device authorization transaction record, for example:

```text
DeviceGrantTransaction {
    transaction_id: internal-id,
    device_code_digest: protected-digest,
    user_code_lookup_key: protected-lookup-value,
    registered_client_id: tv-library,
    requested_scopes: ["library.read", "playback.start"],
    granted_scopes: ["library.read"],
    requested_resource: "https://api.example.com/library",
    expected_client_authentication: public-or-method,
    created_at: ...,
    expires_at: ...,
    min_poll_interval: 5,
    state: PENDING | APPROVED | DENIED | EXPIRED | CONSUMED,
    approved_subject: null | trusted-user-42,
    approved_at: null | timestamp,
    consumed_at: null | timestamp
}
```

This is an **illustrative data model**, not an RFC-mandated schema. Digest/HMAC/lookup storage must protect the high-entropy device code; since the token endpoint looks up transactions by device code, the design needs efficient lookup while preventing code leaks from DB/logs.

### 6.1. Minimum conditions to check

Before issuing tokens, the AS must verify per profile/policy:

1. **Valid HTTP request:** POST, form body, exact grant type, non-empty/bounded device code, valid client context.
2. **Client identity:** client is registered; public client's `client_id` matches the issued code; if confidential, client authentication succeeded.
3. **Device-code binding:** code is genuine, belongs to the exact client and authorization transaction, and was not swapped with a user code.
4. **Lifetime:** code has not expired, transaction is not cancelled/used.
5. **Approval:** AS holds a valid approval decision from an authenticated user; never rely on a client-claimed `approved` parameter.
6. **Policy/consent:** scopes/resources are approved and the client remains eligible to receive tokens under policy.
7. **Token grant properties:** subject/actor, token audience, TTL, token type, and claims are derived from trusted sources.
8. **One-time consumption:** issuance and marking the code used are coordinated **atomically/consistently**, even under concurrent requests.
9. **Audit:** record required metadata without storing raw tokens or raw device codes in logs.

**Approval must not become an "open ticket" letting the client self-request arbitrary scopes.** The token endpoint must issue **permissions allowed by the AS**, never taking a new scope list injected in the client's final form after user agreement.

### 6.2. AS-side transaction state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: Issue device/user code
    PENDING --> PENDING: Token poll => authorization_pending
    PENDING --> APPROVED: User authenticates + consent succeeds
    PENDING --> DENIED: User denies / policy denies
    PENDING --> EXPIRED: Time limit reached
    APPROVED --> CONSUMED: Valid token request => issue tokens
    APPROVED --> EXPIRED: Code expires before redemption
    DENIED --> [*]
    EXPIRED --> [*]
    CONSUMED --> [*]
```

This is a conceptual state machine. `APPROVED` state does not keep the code alive forever: **if it expires before the TV polls**, the AS must not issue tokens for an invalid code merely because the user clicked Allow earlier.

### 6.3. Issuing tokens once or multiple times?

The AS must prevent **reuse/races**: two token requests carrying the same approved device code must never let **both** consume the transaction and receive tokens outside policy. Use transaction locking, compare-and-swap on state/version, atomic DB updates, or an equivalent mechanism.

```text
BEGIN TRANSACTION
  grant = loadDeviceGrantForUpdate(device_code_digest)
  require grant.status == APPROVED
  require grant.expires_at > now
  require grant.client_id == verified_client_id
  require grant.consumed_at == null
  issue_or_reserve_authorization_result_under_policy()
  mark grant.consumed_at = now
  mark grant.status = CONSUMED
COMMIT
return success token response
```

This is **transactional pseudocode**: in real systems, issuing JWT/opaque tokens and committing state must be engineered against lost results, duplicate responses, and races. Never naively call a remote issuer while holding a DB lock indefinitely. What must hold is **once-only semantics** and consistent error recovery.

## 7. Successful token response: HTTP 200 is not everything

After approval, the AS can return an OAuth 2.0 token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<access-token-for-library-api>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "library.read",
  "refresh_token": "<optional-refresh-token>"
}
```

Per RFC 6749, `access_token` and `token_type` are mandatory fields of a **successful OAuth access token response**, `expires_in` is recommended, and `refresh_token` is optional per grant/provider policy. In RFC 8628, the AS may issue a refresh token if policy allows; **never assume a refresh token is always present**.

### 7.1. Meaning of each field

| Field | What the client must understand | What must NOT be inferred |
| --- | --- | --- |
| `access_token` | Credential presented to the appropriate resource server | Can be used forever or with every API |
| `token_type` | Token usage scheme, e.g., Bearer | That the token is necessarily a JWT |
| `expires_in` | Access token lifetime **in seconds** from response | That it is the device code's deadline; the two lifetimes differ |
| `scope` | **Granted scope** per AS; required if different from requested scope | That the client got every scope it requested |
| `refresh_token` | Optional credential used at AS/token endpoint to get new access tokens | Can be sent to APIs or lives forever |
| `id_token` if present per OIDC extension | For OIDC client to verify authentication outcome per profile | Can be used as an OAuth access token |

**Important:** `device_authorization.expires_in=600` and `token_response.expires_in=900` are not the same TTL. The first bounds **the authorization request transaction**; the second applies to **the newly issued access token**.

### 7.2. Requested vs. granted scopes

The TV initially requested:

```text
requested scopes = library.read playback.start
```

The AS granted only:

```text
granted scopes = library.read
```

Per RFC 6749 §5.1, **if the granted scope differs from the requested scope, the AS must include `scope` in the token response**. If identical, `scope` may be omitted. The client **must not assume** it still has `playback.start` when the AS only issued `library.read`; the resource server must rely on trusted tokens/introspection rather than client-declared scopes.

### 7.3. Access token is neither authorization code nor ID token

Never call every token a "JWT": `access_token` may be **opaque** (not client-decodable) or a signed JWT per profile. `token_type=Bearer` is only the **token usage scheme**; it does not specify format. An OIDC `id_token`, if issued by an OP under a supported device-flow extension/profile, is for the **OIDC client** to verify identity, not a credential for calling the Library API.

## 8. Receiving a successful response: steps on the device client

The client needs a **clear contract** for token responses and session setup:

1. **Immediately stop the transaction's polling loop**; schedule no further token requests with the same device code.
2. Safely parse JSON, requiring `access_token` and valid `token_type`; handle token endpoint errors per spec.
3. Verify the configured AS/token endpoint identity, TLS, and response schema; never accept tokens from endpoints outside the trust list.
4. Determine **granted scopes** per RFC/provider profile; if required privileges are missing, show read-only/limited UI or request a new grant per policy.
5. Store the access token in **memory/protected storage** matching the threat model; store optional refresh tokens in OS credential store/secure storage.
6. Delete/discard temporary transaction state: `device_code`, `user_code`, deadline/poll timers, and sensitive UI state.
7. Send the access token only to **the audience-matched resource server**, using the issued token usage scheme.
8. When the access token expires, use the refresh grant if available/valid, or restart device authorization on active user action.
9. Provide **logout/unlink/revoke** paths when the user changes devices, loses the device, or transfers ownership.

### 8.1. Do not trust every HTTP 200 JSON as a valid token response

A misconfigured proxy/API might return HTML/malformed JSON or HTTP 200 lacking `access_token`. The client must never create a session with default privileges. It must:

- Validate HTTP status, content type/syntax, and required fields.
- Reject empty token strings, unsupported `token_type`, or invalid `expires_in` if required by profile.
- Bind the response to **one pending transaction and a trusted token endpoint**.
- Prevent mixing transaction A's token result into UI/user session B.
- Avoid printing full responses in exception/debug logs.

If the token response is valid yet **lacks a scope**, never enable privileged UI/actions outside granted permissions. "Signed in" and "Granted all permissions" are two separate conclusions.

## 9. When continued polling still sees `authorization_pending`

Suppose the user approves at time T, yet the client polls at T-1 and receives:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_pending"
}
```

This is **normal** before approval finishes on the AS. The client must keep its interval and deadline:

- Do not immediately display "Sign-in failed".
- Do not fire a new request right away or busy-wait.
- Do not create a new device authorization transaction just because of an `authorization_pending`.
- Do not show `device_code` to the user; display only `user_code`/verification URI while pending.

**After approval**, if requests keep returning `authorization_pending` unusually long, investigate **transaction binding, replica/DB consistency, wrong AS environment, user-code collisions, clock/expiry, and network lag**. Still, the client must never assume "already approved, grant temporary access" — it must wait for **the AS to actually issue tokens**.

## 10. Polling interval, `slow_down`, and network errors

RFC 8628 requires clients to **respect the minimum spacing** between token requests. When the AS omits `interval`, **default to 5 seconds**.

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "error": "slow_down"
}
```

On `slow_down`, the client must **increase the polling interval by at least 5 seconds for the next poll and all following polls**:

| Attempt | Server response | Next minimum spacing |
| --- | --- | --- |
| After device authorization | `interval=5` | 5 seconds |
| Token request #1 | `authorization_pending` | At least 5 seconds |
| Token request #2 | `slow_down` | At least 10 seconds |
| Token request #3 | `slow_down` | At least 15 seconds |
| Token request #4 | Success | Stop, no more polling |

**Never drop back to 5 seconds** if the next response is `authorization_pending` again; the increased interval stays in effect for the transaction after `slow_down`.

### 10.1. When the token endpoint times out or returns HTTP 5xx

A timeout is not `access_denied`. The client must:

1. **Reduce polling frequency** on connection timeouts — RFC 8628 recommends backoff, such as exponential backoff.
2. Never retry immediately in an unbounded loop.
3. Keep the **device code deadline**, never extending it because the AS is erroring.
4. Distinguish **terminal** HTTP/OAuth errors from transient transport failures.
5. Never treat HTTP 5xx as a sign of approval.
6. If a success response was lost after the AS consumed the code, never assume retries will re-issue tokens.

Once the deadline expires, stop; guide the user to start a new transaction if desired. Practical retry policies also need rate limits, jitter/timeouts, and operational caps.

### 10.2. Suggested client state machine

```mermaid
stateDiagram-v2
    [*] --> Waiting: Device authorization response
    Waiting --> Polling: Interval elapsed and code unexpired
    Polling --> Waiting: authorization_pending
    Polling --> Waiting: slow_down, interval += >=5s
    Polling --> Waiting: transport timeout, backoff
    Polling --> Authorized: 200 and valid token response
    Polling --> Denied: access_denied
    Polling --> Expired: expired_token
    Polling --> Failed: Other terminal OAuth errors
    Waiting --> Expired: Deadline reached
    Waiting --> Cancelled: User cancels
    Authorized --> Cleanup: Save tokens and stop polling
    Denied --> Cleanup
    Expired --> Cleanup
    Failed --> Cleanup
    Cancelled --> Cleanup
    Cleanup --> [*]
```

## 11. Terminal token request errors after approval

Do not lump all HTTP 400s into "user hasn't agreed yet". RFC 8628 defines four signature error codes:

| OAuth error | Semantics | Client action |
| --- | --- | --- |
| **`authorization_pending`** | No final decision yet | Continue polling at interval |
| **`slow_down`** | Polling too fast / AS asks to slow down | Increase interval ≥5 seconds, continue |
| **`access_denied`** | User/AS denied request | **Stop**; never retry same code |
| **`expired_token`** | Device code expired | **Stop**, may start a new flow |
| `invalid_client` or `unauthorized_client` | Bad client auth/registration/flow | **Stop**, fix registration/credentials |
| `invalid_grant` or `invalid_request` | Invalid grant/code/request | Never loop infinitely with same code |

RFC 8628 requires **stopping polling for OAuth errors other than `authorization_pending` and `slow_down`**. On `expired_token` or `access_denied`, report clear status and never fake approval in UI.

### 11.1. Error payloads are not proof of access

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "expired_token"
}
```

Even if the user says they clicked Approve, the AS can still return `expired_token` because the code expired before a successful token request arrived. **Never issue tokens for expired codes**, and never tamper with client-side `expires_in` as a "fix".

### 11.2. Right HTTP status, wrong meaning

HTTP `200 OK` from the **device authorization endpoint** only means **device/user codes were issued**. HTTP `200 OK` from the **verification page** only means the user interacted with the page. Only a **successful token response from the token endpoint** grants an OAuth access token to the client.

## 12. Code approved, yet the token issuance response is lost

This is an especially important failure mode in the "after approval" step:

1. The AS receives a token request for `device_code=X` while in `APPROVED` state.
2. The AS issues tokens and marks code X consumed.
3. Before the HTTP response reaches the TV, the network drops or the device loses power.
4. The TV **has no tokens**, even though the AS may have completed issuance.
5. The TV retries code X. The AS may return a **terminal error** because the code is already used/no longer valid.

**You cannot assume "retrying the same device code is idempotent and will return the old token."** RFC 8628 defines no standard mechanism to retrieve a lost token response. An AS might implement a custom recovery mechanism, yet clients may rely only on **documented, tested contracts**.

### 12.1. Expected client behavior

- On network failure, apply backoff and bounded retries **while the transaction remains unexpired**.
- If a terminal/expired error arrives, **stop**; never request infinitely.
- Never fabricate an access token from `user_code` or show "signed in" without tokens.
- Guide the user to restart the Device Authorization Grant if needed, explaining the prior verification did not complete on the device.
- Clean up old request state and protect unused credentials.

### 12.2. Required AS behavior

The AS must guarantee **a device code cannot be redeemed multiple times outside policy**, execute issuance/consumption transactionally, and log metadata to investigate response loss. Replaying an old token, if ever supported via an extension, requires strict threat modeling against token disclosure/replay; **never implement it by default** just for "retry convenience".

## 13. Race condition: two pollers redeeming an approved device code together

A TV might spawn two HTTP loops because:

- The user taps an "I'm done" button multiple times.
- A UI component remounts or the app resumes.
- A network retry fires a parallel request.
- Another process reads the device code and races to redeem it.

```mermaid
sequenceDiagram
    participant P1 as Poller A
    participant P2 as Poller B
    participant AS as Authorization server
    P1->>AS: POST token(device_code=X)
    P2->>AS: POST token(device_code=X)
    AS->>AS: Atomic check: APPROVED & not consumed
    AS-->>P1: 200 access_token
    AS->>AS: X is CONSUMED
    AS-->>P2: Terminal error, no second issuance
```

The client needs a **single active poller** per transaction, one cancellation handle, and a mutex/single-flight or state machine preventing overlapping requests. The AS needs **atomic consume** to defeat real concurrency from either clients or attackers.

### 13.1. Do not confuse "one poller" with "one request"

Within a single transaction, the client is allowed to **send multiple token requests** while pending, spaced by `interval`. "Once" here means **one successful redemption/issuance** and one completed transaction, **not** banning valid repeated polling before approval.

### 13.2. User cancels right as the AS issues tokens

If the user clicks Cancel in UI just as the AS completes issuance, a race can occur:

- The client should cancel the request/poller and never treat the session as active if the workflow was already cancelled.
- If a token response already arrived and the user no longer wants the link, **delete the token and revoke/unlink** where possible, rather than merely hiding the UI.
- The AS may still have an issued grant/token; clean up the session per policy and observability.

## 14. Device-code theft right before and after approval

**Device code is a temporary secret**, unlike user code. If an attacker grabs the TV's device code while the transaction is unexpired, they can try redeeming it at the token endpoint.

### 14.1. Public clients: `client_id` is not proof of possession

Because a public client's `client_id` is public, the AS checking "matching client ID" **does not stop** an attacker holding the device code from sending a request with that client ID. What limits risk is keeping the **device code unpredictable and secret**, short TTLs, rate limiting, client binding, one-time use, and additional sender constraints if supported by the ecosystem.

Scenario:

1. TV receives `device_code=X` and starts polling.
2. Logs/debug endpoint leaks X.
3. User approves the legitimate TV.
4. Attacker holding X and the public client ID sends a token request before the TV.
5. If accepted by the AS, the attacker can steal the tokens or cause the TV's transaction to fail.

**Never treat phone approval as proof the tokens are guaranteed to reach the real physical device** if the design lets a copied device code be used by another public client instance. Keeping device codes confidential and preventing runtime theft is mandatory.

### 14.2. What does a confidential client improve?

If a client **genuinely protects** a private key/secret and the AS requires authentication, possessing the device code alone is normally **insufficient** for an attacker to redeem under the confidential client's identity. However, if the attacker compromises the client's runtime or credentials, the risk returns. **Never embed a shared secret in a public app and treat it as confidential.**

### 14.3. User code must not be used as a redemption secret

`user_code` is short for typing, has lower entropy than `device_code`, and can be shoulder-surfed from the screen. The AS must rate-limit user-code probing; the token endpoint **must not let `user_code` exchange for tokens**. A design allowing "send 8-char code to `/token` and get an access token" breaks the security model.

## 15. Approval phishing: user approves the wrong transaction

Another attack **does not require knowing the victim TV's device code**:

1. The attacker initiates a Device Authorization Grant for an OAuth client themselves and receives `user_code=ABCD-EFGH`.
2. The attacker messages the victim: "Visit the service's official activation page and enter this code to verify your account."
3. The victim opens **the real AS page**, signs in, and enters the attacker-supplied code.
4. If the victim approves, the AS issues tokens to **the client holding the attacker's device code**.

Therefore, **using the real AS domain alone does not stop device-code phishing**. When the user approves, the AS should display:

- The client/app requesting access.
- Requested scopes and resources.
- Device/session details, initiation time, and any risk warnings.
- A warning to approve **only a code displayed on a device the user is actively connecting**.
- A Deny button and a place to manage authorized devices/clients.

The AS must rate-limit user-code entry, block client name/branding spoofing, and apply risk policies/signals. **Never treat approval as a login OTP sent by someone else over chat.**

## 16. Token scope and audience after approval

The AS must issue privileges based on **client registration + requested scope + user consent/policy + resource binding**, never on a scope name tacked onto the final token request by the client.

Example:

```text
Device authorization request:
    client_id = tv-library
    requested_scope = "library.read playback.start"
    resource = "https://api.example.com/library"    # When AS supports RFC 8707

User approval:
    granted_scope = "library.read"
    approved_user = "user-42"

Token response:
    access_token = ...
    scope = "library.read"
    audience = "https://api.example.com/library"    # In trusted token/profile
```

**`resource` is optional per AS capability**, not part of RFC 8628's required parameter set. If the AS does not use RFC 8707, audience still must be bound via registration/policy/another trust profile understood by the RS.

### 16.1. JWT access token

**Illustrative** payload under a JWT access-token profile:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/library",
  "client_id": "tv-library",
  "scope": "library.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900,
  "jti": "example-library-token-id"
}
```

These are **unverified claims**, not a real signed JWT. The resource server must verify signature/JWKS, issuer, token type/profile, audience, expiration, scope, and **object/tenant permissions**. `sub` in the example is the approving user; in other grants `sub` semantics may differ — never infer blindly across all tokens.

### 16.2. Opaque access token

If the access token is opaque, the client simply presents it per `token_type`. The Library API can introspect via the AS:

```json
{
  "active": true,
  "client_id": "tv-library",
  "sub": "user-42",
  "aud": "https://api.example.com/library",
  "scope": "library.read",
  "exp": 1795000900
}
```

An AS may omit some fields in certain introspection responses; **`active=true` is insufficient** if the RS lacks trusted resource binding. JWT vs. opaque does not determine strong vs. weak scoping: **the AS issues** and **the RS enforces** permissions.

### 16.3. OIDC ID token does not replace an access token

RFC 8628's device flow is an **OAuth grant**, not an automatic guarantee of an OIDC ID token. If an OP supports an **explicit OIDC/device-flow extension or profile** and issues `id_token`, the client verifies signature, issuer, audience matching **client ID**, expiration, and nonce/claims per profile. **The Library API must not accept an ID token in place of an OAuth access token**, even with the same `sub`.

## 17. Using the token at the resource server after approval

After a successful token response, the TV calls:

```http
GET /v1/library/me HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <library-access-token>
```

The resource server must check per design:

| Condition | Example | Responsibility |
| --- | --- | --- |
| Token type | OAuth access token, not device/refresh/ID token | RS |
| Issuer | `https://login.example.com` | RS |
| Signature/status | JWS signature or opaque `active=true` | RS |
| Audience | `https://api.example.com/library` | RS |
| Expiry/nbf | `exp`, `nbf`, cache/revocation policy | RS |
| Scope | `library.read` for read endpoint | RS |
| Subject/tenant/object | User 42 accesses only permitted data | RS/business policy |
| Sender constraint if present | DPoP/mTLS proof/binding | RS |

**Clicking Approve does not let the API skip token validation.** If the TV sends `device_code` as a Bearer token, the RS must reject; if the access token has `aud=billing-api`, the Library API must also reject.

### 17.1. Offline JWTs and revocation latency

An issued JWT access token, when validated offline by the RS, can remain valid until `exp` even after the user unlinks the device, unless the RS checks a denylist/state. Opaque introspection detects revocation sooner, though caching adds delay. **Define a revocation latency budget** based on risk instead of assuming "deleting the token on the TV makes the API stop accepting it immediately".

## 18. Storing access and refresh tokens on the device

After approval, the device client must **protect received tokens**. Risks vary by device type:

| Device | Access token | Refresh token if issued | Challenges |
| --- | --- | --- | --- |
| Personal Smart TV | Memory/protected platform storage per UX | Secure platform keystore if available | Shared remotes, reset/resale |
| Public/kiosk TV | Short session, clear when user leaves | Restrict or avoid holding long-term if possible | Rapidly rotating users |
| Native mobile | Memory | Keychain/Android Keystore-backed secure storage | Lost device, backups, malware |
| Personal CLI | Memory, short-lived cache | OS credential manager/secure store | Terminal history, logs, shared accounts |
| Embedded IoT lacking secure element | Consider very short TTLs and server mediation | Evaluate whether to issue at all | Firmware extraction, physical access |

### 18.1. Refresh token is optional and never sent to resource servers

If the AS issues a refresh token to a public device client, the OAuth Security BCP (RFC 9700) requires protecting refresh tokens via **rotation or sender constraints** under applicable conditions, along with expiry/revocation and scope/resource binding policies. Never store them in plaintext config files/consoles when safer OS/platform storage exists.

When refresh token rotation is used, the client must persist the new token replacing the old one **atomically/in order**, avoiding concurrent refreshes and reuse false alarms. **Never reuse `device_code` to refresh access tokens**: after success, the device code's role is finished.

### 18.2. Logout/unlink and shared devices

Proper logout includes:

1. Stop using tokens in the app and clear the access token cache.
2. Delete locally stored refresh tokens/session credentials.
3. Call the revocation endpoint/unlink grant if supported by the AS and required by policy.
4. Handle still-unexpired JWT access tokens per TTL/state policy.
5. Clear user/tenant info from UI, local cache, and temp data when the TV changes users/owners.

Deleting a token file **does not revoke an already-stolen token**; the AS/RS need revocation mechanisms or TTL expiration per risk.

## 19. Java-style pseudocode: receiving approval via polling and using tokens

In Java applications, prefer an OAuth library supporting RFC 8628. The example below illustrates **business logic and the state machine**, not real Java SE APIs:

```java
// Java-style PSEUDOCODE: OAuthDeviceSdk, DeviceGrant, and TokenResult
// are hypothetical abstractions, not built-in Java SE classes.
final class DeviceLoginService {
    private final OAuthDeviceSdk sdk;
    private final ProtectedCredentialStore store;

    TokenResult awaitApprovedToken(DeviceGrant grant, Cancellation cancel) {
        long deadline = monotonicClock.nowNanos()
                + secondsToNanos(grant.expiresIn());
        long waitSeconds = grant.intervalOrDefault(5);

        showActivationUriAndUserCode(
                grant.verificationUri(),
                grant.userCode()
        );

        // Ensure only one poller runs for this transaction.
        while (!cancel.isRequested()
                && monotonicClock.nowNanos() < deadline) {

            waitAtLeast(waitSeconds);
            if (cancel.isRequested()
                    || monotonicClock.nowNanos() >= deadline) {
                break;
            }

            try {
                TokenPollResult result = sdk.requestDeviceToken(
                        configuredTrustedTokenEndpoint(),
                        registeredClientIdentity(),
                        grant.deviceCode()
                );

                switch (result.kind()) {
                    case AUTHORIZATION_PENDING:
                        continue;
                    case SLOW_DOWN:
                        waitSeconds += 5; // At least 5 seconds per slow_down
                        continue;
                    case ACCESS_DENIED:
                        throw new UserRejectedAuthorization();
                    case EXPIRED_TOKEN:
                        throw new DeviceCodeExpired();
                    case SUCCESS:
                        TokenResult tokens = result.requireValidTokenResponse();
                        store.saveForThisDevice(tokens);
                        return tokens;  // Stop polling completely.
                    default:
                        throw new TerminalOAuthError(result.errorCode());
                }
            } catch (TemporaryTransportFailure transientError) {
                // Response may have been lost after AS consumed the code.
                // Retry only while unexpired, reducing polling frequency.
                waitSeconds = boundedBackoff(waitSeconds);
            }
        }

        throw new CancelledOrExpiredDeviceAuthorization();
    }
}
```

**Never copy pseudocode into production** without per-request HTTP timeouts, shutdown hooks, concurrent cancellation, SSL/TLS, token-response schema checks, rate limits, metrics, and secret redaction. The SDK must guarantee **RFC 8628-compliant token requests**, client binding, and full error handling.

### 19.1. Why use a monotonic deadline?

`expires_in` is a relative number of seconds from receiving the device authorization response, not an absolute timestamp. The device client should use a **monotonic clock** to measure elapsed time so user clock adjustments cannot stretch the deadline. The AS remains the authority determining code expiration.

### 19.2. Never use polling interval as access-token TTL

`interval=5` means **wait at least 5 seconds between token requests**. It **does not** mean the access token lives only 5 seconds; access-token lifetime is returned separately by the AS in **the token response** (e.g., `expires_in=900`).

## 20. Controlled manual HTTP testing

In authorized test environments, you can observe token requests with an HTTP client tool. Example curl form request **using test codes only**:

```bash
curl --request POST 'https://login.example.com/oauth2/token' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=urn:ietf:params:oauth:grant-type:device_code' \
  --data-urlencode 'device_code=<test-device-code>' \
  --data-urlencode 'client_id=tv-library'
```

**Warning:** command-line arguments can appear in shell history, process inspection, or session recordings. Never test with real device codes/tokens on shared machines; prefer an SDK/HTTP client test harness keeping secrets out of logs, and never run `curl -v`/verbose dumps in environments with real credentials.

Expectations within the same test transaction:

1. Before approval: `authorization_pending`.
2. Polling too fast: may receive `slow_down`, client must increase interval.
3. After approval, while unexpired and client valid: successful token response.
4. Redeeming consumed code again: no tokens issued outside policy.
5. After token success: RS validates scope/audience and data permissions.

**Never run a curl loop every 0.1 seconds** to see it "faster". That causes DoS, rate limiting, and broken security testing.

## 21. Case study 1: approval succeeded yet TV still does not display username

**Context:** TV receives a device code with `interval=5`, `expires_in=600`. The user enters the user code on their phone and clicks Allow at second 27. The TV just polled at second 25 and got `authorization_pending`.

**Right:** TV waits until the next poll **after the full interval**, e.g., around second 30 (per real scheduling), sends **the same device code**, and receives tokens once the AS recorded `APPROVED` and all conditions hold. The TV then validates the token response, saves credentials, and calls the Library API.

**Wrong:** TV starts a new flow at second 27, changing the user code, or appends `approved=true` thinking the AS needs client confirmation. **The client cannot self-attest consent.**

**Residual risk:** Tokens may be issued with a narrower scope than requested; the TV must disable ungranted features and the RS still enforces permissions.

## 22. Case study 2: attacker steals device code from logs after approval

**Context:** A public client logs full HTTP requests to telemetry. The attacker reads the device code. The user approves on their phone, and the attacker immediately sends a token request with the device code and public client ID.

**Consequence:** If the attacker redeems first and the AS lacks other sender constraints, the attacker can capture the access token. The TV may see only a terminal error because the code is already consumed. **JWT signatures or HTTPS on legitimate connections do not stop an attacker from using a device code leaked in logs.**

**Defenses:** Never log device codes, restrict telemetry, enforce client/transaction binding, expiry, atomic consumption, TLS, rate limiting, and sender constraints where supported by the profile. Upon evidence of token/grant exposure, revoke/rotate and investigate.

## 23. Case study 3: lost token response and infinite retries

**Context:** AS approved the transaction. The TV polls successfully, yet Wi-Fi drops right before it receives the JSON. The AS already marked the device code consumed. The TV keeps retrying the old code every second and shows "Waiting..." forever.

**Wrong:** Treating all terminal errors as pending, ignoring `expires_in`, or letting the AS unconditionally mint fresh tokens for consumed codes.

**Right:** TV applies backoff and bounded retries while within deadline; stops on terminal error or expiry, explains the link did not finish on the device, and lets the user actively start a new flow. AS audits via transaction metadata without exposing old access tokens in logs.

**Lesson:** "Approved" does not guarantee the client **received** the token; and HTTP at-least-once retries **must not turn** a device grant into unlimited token minting.

## 24. Case study 4: valid token yet mismatched scope/audience

**Context:** TV asks for `library.read playback.start`. AS grants only `library.read` for `aud=library-api`. TV UI still enables playback buttons requiring `playback.start`, and even sends the token to the Payments API.

**Wrong:** Ignoring `scope` in token responses/claims, reusing one token across all APIs because the issuer signed it validly.

**Right:** TV records granted privileges and enables only permitted features; Library API verifies `aud=library-api`, `scope=library.read`, and business policy; Payments API **rejects** the wrong-audience token. To obtain `playback.start`, the client runs a new authorization/consent flow per policy rather than altering the old JWT.

## 25. Anti-patterns and fixes

| Anti-pattern | Why dangerous / non-compliant? | Proper fix |
| --- | --- | --- |
| Browser sends access token directly to TV after approval | Non-compliant with RFC 8628; easy credential leak | TV fetches tokens from AS/token endpoint |
| Client sends `user_code` to token endpoint | Guessable code, not for redemption | Send **`device_code`** |
| Client sends `approved=true` | Client self-asserts consent | AS verifies approval from trusted transaction |
| Client creates new device code after user approves | New transaction is unapproved | Continue polling **original transaction** |
| TV treats `client_id` as client secret | Public identifier is spoofable | Real client auth if confidential; protect device code |
| AS checks only `status=APPROVED` | Skips expiry, client binding, scope, replay | Verify all conditions before issuance |
| AS lets user code exchange for tokens | Screen observers could redeem | User code is for verification page only |
| AS issues multiple tokens on concurrent polls | Replay/duplicate issuance vulnerability | Atomic consume and code binding |
| Client polls continuously after approval | Violates interval, DoS | Wait interval, handle `slow_down` |
| Client gets `slow_down` without increasing wait | Polls too fast | Add at least 5 seconds each time |
| Client retries every OAuth error | Fails to stop on denied/expired | Stop on terminal errors |
| Client continues past `expires_in` | Uses expired transaction | Stop, start new flow if user desires |
| AS returns access token solely from consent page HTTP 200 | Lacks token request/binding | Issue only when token endpoint validates transaction |
| User approval lets API grant everything | Skips audience, scope, object policy | RS verifies JWT/opaque token and permissions |
| Storing refresh token plaintext on shared TV | Long-term account takeover | Protected storage/expiry/revocation or omit |
| Public client embeds fixed secret in firmware | Easily extracted | Public client + code protection, or real secure client auth |
| Logging full token responses/device codes | Credential disclosure | Redaction, protected observability |
| Using ID token as OAuth access token | Token type/audience confusion | API accepts only profile-valid access tokens |
| Retrying consumed code to "recover token" | No default standard recovery mechanism | Stop/restart per policy |
| Access token has right scope yet wrong audience | Cross-API token substitution | RS enforces audience/resource binding |

## 26. Test matrix for "Token request after approval"

| # | Scenario | Expected result |
| --- | --- | --- |
| 1 | Device client sends standard grant type and valid device code while pending | `authorization_pending` |
| 2 | User just approved, next poll respects interval and code is unexpired | Successful token response if other conditions hold |
| 3 | Token request adds `approved=true` while transaction is pending | No tokens issued |
| 4 | Token request uses `user_code` instead of `device_code` | Rejected |
| 5 | Token request missing `grant_type` or wrong URN | Rejected |
| 6 | Public client omits `client_id` without client authentication | Rejected |
| 7 | Client B presents device code issued to Client A | Client-binding rejection |
| 8 | Confidential client authentication invalid | Rejected, never downgraded to public mode |
| 9 | Non-existent or malformed device code | Rejected |
| 10 | Already consumed device code | Never issues tokens a second time |
| 11 | Two pollers concurrently send the same approved device code | Atomic consume, no double issuance |
| 12 | User approves **after** device code expired | No tokens issued |
| 13 | User approves **before** deadline yet client polls **after** deadline | No tokens issued for expired code |
| 14 | User denies | `access_denied` and client stops |
| 15 | AS returns `expired_token` | Client stops and discards transaction |
| 16 | AS returns `authorization_pending` repeatedly | Client continues at proper interval within deadline |
| 17 | AS returns `slow_down` first time | Client increases interval ≥5 seconds |
| 18 | AS returns `slow_down` twice | Increases again; never reverts to old interval |
| 19 | AS omits `interval` in initial response | Client defaults to 5 seconds |
| 20 | Network timeout during polling | Backoff, never retries immediately |
| 21 | Successful HTTP token response lost after AS consume | Client handles recovery/terminal status, never assumes idempotent |
| 22 | User clicks Cancel right before token response | Never retains unwanted session; cleans up/revokes per policy |
| 23 | Token endpoint returns HTTP 200 missing `access_token` | Client does not create a session |
| 24 | Token response has unsupported `token_type` | Client does not blindly send as Bearer |
| 25 | AS issues narrower scope than requested | Client uses only granted scopes, RS validates properly |
| 26 | Token response omits refresh token | Client does not assume refresh capability |
| 27 | AS issues refresh token to public client, token reused after rotation | Reuse policy/revocation triggers |
| 28 | `device_code` leaked via logs/telemetry | Redaction test detects and blocks |
| 29 | User code brute-forced on verification UI | AS rate-limits and blocks enumeration |
| 30 | Phishing: user enters attacker-sent code | AS displays app/permissions/device, supports denial and warnings |
| 31 | JWT access token has valid signature yet wrong `aud` for RS | Resource server rejects |
| 32 | JWT access token expired or `nbf` in future | RS rejects |
| 33 | OIDC ID token sent as Bearer to Library API | RS rejects |
| 34 | Opaque token introspection `active=false` | RS rejects |
| 35 | Opaque `active=true` without trusted resource binding | RS does not allow access blindly |
| 36 | Access token has right scope yet targets another user/tenant's data | RS rejects object-level authorization |
| 37 | User unlinks/logs out after token issuance | Local cleanup and revocation per design target |
| 38 | AS suffers outage before tokens are issued | Does not fail open with fake privileges |
| 39 | Shared TV reset/resold | Does not carry old session credentials to new owner |
| 40 | DPoP/mTLS-bound access token lacks matching proof/certificate | RS rejects per token profile |

**Testing strategy:** unit tests for interval/deadline/state machine; AS integration tests for pending/approve/redeem; concurrency tests for atomic consumption; fault injection for lost responses/timeouts; security tests for code theft/phishing; and RS authorization tests for JWT/opaque tokens, scope, audience, and tenant.

Only test code-guessing/phishing/rate limits against authorized organizational environments; never direct attack traffic at third-party production AS endpoints.

## 27. Post-approval production checklist

1. **Device authorization transaction sound?** Are `device_code`, `user_code`, issuer, client ID, expiry, and scopes/resources stored/bound cleanly?
2. **Approval UI authenticates and collects real consent?** Does the AS page show the user the client, device, scope, and code-phishing warnings?
3. **Token request follows RFC 8628?** HTTPS `POST` form, exact grant type URN, `device_code`, `client_id` if public and client auth if confidential?
4. **No code confusion?** `user_code` entered only at AS; `device_code` never displayed/sent to browser/URL?
5. **AS verifies approval from trusted state?** Rejects client-supplied `approved=true`?
6. **AS checks binding/expiry/replay?** Device code matches right client, is unexpired, unconsumed, and issues tokens once per policy?
7. **Polling cadence compliant?** Uses `interval` or 5-second default, adds ≥5s after `slow_down`, and backs off on timeouts?
8. **Client stops properly?** Stops on success, denial, expiry, terminal OAuth error, or user cancel?
9. **No duplicate pollers?** One active poller per transaction; AS atomically consumes even under concurrent requests?
10. **Recovery plan for lost responses?** Never assumes token requests are idempotent; never retries consumed codes forever?
11. **Token response validated?** `access_token`/`token_type` match schema, `expires_in` and granted scopes interpreted clearly?
12. **Audience/resource bound?** Tokens used only at target RS; RS verifies trusted JWT or opaque metadata?
13. **API still enforces permissions?** Issuer, signature/`active`, expiry, scope, owner/tenant/object, and sender constraints when present?
14. **Storage matches device?** Short-lived access tokens, optional refresh tokens protected by OS/platform secure storage or session management?
15. **Logout/unlink covered?** Shared devices, loss/resale, grant/token revocation, and still-valid JWT plans in place?
16. **No secrets in logs?** Device code, access/refresh tokens, client secrets, and sensitive HTTP bodies redacted?
17. **Sufficient yet minimal observability?** Audits use safe transaction IDs, status, client, timestamps, error codes, and counts?
18. **Negative tests executed?** Pending/approve/deny/expired, wrong client, code replay, concurrent polls, `slow_down`, timeouts, phishing, and wrong audience?

## 28. Frequently asked questions

**Q1. Once the user clicks Approve, does the TV need to call a "confirm" API?**  
Not per RFC 8628. The TV just **keeps sending standard token requests** with `device_code`. The AS already recorded the approval decision via the browser.

**Q2. Should the TV use `user_code` or `device_code` to get tokens?**  
**Device code**. User code is entered on the verification UI and must never be used to redeem at the token endpoint.

**Q3. Can the TV poll immediately when the phone reports success?**  
The device client must still respect the **polling interval**. If a system adds a custom push extension, it must be safely designed and documented; RFC 8628 **does not specify** such a signal and never allows skipping code/client/expiry checks.

**Q4. User agrees before expiry yet the TV loses network; does the code stay valid forever?**  
No. **The device code has its own deadline.** When the AS processes a token request after the code expires, prior approval does not extend the code.

**Q5. After a successful response, can `device_code` continue fetching new tokens?**  
No. Device code is solely for the **initial device authorization transaction**; use a refresh token (if issued by AS and still valid) or run a new authorization flow for fresh tokens.

**Q6. Is HTTPS enough to stop token theft?**  
No. HTTPS protects transport, yet tokens/device codes can still leak via logs, telemetry, XSS/RCE, malware, shared devices, or backups. Storage, redaction, TTLs, revocation, and sender constraints remain necessary.

**Q7. Why did the AS approve yet the API still returns 403?**  
Approval is a **grant issuance** decision, not carte blanche at every resource server action. The API may deny due to **missing scope or object/tenant permissions**; the client must resolve via valid authorization/policy, not token tampering.

**Q8. If the token response has `token_type=Bearer`, is it guaranteed to be a JWT?**  
No. Bearer is a **token usage scheme**; the access token may be JWT or opaque. The RS applies the verifier matching its profile.

**Conclusion:** **"Token request after approval" is the step turning a trusted approval decision at the AS into an access token issued to the right device client**. The token request **does not change structure** from when pending: still `grant_type=urn:ietf:params:oauth:grant-type:device_code`, `device_code`, and proper client identity/authentication. The AS must verify **client binding, approval, expiry, grant, scopes/resource, and one-time consumption** before returning tokens. The client stops polling upon success, protects credentials, and calls the right resource server; the RS continues validating **issuer, audience, scope, token status, and data permissions**. Managing polling, network errors, code theft, phishing, revocation, and replay decides whether a valid user approval leads to a **truly secure** session.

## References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): device authorization, token request, polling interval, `authorization_pending`, `slow_down`, approval, error semantics, and security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client/AS/RS roles, `client_id`/client authentication, scope, access/refresh token response, and token endpoint errors.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, audience restriction, token theft, sender constraints, and OAuth deployment security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, 401/403 handling, and protecting bearer tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource`/audience restriction per AS profile.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens, `aud`, `iss`, `scope`, and RS validation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and NumericDate.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token `active` and metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens on logout/unlink.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof and sender-constrained access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication and certificate-bound access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, OIDC client authentication context, and access token distinction.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth threat modeling, client security, token handling, and authorization controls.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): application sessions and secure logout.
