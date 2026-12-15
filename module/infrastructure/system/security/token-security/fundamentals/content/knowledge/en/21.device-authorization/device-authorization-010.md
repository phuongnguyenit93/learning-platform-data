# Device code denial and expiration

A smart TV displays: **"Visit https://auth.example.test/activate and enter code WJRD-KLHP to connect your account."** The user opens that page on their phone, signs in, and decides **Allow** or **Deny**. While waiting, the TV keeps asking the Authorization Server (AS): *"Has my device been approved yet?"* What happens if the user **denies**, the code **expires**, the user **never responds**, or the AS tells the TV to **slow down polling**?

That is the subject of **"Device code denial and expiration"** in the **Device authorization** chapter of the **Security Token Security Fundamentals** module. The lesson is grounded in the **OAuth 2.0 Device Authorization Grant (RFC 8628)**, focusing on the `device_code`/`user_code` lifecycle, denial state (`access_denied`), code expiration (`expired_token`), waiting state (`authorization_pending`), polling throttling (`slow_down`), and how the client and AS handle them **securely, without infinite loops and without mistakenly issuing tokens**.

**Core message:** A `device_code` is **an input for the device to check status at the token endpoint**, **not yet an access token**. The user must complete interaction at the AS, the AS must verify the client and grant, and the code must be unexpired and unconsumed. When **DENIED** or **EXPIRED**, the device must stop the polling session; **never** turn errors into success, never use old codes to request tokens forever, and never silently open a new session when the user did not ask.

## 1. Why does the Device Authorization Grant exist?

The **Device Authorization Grant** serves devices with constrained input or browser capabilities: smart TVs, game consoles, CLI terminals, printers, and small-screen IoT devices. Instead of typing passwords on an untrustworthy or awkward device, **the user authenticates with the AS using another device** (phone, laptop) equipped with a proper browser.

| Component | Example | Responsibility |
|---|---|---|
| **Device client** | Smart TV / CLI | Requests code pair, displays instructions, polls token endpoint per `interval`, stops when terminal |
| **End user / Resource Owner** | User An | Opens `verification_uri` on browser-capable device, verifies request, approves or denies |
| **Authorization Server** | `https://auth.example.test` | Issues codes, manages TTL/state, authenticates/identifies client and user, collects consent, issues tokens or errors |
| **Resource Server** | Media API | Validates access tokens after issuance: issuer, audience, scope, expiry, and resource permissions |

In this module, the grant sits inside the **secure token lifecycle**, yet you must clearly distinguish **an undecided authorization** from **an issued access token**. A device waiting on `authorization_pending` must never use `device_code` to call the Media API.

### Not regular Authorization Code + PKCE

The device grant **has no authorization code returned directly by a browser to a TV redirect URI**. The TV gets `device_code` from the **device authorization endpoint** and then polls the **token endpoint**. The user enters `user_code` on the AS UI; the AS links that action to the created device authorization session.

`PKCE` protects the Authorization Code Flow against code interception; it is **not** a mandatory substitute for `device_code` in RFC 8628. In the device flow, you need layered protections: **code entropy, client binding, lifetime, anti-user-code-guessing, polling limits, approval UI defenses, and post-issuance token handling**.

## 2. Two key codes: `device_code` and `user_code`

| Property | `device_code` | `user_code` |
|---|---|---|
| **Who receives it?** | Device client receives directly from AS | Device client receives to **display to the user** |
| **Who uses it?** | Device sends to **token endpoint** to poll | User enters at **verification URI** on second device |
| **Characteristics** | High-entropy, unpredictable string; must stay secret | Short, legible/typable, may include character groups/hyphens |
| **Is it an access token?** | **No** | **No** |
| **Primary threat** | Stolen so attacker polls for tokens once grant is approved | Guessed/brute-forced, mistyped, or attacker tricks user with another session's code |
| **Lifecycle** | Bound to client/session, expires, state-tracked, consumed on success | Bound to same transaction, invalidated per AS policy |

**Never mislabel `user_code` as "the user's password".** The code is used to locate a **pending approval request**. The user must still be authenticated at the AS and shown the exact permissions/client/device to approve.

### Three invariants to guarantee

1. **No privileges before approval:** `device_code` + `user_code` only identify a transaction, not an issued grant.
2. **Must belong to the same transaction:** the AS must never take an approve action on `user_code` from transaction A and issue tokens for `device_code` from transaction B.
3. **No reuse after terminal state:** once **DENIED**, **EXPIRED**, or **CONSUMED**, resending `device_code` can never revive the old session into an active one.

## 3. Starting the session: device authorization response

The device client sends a request to the AS-advertised **device authorization endpoint**, distinct from the token endpoint. The exact path depends on the provider; `/oauth/device_authorization` below is an example only.

~~~http
POST /oauth/device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=tv-client&scope=media%3Aplay
~~~

For a **public device client**, `client_id` is typically a public identifier. If the AS registers the client as **confidential** and requires client authentication, the device must apply the registered authentication method; never treat `client_id` as a password.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "device_code": "<high-entropy-device-code>",
  "user_code": "WJRD-KLHP",
  "verification_uri": "https://auth.example.test/activate",
  "verification_uri_complete": "https://auth.example.test/activate?user_code=WJRD-KLHP",
  "expires_in": 600,
  "interval": 5
}
~~~

Per RFC 8628:

- `device_code`: **required**, used by device at the token endpoint.
- `user_code`: **required**, for end user to enter at the verification URI.
- `verification_uri`: **required**, where end user opens to complete interaction.
- `verification_uri_complete`: **optional**, convenient URI that can pre-include the user code (e.g., QR code).
- `expires_in`: **required**, number of **seconds** both `device_code` and `user_code` remain valid.
- `interval`: **optional**, minimum spacing between device polls in **seconds**; if absent, client **must default to 5 seconds**.

**Do not invent another meaning for `expires_in`:** it is the **device/user code lifetime**, **not the TTL of the access token issued later**. The later access token response carries its own `expires_in` applying to the access token.

### When displaying to the user

~~~text
Connect your TV

1. Open https://auth.example.test/activate on your phone.
2. Enter code: WJRD-KLHP
3. Review the app/device name and requested permissions.
4. Choose Allow or Deny.

This code expires in about 10 minutes.
Do not share codes with strangers asking over chat or phone.
~~~

The UI should show the **trusted AS's verification URI**, never a URL from arbitrary input. When using QR or `verification_uri_complete`, let the user verify the domain and request identity. **Never put `device_code` into public QR/URLs**; it is a sensitive value for token endpoint polling.

## 4. Device polling at the token endpoint

After receiving the response, the device starts polling the **token endpoint**, **never earlier than the specified `interval`**. Public client example:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&
device_code=<redacted-device-code>&
client_id=tv-client
~~~

The **exact** unencoded grant type value is:

~~~text
urn:ietf:params:oauth:grant-type:device_code
~~~

The AS must check that `device_code` is valid, belongs to **the exact client**, session state, polling rate, grant requirements, and client authentication if applicable.

### What can the polling outcome be?

| AS state | Token endpoint response | What does the device do? |
|---|---|---|
| **PENDING** | `authorization_pending` | Keep waiting at least `interval` before next attempt |
| **PENDING + polling too fast** | `slow_down` | **Add 5 seconds to interval** for subsequent polls and continue |
| **APPROVED and valid** | **Successful access token response** | Receive tokens, **stop polling**, proceed to call RS with right audience |
| **DENIED** | `access_denied` | **Stop polling**, display denial, do not auto-retry grant |
| **EXPIRED** | `expired_token` | **Stop polling**, clean up transaction; start new flow only when appropriate |
| **Other OAuth errors** | e.g., `invalid_client`, `invalid_grant` depending on case | Do not treat as pending; handle error/stop per contract |

**Specifically:** `access_denied` and `expired_token` are **not signals to "try again in a few seconds" with the same code**. They are terminal outcomes of the authorization session. Only `authorization_pending` and `slow_down` remain continuable polling states per RFC.

## 5. Four errors to distinguish: pending, slow_down, denied, expired

### `authorization_pending`: no user decision yet

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_pending"}
~~~

This state means the AS **has not yet received a completed approval** for the transaction. Issue no access token; the client **can continue polling per `interval`** until the outcome changes or the code expires. Never display "Login failed" on every pending response.

### `slow_down`: continue, yet poll more slowly

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"slow_down"}
~~~

RFC 8628 requires the client to **increase the polling interval by 5 seconds** after `slow_down` and keep that increment for **subsequent polls**. Example with initial `interval` of 5 seconds:

~~~text
T0     Device gets interval=5
T0+5   Poll -> authorization_pending
T0+10  Poll -> slow_down
T0+20  Poll (increased to 10s) -> authorization_pending
T0+30  Poll (still at least 10s) -> slow_down
T0+45  Poll (increased to 15s)
~~~

This schedule is **illustrative only**, excluding jitter, network latency, and server scheduler variance. Never reset to 5 seconds after a subsequent `authorization_pending`; doing so violates the interval-increase rule once the AS emits `slow_down`.

If a token request hits a **network timeout**, the RFC recommends the client **reduce polling frequency**, e.g., using exponential backoff, to avoid overloading the AS. With HTTP 429 or `Retry-After`, honor quota/policy without polling faster than the active floor; `Retry-After` never revives an expired code.

### `access_denied`: end user denied

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"access_denied"}
~~~

The AS recorded that the user **denied** the authorization request (or policy returned an equivalent refusal). The client **must terminate waiting on the current session per RFC behavior**, discard the code from active state, and display a calm message such as: "Connection denied. This device was not granted access." Do not blame the user or treat the error as `authorization_pending`.

**Never silently spawn a new device authorization session immediately after denial.** A refusal must be respected. Start a new session only upon **active user interaction** and when policy permits.

### `expired_token`: device code expired

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"expired_token"}
~~~

Once `expires_in` elapses, the device authorization session **is no longer eligible to complete**. The device must **stop polling**, clear old transaction state, and inform the user: "Connection code expired. Select Retry to get a new code." If the user is still on the verification page, the AS should indicate the code expired and prevent **late approval** from reviving the grant.

**Do not confuse `expired_token` in the device grant with a JWT access token hitting `exp` at a Resource Server.** The two boundaries belong to **different phases**, with distinct policies and enforcing parties.

## 6. Lifecycle and state machine of device authorization

A reference AS model:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Create device_code/user_code
    PENDING --> PENDING: Poll per interval / pending, slow_down
    PENDING --> APPROVED: User authenticates + approves, code unexpired
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: Deadline reached
    APPROVED --> CONSUMED: Valid poll, AS issues tokens once
    APPROVED --> EXPIRED: Deadline reached before exchange
    DENIED --> [*]: Terminal, no tokens issued
    EXPIRED --> [*]: Terminal, no tokens issued
    CONSUMED --> [*]: Terminal, never re-issue tokens
~~~

This is an **illustrative architectural model**, not table/state names mandated by the RFC. Some AS designs consume grants in another step; the invariant remains **tokens are issued only when the transaction is approved, unexpired, matches the client, and was not previously exchanged**.

### State invariants

1. **PENDING issues no tokens:** polling returns pending/`slow_down`, no access token.
2. **DENIED is terminal:** issue no tokens for a denied device code.
3. **EXPIRED is terminal:** issue no tokens once the deadline passes, even if the user clicks approve late.
4. **APPROVED is valid only while unexpired:** approval is unconsumed and still within the permitted window.
5. **CONSUMED never re-issues:** concurrent polling across multiple AS instances must ensure no policy-violating double issuance occurs.
6. **Client binding stays intact:** never issue tokens to a different `client_id` merely because it knows the device code.
7. **Denial/expired responses are not refresh tokens:** never try exchanging terminal codes in another grant.

### How to handle "user approved right at the expiration instant"?

This is the **race between approval and expiration**:

~~~text
transaction deadline = 10:10:00 server time

10:09:59.900  User clicks Allow
10:10:00.050  AS processes/commits approval
10:10:00.100  Device polls /token
~~~

If the transaction **already expired before approval was committed/accepted per policy**, the AS must refuse to revive the session. Even if a valid approval was recorded prior to expiry, the AS still checks expiration at **token issuance** per its committed implementation. Never trust browser-sent timestamps or the TV's clock to decide grant validity.

The AS should define a **server-side authoritative deadline**, execute transitions atomically/serially, and maintain consistent clock policies across replicas; never let one node return `expired_token` while another issues access tokens from the same `device_code` past the deadline.

## 7. Distinguishing lifetimes of device codes, user codes, and access tokens

Suppose the AS returns `expires_in=600` and `interval=5`. This is **the authorization transaction's lifetime**, not the user's login session duration or the later token TTL.

~~~text
T0:     AS issues device_code D1 + user_code U1
T0+5:   Device polls -> authorization_pending
T0+90:  User opens verification_uri, hasn't decided
T0+580: Device polls -> authorization_pending
T0+600: D1/U1 expire
T0+610: Device polls -> expired_token (if still sent)

If AS issues tokens at T0+120 after approval:
  token response carries its own expires_in, e.g., 900 seconds
  RS validates access token expiry/audience/scope separately
~~~

### How does the client compute local expiry?

The client should track expiration using a **monotonic clock** for elapsed runtime, favoring a **conservative** deadline. Setting deadline = "response arrival time + expires_in" can be slightly more optimistic than true server expiration because the AS issued the code **before the response reached the TV**. Anchor from request start time and subtract a safety margin for network/scheduling:

\[
T_{\text{stop-local}} \le
T_{\text{request-start}} + \max(0,\ \texttt{expires\_in} - \Delta)
\]

Where `Δ` is a safety margin per SLA/transit time (e.g., a few seconds); there is no single fixed RFC constant mandated for every device. **The AS is always the final authority** on code validity; the client deadline exists solely to **stop early** and avoid needless polling.

### What if user code and device code seem to have "different lifetimes"?

Per RFC 8628, `expires_in` describes the valid lifetime of **both `device_code` and `user_code`**. Even if a system has another internal UX/timeout, it must never issue tokens outside the advertised **device authorization lifetime**. Never extend `device_code` just because the user opened the page without clicking approve yet; never alter `interval` or `expires_in` on an old session with a bogus request.

### Rules for devices with inaccurate clocks

IoT devices may have unsynchronized wall clocks. When calculating spacing between polls and remaining wait time, prefer **monotonic elapsed time**, while keeping HTTPS and required validation. Never "fix" expiration by turning back the client clock; validity is decided by the AS.

## 8. Denial is a security decision, not a network error

Users may deny because they do not recognize the device, suspect phishing, disagree with scopes, or simply change their mind. **`access_denied` must be treated as an authorization decision**:

| Cause | What AS must do | What device must do |
|---|---|---|
| User clicks **Deny** | Record DENIED/terminal state, issue no tokens | Stop polling, report refusal calmly without pressuring |
| User leaves page undecided | Keep PENDING until expiry or policy limit | Poll slowly at interval; stop upon expiry |
| User enters expired user code | Disallow approving that code | Show new code **only if user actively requests** |
| User enters non-existent code | Leak no grants/identities, throttle guessing | Never assume a code was granted |
| Client sees network error | Keep cautious local state | Back off, do not label `access_denied` without AS confirmation |
| Client cancelled locally | Stop client UI/polling | Do not claim AS already DENIED unless verified |

**Local cancellation and AS denial are distinct states.** A "Cancel" button on the TV may simply halt polling and clear the code from memory; RFC 8628 **does not define a mandatory revocation/cancellation endpoint for a PENDING device authorization session**. If a product wants early server-side cancellation, it needs a dedicated protected API/policy and must not assume every AS supports it.

### Must tokens be revoked after denial?

If **no access token was ever issued** in the session, there is no access token from this session to revoke. **Denial prevents issuance**, whereas **OAuth Token Revocation (RFC 7009)** acts on **already-issued** tokens/grants. If the device already held tokens from an older session, denying a **new session** does not automatically revoke old tokens; logout/revocation must be designed separately.

## 9. Designing a safe polling client: stop conditions and backoff

A device client must never implement:

~~~text
while (true) {
    POST /token (device_code)
    sleep(1 second)
}
~~~

That loop can violate `interval`, ignore `slow_down`, burn quotas, fail to stop on denial/expiry, and become a DoS source against the AS when thousands of devices do it.

### RFC 8628-aligned polling algorithm

~~~text
session = deviceAuthorizationResponse
interval = session.interval if present, else 5 seconds
deadline = conservative local deadline before device_code expires

while user has not actively cancelled:
    if deadline reached:
        stop; report code expired; do not auto-start new session

    wait at least interval since last poll
    if deadline reached after wait: stop

    result = POST /token with device_code, client binding
    if result == access_token response:
        stop polling; store tokens securely and call APIs
    if result == authorization_pending:
        keep interval; proceed to next eligible poll
    if result == slow_down:
        interval = interval + 5 seconds; proceed to next poll
    if result == access_denied:
        stop; discard code; show user denied
    if result == expired_token:
        stop; discard code; show code expired
    if result is network timeout/5xx:
        back off per policy; never poll faster than current interval
    if result is another OAuth error:
        stop; handle error per policy; never treat as pending
~~~

**Timing note:** `interval` is the **minimum** delay between polls, not a rigid schedule forcing the device to send on exact second N. Schedulers may run slower, adding jitter/backoff. If a poll takes several seconds, space the next poll per AS policy; never burst "missed" requests when connectivity returns.

### RFC-required vs. defensive policy

| Condition | Required behavior |
|---|---|
| Missing `interval` in device authorization response | Use **5-second default** per RFC 8628 |
| `authorization_pending` | Wait full polling interval before repeating |
| `slow_down` | **Add 5 seconds** for subsequent polls |
| `access_denied` | **Do not keep** sending token requests for the denied device code |
| `expired_token` | **Do not keep** polling old code; can start new flow upon user interaction |
| Successful access token response | Stop polling immediately; handle tokens per profile |
| Network timeout/connection failure | **Reduce polling frequency**, e.g., exponential backoff |
| HTTP 429/`Retry-After` | Coordinate rate-limit policy without violating `interval`/`slow_down` floor |
| Browser/local user clicks Cancel | Stop client polling; do not assume AS recorded DENIED unless verified |

### Why avoid auto-restarting immediately after `expired_token`?

When a user walks away or loses their phone, a device automatically calling `/device_authorization` after every expiration will:

- Generate **endless fresh user codes**, cluttering UI and inflating AS load.
- Prolong an unwanted login prompt.
- Blur the distinction between a user **actively retrying** and client spam.
- Widen the social engineering surface because live codes keep appearing with no user present.

Good UX says **"Code expired — Select Retry to get a new code."** On a CLI, require an explicit command or interactive confirmation instead of an infinite loop.

## 10. Java 17: poller respecting denial, expiry, and `slow_down`

The snippet below is **illustrative code focused on the client state machine**, not a complete OAuth SDK. It assumes `TokenEndpoint` is implemented with a trustworthy HTTP client: HTTPS, registration-compliant client auth/binding, form encoding, status/JSON parsing, timeouts, and **never logging device codes or tokens**.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class DeviceCodePoller {

    enum Status {
        AUTHORIZATION_PENDING,
        SLOW_DOWN,
        ACCESS_DENIED,
        EXPIRED_TOKEN,
        SUCCESS,
        OTHER_ERROR
    }

    record DeviceSession(
        String clientId,
        String deviceCode,
        long expiresInSeconds,
        Long intervalSeconds
    ) {}

    record PollResult(Status status, String accessToken) {}

    interface TokenEndpoint {
        PollResult poll(String clientId, String deviceCode)
            throws Exception;
    }

    interface Cancellation {
        boolean isCancelled();
    }

    static String awaitAccessToken(
        DeviceSession session,
        TokenEndpoint endpoint,
        Cancellation cancellation
    ) throws Exception {
        if (session.expiresInSeconds() <= 0) {
            throw new IllegalStateException("Device code expired");
        }

        // Device response already crossed the network. Subtract a safety margin;
        // production code should anchor from when the request began.
        long usableSeconds = Math.max(
            0L, session.expiresInSeconds() - 10L);
        long deadline = System.nanoTime()
            + TimeUnit.SECONDS.toNanos(usableSeconds);

        // Per RFC: if interval is omitted, use 5 seconds.
        long interval = session.intervalSeconds() == null
            ? 5L
            : Math.max(1L, session.intervalSeconds());

        while (!cancellation.isCancelled()) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new IllegalStateException("Device code expired");
            }

            long waitNanos = TimeUnit.SECONDS.toNanos(interval);
            if (remaining <= waitNanos) {
                // Do not poll right at the instant the code expires.
                throw new IllegalStateException("Device code expired");
            }
            TimeUnit.NANOSECONDS.sleep(waitNanos);
            if (cancellation.isCancelled()) break;

            PollResult response = endpoint.poll(
                session.clientId(), session.deviceCode());

            switch (response.status()) {
                case AUTHORIZATION_PENDING -> {
                    // Keep active interval.
                }
                case SLOW_DOWN -> {
                    // Applies to all subsequent polls.
                    interval = Math.addExact(interval, 5L);
                }
                case ACCESS_DENIED ->
                    throw new IllegalStateException(
                        "User denied authorization");
                case EXPIRED_TOKEN ->
                    throw new IllegalStateException(
                        "Device code expired at server");
                case SUCCESS -> {
                    if (response.accessToken() == null ||
                        response.accessToken().isBlank()) {
                        throw new IllegalStateException(
                            "Invalid token response");
                    }
                    return response.accessToken();
                }
                default ->
                    throw new IllegalStateException(
                        "Non-retryable token endpoint error");
            }
        }
        throw new IllegalStateException("Authorization cancelled locally");
    }
}
~~~

**Essential example limitations:**

- Uses `Thread.sleep` via `TimeUnit`, suitable for demonstrating the state machine, **not advice to block a dedicated thread per TV/CLI** on servers managing thousands of sessions. Production can use schedulers or non-blocking state machines.
- `System.nanoTime()` measures monotonic elapsed time in the JVM, yet the illustrative deadline **starts on response arrival**. Better to capture the timestamp **before the device authorization request**, subtract a safety margin, and handle `expires_in` per AS contract without extending limits.
- `TokenEndpoint.poll` omits **network timeout/backoff, 429, OAuth JSON errors, and correlation IDs**. Production must handle network errors and reduce cadence rather than spinning rapidly.
- `Math.addExact` can throw on overflow if `interval` input is abnormal; production clients must **validate/cap inputs** and deadlines. `expires_in`/`interval` must be parsed and validated.
- No `refresh_token`/ID token, client secret handling, DPoP/mTLS, or token storage appears in `PollResult`. Handle those separately if the AS actually issues them.
- Stopping client-side **does not guarantee the server-side transaction was cancelled**. A well-managed AS lets pending transactions expire if no decision or cancel mechanism occurred.

### Why use a typed `Status` instead of string matching via `contains`?

The token endpoint's **success** response differs structurally from OAuth **errors**. Production code must parse JSON, HTTP status, and the `error` field precisely, avoiding:

~~~text
UNSAFE:
  if responseText.contains("pending") then retry
  if httpStatus == 400 then retry
  if body is not empty then assume success
~~~

Retrying blindly on any HTTP 400 makes the client loop forever after `access_denied`/`expired_token` and masks `invalid_client`/`invalid_grant` alerts.

## 11. Authorization Server: handling terminal states and concurrency

An AS can store each device authorization transaction with fields like:

| Illustrative internal field | Meaning |
|---|---|
| `transaction_id` | Unique internal key |
| `device_code_digest` | Secure lookup value derived from high-entropy device code |
| `user_code_lookup` | Controlled, brute-force-protected lookup |
| `client_id` | Client registration to which device authorization was issued |
| `requested_scopes` / `resource` | Requested privileges/resource; must be checked by AS |
| `created_at` / `expires_at` | Server-side authoritative lifetime |
| `status` | PENDING, APPROVED, DENIED, EXPIRED, CONSUMED or equivalent model |
| `approved_subject` | Approving user if succeeded |
| `attempts` / `last_poll_at` / `poll_interval` | User-code/polling rate limiting and `slow_down` |
| `version` | Prevents races between approve/deny/expire/consume |

This is a **reference schema**, not a format mandated by RFC 8628. The AS can store opaque codes as digests/HMACs depending on entropy and threat model, while enforcing DB access controls, retention, and logging redaction.

### Authorization server pseudocode

~~~text
createDeviceAuthorization(client, requestedScopes):
    validate client registration, scope/resource policy
    D = new high-entropy unique device_code
    U = new human-friendly user_code with uniqueness control
    expiresAt = authoritativeServerNow + configuredLifetime
    store transaction:
        D, U, client, requestedScopes, expiresAt, status=PENDING
    return device_code, user_code, verification_uri,
           expires_in, interval

verifyUserCode(user, U, decision):
    authenticate user on trusted AS site
    enforce rate limit and protect user_code lookup
    tx = lookup(U)
    if missing or tx.expired or tx.status != PENDING:
        show safe invalid/expired/terminal message
        do not re-activate tx
    display bound client/device, requested scopes and resource
    if user chooses DENY:
        atomically transition PENDING -> DENIED
    else if user explicitly APPROVES:
        atomically transition PENDING -> APPROVED with subject/grant

pollTokenEndpoint(client, D):
    validate actual client identity/binding
    tx = lookupByDeviceCode(D)
    if invalid binding: reject per OAuth security contract
    if serverNow >= tx.expiresAt:
        atomically mark EXPIRED if not already terminal
        return expired_token
    if tx.status == DENIED:
        return access_denied
    if tx.status == PENDING:
        enforce interval; return authorization_pending or slow_down
    if tx.status == APPROVED:
        atomically transition APPROVED -> CONSUMED
        issue tokens only for approved grant/client/resource/scopes
    if tx.status == CONSUMED:
        reject replay; do not issue another token
~~~

**Note on check order and terminal states:** The pseudocode checks `expiresAt` before `DENIED` solely to illustrate one error-reporting policy. In practice, if a code was DENIED and then passed its deadline, the AS must guarantee **no token issuance**; deciding whether to return `access_denied` or `expired_token` must stay consistent with state/contract and avoid unintended information disclosure channels.

### Two concurrent poll requests after approval

~~~text
AS state: APPROVED, code D1 unconsumed

TV poll #A: D1 -> AS-1 node
TV poll #B: D1 -> AS-2 node

WRONG:
  both read APPROVED -> both issue tokens/refresh tokens

RIGHT:
  atomic compare-and-set APPROVED -> CONSUMED
  at most one token issuance succeeds per policy
  the other request is rejected; no second grant created
~~~

A transaction/DB consistency mechanism can use locks, CAS/versioning, transactional updates, or an issuance model with appropriate idempotency; ensure **token issuance and marking consumed** cannot leave an inconsistent state on a crash between them. Never lock solely in Java process memory across multiple replicas.

### Race between approve, deny, and expiry

When a user clicks **Deny** in one tab while another tab clicks **Approve**, the AS must pick **one valid terminal/committed transition** by commit order. Never allow PENDING → DENIED and then PENDING → APPROVED due to two nodes overwriting each other. Once the deadline passes, the transaction **must never be retroactively approved**. Concurrency tests must run truly concurrently, not just mocking handlers sequentially.

## 12. Securing `user_code`: preventing brute force and remote phishing

Unlike high-entropy `device_code`, `user_code` is designed to be **short/easy to type**. Hence the user-code entry endpoint is a target for **online guessing**. The AS must combine sufficient entropy for its validity window, attempt caps, and multi-signal rate limiting.

### User-code guessing attack

~~~text
Attacker:
  tries user_code AAAAAAAA
  tries user_code AAAAAAAB
  tries user_code AAAAAAAC
  ...

If AS lacks rate limits and user_code has low entropy:
  attacker can discover a PENDING transaction
~~~

The AS must:

- Use codes with sufficient entropy for the short lifetime and concurrent session count.
- **Rate-limit online guessing** across multiple signals (session/IP/device/client/user) without letting attackers lock out victims easily via self-declared IDs.
- Never reveal **which user owns the code** or profile data to unauthenticated callers.
- Never let a strange request be approved via **auto-approve** on code receipt; require sign-in and explicit consent confirmation.
- Craft wrong/expired code error messages carefully so they do not become an oracle for active grants.

### Remote phishing: attacker tricks victim into approving attacker's code

A subtle scenario:

~~~mermaid
sequenceDiagram
    autonumber
    participant X as Attacker with device X
    participant AS as Authorization Server
    participant U as Victim
    X->>AS: Request device_code DX, user_code UX
    AS-->>X: DX + UX + verification_uri
    X->>U: "Sign in to fix account, enter code UX"
    U->>AS: Open AS verification URI, enter UX
    AS->>U: Display client/device + requested scopes
    alt User spots unfamiliar request
        U->>AS: Deny
        AS-->>X: access_denied on poll
    else User is fooled and approves
        U->>AS: Allow
        AS-->>X: Tokens may be issued to device X
    end
~~~

**Never say "the verification URL is on the AS domain, so it is definitely safe."** The genuine AS page can still accept **an attacker-created code**. AS UX and policy must warn users to enter only codes **displayed on a device they initiated themselves**, confirm **app/device name**, **scopes**, and where appropriate **matching codes/device traits**.

Users should be encouraged to **click Deny** when they do not recognize a request. Once denial is recorded, the attacker's device gets only `access_denied` and cannot issue access tokens from that session.

### `verification_uri_complete` and QR codes do not waive user-intent checks

A QR containing the user code speeds up entry, yet can be slipped into phishing emails/chats. The AS must never auto-allow merely because a browser opened `verification_uri_complete`. Preserve proper authentication/consent interactions and clearly display the request being approved.

## 13. Preventing leaks when transporting codes and tokens

**`device_code` is a sensitive value** because anyone holding it (and satisfying client binding) can query the token endpoint; if the user later approves, an attacker holding the right code can attempt to claim tokens. Keep device codes out of URLs, logs, and support channels.

| Value | Suitable channel | Avoid |
|---|---|---|
| `device_code` | HTTPS POST device → AS token endpoint | URL queries, QR, shared clipboards, screenshots/logs/analytics |
| `user_code` | Displayed on device for user to enter on AS page | Sending to strangers, turning into API credentials, unnecessary logging |
| `verification_uri` | Trusted AS URL displayed to open in browser | Attacker-specified URLs |
| `verification_uri_complete` | Convenient link/QR if AS supports and user checks source | Auto-approve; logging full code-bearing URLs across systems |
| **Issued access token** | `Authorization: Bearer` to exact RS per RFC 6750 or proof-bound profile | Device code endpoint, URL queries, logs, wrong-audience APIs |
| **Refresh token if present** | AS token endpoint, protected storage per client profile | Sending to RS, skipping rotation/reuse detection |
| **OIDC ID token if present** | Client checking authentication/issuer/audience per OIDC | Sending in place of access token to Resource Server |

### TLS and HTTP response caching

The device authorization endpoint and token endpoint must use properly verified **HTTPS**. Token/authorization responses containing sensitive codes must not pass through uncontrolled HTTP caches; e.g., use `Cache-Control: no-store` and `Pragma: no-cache`. Proxies, APMs, tracing, and exception handlers must redact request/response bodies containing codes/tokens.

**Signed JWT access tokens can still expose claims** because JWS does not encrypt payloads. When an RS receives a token, it must verify issuer, signature/key or introspection, audience, expiry, scope, and business permissions. **Never** infer API permissions solely from the AS having previously issued a valid device code.

## 14. How do denial/expiration differ from revocation, refresh, and logout?

| Event | Phase | Outcome | Not synonymous with |
|---|---|---|---|
| `authorization_pending` | Before approval | No token issued yet, waiting | User denied or code expired |
| `slow_down` | Before approval, polling too fast per AS | Slow down polling cadence; no token yet | Grant issued |
| `access_denied` | Authorization session | User/policy refused; stop session | AS revoking all other access tokens/sessions of account |
| `expired_token` | Device/user code lifetime | Device code expired; no tokens via this session | API JWT access token hitting `exp` |
| **Access token expiry** | After token issuance | RS rejects token post-expiry | Device code expiring in a new session |
| **Refresh token rotation** | After grant/tokens exist, if AS issues RT | Replaces current refresh token; detects reuse per policy | Polling `device_code` |
| **RFC 7009 revocation** | After tokens/grant issued | AS processes token/grant revocation request | User clicking deny before any token was issued |
| **Local logout/cancel** | Client/session | Cleans up client data/session | AS having received a DENIED decision |

If the user denies device session **D2**, while the TV is already logged in from an older grant **G1**, G1's token status does not automatically change. To stop the TV from using old access tokens, perform **logout/revocation** per appropriate policy. Do not delete old tokens solely because a new pairing session was denied, unless the product intentionally enforces a broader security policy and communicates it clearly.

### After approval, the AS can issue JWT or opaque access tokens

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user:an",
  "aud": "media-api",
  "client_id": "tv-client",
  "scope": "media:play",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

This is an **illustrative JWT payload**, not a signed JWT. `sub` can be the subject authenticated on the second device per profile; `client_id` identifies the token-receiving client. Valid bearer tokens can still be copied and replayed at the Media API until expiry or blocked by the RS. **The Device Authorization Grant does not automatically make access tokens sender-constrained**; if the threat model requires it, consider DPoP/mTLS per profile and client/AS/RS support.

## 15. Observability, alerting, and incident handling

A system supporting hundreds of thousands of TVs/CLIs needs visibility into **which sessions stay pending too long, whether denials spike, and whether polling exceeds quotas**, without turning logs into a repository of `device_code`s and access tokens.

| Metric/audit | Should log | Should NOT log |
|---|---|---|
| `device_authorization_started` | Verified client registration, scope class, device/flow type, timestamp, request ID | Raw `device_code`, `user_code` |
| `device_authorization_approved` | Internal transaction ID, approved scope/subject metadata under ACL, timestamp | Token response, plaintext user code |
| `device_authorization_denied` | Client, policy reason class if appropriate, timestamp, correlation ID | Passwords, sensitive user details |
| `device_authorization_expired` | Expired session count, client group, wait duration | Device code used as a metric label |
| `device_poll_pending_total` | Pending frequency by client type | Raw device code |
| `device_poll_slow_down_total` | Count of AS throttle requests | Secrets/tokens and user code |
| `user_code_guess_denied` | Rate limit events, controlled brute-force signals | Full list of guessed codes |
| `device_code_replay_rejected` | Rate of consumed/terminal codes resent | Original device code value |

Metadata like subject ID, device ID, and network address can constitute personal data. Restrict audit log access, apply sensible retention, and tune alert thresholds to avoid excessive false positives.

### Noteworthy signals

- One `client_id` repeatedly opening new sessions right after `expired_token` with no user activity.
- Rising `slow_down` rates because devices poll faster than `interval`.
- One network source trying many different `user_code`s.
- `access_denied` spiking after a client UX change causing users not to recognize the device.
- A device authorization session marked EXPIRED yet another AS instance still issues tokens.
- Successful token issuance from a terminal code previously recorded DENIED/CONSUMED.
- Users complaining they were asked to enter a code they don't see on their own device (phishing indicator).

### When device code theft is suspected

1. Lock down logs/telemetry and the leak vector; treat `device_code` as sensitive.
2. Identify client and transaction via metadata **without printing raw codes in reports**.
3. Block pending or approved sessions per AS policy; if access/refresh tokens were already issued, apply appropriate **revocation at AS/RS**.
4. Investigate whether the user was tricked into entering a code or a legitimate session was approved; distinguish user intent from replay.
5. Reassess rate limits, TTLs, token binding, UI, and concurrency tests.

Never just wipe the code from the TV screen and assume the AS deleted the session. The AS holds independent state and may already have recorded approval/token issuance depending on timing.

## 16. Test matrix for denial, expiration, and polling

Assumptions:

~~~text
Device client ID: tv-client (public)
Device authorization endpoint: https://auth.example.test/device_authorization
Token endpoint: https://auth.example.test/oauth2/token
Verification URI: https://auth.example.test/activate
expires_in = 600 seconds
interval = 5 seconds
Resource server: media-api
scope = media:play
~~~

| Scenario | Setup | Expected outcome |
|---|---|---|
| **Valid initiation** | Registered public client requests valid scope | AS returns `device_code`/`user_code`/`verification_uri`/`expires_in`, optional `interval` |
| **Missing `interval`** | Response omits `interval` | Client defaults to **5 seconds** |
| **Polling too early** | Send `/token` right after device auth | Client must honor interval; AS may return `slow_down` |
| **User hasn't responded** | Client polls after 5 seconds | `authorization_pending`, no access token |
| **User still pending for multiple rounds** | AS keeps returning pending | Client maintains interval, stops on expiry |
| **Single `slow_down`** | AS returns `slow_down` at interval=5 | Subsequent waits **at least 10 seconds** |
| **Two `slow_down`s** | AS returns `slow_down` again | Client raises to **at least 15 seconds**, never resets to 5 |
| **Network timeout** | Poll loses response | Reduce frequency/backoff, no retry burst |
| **HTTP 429** | AS/edge rate limit | Honor backoff/`Retry-After` and expiry limit |
| **User approves before deadline** | AS records valid approval, client polls | Tokens issued to exact client/grant, polling stops |
| **User clicks Deny** | AS transitions PENDING → DENIED | Token endpoint returns `access_denied`, client stops |
| **User leaves page** | No decision | Pending until expiry, then expired; no auto-approve/deny |
| **Expires while PENDING** | Server clock ≥ deadline | `expired_token`; no tokens issued |
| **Code used after expiration** | User enters U1 at AS when U1 is expired | UI shows expired; never revives transaction |
| **Approval right at deadline** | Concurrent approve/expire across AS replicas | One consistent committed state, no tokens issued past terminal expiry |
| **Deny races approve** | Two tabs perform conflicting actions | Only one valid transition, never approve after DENIED |
| **Concurrent polls after approval** | Two requests with same `device_code` | Never issues two grants/tokens outside policy |
| **Poll after consumed** | D1 already exchanged, resent | AS rejects replay; issues no tokens again |
| **Poll after DENIED** | Client repeats request with denied D1 | Issues no tokens; compliant client already stopped |
| **Wrong `client_id`** | Device code issued to client A, polled by client B | AS rejects per client binding, leaks no tokens |
| **Confidential client wrong credentials** | Auth-required client provides wrong secret | Client authentication error; never treated as pending |
| **`user_code` guessed** | Source probes codes in bulk | Rate limit and leaks no identity/grant |
| **Mistyped code** | User enters non-existent U | Safe error, never approves another session |
| **Remote phishing** | Attacker sends own code to victim | AS UI clearly displays request; user can deny |
| **AS downtime** | Network drop before deadline | Client backs off, never extends code, never claims approved |
| **AS returns other errors** | `invalid_client`/`invalid_grant` | Stop/handle error per policy; never retry as pending |
| **Local cancel** | User clicks Cancel on TV | Device stops polling, clears local state; never assumes AS set DENIED |
| **Expired does not auto-restart** | Client gets `expired_token` | Stops, shows "Retry" button; never opens infinite sessions |
| **JWT access token wrong audience** | TV token sent to another API | Resource Server rejects even though device grant succeeded |
| **Token leaked after approval** | Attacker copies bearer access token | PKCE/device flow does not stop this automatically; check TTL/revoke/sender binding |
| **Sensitive data logged** | Inspect gateway/APM/exceptions | Never emits raw `device_code`, tokens, or client secrets |

### Testing with fake clocks and concurrency

Mocking a single poll returning `expired_token` is insufficient. Use a **fake clock** on the AS and transaction store to verify exact deadline behavior, e.g.:

~~~text
T0:     issue D1 (expires_at=T0+600s)
T0+599: device polls -> authorization_pending
T0+600: user clicks approve; concurrent expiration job
T0+601: device polls -> expired_token / terminal rejection

Assert:
  issued_access_tokens(D1) == 0
  session_state(D1) in {EXPIRED, terminal state no-issuance}
  no path can set transaction back to PENDING or APPROVED
~~~

**The test above models the case where approval did not commit validly before the deadline.** If approval completed before the deadline, tests must verify token issuance per the AS's **expiry/consumption policy**, rather than claiming every near-deadline approval is invalid. Run concurrency tests across multiple AS nodes or the transaction layer rather than just `synchronized` inside one JVM.

## 17. Case exercise: smart TV, two codes, and one decision

A TV registers `client_id=tv-client`, and the AS returns:

~~~json
{
  "device_code": "D1-opaque-redacted",
  "user_code": "WJRD-KLHP",
  "verification_uri": "https://auth.example.test/activate",
  "expires_in": 600,
  "interval": 5
}
~~~

The TV queries the token endpoint at these times:

| Seconds from T0 | Response | Meaning |
|---|---|---|
| 5 | `authorization_pending` | User hasn't decided |
| 10 | `slow_down` | AS asks to increase polling interval |
| 20 | `authorization_pending` | Waiting at new 10-second interval |
| 30 | `access_denied` | User clicked deny |

**Question 1. After second 30, may the TV keep polling with D1 at seconds 40 and 50?**

**No.** `access_denied` is terminal. The device must stop this session, purge D1 from active state, and display a message that the user denied the connection.

**Question 2. After `slow_down` at second 10, can it revert to 5 seconds if the next response is `authorization_pending`?**

**No.** RFC 8628 requires increasing the interval **by 5 seconds for subsequent polls**. Here, from 5 to at least 10 seconds, keeping the raised level unless further changed by AS/quota policy.

**Question 3. If the user never responds by second 600, what should the TV do?**

Stop polling when the code expires per conservative local deadline; any remaining request reaching the AS would receive `expired_token`. Show the code expired and create a new session only if the user actively selects retry.

**Question 4. User clicks Allow on phone after second 600 and resubmits the same user code. Are tokens issued?**

**No.** The AS must enforce transaction lifetime against server time and never revive expired D1/U1; it can allow starting a new session **with new codes** if requested by the user.

**Question 5. A stranger sends that exact code WJRD-KLHP via text and tells An to enter it to verify her account. Should An comply?**

**No.** An should only enter codes displayed on **the device she is actively connecting**, verifying AS domain, app/device name, and scopes on the consent screen. A code sent via chat could be the user code of an **attacker-controlled device**.

**Question 6. When the AS returns `access_denied`, is an RFC 7009 call needed to revoke the pending session's token?**

**There is no new access token to revoke** if the session never issued one. RFC 7009 applies to already-issued tokens/grants; tokens from older sessions are separate.

**Question 7. If the TV successfully receives an access token before expiry and is later stolen, can `user_code` still let the thief access the API?**

**No**, in terms of the consumed user code itself: API access depends on **the access token and RS policy**, not `user_code`. Protect tokens on the device, apply logout/revocation at AS/RS, and enforce scope/audience/expiry.

**Question 8. May the AS issue tokens twice when two polling requests arrive simultaneously after approval?**

It must never create **two policy-violating token issuances** due to a race. Enforce atomic `CONSUMED`/single-use state, handle network retries, and apply idempotency only if safely designed and supported by the AS, rather than read-then-update later.

## 18. Pre-production checklist for device authorization

1. **Right grant:** Use RFC 8628 when devices lack convenient browser/input; never confuse `device_code` with authorization code/PKCE or access tokens?
2. **Right endpoints:** Device authorization endpoint issues codes; token endpoint accepts `urn:ietf:params:oauth:grant-type:device_code`?
3. **Client binding:** `device_code` bound to client registration and grant; confidential clients authenticate per config if required; public `client_id` is not a password?
4. **Complete response:** Includes `device_code`, `user_code`, `verification_uri`, `expires_in`; `interval` optional defaulting to 5 seconds when omitted?
5. **Safe code generation:** High-entropy `device_code`; short `user_code` still has adequate entropy/rate limits for its active window?
6. **Safe verification page:** Trusted AS domain, user authentication, clear client/device/scopes, no auto-approve from QR/URI?
7. **Quota-compliant polling:** Waits full `interval`, adds 5 seconds on each `slow_down`, reduces frequency on network timeouts?
8. **Proper error stopping:** `authorization_pending`/`slow_down` can continue; `access_denied`/`expired_token` are terminal, never retrying old codes?
9. **AS-authoritative deadline:** Both user/device codes share lifetime `expires_in`, local deadline is conservative and independent of device wall clock?
10. **Concurrency checked:** Approve/deny/expire/consume use CAS/transactions; never issue tokens post-terminal or double-issue grants via races?
11. **No infinite loops:** Never auto-generate codes continuously after expiration/denial; clear Retry button provided?
12. **Distinguish cancel from denial:** Local cancel stops UI/polling, never assuming a standard cancel API or that AS recorded denial?
13. **Social engineering defense:** Users know to enter only codes from devices they operate; AS warns on strange codes/unrecognized devices?
14. **No secrets logged:** Device code, access/refresh tokens, client secrets excluded from URLs/APM/tracing; limit sensitive-code QR exposure?
15. **Post-issuance tokens protected:** Bearer/JWT/opaque RS validates `iss`, `aud`, `exp`, `scope`, and object permissions; refresh token storage/reuse detection per profile?
16. **Revocation understood:** Denying a session that issued no token does not revoke older sessions; logout/incidents must invoke AS/RS per RFC 7009/policy?
17. **Resilient to AS and network faults:** Timeout/backoff/429 handling in place, never stretching deadlines or failing open on lost connections?
18. **Attack paths tested:** User-code brute force, stranger codes, remote phishing, expired-approval races, cross-client device codes, replay, multi-node AS, and token leaks?

**Remember:** In the OAuth 2.0 Device Authorization Grant, **`authorization_pending` means no decision yet**, **`slow_down` means lengthen polling spacing**, **`access_denied` means user/policy refused**, and **`expired_token` means the device authorization session expired**. **The last two errors are terminal**: the client must not continue using the old code to obtain tokens. The AS must ensure expiration, denial, approval, and token issuance have **trusted, race-free state**; the client must honor intervals, stop on time, and protect codes. Once issued, **access tokens still must be validated, stored, and revoked by the Resource Server under separate mechanisms** — the device flow does not replace token security.

### Standards and references

- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** `device_code`/`user_code`, `verification_uri`, `expires_in`, `interval`, `authorization_pending`, `slow_down`, `access_denied`, `expired_token`, and user-code/phishing security considerations.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** OAuth roles, token endpoint, client authentication, error handling, and authorization grants.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protection layers for tokens, refresh tokens, clients, and authorization in OAuth.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** transmitting bearer access tokens and theft consequences.
- **RFC 7662 — OAuth 2.0 Token Introspection:** RS checking status of opaque/reference access tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking already-issued tokens/grants, distinct from denying before issuance.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, and limits of self-contained JWTs.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access tokens and validation at RS.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** protecting sender-constrained access tokens when profile/client supports.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client authentication and certificate-bound tokens.
- **OpenID Connect Core 1.0:** distinguishing ID tokens and access tokens when AS/OP supports OIDC.
