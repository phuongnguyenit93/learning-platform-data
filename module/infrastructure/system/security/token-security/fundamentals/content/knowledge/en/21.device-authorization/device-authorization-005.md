# Slow down response in OAuth 2.0 Device Authorization Grant

An application running on a smart TV, printer, IoT device, or CLI may lack a keyboard and suitable browser for users to sign in. **OAuth 2.0 Device Authorization Grant** (RFC 8628) allows the device to display a verification address and a short code while the user opens that address on a phone or computer to sign in and authorize. While waiting, the device must **poll** the authorization server's (AS) token endpoint to check whether the request has been approved.

The challenge is that the device does not know exactly **when the user will finish**. If a client calls the token endpoint continuously, a single device can generate considerable load on the AS; thousands of waiting TVs/CLIs turn into a **polling storm**. To control pacing, the AS can return the OAuth error code **`slow_down`**, instructing the client to **increase the spacing between polls**.

This lesson belongs to the **Device authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It focuses on the `slow_down` response per RFC 8628, algorithms for handling `interval` and timeouts, differences from `authorization_pending`/`access_denied`/`expired_token`, and placing polling behavior within the trust model, access/refresh token lifecycle, JWT/opaque tokens, audience/scope, storage, revocation, and theft/replay defense.

> **Most important rule:** when the token endpoint returns `slow_down`, the client **must increase the polling interval by 5 seconds** over the active interval, and **keep that new interval for all subsequent requests**. Each additional `slow_down` adds another 5 seconds. Never retry immediately just because the response says "error".

## 1. What problem does the Device Authorization Grant solve?

The Device Grant separates **the device requesting a token** from **the user agent where the user authenticates**. It is an OAuth authorization flow designed for input-constrained devices, not a way for apps to collect passwords and call the AS themselves.

Roles:

| Role | Function in Device Grant | Example |
| --- | --- | --- |
| **Resource owner** | User deciding whether to grant permissions to the client | Streaming account owner |
| **Device client** | Initiates device authorization, displays instructions, polls to receive tokens | Smart TV, CLI, printer |
| **Authorization server (AS)** | Issues `device_code`/`user_code`, authenticates user on verification page, tracks state, issues tokens | `https://auth.example.test` |
| **Resource server (RS)** | Permits resource access only when access token matches issuer/audience/scope/permissions | `media-api`, `printers-api` |
| **Browser/secondary device** | Renders verification page for the user | Phone opening the verification URI |

Devices are usually **public clients**, because app code and credentials embedded in firmware/binaries can be copied. Still, client type and client authentication requirements at the token endpoint must follow **actual registration/profile**; never embed a fixed `client_secret` in firmware and treat it as confidential authentication.

### 1.1. Overall flow

```mermaid
sequenceDiagram
    actor U as User
    participant D as Device/CLI client
    participant AS as Authorization Server
    participant B as Phone Browser
    participant RS as Resource Server

    D->>AS: POST device_authorization (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display URL and user_code
    par Device waits
        D->>AS: POST token endpoint (device_code)
        AS-->>D: authorization_pending
        Note over D: Wait at least interval
        D->>AS: Next poll
        AS-->>D: slow_down
        Note over D: Increase interval by 5 seconds; wait per new interval
    and User completes on browser
        U->>B: Open verification_uri and enter user_code
        B->>AS: Authenticate, review client info, and consent
        AS-->>B: Notify grant approved or denied
    end
    D->>AS: Poll after sufficiently long wait
    AS-->>D: Access token (and other tokens if permitted)
    D->>RS: Bearer/PoP access token with right audience
    RS->>RS: Validate token, scope, resource permissions
    RS-->>D: API response
```

**Two requests that must not be confused:**

1. **Device authorization request** sent to the **device authorization endpoint** to start the flow and obtain codes/instructions.
2. **Device token request** sent repeatedly to the **token endpoint** until approved, denied, expired, or the client stops waiting. **`slow_down` is a response from the token endpoint polling step**, not a normal signal from the `user_code` entry page.

## 2. Fields of the device authorization response

An illustrative initiation request:

```http
POST /oauth2/device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

client_id=tv-public-client&scope=media%3Aread
```

The AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<long-opaque-device-code>",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://auth.example.test/device",
  "verification_uri_complete": "https://auth.example.test/device?user_code=ABCD-EFGH",
  "expires_in": 900,
  "interval": 5
}
```

These values are **illustrative**. A real AS generates codes with appropriate entropy, lifetimes, and paths; the example here is not a usable credential.

| Field | Meaning | Usage requirements |
| --- | --- | --- |
| `device_code` | Unpredictable credential/handle representing the pending device request | **Send only to token endpoint**; keep secret, never show as a user code |
| `user_code` | Short code for the user to enter on another browser | Display legibly; AS must defend against guessing/brute force in verification flow |
| `verification_uri` | Address the user opens to verify | Clearly show trusted HTTPS host; never take from untrusted sources |
| `verification_uri_complete` | Optional URI already containing `user_code` for QR/link convenience | Can render QR, yet user must confirm right device/app |
| `expires_in` | Lifetime of the **device authorization request/`device_code`**, in seconds | Client stores deadline and stops polling upon expiration |
| `interval` | **Minimum wait in seconds** between polling requests to the token endpoint | If absent, **RFC 8628 mandates the client default to 5 seconds** |

**Do not confuse `expires_in` at this step with `expires_in` in the access token response.** Same parameter name, different context: at initiation it is the device code lifetime; once the token endpoint issues tokens, it is the lifetime of the resulting access token.

### 2.1. Why are there both `device_code` and `user_code`?

`device_code` is a high-entropy value the client sends over the **back-channel** in polling requests. The user never needs to see it. `user_code` is shorter and designed for human typing, so guessing risk is higher and the AS must restrict attempt counts and lifetime.

Never use `user_code` in place of `device_code` for polling. Never put `device_code` into QR codes, public URLs, analytics, or UI. Conversely, seeing `user_code` **must not** directly grant resource access: the AS still must authenticate the resource owner, capture consent, and bind the device authorization session properly.

## 3. Polling at the token endpoint

The client sends the device grant type defined by RFC 8628:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code
&device_code=<long-opaque-device-code>
&client_id=tv-public-client
```

The body is line-wrapped in the example for readability; real requests must be properly form-encoded. For confidential clients, if registration/profile requires it, the client must also authenticate with the AS using the corresponding method. **Never put the device code in a query string** or a header forwarded to an RS.

Before the user completes verification, the token endpoint may return:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"authorization_pending"}
```

The client **must not poll continuously** after this response; it must wait at least `interval`. If the AS detects the client polling too rapidly or needs to shed load, the response may be:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"slow_down"}
```

**`slow_down` is the JSON `error` body value of an OAuth device token request**, not HTTP status code `429`, not an access token, and not `invalid_grant`. In implementations with additional HTTP rate limiting, status codes/headers may differ per contract; the client must still obey **RFC 8628's `slow_down` rule** when received.

## 4. Exact semantics of `slow_down`

Per **RFC 8628, section 3.5**, when the token endpoint returns `slow_down`, the client continues polling but **MUST increase the polling interval by 5 seconds for the next request and all subsequent requests**. Interpret this as a **cumulative interval**, not a one-time 5-second delay.

Suppose `interval=5`:

```text
Initialize: currentInterval = 5s

authorization_pending -> keep currentInterval = 5s
slow_down             -> currentInterval = 10s
authorization_pending -> keep currentInterval = 10s
slow_down             -> currentInterval = 15s
authorization_pending -> keep currentInterval = 15s
```

If the server omits the initial `interval`, the client also starts at **5 seconds** per RFC 8628's default. If the server sends `interval=8`, the first `slow_down` raises it to **13 seconds**, the next raises it to **18 seconds**, never reverting to 5 seconds.

### 4.1. Formula and invariant

```text
initialInterval =
    deviceResponse.interval if present
    else 5 seconds

currentInterval := initialInterval

On "authorization_pending":
    currentInterval stays unchanged

On "slow_down":
    currentInterval := currentInterval + 5 seconds

Before next poll:
    wait >= currentInterval
    and now < deviceCodeExpiresAt
```

**Invariant to test:** within a single device authorization transaction, `currentInterval` **never decreases** after `slow_down`. Never reset to the initial value after a subsequent `authorization_pending`, an HTTP timeout, a process retry, or a frontend UI re-render.

### 4.2. Concrete timeline

To see the adjustment clearly, suppose `interval=5` with near-instant request/response (real systems experience slight offsets due to network latency):

| Relative time | Client sends poll | Response | `currentInterval` after response | Earliest next poll |
| --- | --- | --- | --- | --- |
| `t=0s` | Poll #1 | `authorization_pending` | `5s` | `t=5s` |
| `t=5s` | Poll #2 | `slow_down` | **`10s`** | `t=15s` |
| `t=15s` | Poll #3 | `authorization_pending` | `10s` | `t=25s` |
| `t=25s` | Poll #4 | `slow_down` | **`15s`** | `t=40s` |
| `t=40s` | Poll #5 | `authorization_pending` | `15s` | `t=55s` |
| `t=55s` | Poll #6 | Success if user approved | Stop | No further polls |

Wait durations should be calculated conservatively **from when the previous request completed/response was processed** instead of launching a new request while an old one is in flight. The RFC sets a maximum polling rate (minimum interval); waiting longer is valid as long as it does not exceed the deadline or UX expectations.

### 4.3. What does `slow_down` leave unchanged?

Upon receiving `slow_down`:

- **Do not create a new device authorization** and do not reset `device_code`.
- **Do not force the user to re-enter `user_code`** just because polling must slow down.
- **Do not extend `expires_in` or the device code expiry**; expiration still counts from the initial authorization response.
- **Do not turn pending into denied**; the user can still complete authorization before the deadline.
- **Do not issue an access token or refresh token** simply because the client has waited long enough.
- **Do not alter scope/audience/grant/consent** of the transaction.

If the device displays "Waiting for confirmation", the UI can update local state **without calling the token endpoint frequently**. A countdown timer on the TV does not mean sending an HTTP request every second.

## 5. Distinguishing the four standard responses during polling

RFC 8628 defines four key error codes at the token endpoint when processing a device grant:

| `error` code | Meaning | Does the client keep polling? | Effect on interval |
| --- | --- | --- | --- |
| `authorization_pending` | User has not completed authorization | **Yes**, if device code is unexpired | Keep current interval |
| `slow_down` | Client polling too fast or AS requests lower cadence | **Yes**, if device code is unexpired | **Add 5 seconds, retain for future polls** |
| `access_denied` | Resource owner/AS denied request | **No** | Stop; never retry same device code |
| `expired_token` | Device code expired | **No** | Stop; must start new device flow if user requests |

These are **device grant token endpoint error codes**, not the same context as an `access_denied` redirected back to a client in the Authorization Code Flow.

### 5.1. `authorization_pending` does not mean a system failure

While the user is still reaching for their phone or typing the code, the AS returning `authorization_pending` is **normal**. The client keeps waiting per `interval`.

**Wrong:** interpreting the HTTP `400` of this response as "login failed", generating another device code, and showing a new user code. That confuses the user, multiplies transactions, and can worsen a polling storm.

### 5.2. `slow_down` is not a full stop command

The client still waits for the user to finish. Only **the token request schedule** changes. Do not force the user to re-login, do not call `/device_authorization` repeatedly, and do not use an old access token to "bypass" an unapproved state.

### 5.3. `access_denied` is terminal

If the user clicks "Don't allow" on the verification page or the AS denies by policy, the client must **stop polling that device code**. A denial must not be treated as "wait 5 more seconds and try again".

If the user actively wants to try again, the client can start **a new flow** and display a new `user_code` per policy; never loop silently to pressure the user into agreeing.

### 5.4. `expired_token` is terminal

Device authorization has an AS-managed deadline. When the AS returns `expired_token`, the client stops; never resend the same `device_code`, never bump `expires_in` locally, and never assume the user approved and the token is still "on its way".

Local clocks can drift, so **the AS is the final authority** on expiry. The client should still compute a deadline from `expires_in` to stop early and save resources, yet **never force the AS to accept an expired code**.

### 5.5. Other OAuth errors

`invalid_client`, `invalid_request`, `unsupported_grant_type`, `invalid_grant`, or AS-specific errors do not share `authorization_pending`'s continue-polling semantics. The client must classify errors per the **token endpoint contract**:

- Bad client authentication: do not retry infinitely with the same credentials.
- Bad grant/body/device code: do not wait and retry by default.
- AS outage/timeout: handle network failures separately (see below).
- Additional HTTP rate limit: honor `Retry-After` when present and policy-applicable, yet never poll faster than the cumulative `slow_down` interval.

**Fail closed:** never return fake tokens, never mark "signed in", and never widen grants when a response is unrecognized.

## 6. State model for a waiting device

```mermaid
stateDiagram-v2
    [*] --> DeviceRequested: POST device_authorization
    DeviceRequested --> Waiting: Receive device_code + user_code
    Waiting --> Polling: Poll due, code unexpired
    Polling --> Waiting: authorization_pending
    Polling --> WaitingSlow: slow_down, interval += 5s
    WaitingSlow --> Polling: Wait new interval
    Polling --> Authorized: Token response succeeds
    Polling --> Denied: access_denied
    Polling --> Expired: expired_token
    Waiting --> Expired: Local deadline reached
    WaitingSlow --> Expired: Local deadline reached
    Waiting --> Cancelled: User cancels on device
    WaitingSlow --> Cancelled: User cancels on device
    Polling --> Failed: Error prevents safe continuation
    Authorized --> [*]
    Denied --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Failed --> [*]
```

**`WaitingSlow` does not need to be a distinct database state**, yet implementations must track `currentInterval`, `nextPollAt`, and the backoff reason. Storing only a `PENDING` enum while forgetting the interval easily resets the cadence after a restart.

### 6.1. Minimum client-side state

```text
DeviceAuthorizationTransaction {
  client_id,
  as_issuer,
  token_endpoint,
  device_code_secret,
  user_code_for_display,
  verification_uri,
  requested_scope,
  requested_resource_if_supported,
  started_at,
  device_code_expires_at,
  current_poll_interval,
  next_poll_eligible_at,
  consecutive_network_timeouts,
  terminal_state
}
```

This model is illustrative only, not an RFC schema. If the client restarts, it may choose to **cancel the flow and ask the user to restart** instead of persisting `device_code` long-term. If resuming is needed, protect the device code in appropriate storage and restore the accumulated interval **without polling early**.

### 6.2. One transaction must have only one polling coordinator

Do not allow multiple threads, browser tabs, UI components, or replicas to poll **the same `device_code`**. One instance may wait a full 10 seconds while two other instances interleave requests and exceed the limit. Ensure:

- **Single-flight**: at most one token request in flight per device authorization transaction.
- Strong synchronization of `nextPollEligibleAt` and `currentInterval` if multiple processes exist.
- On success/denied/expired/cancelled: **stop all old polling schedules**.
- A slow/stale response arriving later must never resurrect a terminal transaction.
- When retrying after a network error, never send a second request while the previous one is still pending or has an indeterminate result.

## 7. Safe polling algorithm and Java example

The **Java pseudocode** below demonstrates RFC 8628 handling. Interfaces `DeviceAuthorization`, `DeviceTokenClient`, `PollResult`, `Scheduler`, and `TokenStore` are illustrative abstractions, not built-in Java or Spring Security APIs. The code is condensed to focus on intervals and cannot be copied straight to production.

```java
final class DevicePollingCoordinator {
    private final DeviceTokenClient tokenClient;
    private final Scheduler scheduler;
    private final Clock clock;
    private final TokenStore tokenStore;

    // Only one coordinator runs per device code.
    void start(DeviceAuthorization grant, String clientId) {
        long currentIntervalSeconds =
            grant.intervalSeconds().orElse(5L);
        Instant deadline = clock.instant()
            .plusSeconds(grant.expiresInSeconds());

        PollSession state = new PollSession(
            clientId,
            grant.deviceCode(),
            deadline,
            currentIntervalSeconds
        );
        // Not necessarily polling immediately; follow schedule and client policy.
        scheduler.schedule(() -> pollOnce(state), Duration.ZERO);
    }

    void pollOnce(PollSession state) {
        if (state.isTerminal()) {
            return;
        }
        if (!clock.instant().isBefore(state.deadline())) {
            state.finishExpired();
            return;
        }

        // Prevent concurrent polls for the same device_code.
        if (!state.tryMarkInFlight()) {
            return;
        }

        PollResult result;
        try {
            result = tokenClient.pollDeviceGrant(
                state.clientId(), state.deviceCode()
            );
        } catch (NetworkTimeout timeout) {
            state.clearInFlight();
            state.increaseNetworkBackoff();
            // Retry slower, never less than RFC interval.
            scheduleIfStillValid(state,
                state.effectiveDelayAfterTimeout());
            return;
        } catch (NetworkError error) {
            state.clearInFlight();
            state.handleTransportError(error);
            return;
        }

        state.clearInFlight();
        if (state.isTerminal()) {
            return;
        }

        switch (result.kind()) {
            case AUTHORIZATION_PENDING -> {
                state.resetNetworkTimeoutCount();
                scheduleIfStillValid(
                    state,
                    Duration.ofSeconds(state.currentIntervalSeconds())
                );
            }
            case SLOW_DOWN -> {
                // RFC 8628: add 5s each time, keep for subsequent requests.
                state.increasePollingIntervalByFiveSeconds();
                state.resetNetworkTimeoutCount();
                scheduleIfStillValid(
                    state,
                    Duration.ofSeconds(state.currentIntervalSeconds())
                );
            }
            case ACCESS_DENIED -> state.finishDenied();
            case EXPIRED_TOKEN -> state.finishExpired();
            case TOKEN_ISSUED -> {
                tokenStore.storeSecurely(result.tokens());
                state.finishAuthorized();
            }
            default -> state.finishWithSafeError();
        }
    }

    void scheduleIfStillValid(PollSession state, Duration delay) {
        if (state.isTerminal()) {
            return;
        }
        if (!clock.instant().plus(delay).isBefore(state.deadline())) {
            state.finishExpired();
            return;
        }
        scheduler.schedule(() -> pollOnce(state), delay);
    }
}
```

### 7.1. Details intentionally omitted from the pseudocode

- `PollSession` must manage interval, `nextPollEligibleAt`, and terminal state **atomically**; this example does not implement that class.
- `increasePollingIntervalByFiveSeconds()` must prevent overflow and keep the interval monotonically increasing. Never place a **cap below the minimum** requested by the AS.
- `tryMarkInFlight()` must work across threads/processes; `clearInFlight()` must execute safely in all error paths. In production, use `try/finally` or async libraries with explicit state transitions.
- The scheduler should use a **monotonic clock for delays** (e.g., `System.nanoTime`/event-loop timers) so wall-clock adjustments cannot fire timers early. `Instant` represents expiration times; the AS still determines true expiry.
- On network timeouts, apply **exponential backoff or sensible spacing** as RFC 8628 recommends; `effectiveDelayAfterTimeout` must never be less than the active polling interval.
- On a successful token response, store credentials only after validating format/issuer/recipient and policy; **never write access/refresh tokens to logs**.
- If the device code has expired at the AS despite remaining local time, `EXPIRED_TOKEN` must end the flow immediately.
- When responses return close to the deadline, request initiation and timeout handling must be conservative; never auto-extend deadlines.

### 7.2. Pseudocode verifying interval monotonicity

```java
final class PollTimingState {
    private long minIntervalSeconds;
    private long networkBackoffSeconds;

    PollTimingState(long serverInterval) {
        minIntervalSeconds = serverInterval; // Defaults to 5s if omitted.
        networkBackoffSeconds = 0;
    }

    void onAuthorizationPending() {
        // Never decrease minIntervalSeconds.
        networkBackoffSeconds = 0;
    }

    void onSlowDown() {
        // Must guard overflow / resource bounds in production.
        minIntervalSeconds += 5;
        networkBackoffSeconds = 0;
    }

    void onNetworkTimeout() {
        // Backoff example: start at least at min interval, then double.
        networkBackoffSeconds = networkBackoffSeconds == 0
            ? minIntervalSeconds
            : Math.min(networkBackoffSeconds * 2, 300L);
    }

    long nextDelaySeconds() {
        return Math.max(minIntervalSeconds, networkBackoffSeconds);
    }
}
```

**Note:** `300L` here is an **illustrative cap solely for network backoff**; `nextDelaySeconds()` always uses `max(minIntervalSeconds, networkBackoffSeconds)` so it never violates the minimum interval if multiple `slow_down`s push it past 300 seconds. Production code must guard overflow and deadlines, never retrying infinitely.

### 7.3. Choosing the timing of the first poll

RFC 8628 specifies `interval` as the minimum spacing between polling requests and defaults to 5 seconds if absent; many clients send the first poll right after receiving the device authorization response or schedule a delay by policy. At scale, **jitter and reasonable pacing** prevent thousands of clients hitting the exact same second. Never interpret "polling can begin" as "poll continuously before the user enters the code".

## 8. Network errors/timeouts and `slow_down` are different

RFC 8628 also addresses **connection timeouts** during polling: the client **SHOULD reduce its polling frequency** on timeout, with **exponential backoff** recommended, such as doubling the wait on consecutive timeouts.

Differences:

| Situation | Signal source | How to adjust schedule |
| --- | --- | --- |
| `authorization_pending` | AS returns valid OAuth error | Keep interval |
| `slow_down` | AS actively demands slowing down | **Increase interval +5 seconds** and persist it |
| Connection timeout | Client gets no certain outcome | **Space out polling**, typically exponential backoff |
| HTTP `429` with `Retry-After` | HTTP rate limit policy of AS/proxy | Wait per extra guidance, **no faster than** active OAuth interval |
| HTTP `5xx`/TLS/network error | Transient AS/proxy/network error | Bounded retries when safe, no busy loop |

Do not infer from `slow_down` that an access token was issued or that the user just denied. On a timeout, **the AS may have received the request while the client lost the response**; retry only after a reasonable wait, never firing parallel requests with the same device code to "boost chances of getting the token".

### 8.1. Exponential backoff combined with cumulative interval

Example with `currentInterval=10s` after one `slow_down`; the client hits three consecutive timeouts:

```text
slow_down            -> minInterval = 10s
timeout #1           -> retryDelay = max(10s, 10s) = 10s
timeout #2           -> retryDelay = max(10s, 20s) = 20s
timeout #3           -> retryDelay = max(10s, 40s) = 40s
successfully pending -> minInterval remains 10s
```

Once the network recovers, the client may reduce the **timeout backoff portion** per policy, yet must never lower the **minimum polling interval created by `slow_down`**. If the AS returns `slow_down` again, the minimum climbs from 10 to 15 seconds.

### 8.2. Should HTTP `Retry-After` be trusted?

If an AS/proxy returns `Retry-After` in a rate-limit context, the client can use it to pick a **longer** delay; parse the time format properly, bound abnormal values, and check trusted sources. However, do not assume `slow_down` always comes with `Retry-After` or HTTP `429`. RFC 8628 defines the **OAuth `slow_down` error** and the +5-second rule **independently**.

A pragmatic formula:

```text
effectiveWait = max(
    currentDevicePollingInterval,
    networkTimeoutBackoff,
    retryAfterDelayIfTrustedAndApplicable,
    localRateLimitDelay
)
```

Throughout, every deadline stays subject to `deviceCodeExpiresAt` and flow-cancellation policies. Never treat timeouts as a reason to spawn batches of new `device_code`s; that neither helps the user sign in faster nor relieves AS overload.

## 9. Server-side rate limiting and why the AS emits `slow_down`

An AS serving diverse devices may encounter:

- Smart TVs left on the login screen after users leave the room.
- Misconfigured CLIs in CI/CD repeatedly prompting for user confirmation.
- Multiple pods polling the same device code due to faulty concurrency design.
- Bots hitting the token endpoint with guessed or harvested device codes.
- One user with multiple devices simultaneously awaiting approval.

**`slow_down` lets the AS ask cooperative clients to reduce frequency.** It does not replace server-side defenses. A malicious client can ignore the response and keep flooding.

### 9.1. Multi-dimensional rate limiting

The AS should evaluate rate limits across:

| Control dimension | Goal | Notes |
| --- | --- | --- |
| `device_code` / transaction | Prevent one authorization request from being polled too often | Prevent clients increasing parallelism to bypass limits |
| `client_id` / client registration | Prevent one client generating massive load | Public client IDs are easy to copy; never use as sole caller proof |
| IP/network or authenticated peer | Additional abuse detection signal | NAT/corporate proxies share IPs across users; avoid false positives |
| Device/session | Manage pending flows per device | Self-reported Device ID is not identity proof |
| User account at verification step | Prevent user-code brute force and consent abuse | Do not leak whether users exist |
| Cluster-wide / AS cluster | Prevent overloading token endpoint/JWKS/DB | Support backpressure and circuit breakers |

The server must check all grant conditions before issuing tokens: **device code exists, valid client binding, unexpired/unconsumed, user genuinely approved, scope/audience permitted, and state not revoked**.

### 9.2. Does the AS need to supply the increased interval in the error body?

RFC 8628 specifies handling `slow_down` by **adding 5 seconds** to the client's polling interval. **Do not require a new `interval` field in every error response as a condition to operate**, because standard error payloads may contain only:

```json
{"error":"slow_down"}
```

A provider might have a custom extension returning extra metadata, yet the client must know the applicable profile explicitly. Never extract `error_description` as a number of seconds or parse natural language text to decide polling timing.

### 9.3. Preventing double token issuance from polling races

The user might approve just as the device sends two polling requests. The AS must manage transaction state **consistently and prevent device code reuse** per design; token issuance must be bound to approved authorization, client binding, and code-consumption policy.

Do not let two concurrent requests spawn two uncontrolled refresh token branches or alter grants improperly. Once the client receives tokens successfully, it must **stop polling** instead of requesting more tokens with the same device code.

## 10. Device code and user code are two different kinds of sensitive data

### 10.1. Protecting `device_code` as a temporary credential

`device_code` is the value the client presents at the token endpoint. If exposed, an attacker can attempt to poll in place of the device. The AS must protect its context and bind it to `client_id`/client authentication where applicable.

On the client side:

- Hold in memory or protected temporary storage; never write raw device codes to logs, traces, crash dumps, URLs, or clipboards carelessly.
- Never send the code to resource servers or domains outside the configured token endpoint.
- Clear it when the flow succeeds, is denied, expires, or the user cancels.
- Never reuse another user session's code or across restarts in a way that confuses state.

### 10.2. `user_code` must be easy to enter, yet resistant to guessing

`user_code` is **displayed to the user** and typically has lower entropy than the device code. The AS must limit attempt counts, validity window, format validation, and block brute force per RFC 8628/security policy; never let the short code serve as an API credential.

Never disclose another user's account details or login state merely through user-code attempts. An attacker can use fake codes or phishing pages to trick a user into authorizing **an attacker-controlled device**; the verification screen must clearly inform the user which client, device, and scopes they are confirming.

### 10.3. QR codes do not eliminate social engineering

`verification_uri_complete` and QR codes save users from typing the code, yet an attacker can feed a QR from a **different flow** to the user. Users should verify the official HTTPS domain and device/app information before approving.

Applications must not render a fake login page to harvest passwords; authentication/consent happens on the **trusted AS origin**. `slow_down` only regulates polling cadence; it **does not prevent phishing** if a user is tricked into approving the wrong flow.

## 11. Access token and refresh token lifecycles after successful polling

When the user approves, the token endpoint may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<new-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "media:read",
  "refresh_token": "<refresh-token-if-policy-allows>"
}
```

`refresh_token` is **not a mandatory field**. The AS decides whether to issue one based on grant, client type, policy, and risk.

### 11.1. Never treat device code as an access token

**`device_code` must never be sent in `Authorization: Bearer` to the media API.** It belongs exclusively to the AS's token endpoint. Only the newly issued access token is the credential verified by the RS.

The RS does not need to know how many times the TV received `slow_down`. It must validate:

- **JWT**: signature, allowed algorithm and trusted JWKS, `iss`, `aud`, `exp`/`nbf`, token type/profile.
- **Opaque token**: introspection or contract-defined status lookup, proper resource binding.
- **Scope**: e.g., `media:read`, never turning into `media:write`.
- **Actual authorization**: which content, tenant, or objects the device/user may read.

Never confuse `client_id=tv-public-client` with `aud=media-api` or use an OIDC ID token in place of an access token.

### 11.2. Refresh tokens and long-lived access

If the AS issues a refresh token:

- The client protects storage; public or shared devices need risk controls and clear logout/user-switching.
- The AS enforces absolute/idle expiry, client binding, rotation, or sender constraints per policy.
- Once a refresh token is revoked/rotated, the client must never reuse the old token.
- Logging out/unlinking a device should revoke the grant/token family if supported; clearing UI state alone does not invalidate a previously stolen refresh token copy.

**`slow_down` does not apply to general refresh token requests.** It is an error code specific to **polling in the Device Authorization Grant**; refresh token grants have their own AS errors/limits and must not blindly inherit the `+5s` rule across all OAuth flows.

### 11.3. Sender-constrained tokens

The AS may apply mTLS or DPoP when device architecture supports it, limiting replay of bearer tokens without the private key:

- DPoP proofs are verified per request against method/URI, `jti`, timestamp, and binding per RFC 9449.
- mTLS certificate-bound tokens bind to the connection's certificate/key per RFC 8705.
- A compromised device holding the private key still poses risk; expiry, revocation, and permission checks remain necessary.

A `slow_down` response **does not make tokens sender-constrained**, detect token theft, or replace RS validation.

## 12. Comparing Device Grant with Authorization Code Flow and Client Credentials

| Feature | Device Authorization Grant | Authorization Code + PKCE | Client Credentials |
| --- | --- | --- | --- |
| Device/application | TV, console, CLI, input-constrained devices | Web/mobile/desktop with browser/system browser | Backend-to-backend |
| User interaction | On a **second device** via verification URI | Via browser redirect/login | Typically no direct user interaction |
| Waiting mechanism | **Polling token endpoint** | Waiting for browser redirect with code | Token request directly, no user approval wait |
| Distinct codes | `device_code`, `user_code` | `authorization_code`, PKCE verifier/challenge | Client authentication credentials |
| Intermediate responses | `authorization_pending`, `slow_down` | Callback code or `error`/`state` | Typically immediate token/error |
| AS authorization basis | Per user authorization/consent and client policy | Per user grant/consent and PKCE | Per service principal/client permissions |
| Rate-burst protection | `interval`, `slow_down`, timeout backoff | Not the same device polling protocol | General rate limit/retry policy, no RFC 8628 `slow_down` |

**Never pick Device Grant out of laziness to avoid implementing browser redirects** when an application can cleanly use Authorization Code + PKCE. Similarly, `client_credentials` grants service/client principal permissions, not a substitute for user confirmation in Device Grant. Each flow has its own threat model; polling pacing is the natural cost of devices that cannot receive direct redirects.

### 12.1. Distinguishing from authorization endpoint errors

In Authorization Code Flow, user refusal can cause the AS to redirect the callback with `error=access_denied&state=...`. In Device Grant, a client polling the token endpoint receives a **JSON error** `access_denied`. Identical error names do not give the two responses the same channel, parameters, or handling.

### 12.2. `slow_down` is not synonymous with HTTP `429`

`429 Too Many Requests` is an HTTP status for general rate limiting; a system may use it additionally, yet it is not the OAuth code defining Device Grant polling intervals. **`slow_down` carries the specific +5-second RFC 8628 semantics**. Clients must understand both if a system has a dedicated rate-limit profile, without conflating them.

## 13. Common implementation mistakes

| Anti-pattern | Consequence | Proper handling |
| --- | --- | --- |
| Polling every second despite `interval=5` | AS overload, receiving `slow_down`/rate limits | Wait at least the server-provided interval |
| Polling immediately after `slow_down` | Violates RFC 8628, increases load | Add **+5 seconds** to interval and wait |
| `slow_down` waits extra only once | Subsequent requests revert to old speed | Persist cumulative interval throughout transaction |
| Two `slow_down`s yet only adding 5 seconds total | Violates per-response increment rule | +5 after **every** `slow_down` |
| Resetting interval on `authorization_pending` | Nullifies prior slowdown effect | Pending preserves current interval |
| Retrying immediately on timeout | Request storm when AS/network is weak | Bounded exponential backoff |
| Backoff cap lower than required interval | Retries faster than minimum allowed | `effectiveDelay=max(minInterval, backoff)` |
| Every UI screen spawns a new polling thread | Multiple pollers on same `device_code` | Single-flight / single coordinator |
| Token request times out, fires another in parallel | Races, double-use, AS load | Wait out timeout and retry schedule |
| Creating a new `device_code` after every pending | Invalidates/confuses code user is typing, multiplies transactions | Keep one flow until terminal/timeout |
| Continuing to poll after `access_denied` | Disrespects user decision | Stop; start new flow only on user action |
| Continuing to poll after `expired_token` | Sends expired credentials pointlessly | Stop and let user restart |
| Treating `slow_down` as permission denied | Broken UX, aborts valid flow | Merely slow down polling rate |
| Interpreting initial `expires_in` as access token TTL | Misunderstands transaction deadline | Separate `device_code` expiry from access token expiry |
| Exposing `device_code` on screen/QR/logs | Credential leakage | Display only user code/URI; protect device code |
| Calling API/token endpoint with `user_code` | Wrong purpose, brute force | Poll with device code at AS, verify user in browser |
| Trusting `verification_uri` from non-AS sources | Phishing/redirect to malicious site | Trust configured AS endpoints and HTTPS |
| Self-issuing tokens when no response arrives | Authorization bypass | Trust only valid token endpoint responses |
| Accepting wrong `aud`/scope tokens at RS | Token substitution/privilege escalation | RS validates audience, scope, and rights |
| Sharing a refresh token across multiple TVs | Hard to revoke, leaks credentials across users/devices | Per-device/client binding and token families |
| Retrying `invalid_client` like pending | Masks config error, request storm | Stop/alert, fix client registration |
| Logging raw OAuth responses/device codes/tokens | Credential disclosure | Redaction and restricted observability access |
| Relying on `slow_down` alone against bots | Attackers can ignore the directive | AS rate limiting, client binding, entropy, and abuse detection |

## 14. Case study: TV signing in to a media library

A streaming provider implements the Device Grant:

```text
AS:              https://auth.media.example.test
Device client:   living-room-tv
Resource:        media-api
Requested scope: media:read
Initial interval: 5s
Device code TTL: 10 minutes
```

### 14.1. Device displays instructions

The TV calls the device authorization endpoint and receives `device_code` (kept secret), `user_code`, and `verification_uri`. The TV displays:

```text
1. Open: https://auth.media.example.test/device
2. Enter code: ABCD-EFGH
3. Review the app/device name and grant permissions if accurate
```

If the AS provides `verification_uri_complete`, the TV may add a QR code, while still showing the domain and confirmation instructions to the user.

### 14.2. User takes time grabbing their phone

The TV polls the first time, and the AS returns `authorization_pending`. On the second poll, the AS sees request rate/load needs throttling and returns `slow_down`. The TV raises its wait from 5 to 10 seconds. While the user enters the code, the TV **does not create a new flow** and simply displays the waiting state.

If the AS returns `slow_down` again, the TV raises it to 15 seconds. If the user finishes after 70 seconds, the TV only receives the token on **the next valid poll**, not at the exact instant the browser displays "Success". That is an accepted trade-off of polling.

### 14.3. If the user denies or the code expires

- User clicks **Deny**: token endpoint returns `access_denied` on the next poll; TV stops and displays a notice, without repeatedly prompting again automatically.
- Code expires: token endpoint returns `expired_token` or TV hits its local deadline first; TV stops, creating a new flow only if the user chooses to retry.
- Flaky internet connection: TV increases network backoff, without resetting the `slow_down`-adjusted current interval.

### 14.4. If the user approves

The AS confirms the transaction and issues an access token matching `aud=media-api` and `scope=media:read`. The TV stops polling and stores the token securely; `media-api` validates the token and content permissions. If a refresh token is issued, the AS and TV manage rotation/expiry/revocation separately. The TV must never fabricate tokens because it received `slow_down` or because the user UI showed another status.

## 15. Mandatory test matrix

| Test case | Data/condition | Expected result |
| --- | --- | --- |
| Response has `interval=5` | Successful device authorization | Client uses 5-second minimum interval |
| Response omits `interval` | AS omits optional field | Client defaults to **5 seconds** |
| Response has `interval=8` | Server specifies 8 seconds | Client uses 8 seconds, never forces to 5 |
| First pending | `authorization_pending` | Keep interval and continue on schedule |
| First slow down | Current interval 5 seconds | **Increase to 10 seconds** |
| Second slow down | Current interval 10 seconds | **Increase to 15 seconds** |
| Pending after slow down | Current interval 15 seconds | **Keep 15 seconds** |
| Network timeout after slow down | Interval 15 seconds | Backoff no smaller than 15 seconds |
| Consecutive timeouts | 3 timeouts | Frequency decreases per backoff; no busy loop |
| Network recovers | Pending after timeout | Never lowers accumulated minimum interval |
| Server returns HTTP 429/Retry-After | Retry-After 30s, currentInterval 15s | Wait at least 30 seconds if applicable |
| Server returns shorter Retry-After | Retry-After 3s, currentInterval 15s | Still wait at least 15 seconds |
| Device code expires per local deadline | `now >= expiresAt` | Stop polling |
| AS reports `expired_token` earlier than local clock | Clock skew/AS state | Stop, never override expiry using client clock |
| User denies | `access_denied` | Stop, stop requesting tokens |
| User approves | Valid token response | Store safely, stop all polling schedules |
| User cancels on TV | Transaction cancelled | Stop timers/new requests |
| Two threads poll same device code | Concurrent race | At most one in-flight request |
| Client restarts after slow down | State restored if designed | Never reset interval and poll early |
| Token success arrives after cancelled | Late response from old request | Never resurrect transaction or auto-login against user intent |
| Invalid client | Bad registration/authentication | Stop/alert, never retry like pending |
| Invalid request | Bad device grant body | Never retry infinitely |
| HTTP 5xx | AS overloaded | Backoff/circuit breaker, fail closed |
| Device code leaked in logs | Full telemetry body | Test catches and enforces redaction |
| User code brute-forced | Rapid attempts on verification page | AS enforces rate limit/closes flow per policy |
| Malicious QR flow | User scans fake verification URI/other flow | UI/AS displays domain, app/device context, and explicit consent |
| Unregistered client mismatch | Client A's device code, Client B's token request | AS rejects |
| Reused device code after success | Polling again with same code | No extra tokens issued outside policy |
| Wrong-audience token | `aud=payments-api` sent to media API | RS rejects |
| Expired token | `now >= exp(access_token)` | RS rejects even though device flow succeeded |
| Insufficient scope | `media:read` token used on write endpoint | RS rejects authorization |
| OIDC ID token at API | `aud=client_id`, not RS | RS rejects in place of access token |
| Rotated refresh token | Presenting old refresh token | AS rejects per refresh policy |
| Inactive opaque access token | Introspection `active=false` | RS rejects |
| Gateway/proxy disconnects | Timeout with token endpoint | Never poll faster, never forward credentials to another host |

**How to test:** use a fake clock and controllable scheduler to assert exact second boundaries; run integration tests against a real AS/token endpoint or faithful protocol simulator. Unit tests that only count calls inside a method do not prove timers/concurrency hold up across app sleep/resume, restarts, or slow networks.

## 16. Edge cases and request volume math

### 16.1. Why does adding 5 seconds work?

Suppose 10,000 unapproved devices each poll once every 1 second: theoretically that could produce around 10,000 requests/second. If devices honor `interval=5`, the ideal figure drops to about 2,000 requests/second. After `slow_down` raises it to 10 seconds, it drops to roughly 1,000 requests/second under the same assumptions.

This is only an **illustrative calculation** with uniformly distributed devices, ignoring bursts, latency, jitter, completed flows, and real AS capacity. Do not treat those figures as guaranteed benchmarks. The point is to show how reducing polling frequency benefits both the AS and overall system stability.

### 16.2. What if the new interval exceeds remaining time?

For example, a device code has 8 seconds left when `slow_down` arrives, pushing the current interval to 15 seconds. The client **must not fire a new request after 8 seconds just to "beat the deadline"**. If insufficient time remains for an interval-compliant poll, stop and display flow expired / let the user restart if desired.

Never treat an approaching deadline as an excuse to **ignore `slow_down`**.

### 16.3. What if the AS emits slow down too many times?

If `slow_down` keeps arriving, the accumulated interval can grow large. The client must continue honoring the corresponding minimum or stop once expiry arrives; **never self-reset the interval to "try one last time"**. If the app needs to tell the user little time remains, update the UI without speeding up token requests.

### 16.4. What if the device sleeps and then resumes?

A device might sleep for 30 seconds and resume near the deadline. It should check:

1. Is the transaction still active or already terminal?
2. Is `device_code` still before the deadline?
3. Has `nextPollEligibleAt` passed?
4. Is an old request in flight or did a response arrive late?

If eligible, the client **may** continue at the active cadence; never fire multiple requests to "make up" for sleep time.

## 17. Production deployment checklist

1. **Right RFC/profile:** Does the AS support the RFC 8628 Device Authorization Grant; does the client use the right device authorization endpoint and token endpoint instead of authorization code callbacks?
2. **Response validation:** Does the client safely parse `device_code`, `user_code`, `verification_uri`, `expires_in`, and `interval` from a trusted HTTPS AS?
3. **Default interval:** If `interval` is absent, use **5 seconds**; if present, obey the server-declared minimum?
4. **`slow_down`:** Add **5 seconds per response**, retained for every subsequent poll, even after `authorization_pending` or network recovery?
5. **Timeout backoff:** Reduce frequency on network timeouts (exponential backoff); never let a small cap override the minimum interval?
6. **Polling concurrency:** Only one coordinator/in-flight request per transaction, never resetting timers to the old speed after UI rerender/restart?
7. **Terminal states:** Do `access_denied`, `expired_token`, success, and user cancel all stop scheduling; never retry terminal codes?
8. **Expiry:** Device code deadline never auto-extends on `slow_down`; AS is authoritative on final expiration?
9. **Client binding:** Does the token endpoint check `client_id`/client authentication, device code, and grant state instead of issuing tokens just because a code exists?
10. **User verification:** Does the AS page clearly show client/device/scope, prevent user-code brute force, and defend against phishing/QR-flow swapping?
11. **Secrets:** Never display/log device code, raw tokens, refresh tokens, or client secrets; is temporary storage protected?
12. **Issued tokens:** Does the RS check JWT/opaque access tokens for `iss`/`aud`/`scope`/expiry and resource permissions; never using device code or ID token as an access token?
13. **Refresh lifecycle:** If issuing refresh tokens, apply rotation/expiry/client binding/revocation; never assume `slow_down` makes refresh tokens more trustworthy?
14. **Failure handling:** Do AS outages, HTTP 429/5xx, timeouts, and unknown responses all fail closed without spawning a polling storm?
15. **Audit:** Metrics for pending/slow_down/success/denied/expired, current interval, and rate-limit violations, containing no credentials?
16. **Testing:** Tested timeline with two `slow_down`s, multiple timeouts, app sleep/resume, expiration boundaries, concurrency, user denial, user approval, wrong client, wrong audience, and credential leakage?

## Summary

**`slow_down` is a token endpoint response specific to devices polling under the OAuth 2.0 Device Authorization Grant (RFC 8628).** It means "keep waiting, but send fewer requests": the client must **increase the polling interval by 5 seconds each time `slow_down` is received** and keep that new level for subsequent polls. `authorization_pending` preserves the interval; network timeouts call for backoff; `access_denied` and `expired_token` end the flow.

The device code still carries a **fixed deadline**, the user code only serves verification on another browser, and valid access tokens exist only after AS approval. Honoring the polling interval **does not replace** authentication, consent, scope/audience checks, token validation, refresh token expiry/rotation, revocation, or protection against token theft/replay. A compliant client both **keeps a safe polling cadence** and **never treats waiting long or receiving an AS error as a grant of access**.

**References:** RFC 8628 (OAuth 2.0 Device Authorization Grant, especially Sections 3.2 Device Authorization Response, 3.4 Device Access Token Request, and 3.5 Device Access Token Response); RFC 6749 (OAuth 2.0 Authorization Framework and token endpoint errors); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 6750 (Bearer Token Usage); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 8705 (OAuth mTLS); RFC 9449 (DPoP); RFC 7519 (JWT); OpenID Connect Core 1.0.
