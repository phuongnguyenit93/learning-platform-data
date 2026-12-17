# `slow_down`, `access_denied`, and `expired_token`

In the OAuth 2.0 Device Authorization Grant, a device or CLI application initiates a login transaction, displays a code to the user, and waits for the user to complete authentication on another device that has a browser. While waiting, the client sends requests to the token endpoint to check the transaction. The Authorization Server (AS) may return `authorization_pending`, `slow_down`, `access_denied`, or `expired_token` to inform the client whether to keep waiting, reduce polling frequency, or end the transaction.

The three errors `slow_down`, `access_denied`, and `expired_token` have distinct meanings and handling requirements. `slow_down` tells the client to widen the interval between polls; `access_denied` indicates the user or policy rejected the request; `expired_token` means the device code has expired. The client must handle them according to transaction state, avoid excessive polling, avoid repeatedly prompting the user, and never reuse expired or denied device codes.

Within module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, the device flow allows UI-constrained devices, TVs, CLIs, and command-line tools to access OAuth/OIDC services without entering credentials directly on the device. This lesson focuses on error responses, polling intervals, transaction states, and defenses. The principles apply generally to systems, independent of Java, Spring, or Spring Security.

## 1. Recap of the Device Authorization Grant

The Device Authorization Grant (OAuth 2.0 Device Flow, RFC 8628) is designed for devices or apps where entering credentials or opening a full browser is difficult—such as TVs, conferencing hardware, gaming consoles, CLIs on remote servers, or IoT devices with limited screens/keyboards.

The flow has two channels:

- **Device channel:** the client receives `device_code` and `user_code`, displays instructions, and polls the token endpoint using `device_code`.
- **Browser channel:** the user opens `verification_uri` on a phone or computer, enters `user_code` if needed, signs in, and approves permissions.

The AS links both channels via the device code. The client never receives the user's password. The client receives tokens only after the AS confirms the user has completed authorization and policy allows it.

```mermaid
sequenceDiagram
    participant D as Device / CLI
    participant AS as Authorization Server
    participant B as User Browser
    D->>AS: Device authorization request
    AS-->>D: device_code, user_code, verification_uri, expires_in, interval
    D->>D: Display code and instructions
    B->>AS: Open verification_uri, enter user_code
    AS->>B: Sign in and consent
    loop Poll per interval
        D->>AS: Token request with device_code
        AS-->>D: authorization_pending / slow_down / token response
    end
    AS-->>D: access_token after completion
```

The device flow does not require the device to collect passwords itself. Users authenticate directly with the AS on an appropriate user-agent. Clients must use HTTPS, protect `device_code`, and obey polling durations provided by the AS.

## 2. Values in the Device Authorization Response

After the client sends a device authorization request, the AS returns key fields:

| Field | Meaning | How the client uses it |
|---|---|---|
| `device_code` | Secret code representing the device transaction | Store securely and send to the token endpoint; never display to users or log |
| `user_code` | Short code user enters in the browser | Display clearly; never use instead of `device_code` |
| `verification_uri` | AS verification page address | Display for the user to open on another device |
| `verification_uri_complete` | URI optionally pre-populated with `user_code` to reduce typing | May display convenient QR/link if provided by AS; still verify domain and guard against phishing |
| `expires_in` | Lifetime of the device code, in seconds | Set transaction deadline and stop polling when expired |
| `interval` | Minimum spacing between polls, in seconds | Obey this spacing; if missing, default to 5 seconds per RFC 8628 |

`device_code` and `user_code` serve different roles. `device_code` is the client's credential to query the token endpoint; `user_code` is the code the user uses to link the browser to the pending request. Never display `device_code` on screen, in QR codes, or in user-facing messages.

Illustrative response example:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://id.example.org/device",
  "verification_uri_complete": "https://id.example.org/device?user_code=WDJB-MJHT",
  "expires_in": 600,
  "interval": 5
}
```

These values are illustrative. The client must take the URI from the response of a trusted configured AS, never fabricating a verification domain from user input or an unverified source.

## 3. Token Polling and Response States

After displaying the code, the client sends a token request with the Device Authorization Grant type and `device_code`. The client polls at the `interval` returned by the AS.

Example request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:device_code&
device_code=DEVICE_CODE_SECRET_VALUE&
client_id=tv-client
```

Additional client authentication applies if registered for that client type. Never send `user_code` in place of `device_code` to the token endpoint.

While the user has not finished, the AS may return:

| Error | State | Client action |
|---|---|---|
| `authorization_pending` | Transaction still waiting on the user | Continue polling at the current `interval` |
| `slow_down` | Client polling too fast or AS requesting load reduction | Increase `interval` by at least 5 seconds and use the new interval for subsequent polls |
| `access_denied` | User or policy denied the request | Stop polling, end transaction, and inform appropriately |
| `expired_token` | Device code has expired | Stop polling; if user still wants to proceed, start a new device authorization request |

Once the AS successfully issues tokens, the token endpoint returns a token response instead of an error response. The client must determine success based on a valid token response, not simply receiving HTTP 200 or an error-free connection.

## 4. `authorization_pending`: Continue Waiting at the Right Pace

`authorization_pending` is not a terminal error. It indicates the user has not finished authentication/consent or the AS has not finalized the decision. The client should keep the transaction in a pending state and continue polling at the designated interval.

State example:

```text
Device code still valid
User has not entered user_code or finished sign-in
Token endpoint returns authorization_pending
Client waits the full interval and polls again
```

The client should not show a severe error message simply for receiving `authorization_pending`. It can display a status like "Waiting for confirmation in browser" and guide the user to complete the remaining step. However, the client needs a clear deadline based on `expires_in` so it never holds transactions open indefinitely.

If the user cancels on the device, the client should stop polling and purge local transaction data. The AS may retain the transaction until expiration if no dedicated cancellation endpoint exists; the client must not continue using a device code after canceling locally.

## 5. `slow_down`: Widen the Polling Interval

`slow_down` is the AS's signal that the client must reduce its polling frequency. Per RFC 8628, upon receiving `slow_down`, the client must increase its wait interval by 5 seconds for that poll and all subsequent polls in the current transaction.

Example:

| Response | Prior interval | Interval used from next poll onward |
|---|---:|---:|
| Initial device response | — | 5 seconds |
| `authorization_pending` | 5 seconds | 5 seconds |
| 1st `slow_down` | 5 seconds | 10 seconds |
| `authorization_pending` | 10 seconds | 10 seconds |
| 2nd `slow_down` | 10 seconds | 15 seconds |
| `authorization_pending` | 15 seconds | 15 seconds |

This rule means the client must never revert to the old interval after receiving `slow_down`. If it receives another `slow_down`, add another 5 seconds. The AS may return `slow_down` multiple times; the client must sustain the increased interval until the transaction concludes.

### Why Must Clients Not Poll Continuously?

Polling too fast can:

- Put heavy load on the token endpoint and degrade service for other clients.
- Trigger AS rate limits or abuse-prevention mechanisms.
- Increase the likelihood of the client being rejected or temporarily blocked.
- Cause synchronized retry storms when many devices are waiting simultaneously.
- Make operations harder to troubleshoot and obscure real failures.

Clients must obey the `interval` provided by the AS. If omitted from the response, RFC 8628 requires defaulting to 5 seconds. Do not use busy loops, poll every few hundred milliseconds, or shorten the interval hoping to finish faster.

### Handling Network Errors and HTTP 429/5xx

If a request times out, drops, or the AS returns a transient error, the client should apply bounded backoff and jitter to avoid synchronized retry bursts. Never use network errors as an excuse to poll faster than the established interval. If the AS sends `Retry-After`, the client should respect that directive alongside the protocol interval. If it cannot determine whether the transaction remains valid or the deadline has passed, the client stops and prompts to restart rather than polling endlessly.

## 6. `access_denied`: User or Policy Denied

`access_denied` is a terminal error for the current device authorization transaction. It indicates the authorization request was rejected—for example, the user clicked "Deny" on the verification page or the AS rejected it by policy.

Upon receiving `access_denied`, the client must:

1. Stop polling immediately.
2. Mark the current transaction as `denied` or an equivalent terminal state.
3. Delete `device_code` and sensitive transaction data from memory once no longer needed.
4. Notify that the request was denied without exposing internal policy details.
5. Not automatically start a new device flow or repeatedly nag the user to agree.
6. If the user actively chooses to try again, create a new transaction and new codes per AS policy.

The client must not interpret `access_denied` as "network failure" or "still pending." It is an explicit denial decision, distinct from `authorization_pending`.

### Never Bypass a Denial Decision

Do not automatically shrink scopes and keep resending requests to circumvent a denial unless the user explicitly asks to do so. If a feature can work with a smaller permission set, the client may explain that option and start a new transaction when the user chooses to proceed. Consent and policies must still apply properly to the new request.

## 7. `expired_token`: Device Code Has Expired

`expired_token` indicates the device code is no longer valid because `expires_in` has elapsed or the AS expired the transaction. The client must stop polling and stop sending the old device code.

Proper behavior:

- Mark the transaction as `expired`.
- Delete `device_code`, `user_code`, and temporary transaction details per storage policy.
- Inform the user that the code expired and guide them to start over if they still want to link the device.
- When the user chooses to retry, call the device authorization endpoint to get a fresh `device_code`, `user_code`, `verification_uri`, and deadline.
- Use fresh state and timers; never reuse old codes or stale callback results.

Do not confuse `expired_token` in the Device Authorization Grant with an expired access token when calling an API. Here, `expired_token` refers to the device code in the token request. An expired access token is handled under the access token lifecycle, by obtaining a new token via an appropriate grant or re-authenticating the user when needed.

## 8. Distinguishing Terminal Errors from Continuable Errors

Clients should implement a state machine so they never accidentally poll after a transaction has ended.

| Response | Continue polling current transaction? | Outcome |
|---|---|---|
| `authorization_pending` | Yes, after interval | Remain `pending` |
| `slow_down` | Yes, after interval increased by 5 seconds | Remain `pending`, update polling interval |
| `access_denied` | No | Transition to `denied` |
| `expired_token` | No | Transition to `expired` |
| Valid token response | No | Transition to `authorized`/`completed` |
| Client/configuration error like `invalid_client` | Do not retry blindly | Transition to config error and alert operations |
| Network/transient error | May retry with controls, never faster than interval | Remain `pending` while deadline is still valid |

```mermaid
stateDiagram-v2
    [*] --> Pending: Device code received
    Pending --> Pending: authorization_pending
    Pending --> Pending: slow_down / interval += 5s
    Pending --> Authorized: Valid token response
    Pending --> Denied: access_denied
    Pending --> Expired: expired_token or deadline reached
    Pending --> Failed: Fatal client/configuration error
    Authorized --> [*]
    Denied --> [*]
    Expired --> [*]
    Failed --> [*]
```

After reaching `Authorized`, `Denied`, `Expired`, or `Failed`, the client sends no further token requests for that device code. To try again, start a new transaction.

## 9. Polling Algorithm Example

Suppose the AS returns `interval=5` seconds and `expires_in=600` seconds. The client can maintain state as follows:

```text
interval = response.interval if present, otherwise 5 seconds
deadline = time response received + expires_in

while current time < deadline:
    wait at least interval
    send token request with device_code

    if valid token response:
        complete transaction
        stop

    if error == authorization_pending:
        continue with current interval

    if error == slow_down:
        interval = interval + 5 seconds
        continue with new interval

    if error == access_denied:
        end with denied state
        stop

    if error == expired_token:
        end with expired state
        stop

    if unrecoverable configuration error:
        end with failed state
        stop

    if network/transient error:
        retry with backoff and jitter,
        but never poll faster than interval

if deadline passed:
    end with expired state
```

This is a conceptual algorithm, not directly runnable code. Real implementations need async timers, cancellation handling, synchronization across threads/processes, HTTP timeouts, and retry limits. Wait durations must use a monotonic clock for the local deadline so system clock changes do not keep a transaction running past expiration.

### Do Not Apply a Generic Retry Policy to Every Error

Retry middleware often automatically retries HTTP 4xx/5xx responses by default. Applied indiscriminately, the client might repeat `access_denied` or `expired_token`, or ignore `slow_down`. Always parse the OAuth error body and define per-error policies before retrying.

## 10. UX for Devices and CLIs

Devices should present concise, readable instructions and clear status updates:

- "Open `https://id.example.org/device` on your phone or computer."
- "Enter code `WDJB-MJHT` to link this device."
- "Waiting for your confirmation..." on `authorization_pending`.
- "Server asked to wait longer. Device will continue checking at a slower pace." on `slow_down`.
- "Request was denied." on `access_denied`.
- "Code has expired. Start again to get a new code." on `expired_token`.

Do not show overly technical messages such as stack traces, token endpoint bodies, or the device code. For CLIs, you may offer a button/command to open a browser if the environment supports it, while avoiding auto-opening untrusted URLs or sending codes to websites outside the AS domain.

### Communicating Remaining Time

Clients can display a countdown timer based on `expires_in`, without making users feel rushed into an unreasonably short window. When little time remains, messages can advise finishing soon. Once expired, generate a new code only after the user chooses to retry or per a transparent UX policy.

## 11. Security Risks Related to Device Codes

The device flow reduces the need to enter credentials on constrained devices, but introduces distinct risks.

### Phishing and Spoofed Verification Pages

Attackers can lure users into opening a fake page or entering a user code into a site they control. Clients should display the verification domain clearly, use the HTTPS URI provided by the AS, and never shorten links through third-party services. The AS page must display registered application/client info so users know which device they are linking.

### Leaked `device_code`

`device_code` is the client's credential for polling the token endpoint. If exposed via logs, crash reports, telemetry, or process listings, an attacker could attempt to use it to obtain tokens. Store `device_code` in memory or protected storage, never display it to users, and delete it once the transaction ends.

### Guessed or Brute-Forced `user_code`

Because `user_code` is shorter than `device_code`, the AS must limit failed attempts, validity window, entry rate, and concurrent transactions. Clients must never generate or modify `user_code`. Users should not enter codes sent by strangers if they do not know which device/client is requesting access.

### Code Used to Link an Unintended Device

An attacker can display a user code on their own device and trick a victim into entering it on the victim's account. The verification page should state the application, device, or client name, requested permissions, and enough context for the user to spot unexpected requests before approving.

### Polling DoS

Buggy or malicious clients may poll too fast. The AS must rate-limit by client, device code, and network source; clients must obey `interval` and `slow_down`. When multiple workers run concurrently, prevent synchronized polling bursts with appropriate jitter while preserving the mandatory minimum spacing.

## 12. Protecting Transactions and the `device_code` Lifecycle

- Call the device authorization endpoint and token endpoint only over HTTPS with TLS verification.
- Obtain `verification_uri` from a trusted AS; display the full domain and avoid unnecessary URL shorteners.
- Keep `device_code` secret, never log it, and never send it to the browser.
- Never treat `user_code` as a credential for calling the token endpoint.
- Limit lifetime and number of pending client transactions.
- Stop polling immediately on user cancellation, `access_denied`, `expired_token`, or success.
- Obey `interval`; add 5 seconds after each `slow_down`.
- On network errors, use timeouts, backoff, and jitter; never poll faster than `interval`.
- Delete codes and transaction state upon completion.
- Do not automatically restart after `access_denied`.
- When retrying after expiration, request completely fresh `device_code` and `user_code`.
- When OIDC is used, verify the ID token as usual before creating an application session.

## 13. Handling a Successful Token Response

When user authentication and consent succeed, the token endpoint returns a token response. The client should:

1. Validate the response structure and verify the required access token and token type are present.
2. Check the actually granted scopes if the response includes a `scope` field.
3. If the application uses OIDC and receives an ID token, verify signature, issuer, audience, expiration, nonce, and required claims per the transaction.
4. If the access token is a JWT, the resource server validates it per configuration; if opaque, the resource server uses introspection or an AS-published mechanism.
5. Delete `device_code` and `user_code` from client state after the transaction finishes.
6. Store tokens per platform security policy; never log or display tokens.

Do not establish a user session solely because a device code was approved. If using OIDC, the client must verify the ID token. If using OAuth solely for API access authorization, the client uses the access token for the proper resource and never infers user identity from opaque tokens or unverified claims.

## 14. Response Test Matrix

| Scenario | Simulated response | Behavior to verify |
|---|---|---|
| User has not opened verification page | `authorization_pending` | Client waits exact interval, does not report failure |
| AS asks to slow down polling | `slow_down` | Interval increases by 5 seconds and is retained for future polls |
| User denies | `access_denied` | Stops polling, clears transaction, does not auto-request a new code |
| User lets code expire | `expired_token` | Stops polling, shows instructions to restart with a new code |
| User finishes within lifetime | Valid token response | Client completes once, stops polling |
| AS returns `slow_down` multiple times | Repeated `slow_down` | Each occurrence increases interval by 5 seconds |
| Network timeout | No OAuth error response | Retries with backoff/jitter, never faster than interval, stops at deadline |
| AS returns HTTP 429 with `Retry-After` | Rate limit | Honors `Retry-After` and interval, no aggressive retries |
| Client receives config error | `invalid_client` | Stops and alerts operations, does not retry indefinitely |
| User cancels on device | Local cancellation | Stops polling and deletes local codes |
| Duplicate callback/response | Same completed transaction | Does not process success twice or reuse code |
| Multiple devices polling simultaneously | Near-concurrent requests | Each transaction independent, obeying interval and resource limits |

Testing must verify not only UI messages but also network behavior: request counts, spacing between requests, stopping polling, and clearing transaction data. A UI displaying "expired" while still firing periodic requests is improperly implemented.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Ignoring `interval` | Polls too fast, gets rate-limited, or loads AS | Use response interval; default to 5 seconds if missing |
| Not increasing interval after `slow_down` | Violates AS directive and keeps generating load | Add 5 seconds per `slow_down` response and persist new value |
| Treating `authorization_pending` as fatal error | User lacks time to complete | Keep waiting within `expires_in` bounds |
| Treating `access_denied` as pending | Polls after user denied | Stop and terminate transaction immediately |
| Continuing to poll after `expired_token` | Sends invalid code and wastes load | Stop; request new code if user wants to retry |
| Confusing `expired_token` with expired access token | Retries wrong endpoint or wrong grant | Understand this means the device code expired |
| Reusing old `device_code` | Invalid transaction or mismatched state | Every retry must initiate a new device authorization request |
| Displaying `device_code` to users | Exposes client credential | Display only `user_code` and verification URI |
| Logging user/device codes | Code leakage and transaction hijacking risk | Redact logs, delete data upon completion |
| Auto-retrying all 4xx errors | Loops on denials or config errors | Dispatch by OAuth error code, avoid generic retries |
| Polling without a deadline | Retains transactions and resources indefinitely | Enforce `expires_in` and a local monotonic deadline |
| Not verifying client name on verification page | Users may authorize an unfamiliar device | Clearly display app/device identity and scopes |

## 16. Implementation Checklist

- Is the Device Authorization Grant the right fit for this use case?
- Is `device_code` kept secret and excluded from displays/logs?
- Are `user_code` and verification URI clearly shown with the right AS domain?
- Does the client read `expires_in` and `interval` from the response?
- If `interval` is absent, does the client default to 5 seconds?
- Does `authorization_pending` keep the transaction in a pending state?
- Does each `slow_down` increase `interval` by 5 seconds for subsequent polls?
- Does `access_denied` stop polling and end the transaction?
- Does `expired_token` stop polling and require a new device code on retry?
- Do network/429/5xx errors apply backoff, jitter, and respect `Retry-After`?
- Does the client enforce a clear deadline and support user cancellation?
- Are client authentication, user authentication, and consent cleanly separated?
- Does the verification page display the app, device, and requested permissions?
- Does the AS rate-limit `user_code` and polling per client/transaction?
- Is the token response checked for valid type and actual scopes?
- If using OIDC, is the ID token verified before creating a session?
- Are both protocol responses and actual polling intervals tested?

## 17. Recommended Reference Standards

- **OAuth 2.0 Device Authorization Grant – RFC 8628:** device authorization request/response, token polling, `authorization_pending`, `slow_down`, `access_denied`, and `expired_token`.
- **OAuth 2.0 – RFC 6749:** token endpoint, access tokens, and error response formats.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** guidance on securing authorization flows, tokens, and clients.
- **OpenID Connect Core 1.0:** ID token verification when the Device Flow is used in an OIDC context as supported by the provider.

In the Device Authorization Grant, `authorization_pending` permits continuing to wait; `slow_down` forces the client to widen polling intervals by 5 seconds; `access_denied` terminates because the request was rejected; and `expired_token` terminates because the device code expired. Clients that handle these states properly, protect `device_code`, and stop polling when transactions conclude reduce load on the AS, avoid buggy retry behavior, and preserve a secure device-linking experience.
