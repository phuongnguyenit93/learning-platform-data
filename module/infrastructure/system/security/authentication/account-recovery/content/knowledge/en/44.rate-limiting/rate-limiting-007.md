# Rate limit user feedback

Rate limiting in account recovery can block submitting requests, resending codes, trying OTPs, or calling a verification step too many times. A rate-limited user may have lost their password, phone, MFA, or passkey and not know what to do next.

Good feedback should help them understand **which action is paused, when they can try again, and what safe options remain**. At the same time, feedback must not disclose account existence, anti-abuse policy internals, or authentication secrets.

This lesson focuses on the response contract between backend, frontend, and user. The application codes, JSON fields, wait durations, and sample copy below are design examples, not mandatory configurations for every service.

## 1. Rate limiting does not mean the account is locked

Distinguish states that may look similar in the UI:

| Condition | Meaning | What the user needs to know |
| --- | --- | --- |
| Request creation limit | Cannot submit another recovery request yet | Need to wait before retrying this action |
| Code resend limit | Cannot send another notification or code yet | Does not necessarily stop entering an existing code |
| Temporary code-attempt limit | Verification step is paused | When they can try again, if known |
| Challenge exhausted or canceled | Current challenge can no longer be used | Simply waiting may not restore the challenge |
| Flow expired | Current recovery journey is no longer valid | Need to return to an appropriate starting point |
| Temporary service error | System could not process the request | This does not mean the user sent too many requests |
| Account restricted due to security incident | A separate security decision is in effect | Must follow an authorized process rather than merely waiting on a counter |

If the backend only blocks the "Resend code" button, do not display "Your account has been locked." That phrasing misleads users about the scope of impact and may push them toward fake support scams thinking no recovery path remains.

Likewise, do not state "You entered the wrong code too many times" if the request was blocked before the system checked the code. Feedback must reflect what the system actually knows.

## 2. A helpful message has four parts

A message template should answer:

1. **Current status:** the action cannot be performed right now.
2. **Scope:** submitting a request, resending a code, or attempting verification.
3. **Timing:** wait interval before the next attempt, if reliable information is available.
4. **Next step:** wait, use a still-valid current step, or seek official support.

Example for resending a code:

> Unable to send another code right now. You can try resending after at least 60 seconds. If your current code is still valid, you can continue entering it.

Include the final sentence only if the system genuinely allows verification to proceed and the UI is authorized to display that state. Notification-sending limits and code-attempt limits are separate policies.

Example when no reliable retry time is available:

> Unable to process another verification attempt right now. Please try again later or open Recovery Help from the official app or website.

Do not display a 60-second timer merely because the product design asks for a countdown. A fabricated duration causes users to keep getting blocked as soon as the timer hits zero.

### Use a neutral tone

Many people may share a network or source currently being throttled. Phrases like "You are attacking the system" or "You violated policy" are inappropriate based solely on a rate-limit decision.

Speak in terms of action availability: "Unable to send additional requests right now." Keep longer explanations inside an expandable section instead of forcing users to read the entire anti-abuse mechanism.

## 3. Do not turn feedback into an account enumeration tool

A design can use the exact same text "Please try again later" and still leak information via HTTP status, headers, or processing time.

Problematic example:

~~~text
Email exists, per-account limit reached:
  429 + Retry-After: 600

Email does not exist:
  202, no Retry-After
~~~

The sender does not need to read the message text to tell the two cases apart.

OWASP recommends consistent password-reset request responses for existing and non-existent accounts, while avoiding processing-time discrepancies that leak information. [OWASP Forgot Password: Password Reset Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

### Separate public limits from internal per-target limits

One design option distinguishes:

- **Source or public-action limits:** applied regardless of whether the target account exists. Can return a unified limit response.
- **Internal per-account or per-channel limits:** can suppress sending additional notifications without changing the public response based on account existence or activity.
- **State inside an authorized recovery context:** can provide details matching the state-viewing permissions the user has proven.

For instance, a public intake endpoint can return `202` with the same conditional notice even when the system decides not to send more emails to a throttled destination. This acknowledges intake for processing, not that a notification was sent or delivered.

Sample phrasing:

> If the details match and the request is eligible, recovery instructions will be sent through your registered channel.

Do not display "Email sent successfully" if the service only accepted the request or intentionally suppressed sending another message.

When a source limit is exceeded, `429` must be applied consistently across targets under the same public policy. Never use it as a signal distinguishing real accounts.

Possessing a `flowId` or a browser cookie does not prove permission to know that the target account exists. Decisions to disclose details must rest on the authority of that context, not merely on having advanced to a second page.

## 4. HTTP contract for rate-limit responses

HTTP `429 Too Many Requests` describes sending too many requests within a given amount of time. RFC 6585 recommends response content explaining the condition and permits sending `Retry-After`. [RFC 6585, section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Example for a public limit independent of account existence:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Cache-Control: no-store
Retry-After: 60

{
  "code": "RECOVERY_REQUEST_THROTTLED",
  "message": "Unable to submit more requests right now. Please wait before trying again.",
  "action": "REQUEST_RECOVERY",
  "retryAfterSeconds": 60,
  "correlationId": "req-example-007"
}
~~~

In this illustrative contract:

- `code` is a stable code for client handling.
- `message` is controlled display copy.
- `action` identifies the exact throttled operation.
- `retryAfterSeconds` comes from the same decision as the header, not recalculated independently under another policy.
- `correlationId` aids lookup; it grants no authentication authority.

Never return `accountExists`, internal counter keys, full recipient addresses, someone else's failure count, or detailed abuse-detector reasons.

`Cache-Control: no-store` is set explicitly in the example to curb storing sensitive responses. Gateway and cache configurations must align with the recovery contract to avoid serving one user's block page to another.

### When not to use 429

If the system is failing or temporarily overloaded, `503 Service Unavailable` may better match the nature of the incident. Do not turn every backend error into `429` and blame the user.

If a challenge has terminated and will not reopen after waiting, the response should describe the verification step's status per the application contract. Do not attach `Retry-After: 60` implying the challenge will revive.

Different states can use similar UI layouts, provided the application codes and next steps are accurate.

## 5. Interpreting Retry-After accurately

`Retry-After` can contain a non-negative number of wait seconds or an HTTP-date. RFC 9110 defines this as how long the client should wait before making a follow-up request; it also describes using the header with `503` responses. [RFC 9110, section 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3).

Example:

~~~http
Retry-After: 60
~~~

This value means 60 seconds, not 60 milliseconds. With integer seconds, the client counts the wait period from when it receives the response.

Three key points for displayed copy:

1. Wait duration is not the OTP expiration time.
2. Waiting out the timer does not guarantee the next request will be accepted.
3. Wait duration does not extend an already-issued flow, token, or challenge.

Therefore, use "You can try again after…" rather than "Your account is guaranteed to unlock after…".

If multiple limits are active simultaneously and a retry time can be calculated, the server must report a wait period matching all limits blocking that action. Do not pick the shortest timer and present it as though all restrictions have cleared.

When risk conditions remain without a determinable end time, do not promise an exact timestamp. Provide wait guidance or support channels instead of a misleading countdown.

## 6. UI timers are guidance, not access authorization

The frontend can model state transitions:

~~~text
READY
  |
  | user chooses submit
  v
SUBMITTING
  |                         |
  | rate-limit response     | request admitted
  v                         v
WAITING                  ACCEPTED
  |
  | local wait expires
  v
READY_TO_RETRY
~~~

`READY_TO_RETRY` only means the UI allows retrying. The backend must still check limits and recovery state on every request.

Never grant verification authority simply because the browser finished counting seconds. Changing the system clock, reloading the page, or calling the API directly must not override server-side decisions.

### Calculating time without creating false expectations

For a wait period in seconds:

~~~text
receivedAt = monotonicNow()
waitMs = retryAfterSeconds * 1000

remainingMs = max(
    0,
    waitMs - (monotonicNow() - receivedAt)
)

displaySeconds = ceil(remainingMs / 1000)
~~~

This is a sketch for a wait interval within a UI session; implementations must handle invalid values and integer overflows.

Using a monotonic clock reduces the impact of system-clock changes during the same session. Do not treat a saved monotonic timestamp as directly reusable across page reloads or process switches.

With HTTP-date, the client must parse date-times properly and account for clock skew, optionally referencing server time per contract. Never rely on untrusted local time to guarantee that a restriction has expired.

When the app is reopened or returns from background, displayed timers should recalculate appropriately. Status can be refreshed via authorized mechanisms, without polling every second just to update the display.

### Restrict only the affected action

While waiting to resend a code, the code-entry field may still remain usable under current policy. If verification is rate-limited, do not leave the send-OTP button continuously active as an unintended escape hatch.

Do not clear the entire form or force users to restart their case over a single `429`. For secrets such as passwords or OTPs, retaining values in UI memory must follow data-protection policies; never write them to persistent storage merely for convenience.

## 7. Do not let retry mechanisms amplify abuse

A client automatically resending requests every second while showing "Please wait" adds load to the system and can prolong the throttled state.

For side-effecting operations such as sending emails, SMS, or creating recovery cases, the sensible default is usually waiting for explicit user retry. Do not automatically dispatch a new code the instant the timer hits zero without user action.

If automatic retries are explicitly designed, a principle like the following can be used:

~~~text
waitMs = max(serverSuggestedDelayMs, localBackoffMs)
         + nonNegativeJitterMs
~~~

This avoids intentionally sending earlier than the server's valid wait period. Clients must cap retry counts and total duration, and cancel tasks when the user leaves the flow.

If the server requests a wait longer than the client supports for automatic retries, stop auto-retrying and display guidance. Never shorten the wait interval to send early.

### Timeouts differ from explicit rejections

When receiving a rate-limit response before execution, the client operates under the contract that the attempt was not performed. On connection loss or timeout, the client may not know whether the operation occurred.

Do not display "Code not sent" solely from a missing response. Do not immediately fire a new request to compensate for an uncertain outcome.

A service may provide idempotency or operation status bound to the exact recovery context to handle this case. Retrieving outcomes must not grant access to someone holding only a lookup code or expose account existence.

## 8. Feedback when a flow or code expires during the wait

Illustrative example:

~~~text
12:00:00  A code is issued, expiring at 12:03:00.
12:02:30  Verification step is paused; wait time is 60 seconds.
12:03:30  UI wait interval ends.
~~~

At that point, the old code has expired. You cannot simply re-enable the verify button and say "Now your code can be used."

Distinguish the timers:

| Timer | What it governs |
| --- | --- |
| Resend cooldown | When the next notification dispatch can be requested |
| Verification attempt wait | When the next evidence submission can be attempted |
| Code/token expiration | Whether current evidence is still accepted |
| Flow expiration | Whether the current journey remains valid |
| Support processing time | Expected case review window, if a commitment exists |

If authorized to display challenge state, the UI can inform the user:

> The code for this step has expired. When a new code can be requested, use Resend code to continue.

That message fits only if the flow remains valid and issuing a new code is supported. If the flow has also expired, direct the user back to the official starting point.

Do not automatically extend OTP validity or reset attempt budgets merely to match the UI timer. UX adjustments must align with server-side security policy.

## 9. Accessibility and localization

Users of assistive technologies need to know that an action cannot be taken yet and when state changes. WCAG 2.2 describes requirements for status messages to be programmatically determinable by assistive technologies without necessarily shifting focus. [W3C: Understanding Success Criterion 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

Applied to rate-limit feedback:

- Place notices near the related action with appropriate semantic associations.
- Use proper status-message regions; do not rely solely on changing button colors.
- Announce when waiting begins and when retrying becomes available; avoid having screen readers announce every second.
- Do not move focus automatically or repeatedly open dialogs on each timer tick.
- Keep keyboard access intact to help and remaining available actions.
- If a button is disabled, explain why using readable content.

Static message sample:

> Unable to resend code right now. Wait time remaining is about one minute.

Sample when the local wait finishes:

> You can try resending the code now.

Do not use "New code sent" for a state that only just re-enabled retrying.

For localization, use stable error codes and context-aware translated strings. Avoid concatenating sentence fragments that break pluralization or word order. Display time units clearly; when showing absolute timestamps, specify the time zone or format per local UI conventions.

Do not force users to understand terms like `token bucket`, `quota key`, or `risk score` to know what to do. Those details belong to internal operations.

## 10. Keeping contracts consistent across gateways and channels

Responses may originate at the CDN, API gateway, recovery service, or notification system. If layers emit conflicting messages, users encounter situations where the button says "retry in 30 seconds" while an error page demands waiting 10 minutes.

Unify:

~~~text
throttle decision
    -> action scope
    -> public response code
    -> safely disclosable wait duration
    -> localized message copy
    -> permitted next actions
~~~

Headers and body should be generated from the same decision. If infrastructure returns only HTML instead of JSON, the client must have a safe fallback response rather than failing parsing or showing a blank screen.

Never display raw technical upstream bodies to users. Such content may contain internal keys, system paths, or block reasons unfit for public disclosure.

A request rejected by the gateway may never have reached the recovery service. Monitoring systems must distinguish this so staff do not conclude a user guessed OTPs wrongly merely from seeing many `429`s.

Web, mobile apps, and customer support should share the same concept of wait durations. Support agents should not advise "keep clicking resend" while the UI asks the user to wait.

## 11. Support paths for users who lost authentication methods

Users in recovery may be unable to sign in to open standard support portals. If a rate-limit notice tells them "sign in to contact support," they get trapped in a loop.

An appropriate help path should:

- Have an official entry point discoverable while signed out.
- Explain options suited to losing a password, MFA, passkey, or device.
- Collect only the minimum information required for the case.
- Never ask users to send OTPs, backup codes, or recovery links over chat.
- Never drop verification requirements merely because the user hit a rate limit.

Do not tell users to switch to a weaker channel just to bypass wait durations. Any alternative method must meet its own recovery policy, with appropriate limits and risk controls.

For users on shared networks, guidance should not say "change IP to bypass the limit." Offer wait guidance, safe continuation paths, or a channel to review throttling status.

Messaging must avoid turning support into an arbitrary unlock portal. Agents may explain disclosable status or process cases within their authority, without publicly confirming account existence to anyone who happens to know an email address.

## 12. Journey example: resending a code after losing a phone

Lan loses her phone containing her MFA app and is going through a service-supported recovery branch. Having not yet received her instruction notification, she clicks Resend repeatedly.

The system blocks sending further messages for a brief period. If the current context is authorized to receive corresponding details, the UI displays:

> Unable to send another notification right now. You can try again after at least 60 seconds. There is no need to click Resend while waiting.

While waiting:

1. Only the resend action is restricted under this decision.
2. The UI does not claim the account is locked or the OTP is wrong.
3. It does not automatically fire new requests every second.
4. Still-valid steps continue processing under their own policies.
5. Recovery Help remains accessible.

When the timer reaches 0, the button transitions to allow retrying. The server rechecks every condition when Lan chooses to submit; there is no guarantee the request will be accepted merely because the prior wait elapsed.

If the flow has expired, the UI guides Lan to restart the proper process. If the notification system is experiencing an outage, feedback describes service availability rather than blaming Lan for sending too many requests.

For public intake endpoints not authorized to disclose account status, use conditional phrasing and a uniform response policy instead of exposing details from the journey above.

Good rate-limit feedback helps users continue recovery purposefully: understanding which step is paused, avoiding unnecessary extra requests, and finding official help paths. Decision authority remains with the server, while the interface communicates accurately what the system can disclose and carry out.
