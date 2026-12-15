# Device client without browser

**Device client without browser** is an OAuth 2.0 pattern for devices **lacking a suitable browser** or **difficult to type text on**, such as smart TVs, game consoles, printers, media players, smart displays, or certain terminal apps. The device still has network access and can make HTTPS calls, yet does not force users to type passwords on a tiny screen or remote control.

The standard solution is the **OAuth 2.0 Device Authorization Grant (RFC 8628)**. The device displays a **verification address** and a **short user-facing code**; the user opens a browser on **another phone or computer**, signs in to the Authorization Server (AS), reviews the request, and decides **Allow/Deny**. Meanwhile, the original device **polls the token endpoint** to learn whether the request was approved. Only when the AS confirms a valid grant does the device receive an access token.

This lesson belongs to the **Device authorization** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects to trust models, token lifecycles, JWT and opaque tokens, access/refresh tokens, OAuth 2.0/OIDC authentication and authorization, scope/audience/claims, storage, revocation, and preventing credential theft or replay.

> **Key point:** "Device client without browser" means **the device needing API access does not need to open a browser itself**. It does **not** mean the whole process needs no browser: **the user still needs another device** to authenticate and approve. Never turn the device flow into a way to get tokens without a user or a way to capture passwords directly on the TV.

## 1. When should you really use the Device Authorization Grant?

RFC 8628 fits when all of these conditions hold:

1. The device **has Internet connectivity** and can make **outbound HTTPS** calls to the AS endpoints.
2. The device has a way to **display or deliver one-way** `verification_uri` and `user_code` to the user — via screen, printer, audio, or equivalent.
3. The user has **another phone/computer with a user agent** (typically a browser) to open the verification page.
4. The AS **supports and permits** the client to use the device authorization grant.
5. The goal is authorizing on behalf of **a specific user**, rather than connecting two services with no user involved.

| Context | Is device flow suitable? | Why? |
|---|---|---|
| Smart TV displaying a code on screen | **Yes** | Avoids typing accounts/passwords with a remote |
| CLI running on a headless machine with HTTPS | **Possible** | Prints URI and code; user opens browser on another machine |
| Printer or display with very limited keypad | **Possible** | User approves via phone |
| Native mobile app with full system browser | **Usually not preferred** | Use Authorization Code + PKCE with external browser per RFC 8252 |
| Normal web SPA | **Not the default choice** | Browser is already present, suited to Authorization Code + PKCE |
| Cron job with no user at all | **Unsuitable** | Consider `client_credentials` or managed workload identity |
| Sensor without Internet and no channel to instruct user | **Does not meet prerequisites** | Needs different architecture, gateway, or provisioning |
| Remote admin login across many kiosks | **Needs careful evaluation** | Must verify exact physical device ownership; high remote phishing risk |

**A browserless device is not automatically a confidential client.** TVs/consoles with widely distributed firmware or binaries can rarely keep a client secret truly confidential. Per RFC 8628, these should normally be treated as **public clients** unless additional trustworthy credential protections exist.

## 2. Trust model with two devices and three services

Roles to keep distinct:

- **Device Client:** app running on TV/CLI/printer requesting access; it **does not control the login browser on the phone**.
- **Secondary Device / User Agent:** user's phone or PC, opening the AS's HTTPS verification page.
- **Authorization Server:** issues codes, maintains authorization state, authenticates user, collects consent, issues tokens when eligible.
- **Resource Server:** API consuming access tokens, validating issuer, audience, scope, and resource permissions.
- **User/Resource Owner:** human deciding whether to grant the device access under their privileges.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant TV as Browserless TV/CLI
    participant AS as Authorization Server
    participant PHONE as Phone Browser
    participant API as Resource Server

    U->>TV: Select Connect account
    TV->>AS: POST device_authorization (client_id, scope)
    AS-->>TV: device_code, user_code, verification_uri, expires_in, interval
    TV-->>U: Display URI + user_code (+ QR if supported)
    par Device polling
        TV->>AS: POST /token with device_code
        AS-->>TV: authorization_pending
        TV->>TV: Wait full interval before next request
    and User authentication on secondary device
        U->>PHONE: Open verification_uri
        PHONE->>AS: Enter user_code / authenticate account
        AS->>U: Confirm device and scope, Allow/Deny
        U->>AS: Approve
        AS->>AS: Bind grant to exact device_code/client
    end
    TV->>AS: Poll next after wait duration
    AS-->>TV: Access token (+ refresh/ID token if issued)
    TV->>API: Authorization: Bearer access_token
    API->>API: Verify token, audience, scope, object-level ACL
    API-->>TV: Permitted data
~~~

**There is no browser redirect back to the TV in the standard model.** The phone communicates with the AS; the TV communicates with the AS and API over separate connections. The TV learns the result via **polling**, not by the phone sending an access token to the TV.

### Separating trust boundaries

The phone may authenticate the user with MFA and confirm scopes; that **does not automatically make the TV's firmware/app trustworthy**. The TV could be stolen or running malware. Conversely, a TV holding a valid `device_code` does not prove the user consented; the AS must bind an **explicit approve/deny decision** to that exact transaction.

## 3. Two codes with different purposes: device_code and user_code

RFC 8628 returns **two distinct values**:

| Value | Who receives it? | Purpose | Shown to user? |
|---|---|---|---|
| **`device_code`** | Device Client | High-randomness credential used at **token endpoint when polling** | **No**, kept private on device |
| **`user_code`** | User on secondary device | Legible/typable code helping AS pair verification session with device | **Yes**, displayed clearly |
| **`verification_uri`** | User | AS HTTPS page where user enters code and approves/denies | **Yes** |
| **`verification_uri_complete`** (optional) | Other browser via QR/NFC | Full URI optimized for opening page/pre-filling code | Can put in QR/NFC, **does not replace displaying user_code** |
| **`expires_in`** | Device Client | Validity seconds **for `device_code` and `user_code`** | Can display countdown timer |
| **`interval`** (optional) | Device Client | Minimum/recommended spacing when polling | Used for scheduling, not token lifetime |

**Never swap code roles**: never send `user_code` to the token endpoint as `device_code`, and never put `device_code` on screen/QR/clipboard for the user to type. `user_code` is intentionally short with lower entropy; it requires rate limiting and short lifetimes at the AS. `device_code` needs high enough entropy that attackers cannot guess it during polling.

### Device flow does not use authorization codes

Do not confuse:

- **Authorization Code + PKCE:** browser redirects back to client with `code`; client sends `code_verifier`.
- **Device Authorization Grant:** AS returns `device_code` directly to device client; user verifies on another device; device polls token endpoint.
- **User code:** a confirmation code linking the device, **not a PKCE `code_verifier`** and not a token for calling APIs.

RFC 8628 **does not define PKCE as a required step in the device grant**. If an AS/provider offers a custom extension, use it strictly per documented contract rather than attaching `code_challenge` and assuming standard support.

## 4. Discovering and registering the right endpoints at the Authorization Server

The device client **does not** send the initiation request to the Authorization Code flow's `/authorize` endpoint. RFC 8628 defines an additional **device authorization endpoint**.

Illustrative AS metadata per RFC 8414:

~~~json
{
  "issuer": "https://auth.example.test",
  "authorization_endpoint": "https://auth.example.test/authorize",
  "device_authorization_endpoint": "https://auth.example.test/oauth2/device_authorization",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "jwks_uri": "https://auth.example.test/.well-known/jwks.json",
  "grant_types_supported": [
    "authorization_code",
    "urn:ietf:params:oauth:grant-type:device_code",
    "refresh_token"
  ]
}
~~~

This is **illustrative**; not every AS publishes all fields or supports all grants. URLs must come from **trusted issuer metadata/configuration**, checking HTTPS and matching the issuer, never from a QR code or attacker-supplied parameters.

### Client configuration

| Setting | What to understand |
|---|---|
| `client_id` | Registered AS client identifier; **not a secret** |
| `grant_type` | AS must permit `urn:ietf:params:oauth:grant-type:device_code` |
| `scope` | Requested permissions; AS determines actually granted scopes |
| `resource`/audience if AS supports | Requests target resource via extensions like RFC 8707; does not unilaterally set token audience |
| Client authentication method | Public clients typically use `none`; confidential clients use registered method |
| Access token profile | Bearer, DPoP, or other profile per AS/RS; never inferred merely from client being a TV |
| Refresh token policy | May or may not be issued; public clients need proper replay protection and revocation |

A client secret hardcoded in firmware/binary can be extracted. **Never rely on a secret shipped across every device as proof the hardware is trustworthy.** If device attestation/certificates are required, design a dedicated mechanism rather than assuming RFC 8628 authenticates physical hardware.

## 5. Step 1 — Device sends the device authorization request

Suppose `orders-tv` needs to read the user's authorized order list. When the user clicks **"Connect account"**, the device sends a **POST over HTTPS**:

~~~http
POST /oauth2/device_authorization HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

client_id=orders-tv&scope=orders%3Aread
~~~

Here:

- `client_id` is **required if the client does not authenticate itself** to the AS (public client model).
- `scope` is optional per RFC 8628; the AS applies registration, consent, and least privilege.
- Confidential clients, if issued credentials, **must authenticate** at the device authorization endpoint under the same rules as the token endpoint.
- The request uses `application/x-www-form-urlencoded` in the body; do not turn it into a GET query or JSON when the AS supports only the standard form.
- The AS must identify the client, validate grant and scope/policy, and **rate-limit device session creation** to stop floods.
- The client **should initiate only upon active user request**, never automatically on TV boot or auto-looping fresh flows every time a code expires.

**The device still cannot call APIs after this step.** A successful request only creates a **pending authorization transaction**, not an access token.

## 6. Step 2 — AS returns codes and verification details

Successful response is HTTP 200 with JSON:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
~~~

~~~json
{
  "device_code": "device-code-secret-demo-not-real",
  "user_code": "QKJM-PNRT",
  "verification_uri": "https://auth.example.test/device",
  "verification_uri_complete": "https://auth.example.test/device?user_code=QKJM-PNRT",
  "expires_in": 600,
  "interval": 5
}
~~~

**All codes in the example are fake**, unusable as real credentials. `expires_in=600` means **both codes live 600 seconds from AS issuance**, not the lifetime of the access token issued later. `interval=5` tells the device to obey the server's polling cadence.

### Which fields are required?

- **REQUIRED:** `device_code`, `user_code`, `verification_uri`, `expires_in`.
- **OPTIONAL:** `verification_uri_complete`, `interval`.
- When `interval` is absent, the client **MUST use the default of 5 seconds** per RFC 8628.

**Never default to `interval=0`** to poll immediately in a tight loop. If the server returns an abnormal interval value, the client must validate or stop per policy rather than driving abusive traffic to the token endpoint.

### Never log raw responses

`device_code` is a live secret in a pending transaction. Never dump the full JSON into console logs, error reports, telemetry, or CDN/proxy logs. Use a **pseudonymous device authorization session reference**, verified client ID, timestamps, and state — never store the secret as an event ID.

## 7. Step 3 — Device displays clear instructions

The TV should clearly present **the service/issuer** and the two pieces of information the user needs:

~~~text
Connect Orders Account on TV

1. Use YOUR phone or computer.
2. Open a browser and visit:
       https://auth.example.test/device
3. Enter code:
       QKJM-PNRT
4. Check the device and requested permissions on the official page.
5. Only approve if you are connecting this TV yourself.

Code expires in about 10 minutes.
[Cancel]   [Retry (only when old code expires)]
~~~

Notes:

- **Display `verification_uri` and `user_code`.** QR is only an optimization, never removing manual entry.
- Never display `device_code`, access tokens, refresh tokens, client secrets, or user credentials.
- Group the code with hyphens, use fonts distinguishing `O/0` and `I/1`, and support audio readout if needed.
- Clarify the user is **authorizing a device**, not entering an OTP/MFA code to complete login on their phone.
- When the user cancels, the TV stops polling and discards the pending transaction; the AS should also expire/revoke state per policy.
- Never auto-regenerate fresh codes continuously without user request — beyond UX issues, that loads the AS.

### What about devices with no screen at all?

RFC 8628 permits **other one-way transfer methods**, such as speaking the URI/code via audio or properly designed proximity communication. Yet **physical presence** must be protected: if any remote party can obtain the code and act on it, session hijacking/phishing risks rise.

If a device has **no screen, speaker, printout, or reliable code-delivery channel**, or cannot make outbound HTTPS calls, it cannot use this flow under its base prerequisites; another provisioning/gateway mechanism is required.

## 8. `verification_uri_complete`, QR codes, and wrong-device risks

The AS may return `verification_uri_complete` pre-populated with `user_code` so the TV can render a QR code or NFC tag:

~~~text
https://auth.example.test/device?user_code=QKJM-PNRT
~~~

The user scans the QR on the TV and opens the verification page in **their phone's browser**. When doing so:

1. The TV **must still display `user_code`** in text per RFC 8628.
2. The AS **should re-display `user_code` and ask the user to verify it matches the TV**.
3. The AS still requires **authentication, consent review, and Allow/Deny choice**, never auto-approving solely because the QR carried `user_code`.
4. The UI should show verifiable client/device/scope info. Never assume a self-declared "Living Room TV" string from a public client proves hardware identity.
5. QR stickers can be pasted over/replaced with malicious ones. Users must check the **official AS HTTPS domain** in their browser before entering a password.

**`verification_uri_complete` must never contain `device_code` or access/refresh tokens.** A URL containing `user_code` remains time-limited sensitive data; avoid logging full URLs, analytics, and outbound `Referer` leaks, while protecting user codes against brute force.

## 9. Step 4 — User verifies on another browser

On a phone/PC, the user:

1. Opens the **AS's official `verification_uri`** (or scans the QR if supported).
2. Enters **`user_code`** shown on the TV or confirms the pre-filled code.
3. **Signs in and completes MFA** if required by the AS. The TV never receives the password, OTP, or browser session cookie.
4. Reviews which **client/device** and **scopes** the AS says are being requested.
5. Confirms the code on the phone **matches the code on the device they actually own**.
6. Chooses **Approve/Allow** or **Deny**.

The AS should guarantee the user code:

- Is unexpired, not already used/mispaired, and not cancelled.
- Belongs to a pending device session issued by this AS for an allowed client.
- Is verified only under **rate limiting and wrong-attempt caps**; short codes cannot survive unlimited brute force.
- Is never used to auto-issue tokens before the user confirms the device and permissions.
- Is handled over HTTPS with anti-phishing UI, without leaking detailed user/code state to unauthorized callers.

**Signing in to the AS does not equal approving the TV.** A user can log in on their phone and click Deny. The device must wait at the interval until receiving a terminal error or expiry, never treating browser page loads as consent.

## 10. Step 5 — Device polls the token endpoint

After showing the code, the TV sends POSTs to the configured **token endpoint**, using the dedicated grant type:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=device-code-secret-demo-not-real&client_id=orders-tv
~~~

This is a URL-encoded body for a **public client**. For confidential clients, apply registered client authentication when required by the AS. `client_id` is merely an **identifier**, not a secret.

**Mandatory AS checks:**

- `device_code` exists, is unexpired, and **binds to the exact submitting client** and grant/device session.
- Not yet consumed; never re-issue a fresh token response if a second poll presents an already-completed code.
- User **explicitly approved the exact request** (otherwise return `authorization_pending`).
- Scopes and audience/token purpose fall strictly within AS-permitted bounds.
- Client stays within rate limit/polling policy; error responses never leak another session's metadata.
- Tokens are issued only upon valid authorization, never immediately after `user_code` entry alone.

If the TV mistakenly sends `user_code` in `device_code`, the AS must reject. If the TV omits `client_id` in the public client model, the request violates RFC 8628. If the client sends `device_code` to the **Resource Server**, the API must reject because it is not an access token.

## 11. Polling responses and stop conditions

Before the user approves:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
~~~

~~~json
{
  "error": "authorization_pending"
}
~~~

Key RFC 8628 errors:

| `error` | Meaning | Device client behavior |
|---|---|---|
| **`authorization_pending`** | User has not finished approving/denying | **Continue polling**, waiting at least `interval` before next attempt |
| **`slow_down`** | Still pending, client polling too fast or AS shedding load | **Increase interval by at least 5 seconds** for subsequent polls |
| **`access_denied`** | User denied authorization | **Stop polling**, report denial, request no tokens |
| **`expired_token`** | `device_code` expired and session ended | **Stop polling**, start new flow only upon proper user interaction |
| `invalid_client` | Client authentication/configuration failed | Stop, fix config error; never drop auth silently |
| `invalid_grant` or other OAuth error | Invalid/revoked grant/`device_code` per AS | **Stop polling**, never patch with another code |
| Network/connection timeout | Unclear what AS returned | **Reduce polling frequency**, apply backoff and deadline; never spam |

**Crucial standard rule:** RFC 8628 requires the client to **stop polling upon receiving any error code other than `authorization_pending` and `slow_down`**. Never write a loop saying "any HTTP 400 sleeps and retries".

### Success

Once the user approves, the AS can return an OAuth token response:

~~~json
{
  "access_token": "<ACCESS_TOKEN_ISSUED_BY_AS>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "<REFRESH_TOKEN_IF_GRANTED>"
}
~~~

`expires_in` in this token response is the **access token lifetime**, not the `expires_in` from the device authorization response. **A refresh token is not always issued.** If OIDC was requested with `openid` and the provider supports the profile, the response may include an **`id_token`** per OIDC; the client must validate the ID token properly and never use it as an API-calling token.

## 12. Polling interval: 5-second default and `slow_down` +5 seconds

RFC 8628 rules to implement faithfully:

1. If the device authorization response includes a valid `interval`, use **that many seconds** as the minimum polling cadence.
2. If **`interval` is absent**, the client **MUST use 5 seconds**.
3. Before **each subsequent polling request**, wait the full minimum interval; never retry immediately.
4. Upon receiving `slow_down`, the client **MUST increase the interval by 5 seconds** for **the next poll and all following polls**. If `slow_down` repeats, keep adding.
5. On a **connection timeout**, the client **MUST reduce its polling frequency**; **exponential backoff** (e.g., doubling the interval per timeout) is recommended.
6. Stop when `expires_in` elapses, the user clicks Cancel, a terminal error arrives, or a valid token response succeeds.

Example with initial 5-second interval:

| Illustrative time | Event | Interval applied for next attempt |
|---|---|---|
| `t=0` | Receive `device_code` and display code | **5 seconds** |
| `t≈5s` | Poll #1 → `authorization_pending` | 5 seconds |
| `t≈10s` | Poll #2 → `slow_down` | **10 seconds** |
| `t≈20s` | Poll #3 → `authorization_pending` | **10 seconds**, never reverts to 5 |
| `t≈30s` | Poll #4 → connection timeout | Reduce frequency, e.g., **20 seconds** |
| `t≈50s` | Poll #5 → success or pending | While unexpired, handle per response |

Timestamps above **ignore network latency** for clarity; implementations must ensure actual spacing **is never less than the required interval**. There is no "poll every 1 second for responsiveness" exception in the standard. Across many polling devices, violating this pace causes **heavy load/DoS at the token endpoint**.

### Deadlines should use monotonic time

- `expires_in` comes from the AS; compute **local deadline on response arrival**. Where supported by the runtime, use a monotonic clock (e.g., `System.nanoTime`) so mid-flight wall-clock adjustments do not skew timers.
- Never treat user approval as a reason to keep polling **past `device_code` expiry**.
- Never reset the deadline on `authorization_pending`, `slow_down`, or timeouts.
- After cancellation/expiry, release timers, pending network calls, and in-memory secrets where possible.
- Initial polling should wait `interval` as diagrammed; even if an implementation uses another spec-compliant first-poll strategy, it **must not burst requests**.

## 13. State machine and concurrency across device/AS

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED: User selects Connect
    REQUESTED --> PENDING: Receive device_code/user_code
    PENDING --> PENDING: authorization_pending + wait interval
    PENDING --> SLOWER: slow_down
    SLOWER --> PENDING: Increase interval by 5 seconds
    PENDING --> APPROVED: User approves in other browser
    PENDING --> DENIED: User denies
    PENDING --> EXPIRED: Reached expires_at
    PENDING --> CANCELLED: User cancels on TV
    APPROVED --> CONSUMED: Device poll succeeds, AS issues token
    DENIED --> [*]: access_denied
    EXPIRED --> [*]: expired_token
    CANCELLED --> [*]: Stop polling and clean up
    CONSUMED --> [*]: Store token per policy
~~~

This is a **study model**, not an RFC-mandated enum. When the user approves, AS state transitions from pending to approved, yet the TV learns this only via **the next valid poll**.

### Each connection attempt is a separate transaction

- Clicking Connect a second time on the TV must start a **new device session**, never reusing an old `device_code` with a new `user_code`.
- If the app supports multiple accounts/tenants, isolate context/issuer/client/scope per session.
- A device must not spawn hundreds of pending sessions via auto-retry; cap concurrent flows.
- The AS must **bind `user_code` to the exact `device_code` and client**, preventing cross-pairing.
- Once tokens are issued, the AS must **atomically consume the device grant** so two concurrent polls never double-issue tokens.
- A network drop after the AS committed tokens can leave the TV without the response; never turn `device_code` into an endlessly reusable credential to "fetch the just-issued token".

## 14. Short codes, brute force, and session spying

`user_code` is typed by humans, so it is typically **shorter and easier to read than `device_code`**. That creates a brute-force surface unless the AS limits attempts.

### AS mitigations

- Generate `user_code` with sufficient entropy **combined with finite TTL, rate limiting, and other controls**.
- Rate-limit by IP/account/session/device code and global attempts; address distributed abuse.
- Never return details letting attackers enumerate users/devices on wrong code entry.
- Use user-friendly formatting avoiding look-alike characters, with typo checking if appropriate.
- Link codes only to permitted clients, PENDING state, and exact deadlines.
- Once a user approves/denies, never let the old `user_code` re-attach to another session.

### Session spying: shoulder-surfing codes on a TV

In a waiting room or hotel lobby, a bystander sees `user_code`. If they enter the code and approve with their own account **faster than the device owner**, they can link the TV to an unintended account. The AS must guard via **clear device/permission confirmation**, and the device UI must consider public environments when displaying codes.

**`user_code` is not an OTP/MFA** for viewers to hand to any website. It solely pairs a **pending device authorization session**. An 8-character code is safe only when the AS enforces adequate entropy, TTL, and rate limiting — **never because the character count alone guarantees security**.

## 15. Remote phishing: tricking a user into approving someone else's device

This is the most distinctive risk of the device flow.

### Attack scenario

1. Attacker starts a Device Authorization Grant on a **device or app they control**, receiving `user_code=A123-B456`.
2. Attacker messages the victim: "To verify your account, open the official login page and enter code A123-B456."
3. The victim opens **the real official AS page**, signs in, and clicks Approve — **granting access to the attacker's device**.
4. The attacker continues polling with their `device_code` and receives access tokens issued under the victim's grant.

Subtle catch: **the verification page can be 100% the official website**. HTTPS/domain checks are necessary yet **insufficient**, because the attacker abuses the legitimate authorization flow itself.

### Defenses

**Authorization Server:**

- Explicitly say "You are authorizing another device", never framing it like a routine OTP/MFA check.
- Show registered client name, verifiable device details, scopes/resources, and authorizing account.
- Require the user to confirm **the code on the page matches the code on a device they own**; with QR/`verification_uri_complete`, this step is especially vital.
- Provide a clear Deny button; never auto-approve on login/code entry alone.
- Alert on anomalous patterns, cap code attempts, and monitor sensitive grants.

**Device Client/UI:**

- Display official domain, code, lifetime, and message "Enter this code only if you are connecting a device yourself".
- Never ask users to send codes over phone/chat/email to support agents.
- Never obscure scopes or redirect to fake login pages.

**User:** Never enter a code sent by a stranger to "verify your account". Only enter codes displayed on **your own device that you are actively setting up**.

## 16. Public clients, client authentication, and compromised devices

TVs, printers, and CLIs distributed to users are usually **public clients**, even though they have a `client_id`. Anyone possessing the device can unpack binaries, read firmware, or hook network/API calls; never assume a hardcoded client secret remains secret.

| Client type | Required practices |
|---|---|
| **Public device client** | Send `client_id` in device authorization and token requests; use TLS, protect `device_code`, never embed shared secrets in firmware |
| **True confidential client** | Authenticate client at **both device authorization endpoint and token endpoint** per registered method |
| **Device with hardware-backed keys/attestation** | Can layer device proof if supported by AS; never assume it comes built into RFC 8628 |
| **Device with malware/root** | Codes and tokens can be stolen during use; secure storage only partially mitigates risk |
| **Shared/public TV** | Avoid storing endless refresh tokens; support logout, unlinking, and user/guest context separation |

**Never enter the user's password on the TV** as a substitute for a second browser. The device grant exists to **keep user authentication off input-constrained devices**.

### What does Client ID protect?

`client_id` lets the AS identify registration/grant policies and bind `device_code`. It **does not prove** firmware or hardware is authentic. Threat models demanding anti-cloning need separate attestation/binding policies and mechanisms.

## 17. Java 17: RFC 8628-compliant polling management

The Java 17 example below models a **polling state machine** independent of any specific OAuth library. `TokenEndpoint` is an interface: real implementations must send **form-urlencoded HTTPS POST** to the exact AS token endpoint, **never log raw `device_code`/tokens**, parse JSON safely, and return classified statuses.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class DeviceGrantPolling {
    private DeviceGrantPolling() {}

    public enum Status {
        AUTHORIZATION_PENDING,
        SLOW_DOWN,
        ACCESS_DENIED,
        EXPIRED_TOKEN,
        SUCCESS,
        NETWORK_TIMEOUT,
        OTHER_ERROR
    }

    public enum Outcome {
        APPROVED,
        DENIED,
        EXPIRED,
        FAILED,
        CANCELLED
    }

    public record Session(
            String deviceCode,
            int expiresInSeconds,
            Integer intervalSeconds
    ) {
        public Session {
            Objects.requireNonNull(deviceCode);
            if (deviceCode.isBlank() || expiresInSeconds <= 0) {
                throw new IllegalArgumentException("Bad device response");
            }
            if (intervalSeconds != null && intervalSeconds <= 0) {
                throw new IllegalArgumentException("Bad polling interval");
            }
        }
    }

    public interface TokenEndpoint {
        // Exchange device_code only at the exact AS over HTTPS.
        // On success, handle tokens separately; never log/print them.
        Status attempt(String deviceCode);
    }

    public interface Waiter {
        void sleep(Duration duration) throws InterruptedException;
    }

    public interface Cancellation {
        boolean cancelled();
    }

    public static Outcome run(
            Session session,
            TokenEndpoint tokenEndpoint,
            Waiter waiter,
            Cancellation cancellation,
            Clock clock
    ) throws InterruptedException {
        int interval = session.intervalSeconds() == null
                ? 5 : session.intervalSeconds();
        Instant deadline = clock.instant().plusSeconds(
                session.expiresInSeconds()
        );

        while (clock.instant().isBefore(deadline)) {
            if (cancellation.cancelled()) {
                return Outcome.CANCELLED;
            }

            Duration remaining =
                    Duration.between(clock.instant(), deadline);
            if (remaining.compareTo(Duration.ofSeconds(interval)) < 0) {
                return Outcome.EXPIRED;
            }

            // Wait before the first poll and between polls.
            waiter.sleep(Duration.ofSeconds(interval));

            if (cancellation.cancelled()) {
                return Outcome.CANCELLED;
            }
            if (!clock.instant().isBefore(deadline)) {
                return Outcome.EXPIRED;
            }

            Status status = tokenEndpoint.attempt(
                    session.deviceCode()
            );

            switch (status) {
                case SUCCESS:
                    return Outcome.APPROVED;
                case AUTHORIZATION_PENDING:
                    break; // continue, keep interval unchanged
                case SLOW_DOWN:
                    if (interval > Integer.MAX_VALUE - 5) {
                        return Outcome.FAILED; // Avoid overflow.
                    }
                    interval += 5;
                    break;
                case NETWORK_TIMEOUT:
                    // Timeout => reduce polling frequency. 2x is illustrative.
                    if (interval > Integer.MAX_VALUE / 2) {
                        return Outcome.FAILED; // Avoid overflow.
                    }
                    interval *= 2;
                    break;
                case ACCESS_DENIED:
                    return Outcome.DENIED;
                case EXPIRED_TOKEN:
                    return Outcome.EXPIRED;
                default:
                    return Outcome.FAILED;
            }
        }

        return Outcome.EXPIRED;
    }
}
~~~

**This is illustrative code, not a production OAuth client:**

1. `Clock` here simplifies testing. Production should use a **monotonic deadline** and **non-blocking scheduling** off the UI thread; `Waiter` is just an abstraction for waiting.
2. `NETWORK_TIMEOUT` is an assumed result detected by the HTTPS adapter. **Connection timeouts must reduce polling frequency**; doubling in the example is an illustrative choice.
3. The function only returns `APPROVED`, **not holding access/refresh tokens**. Real `TokenEndpoint` implementations must forward token responses to secure storage once issued by the AS.
4. Poll only at the **trusted issuer's token endpoint** with the exact grant type. Never expose `deviceCode` in URLs, logs, error messages, or HTTP GETs.
5. On `slow_down`, add **5 seconds to the current value** and never decrease it before subsequent polls.
6. When the user cancels or it expires, the app must also cancel pending requests/timers and clear pending sessions and UI; `Cancellation` does not automatically abort a blocked socket.
7. Never retry endlessly when the AS returns errors other than pending/slow_down. Every poll must obey rate limits and deadlines.
8. If using multiple client flows, never share `deviceCode` across multiple timers; each session has one owning poller.

### Pseudocode for setting up real requests

~~~text
startDeviceFlow(client):
    assert trusted HTTPS issuer/metadata
    response = POST device_authorization(
        client_id, requested_scopes,
        authenticated_client_if_required
    )
    validate device_code, user_code, verification_uri, expires_in
    minInterval = response.interval ?? 5

    display verification_uri + user_code
    if verification_uri_complete available:
        optionally render QR AND display user_code

    state = PENDING
    while state == PENDING and before_monotonic_deadline:
        wait_at_least(minInterval)
        response = POST token_endpoint(
            grant_type = DEVICE_CODE_GRANT_URN,
            device_code = secret_device_code,
            client_id_or_registered_client_auth
        )

        if response is success:
            store_received_tokens_safely()
            stop
        if error == authorization_pending:
            continue
        if error == slow_down:
            minInterval += 5 seconds
            continue
        if connection_timeout:
            minInterval = increase_backoff(minInterval)
            continue

        stop_on_other_error()

    discard_device_code_and_ui_when_terminated()
~~~

Do not deploy the snippet above as a complete secure login flow: you must also verify metadata/issuer, TLS, timeouts, AS consent, API authorization, and the refresh token lifecycle.

## 18. How must the Authorization Server store and consume transactions?

A device grant is not merely a short code typed by a user. The AS must map **both codes to the same authorization transaction** with consistent state:

~~~json
{
  "device_session_ref": "dev-session-pseudo-041",
  "client_id": "orders-tv",
  "device_code_ref": "hmac-or-hash-reference",
  "user_code_ref": "rate-limited-lookup-reference",
  "status": "PENDING",
  "scope_requested": "orders:read",
  "scope_granted": null,
  "subject": null,
  "expires_at": "2026-11-23T10:10:00Z",
  "poll_interval_seconds": 5,
  "redeemed_at": null
}
~~~

**This is a logical schema, not an RFC wire format.** Never store raw `device_code` in logs or broadly readable primary keys; use references/digests/HMACs per threat model and restrict read permissions. Although `user_code` is short and may require lookup, the lookup store must enforce rate limiting/TTL and auditing.

### Minimum state transitions

| State | Triggered by | Token endpoint polling |
|---|---|---|
| **PENDING** | AS creates session | Returns `authorization_pending` |
| **APPROVED** | User authenticates and approves | Can issue tokens when code/client/binding valid |
| **DENIED** | User denies | Returns `access_denied` |
| **EXPIRED** | Code deadline reached | Returns `expired_token` |
| **CONSUMED** | AS issues tokens and consumes grant | Never issues tokens a second time |
| **CANCELLED/REVOKED** | Cancelled/revoked per policy | Rejects with appropriate error |

Across multiple AS instances/regions, **user approval** and **token polling** can hit different nodes; state must stay synchronized enough to prevent double issuance or grant confusion. Consumption/issuance needs an **atomic transaction** or equivalent mechanism. Never rely on a single node's RAM or Redis key TTL expiration alone in place of validation at the token endpoint.

### Illustrative SQL for atomic claim after approval

~~~sql
-- PostgreSQL pseudocode: parameters, token creation/transaction,
-- and binding checks are implemented separately by the application/AS.

UPDATE device_authorizations
SET status = 'CONSUMED',
    redeemed_at = CURRENT_TIMESTAMP
WHERE device_code_ref = :trusted_device_code_ref
  AND client_id = :authenticated_or_identified_client
  AND status = 'APPROVED'
  AND expires_at > CURRENT_TIMESTAMP
RETURNING device_session_ref, grant_ref;

-- Only when exactly 1 row wins may the transaction issue tokens.
-- Token issuance metadata and consumption must commit consistently.
-- No row returned => No tokens may be issued.
~~~

Never accept `device_code_ref` asserted by the client; the AS must derive it from the `device_code` sent to the endpoint. This SQL snippet is not a complete server implementation and does not address revocation/cancellation or token signing.

## 19. Issued tokens: JWT/opaque, audience, scope, and refresh tokens

The device flow only determines **how the user authorizes**. Access tokens afterward still follow standard OAuth security principles:

- **JWT access token:** Resource Server must verify signature, allowed algorithms, issuer, audience, time claims, token purpose, and scope — never merely Base64url-decode claims.
- **Opaque access token:** Resource Server introspects/looks up status from a trusted AS (RFC 7662) and checks `active`/audience/scope/permissions.
- **`token_type=Bearer`** describes token usage, **not that the token is a JWT**. Sender-constrained tokens like DPoP/mTLS add private-key proof binding if the profile and device support it.
- **ID token (OIDC)** serves client authentication verification, never replacing an access token at an API.
- **Refresh token:** used only at the AS token endpoint per grant; never use `user_code` or `device_code` to refresh. The AS may omit refresh tokens and require reauthorization after the current session.
- **Scope/audience:** requesting `orders:read` does not let the user read every order; the Resource Server still enforces tenant/object authorization.

Proper API call:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

The TV never sends `device_code`, `user_code`, ID token, or refresh token in this header. If the user denies on their phone, the TV **receives no new access token**.

### Public device clients and refresh-token replay

Per OAuth Security BCP (RFC 9700), refresh tokens for public clients need replay detection/restriction such as **rotation or appropriate sender constraints**. The TV must protect RTs in OS secure storage/hardware-backed keys where available, delete them on logout/unlinking, and handle refresh reuse.

## 20. Logout, revocation, and shared devices

Once the TV receives tokens, the pending `device_code` should be consumed; the user closing the browser on their phone **does not automatically log out the TV**.

### Post-authorization operational lifecycle

| Action | Required handling |
|---|---|
| User selects **Cancel** while TV is waiting | Stop polling, remove `device_code`/code from UI, expire/revoke AS session per policy |
| User selects **Deny** on phone | AS records denied, TV receives `access_denied` and stops |
| User **Approves** | TV receives tokens on valid poll; store tokens per security policy |
| Access token expires | Refresh via AS if valid RT exists, or request new grant via device flow |
| User logs out of TV | Delete local AT/RT/session, ask AS to revoke refresh/grant per capability and policy |
| TV is lost/sold/transferred | User/admin has a mechanism to **remove/revoke linked device** from a trusted account portal |
| Suspected RT exposure | Revoke RT family/grant, assess issued ATs; do not merely clear the `user_code` screen |
| Suspected exposure of issued access JWT | API needs revocation state/denylist/introspection or short TTL; logout does not automatically block offline JWTs |

**Device code is not a refresh token.** Never reuse it after success or expiration to obtain new access tokens. Access token and refresh token issuance/revocation happen in the lifecycle **after** authorization.

### Shared devices carry distinct risks

For TVs in hotels, meeting rooms, or public areas, the app must clarify **the current user**, guest mode, auto-logout, token wipe on reset, removing linked accounts, and remote revocation. **Having secure storage does not mean a public device should retain accounts indefinitely.**

## 21. Case study: TV without a browser yet with API access

Suppose a user uses TV `orders-tv` in the living room. AS `https://auth.example.test`, Orders API `https://orders-api.example.test`, requested scope `orders:read`. AS issues device/user codes with a **10-minute** lifetime and **5-second** polling interval — numbers **strictly as example config**, not mandatory defaults.

| UTC Time | TV | Phone/AS | Outcome |
|---|---|---|---|
| **10:00:00** | User clicks Connect; TV POSTs `/device_authorization` | AS creates device session D1 | D1 is PENDING |
| **10:00:01** | TV shows `https://auth.example.test/device` and `QKJM-PNRT` | — | No access token yet |
| **10:00:06** | Poll #1 with D1 | AS returns `authorization_pending` | TV continues, waits ≥5s |
| **10:00:12** | Poll #2 with D1 | AS returns `slow_down` | TV raises interval from 5 to **10s** |
| **10:00:16** | TV waits | User enters `user_code` on phone, signs in with MFA | AS does not auto-approve yet |
| **10:00:19** | TV waits | User verifies code/device/scope and clicks Approve | AS transitions D1 to APPROVED |
| **10:00:22** | Next poll on schedule | AS validates D1/client and issues tokens | D1 CONSUMED |
| **10:00:23** | TV saves tokens and calls Orders API | API checks audience/scope/ACL | Authorized data |

### Three variants requiring different handling

**A. User clicks Deny:** AS returns `access_denied`; TV stops polling, reports connection cancelled, requests no tokens.

**B. User does not finish within 10 minutes:** `device_code`/`user_code` expire; TV stops polling. Never auto-generate new codes every second; start a new flow only on user request.

**C. Attacker sends `user_code` of an attacker-owned TV:** Victim may see **the real AS page**, yet approving grants access to the attacker's device. Checking **which device and code are actually yours** is mandatory in the threat model, never bypassed because HTTPS is green.

## 22. Test matrix for browserless device clients

| Test | Action | Expected result |
|---|---|---|
| **T1 — User initiation** | App opens on TV before user clicks Connect | No device authorization sessions or polling started automatically |
| **T2 — Public client** | Device auth POST with `client_id`, no secret | AS identifies exact client and policy |
| **T3 — Confidential client** | Client registered with auth omits credentials | AS rejects missing client authentication |
| **T4 — Required response** | AS returns JSON missing `device_code`/`user_code`/URI/expiry | Client rejects invalid response |
| **T5 — Interval omitted** | AS omits `interval` | Client defaults to **5 seconds** |
| **T6 — Pending** | User hasn't approved; poll token endpoint | `authorization_pending`, keeps waiting at proper interval |
| **T7 — Slow down** | AS returns `slow_down` once | Increases interval by **at least 5s** for future polls |
| **T8 — Repeated slow down** | AS returns `slow_down` twice | Increases by **at least 10s total**, no reset |
| **T9 — Timeout** | Token endpoint connection timeout | Reduces frequency, exponential backoff and deadline |
| **T10 — Denied** | User clicks Deny on other browser | AS returns `access_denied`, client stops polling |
| **T11 — Expired** | `expires_in` elapses without approval | Issues no tokens; client stops |
| **T12 — Cancel** | User selects Cancel on TV | Stops timers/polling, cleans up codes |
| **T13 — Wrong code type** | Sends `user_code` at token endpoint | Rejected; never treats user code as device code |
| **T14 — Wrong client** | Client B polls Client A's `device_code` | AS rejects, leaks no grant state for A |
| **T15 — Double poll** | Two concurrent requests after approval | AS consumes once, no double issuance |
| **T16 — QR code** | Scans `verification_uri_complete` | AS still displays code and requires cross-check before approve |
| **T17 — Remote phishing** | User enters code of a device they do not own | UI shows warning/device info, clear Deny option |
| **T18 — User-code guessing** | Many wrong guesses across sources | Rate limit/anti-abuse, leaks no sessions |
| **T19 — Session spying** | Code displayed on public TV | Limits code exposure and verifies device ownership |
| **T20 — Log privacy** | Canary `device_code`/RT in staging | Never leaked in URLs, logs, analytics, crash/HAR |
| **T21 — JWT validation** | TV calls API with AT having wrong `aud`/scope | Resource Server rejects |
| **T22 — Wrong purpose** | Uses `device_code`/ID token/RT to call API | Resource Server rejects |
| **T23 — RT rotation** | Refresh succeeds then old RT reused | AS detects and handles per policy |
| **T24 — Offline/clock change** | TV shifts wall clock, intermittent Internet | Never polls past deadline or under interval, uses stable deadline |
| **T25 — Lost device** | Revoke linked TV from account portal | AS blocks refresh, API honors revocation policy |
| **T26 — Multi-user TV** | User A logs out, User B connects | Never uses User A's tokens/cached data in User B's session |

Test using **fake staging/canary credentials**, never printing production tokens/`device_code`s to logs or reports. For polling concurrency, test across multiple TVs and multiple AS nodes to expose rate limits, clock drift, and double issuance.

## 23. Common misconceptions

**"No browser means no user login is needed."** Wrong. The user logs in/approves **in another device's browser**.

**"`user_code` is an OTP/MFA to enter into any support message."** Wrong. It pairs a pending authorization with the connecting device; entering an attacker's code can grant access to the attacker.

**"`device_code` and `user_code` are two names for the same value."** Wrong. One polls at the token endpoint; the other is verified by the user.

**"Sending Client ID proves the device is authenticated."** Wrong. For public clients, Client ID is an identifier, not a secret, and does not prove hardware possession.

**"Using a PKCE verifier instead of `device_code` is more secure."** Wrong per standard flow. PKCE is an extension for authorization code exchange; RFC 8628 defines a dedicated grant/token request.

**"Once QR supplies the code, the AS can auto-approve."** Wrong. QR only saves typing the code; it never replaces confirming user/device/scope.

**"Faster polling is more convenient."** Wrong. You must honor `interval`, `slow_down`, and timeout backoff.

**"AS returning `authorization_pending` is an error so abort the flow."** Wrong. It is an incomplete state allowing continued polling per rules. By contrast, on **`access_denied`/`expired_token`/other errors**, stop.

**"Once the TV gets tokens, the user code becomes a refresh token."** Wrong. The device grant/code is consumed; refreshing (if RT exists) is a separate flow.

**"The token on the TV is a JWT so the API only needs to decode the payload."** Wrong. The API must validate JWT signature/issuer/audience/time/scope or introspect opaque tokens and verify resource permissions.

## 24. Implementation checklist and references

### Checklist

1. **Use Device Authorization Grant (RFC 8628)** for the right purpose: client lacks a suitable browser or has constrained input, has HTTPS, and has a channel to instruct the user.
2. **Ensure a browser exists on a second device**; without a user/secondary device, choose another architecture.
3. **Register client with device grant and exact issuer**; pull device authorization/token endpoints from trusted metadata/configuration.
4. **Never hardcode a client secret in public client firmware** and claim the TV is authenticated.
5. **Initiate on user request**, form-urlencoded POST over TLS to the device authorization endpoint.
6. **Separate and protect the two codes:** `device_code` stays at device/token endpoint, `user_code` shown to user, both have deadlines.
7. **Display `verification_uri`/`user_code`**, optionally QR `verification_uri_complete`, while still displaying the code for user cross-check.
8. **AS enforces user authentication + confirmation + consent**, clearly naming device and scope; never approve just because user scanned QR.
9. **Prevent remote phishing:** reject codes sent in strange messages; verify the user holds that exact device.
10. **Prevent brute force/spying:** user-code entropy + rate limit + TTL, protect screen/delivery channel per environment.
11. **Poll with exact grant type** `urn:ietf:params:oauth:grant-type:device_code`, never sending codes to APIs.
12. **Honor interval:** default 5s when omitted, `slow_down` adds 5s to all later polls, timeout reduces frequency.
13. **Stop on time:** successful approval, Deny, expired, Cancel, or errors outside pending/slow_down; never auto-loop new codes.
14. **AS binds `device_code` to client/grant** and consumes atomically; multiple nodes/regions must never double-issue.
15. **Use a monotonic deadline** or equivalent mechanism to cap polling within `expires_in`.
16. **Never log raw codes/tokens/headers**, use pseudonymous references for audits, and never put `device_code` in QR/URLs.
17. **After obtaining tokens:** store AT/RT safely per device, API verifies audience/issuer/scope/permissions, never substitute ID token or `device_code` for access token.
18. **Refresh, logout, and device removal:** rotation/revocation per policy, provide unlinking if the TV is lost/sold/reassigned.
19. **Negative tests**: polling backoff, brute force, phishing, callback/AS confusion, wrong client, double polling, expiry, and token misuse.
20. **Re-evaluate design** if the device has a full browser: Authorization Code + PKCE usually fits regular native apps better.

### References

- [RFC 8628 — OAuth 2.0 Device Authorization Grant](https://www.rfc-editor.org/rfc/rfc8628): complete flow, two codes, polling, error handling, security, and UX.
- [RFC 8628, Section 3.1–3.5](https://www.rfc-editor.org/rfc/rfc8628#section-3): device authorization request/response, user interaction, and token polling.
- [RFC 8628, Section 5](https://www.rfc-editor.org/rfc/rfc8628#section-5): user-code brute force, device trust, remote phishing, and session spying.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client types, token endpoint, and access token response.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `device_authorization_endpoint` and `grant_types_supported` discovery.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token security, client/grant protection, and refresh token replay.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): when native apps with browsers should use Authorization Code + PKCE.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens and secure transport.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants on logout or lost device.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens when environment supports proof keys.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): practical OAuth risks and defenses.

**Conclusion:** a **browserless device client** can still be safely authorized by a user by **initiating a device grant over HTTPS, displaying `user_code`, having the user approve in another browser, and polling at proper intervals with a secret `device_code`**. The hardest part is not printing a code on a TV, but **stopping attackers from tricking users into approving the wrong device, protecting state on the AS, and stopping polling/revoking tokens across the full lifecycle**. After tokens are issued, APIs still must validate JWT/opaque access tokens, audience, scope, lifetime, and data permissions; the device flow creates no exception to these rules.
