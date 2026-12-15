# Device code lifetime

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we study trust models and token lifecycles in OAuth 2.0/OIDC: JWT and opaque tokens, access tokens and refresh tokens, issuance, claims, scope, audience, storage, revocation, and defense against token theft or replay. In the **Device authorization** chapter, the **"Device code lifetime"** lesson focuses on **the lifetime of device codes** in the OAuth 2.0 Device Authorization Grant (RFC 8628) and how the Authorization Server (AS), client, and user must behave when codes are about to expire or have expired.

After this lesson, you will be able to:

- Distinguish **`device_code`**, **`user_code`**, **`verification_uri`**, `verification_uri_complete`, `expires_in`, and `interval` in a device authorization response.
- Understand that **`expires_in` is the lifetime of both `device_code` and `user_code`**, not the lifetime of the access token, refresh token, or AS user session.
- Explain why the client must stop polling when the device code expires, receive `expired_token`, and **initiate a new device authorization** if still needed.
- Distinguish the four polling result states: `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- Apply the minimum default polling interval of **5 seconds** if `interval` is omitted in the response, add **5 seconds** upon receiving `slow_down`, and reduce frequency on connection errors per RFC 8628.
- Design expiration checks at the AS, single-use token issuance, race handling between approval and expiry, and prevention of replaying used codes.
- Assess risks of user-code guessing, phishing/social engineering, QR verification, and code leakage via logs/telemetry.
- Write Java pseudocode, a test matrix, and a security checklist for TV, CLI, IoT, or input-constrained device systems.

> **Core takeaway:** The Device Authorization Grant separates **the device needing tokens** from **the browser where the user signs in**. `device_code` is only a **temporary credential for the client to poll at the token endpoint**, while `user_code` is a short code the user enters on the verification page. **Both expire according to `expires_in`; they are not access tokens.**

## 1. Context: When is the Device Authorization Grant used?

A smart TV or CLI is inconvenient for entering passwords, passkeys, or performing full authorization redirects. **RFC 8628** lets the client display **a verification address and user code**, while the user uses a phone/secondary browser to sign in and confirm authorization.

Roles:

| Party | Role in the device flow | Should not do |
| --- | --- | --- |
| **Device Client** | Requests `device_code`/`user_code` from AS, displays instructions, polls token endpoint, receives tokens when issued. | Collect user passwords/OTPs itself, treat user code as an access token, or poll without limit. |
| **Authorization Server (AS)** | Issues codes bound to grant/client, manages TTL/state, receives approval, issues access tokens when eligible. | Infinitely extend old codes, accept consumed codes, or skip expiry checks. |
| **Resource Owner** | Visits verification page on a convenient device, signs in with AS/IdP, and allows/denies the client. | Give passwords to untrusted devices/apps; trust arbitrary user codes sent by others. |
| **Resource Server (RS)** | Receives and validates **access tokens** issued after a successful flow. | Accept `device_code` or `user_code` as bearer access tokens. |

The device does not need to run a web page collecting user passwords; login stays inside the **AS/IdP boundary**. This also aligns with deprecating legacy ROPC/password grants.

### Overall flow

```mermaid
sequenceDiagram
    autonumber
    participant D as TV / Device Client
    participant AS as Authorization Server
    participant U as User
    participant B as Phone Browser
    participant RS as Orders API
    D->>AS: POST device_authorization: client_id, scope
    AS-->>D: device_code, user_code, verification_uri<br/>expires_in, interval
    D-->>U: Display verification_uri + user_code + expiry
    par Device polls per interval
        D->>AS: POST /token, device_code
        AS-->>D: authorization_pending
    and User verifies
        U->>B: Open trusted verification_uri
        B->>AS: Enter user_code, login/SSO, consent
        AS-->>B: Authorization outcome
    end
    D->>AS: Poll again before code expires
    AS->>AS: Verify client, TTL, approval, and one-time use
    AS-->>D: Access token if permitted
    D->>RS: Authorization: Bearer access_token
    RS->>RS: Validate issuer, audience, scope, object permissions
```

In the diagram, user verification may finish after many poll attempts. **The client does not immediately know the outcome merely because the phone browser reports success**; it receives tokens **only when the token endpoint confirms a valid state**.

## 2. Two codes, two purposes, one time limit

The device authorization response contains **two types of codes** with different threat models:

| Field | Who sees it? | Purpose | Risk |
| --- | --- | --- | --- |
| `device_code` | **Device client** receives from AS, keeps private for polling. | Identifies the authorization transaction at **the token endpoint**. | Anyone obtaining the code and meeting client conditions can try to fetch tokens after user approval, depending on client auth/binding. |
| `user_code` | **User** sees on device screen, enters at `verification_uri`. | Links browser approval to the device transaction. | Shorter for typing ease, so it needs rate limiting, attempt caps, and anti-phishing. |
| `verification_uri` | User/browser. | Trusted AS page to enter user code and sign in. | Visiting a fake domain could trick the user into giving away credentials. |
| `verification_uri_complete` (optional) | User/browser, may be inside a QR. | URI including the user code to help open/pre-fill quickly. | Link can expose user code via URLs, logs, or sharing; must protect and cross-check code on device. |
| `expires_in` | Device client. | **Seconds `device_code` and `user_code` live** from response issuance. | Must not be confused with `expires_in` in **token response** denoting access token lifetime. |
| `interval` (optional) | Device client. | **Minimum seconds between polls**, per AS guidance. | Polling too fast can trigger `slow_down`, throttling, or AS overload. |

**`user_code` is not a strong enough secret to replace `device_code`**. Users are allowed to see and type the user code; the AS must verify code entry via a trusted page, defend against guessing, and bind it to the right device. **`device_code` typically must have high entropy** and never be logged or put in public QR/links.

### 2.1. Illustrative response from the device authorization endpoint

```http
POST /oauth2/device_authorization HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

client_id=smart-tv&scope=orders%3Aread
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<high-entropy-device-code>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=ABCD-EFGH",
  "expires_in": 600,
  "interval": 5
}
```

These are **illustrative values**, not a universal policy forcing every device to have a 600-second TTL. RFC 8628 specifies **`expires_in` as required** in the response, interpreted as the lifetime in seconds of **both codes**; each AS picks the concrete value per UX and threat model.

**`interval` is optional**. If omitted, RFC 8628 §3.5 specifies the client **must use a default value of 5 seconds**. If the AS returns `interval=10`, the client must observe at least 10 seconds rather than falling back to 5 seconds.

### 2.2. Do not confuse `verification_uri_complete` with a bearer token in query

`verification_uri_complete` can carry **the user code** in the URL because RFC 8628 designed it for UX convenience. It **must not contain raw `device_code`, access tokens, or refresh tokens**. The user code remains sensitive: do not broadcast the URL in analytics, logs, or support tickets, and do not treat a scanned QR as sufficient proof the user recognizes the right device.

Per RFC 8628's guidance on remote verification, even when using a URI with a pre-filled user code, the verification UI should help the user **cross-check the code on the device** before approving. Typing/comparing the code plays a role in preventing transaction swapping/phishing.

## 3. Device code lifetime: what exactly does `expires_in` mean?

The AS creates a device authorization transaction and returns `expires_in` as **the duration in seconds** for which `device_code` and `user_code` remain valid, starting from when the codes were **issued**. Example:

```text
10:00:00  AS issues response, expires_in = 600 seconds
10:00:00  Device transaction: PENDING
10:03:00  User opens verification_uri, starts signing in
10:07:30  User enters user_code and consents
10:07:35  AS persists APPROVED authorization
10:07:40  Device polls on time -> tokens can be issued
10:10:00  Device code reaches expiry deadline
10:10:01  Poll with this device_code -> expired_token
```

Timestamps are illustrative only. In a real system, the AS must enforce exact rules at **the deadline**, never relying on the clock shown on the TV or the user's local time.

### Four things about expiration

1. **Device code TTL is not access token TTL.** `expires_in=600` in the device authorization response refers to **the time window to complete device authorization**, not that the issued AT lives 600 seconds.
2. **User code also expires.** After the deadline, a user entering an old code must not create an authorization able to issue new tokens for the old device code.
3. **Approval does not automatically extend the device code.** If the user finishes too late, or the client misses polling before the deadline, the device must start a new transaction.
4. **Completion can happen early.** The AS can issue tokens once the user approves and the client polls successfully before expiry; the code is **consumed** and cannot be reused even though `expires_in` has not fully elapsed.

### 3.1. Clients should calculate expiration with a safety margin

Because of network latency and clock skew between device and AS, the client should:

- Start its timer when receiving the device authorization response using **monotonic elapsed time** if supported by the platform.
- Treat the AS deadline as authoritative; the UI countdown is purely informational.
- Stop polling slightly early when estimated remaining time is insufficient for the next request, instead of polling frantically near the cutoff.
- When the AS returns `expired_token`, **stop immediately** even if the device screen thinks a few seconds remain.

**Never use the client clock to "extend" lifetime**: changing the TV's time or restarting the app must not prolong `device_code`. The AS must keep authoritative issuance/deadline timestamps in its token store.

### 3.2. User is signing in just as the code expires

Suppose the user finishes MFA right when the code expires. There are two distinct things:

- **The user's authentication session at the AS** may remain valid for other actions per policy.
- **The old device authorization transaction** has expired and **no longer has the right to be exchanged for tokens**.

A secure AS must handle the race between **approve** and **expiry check** consistently: even if approval was recorded, the token endpoint **must not issue tokens if the code has expired**. The user should be guided back to the device to get a new code if they want to continue.

### 3.3. Why avoid TTLs that are too long or too short?

| TTL too short | TTL too long |
|---|---|
| User cannot open phone/type code/complete MFA in time; repeated retries cause frustration and load. | Leaked/swapped codes stay useful longer, increasing social engineering and user-code guessing risk. |
| Hard to finish on slow networks or constrained input devices. | Pending transactions and state data must be stored longer; abandoned sessions accumulate easily. |
| Device may repeatedly request fresh codes. | Users might mistakenly assume an old code still belongs to their device hours later. |

The AS selects TTL based on device UX, interaction friction, MFA/SSO, user-code entropy, rate limits, resource sensitivity, and operational capacity. **RFC 8628 does not impose a 600-second TTL on every AS**; the example value is a hypothetical policy.

## 4. State machine: PENDING, APPROVED, DENIED, EXPIRED, REDEEMED

```mermaid
flowchart TD
    I["AS issues device_code + user_code<br/>expires_at = issued_at + TTL"] --> P["PENDING"]
    P -->|"Device polls before user approves"| AP["authorization_pending"]
    AP --> P
    P -->|"User authenticated + consent PASS<br/>before deadline"| A["APPROVED"]
    P -->|"User denies"| D["DENIED"]
    P -->|"Reached expires_at"| X["EXPIRED"]
    A -->|"Valid client poll before deadline<br/>atomic consume"| R["REDEEMED + issue tokens"]
    A -->|"Expired before redeem"| X
    D -->|"Client polls"| ED["access_denied"]
    X -->|"Client polls"| EX["expired_token"]
    R -->|"Client polls again"| RR["Reject replay"]
```

This is an **illustrative AS state model**, not a mandatory enum in RFC 8628.

### Invariants to guarantee

- `device_code` belongs to a specific transaction, exact `client_id` (and client authentication if applicable), authorized scopes/resources, and deadline.
- `user_code` must map to the right transaction when the user verifies in the browser; the code must not continue mapping to a new transaction in an ambiguous way while the old code could still be re-entered.
- **After expiry there is no path back to PENDING/APPROVED to issue tokens.** Issuing a new code must create a new transaction and new codes.
- **Only one token exchange may succeed** per device code. Two concurrent requests must never mint two independent token responses due to a race.
- **Do not treat PENDING as proof the user authenticated.** Before approval, polling receives only pending status.
- DENIED or REDEEMED states must never flip into APPROVED upon retry or lost response.

### 4.1. Concurrent arrival of approval and polling

Two requests may run on different AS nodes:

```text
Node A: processes user entering user_code and approving
Node B: receives token poll for device_code

Node B reads PENDING state before A commits
  -> authorization_pending (no token issued)

Node A commits APPROVED
Node B or node C receives next poll before expiry
  -> checks APPROVED + deadline + client; atomic consume; issues token
```

This is valid behavior: polling may briefly observe **older state** depending on architecture, yet the AS must never mint tokens before approval is durably persisted and policy checks pass. Locks/transactions/CAS or an equivalent mechanism are required to guarantee **one-time redemption**.

### 4.2. Approval right at the deadline

If approval arrives once `expires_at` has passed, the AS must reject it or mark EXPIRED. If approval committed before the deadline yet polling arrives after the deadline, **the device code is still expired**. There is no "automatic grace period" merely because the user took a few extra seconds.

A system may define a clean UX to restart the flow and message clearly; **never extend TTL by mutating the old record after codes were issued**, which breaks the `expires_in` contract returned to the client.

## 5. Polling the token endpoint and the role of `interval`

In the device flow, the client **receives no direct redirect** when the user completes authorization in the second browser. Instead, the client polls the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=<device-code>&client_id=smart-tv
```

For confidential clients, the token request must also carry out client authentication as required by the AS; public TV/device clients **must not treat a shared secret embedded in firmware/app as confidential**. `client_id` is a registered identifier and does not itself prove an app is "genuine".

### 5.1. Minimum interval and pending response

If the AS has not received the user's verification result:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"authorization_pending"}
```

The client must pace polling by `interval` from the device authorization response:

| Case | What must the client do? |
|---|---|
| Response has `interval=5`. | **Do not** poll faster than every 5 seconds, unless the AS enforces a longer policy. |
| Response has `interval=10`. | Maintain at least 10 seconds between consecutive requests. |
| Response **omits `interval`**. | Default to **5 seconds** per RFC 8628 §3.5. |
| Receives `authorization_pending`. | Continue waiting/polling at a valid cadence, provided the device code has not expired. |
| Receives `slow_down`. | **Increase interval by 5 seconds** over the current value, and apply it to all subsequent polls. |
| Token request hits network timeout/connection error. | Client must **reduce polling frequency**; the RFC recommends exponential backoff instead of rapid retries. |

**Interval is a minimum spacing, not a promise the AS will issue tokens in exactly 5 seconds.** The user may not have opened the verification page yet; increasing the interval reduces load without extending `expires_in`.

### 5.2. `slow_down`: add 5 seconds, do not reset TTL

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"slow_down"}
```

Example:

```text
AS returns interval: 5s
Poll #1 -> authorization_pending
Poll #2 (too early / per AS decision) -> slow_down
New client interval: at least 10s
Next poll must not be earlier than 10s

If slow_down received again:
New client interval: at least 15s
```

RFC 8628 mandates adding **5 seconds** upon receiving `slow_down`. Never "retry immediately" to check whether state changed. At the same time, **the device code still expires at its original deadline**, even as the client shifts to a longer polling interval.

### 5.3. Network timeout is not `authorization_pending`

If the client sends a request and receives no response due to network loss, it **does not know** whether the AS processed it. Retrying immediately can trigger a request storm, causing more `slow_down` responses or resource limits. The client should:

1. Record the network failure as an **uncertain** state, never assuming the user denied or the code expired.
2. Apply appropriate backoff, with jitter when needed to avoid synchronized reconnect bursts.
3. **Never reset the deadline** or shrink `interval` just because it reconnected.
4. If the estimated lifetime elapses or the AS returns `expired_token`, stop and prompt the user to fetch a new code.

## 6. `expired_token`: stop polling and restart when needed

When the device code has expired, RFC 8628 §3.5 specifies the AS returns:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"expired_token"}
```

The client **must stop polling** with that device code. It can initiate **a new device authorization request** if the user still wants to complete sign-in, then display the **new user code** and new expiration.

**Do not:**

- Continue polling the old `device_code` after `expired_token`.
- Mutate `expires_in` in the client or call a custom endpoint to revive the code.
- Reuse the old `user_code` or swap it for another transaction's code.
- Use another session's `refresh_token` to "skip" an expiring device authorization.
- Send username/password in a code-exchange request as an ROPC fallback.

### 6.1. Distinguishing polling OAuth errors

| Error at token endpoint | Meaning | Client action |
|---|---|---|
| `authorization_pending` | User has not completed authorization. | Continue polling at minimum interval. |
| `slow_down` | AS asks to reduce polling frequency. | Increase polling spacing by **5 seconds** and continue if unexpired. |
| `access_denied` | User/AS denied authorization. | **Stop polling**, show neutral denial; user actively starts a new flow if desired. |
| `expired_token` | Device code expired. | **Stop polling**, prompt to start a new device authorization. |
| `invalid_client` or other client auth error | Client failed to prove identity per registration. | Do not loop with the same bad credentials; fix config/registration. |
| `invalid_request` or `unsupported_grant_type` | Request/grant breaks protocol or AS does not support it. | Fix implementation/profile, never convert into a query containing an access token. |
| Infrastructure/timeout error | Unclear how far the AS processed the request. | Back off, honor deadline, never burst-retry or mint local tokens. |

**An `expired_token` error in the device flow does not mean access tokens issued to other sessions expired.** Nor does it necessarily mean the user's SSO session on their phone expired.

### 6.2. Case where user sees "Success" yet TV reports "Expired"

```text
10:00:00  TV displays user_code with 600s TTL
10:09:58  User clicks Agree on phone
10:10:00  Device code expires
10:10:03  TV polls -> expired_token
```

Safe behavior: **do not issue tokens for the old code past the deadline**. The UI should gently explain "Code expired, please get a new code", and may retain the signed-in user AS session to reduce friction for the next authorization attempt, depending on policy. Never stretch `device_code` lifetime to "match" the browser's success banner.

## 7. How does device code `expires_in` differ from other token lifetimes?

The same key name appears in two **different responses**:

```text
1) Device authorization response
   device_code, user_code, expires_in=600, interval=5
   -> 600s is the window to complete the device flow.

2) Token response after authorization succeeds
   access_token, token_type=Bearer, expires_in=900
   -> 900s is the access token lifetime.
```

| Credential/session | Managed by | Purpose | What invalidates it? |
|---|---|---|---|
| **`device_code`** | AS | Polled by client to exchange for tokens **after approval**. | `expires_in`, denial/revocation, or redeemed once. |
| **`user_code`** | AS | Entered/confirmed by user at verification UI. | Same transaction lifetime `expires_in`, or transaction ended. |
| **AS authorization/login session** | AS/IdP | Authenticates user/SSO. | Session TTL, inactivity, logout, revoke, assurance policy; independent of device TTL. |
| **OAuth access token** | Issued by AS; verified by RS | Calls exact API/audience per scope. | `exp`/`expires_in`, revocation/status, or additional policies. |
| **Refresh token** | AS | Requests new access tokens per grant when issued. | TTL/absolute expiry, rotation/reuse detection, revocation, and client binding. |
| **OIDC ID Token** | OP/AS | Client verifies user authentication result per profile. | `exp`, issuer/audience/nonce, and OIDC rules. |

After the device flow succeeds, the AS may issue a JWT or opaque access token, with or without a refresh token depending on grant/client/policy. **`device_code` does not become a refresh token**; the client must not use it to request access tokens repeatedly after redemption.

### 7.1. Audience and scope do not change automatically just because the user entered a code

Suppose the device client asks for `orders:read` for the Orders API:

```text
client_id: smart-tv
requested scope: orders:read
intended resource: api://orders

User authenticates and approves -> AS may issue AT:
iss:   https://identity.example.com
aud:   api://orders
scope: orders:read
```

The client cannot take `user_code` and alter the token request to self-request `orders:admin` or a token for the Billing API. The AS constrains permissions by grant/client/consent; the RS checks `iss`, `aud`, token type, timestamps, scope, and owner/tenant/object policy.

## 8. AS implementing expiry and one-time redemption safely

The Device Authorization Grant often runs across **multiple AS instances** sharing a database/cache. The issue goes beyond comparing clocks: the AS must ensure **an expired code can never mint tokens**, even if approval and polling arrive concurrently.

### 8.1. Illustrative transaction record

```json
{
  "device_code_ref": "hmac-ref-8f63",
  "user_code_ref": "lookup-ref-a731",
  "client_id": "smart-tv",
  "issuer": "https://identity.example.com",
  "authorized_resource": "api://orders",
  "requested_scopes": ["orders:read"],
  "issued_at": "2027-01-15T10:00:00Z",
  "expires_at": "2027-01-15T10:10:00Z",
  "interval_seconds": 5,
  "state": "PENDING",
  "approved_subject_ref": null,
  "redeemed_at": null
}
```

This is an **illustrative schema**, not an RFC-required database layout. In real implementations:

- **Never write raw `device_code`, `user_code`, refresh token, or access token to logs.** Code lookups can rely on HMAC/hash references for high-entropy random tokens; user codes need safe lookup mechanisms and rate limiting.
- Store `expires_at` or `issued_at + TTL` in a trusted source; never let clients request TTL extensions via query parameters.
- Bind the transaction to client registration, requested scope/resource, issuer, and authorized subject only after the user finishes.
- Track states `PENDING`, `APPROVED`, `DENIED`, `EXPIRED`, `REDEEMED`, or equivalents.
- Set TTL/indexes/cleanup for abandoned transactions. **Deleting records post-expiry** is a storage decision; the endpoint must still return the proper error and never treat a missing-record code as valid.

### 8.2. Deadlines across multiple AS nodes

If node A issues codes, node B handles user code entry, and node C handles polling, they must agree on:

1. **Expiration time:** UTC timestamps or a trusted consistent clock mechanism, with explicit clock-skew policy.
2. **Source of truth:** database/transaction store with required consistency; never let stale caches allow expired codes to pass.
3. **One-time operation:** only one node may transition `APPROVED → REDEEMED` and issue tokens.
4. **Access checks:** polling requests must match the right client, not merely rely on the `device_code` string at the business layer.
5. **Failure policy:** if DB connectivity drops or state is unknown, **fail closed**; never assume APPROVED.

For TTL, **the AS-enforced timestamp is decisive**. A client might show "10 seconds left" during slow networking, yet the AS rightfully rejects once its deadline passes.

### 8.3. Java pseudocode: checking expiration at the token endpoint

```java
// Illustrative pseudocode, NOT an API of any specific OAuth framework.
TokenEndpointResult pollDeviceCode(DevicePollRequest req,
                                  AuthenticatedClient client) {
    String ref = secureDeviceCodeReference(req.deviceCode());

    // Transaction lock or compare-and-swap must work across AS nodes.
    return transaction.execute(() -> {
        DeviceGrant grant = deviceGrants.findByRefForUpdate(ref)
            .orElseThrow(InvalidDeviceGrantException::new);

        requireBoundToClient(grant, client);
        Instant now = trustedClock.instant();

        // Check expiry on EVERY poll before the success branch.
        if (!now.isBefore(grant.expiresAt())) {
            deviceGrants.markExpiredIfNotRedeemed(grant.id());
            return TokenEndpointResult.error("expired_token");
        }

        if (grant.state() == DENIED) {
            return TokenEndpointResult.error("access_denied");
        }
        if (grant.state() == REDEEMED) {
            return TokenEndpointResult.error("invalid_grant");
        }

        // Rate/polling interval can be checked in a dedicated layer
        // and return slow_down before returning tokens if poll violates policy.
        if (pollingPolicy.requiresSlowDown(grant, now)) {
            pollingPolicy.recordSlowDown(grant.id(), now);
            return TokenEndpointResult.error("slow_down");
        }
        pollingPolicy.recordPoll(grant.id(), now);

        if (grant.state() == PENDING) {
            return TokenEndpointResult.error("authorization_pending");
        }
        requireState(grant, APPROVED);
        requireGrantConsentAndResourceStillValid(grant);

        // Only a single transaction is allowed to redeem successfully.
        deviceGrants.markRedeemed(grant.id(), now);
        MintedTokens tokens = tokenIssuer.mintForApprovedGrant(grant);
        audit.outboxDeviceGrantRedeemed(grant.safeReference());
        return TokenEndpointResult.success(tokens);
    }); // Return HTTP success only after commit succeeds.
}
```

**Special note:** the example intentionally returns a **business result** from the transaction instead of throwing an exception right after writing `markExpiredIfNotRedeemed`, avoiding the framework **rolling back the state update**. Real applications must control commits, token-signing errors, transaction boundaries/outbox, concurrency, and response protection; do not copy pseudocode straight into production.

**Condition order matters:** the code **cannot** reach `mintForApprovedGrant` before verifying expiry and authorization. For a code already REDEEMED while still within its window, never issue tokens a second time. If an idempotency policy is used to handle lost responses, token replay/response caching must be safely designed and bound to the right client/transaction; that is not an automatic RFC 8628 behavior without extra safeguards.

### 8.4. Atomic approval at the verification endpoint

Where the user enters `user_code`, the AS must:

```text
1. Rate-limit user_code lookups and verify user login/session.
2. Find exact PENDING transaction by user_code; check expires_at.
3. Display client/device/requested scopes from registered data.
4. User confirms or denies; never approve per another page's self-claimed request.
5. Atomic: PENDING -> APPROVED or DENIED (only while unexpired).
6. If expired: show code expired, do not transition back to APPROVED.
```

The user clicking confirm in the browser **must not shift the expiry deadline forward**. Approval is stored with the verified subject and grant; the device continues polling, and the AS validates lifetime again **at the moment of token exchange**.

## 9. Client polls on schedule and stops on time

A device client can build a polling loop with a timer and state machine, avoiding pitfalls: immediate retry, resetting TTL on network loss, ignoring `slow_down`, or continuing to poll after `expired_token`.

### Java pseudocode: polling loop

```java
// Pseudocode: blocking sleep and class names simplified to teach the logic.
DeviceAuthorization started = authorizationServer.startDeviceGrant(clientId);

if (started.expiresInSeconds() <= 0) {
    throw new ProtocolException("Invalid device authorization response");
}

long deadlineNanos = monotonicClock.nanoTime()
    + secondsToNanos(started.expiresInSeconds());
long intervalSeconds = started.intervalSeconds().orElse(5L);
if (intervalSeconds <= 0) {
    throw new ProtocolException("Invalid poll interval");
}

ui.showUserCode(started.userCode(),
                started.verificationUri(),
                started.expiresInSeconds());

while (monotonicClock.nanoTime() < deadlineNanos) {
    sleepUntilNextAllowedPoll(intervalSeconds, deadlineNanos);
    if (monotonicClock.nanoTime() >= deadlineNanos) {
        break;
    }

    PollResult response;
    try {
        response = authorizationServer.pollTokenEndpoint(
            started.deviceCode(), clientId
        );
    } catch (TransientNetworkException ex) {
        intervalSeconds = networkBackoff.increase(intervalSeconds);
        continue; // Do not ignore expiry.
    }

    if (response.isTokenSuccess()) {
        tokenVault.store(response.tokens());
        ui.showAuthorized();
        return;
    }

    switch (response.oauthError()) {
        case "authorization_pending":
            break; // Keep current polling interval.
        case "slow_down":
            intervalSeconds += 5L; // RFC 8628.
            break;
        case "expired_token":
            ui.showCodeExpired();
            return; // Mandatory stop for this code.
        case "access_denied":
            ui.showAuthorizationDenied();
            return;
        default:
            ui.showSafeFailure();
            return; // Do not guess errors or retry infinitely.
    }
}
ui.showCodeExpired(); // Never self-extend code; can start a new flow.
```

**Illustrative nature:** `sleepUntilNextAllowedPoll` must be implemented properly to space requests from send time and avoid concurrent requests; `secondsToNanos` must guard against overflow on untrusted input. Many clients use an async scheduler, cancellation token, and jittered retries instead of `sleep`.

### 9.1. What does an `authorization_pending` response mean?

It only means **the AS does not yet have a completed authorization at the time of polling**. The client should not:

- Force the user to enter a password on the TV to speed up.
- Skip consent because `user_code` matched.
- Send 100 requests/second in a row for "real-time updates".
- Fabricate an access token from an `authorization_pending` response.

### 9.2. When time runs out before `expired_token` is seen

The client can still **proactively stop polling** once its estimated deadline passes. It is not required to send one more request solely to receive `expired_token`, especially if the device is offline. The AS is the final authority on the deadline, yet the client should stop on time to avoid generating load and a UX stuck "waiting on a dead code".

## 10. Threat model: what risks increase when codes live too long?

### 10.1. Phishing/remote authorization

An attacker can initiate device authorization on **the attacker's device**, send the attacker's user code to a victim, and trick the victim into entering the code on the real AS page. If the victim approves, **the attacker's device** can receive access tokens for the newly issued grant.

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker device
    participant AS as Authorization Server
    participant V as Victim / Browser
    A->>AS: Request device_code_A + user_code_A
    AS-->>A: Return codes + TTL
    A-->>V: Trick victim into entering user_code_A
    V->>AS: Open valid AS page and enter code
    AS-->>V: Display device/client and requested scopes
    Note over V,AS: User must verify code/device<br/>and deny if not self-initiated
    alt Victim mistakenly approves
        V->>AS: Consent for transaction A
        A->>AS: Poll before deadline
        AS-->>A: Risk of receiving access token
    else Victim spots device mismatch
        V->>AS: Deny
        A->>AS: Poll
        AS-->>A: access_denied
    end
```

**The catch:** The verification URL may be the **real AS domain**, yet **the underlying transaction belongs to the attacker's device**. Checking the domain name alone is insufficient; the user must compare the code displayed on the device they are **actually linking**, the registered client/device, and the requested permissions. Overly long code TTLs widen the attacker's window to trick the victim.

**Never approve a code someone sent via chat/email/phone** unless you actively initiated pairing on your own device. The AS page should clearly explain the consequences of granting access and make cancellation easy.

### 10.2. User-code guessing and brute force

`user_code` is designed to be **short for human entry**, without the same unpredictability as `device_code`. The AS must curb guessing and code-entry abuse:

- Choose user codes with entropy suited to lifetime and traffic, avoiding sequential/predictable codes.
- Rate-limit by session, account, device risk, IP address, and other trusted signals; do not rely on IP alone behind NAT/shared networks.
- Cap wrong attempts and return neutral responses so the endpoint does not become an active-code oracle.
- Never let one active user code map ambiguously to multiple transactions.
- Expire/purge mappings promptly; never use expired codes to approve new sessions.
- Monitor anomalous behavior without logging raw user codes in broad-access logs.

For `device_code`, the AS should issue **high-entropy random** strings. Possessing only a user code does not let a client fetch tokens from the token endpoint; possessing only a device code does not mean the user has approved.

### 10.3. Risks from `verification_uri_complete` and QR

`verification_uri_complete` improves UX, yet because it carries a user code, it must be handled like a **sensitive pairing link**:

- Use **HTTPS** and a trusted AS domain.
- Never attach access tokens, refresh tokens, or raw `device_code` to QR codes.
- Never copy the full URL into trackers, unintended redirects, or support tickets.
- Verification page displays **device/client/scopes** based on AS-verified metadata, never trusting attacker-supplied device names.
- Users still need to **cross-check the code** shown on their device, even when the link/QR pre-filled the user code.

### 10.4. Token exfiltration and browser-to-device boundaries

Users authenticate at the AS/IdP on a phone; **the TV never needs that browser's password or session cookie**. The token response is returned by the AS **directly to the polling device client** after valid approval, rather than having the browser copy a bearer token to the TV via URL.

If an access token is issued, the TV must store it at the platform's protection level and delete/revoke on logout. A refresh token issued when policy allows must be kept confidential, bound to the client/grant, and use rotation or sender-constraining per public-client security requirements (RFC 9700), never substituting `device_code` as a refresh token.

## 11. Security logging and lifetime observability

An AS needs visibility into which clients poll too fast, which codes frequently expire, and signs of user-code probing; however, logging leaks codes if poorly governed.

### Internal event template

```json
{
  "event_type": "DEVICE_CODE_EXPIRED",
  "event_id": "evt-83be09",
  "correlation_id": "req-38c1a2",
  "issuer": "https://identity.example.com",
  "client_id": "smart-tv",
  "device_grant_ref": "hmac-ref-8f63",
  "age_seconds": 600,
  "expires_in_original": 600,
  "last_poll_outcome": "expired_token",
  "occurred_at": "2027-01-15T10:10:01Z"
}
```

This schema is **illustrative**, not a standard RFC event. `device_grant_ref` is a **safe reference**, not a raw device code or user code.

| Signal | Possible meaning | Action |
|---|---|---|
| Rising `expired_token` rate. | TTL too short for UX, slow network, long MFA, unfamiliar users, or device client bug. | Analyze by client/build/environment; do not jump to attack conclusions. |
| Many `slow_down` events on one client version. | Polling ignores `interval`, retry storm, or scheduler bug. | Check client algorithm, server rate policy, and backoff. |
| Many failed user-code lookups. | User typos, hard-to-read UX, or code guessing. | Rate-limit, check risk, improve display, do not log raw codes. |
| Approval succeeded yet no token redemption before expiry. | Device offline, polling too sparse, browser approved near deadline. | "Code expired" UX, monitor latency, do not arbitrarily extend old codes. |
| Same `device_code` exchanged twice. | Retry after lost response or replay. | Allow only one exchange; investigate via safe reference. |
| Codes stay PENDING past cleanup time. | TTL/index/cleanup failure, data accumulation. | Fix retention/expiry and test fail-closed behavior. |

**Never log** raw `device_code`, `user_code`, `verification_uri_complete` containing codes, bearer access tokens, refresh tokens, `Authorization` headers, session cookies, or session assertions to tracing/APM/crash reporting. Never use codes as metric labels due to long retention and broad dashboard sharing.

### 11.1. Linking via correlation ID

A flow may span a device authorization request, multiple token polls, a user verification session, and token issuance. Use a **grant reference** alongside a correlation ID in protected audit stores to link steps instead of logging raw pairing codes.

If `client_id` is unauthenticated (public client), logs must distinguish **self-asserted values** from **verified/registered clients**. Never treat a client ID parameter as proof of who holds a real physical device.

## 12. Operational scenarios and user experience

A device may poll strictly per RFC while still giving users a confusing UX. In Device Authorization design, **code lifecycle** and **display state** must align.

### 12.1. User has not opened the verification page

TV displays:

```text
Link your device

1. On your phone or computer, open:
   https://identity.example.com/device
2. Enter the code:
   ABCD-EFGH

Code valid for: about 10 minutes
```

The TV polls at `interval`, receives `authorization_pending`, and stays on the waiting screen. When the countdown ends, the TV **stops firing rapid requests** and lets the user explicitly initiate a fresh code.

Never display raw `device_code` on screen or debug consoles. The user code should be legible/easy to type, while the screen also warns to confirm only when the user themselves is linking their own device.

### 12.2. User enters the code too late

User opens the verification URI after the code expires:

- AS displays "Code expired" or equivalent message and refuses to confirm the old code.
- Device receives `expired_token` or finishes locally at deadline, displaying instructions to get a new code.
- If the user just succeeded in signing in to the AS, the login session **may remain valid**, yet it never revives the old device transaction.
- Device client creates a **new device authorization request**, fetching fresh `device_code`, `user_code`, and `expires_in` subject to AS initiation/rate-limit controls.

### 12.3. User enters valid code yet denies consent

AS marks the transaction DENIED, and the token endpoint returns `access_denied` per RFC 8628. The client **stops polling**. Do not wait for expiration assuming the user changed their mind; retrying requires a **new authorization transaction** actively triggered by the user.

### 12.4. User confirms, yet TV loses connectivity

Suppose approval arrived before the deadline, but the TV is offline until after the code expires:

- The AS has no reason to push an access token through the user's browser or keep the code alive forever.
- When the TV comes back and polls with the old device code, the AS returns `expired_token`.
- The TV prompts to generate a new code; the AS may reuse the browser session during the fresh verification if policy permits.
- Never return tokens for the old transaction merely because approval was recorded prior to expiry.

### 12.5. Device code redeemed yet response lost

```text
AS: APPROVED + code unexpired
Device: polls /token
AS: atomic REDEEMED, commits token issuance
Network: AT/RT response lost
Device: retries same device_code
```

The AS **must not issue an independent token grant a second time** just because the client retried. An implementation might consider returning the same response via a thoroughly threat-modeled, secure idempotency mechanism, yet that is not mandatory default RFC 8628 behavior. By default, the client needs UX to handle "linking outcome uncertain" and initiate a fresh device authorization when needed.

### 12.6. Multiple screens/devices linking simultaneously

Each TV needs its own transaction and `device_code`/`user_code`. If a user has two TVs, the AS should show trusted client/device metadata so the user can tell them apart. Never share a `user_code` across two screens or copy grants/tokens to another device after one code is approved.

## 13. Anti-patterns to eliminate

| Anti-pattern | Consequence | Proper design |
|---|---|---|
| Treating `expires_in` in device authorization response as access token TTL. | Client refreshes at wrong times, premature/mistaken expiry. | Separate **authorization code** TTL from **access token** TTL across the two responses. |
| User code expired yet AS still allows entry/approval. | Old code can be used to mint tokens past the trusted window. | Check deadline at both verification endpoint and token endpoint. |
| User approved before deadline so AS lets polling **after deadline** get tokens. | Breaks lifetime contract; widens code exploitation window. | Token exchange still checks `expires_at`. |
| Upon receiving `expired_token`, client keeps polling old code. | Unnecessary load, zero chance of safe success. | Stop polling; start new transaction only if user wants to continue. |
| When `interval` is omitted, client polls continuously. | Request storm, rate-limited, or AS pressure. | Use default **5 seconds** per RFC 8628. |
| Receiving `slow_down` without increasing poll spacing. | Violates AS directive; keeps getting blocked/DoS'd. | Add **5 seconds** each time `slow_down` is received. |
| Network drop followed by immediate repeated retries. | Traffic spike, compounding errors and rate limits. | Backoff, jitter, and preserve deadline. |
| AS treats valid user code entry as sufficient to mint tokens to browser. | Confuses user verification with device token exchange. | Browser performs approval; device client polls and AS validates full eligibility. |
| Sharing one `device_code` across multiple TVs/sessions. | Breaks device isolation and audit/revocation capability. | Dedicated transaction/code per request. |
| Letting one device code exchange for tokens twice. | Replay, creating unintended extra tokens/sessions. | Atomic one-time redemption on shared state store. |
| Low-entropy codes without rate limits on user-code entry. | Guessing/credential abuse. | CSPRNG, attempt limits, and context checks. |
| QR containing raw `device_code` or access token. | Credential leak usable to fetch/call APIs. | Use verification URI/user code per contract only, prevent URL exposure. |
| Approving any code sent by a stranger because the AS domain is real. | Remote device phishing: token issued to attacker's device. | Cross-check user code, device/client, and AS-verified scope. |
| Using self-asserted `client_id` as hard proof of device origin. | Attackers spoof public client registrations. | Assess client binding/metadata/attestation per capability and threat model. |
| Using long code TTLs to "reduce logins". | Extends phishing and guessing windows. | Optimize UX via sessions/flow design, not endless code lifetimes. |
| Revoking refresh token and assuming old JWT access tokens die immediately. | Old tokens may still be accepted by RS until `exp`. | Appropriate TTLs, RS revocation/denylist/introspection when needed. |

## 14. Mandatory test matrix

Simulated test environment setup:

```text
Device client:      smart-tv (public)
Issuer:             https://identity.example.com
Device authorization TTL: 600s (example)
Polling interval:   5s (example)
Resource:           api://orders
Requested scope:    orders:read
Device transaction: device_code_D, user_code_U
```

| Scenario | Expected result |
|---|---|
| AS returns response with `device_code`, `user_code`, `verification_uri`, `expires_in=600`. | Client displays user code/URI, calculates deadline; does not use code as access token. |
| Response missing required `expires_in` field. | Client rejects or handles protocol error safely, never assuming infinite lifetime. |
| Response omits `interval`. | Client defaults to polling **no faster than 5 seconds**. |
| Response has `interval=12`. | Client polls at least every 12 seconds, never resets to 5. |
| Polling before approval, code unexpired. | AS returns `authorization_pending`, issues no AT/RT. |
| Polling faster than interval. | AS may return `slow_down`; client increases interval by 5 seconds. |
| Two consecutive `slow_down` responses starting from 5 seconds. | Client applies at least 15 seconds before next poll per cumulative rule. |
| Repeated network timeouts. | Client backs off and honors deadline; never retries infinitely or resets TTL. |
| User enters right user code and approves before expiry; device polls shortly after before deadline. | AS checks state/permissions, issues tokens **once**, code becomes consumed. |
| User enters right user code after expiry. | Verification endpoint rejects expired code, never flips back to APPROVED. |
| User approves before expiry yet device polls after deadline. | AS returns `expired_token`, issues no tokens despite earlier approval. |
| Device polls after deadline while still PENDING. | `expired_token`; client stops polling. |
| Device polls right at deadline across multiple AS nodes. | Consistent decision per AS clock/transaction; **no tokens minted past deadline**. |
| User denies consent. | AS returns `access_denied` in polling, client stops. |
| Client A's device code brought to token endpoint by Client B. | AS rejects per client binding, issues no tokens. |
| Already REDEEMED code re-presented at token endpoint. | No second token grant issued, anti-replay enforced. |
| Two concurrent token polls with same APPROVED device code on two AS nodes. | Only **one** request succeeds in redeeming. |
| AS cannot reach trusted state store/clock. | Fail closed, never treat code as unexpired/APPROVED and issue tokens. |
| Using TV A's user code while browser displays TV B's name. | Verification UI helps user spot mismatch and allows denial. |
| Attacker tries many random user codes. | Rate limit, leaks neither which codes are active nor which account is logged in. |
| QR contains `verification_uri_complete`. | Contains only needed URI/user code, HTTPS, user still has code/device verification step. |
| AS sends `expires_in=600` then token endpoint returns AT `expires_in=900`. | Client distinguishes the two lifetimes by response and purpose. |
| Access token issued for Orders brought to Billing API. | Billing rejects wrong `aud` despite unexpired JWT/valid signature. |
| Device client receives token then user logs out of TV. | Delete client tokens, revoke session/refresh token per policy; assess still-valid ATs. |
| Raw device code or user code appears in logs/traces. | Security test fails; masking/redaction required across all layers. |

### Testing timestamp boundaries

If `expires_at=10:10:00Z`, unit tests can inject a **controllable clock** and issue three requests:

```text
09:59:59Z  -> transaction not necessarily issued yet
10:09:59Z  -> code may still be valid, if other conditions PASS
10:10:00Z  -> deadline reached, must reject per expiry policy
10:10:01Z  -> code expired, cannot redeem
```

Values above illustrate boundaries, not real session timestamps. Tests must ensure identical time comparisons across **verification endpoint**, **token endpoint**, and AS nodes.

### Unit test pseudocode

```java
// Illustrative test doubles; not standalone compilable code.
@Test
void pendingCodeDoesNotIssueTokens() {
    asClock.set("2027-01-15T10:01:00Z");
    assertOAuthError("authorization_pending",
        () -> tokenEndpoint.poll(deviceCodeD, smartTvClient));
}

@Test
void approvedCodeExpiresAtDeadline() {
    deviceGrantStore.markApproved(deviceCodeD, user42);
    asClock.set("2027-01-15T10:10:00Z");
    assertOAuthError("expired_token",
        () -> tokenEndpoint.poll(deviceCodeD, smartTvClient));
}

@Test
void sameDeviceCodeCanRedeemOnlyOnce() {
    deviceGrantStore.markApproved(deviceCodeD, user42);
    asClock.set("2027-01-15T10:09:30Z");
    assertSuccess(tokenEndpoint.poll(deviceCodeD, smartTvClient));
    assertNoSecondTokenIssuance(
        () -> tokenEndpoint.poll(deviceCodeD, smartTvClient));
}

@Test
void slowDownIncreasesPollingInterval() {
    clientPolling.startWithIntervalSeconds(5);
    clientPolling.acceptError("slow_down");
    assertEquals(10, clientPolling.intervalSeconds());
}
```

For concurrency tests, send two requests with the same device code to **two AS instances** sharing the same transaction store and assert the invariant **one successful redemption**. Do not test solely in one JVM using `synchronized`.

## 15. Self-check questions

1. Where and by whom are `device_code` and `user_code` used?
2. **Which codes** does `expires_in` in the device authorization response limit?
3. If `expires_in=600`, does the issued access token live for exactly 600 seconds?
4. When the user has not approved yet, which polling error does the AS return and what should the client do?
5. If the AS omits `interval`, how many seconds must the client poll at?
6. If the initial interval is 5 seconds and two `slow_down` responses arrive, what is the new minimum interval?
7. When the client receives `expired_token`, can it continue polling the old code waiting for the user to finish entering it?
8. User approves before the deadline, but the TV is offline and polls after the deadline: may the AS issue an AT?
9. Why must a REDEEMED code be rejected even with several minutes left on the clock?
10. What extra protections does a short, easy-to-type user code need?
11. QR `verification_uri_complete` pre-fills the code; why must the user still confirm the right device?
12. Does the device flow let the TV collect the user's password and forward it to the token endpoint?
13. Device client receives a JWT with `aud=api://orders`; can the Billing API accept this token because of the same issuer?
14. If the AS revokes the refresh family after logout, do previously issued JWT access tokens immediately become invalid?
15. When the token endpoint experiences a DB error, should expiry checks be skipped to reduce failed logins?

**Suggested answers:**

1. `device_code` is presented by the device client at the token endpoint; `user_code` is entered by the user at the AS's verification URI.
2. Both **`device_code` and `user_code`** within the same device authorization transaction.
3. No. The access token has its own TTL from the token response and `exp`/policy.
4. `authorization_pending`; continue polling, no faster than `interval` and within the allowed lifetime.
5. **5 seconds** per RFC 8628 §3.5.
6. At least **15 seconds** because each `slow_down` adds 5 seconds.
7. No. Must stop the old code; if needed, initiate a new device authorization.
8. No, the code is expired at token exchange even though approval was recorded earlier.
9. Single-use codes prevent replay/issuing multiple token grants.
10. CSPRNG/appropriate entropy, short lifetime, rate limiting, attempt caps, anti-oracle, and context verification.
11. The real AS domain can still hold an attacker's transaction; the user needs to match code/device/client/scope against the device they are linking.
12. No. The user authenticates with the AS/IdP in a separate browser; the TV only displays code/URI and polls.
13. No. Billing rejects because the audience is not intended for that API.
14. Not necessarily. JWTs may remain valid at the RS until `exp` without additional state/denylist/introspection.
15. No. **Fail closed** to avoid issuing tokens for expired, already-redeemed, or unapproved codes.

## 16. Implementation checklist

- [ ] Device Authorization response includes `device_code`, `user_code`, `verification_uri`, **mandatory `expires_in`**; `interval` and `verification_uri_complete` as appropriate.
- [ ] Understand `expires_in` is the lifetime of **device code and user code**, not confused with AT/RT or AS session TTL.
- [ ] AS stores trusted deadline, binds codes to client/grant/scope/resource, and accepts only within validity window.
- [ ] Client uses monotonic elapsed time where supported, displays estimated expiry, and **never self-extends expiry**.
- [ ] Verification endpoint rejects expired user codes, enforces user login/consent, and checks transaction state.
- [ ] Token endpoint **checks expiry on every poll**, even when APPROVED; never mints tokens past deadline.
- [ ] Client stops polling on `expired_token`, `access_denied`, or estimated expiry; creates new codes only in a new transaction.
- [ ] `authorization_pending` permits waiting; **`slow_down` adds 5 seconds to interval**; omitted `interval` defaults to 5 seconds.
- [ ] On timeout/network errors, reduce polling cadence via backoff, never reset deadline, never burst-retry.
- [ ] Single-use redemption enforced atomically across multiple AS nodes, never issuing two token grants from the same device code.
- [ ] Use CSPRNG/high entropy for `device_code`, sufficiently unpredictable user codes, and rate limiting on code-entry page.
- [ ] Never treat a shared client secret inside TV/public client firmware as confidential; AS verifies client binding per registration/profile.
- [ ] Verification page uses HTTPS, trusted client/device metadata, and user **cross-checks code with their own device** to reduce remote phishing.
- [ ] If QR/`verification_uri_complete` is used, carry only the user code per contract and minimize log/referrer exposure; never put raw device code/AT/RT in URLs.
- [ ] Never let device codes live indefinitely, revive old codes post-expiry, or swap old codes onto new transactions.
- [ ] Never log raw device code, user code, access/refresh tokens, `Authorization` headers, session cookies, passwords, or OTPs.
- [ ] Post-issuance, client and RS manage JWT/opaque access tokens with exact issuer, audience, scope, TTL, and object-level permissions.
- [ ] If the AS issues refresh tokens to public device clients, protect storage, client/grant binding, rotation, or sender-constraining per RFC 9700 and policy.
- [ ] Test expiry boundaries, approvals near deadline, concurrent polls, replay of redeemed codes, polling intervals, network errors, and code guessing.
- [ ] UX explains expired codes and guides generating new ones; never pushes users to give passwords to the device app or approve codes sent by strangers.

## Foundational materials

- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** `3.1` device authorization request; **`3.2` response `device_code`/`user_code`/`verification_uri`/`expires_in`/`interval`**; `3.4` token request; **`3.5` polling, `slow_down`, and `expired_token`**; `5` security considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** AS/client/RS roles, token endpoint, Bearer tokens, grants, and client authentication.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending bearer access tokens via `Authorization` header and TLS, avoiding query strings.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** client/grant protection, refresh token rotation or sender-constraining for public clients, anti-replay, and dropping ROPC.
- **RFC 7662 / RFC 7009:** Token Introspection and Token Revocation, checking access token status or revoking per profile.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens, validating `iss`, `aud`, `exp`, token type, and scope.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** scoping audience/resource when supported by the AS.
- **RFC 9449 / RFC 8705:** DPoP and mTLS sender-constrained tokens when supported by the profile.
- **OpenID Connect Core 1.0:** ID Token and user authentication at the OP if the system integrates OIDC.
- **OWASP OAuth 2.0 Cheat Sheet:** governing OAuth flows, client security, and token leakage prevention.

**Remember:** In the **Device Authorization Grant**, `expires_in` from **the device authorization response** is the lifetime of **both `device_code` and `user_code`**, not the access token. The client polls only within that window, at least **5 seconds when `interval` is absent**, adding **5 seconds** after each `slow_down`, and **completely stopping old codes** upon encountering `expired_token`. The AS must validate expiry at both verification and token endpoints, bind the right client/grant, enforce **one-time redemption**, and never issue tokens for expired transactions even if the user signed in. After success, access/refresh tokens continue with their own lifecycle, storage protection, revocation, and **issuer, audience, scope, lifetime, and per-resource permissions**.
