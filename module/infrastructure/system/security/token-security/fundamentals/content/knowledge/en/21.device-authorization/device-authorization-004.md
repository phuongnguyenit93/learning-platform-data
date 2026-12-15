# Polling interval

A TV needs to sign in to a content streaming app, yet entering a password with a remote control is inconvenient. The TV displays a **user code** and a verification address; the user opens the authorization server (AS) page on a phone, signs in, and approves. While waiting, the TV sends periodic requests to the **token endpoint** to ask for the status. If the TV fires requests continuously every 100 ms, thousands of devices could overload the AS. If the TV stops asking too early, the user will still fail to log in right after approving.

**`Polling interval`** is the minimum waiting time between client checks for token issuance status in the **OAuth 2.0 Device Authorization Grant (RFC 8628)**. It is not the access token expiration time, not the `expires_in` of `device_code`, and not a "fixed 5-second wait regardless of what the server says". Clients must handle **`authorization_pending`**, **`slow_down`**, network timeouts, session expiry, and user cancellation according to state.

This lesson belongs to the **Device authorization** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. It focuses on designing compliant polling in OAuth 2.0/OIDC, from requesting `device_code` to receiving JWT/opaque access tokens, protecting scope–audience and token state, reducing token/code theft or replay risks, with Java/Spring examples and test cases.

## 1. When is the Device Authorization Grant meant to be used?

The **Device Authorization Grant** serves Internet-connected devices with constrained input capabilities or lacking a suitable browser, for example:

- Smart TVs, media players, game consoles.
- IoT devices with small screens or limited keypads.
- CLIs running on machines where opening a browser is inconvenient.
- Certain apps signing in via a second device per AS policy.

This is **a distinct OAuth grant**, not synonymous with:

- **Authorization Code + PKCE:** browser redirects back to the client with `code` and the client exchanges it; device flow requires no authorization code redirect back to the TV.
- **Client Credentials:** client authenticates itself and requests tokens for a service identity, without user approval of a device session per the device flow.
- **Refresh Token grant:** uses an issued refresh token to obtain a new access token; never use `device_code` to refresh an access token.
- **OIDC ID token:** confirms user identity to the client when OIDC is used; never send it in place of an access token to a resource API.

Devices are typically **public clients** because a client secret embedded in firmware or an app bundle can be extracted. However, some clients able to protect credentials are registered with the AS as confidential clients; in that case, AS client authentication must be followed. **`client_id` by itself is not a secret**.

### Roles in the flow

| Role | Responsibility |
|---|---|
| Resource owner / user | Signs in and approves or denies the request on a second device. |
| Device client | Requests device code, displays instructions, polls at `interval`, and receives tokens on success. |
| Authorization server (AS) | Issues codes, renders verification screen, manages session state, checks polling, and issues tokens per grant. |
| Resource server (RS) | Receives access tokens, validates issuer/audience/scope, expiration, and resource permissions. |

## 2. Full flow and where polling fits

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant D as TV / Device Client
    participant AS as Authorization Server
    participant B as Phone Browser
    participant RS as Resource Server
    D->>AS: POST device_authorization (client_id, scope)
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D-->>U: Display verification URL and user_code
    Note over D,AS: Wait at least polling interval per policy
    D->>AS: POST /token (device_code grant)
    AS-->>D: authorization_pending
    U->>B: Visit verification_uri and enter user_code
    B->>AS: Sign in, review details, and approve
    AS-->>B: Confirm outcome
    Note over D,AS: Device continues polling on cadence
    D->>AS: POST /token (device_code grant)
    AS-->>D: Access token and other tokens if issued
    D->>RS: Authorization: Bearer access token
    RS->>RS: Validate JWT/opaque, aud, scope, permissions
    RS-->>D: Permitted data
```

**Polling occurs only between the device client and the token endpoint**. The user enters `user_code` at the **verification URI**, rather than sending that code in every token request. The device sends **`device_code`**, a string for communicating with the AS that must be protected as a temporary credential.

### Why doesn't the AS push the access token directly to the TV?

RFC 8628 assumes the approving device (phone/browser) **has no reliable direct return channel** to the TV. Polling works when the TV can only make outbound connections to the AS. If an environment has a trusted notification channel, a mechanism outside basic polling may be designed; never turn an unverified callback into a token source.

## 3. Device authorization response: reading the fields accurately

The device client initiates the request, for example:

```http
POST /oauth2/device_authorization HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded

client_id=tv-orders&scope=orders.read
```

The endpoint URL is illustrative; the AS may advertise `device_authorization_endpoint` in RFC 8414 metadata.

JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "device_code": "DEVICE_CODE_SECRET_EXAMPLE",
  "user_code": "ABCD-EFGH",
  "verification_uri": "https://id.example.test/device",
  "verification_uri_complete":
    "https://id.example.test/device?user_code=ABCD-EFGH",
  "expires_in": 900,
  "interval": 5
}
```

| Field | Required? | Meaning |
|---|---|---|
| `device_code` | Yes | Temporary credential used by the **device client** at the token endpoint. Never display it as a user-entry code. |
| `user_code` | Yes | Code entered by the user to link the verification session on the second device. |
| `verification_uri` | Yes | Address the user opens at the AS to enter `user_code`. |
| `verification_uri_complete` | No | URI pre-populated with code info for QR or non-text URI transfer experiences. |
| `expires_in` | Yes | Lifetime in **seconds** of `device_code` and `user_code`. |
| `interval` | No | Minimum polling wait in **seconds**; when omitted, client must use **5 seconds**. |

**Do not mix the two timers**: `expires_in=900` means the verification session lives at most about 15 minutes from issuance; `interval=5` sets the polling cadence. A session can expire before the user approves even if the client polled steadily.

All URLs and codes above are **mock data**. In production, use a trusted AS, TLS connections, and never put real codes in documentation, logs, or analytics systems.

## 4. Standard `interval` rules in RFC 8628

RFC 8628 §§3.2 and 3.5 define:

1. The AS **may** include `interval` in the device authorization response; the unit is **seconds**.
2. If this field is **absent**, the client **must default to 5 seconds**.
3. When the token endpoint returns `authorization_pending`, the client may keep asking, yet **must wait at least the applicable `interval` before each subsequent polling request**.
4. Upon receiving `slow_down`, the client **must increase the wait by 5 seconds**, applying to the next poll and all subsequent polls.
5. After a connection timeout, the client **must reduce its polling frequency**; exponential backoff such as doubling the wait after each timeout is recommended by the RFC.
6. Only `authorization_pending` and `slow_down` mean **continue polling** per RFC; other errors must stop the polling loop unless a dedicated protocol extension has been designed and agreed upon.

### Examples with or without `interval`

| AS response | Initial wait |
|---|---:|
| `"interval": 5` | At least 5 seconds |
| `"interval": 10` | At least 10 seconds |
| Missing `interval` field | **5 seconds** per RFC 8628 |
| `"interval": 2` | At least 2 seconds per field; client may wait longer by policy |
| `"interval": "5"` (string instead of number) | Data violates type contract; do not coerce arbitrarily |
| Negative or unrealistic value | Treat as invalid metadata, never turn into a tight loop |

**Do not interpret `interval=0` as advice to fire unlimited requests.** For 0 or unsafe values, the client should enforce conservative guardrails or reject the transaction per the AS contract, avoiding a busy loop. This is an **additional defensive policy**, distinct from the 5-second default rule reserved specifically for when `interval` is **absent**.

## 5. Polling requests use `device_code`, not `user_code`

On each poll, the device client sends a POST to the **selected AS's token endpoint**, with the standard extension grant type:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=DEVICE_CODE_SECRET_EXAMPLE&client_id=tv-orders
```

- `grant_type` must be **`urn:ietf:params:oauth:grant-type:device_code`**.
- `device_code` is the device code issued by the AS in the previous step.
- `client_id` is required by RFC 8628 when the client **does not authenticate with the AS**; confidential clients with credentials/authentication must follow AS requirements.
- Requests go over TLS; never put secrets in URL query strings.
- Never send `user_code` to the token endpoint in place of `device_code`.
- Never switch to `grant_type=authorization_code` or `grant_type=refresh_token` while still waiting for the user.

For public clients, a `client_id` string identifying the app is **insufficient** to prove the device itself is trusted; the AS must bind the device code, client, expiry, and approval. For confidential clients, client authentication must be properly enforced; never trust a hardcoded client secret distributed in firmware.

## 6. Four decisive responses from the token endpoint

While waiting, the token endpoint may return one of the four error codes specified by RFC 8628:

| `error` | Meaning | What must the device client do? |
|---|---|---|
| **`authorization_pending`** | User has not completed the approval step. | Continue polling, **waiting at least the current interval**. |
| **`slow_down`** | Still pending, yet AS demands slowing down. | **Increase interval by 5 seconds**, keep new level for subsequent requests. |
| **`access_denied`** | User/AS denied the request. | **Stop polling**, report appropriate status. |
| **`expired_token`** | `device_code` expired, device authorization session ended. | **Stop polling**, do not reuse code; may start a new flow after user interaction. |

Example response while not yet authorized:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_pending"}
```

When polling rate is too high or AS policy needs load reduction:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"slow_down"}
```

Other errors, such as `invalid_client`, `invalid_grant`, `invalid_request`, or errors unsupported by the RFC/device profile, **must not be retried by default like `authorization_pending`**. RFC 8628 specifies stopping polling upon encountering **other error codes** and handling them by situation. Provider-specific rules, such as `HTTP 429 Retry-After`, must be evaluated per the **extension contract**; never substitute them for `slow_down` behavior in portable implementations.

### Success response

Once the user approves and the device code remains valid, the AS may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

On success, **stop polling immediately** and protect the issued access token. Depending on the AS, grant, and OIDC profile, the response may contain an ID token or refresh token; **never assume they are always present**.

Specifically, `expires_in=600` in **the token response** is the lifetime of the **access token**, distinct from `expires_in=900` in the **device authorization** response (device code lifetime).

## 7. Proper polling schedule with `interval=5`

Suppose the device authorization response arrives at T=0, with the AS sending `interval=5` and `expires_in=30`.

A client choosing to **wait `interval` even before the first poll** — a conservative approach avoiding eager requests — has this schedule:

| Expected time | Action | Result |
|---:|---|---|
| T=0 s | Receive `device_code`, display `user_code`. | Start 30-second deadline countdown. |
| T=5 s | Poll #1. | `authorization_pending`. |
| T=10 s | Poll #2. | `authorization_pending`. |
| T=15 s | Poll #3. | User just approved; AS can issue token. |
| T=15 s | Receive token, stop polling. | Success. |

**Note on first poll timing:** `interval` is described in the spec as the **wait time between polling requests**; the client waiting one beat before the first poll is **an example's conservative choice**, not a claim that the RFC mandates waiting 5 seconds before the very first poll. Every consecutive pair of requests must still respect the active minimum spacing.

On real networks, responses have latency and do not always land on exact integer seconds. Clients should schedule **after the previous response** to guarantee the next request never arrives early; this may make gaps between requests longer than `interval` while remaining safe for the AS.

## 8. `slow_down`: adding 5 seconds cumulatively

Suppose the AS returns `interval=5`. The client is waiting for user verification:

| Illustrative time | Response just received | Wait **before next request** |
|---:|---|---:|
| T=5 s | `authorization_pending` | 5 s |
| T=10 s | `slow_down` | **10 s** |
| T=20 s | `authorization_pending` | **10 s** |
| T=30 s | `slow_down` | **15 s** |
| T=45 s | `authorization_pending` | **15 s** |
| T=60 s | User approved → token. | Stop polling |

This schedule **ignores network time** to illustrate the wait durations. If a response arrives late, the next request is also later; never "make up lost time" with a burst of rapid requests.

### Two mistakes to avoid

**Mistake 1 — adding 5 seconds only once:**

```text
Initial AS interval: 5
1st slow_down -> client 10
2nd slow_down -> client still 10   // WRONG
```

You must add **5 more seconds for every `slow_down`**, i.e., 5 → 10 → 15 → 20, as long as the session remains unexpired.

**Mistake 2 — reverting to 5 seconds after `authorization_pending`:**

```text
slow_down -> client raises interval to 10
authorization_pending -> client resets to 5   // WRONG
```

The increased level **continues to apply to all subsequent polls**, never dropping just because the next response is `authorization_pending`. This is a **mandatory** rule of RFC 8628.

## 9. Connection timeouts: backoff differs from `slow_down`

When the client calls the token endpoint and hits a **connection timeout**, the AS may be overloaded or the network unstable. RFC 8628 requires the client to **reduce its polling frequency** before retrying, and **recommends exponential backoff**, such as doubling the wait on consecutive timeouts.

Example:

| Event | Active wait duration |
|---|---:|
| Initially, AS interval 5 s | 5 s |
| One connection timeout | 10 s (backoff ×2) |
| Next timeout | 20 s |
| `authorization_pending` response | Do not drop back down to 5 s; keep at least the raised safe floor |
| `slow_down` response | Add 5 more seconds: 25 s |
| `device_code` expired | Stop, do not continue just because backoff is active |

**Distinction:**

- `slow_down` is an **AS protocol error code**; mandates **adding 5 seconds**.
- **Connection timeout** is a **transport failure**, leaving uncertain whether the AS processed the request; requires **reducing frequency**, e.g., doubling.
- `authorization_pending` is neither a timeout nor HTTP 5xx; it is the normal business state of the device flow.
- A slow connection or late response does not permit firing multiple polls immediately to "catch up" with the old schedule.
- Backoff must never extend past the device code's expiration.

You can add **positive jitter** to keep many devices from polling in lockstep. Jitter must **only make the wait longer than or equal to** the minimum interval; never subtract randomly and make a request arrive earlier than `interval`.

## 10. `expires_in` is a deadline, not a polling interval

`expires_in` in the device authorization response is the number of seconds the codes remain valid. Upon expiration:

- The AS can return `expired_token`.
- The client should **stop polling at its local deadline** to avoid calling the AS needlessly.
- Late user approval does not revive an old code.
- A client wanting to create a new session should require **user interaction** or a clear trigger, avoiding infinite automatic device-code creation.

### How should the deadline be stored?

A common approach:

```text
receivedAt = timestamp when device authorization response arrived
deadline   = receivedAt + expires_in seconds
```

Computing the deadline on response arrival **may be slightly later than when the AS actually created the code**, due to network latency. Therefore:

1. Use a **monotonic** clock for runtime timers if available, avoiding system clock jumps shifting timers.
2. Consider a **safety margin** near expiry; do not send a token request if remaining time is insufficient for the request per policy.
3. Treat the AS as final authority: if `expired_token` appears before the local deadline, **stop immediately**.
4. After app sleep/restart, never assume the code is still valid; reconcile elapsed time and session state.
5. Cancel polling when the user selects Cancel or the device/login context changes.

**Not the access-token TTL.** An access token issued at the end of a device flow may live 10 minutes even if the device code had only 5 seconds left at issuance time.

## 11. Polling client state machine

A state machine prevents unbounded `while(true)` loops with no exit conditions:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CODE_ISSUED: Device authorization 200
    NEW --> FAILED: Device authorization failed
    CODE_ISSUED --> WAITING: Display user_code / verification_uri
    WAITING --> POLLING: At or after next allowed poll
    POLLING --> WAITING: authorization_pending
    POLLING --> WAITING: slow_down (+5 seconds)
    POLLING --> WAITING: connection timeout (backoff)
    POLLING --> SUCCEEDED: Token response success
    POLLING --> DENIED: access_denied
    POLLING --> EXPIRED: expired_token / local deadline
    POLLING --> FAILED: Other OAuth error / invalid response
    WAITING --> EXPIRED: local deadline elapsed
    WAITING --> CANCELLED: User cancels
    POLLING --> CANCELLED: User cancels and request result ignored
    SUCCEEDED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

**There is no transition from DENIED or EXPIRED back to WAITING using the old code.** To retry, create **a new device authorization transaction** driven by user interaction and AS policy.

When tokens are received successfully, **cancel timers**; do not let an earlier polling callback fire another request or overwrite tokens.

## 12. Reference polling algorithm

Pseudocode for a single session/device code:

```text
device = requestDeviceAuthorization()
validate required fields and trusted issuer endpoints

interval = device.interval if present else 5 seconds
reject malformed interval; enforce local safety floor if needed
deadline = monotonicNow() + device.expires_in - safetyMargin
sessionId = new unique local generation

show verification_uri and user_code
wait interval before first poll (conservative choice)

while currentSession == sessionId AND not cancelled:
    if monotonicNow() >= deadline:
        finish EXPIRED
        break

    wait until nextAllowedPollTime, never poll before interval
    if deadline reached OR cancelled:
        stop

    result = tokenEndpoint.exchange(
        grant_type = device_code,
        device_code = device.device_code,
        client_identity = registered client
    )

    if result is SUCCESS:
        validate token response, store credentials safely
        finish SUCCEEDED
    else if result.error == authorization_pending:
        nextAllowedPollTime = monotonicNow() + interval
    else if result.error == slow_down:
        interval = interval + 5 seconds
        nextAllowedPollTime = monotonicNow() + interval
    else if result is CONNECTION_TIMEOUT:
        interval = increaseByBackoff(interval)
        nextAllowedPollTime = monotonicNow() + interval
    else:
        finish DENIED/EXPIRED/FAILED as appropriate
```

**Important:** `increaseByBackoff` must only increase or preserve the wait, never dropping below the AS-mandated interval. After each response, schedule relative to **the current time** (or a conservative timestamp), never using a "fire every 5 seconds from T0" formula regardless of slow responses.

This is an illustrative algorithm; production needs async cancellation, clock handling, timeouts, JSON parsing, client authentication, token storage, and AS endpoint discovery.

## 13. Java: separating polling cadence policy from HTTP

Timing rules can be separated from HTTP transport for clean unit testing. Java 17 example:

```java
import java.time.Duration;

public final class DevicePollPolicy {
    private Duration delay;

    public DevicePollPolicy(Long intervalSeconds) {
        long seconds = intervalSeconds == null ? 5L : intervalSeconds;
        // Application-specific guardrail, not RFC-mandated if interval=1.
        if (seconds < 1 || seconds > 3_600) {
            throw new IllegalArgumentException("Unsupported polling interval");
        }
        delay = Duration.ofSeconds(seconds);
    }

    public Duration nextDelay() {
        return delay;
    }

    public void onAuthorizationPending() {
        // Keep unchanged; never reset to 5 seconds after slow_down.
    }

    public void onSlowDown() {
        delay = delay.plusSeconds(5);
    }

    public void onConnectionTimeout() {
        // Exponential backoff example: increase, never reduce pace.
        delay = delay.multipliedBy(2);
    }
}
```

**Purpose:** `DevicePollPolicy` holds the current wait duration, adds 5 seconds on each `slow_down`, and doubles on connection timeout. It does **not yet** handle deadlines, timers, multiple sessions, token parsing, or HTTP. The `1..3600` second guardrail is **an example-specific rule**, not a bound defined by RFC 8628.

### Java/JUnit 5 unit tests with simulated time

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.time.Duration;

class DevicePollPolicyTest {

    @Test
    void usesFiveSecondsWhenIntervalMissing() {
        DevicePollPolicy policy = new DevicePollPolicy(null);
        assertEquals(Duration.ofSeconds(5), policy.nextDelay());
    }

    @Test
    void addsFiveForEverySlowDownAndNeverResetsOnPending() {
        DevicePollPolicy policy = new DevicePollPolicy(5L);
        policy.onSlowDown();
        assertEquals(Duration.ofSeconds(10), policy.nextDelay());

        policy.onAuthorizationPending();
        assertEquals(Duration.ofSeconds(10), policy.nextDelay());

        policy.onSlowDown();
        assertEquals(Duration.ofSeconds(15), policy.nextDelay());
    }

    @Test
    void backsOffAfterConnectionTimeout() {
        DevicePollPolicy policy = new DevicePollPolicy(5L);
        policy.onConnectionTimeout();
        assertEquals(Duration.ofSeconds(10), policy.nextDelay());

        policy.onConnectionTimeout();
        assertEquals(Duration.ofSeconds(20), policy.nextDelay());
    }
}
```

These unit tests **do not prove** that the token endpoint enforces RFC 8628 or that deadlines are honored end-to-end. Integration tests must record timestamps of each request, return simulated AS responses, and verify no request arrives early.

## 14. Java: polling loop on a dedicated worker with deadline

The snippet below is **near-real Java pseudocode**, assuming application-defined `DeviceSession` and `TokenEndpointClient`. Never run a blocking loop on a JavaFX/Swing UI thread, server request thread, or reactive event loop.

```java
// Pseudocode: these classes, enums, and methods are application-implemented.
DeviceSession session = deviceAuthorizationClient.start();
DevicePollPolicy policy = new DevicePollPolicy(session.intervalSeconds());
long startedNanos = System.nanoTime();
long deadlineNanos =
    startedNanos + java.util.concurrent.TimeUnit.SECONDS.toNanos(
        session.expiresInSeconds());

showUserCodeAndVerificationUri(session);

while (!session.isCancelled()) {
    long remaining = deadlineNanos - System.nanoTime();
    if (remaining <= 0) {
        showExpiredState();
        break;
    }

    long delayNanos = policy.nextDelay().toNanos();
    if (delayNanos >= remaining) {
        showExpiredState();
        break;
    }

    // Use a cancellable executor/scheduler in real implementations.
    java.util.concurrent.TimeUnit.NANOSECONDS.sleep(delayNanos);
    if (session.isCancelled() || System.nanoTime() >= deadlineNanos) {
        break;
    }

    try {
        TokenPollResult result = tokenEndpointClient.poll(
            session.deviceCode(), session.clientId());

        switch (result.kind()) {
            case SUCCESS -> {
                storeTokenResponseSafely(result.tokenResponse());
                showAuthenticatedState();
                return;
            }
            case AUTHORIZATION_PENDING -> policy.onAuthorizationPending();
            case SLOW_DOWN -> policy.onSlowDown();
            case ACCESS_DENIED -> {
                showDeniedState();
                return;
            }
            case EXPIRED_TOKEN -> {
                showExpiredState();
                return;
            }
            default -> {
                showProtocolError();
                return;
            }
        }
    } catch (ConnectionTimeoutException ex) {
        policy.onConnectionTimeout();
    }
}
```

**Example limitations:** deadline addition must validate `expires_in` and avoid overflow; production code should use a tested time source/monotonic deadline abstraction, request timeouts smaller than remaining lifetime, and clean cancellation interfaces. `ConnectionTimeoutException` is a placeholder, not a standard Java exception. Distinguish **connection timeout** from parsed OAuth error responses; never catch everything and retry.

If the user cancels **right as a successful HTTP response returns**, verify the generation/session ID before storing tokens. If an earlier request completed after state became CANCELLED, never "resurrect the session" because of a late callback.

## 15. Spring Boot: HTTP setup and `slow_down` responses

In Java/Spring, `WebClient` or `RestClient` can call the token endpoint. The snippet below illustrates **one polling request**, not the scheduler:

```java
// Spring WebFlux client style; OAuth error responses need separate parsing.
Mono<String> pollOnce(
        WebClient asClient,
        String deviceCode,
        String clientId) {

    return asClient.post()
        .uri("/oauth2/token")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(
                "grant_type",
                "urn:ietf:params:oauth:grant-type:device_code")
            .with("device_code", deviceCode)
            .with("client_id", clientId))
        .exchangeToMono(response ->
            response.bodyToMono(String.class));
}
```

The snippet **intentionally omits parsing and HTTP status/body validation**. In implementation:

- Use an AS/token endpoint configured from a **trusted issuer** or RFC 8414 metadata, never user-supplied endpoints.
- Verify TLS, timeouts, response size, and Content-Type.
- Distinguish HTTP `200` token responses from HTTP `400` with OAuth error JSON; never turn `authorization_pending` into an infinitely retried exception.
- Do not blindly apply a generic `retryWhen` across all HTTP 4xx/5xx; `slow_down` must lengthen the interval, while `access_denied`/`expired_token` must stop.
- Never log raw request bodies containing `device_code` or responses containing access/refresh tokens.
- Use a dedicated scheduler for long-running device flows, cancelling by session/generation and bounding concurrency.
- If the client is confidential, use registered client authentication instead of sending `client_id` alone.

**Regular Spring Security OAuth2 Client should not be assumed to implement the full Device Authorization Grant automatically solely from `authorization-grant-type` configuration.** Verify framework version/support, or implement an RFC 8628 integration component matching the AS contract; never fake it using client credentials.

## 16. Multi-device polling: jitter, fairness, and overload protection

Suppose a fleet of 20,000 TVs starts signing in right after a firmware update. If every TV polls at T=5, 10, 15... seconds, the AS can suffer a **thundering herd**.

Helpful measures:

| Measure | Owner | Notes |
|---|---|---|
| Positive jitter | Device client | Add a non-negative random offset to `interval`; never make a request earlier than minimum. |
| Cap concurrent polling sessions | Client and gateway | Prevent one device from opening unbounded sessions/device codes. |
| Rate limiting by client/device/session | AS/token endpoint | Not solely by shared NAT IP; use multiple signals and threat model. |
| Protocol `slow_down` | AS → client | Client must add 5 seconds to all subsequent polls. |
| Timeout backoff | Client | Reduce frequency on connection timeout, avoiding retry storms. |
| TTL and cleanup | AS/client | Stop polling once device code/session expires. |
| Code-free client telemetry | Both | Track requests/s, latency, pending duration, `slow_down` ratio. |

### Jitter must only slow down

```text
minDelay = 10 seconds
positiveJitter = random between 0 and 2 seconds
nextDelay = 10..12 seconds          // RIGHT

nextDelay = random between 8 and 12 seconds
                                  // WRONG: can be below minDelay
```

If the device code is about to expire, do not skip `minDelay` to "squeeze in one last poll". End gracefully and guide the user to restart. If a trusted notification path exists after user approval, it must be designed/evaluated separately rather than treating a notification itself as proof of authorization.

## 17. Authorization server side: tracking session state and polling

The AS needs to maintain a logical record for the device authorization session:

| Property | Meaning |
|---|---|
| `device_code_digest` | Secure lookup for device code, avoiding plaintext storage if design permits. |
| `user_code_digest` or safe lookup | Links user-entered code to the right session. |
| `client_id` / client authentication binding | Prevents another client from exchanging the code. |
| `requested_scope` / granted scope | Prevents issuing scopes beyond permissions/consent. |
| `resource/audience policy` | Restricts which resource server accepts the token. |
| `issued_at`, `expires_at` | Lifetime of device/user codes. |
| `status` | `PENDING`, `APPROVED`, `DENIED`, `CONSUMED`, `EXPIRED`. |
| `last_poll_at`, `poll_count`, policy flags | Rate limiting, anomaly detection, and `slow_down` responses. |
| `subject_ref` after approval | Approver verified by the AS. |
| `grant_ref` / `audit_ref` | Tracks grants, reuse, and revocation. |

There is no standard requirement that all fields be saved with these exact names; this is an **illustrative server-side design**. Data must be protected, have TTL/cleanup, and bind issuer, client, and session.

### AS validating a polling request

```text
receive grant_type=device_code on trusted token endpoint
authenticate or identify registered client
lookup device_code by protected reference
verify client binding and device code expiration
verify session is not already consumed/denied/revoked
enforce polling/rate policy; return slow_down when appropriate

if status == PENDING:
    return authorization_pending
if status == DENIED:
    return access_denied
if code expired:
    return expired_token
if status == APPROVED:
    atomically consume code/grant authorization
    issue access token in approved scope/audience
    return OAuth token response
otherwise:
    reject request and audit
```

**Preventing races:** if two concurrent requests both observe `APPROVED` and try to issue tokens, the system needs **atomic consume** or an equivalent policy-compliant mechanism. Never allow a completed device code to keep issuing access tokens indefinitely.

The AS must **rate limit `user_code` attempts** on the verification page because user codes are short for typing. `device_code` must have high entropy, never be shown to users, and never leak into logs/tracing.

## 18. Polling interval and user safety: avoiding device-flow phishing

Polling interval does not directly stop **phishing**, yet abused device authorization flows can use real codes to trick users into approving an attacker's session.

Risk example:

1. Attacker initiates device authorization for a client/app they control or whose device code they can observe.
2. Attacker sends the verification URL and code to a victim, telling the victim to sign in/approve.
3. If the victim approves without noticing they did not start the session, the attacker can receive tokens when polling.

Therefore:

- Initiate the device flow only upon **explicit user action on the device**; never auto-initiate en masse on app startup.
- The AS verification screen must display **the app name, requested permissions, and device/session context** as far as possible.
- Educate users to **only enter codes from their own device they are signing into**, never codes sent by strangers over chat/email.
- Check the `verification_uri` domain: it must belong to a **trusted AS** using HTTPS; never trust arbitrary QR codes/URLs.
- If using `verification_uri_complete` in a QR, users still must **verify the user code/approval details** per security design, rather than clicking "Approve" just because QR opened the page.
- Never show `device_code` to users like a password or mix it into shareable links.
- On the AS, cap `user_code` attempts, enforce short TTLs, and audit anomalous approvals.

**Do not confuse `user_code` with an access token.** `user_code` is an input linking the verification session; `device_code` is a temporary polling credential; both have bounded lifetimes and must never be used to call business APIs.

## 19. After completing device flow, still apply JWT/opaque token validation

After successful polling, the device receives an access token for APIs. Whether it is JWT or opaque is **not determined by interval**.

### JWT access token

An illustrative payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410600
}
```

This is **not a signed JWT**, only describing claims. The resource server must validate signature and algorithm from the trusted issuer, token type/profile, `iss`, `exp`/`nbf`, `aud`, and scope, then check tenant/owner permissions on the data.

### Opaque access token

For opaque tokens, the RS can use RFC 7662 introspection against a trusted AS:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410600
}
```

HTTP 200 from the introspection endpoint **does not itself prove the token is active**; an `{"active":false}` response must be rejected. The RS must verify the exact audience/scope, rather than deriving permissions from the `scope` requested in the device authorization request.

### Relationship to OIDC ID tokens and refresh tokens

- **ID token** when using OIDC is for the client/relying party; APIs must not accept it in place of an access token.
- **Refresh token** may be issued by the AS per policy; never assume it is always issued. For public clients, apply rotation or appropriate sender constraints per OAuth Security BCP.
- **Device code** is not a refresh token and **must not be reused** after completion.
- Even when device flow and polling are implemented properly, a stolen Bearer access token can still be replayed within `aud` and `scope` until expiry or blocked by revocation/sender constraints.

## 20. Differences among interval, timeout, TTL, and retry

| Parameter/concept | Where does it apply? | Role | Must not confuse with |
|---|---|---|---|
| `interval` | Device authorization response | Minimum between polling requests. | Not access-token TTL. |
| Device authorization `expires_in` | Device/user codes | Deadline for a verification session. | Not spacing between two polls. |
| HTTP connection timeout | HTTP client | Bounds a single hanging request. | Not an OAuth error code. |
| `slow_down` | Token endpoint error | Adds +5 seconds to wait for subsequent polls. | Not synonymous with `HTTP 429`. |
| Exponential backoff | Client on timeouts | Reduces network/AS load after failures. | Must not wait less than required interval. |
| Access token `expires_in` | Token response | TTL of newly issued access token. | Does not extend device code. |
| Refresh token lifetime | Grant/token policy | Allows getting new access tokens in the future. | Not a reason to keep polling old device codes. |

A solid design manages **at least three independent timers**: device code deadline, wait between polls, and each HTTP request timeout. After success, there is also the separate TTL of the access token and possibly a refresh token.

## 21. Common design mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Polling every 100 ms because UI wants instant updates. | AS overload, rate limiting, or rejection. | Respect `interval`, default 5 s if absent. |
| Failing to treat `slow_down` as a continue state. | Premature login failure or retrying too fast. | Add 5 s and continue until deadline. |
| Adding +5 only once even when AS returns `slow_down` repeatedly. | Violates cumulative slowdown requirement. | Add 5 s for **each** `slow_down` response. |
| Resetting to base interval on `authorization_pending`. | Polls too soon after `slow_down`. | Keep the increased wait duration. |
| Retrying immediately on network timeout. | Retry storm, worsening overload. | Reduce polling frequency, e.g., exponential backoff. |
| Using negative jitter. | Sends requests faster than minimum spacing. | Use positive jitter only or wait longer. |
| Forgetting `expires_in`. | Infinite polling after user walked away. | Enforce deadline and stop retries past expiry. |
| Continuing to poll after `access_denied`. | Ignores user refusal, wastes resources. | Stop immediately, display outcome. |
| Reusing device code after `expired_token`. | Expired code replayed, risking session mix-ups. | Wait for user interaction to start a new flow. |
| Generic retry policy retrying all HTTP errors. | 4xx errors retried, breaking protocol. | Classify RFC 8628 errors and stop on other errors. |
| Auto-creating a new device flow every time app opens. | Multiplies device sessions and phishing surface. | Create only when user requests. |
| Using one `device_code` across multiple sessions/accounts. | Grant mix-up, token response saved to wrong session. | Isolate by session/generation. |
| Letting a late polling response save tokens after Cancel. | Unintended session "resurrection". | Cancel token / ignore stale responses. |
| Logging raw `device_code` or token responses. | Credentials stolen and replayed. | Redact, store safe correlation IDs/references. |
| Treating `device_code` as an access token. | Token confusion and API bypass. | Only profile/audience-matched access tokens call RS. |
| Checking JWT signature only, skipping audience/scope. | Accepts another API's token or over-privileges. | Full validation and authorization. |
| Issuing refresh tokens to public clients without protection. | Long-lived credential reuse. | Rotation/sender constraint, storage, and revocation. |
| AS counting polls solely by IP, locking out thousands of TVs behind NAT. | Poor availability / indirect DoS. | Rate-limit using multiple signals and client/session policies. |

## 22. Polling interval test matrix

Assume the AS returns `interval=5`, `expires_in=120` seconds unless stated otherwise; the client has one scheduler and separate device code per session.

| ID | Scenario | Expectation |
|---|---|---|
| P01 | AS returns `interval=5`. | Client sends consecutive requests no less than 5 s apart. |
| P02 | AS **omits** `interval`. | Client applies **5 s** default. |
| P03 | AS returns `interval=10`. | Client waits at least 10 s. |
| P04 | AS returns `interval=2` valid per contract. | Client waits at least 2 s, may wait longer per policy. |
| P05 | AS returns negative or wrong-type `interval`. | Client rejects data or applies conservative guardrail; no busy loop. |
| P06 | Poll returns `authorization_pending`. | Continue with current interval, never reset. |
| P07 | Poll #1 returns `slow_down`. | Interval 5 → 10 s. |
| P08 | Poll #2 also returns `slow_down`. | Interval 10 → 15 s, cumulative. |
| P09 | After `slow_down`, response is `authorization_pending`. | Interval remains 10/15 s, never reverts to 5 s. |
| P10 | First connection timeout. | Reduce polling frequency, e.g., 5 → 10 s. |
| P11 | Consecutive connection timeouts. | Backoff increases per policy, e.g., 10 → 20 s. |
| P12 | Timeout followed by `slow_down`. | Still adds 5 s to current wait interval. |
| P13 | HTTP request takes 8 s to respond. | Do not "catch up" by polling immediately; keep valid spacing. |
| P14 | Positive jitter when interval=10. | No request earlier than 10 s. |
| P15 | Negative jitter could poll after 8 s. | Test must detect and reject faulty scheduler. |
| P16 | User approves before next poll. | Tokens received only on successful poll (unless separate extension). |
| P17 | Token endpoint returns access token. | Stop timer, protect token, stop polling. |
| P18 | Token endpoint returns `access_denied`. | Stop immediately, show denial. |
| P19 | Token endpoint returns `expired_token`. | Stop, do not reuse device code. |
| P20 | Local deadline elapses before scheduled next poll. | Stop, do not send overdue request. |
| P21 | User clicks Cancel while waiting. | Cancel session/timer, emit no new requests. |
| P22 | Late SUCCESS poll response arrives after Cancel. | Old session response does not store tokens. |
| P23 | Token endpoint returns `invalid_client` or unsupported error code. | Stop polling, no infinite generic retry. |
| P24 | HTTP 429 without agreed extension. | Do not treat as `authorization_pending`; handle per safe contract. |
| P25 | Client sends wrong `grant_type`. | AS rejects; never fall back to another grant. |
| P26 | Public client omits `client_id`. | Token endpoint rejects per RFC 8628. |
| P27 | Different client uses current session's `device_code`. | AS rejects due to client binding/auth policy. |
| P28 | Device code replayed after successful exchange. | AS does not issue unlimited extra access tokens. |
| P29 | AS rate limits repeated wrong `user_code` entries. | Blocks brute force per policy without leaking unnecessary state. |
| P30 | Screen displays `device_code` instead of `user_code`. | UX/security test fails, fix display. |
| P31 | Directs user to phishing domain instead of trusted `verification_uri`. | Test verifies domain/issuer and catches bad URL. |
| P32 | `verification_uri_complete` has QR with pre-filled user code. | User still sees clear info/approval; no auto-token issuance. |
| P33 | Two concurrent sign-in flows on one device. | Separate session/generation each, no cross-writing tokens. |
| P34 | 20,000 devices polling simultaneously. | Positive jitter, rate limiting, and AS capacity meet targets. |
| P35 | AS/JWKS/introspection temporarily fails after token issuance. | Never skip signature/status validation to preserve UX. |
| P36 | Access token has valid issuer/signature yet wrong `aud`. | RS rejects. |
| P37 | Access token has right `aud` yet lacks scope. | RS rejects `403` per policy. |
| P38 | Opaque token introspection `active=false`. | RS rejects. |
| P39 | Bearer access token copied after successful polling. | Test reflects replay risk within `aud`/scope and extra controls. |
| P40 | Raw `device_code`/access token appears in logs/tracing. | Redaction/security test fails. |

### Test layers to separate

- **Timing unit tests:** use a monotonic fake clock or injected scheduler to test spacing, cumulative `slow_down`, backoff, deadlines, and cancellation **without real `Thread.sleep`**.
- **Protocol integration tests:** mock/run AS returning HTTP `authorization_pending`, `slow_down`, `access_denied`, `expired_token`, and token responses; assert timestamps of polling requests.
- **Concurrency tests:** same device code across threads/nodes, cancellation on logout, late responses after cancel, and atomic AS consumption.
- **Security tests:** brute force on user/device codes, trusted verification URI, QR/phishing, TLS, log redaction, and token storage.
- **RS integration tests:** JWT signature/issuer/audience/scope, opaque introspection, principal/tenant, expiry/revocation, and sender constraints when applicable.

**Do not use a "user signed in successfully" UI test as proof that polling complies with the standard.** It can mask a client firing 100 requests/s or looping expired codes; measure actual request schedules.

## 23. Auditing and system observability without leaking codes

Record events such as:

| Event | Suggested fields |
|---|---|
| `DEVICE_FLOW_STARTED` | Correlation ID, client ID, issuer, requested scope/resource, timestamp. |
| `DEVICE_CODE_ISSUED` | Session reference/HMAC, lifetime, configured interval, policy. |
| `DEVICE_POLL_PENDING` | Session reference, count, elapsed time, never log code. |
| `DEVICE_POLL_SLOW_DOWN` | Old interval/new interval, reason/policy version. |
| `DEVICE_POLL_TIMEOUT` | Retry count, next safe delay, network error class. |
| `DEVICE_FLOW_APPROVED` | Verified subject reference, client, grant reference. |
| `DEVICE_FLOW_DENIED_OR_EXPIRED` | Reason code, terminal timestamp. |
| `DEVICE_TOKEN_ISSUED` | Grant reference, audience, and granted scope, never log raw tokens. |

Track metrics like polls/s, p95/p99 token endpoint latency, `slow_down` ratio, polling interval distribution, expired sessions, approval rate, timeouts, and concurrent sessions. Detect anomalies by client, issuer, `user_code` verification endpoint, and sensible IP/device signals.

**Never log** raw `device_code`, `user_code` when open to abuse, access tokens, refresh tokens, ID tokens, client secrets, Authorization headers, or full token response payloads. Use key-controlled references/HMACs, scoped access, and retention policies for investigation.

## 24. Practical scenarios

### A. No `interval`, developer thinks they should poll immediately

The AS returns `expires_in=900`, omitting `interval`. The client configures a scheduler every 200 ms for an "instant" feel.

**Verdict:** Wrong. RFC 8628 requires a **5-second default** when `interval` is absent. Never treat `expires_in` as a polling frequency hint.

### B. Two `slow_down` responses

The AS initially specifies 5 seconds. The second poll returns `slow_down`, and the following poll also returns `slow_down`.

**Verdict:** Increase the wait **5 → 10 → 15 seconds**. An `authorization_pending` response in between does not revert the interval to 5 seconds.

### C. Internet times out three times

The client receives no OAuth error, only repeated connection timeouts reaching the AS.

**Verdict:** The client must **reduce polling frequency**, e.g., exponential backoff, while honoring the deadline. Retrying immediately after each timeout can turn a network blip into a DoS.

### D. User approves right before expiration

The device code expires at T=60 s. The user clicks Approve at T=59 s, yet the client's next scheduled poll is at T=65 s.

**Verdict:** The client must not skip its wait duration to try grabbing a token from an expired code. The AS decides final status; if the session expired, a user-driven new flow is needed.

### E. User clicks Cancel yet a polling response arrives late

The client cancels the flow at T=20 s. An in-flight request returns a successful access token at T=21 s.

**Verdict:** The client must **check whether the session/generation was cancelled** before saving the token. A protocol-valid response does not authorize resurrecting a session the user abandoned.

### F. Device flow issues a token for a different API

The TV receives an access token with `aud=payments-api` and uses it against the Orders API; the token endpoint returned success for the device code.

**Verdict:** The Orders API must reject the wrong audience. Proper polling does not replace token validation/authorization. Fix the resource/scope policy at the AS/client, never tamper with JWT payloads on the TV.

### Self-check

1. Which endpoint returns `interval`? What is its unit?
2. When the AS omits `interval`, how many seconds does RFC 8628 mandate as default?
3. How does `slow_down` differ from `authorization_pending` in its effect on the polling schedule?
4. How do two consecutive `slow_down` responses affect `interval`?
5. On a connection timeout, why must the client reduce its frequency rather than retrying immediately?
6. How does device authorization `expires_in` differ from access token `expires_in`?
7. When must polling stop immediately even if the device code is still unexpired?
8. Which code does the user enter and which code does the device client send to the token endpoint?
9. Why must a public client still send `client_id` even without a client secret?
10. Why must polling enforce a session/generation guard when the user cancels?
11. What does positive jitter help prevent and why must it never subtract from the minimum wait?
12. Why can approving a `user_code` sent by a stranger be dangerous?
13. Why must `JWT aud`/scope still be checked after device polling succeeds?
14. To test exact intervals, should you use a fake clock or wait real wall time across hundreds of test cases?

## 25. Key takeaways

- **Polling interval in RFC 8628** throttles how often the device client asks the **token endpoint** while awaiting user approval.
- **`interval` is an optional number of seconds** in the device authorization response; **if omitted, default to 5 seconds**.
- **`authorization_pending` → keep waiting**, without changing any already-increased wait duration.
- **`slow_down` → add 5 seconds each time received**, applying to all subsequent polls; never reset on pending.
- **Connection timeout → reduce frequency**, with exponential backoff recommended by the RFC.
- **`access_denied`, `expired_token`, and OAuth errors other than the two continue states → stop polling**.
- **`expires_in` is the lifetime of device/user codes**, not `interval`; the client must stop at deadline or user Cancel, avoiding infinite loops.
- **`device_code` and `user_code` play distinct roles.** Protect both, prevent brute force/phishing, and never leak tokens into URLs/logs.
- **After success, still verify the access token at the RS:** JWT/opaque, issuer, audience, scope, lifetime, object permissions, and revocation per policy.
- **PKCE, client credentials, refresh tokens, and device polling are distinct mechanisms.** Never treat polling completion as proof of arbitrary permissions or end-user entitlement.
- **Use a state machine, cancellable scheduler, positive jitter, safe auditing, and timestamp-measuring integration tests** to preserve both security and resilience.

### Reference standards

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): §§3.2–3.5 on `device_code`, `interval`, polling errors; §5 on security.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, token endpoint, access/refresh tokens, and grant types.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery and `device_authorization_endpoint` extension when the AS supports RFC 8628.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting authorization flows, refresh tokens, scoping privileges, and reducing replay.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing access tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token type/issuer/audience/scope validation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662) and [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): opaque token status and revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying resource/audience when supported by the AS.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens per corresponding profile.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token and OIDC scope when device grant is supported by the AS/OP.
- [Spring Security — OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): OAuth client integration and token lifecycle; device polling must comply with RFC 8628 per version/implementation.
