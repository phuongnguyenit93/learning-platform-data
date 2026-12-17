# Polling Interval and Handling `authorization_pending`

## Lesson Objectives

After this lesson, learners can explain why the Device Authorization Grant requires polling; read and apply the `interval` parameter; properly handle `authorization_pending` and `slow_down` responses; distinguish pending states from terminal errors; stop polling when the user denies, the code expires, or tokens are received; and design a polling loop that avoids overloading the authorization server.

This lesson belongs to module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. The module helps distinguish OAuth 2.0 (for authorization) from OpenID Connect (OIDC, for authentication), covering authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, attack defenses, and applications across web, mobile, and services. Content applies at the protocol and general security architecture level, independent of Java, Spring, or any specific framework.

## Why Does the Device Authorization Grant Need Polling?

The Device Authorization Grant (often called the Device Flow, defined in RFC 8628) targets devices with limited input capabilities or where signing in directly is inconvenient—such as TVs, streaming devices, printers, IoT devices, or CLIs running on machines without a convenient browser.

The device asks the authorization server to issue a device code and a user code. The device displays `user_code` along with `verification_uri`; the user opens that address on another device, signs in, and enters the code to approve or deny the request. While waiting, the initiating device needs to learn when the user finishes. It periodically queries the token endpoint using `device_code`; that is polling.

Polling does not mean the device repeatedly sends requests as fast as possible. The authorization server returns a wait interval so the client paces its request rate. If clients ignore the interval, many devices polling simultaneously can create heavy load and degrade availability of the identity system.

## Values Related to Polling

After calling the Device Authorization Endpoint, the client typically receives a response structured similarly to:

```json
{
  "device_code": "DEVICE_CODE_SECRET_VALUE",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://identity.example.com/device",
  "verification_uri_complete": "https://identity.example.com/device?user_code=WDJB-MJHT",
  "expires_in": 900,
  "interval": 5
}
```

The values above are examples only:

| Field | Meaning | Handling |
|---|---|---|
| `device_code` | Secret code for the client to query the token endpoint about authorization status. | Keep confidential on the device; do not display, log, or give to the user to type. |
| `user_code` | Short code for the user to enter on the verification page. | Display clearly; do not use it instead of `device_code` when polling. |
| `verification_uri` | Address the user needs to open to enter the code. | Display exact address from the trusted issuer's response. |
| `verification_uri_complete` | Address potentially pre-populated with `user_code`, aiding quick open or QR codes. | Use only when returned; still protect against phishing and never craft an alternative URL. |
| `expires_in` | Lifetime of the device authorization transaction, in seconds. | Compute deadline and stop polling upon expiration. |
| `interval` | Minimum time between polls, in seconds. | Wait at least this duration before the next poll. |

`interval` is an optional parameter in the response. If the authorization server omits this field, the client must default to **5 seconds**. The client must never pick a shorter interval than the value provided by the server.

## What Is the Polling Interval?

The polling interval is the minimum duration between consecutive requests to the token endpoint checking `device_code`. The value is measured in seconds. This rule caps polling frequency; it does not strictly force the client to wait a full interval before the very first request. The client may send the first request after receiving the device authorization response and displaying instructions to the user, and must then enforce the minimum spacing between subsequent requests.

For example, if the server returns `interval: 5`, the client must not send polling requests more often than once per 5-second window. A safe, easy-to-control implementation is waiting a full interval after the previous request finishes before starting the next request. This avoids network processing times causing two requests to start too close together. A client may choose to wait an interval before the first request as well to reduce load further, though that is an implementation choice rather than a parameter requirement.

If the server does not return `interval`, use 5 seconds. If the server returns `interval: 10`, use at least 10 seconds. Never derive the interval from `expires_in`, CPU speed, or network latency.

Clients may add random positive jitter so devices do not all poll at the exact same instant. Jitter may only lengthen the wait; it must never cause a request to fire earlier than the mandatory interval.

## Sending a Polling Request to the Token Endpoint

The client sends a request to the token endpoint using the Device Code Grant Type:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth-grant-type%3Adevice_code&device_code=DEVICE_CODE_SECRET_VALUE&client_id=tv-client
```

`grant_type` is the grant identifier defined for the Device Authorization Grant. Public clients send `client_id` per protocol requirements; confidential clients authenticate via their registered method with the authorization server. `device_code` is the secret code received from the Device Authorization Endpoint, not the `user_code` the user enters on the verification page.

Each polling request must target the exact token endpoint of the issuer that initiated the transaction and be sent over HTTPS. Never forward `device_code` to another endpoint or put it in a URL.

## What Does `authorization_pending` Mean?

When the device calls the token endpoint before the user has finished verification or consent, the authorization server returns an OAuth error:

```json
{
  "error": "authorization_pending"
}
```

`authorization_pending` is a **waiting** state, not a configuration error and not a user denial. The client needs to:

1. Keep the current `device_code` in secure memory.
2. Keep the current polling interval unchanged.
3. Wait the full interval before the next request.
4. Continue querying the token endpoint until receiving tokens or a terminal state.
5. Continue displaying user instructions and remaining time if helpful.

Do not show `authorization_pending` as a login failure error, do not create a new device authorization request on every response, and do not speed up polling to try getting a result sooner.

## What Does `slow_down` Mean?

If the client polls too frequently or the authorization server wants to shed load, the token endpoint may return:

```json
{
  "error": "slow_down"
}
```

Upon receiving `slow_down`, the client **must increase the polling interval by 5 seconds** for the next request and all subsequent requests in the same device authorization transaction. Increases are cumulative if the server keeps returning `slow_down`.

Example starting with an initial 5-second interval:

| Response | Interval applied to next poll |
|---|---:|
| Server returns `interval: 5` | 5 seconds |
| Token endpoint returns `authorization_pending` | Still 5 seconds |
| Token endpoint returns `slow_down` (1st time) | Increase to 10 seconds |
| Token endpoint keeps returning `authorization_pending` | Still 10 seconds |
| Token endpoint returns `slow_down` (2nd time) | Increase to 15 seconds |
| Token endpoint keeps returning `authorization_pending` | Still 15 seconds |

Never decrease the interval back to its initial value after receiving `slow_down`, even if subsequent polls only return `authorization_pending`. The +5-second rule continues to apply for every subsequent `slow_down` response.

## States and How to Handle Them

The token endpoint may return tokens on success or one of the errors specific to the Device Authorization Grant. The client must clearly separate continuable states, terminal stop states, and errors requiring investigation.

| Result | Meaning | Client action |
|---|---|---|
| Success, with `access_token` | User completed and server issued tokens. | Stop polling immediately, store tokens securely, and use for the proper resource/scope. |
| `authorization_pending` | User has not completed verification/consent. | Keep current interval, wait, and poll again. |
| `slow_down` | Client needs to poll more slowly. | Add 5 seconds to interval and use the new value for subsequent polls. |
| `access_denied` | User or policy denied the request. | Stop polling; display denial result and let the user start a new transaction if desired. |
| `expired_token` | `device_code` or transaction has expired. | Stop polling; require starting a new Device Authorization Flow when the user actively continues. |
| `invalid_client` or client authentication error | Client is unauthenticated or misconfigured. | Stop; inspect configuration and credentials, do not retry as a pending state. |
| `unauthorized_client`, `unsupported_grant_type`, or other request error | Client/grant/request is unsupported or invalid. | Stop and fix configuration/protocol issue. |

`access_denied` and `expired_token` are terminal states for the current transaction. Do not continue sending the old `device_code` after these errors.

## Designing a Safe Polling Loop

A polling loop should manage four state elements:

- `interval`: current wait spacing, starting from the server-returned value or defaulting to 5 seconds.
- `next_delay`: wait duration before the next request; may exceed `interval` due to jitter or transient errors.
- `deadline`: transaction expiration instant, calculated from `expires_in`.
- `state`: transaction state such as `PENDING`, `APPROVED`, `DENIED`, `EXPIRED`, or `FAILED`.

Use a monotonic clock to measure wait durations and deadlines in-process. A monotonic clock does not jump backward or forward when the system wall clock is resynchronized. Do not compute expiration by comparing timestamps submitted by users or untrusted devices.

Illustrative pseudocode:

```text
interval = response.interval if present else 5 seconds
deadline = monotonic_now() + response.expires_in
next_delay = 0 seconds  # first token request can be sent without waiting
state = PENDING

while state == PENDING:
    if next_delay > 0:
        sleep(next_delay + positive_jitter())

    if monotonic_now() >= deadline:
        state = EXPIRED
        break

    result = post_token_request(device_code)

    if result contains access_token:
        state = APPROVED
        stop_polling()
        store_tokens_securely(result)

    else if result.error == authorization_pending:
        next_delay = interval

    else if result.error == slow_down:
        interval = interval + 5 seconds
        next_delay = interval

    else if result.error == access_denied:
        state = DENIED

    else if result.error == expired_token:
        state = EXPIRED

    else if result.is_transient_network_error or result.http_status in [429, 503]:
        next_delay = max(interval, bounded_backoff(), retry_after_if_present())

    else:
        state = FAILED
        handle_error_without_exposing_credentials(result)
```

This pseudocode describes logic, not runnable code. `positive_jitter()` may only be added to the wait time, never subtracted from `interval`. When receiving `slow_down`, the new interval takes effect immediately for the next poll.

## Timeline Example

Suppose the device authorization response returns `interval=5` and `expires_in=900`:

1. Client displays `user_code` and `verification_uri` to the user.
2. Client sends the first token request after displaying instructions; subsequent requests are spaced at least 5 seconds apart.
3. Server returns `authorization_pending`; client waits 5 seconds before the next request.
4. Server again returns `authorization_pending`; client keeps the 5-second interval.
5. Server returns `slow_down`; client increases interval to 10 seconds.
6. Server returns `authorization_pending`; client continues waiting 10 seconds.
7. User approves in the browser; the next poll returns an access token.
8. Client stops the timer and polling loop immediately upon receiving the token.

If at step 7 the user denies, the server returns `access_denied` and the client stops. If the transaction reaches 900 seconds before the user finishes, the client stops and prompts the user to restart with a new code.

## Handling Network Errors, 429, and 5xx

Not every failed request is an OAuth error response. Connections can time out, DNS can fail, servers can be temporarily unavailable, or gateways can return `429`/`503`.

In transient cases:

- Do not spawn parallel polling loops for the same `device_code`.
- Never send the next request earlier than the current interval.
- You may apply bounded exponential backoff for network/5xx errors, provided the actual wait time is at least the current interval.
- If the response includes `Retry-After`, honor that duration; take the greater of `Retry-After` and the active interval/backoff.
- Add positive jitter to reduce thundering herds of clients retrying together.
- Stop when the deadline expires, even if the server is still returning errors.

Never convert `401`, `invalid_client`, `invalid_request`, or configuration errors into `authorization_pending`. Retrying does not fix bad credentials or unsupported grants.

If the client does not know whether the server processed the previous request due to a timeout, it must still respect the interval before retrying. Do not fire immediate requests to "check whether the last attempt succeeded."

## Preventing Parallel Polling and Polling Too Fast

Some implementation bugs occur when a UI spawns a new timer every time a user clicks a button or when an app executes callbacks multiple times. That can cause multiple requests to concurrently use the same `device_code`.

The design should guarantee:

- Each device authorization transaction has only one active polling loop.
- Old timers are canceled upon receiving tokens, denial, expiration, or user cancellation.
- The previous request completes before the next request begins.
- Multiple tabs/workers/device processes do not poll the same transaction without explicit coordination.
- The interval is never reset when the UI re-renders or the app resumes from background.
- The increased interval after `slow_down` is preserved for the lifetime of the current transaction.

If a device pauses or sleeps, on wake it must check the deadline and resume using the current interval. Do not send a burst of requests to make up for missed polls.

## Canceling and Expiring Transactions

The client should provide a way for the user to cancel sign-in. When the user cancels:

1. Stop the polling loop and cancel the timer.
2. Delete `device_code` from application memory when no longer needed.
3. Clear `user_code` from the UI and stop displaying the QR/verification link.
4. If the authorization server supports a dedicated cancellation mechanism, use it per provider documentation; do not assume the token endpoint automatically cancels a transaction merely because the client stopped polling.
5. Record the cancellation state without logging secret codes.

When `expires_in` elapses, the client stops polling and transitions to `EXPIRED`. If the user wants to try again, the client initiates a fresh device authorization request and displays new codes. Never reuse an old `device_code` or `user_code`.

## Protecting Device Code and User Code During Polling

Polling uses `device_code` as a credential to check the transaction. If this code leaks, another party could interfere with the token flow within whatever bounds the authorization server permits. Therefore:

- Keep `device_code` in secure memory; do not display it to users or log it.
- Send `device_code` only to the verified issuer's HTTPS token endpoint.
- Never pass `device_code` via query strings, analytics, crash reports, or telemetry.
- Display `user_code` and `verification_uri` clearly so users know which application they are authorizing.
- Never ask users to enter passwords or OTPs directly into the constrained device; credentials are entered on the provider's page.
- Limit `user_code` entry attempts on the verification endpoint and enforce rate limiting/anti-brute-force controls.
- Upon receiving tokens, protect the access token as a bearer credential and verify tokens according to their usage purpose.

The Device Flow risks abuse for phishing or social engineering if users enter an attacker's code. The device UI should clearly state the application/client name, the permissions being requested, and instruct users to confirm only transactions they initiated themselves.

## Example: CLI Device Sign-In

A CLI running on a headless server without a browser needs access to a document management service. The CLI requests a device code and displays:

```text
Open a browser at: https://identity.example.com/device
Enter code: WDJB-MJHT

Waiting for you to complete authentication...
```

The CLI receives `interval=5` and starts polling the token endpoint. While the user has not confirmed yet, the server returns `authorization_pending`; the CLI continues waiting 5 seconds. If it receives `slow_down`, the CLI increases the wait to 10 seconds and keeps that value for future polls. Upon receiving the access token, the CLI stops polling, stores the token in an appropriate credential store, and proceeds to call APIs within granted scopes.

If the user denies, the CLI reports that the operation was denied and stops. If the code expires, the CLI announces that restarting is needed and creates a new transaction only when the user explicitly requests it.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Tight-loop polling with no delay | Overloads token endpoint and risks throttling. | Use server-returned `interval`; default to 5 seconds if missing. |
| Treating `authorization_pending` as a fatal error | Users are told to log in again while the transaction is still valid. | Keep pending state and continue polling per interval. |
| Ignoring `slow_down` | Client keeps sending requests too fast and may get blocked. | Increase interval by 5 seconds for next and subsequent polls. |
| Increasing interval once then resetting | Subsequent `slow_down` responses are violated. | Cumulatively add 5 seconds on every `slow_down`. |
| Continuing to poll after `access_denied` | Creates wasted requests and can corrupt state. | Stop the transaction immediately. |
| Reusing `device_code` after `expired_token` | Old transaction cannot complete. | Stop and request a fresh device authorization. |
| Defaulting to less than 5 seconds when server omits `interval` | Violates Device Flow polling rules. | Default to 5 seconds. |
| Multiple timers for the same `device_code` | Overlapping polls and excess load. | Maintain a single polling loop. |
| Logging `device_code` | Exposes transaction credential. | Redact code and log only non-sensitive correlation IDs. |
| Resetting interval on app resume | May poll faster than server requested. | Persist adjusted interval in transaction state. |

## Implementation Checklist

- Does the client read `interval` from the Device Authorization Response?
- If `interval` is missing, does the client default to 5 seconds?
- Does the client wait at least `interval` between polls?
- Does `authorization_pending` keep the interval unchanged and continue waiting?
- Does each `slow_down` response increase `interval` by 5 seconds?
- Is the increased interval retained for all subsequent requests in the same transaction?
- Do `access_denied`, `expired_token`, and configuration errors stop polling?
- Does polling stop immediately upon receiving an access token?
- Is the deadline based on `expires_in` and a monotonic clock?
- Are network/429/503 errors retried with bounds, respecting `interval` and `Retry-After`?
- Is a single polling loop guaranteed with no concurrent requests?
- Is `device_code` kept secret and excluded from logs/URLs/telemetry?
- Are users instructed to verify the right application and permissions before approving?

## Self-Check

1. Why does the Device Authorization Grant require polling instead of receiving callbacks directly on the device?
2. If the response lacks `interval`, what value must the client use?
3. When the token endpoint returns `authorization_pending`, should the client change the interval or keep it? Why?
4. On receiving the first and second `slow_down` responses, how does the interval change?
5. Which responses require the client to stop the polling transaction?
6. Why should a monotonic clock manage the `expires_in` deadline?
7. On timeout or HTTP 503, how must the client respect the current interval?
8. Why must multiple polling loops never use the same `device_code`?
9. How does `device_code` differ from `user_code`, and how should each be protected?

Polling in the Device Authorization Grant is a bounded loop paced by the authorization server. Use `interval` or the 5-second default, keep the cadence on `authorization_pending`, add 5 seconds on every `slow_down`, and stop immediately on success or terminal states. Handling this correctly protects both the sign-in UX and the identity system from unnecessary load.
