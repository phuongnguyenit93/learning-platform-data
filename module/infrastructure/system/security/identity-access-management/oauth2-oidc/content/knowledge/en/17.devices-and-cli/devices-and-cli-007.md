# Phishing Risks via User Code and Confirmation Screen

The OAuth 2.0 Device Authorization Grant (often called the Device Flow) lets devices with limited keyboards, screens, or browsers sign in by having the user complete authentication on another device. This flow suits TVs, IoT devices with minimal UIs, CLIs on remote servers, or devices where opening a full browser is inconvenient.

The Device Flow eliminates the need to enter passwords directly on constrained devices, but introduces a distinct phishing risk: an attacker can initiate a Device Flow transaction of their own and lure a victim into entering that transaction's user code on the identity provider's real verification page. If the victim signs in and approves, the attacker's device can receive tokens. The user authenticated with the legitimate provider, yet granted access to the wrong device/client.

Therefore, the user code and confirmation screen form part of the security boundary. Users must understand which device the code is pairing, which application is requesting which permissions, and whom they are authorizing.

## 1. How Does the Device Authorization Grant Work?

In the Device Flow, a device starts an authorization request at the Authorization Server (AS). The AS returns values for the device to display to the user along with a separate credential for the device to poll the token endpoint. The user uses a browser-equipped device to open the verification URI, enter the user code, sign in, and confirm the request. After the user approves, the initiating device can obtain an access token by polling.

Key values:

| Value | Purpose | Who uses it? |
|---|---|---|
| device_code | Secret transaction code for the client to poll the token endpoint and retrieve the authorization result. | Initiating device/client. |
| user_code | Short, easy-to-enter code linking the user's browser to the pending device transaction. | User enters at verification URI. |
| verification_uri | Official address for the user to open and complete verification. | User on a device with a browser. |
| verification_uri_complete | URI potentially pre-populated with `user_code` to reduce typing, if provided by the AS. | Browser/device scanning QR per client instructions. |
| expires_in | How long the transaction remains valid. | Client and AS. |
| interval | Minimum spacing between polls to the token endpoint. | Client. |

`device_code` and `user_code` are not interchangeable. `device_code` is a client-side credential for tracking the transaction and must be kept secret. `user_code` is a pairing code meant for the user to enter; it has a short lifetime and must be protected with retry limits. Never display `device_code` to the user or put it into URLs, logs, or QR codes.

High-level standard flow:

~~~text
1. Device -> Authorization Server: device authorization request
2. Authorization Server -> Device: device_code, user_code, verification_uri,
   expires_in, and interval
3. Device displays verification_uri and user_code
4. Device -> Authorization Server: poll token endpoint per interval
5. User opens verification_uri, enters user_code, and signs in
6. Authorization Server displays client, requested permissions, and approve/deny options
7. User approves or denies
8. Device continues polling; receives access token if approved
~~~

While the user has not finished, the token endpoint may return `authorization_pending`. The client keeps polling at the granted interval. If polling too fast, the AS may return `slow_down`; the client must widen the wait interval. When expired or denied by the user, the client stops polling and displays the appropriate outcome.

## 2. Why Can `user_code` Be Abused for Phishing?

`user_code` is a pairing code linking a pending device and the user's browser. An attacker can start a transaction on a device or client they control, obtain a valid `user_code` and `verification_uri` from the OP, and convince a victim to enter that code.

Attack scenario:

1. The attacker initiates a Device Flow from their client, such as a spoofed CLI or an application running on an attacker-controlled server.
2. The OP issues `device_code` and `user_code` for the attacker's transaction.
3. The attacker sends `user_code` to the victim via chat, phone call, email, or a fake instruction page, asking them to "verify device," "activate account," or "complete sign-in."
4. The victim visits the OP's official verification URI and enters `user_code`. Because the page URL is completely legitimate, the browser will not necessarily raise a phishing warning.
5. The OP displays the sign-in and confirmation screen. If the content fails to help the user spot the unfamiliar client/device—or if the user approves as instructed by the attacker—the attacker's transaction is approved.
6. The attacker's client keeps polling with its own `device_code` and receives tokens.
7. The attacker uses the tokens to access resources within the granted scope.

~~~text
Attacker                    Real OP                      Victim
     |                         |                           |
     |-- Initiate Device Flow ->|                          |
     |<- device_code_A, user_code_A -----------------------|
     |                                                     |
     |-- Send user_code_A via message/call --------------->|
     |                                                     |
     |                         |<-- Open verification URI -|
     |                         |<-- Enter user_code_A -----|
     |                         |--- Display client/perms ->|
     |                         |<-- Approve ---------------|
     |                                                     |
     |-- Poll with device_code_A ->|                       |
     |<- Access token -------------|                       |
     |                                                     |
~~~

This is phishing via device pairing. The victim may never hand a password or OTP to the attacker; they authenticate directly with the legitimate OP and unwittingly approve a transaction started by the attacker. Hence, simply telling users to "check that the site uses HTTPS" is insufficient.

## 3. `user_code` Is Not a Password, Yet Still Needs Protection

`user_code` is not an access token and does not directly authorize API calls. However, anyone possessing `user_code` can complete the transaction pairing step if they reach the verification URI and authenticate successfully. Consequently, `user_code` carries security value while the transaction is pending.

Principles:

- Never share `user_code` with callers, chat messages, or instructions from unverified sources.
- Never enter `user_code` simply because someone asks to "verify," "unlock," "provide tech support," or "activate."
- Use only the verification URI shown by the app/device that the user themselves is actively setting up.
- Inspect the application name, device, organization, and permissions on the confirmation screen before approving.
- If a code expires or appears exposed, cancel the transaction and restart from a trusted device.
- Never send `user_code` in support tickets or public chat channels; support staff do not need this code for normal troubleshooting.

Because `user_code` is designed to be short and easy to type, length alone cannot stop all guessing attacks. The AS must enforce sufficient entropy, short lifetimes, attempt limits, abuse monitoring, and risk-based lockout/throttling.

## 4. What Must the Confirmation Screen Show Users?

The confirmation screen is where the user decides whether to bind their account to the pending transaction. A screen showing only "Do you want to continue?" or a generic app name does not give enough context to detect phishing.

The confirmation screen should clearly display:

| Information | Purpose |
|---|---|
| Registered client/application name | Helps the user recognize who is requesting access. |
| Verified publisher or owning organization, if verified | Reduces confusion between genuine apps and spoofed names. |
| Device type or device description supplied by client per policy | Helps the user match against the device being set up. |
| Account currently being used to authenticate | Prevents accidentally granting access under a different account. |
| Requested resources/APIs and scopes | Explains what data or actions the app can access. |
| Request timestamp and status | Helps spot unexpected or stale requests. |
| Prominent Deny button | Allows stopping the transaction without coercion. |

Client names, logos, and descriptions should come from AS-managed or verified metadata; avoid rendering arbitrary unvalidated strings submitted by clients. If the client is an internal app, the screen can state the organization and environment. If requested permissions exceed the task's needs, users need clear visibility to reject them.

The confirmation screen must separate signing in from granting permissions. A user may have already signed in successfully yet still must decide whether to approve the client's request. Signing in is not consent to grant every scope.

## 5. Designing Secure `user_code` and `verification_uri`

Both the Authorization Server and the client share responsibility for protecting the transaction.

**At the Authorization Server:**

- Generate unpredictable `user_code` values within typing-friendly constraints, avoiding sequential strings or codes derivable from timestamps/client IDs.
- Generate `device_code` with high entropy, non-derivable from `user_code`.
- Bind both codes to the same transaction, client, scopes, resource, and expiration.
- Cap incorrect attempts; apply rate limits per IP, account, user code, and relevant risk signals.
- Expire or invalidate `user_code` immediately once the transaction is consumed, denied, or expired.
- Never allow one `user_code` to pair with multiple transactions or multiple accounts.
- Avoid revealing in error messages whether an arbitrary code is active or which client owns it.
- Monitor code generation rates, code entry attempts, unusual approvals, and anomalous polling.

**At the client/device:**

- Display `verification_uri` from the AS response; never substitute a user-entered domain or a domain from untrusted content.
- Display `user_code` clearly; never display `device_code`.
- Explicitly state that the user must open the verification page themselves and verify the app/permissions.
- Never automatically open a shortened URL or redirect domain of unknown provenance.
- When using a QR code or `verification_uri_complete`, build it from the AS-returned URI and explain where the user will be taken.
- Stop polling upon denial, expiration, or terminal errors; never retry infinitely.
- Protect `device_code` in memory and storage; never write it to logs, crash reports, or telemetry.

## 6. Polling Must Not Become a Token Leakage Channel

In the Device Flow, the client uses `device_code` to poll the token endpoint. This value must be treated as a secret credential. If an attacker captures `device_code`, they could monitor or claim the outcome of the pending transaction depending on implementation.

The client must:

1. Send `device_code` only to the official token endpoint over TLS.
2. Obey the `interval` returned by the AS.
3. On `authorization_pending`, keep waiting for the full interval.
4. On `slow_down`, widen the wait per protocol rules and never drop back to rapid polling.
5. Stop on `access_denied`, `expired_token`, or another terminal outcome.
6. Cancel the transaction if the user cancels on the device.
7. Never log requests/responses containing `device_code` or access tokens.

The AS must rate-limit the token endpoint and bind `device_code` to the client that initiated the transaction. Successfully entering `user_code` must never allow a different client to obtain tokens merely by knowing `user_code`.

## 7. Complete Verification URI and QR Codes

Some OPs provide `verification_uri_complete` containing `user_code` so users do not have to type the code. QR codes can encode this URI for scanning with a phone. While this reduces typing errors, it does not eliminate phishing: if a spoofed client directs a user to scan a QR code for an attacker-initiated transaction, the user can still approve the wrong device.

Clients should:

- Generate QR codes only from `verification_uri_complete` returned by the AS over a verified connection.
- Display the official domain alongside the QR code so users can cross-check it.
- Never shorten the URL or route through unnecessary tracking services.
- Never let untrusted content alter the verification URI.
- Remind users to check the client name and permissions on the OP page before confirming.

Users should be wary of QR codes appearing in emails, messages, support calls, or websites other than where they actively initiated device pairing. A QR code is merely a transport for a URI; it does not prove the transaction or application is trustworthy.

## 8. How Should CLIs and Devices Guide Users?

CLIs often run on remote servers or terminals without browsers. Safe guidance should be brief, easy to understand, and avoid making users think `user_code` is a password.

Example terminal message:

~~~text
To sign in, open the official verification page:
https://login.example.net/device

Enter pairing code: FJQK-PMTR

Only proceed if you just ran this command on a trusted device
and the confirmation screen shows the right app name and permissions.
Never read or send this code to callers or messages claiming to be support.
~~~

Clients should never:

- Say "send this code to your administrator to activate."
- Ask users to paste passwords, OTPs, or recovery codes into the terminal to complete the Device Flow.
- Show high-pressure messages like "must confirm immediately or your account will be locked."
- Hide the application name or requested scopes.
- Continuously auto-start a new flow after the previous transaction was denied.

If a device can open a browser and handle input securely, consider the Authorization Code Flow with PKCE and the system browser instead of the Device Flow. Reserve the Device Flow for scenarios where the device truly has UI constraints or cannot conveniently perform interactive redirects.

## 9. Signs of a Suspicious Pairing Request

Users should reject a request if they observe any of these signs:

- Someone else proactively sends a user code and asks them to enter it on a sign-in page.
- A support call asks them to read aloud a code displayed on a TV, terminal, or device.
- The confirmation page shows a client, publisher, or device the user does not recognize.
- Requested scopes far exceed the feature the user is setting up.
- The user did not initiate login or does not know which device originated the transaction.
- A code unexpectedly appears without any pairing action.
- The confirmation page demands urgent approval or threatens account lockout.
- A QR code or link is sent from an untrusted source rather than shown on the device being configured.

When suspicious, deny the request, return to the original device, cancel the transaction, and restart from the official application. If approved by mistake, revoke permissions or sessions for that client via the account/connected-apps management page, terminate related sessions, and report to security support per organizational procedure.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating `user_code` as harmless | Users share codes with attackers and inadvertently approve attacker transactions. | Explain that pairing codes carry short-term authority; warn against sharing. |
| Confirmation screen shows only an Allow button | Users do not know which client or permissions are being granted. | Display client name, publisher, device, account, and scopes/resources. |
| No rate limit on `user_code` entry | Attackers can brute-force codes. | Cap attempts, enforce short lifetimes, monitor, and return non-enumerable errors. |
| Predictable or sequential `user_code` | Increases chance of hijacking pending transactions. | Use random codes with sufficient entropy and retry limits. |
| `device_code` logged or put in URLs | Others may claim the transaction result. | Keep `device_code` secret; send only to token endpoint over TLS. |
| Client polling too fast | Increases load and invites endpoint abuse. | Obey `interval` and `slow_down`; AS enforces rate limits. |
| Approving based solely on `user_code` | Users may authorize an attacker-initiated client. | Verify app name, device, and permissions on the OP screen. |
| QR code uses an obscure redirect domain | Users are routed to spoofed pages or unintended flows. | Use OP-provided URI, display domain, and avoid URL shorteners. |
| Not stopping transaction after denial/expiration | Client keeps polling and creates pressuring UX. | Stop polling, delete transaction data, and require explicit user restart. |
| Allowing `user_code` reuse | An old code may bind unexpectedly to a new transaction. | Consume once, expire, and do not immediately reissue old codes. |

## 11. Handling Accidental Approvals

If a user is found to have entered an attacker-supplied `user_code` and approved it, respond as an authorization incident:

1. Identify the approved application/client and transaction timestamp.
2. Revoke the associated consent, refresh token, or grant if supported by the OP.
3. Revoke access tokens using available mechanisms; if self-contained access tokens cannot be immediately invalidated, apply Resource Server controls such as introspection, denylists, or client blocking.
4. Terminate sessions of the unfamiliar client/device and sign out related sessions as needed.
5. Inspect audit logs to determine which APIs, scopes, and data were accessed.
6. Rotate or revoke other credentials if evidence shows they were also exposed.
7. Notify the user and responsible teams per incident response procedures.

Never ask users to resend passwords or OTPs through support channels. Support staff should guide users to the official account management page to review and revoke connected apps/devices.

## 12. Device Flow Testing Checklist

Before deploying, verify:

- `user_code` is sufficiently unpredictable, time-limited, and never reused after transaction end.
- `device_code` has high entropy, is bound to the client, and never appears in UI/logs.
- Repeated incorrect `user_code` entries are rate-limited or blocked per policy.
- One `user_code` maps to only one pending transaction.
- Client name, publisher, device, account, and scopes render accurately on the confirmation screen.
- Users can explicitly deny; denial gives the client a terminal result and stops polling.
- Expired transactions cannot be approved or exchanged for tokens.
- The client obeys `interval` and `slow_down`.
- `device_code` cannot be used by another client or for another transaction.
- QR/`verification_uri_complete` uses only the OP-returned URI and cannot be replaced by untrusted sources.
- Tokens are issued only to the right client and resource after transaction approval.
- Auditing covers initiation, code entry, approval, denial, expiration, and revocation without logging secret codes/tokens.
- Guidance exists for revoking access when a user realizes they approved by mistake.

## 13. Principles to Remember

1. The Device Flow is for UI-constrained devices; do not assume it is the best flow for every CLI or application.
2. `device_code` is a secret client credential; `user_code` is a short-lived pairing code entered at the verification URI.
3. Attackers can create their own Device Flow transaction and trick victims into entering `user_code` and approving on the legitimate OP.
4. HTTPS and the official domain alone do not catch this phishing vector; users must inspect the requesting client, device, and permissions.
5. The AS must enforce unpredictable codes, short lifetimes, rate limits, single-use semantics, and abuse monitoring.
6. Confirmation screens must clearly show client/publisher identity, account, device, resources, and scopes.
7. Clients display only the AS-provided verification URI, protect `device_code`, obey polling intervals, and stop when transactions end.
8. QR codes or `verification_uri_complete` merely reduce typing; they do not prove a transaction is trustworthy.
9. Never share `user_code` with phone callers or messages claiming to be support; only start pairing from devices under the user's active control.
10. Upon accidental approval, revoke grants/tokens, terminate related sessions, and inspect audit logs.

A secure Device Flow requires protecting both the technical transaction and the user's decision. The AS must bind codes to the right client and curb guessing; the client must protect `device_code` and provide clear instructions; and the confirmation screen must tell the user who is asking for what permissions. Whenever a user cannot verify which device or app is being paired, the safe choice is to deny.
